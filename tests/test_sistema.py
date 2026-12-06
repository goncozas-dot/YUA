import os, tempfile
os.environ["TRAMITES_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
from fastapi.testclient import TestClient
from src.api import app
from src.predictor import evaluar
from src.cv_ranker import rankear

client = TestClient(app)


def test_prediccion_estructura():
    r = evaluar("Denuncia/consulta DEMUNA", "presencial", 2, True, 20, 10, 1)
    assert r["prioridad"] in {"Alta", "Media", "Baja"}
    assert r["dias_estimados"] > 0 and 0 <= r["riesgo_error"] <= 1


def test_flujo_completo_y_notificacion():
    r = client.post("/tramites", json=dict(tipo_tramite="Licencia de funcionamiento", canal="presencial",
                    docs_presentados=5, dni="12345678", contacto="ciudadano@correo.pe", consentimiento=True))
    assert r.status_code == 201
    cod = r.json()["codigo"]
    assert client.patch(f"/tramites/{cod}/estado", json=dict(estado="EN_REVISION")).json()["notificado"] is True
    assert client.patch(f"/tramites/{cod}/estado", json=dict(estado="ENTREGADO")).status_code == 409  # transición inválida
    assert client.get(f"/tramites/{cod}").json()["estado"] == "EN_REVISION"
    assert client.post(f"/tramites/{cod}/feedback", json=dict(rol="ciudadano", puntaje=4)).status_code == 201
    assert len(client.get("/cola").json()) >= 1
    assert client.get("/metricas").json()["total_tramites"] >= 1


def test_sin_consentimiento_no_notifica():
    r = client.post("/tramites", json=dict(tipo_tramite="Copia certificada de acta", docs_presentados=2,
                    dni="87654321", contacto="x@y.pe", consentimiento=False))
    cod = r.json()["codigo"]
    assert client.patch(f"/tramites/{cod}/estado", json=dict(estado="EN_REVISION")).json()["notificado"] is False


def test_cv_ranker():
    res = rankear("gestión documental excel atención ciudadano", {"a": "gestión documental y excel", "b": "obras civiles"}, ["excel"])
    assert res[0]["candidato"] == "a"
