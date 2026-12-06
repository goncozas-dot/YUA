"""Configuración central del sistema de trámites - Municipalidad Provincial de Yau (caso académico)."""
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"
DB_PATH = Path(os.environ.get("TRAMITES_DB", DATA_DIR / "tramites.db"))
SALT = os.environ.get("TRAMITES_SALT", "cambiar-en-produccion")

# Catálogo de trámites (valores ILUSTRATIVOS: reemplazar con el TUPA real de la municipalidad).
# area, plazo_legal (días hábiles), base_dias (duración típica), complejidad (1-3),
# docs_req (documentos requeridos), peso (frecuencia relativa)
TIPOS_TRAMITE = {
    "Licencia de funcionamiento":        dict(area="Desarrollo Económico", plazo_legal=15, base_dias=12, complejidad=3, docs_req=8, peso=10),
    "Licencia de edificación":           dict(area="Obras y Catastro",     plazo_legal=30, base_dias=25, complejidad=3, docs_req=10, peso=5),
    "Certificado de numeración":         dict(area="Obras y Catastro",     plazo_legal=8,  base_dias=6,  complejidad=2, docs_req=4, peso=8),
    "Constancia de posesión":            dict(area="Obras y Catastro",     plazo_legal=15, base_dias=12, complejidad=3, docs_req=7, peso=6),
    "Certificado de compatibilidad uso": dict(area="Desarrollo Urbano",    plazo_legal=10, base_dias=8,  complejidad=2, docs_req=5, peso=6),
    "Copia certificada de acta":         dict(area="Registro Civil",       plazo_legal=3,  base_dias=1,  complejidad=1, docs_req=2, peso=18),
    "Matrimonio civil":                  dict(area="Registro Civil",       plazo_legal=10, base_dias=7,  complejidad=2, docs_req=9, peso=5),
    "Pago/fraccionamiento de arbitrios": dict(area="Rentas",               plazo_legal=5,  base_dias=3,  complejidad=1, docs_req=3, peso=20),
    "Permiso de evento/espectáculo":     dict(area="Desarrollo Económico", plazo_legal=7,  base_dias=5,  complejidad=2, docs_req=6, peso=7),
    "Denuncia/consulta DEMUNA":          dict(area="DEMUNA",               plazo_legal=2,  base_dias=1,  complejidad=1, docs_req=2, peso=15),
}
AREAS = sorted({v["area"] for v in TIPOS_TRAMITE.values()})
ESTADOS = ["RECIBIDO", "EN_REVISION", "OBSERVADO", "EN_PROCESO", "APROBADO", "ENTREGADO", "RECHAZADO"]
ESTADOS_ABIERTOS = ["RECIBIDO", "EN_REVISION", "OBSERVADO", "EN_PROCESO"]
