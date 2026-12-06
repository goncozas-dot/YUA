# Propuesta de solución: Sistema automatizado de gestión documental y de trámites con Machine Learning
**Municipalidad Provincial de Yau** · Taller de Desarrollo de Aplicaciones con Machine Learning

## 1. Resumen
La municipalidad gestiona sus trámites de forma manual: colas largas, errores frecuentes y falta de transparencia. Se propone un sistema que (a) **digitaliza y ordena** el flujo de trámites, (b) usa **machine learning para priorizar** trámites críticos, **estimar tiempos** y **detectar riesgo de error** antes de que ocurra, y (c) **notifica al ciudadano** cada cambio de estado. Se apoya en la infraestructura existente, respeta los flujos actuales (mesa de partes → área → resolución → entrega) y cumple la normativa de protección de datos y transparencia.

## 2. Alcance (lo que pide el caso)
| Requisito del caso | Componente | Archivo |
|---|---|---|
| Sistema automatizado de gestión de trámites | API + máquina de estados + historial | `src/api.py` |
| ML para priorizar y reducir errores | Modelos de prioridad, tiempo y riesgo de error | `src/entrenar.py`, `src/predictor.py` |
| Alertas de estado rápidas y precisas | Motor de notificaciones por plantillas | `src/notificaciones.py` |
| Selección de currículos (tema) | Ranking TF-IDF con revisión humana | `src/cv_ranker.py` |

## 3. Arquitectura
```mermaid
flowchart LR
  subgraph Ciudadano
    C1[Mesa de partes / ventanilla]
    C2[Portal web / móvil]
  end
  C1 & C2 --> API[API REST FastAPI]
  API --> VAL[Validación de documentos y datos]
  VAL --> ML[Motor ML]
  subgraph ML_[Motor de Machine Learning]
    ML --> M1[Prioridad: Alta/Media/Baja]
    ML --> M2[Tiempo estimado de atención]
    ML --> M3[Riesgo de error / observación]
  end
  M1 & M2 & M3 --> COLA[Cola priorizada por área]
  COLA --> FUNC[Funcionarios de cada área]
  API <--> DB[(Base de datos: trámites, historial, feedback)]
  API --> NOT[Servicio de notificaciones]
  NOT --> CH1[Correo]
  NOT --> CH2[SMS]
  NOT --> CH3[WhatsApp]
  DB --> DASH[Tablero de KPIs y transparencia]
  DB --> RET[Reentrenamiento periódico]
  RET --> ML
```

## 4. Flujo del trámite (se respeta el flujo existente)
```mermaid
stateDiagram-v2
  [*] --> RECIBIDO: Registro + evaluación ML
  RECIBIDO --> EN_REVISION
  RECIBIDO --> RECHAZADO
  EN_REVISION --> OBSERVADO: Faltan docs / error
  OBSERVADO --> EN_REVISION: Ciudadano subsana
  EN_REVISION --> EN_PROCESO
  EN_PROCESO --> APROBADO
  EN_PROCESO --> RECHAZADO
  APROBADO --> ENTREGADO
  ENTREGADO --> [*]
  RECHAZADO --> [*]
  note right of RECIBIDO: Cada cambio dispara una alerta al ciudadano
```

## 5. Secuencia de registro y alerta
```mermaid
sequenceDiagram
  actor Ciu as Ciudadano
  participant API
  participant ML as Motor ML
  participant DB
  participant N as Notificaciones
  actor Fun as Funcionario
  Ciu->>API: Registra trámite (consentimiento de datos)
  API->>ML: Features (tipo, docs, carga del área, preferente...)
  ML-->>API: Prioridad, días estimados, riesgo de error
  API->>DB: Guarda trámite (DNI hasheado) + historial
  API->>N: Estado RECIBIDO
  N-->>Ciu: "Su trámite YAU-2026-000123 fue recibido. Prioridad Alta, 4 días"
  Fun->>API: Cambia estado (EN_REVISION, OBSERVADO...)
  API->>N: Nuevo estado
  N-->>Ciu: Alerta inmediata
  Ciu->>API: Califica la atención (feedback)
```

## 6. Respuesta a las preguntas guía

