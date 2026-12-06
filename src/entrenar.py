"""Entrena los 3 modelos del sistema y guarda métricas.
  1) Clasificador de PRIORIDAD (Alta/Media/Baja)
  2) Regresor de TIEMPO de atención (días)
  3) Clasificador de RIESGO DE ERROR/OBSERVACIÓN
Uso: python -m src.entrenar
"""
import json
import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (accuracy_score, f1_score, recall_score, mean_absolute_error,
                             r2_score, roc_auc_score, confusion_matrix)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .config import DATA_DIR, MODELS_DIR, REPORTS_DIR
from .generar_datos import generar

CAT = ["tipo_tramite", "area", "canal"]
NUM = ["hora_ingreso", "dia_semana", "preferente", "plazo_legal", "complejidad",
       "docs_requeridos", "docs_faltantes", "carga_area"]
FEATURES = CAT + NUM


def _prep():
    return ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), CAT)], remainder="passthrough")


def cargar() -> pd.DataFrame:
    csv = DATA_DIR / "historico_tramites.csv"
    if csv.exists():
        return pd.read_csv(csv)
    DATA_DIR.mkdir(exist_ok=True)
    df = generar()
    df.to_csv(csv, index=False)
    return df


def entrenar(df: pd.DataFrame | None = None, verbose: bool = True) -> dict:
    df = cargar() if df is None else df
    MODELS_DIR.mkdir(exist_ok=True)
    REPORTS_DIR.mkdir(exist_ok=True)
    X = df[FEATURES]
    m = {}

    # 1) Prioridad
    Xtr, Xte, ytr, yte = train_test_split(X, df["prioridad"], test_size=0.2, random_state=42, stratify=df["prioridad"])
    pri = Pipeline([("prep", _prep()), ("clf", GradientBoostingClassifier(random_state=42))]).fit(Xtr, ytr)
    pred = pri.predict(Xte)
    m["prioridad"] = dict(
        accuracy=round(accuracy_score(yte, pred), 4),
        f1_macro=round(f1_score(yte, pred, average="macro"), 4),
        recall_alta=round(recall_score(yte, pred, labels=["Alta"], average="macro"), 4),
        matriz_confusion={"labels": ["Alta", "Baja", "Media"],
                          "valores": confusion_matrix(yte, pred, labels=["Alta", "Baja", "Media"]).tolist()},
    )
    joblib.dump(pri, MODELS_DIR / "modelo_prioridad.joblib")

    # 2) Tiempo de atención
    Xtr, Xte, ytr, yte = train_test_split(X, df["dias_atencion"], test_size=0.2, random_state=42)
    tie = Pipeline([("prep", _prep()), ("reg", RandomForestRegressor(n_estimators=150, random_state=42, n_jobs=-1))]).fit(Xtr, ytr)
    pred = tie.predict(Xte)
    m["tiempo_atencion"] = dict(mae_dias=round(mean_absolute_error(yte, pred), 3), r2=round(r2_score(yte, pred), 4))
    joblib.dump(tie, MODELS_DIR / "modelo_tiempo.joblib")

    # 3) Riesgo de error / observación
    Xtr, Xte, ytr, yte = train_test_split(X, df["observado"], test_size=0.2, random_state=42, stratify=df["observado"])
    err = Pipeline([("prep", _prep()), ("clf", RandomForestClassifier(n_estimators=200, random_state=42, n_jobs=-1,
                                                                     class_weight="balanced"))]).fit(Xtr, ytr)
    proba = err.predict_proba(Xte)[:, 1]
    m["riesgo_error"] = dict(roc_auc=round(roc_auc_score(yte, proba), 4),
                             f1=round(f1_score(yte, proba > 0.5), 4),
                             recall=round(recall_score(yte, proba > 0.5), 4))
    joblib.dump(err, MODELS_DIR / "modelo_error.joblib")

    (REPORTS_DIR / "metricas.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    if verbose:
        print(json.dumps(m, indent=2, ensure_ascii=False))
        print(f"\nModelos guardados en {MODELS_DIR}")
    return m


if __name__ == "__main__":
    entrenar()
