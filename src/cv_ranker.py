"""Módulo de SELECCIÓN DE CURRÍCULOS (parte del tema del trabajo): ranking por similitud TF-IDF
entre el perfil del puesto y cada CV, + verificación de requisitos obligatorios.
Es una AYUDA a la decisión: la selección final la hace una persona (evita sesgos y decisiones automatizadas opacas).
Uso: python -m src.cv_ranker
"""
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .config import DATA_DIR


def rankear(perfil: str, cvs: dict[str, str], obligatorios: list[str] | None = None) -> list[dict]:
    obligatorios = [o.lower() for o in (obligatorios or [])]
    nombres, textos = list(cvs), list(cvs.values())
    vec = TfidfVectorizer(lowercase=True, ngram_range=(1, 2), strip_accents="unicode")
    M = vec.fit_transform([perfil] + textos)
    sims = cosine_similarity(M[0], M[1:]).ravel()
    out = []
    for n, t, s in zip(nombres, textos, sims):
        faltan = [o for o in obligatorios if o not in t.lower()]
        out.append(dict(candidato=n, puntaje=round(float(s) * 100, 1), cumple_requisitos=not faltan, faltantes=faltan))
    return sorted(out, key=lambda r: (not r["cumple_requisitos"], -r["puntaje"]))


if __name__ == "__main__":
    perfil = "Asistente administrativo mesa de partes: atención al ciudadano, gestión documental, Excel, archivo, trámite documentario"
    cvs = {p.stem: p.read_text(encoding="utf-8") for p in (DATA_DIR / "cvs_demo").glob("*.txt")}
    for i, r in enumerate(rankear(perfil, cvs, obligatorios=["excel"]), 1):
        print(i, r)