### 6.1 ¿Qué trámites generan más retrasos y frustración?
Para identificarlos se combinan datos y percepción: (1) analizar el libro de mesa de partes (tiempo de atención vs plazo legal del TUPA, % de observados, reingresos), (2) encuesta corta a ciudadanos y entrevistas a funcionarios. Hipótesis de partida típicas en municipalidades (a validar con datos reales):

| Trámite | Por qué suele generar retraso | Tratamiento en el sistema |
|---|---|---|
| Licencia de funcionamiento | Muchos requisitos, inspección técnica | Validación previa de documentos; alerta de plazo |
| Licencia de edificación / constancia de posesión | Varias áreas intervienen, alta complejidad | Cola por área; estimación de tiempo |
| Pago/fraccionamiento de arbitrios | Alto volumen y colas | Canal virtual; prioridad baja pero ágil |
| Copias de actas (Registro Civil) y DEMUNA | Alto volumen / casos sensibles | DEMUNA prioridad alta por naturaleza |

El tablero (`/metricas`) mantiene este ranking actualizado automáticamente.

### 6.2 ¿Qué datos históricos se necesitan y cómo recolectarlos?
| Dato | Uso | Fuente |
|---|---|---|
| Tipo de trámite, área, canal, fecha/hora de ingreso | Variables base | Libro de mesa de partes / sistema de trámite documentario |
| Documentos requeridos vs presentados | Riesgo de error | Hoja de requisitos del TUPA |
| Fecha de cada cambio de estado | Calcular duración real (variable objetivo) | Historial de movimientos |
| Observaciones / rechazos y motivo | Variable objetivo de error | Informes de áreas |
| Carga pendiente del área al ingresar | Predicción de demora | Calculado por el sistema |
| Atención preferente (adulto mayor, gestante, discapacidad) | Prioridad | Declaración en ventanilla |
| Plazo legal | Riesgo de vencimiento | TUPA |

**Recolección efectiva:** (1) digitalizar 12–24 meses de libros/expedientes con OCR y doble verificación de una muestra; (2) a partir de ahora, capturar todo en la API (estados e historial ya quedan registrados); (3) limpieza: duplicados, fechas inconsistentes, categorías unificadas; (4) minimización: **no se usa el DNI en claro ni datos sensibles como variable del modelo** (se almacena un hash). Mientras no haya historial suficiente se arranca con reglas + datos sintéticos (como en este prototipo) y se reentrena con datos reales.

### 6.3 Métricas de efectividad
**Métricas del modelo** (resultado en el prototipo con datos sintéticos, `reports/metricas.json`):
| Modelo | Métrica | Resultado prototipo | Meta en producción |
|---|---|---|---|
| Prioridad (GradientBoosting) | Accuracy / F1 macro / Recall clase *Alta* | 0.90 / 0.88 / 0.95 | Recall Alta ≥ 0.90 |
| Tiempo de atención (RandomForest) | MAE / R² | 1.2 días / 0.95 | MAE ≤ 20 % del plazo legal |
| Riesgo de error (RandomForest) | ROC-AUC / Recall | 0.67 / 0.60 | AUC ≥ 0.75 con datos reales |

> Honestidad técnica: el modelo de error es el más débil porque en datos sintéticos el error depende de mucho ruido; con historial real y más variables (p. ej. funcionario que revisa, tipo de observación) debe mejorar. Se prioriza **recall** para no dejar pasar trámites con error.

**KPIs de negocio (antes vs después):** tiempo promedio de atención, % trámites dentro del plazo legal, % de observados/reingresos, tiempo en cola, nivel de satisfacción ciudadana (1–5), % de ciudadanos que consultan estado sin ir presencialmente, trámites por funcionario.

### 6.4 Aceptación y uso por el personal
1. **Participación temprana:** involucrar a jefes de área y personal de mesa de partes en el diseño de la cola y los estados; el sistema se adapta a su flujo actual, no al revés.
2. **Piloto por fases:** primero 1–2 áreas (p. ej. Rentas y Registro Civil), luego el resto.
3. **Capacitación práctica:** talleres cortos, guía rápida, “campeones digitales” por área y mesa de ayuda.
4. **IA como asistente, no como reemplazo:** el funcionario puede **corregir la prioridad** (queda como etiqueta para reentrenar) y entiende por qué se sugirió (acciones recomendadas).
5. **Beneficio visible:** menos reclamos y menos trabajo repetitivo; reconocimiento a las áreas que cumplan plazos.
6. **Medición:** encuesta de usabilidad (escala 1–5) y % de uso real del sistema.

