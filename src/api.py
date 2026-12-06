"""API REST (FastAPI) del sistema de gestión de trámites.
Uso: uvicorn src.api:app --reload   ->  http://127.0.0.1:8000/docs
"""
import hashlib
import sqlite3
from datetime import datetime
from typing import Literal, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from . import config
from .config import TIPOS_TRAMITE, ESTADOS, ESTADOS_ABIERTOS
from .notificaciones import notificar
from .predictor import evaluar

app = FastAPI(title="Sistema de Trámites con ML - Municipalidad Provincial de Yau", version="1.0")

TRANSICIONES = {
    "RECIBIDO": {"EN_REVISION", "RECHAZADO"},
    "EN_REVISION": {"OBSERVADO", "EN_PROCESO", "RECHAZADO"},
    "OBSERVADO": {"EN_REVISION", "RECHAZADO"},
    "EN_PROCESO": {"APROBADO", "OBSERVADO", "RECHAZADO"},
    "APROBADO": {"ENTREGADO"},
    "ENTREGADO": set(), "RECHAZADO": set(),
}


def db():
    config.DATA_DIR.mkdir(exist_ok=True)
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS tramites(
        id INTEGER PRIMARY KEY AUTOINCREMENT, codigo TEXT UNIQUE, tipo TEXT, area TEXT, canal TEXT,
        dni_hash TEXT, contacto TEXT, consentimiento INTEGER, estado TEXT, prioridad TEXT,
        dias_estimados REAL, riesgo_error REAL, creado TEXT, actualizado TEXT)""")
    con.execute("""CREATE TABLE IF NOT EXISTS historial(
        id INTEGER PRIMARY KEY AUTOINCREMENT, codigo TEXT, estado TEXT, detalle TEXT, fecha TEXT)""")
    con.execute("""CREATE TABLE IF NOT EXISTS feedback(
        id INTEGER PRIMARY KEY AUTOINCREMENT, codigo TEXT, rol TEXT, puntaje INTEGER, comentario TEXT,
        prioridad_correcta TEXT, fecha TEXT)""")
    return con


class NuevoTramite(BaseModel):
    tipo_tramite: str
    canal: Literal["presencial", "virtual"] = "presencial"
    docs_presentados: int = Field(ge=0)
    preferente: bool = False
    dni: str = Field(min_length=8, max_length=8)
    contacto: Optional[str] = None
    consentimiento: bool = False  # Ley 29733: consentimiento para notificaciones


class CambioEstado(BaseModel):
    estado: str
    detalle: str = ""


class Feedback(BaseModel):
    rol: Literal["ciudadano", "funcionario"]
    puntaje: int = Field(ge=1, le=5)
    comentario: str = ""
    prioridad_correcta: Optional[Literal["Alta", "Media", "Baja"]] = None  # etiqueta humana para reentrenar


@app.get("/")
def raiz():
    return {"sistema": app.title, "docs": "/docs", "tipos_tramite": list(TIPOS_TRAMITE)}


@app.post("/tramites", status_code=201)
def crear(t: NuevoTramite):
    if t.tipo_tramite not in TIPOS_TRAMITE:
        raise HTTPException(422, "Tipo de trámite no existe")
    info = TIPOS_TRAMITE[t.tipo_tramite]
    ahora = datetime.now()
    with db() as con:
        carga = con.execute(f"SELECT COUNT(*) FROM tramites WHERE area=? AND estado IN ({','.join('?'*len(ESTADOS_ABIERTOS))})",
                            [info["area"], *ESTADOS_ABIERTOS]).fetchone()[0]
        r = evaluar(t.tipo_tramite, t.canal, t.docs_presentados, t.preferente, carga, ahora.hour, min(ahora.weekday(), 4))
        dni_hash = hashlib.sha256((config.SALT + t.dni).encode()).hexdigest()  # no se guarda el DNI en claro
        cur = con.execute("""INSERT INTO tramites(codigo,tipo,area,canal,dni_hash,contacto,consentimiento,estado,prioridad,
                             dias_estimados,riesgo_error,creado,actualizado) VALUES('',?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (t.tipo_tramite, info["area"], t.canal, dni_hash, t.contacto, int(t.consentimiento),
                           "RECIBIDO", r["prioridad"], r["dias_estimados"], r["riesgo_error"],
                           ahora.isoformat(), ahora.isoformat()))
        codigo = f"YAU-{ahora.year}-{cur.lastrowid:06d}"
        con.execute("UPDATE tramites SET codigo=? WHERE id=?", (codigo, cur.lastrowid))
        con.execute("INSERT INTO historial(codigo,estado,detalle,fecha) VALUES(?,?,?,?)",
                    (codigo, "RECIBIDO", "; ".join(r["acciones"]), ahora.isoformat()))
    notificar(t.contacto, t.consentimiento, "RECIBIDO", codigo=codigo, prioridad=r["prioridad"], dias=r["dias_estimados"])
    return {"codigo": codigo, **r}


