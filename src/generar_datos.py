"""Genera un dataset SINTÉTICO que imita el historial de trámites.
En producción se reemplaza por el export real del libro de trámites / mesa de partes.
Uso: python -m src.generar_datos
"""
import numpy as np
import pandas as pd
from .config import TIPOS_TRAMITE, DATA_DIR


def _sigmoid(x):
    return 1 / (1 + np.exp(-x))


def generar(n: int = 6000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    nombres = list(TIPOS_TRAMITE)
    pesos = np.array([TIPOS_TRAMITE[t]["peso"] for t in nombres], float)
    tipo = rng.choice(nombres, size=n, p=pesos / pesos.sum())
    info = [TIPOS_TRAMITE[t] for t in tipo]

    area = np.array([i["area"] for i in info])
    plazo = np.array([i["plazo_legal"] for i in info])
    base = np.array([i["base_dias"] for i in info], float)
    compl = np.array([i["complejidad"] for i in info])
    req = np.array([i["docs_req"] for i in info])

    canal = rng.choice(["presencial", "virtual"], size=n, p=[0.75, 0.25])
    hora = rng.integers(8, 17, size=n)
    dia_semana = rng.integers(0, 5, size=n)
    preferente = rng.random(n) < 0.18  # adulto mayor, gestante, discapacidad (atención preferente)
    faltan = np.where(rng.random(n) < 0.30, rng.integers(1, 4, size=n), 0)
    faltan = np.minimum(faltan, req)
    carga = np.clip(rng.normal(30, 12, size=n), 0, None).round().astype(int)

    # Probabilidad de error/observación
    p_obs = _sigmoid(-2.2 + 2.0 * (faltan > 0) + 0.5 * compl + 0.4 * (canal == "presencial")
                     + 0.02 * carga + 0.25 * (hora >= 15))
    observado = (rng.random(n) < p_obs).astype(int)

    # Duración real
    dias = (base * (1 + 0.25 * (faltan > 0)) + 0.08 * carga + 2.5 * observado
            + rng.normal(0, 0.8, size=n))
    dias = np.clip(dias, 0.5, None).round(1)

    # Prioridad (regla de negocio + ruido) - es la etiqueta que se quiere aprender/automatizar
    riesgo = dias / plazo
    score = (3 * (plazo <= 5) + 1.5 * (plazo <= 10) + 2 * preferente + 2 * (riesgo > 0.8)
             + 1 * (carga > 40) + 1 * observado * 0 + rng.normal(0, 0.5, size=n))
    prioridad = np.where(score >= 4.5, "Alta", np.where(score >= 2.5, "Media", "Baja"))

    return pd.DataFrame(dict(
        tipo_tramite=tipo, area=area, canal=canal, hora_ingreso=hora, dia_semana=dia_semana,
        preferente=preferente.astype(int), plazo_legal=plazo, complejidad=compl,
        docs_requeridos=req, docs_faltantes=faltan, carga_area=carga,
        observado=observado, dias_atencion=dias, prioridad=prioridad,
    ))


if __name__ == "__main__":
    DATA_DIR.mkdir(exist_ok=True)
    df = generar()
    out = DATA_DIR / "historico_tramites.csv"
    df.to_csv(out, index=False)
    print(f"Dataset generado: {out} ({len(df)} filas)")
    print(df.prioridad.value_counts(normalize=True).round(3).to_string())