### 6.5 Mecanismos de feedback y mejora
```mermaid
flowchart LR
  A[Atención del trámite] --> B[Encuesta al ciudadano 1-5 al ENTREGAR]
  A --> C[Funcionario corrige prioridad / califica la herramienta]
  B & C --> D[(Tabla feedback)]
  A --> E[Monitoreo: métricas y deriva de datos]
  D & E --> F[Revisión mensual del comité]
  F --> G[Reentrenamiento y ajuste de reglas/plantillas]
  G --> H[Validar modelo nuevo vs actual]
  H -->|Mejora| I[Desplegar nueva versión]
  H -->|No mejora| A
  I --> A
```
Canales: enlace de encuesta en la alerta de entrega, buzón de sugerencias en el portal, reuniones mensuales con áreas y endpoint `POST /tramites/{codigo}/feedback`. El modelo se reentrena (ej. trimestralmente) y solo se despliega si supera al actual.

## 7. Cumplimiento legal y ético (condición 3 del caso)
- **Ley N.º 29733 (Protección de Datos Personales) y su reglamento:** consentimiento explícito para notificaciones (el sistema **no envía** sin consentimiento), finalidad limitada, minimización, DNI almacenado con hash, acceso por roles, registro de accesos y banco de datos declarado ante la autoridad.
- **Ley N.º 27806 (Transparencia y Acceso a la Información Pública):** consulta pública del estado del trámite por código sin exponer datos personales; historial de movimientos trazable.
- **Atención preferente (Ley N.º 27408 y normas conexas):** variable `preferente` eleva la prioridad.
- **Decisiones automatizadas:** el ML **sugiere** prioridad/riesgo; la resolución del trámite siempre la decide un funcionario. Se auditan sesgos (la prioridad no usa sexo, edad exacta, lugar de residencia ni otros datos sensibles).
- *Verificar la normativa vigente con la Oficina de Asesoría Jurídica antes de implementar.*

## 8. Escalabilidad y uso de infraestructura existente
- Backend en contenedor (Docker) sobre los servidores/PC actuales; SQLite en el prototipo → **PostgreSQL** en producción.
- Interfaz web ligera usable desde las PC ya existentes; canal móvil/WhatsApp para el ciudadano.
- Arquitectura por servicios: se pueden añadir trámites o áreas editando el catálogo (`config.py` / tabla TUPA) sin tocar el modelo; el modelo se reentrena con el nuevo historial.
- Conectividad limitada: modo *offline-first* en ventanilla con sincronización posterior (fase 3).

## 9. Módulo de selección de currículos
Para los procesos de personal de la municipalidad, `cv_ranker.py` calcula la similitud TF-IDF entre el perfil del puesto y cada CV y verifica requisitos obligatorios. Entrega un **ranking de apoyo** a la comisión evaluadora; no descarta candidatos automáticamente ni usa datos personales sensibles (evita sesgos).

## 10. Plan de implementación
| Fase | Duración | Entregables |
|---|---|---|
| 1. Diagnóstico y datos | 4 semanas | Mapa de flujos, ranking de trámites críticos, digitalización del historial |
| 2. Prototipo y entrenamiento | 4 semanas | Modelos validados, API, alertas |
| 3. Piloto (2 áreas) | 6 semanas | Capacitación, medición de KPIs, ajustes |
| 4. Despliegue general | 8 semanas | Todas las áreas, tablero, mesa de ayuda |
| 5. Mejora continua | Permanente | Reentrenamiento y feedback |

**Riesgos y mitigación:** poca calidad de datos (limpieza + captura desde cero), resistencia al cambio (participación y capacitación), baja conectividad (modo offline), brechas digitales del ciudadano (se mantiene atención presencial con el mismo sistema), sesgo del modelo (auditoría y revisión humana).

## 11. Conclusiones
El sistema reduce tiempos de espera y errores al priorizar con ML, anticipar problemas y mantener informado al ciudadano en tiempo real, sin romper el flujo existente y cumpliendo la normativa de datos y transparencia. El prototipo demuestra la viabilidad técnica; el siguiente paso es entrenar con el historial real de la municipalidad.
