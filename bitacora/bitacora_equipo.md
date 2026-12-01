# Bitácora del equipo · LOS CAMPECHANOS

**Corte:** avance 3 (noviembre de 2026). La bitácora automática del ETL está en `bitacora/bitacora.csv`; aquí solo se registran tareas, responsables y ajustes.

| Tarea | Responsable | Evidencia | Estado |
|---|---|---|---|
| ETL reproducible: extraer, normalizar, integrar, revisar, preparar y guardar | Edson Joel Carrera Ávila y Carlos Josafat Fragoso Palma | `src/etl_ecobici.py` | Completada |
| Integración con el catálogo de estaciones (left join m:1 por `short_name`) | Edson Joel Carrera Ávila | Paso `integrar_catalogo` en `bitacora.csv` | Completada |
| Aplicación de las 9 reglas, excluidos con su regla y conciliación | Edson Joel Carrera Ávila y Carlos Josafat Fragoso Palma | `excluidos/`, `controles/`, `conciliacion.csv` | Completada |
| Adaptación de `anotar()` con responsable, regla, resultado y observaciones | Carlos Josafat Fragoso Palma | `bitacora/bitacora.csv` | Completada |
| Estadística descriptiva (5 medidas) e interpretación | Francisco Javier García Rojas | `estadistica/`, sección 6 del informe | Completada |
| Comprobación de reproducibilidad (dos ejecuciones, huellas iguales) | Carlos Josafat Fragoso Palma | Paso `reproducibilidad` en `bitacora.csv` | Completada |
| Informe del avance 3 y README | Francisco Javier García Rojas | `docs/avance3/informe_avance3.md`, `README.md` | En revisión |
| Presentación de reglas de negocio (entregada) | Edson, Carlos y Francisco | `presentacion/` | Completada |
| Verificar la ejecución en una computadora distinta | [COMPLETAR] | Nueva carpeta de ejecución | Pendiente |

## Ajustes por retroalimentación y decisiones del equipo

| Fecha | Observación o problema | Decisión | Evidencia |
|---|---|---|---|
| Nov 2026 | El reporte del avance 2 decía lunes a jueves y la presentación del avance 2 lunes a viernes para el límite de 45 min | Se mantiene lunes a jueves (45 min) y viernes a domingo (60 min), como en `cleaning_rules.json`. Queda pendiente validarlo con el área operativa | Reglas 8 y 9 |
| Nov 2026 | Las reglas «género desconocido» y «origen igual a destino» excluían 788,289 viajes que no eran errores | Se retiran: ahora son 9 reglas y se conservan 13,706,692 viajes (98.77 %). Para el análisis por género o de rutas se filtran esos casos | `scripts/cleaning_rules.json` |
| Nov 2026 | `clean_trips.py` solo guardaba conteos | El ETL guarda los viajes excluidos con su regla | `excluidos/` |
| Nov 2026 | Retroalimentación de la profesora sobre el avance 2 | [COMPLETAR] | [COMPLETAR] |

**Nota:** los responsables se asignaron según los roles del avance 2. Ajústenlos si la repartición real fue otra; los mismos nombres están en `RESPONSABLES` dentro de `src/etl_ecobici.py`.
