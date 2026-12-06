"""Capa de inferencia: dado un trámite nuevo devuelve prioridad, tiempo estimado y riesgo de error."""
import joblib
import pandas as pd
from .config import MODELS_DIR, TIPOS_TRAMITE
from .entrenar import FEATURES, entrenar

_cache: dict = {}


def _modelos():
    if not _cache:
        if not (MODELS_DIR / "modelo_prioridad.joblib").exists():
            entrenar(verbose=False)
        _cache["pri"] = joblib.load(MODELS_DIR / "modelo_prioridad.joblib")
        _cache["tie"] = joblib.load(MODELS_DIR / "modelo_tiempo.joblib")
        _cache["err"] = joblib.load(MODELS_DIR / "modelo_error.joblib")
    return _cache


def evaluar(tipo_tramite: str, canal: str, docs_presentados: int, preferente: bool,
            carga_area: int, hora: int, dia_semana: int) -> dict:
    if tipo_tramite not in TIPOS_TRAMITE:
        raise ValueError(f"Tipo de trámite desconocido: {tipo_tramite}")
    t = TIPOS_TRAMITE[tipo_tramite]
    faltan = max(t["docs_req"] - docs_presentados, 0)
    fila = pd.DataFrame([dict(
        tipo_tramite=tipo_tramite, area=t["area"], canal=canal, hora_ingreso=hora, dia_semana=dia_semana,
        preferente=int(preferente), plazo_legal=t["plazo_legal"], complejidad=t["complejidad"],
        docs_requeridos=t["docs_req"], docs_faltantes=faltan, carga_area=carga_area)])[FEATURES]
    m = _modelos()
    probas = dict(zip(m["pri"].classes_, m["pri"].predict_proba(fila)[0].round(3)))
    prioridad = max(probas, key=probas.get)
    dias = float(m["tie"].predict(fila)[0])
    p_err = float(m["err"].predict_proba(fila)[0][1])

    acciones = []
    if faltan > 0:
        acciones.append(f"Faltan {faltan} documento(s): solicitar al ciudadano antes de iniciar el flujo.")
    if p_err >= 0.5:
        acciones.append("Riesgo alto de observación: derivar a revisión previa de un especialista.")
    if dias > 0.8 * t["plazo_legal"]:
        acciones.append("Tiempo estimado cercano al plazo legal: escalar al jefe de área.")
    return dict(prioridad=prioridad, probabilidades={k: float(v) for k, v in probas.items()},
                dias_estimados=round(dias, 1), plazo_legal=t["plazo_legal"],
                riesgo_error=round(p_err, 3), area=t["area"], docs_faltantes=faltan, acciones=acciones)
