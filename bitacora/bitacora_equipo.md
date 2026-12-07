# Bitácora del equipo · Los Campechanos

Corte: entrega final (7 de diciembre de 2026). La bitácora automática del ETL está en `bitacora/bitacora.csv` y la de la carga a PostgreSQL en `data/processed/bd/bitacora_carga.csv`. Aquí se registran tareas, responsables y ajustes.

## Avance 3: ETL

| Tarea | Responsable | Evidencia | Estado |
|---|---|---|---|
| ETL reproducible: extraer, normalizar, integrar, revisar, preparar y guardar | Edson Joel Carrera Ávila y Carlos Josafat Fragoso Palma | `src/etl_ecobici.py` | Completada |
| Integración con el catálogo de estaciones (left join m:1 por `short_name`) | Edson Joel Carrera Ávila | Paso `integrar_catalogo` en `bitacora.csv` | Completada |
| Aplicación de las 9 reglas, excluidos con su regla y conciliación | Edson Joel Carrera Ávila y Carlos Josafat Fragoso Palma | `excluidos/`, `controles/`, `conciliacion.csv` | Completada |
| Adaptación de `anotar()` con responsable, regla, resultado y observaciones | Carlos Josafat Fragoso Palma | `bitacora/bitacora.csv` | Completada |
| Estadística descriptiva (5 medidas) e interpretación | Francisco Javier García Rojas | `estadistica/`, sección 6 del informe | Completada |
| Comprobación de reproducibilidad (dos ejecuciones, huellas iguales) | Carlos Josafat Fragoso Palma | Paso `reproducibilidad` en `bitacora.csv` | Completada |
| Informe del avance 3 | Francisco Javier García Rojas | `docs/avance3/informe_avance3.md` | Completada |
| Presentación de reglas de negocio | Edson, Carlos y Francisco | `presentacion/` | Completada |

## Entrega final: PostgreSQL y Power BI

| Fecha | Tarea | Responsable | Evidencia | Estado |
|---|---|---|---|---|
| 30 nov 2026 | Nueva ejecución del ETL para la carga a la base | Carlos Josafat Fragoso Palma | `data/processed/avance3/ejecucion_20261130_195256/` | Completada |
| 1 dic 2026 | Crear la base `ecobici_bi` con los esquemas `stg`, `nucleo` y `bi` | Carlos Josafat Fragoso Palma | `sql/01_crear_estructura.sql` | Completada |
| 1 dic 2026 | Cargar los 9 meses a `nucleo.viaje` (13,706,692 viajes) | Carlos Josafat Fragoso Palma | `src/cargar_bd.py`, `data/processed/bd/bitacora_carga.csv` | Completada |
| 1 dic 2026 | Guía de la base para el equipo | Los Campechanos | `docs/bd/guia_bd_pasos_1_a_4.md` | Completada |
| 5 dic 2026 | Corregir `dim_fecha` para que empiece el 31 de diciembre de 2025 | Carlos Josafat Fragoso Palma | `sql/02_cargar_bi.sql` | Completada |
| 6 dic 2026 | Llenar el modelo estrella en `bi` | Carlos Josafat Fragoso Palma | `sql/02_cargar_bi.sql` | Completada |
| 6 dic 2026 | Modelo semántico, 24 medidas DAX y 6 páginas del informe | Carlos Josafat Fragoso Palma | `powerbi/Ecobici_Dashboard/` | Completada |
| 7 dic 2026 | Exportar el informe a PDF como respaldo | Carlos Josafat Fragoso Palma | `powerbi/Ecobici_Dashboard.pdf` | Completada |
| 7 dic 2026 | Consultas analíticas y controles en SQL | Los Campechanos | `sql/03_consultas_analiticas.sql`, `sql/04_controles.sql` | Completada |
| 7 dic 2026 | Diccionario de datos, registro de indicadores y validación SQL contra DAX | Los Campechanos | `docs/final/` | Completada |
| 7 dic 2026 | README final con hallazgos, recomendaciones y matriz de congruencia | Los Campechanos | `README.md` | Completada |
| 7 dic 2026 | Presentación de la demostración | Los Campechanos | `presentacion/Avance3_Ecobici_Los_CampechanosFinal.pptx` | Completada |

## Ajustes por retroalimentación y decisiones del equipo

| Fecha | Observación o problema | Decisión | Evidencia |
|---|---|---|---|
| Nov 2026 | El reporte del avance 2 decía lunes a jueves y la presentación del avance 2 lunes a viernes para el límite de 45 min | Se mantiene lunes a jueves (45 min) y viernes a domingo (60 min), como en `cleaning_rules.json` | Reglas 8 y 9 |
| Nov 2026 | Las reglas "género desconocido" y "origen igual a destino" excluían 788,289 viajes que no eran errores | Se retiran: quedan 9 reglas y se conservan 13,706,692 viajes (98.77 %). Para el análisis por género se toma en cuenta que "?" es sin dato | `scripts/cleaning_rules.json` |
| Nov 2026 | `clean_trips.py` solo guardaba conteos | El ETL guarda los viajes excluidos con su regla | `excluidos/` |
| 3 dic 2026 | Revisión de código con el profesor: explicar las medidas y cómo contestan las preguntas | Se documentó cada medida con su fórmula, unidad, filtros y pregunta | `docs/final/indicadores_y_validacion.md` |
| 5 dic 2026 | El INSERT de `bi.hecho_viaje` fallaba por llave foránea: 77 viajes empezaron el 31 de diciembre de 2025 | `dim_fecha` empieza el 31 de diciembre de 2025 | `sql/02_cargar_bi.sql`, control K7 |
| 6 dic 2026 | La estación aparece dos veces en cada viaje (retiro y arribo) | Se importa `dim_estacion` dos veces en Power BI para que las dos relaciones queden activas | `docs/final/power_query_y_modelo.md` |
| 7 dic 2026 | La gráfica por alcaldía sale "(En blanco)" y aparece una barra de Diciembre | Se documentan como limitación y como los 77 viajes del 31 de diciembre | `README.md`, sección 11 |