@app.get("/tramites/{codigo}")
def consultar(codigo: str):
    """Consulta pública de estado (transparencia). No expone datos personales."""
    with db() as con:
        t = con.execute("SELECT codigo,tipo,area,estado,prioridad,dias_estimados,creado,actualizado FROM tramites WHERE codigo=?",
                        (codigo,)).fetchone()
        if not t:
            raise HTTPException(404, "Trámite no encontrado")
        h = [dict(x) for x in con.execute("SELECT estado,detalle,fecha FROM historial WHERE codigo=? ORDER BY id", (codigo,))]
    return {**dict(t), "historial": h}


@app.patch("/tramites/{codigo}/estado")
def cambiar_estado(codigo: str, c: CambioEstado):
    if c.estado not in ESTADOS:
        raise HTTPException(422, f"Estado inválido. Use: {ESTADOS}")
    with db() as con:
        t = con.execute("SELECT * FROM tramites WHERE codigo=?", (codigo,)).fetchone()
        if not t:
            raise HTTPException(404, "Trámite no encontrado")
        if c.estado not in TRANSICIONES[t["estado"]]:
            raise HTTPException(409, f"Transición no permitida: {t['estado']} -> {c.estado}")
        ahora = datetime.now().isoformat()
        con.execute("UPDATE tramites SET estado=?, actualizado=? WHERE codigo=?", (c.estado, ahora, codigo))
        con.execute("INSERT INTO historial(codigo,estado,detalle,fecha) VALUES(?,?,?,?)", (codigo, c.estado, c.detalle, ahora))
    enviado = notificar(t["contacto"], bool(t["consentimiento"]), c.estado, codigo=codigo, area=t["area"],
                        prioridad=t["prioridad"], dias=t["dias_estimados"], detalle=c.detalle or "-")
    return {"codigo": codigo, "estado": c.estado, "notificado": enviado}


@app.get("/cola")
def cola(area: Optional[str] = None):
    """Cola priorizada de trámites abiertos: Alta > Media > Baja y luego antigüedad."""
    q = f"SELECT codigo,tipo,area,estado,prioridad,dias_estimados,creado FROM tramites WHERE estado IN ({','.join('?'*len(ESTADOS_ABIERTOS))})"
    p = list(ESTADOS_ABIERTOS)
    if area:
        q += " AND area=?"
        p.append(area)
    q += " ORDER BY CASE prioridad WHEN 'Alta' THEN 0 WHEN 'Media' THEN 1 ELSE 2 END, creado"
    with db() as con:
        return [dict(r) for r in con.execute(q, p)]


@app.post("/tramites/{codigo}/feedback", status_code=201)
def feedback(codigo: str, f: Feedback):
    with db() as con:
        if not con.execute("SELECT 1 FROM tramites WHERE codigo=?", (codigo,)).fetchone():
            raise HTTPException(404, "Trámite no encontrado")
        con.execute("INSERT INTO feedback(codigo,rol,puntaje,comentario,prioridad_correcta,fecha) VALUES(?,?,?,?,?,?)",
                    (codigo, f.rol, f.puntaje, f.comentario, f.prioridad_correcta, datetime.now().isoformat()))
    return {"ok": True}


@app.get("/metricas")
def metricas():
    """KPIs operativos para el tablero de gestión."""
    with db() as con:
        tot = con.execute("SELECT COUNT(*) FROM tramites").fetchone()[0]
        por_estado = {r[0]: r[1] for r in con.execute("SELECT estado,COUNT(*) FROM tramites GROUP BY estado")}
        por_area = {r[0]: r[1] for r in con.execute(
            f"SELECT area,COUNT(*) FROM tramites WHERE estado IN ({','.join('?'*len(ESTADOS_ABIERTOS))}) GROUP BY area", ESTADOS_ABIERTOS)}
        csat = con.execute("SELECT AVG(puntaje) FROM feedback WHERE rol='ciudadano'").fetchone()[0]
        sat_func = con.execute("SELECT AVG(puntaje) FROM feedback WHERE rol='funcionario'").fetchone()[0]
        obs = por_estado.get("OBSERVADO", 0)
    return {"total_tramites": tot, "por_estado": por_estado, "pendientes_por_area": por_area,
            "tasa_observados": round(obs / tot, 3) if tot else 0,
            "satisfaccion_ciudadana": round(csat, 2) if csat else None,
            "satisfaccion_funcionarios": round(sat_func, 2) if sat_func else None}
