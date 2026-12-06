"""Sistema de alertas al ciudadano. Canales simulados (log); en producción se conecta a
SMTP (correo), pasarela SMS o WhatsApp Business API. Respeta consentimiento (Ley 29733)."""
import logging
from datetime import datetime
from .config import DATA_DIR

DATA_DIR.mkdir(exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(message)s")
_log = logging.getLogger("notificaciones")
_fh = logging.FileHandler(DATA_DIR / "notificaciones.log", encoding="utf-8")
_fh.setFormatter(logging.Formatter("%(message)s"))
_log.addHandler(_fh)

PLANTILLAS = {
    "RECIBIDO":    "Municipalidad Provincial de Yau: su trámite {codigo} fue RECIBIDO. Prioridad: {prioridad}. Tiempo estimado: {dias} día(s).",
    "EN_REVISION": "Su trámite {codigo} está EN REVISIÓN por el área {area}.",
    "OBSERVADO":   "Su trámite {codigo} tiene OBSERVACIONES: {detalle}. Regularice para continuar.",
    "EN_PROCESO":  "Su trámite {codigo} está EN PROCESO.",
    "APROBADO":    "¡Buenas noticias! Su trámite {codigo} fue APROBADO.",
    "ENTREGADO":   "Su trámite {codigo} fue ENTREGADO. Califique la atención: {url_encuesta}",
    "RECHAZADO":   "Su trámite {codigo} fue RECHAZADO. Motivo: {detalle}",
}


def notificar(contacto: str | None, consentimiento: bool, estado: str, **ctx) -> bool:
    """Devuelve True si se envió (simulado). No envía sin consentimiento ni contacto."""
    if not consentimiento or not contacto:
        return False
    ctx.setdefault("detalle", "-")
    ctx.setdefault("url_encuesta", "https://yau.gob.pe/encuesta")
    msg = PLANTILLAS[estado].format(**ctx)
    canal = "EMAIL" if "@" in contacto else "SMS/WhatsApp"
    _log.info(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] [{canal}] -> {contacto}: {msg}")
    return True
