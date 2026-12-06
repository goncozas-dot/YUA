# Sistema automatizado de gestión de trámites con Machine Learning
**Municipalidad Provincial de Yau — Trabajo Final: Taller de Desarrollo de Aplicaciones con Machine Learning (SENATI)**

Contiene: (1) la propuesta documentada en `docs/PROPUESTA.md` (preguntas guía + diagramas) y (2) un prototipo funcional.

## Requisitos
Python 3.10+ y VS Code (extensiones recomendadas: *Python*, *Markdown Preview Mermaid Support* para ver los diagramas).

## Puesta en marcha (terminal de VS Code)
```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/Mac:  source .venv/bin/activate
pip install -r requirements.txt

python -m src.generar_datos     # 1. dataset sintético del historial
python -m src.entrenar          # 2. entrena 3 modelos + reports/metricas.json
python -m pytest -q             # 3. pruebas
uvicorn src.api:app --reload    # 4. API -> http://127.0.0.1:8000/docs
python -m src.cv_ranker         # 5. (opcional) ranking de currículos
```
También puedes usar F5 (`.vscode/launch.json` ya trae las configuraciones).

## Prueba rápida en `/docs`
1. `POST /tramites` → registra un trámite; el sistema devuelve prioridad, días estimados, riesgo de error y acciones.
2. `PATCH /tramites/{codigo}/estado` → cambia el estado y se genera la alerta (ver `data/notificaciones.log`).
3. `GET /cola` → cola priorizada · `GET /metricas` → KPIs · `POST /tramites/{codigo}/feedback` → retroalimentación.

## Estructura
```
src/config.py          catálogo de trámites y constantes
src/generar_datos.py   dataset sintético (reemplazar por datos reales de mesa de partes)
src/entrenar.py        3 modelos: prioridad, tiempo de atención, riesgo de error
src/predictor.py       inferencia + acciones recomendadas
src/notificaciones.py  alertas (email/SMS/WhatsApp simulados, con consentimiento)
src/api.py             API REST + SQLite (estados, historial, feedback, métricas)
src/cv_ranker.py       ranking TF-IDF de currículos (apoyo a la decisión humana)
docs/PROPUESTA.md      documento del trabajo final
```
> Los datos y plazos del catálogo son **sintéticos/ilustrativos**. Con datos reales las métricas cambiarán.
