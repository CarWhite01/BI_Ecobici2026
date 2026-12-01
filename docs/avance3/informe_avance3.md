# Avance 3: integración, análisis descriptivo y ETL reproducible

**Proyecto:** Patrones de uso y comportamiento territorial de Ecobici CDMX
**Equipo LOS CAMPECHANOS:** Carlos Josafat Fragoso Palma, Edson Joel Carrera Ávila, Francisco Javier García Rojas
**Inteligencia de Negocios · Semestre 2026-2 · UACM · Noviembre de 2026**

**Código:** `src/etl_ecobici.py`. **Reglas:** `scripts/cleaning_rules.json`. **Salidas:** `data/processed/avance3/ejecucion_<fecha_hora>/`. **Bitácora automática:** `bitacora/bitacora.csv`. **Presentación:** `presentacion/Avance_3_Ecobici_CDMX.pdf`.

Este informe no repite el perfilamiento del avance 2: indica dónde está cada evidencia.

---

## 1. Continuidad con los avances anteriores

| Elemento | Situación vigente |
|---|---|
| Pregunta principal | ¿Cómo varía el uso de Ecobici entre las estaciones y zonas donde actualmente opera el sistema, y qué características demográficas y territoriales presentan los lugares con mayor y menor utilización? |
| Preguntas secundarias | 1) ¿Qué estaciones concentran más y menos viajes y cómo varía su uso por día, hora y periodo? 2) ¿Qué rutas tienen mayor y menor afluencia? 3) ¿Qué patrones resultan de mayor interés para los diferentes tipos de usuario? |
| Decisión que apoya | Dónde y cuándo reforzar la operación del sistema: estaciones, rutas y horarios de mayor y menor uso. |
| Fuentes | 9 archivos mensuales de viajes (enero a septiembre de 2026, API oficial de Ecobici) y catálogo GBFS de 677 estaciones. |
| Variables indispensables | Género, edad, identificador de bicicleta, estaciones, fecha y hora de retiro y de arribo. |

### Cómo evolucionó respecto al avance 2

| Avance 2 | Avance 3 | Evidencia |
|---|---|---|
| 11 reglas de limpieza. | **9 reglas.** Se retiraron «género desconocido» y «origen igual a destino» (ver abajo). | `scripts/cleaning_rules.json` |
| `scripts/clean_trips.py` solo guardaba conteos. | El ETL guarda también los viajes excluidos con la regla que los excluyó, los repetidos y una tabla de controles por regla. | `excluidos/`, `controles/` |
| El notebook procesaba solo septiembre. | Un solo proceso recorre los 9 meses. | `conciliacion.csv` |
| Los viajes no se unían con el catálogo (el catálogo filtrado no tenía `short_name`). | Los viajes se integran con el catálogo por código de estación; la salida trae nombre y coordenadas. | Paso `integrar_catalogo` |
| La bitácora era manual. | `anotar()` genera `bitacora.csv` en cada ejecución. | `bitacora/bitacora.csv` |
| Retroalimentación de la profesora sobre el avance 2 | [COMPLETAR con la observación recibida y la acción tomada] | `bitacora/bitacora_equipo.md` |

**Por qué se retiraron dos reglas.** Entre las dos explicaban el 85 % de lo excluido (788,289 viajes, 5.7 % del total), pero ninguna marca un error de los datos:

- Un viaje con género «?» ocurrió igual. Solo no sirve para el análisis por género: ahí se filtra, pero cuenta para estaciones, horas y rutas.
- Un viaje que empieza y termina en la misma estación puede ser un paseo o un circuito. Excluirlo subestimaba el uso de las estaciones donde ocurren.

Con el cambio se conservan **13,706,692 viajes (98.77 %)**, en lugar de 12,944,506 (93.27 %).

## 2. Integración y preparación de fuentes (Nota 09)

| Aspecto | Evidencia |
|---|---|
| Unidad de observación | Un viaje: un retiro y su arribo. Una fila por viaje antes y después de la integración. |
| Lotes | 9 archivos `data/raw/trips/viajes_ecobici_2026_MM.csv`, 9 columnas cada uno, 13,877,978 viajes. El mes del archivo se toma de su nombre (`AAAA_MM`). |
| Catálogo | `data/raw/stations/station_information.json`, lista `data.stations`: 677 estaciones y 12 columnas. Se conservan `station_id`, `short_name`, `name`, `lat`, `lon` y `capacity`. Se descartan las columnas sin interés para la pregunta, como el método de pago o el kiosco. |
| Clave y tipo de unión | Dos *left join* muchos a uno (`validate="m:1"`): código de la estación de retiro con `short_name` y código de arribo con `short_name`. Antes de unir se comprueba que `short_name` no se repita en el catálogo. |
| Cardinalidad | El catálogo tiene una fila por estación, así que la unión no duplica viajes. El código detiene la ejecución si cambia el número de filas. |
| Sin correspondencia | 5 códigos no existen en el catálogo: `Temporal 1` a `Temporal 4` (estaciones del Mundial, abril a julio) y `1000` (taller). Los excluyen las reglas 2 y 3: 1,326 y 407 viajes. Todos los viajes conservados tienen estación en el catálogo (el código lo comprueba). |
| Variables derivadas | `duracion_min` (arribo − retiro), `dia_semana` y `hora` del retiro. |

## 3. Contrato y ejecución del ETL (Nota 11)

Se ejecuta con `python src/etl_ecobici.py` desde la raíz del repositorio. Cada ejecución crea una carpeta nueva `data/processed/avance3/ejecucion_<fecha_hora>/`. Los archivos de `data/raw/` nunca se modifican.

| Etapa | Función | Regla | Comportamiento ante datos incompatibles |
|---|---|---|---|
| Extraer | `extraer()`, `extraer_catalogo()`, `cargar_reglas()` | 9 columnas en orden; `NULL` y vacío se leen como ausentes; `short_name` único | Columnas distintas, catálogo con códigos repetidos, reglas vacías o una regla retirada en el archivo: se detiene con `ValueError` |
| Retirar repetidas | `drop_duplicates()` | Solo copias exactas de las 9 columnas | Se guardan en `repetidas/` (0 en 2026) |
| Normalizar | `normalizar()` | Edad numérica; fechas con `%d/%m/%Y %H:%M:%S`; `duracion_min`, día y hora | Si una fecha no convierte, se detiene (0 casos) |
| Integrar | `integrar()` | *Left join* m:1 por código de estación | Si cambia el número de filas, se detiene |
| Transformar y validar | `aplicar_reglas()` | Las 9 reglas de `cleaning_rules.json`, en orden | El viaje que cumple una regla se excluye y se registra con `regla_excluyente` |
| Preparar | `preparar()` | Columnas y tipos acordados | Si un viaje conservado no tiene estación en el catálogo, se detiene |
| Guardar | `to_csv()` | Sin índice; `listos`, `excluidos` y `controles` comprimidos (`.csv.gz`) | Si los conteos no cuadran, se detiene antes de guardar |

**Salida `listos`:** una fila por viaje conservado con `bici`, `genero`, `edad` (entero), `estacion_retiro`, `nombre_retiro`, `lat_retiro`, `lon_retiro`, `estacion_arribo`, `nombre_arribo`, `lat_arribo`, `lon_arribo`, `fecha_hora_retiro`, `fecha_hora_arribo`, `duracion_min`, `dia_semana` y `hora`. Un CSV no guarda tipos: habrá que declararlos al crear la tabla en PostgreSQL (unidad 3).

**Cambiar una regla:** basta con editar su umbral en `scripts/cleaning_rules.json` y volver a ejecutar.

## 4. Reglas de negocio

Las reglas se aplican en orden fijo. Cada una solo cuenta los viajes que no excluyó una regla anterior, por eso los porcentajes no son independientes. `controles/` guarda además, para cada viaje, si cumple la condición de cada regla sin importar el orden.

| # | Regla (`id`) | Transformación | Por qué existe | Excluidos | % del total |
|---|---|---|---|---|---|
| 1 | Arribo fuera del mes (`arrival_outside_period`) | Comparar la fecha de arribo con el mes del archivo | La fuente se corta por fecha de arribo | 0 | 0 % |
| 2 | Estación temporal (`temporary_stations`) | Patrón `^Temporal \d+$` en retiro o arribo | Infraestructura transitoria del Mundial 2026, fuera del catálogo permanente | 1,326 | 0.01 % |
| 3 | Estación de taller (`workshop_bikes`) | Código `1000` en retiro o arribo | Entradas y salidas del taller no son viajes de usuario | 407 | < 0.01 % |
| 4 | Edad faltante (`missing_age`) | Edad vacía | Sin edad no se puede clasificar por rango | 440 | < 0.01 % |
| 5 | Menores de 18 (`minor_users`) | Edad < 18 | No corresponden al perfil de usuario esperado | 6,668 | 0.05 % |
| 6 | Mayores de 99 (`over_99_users`) | Edad > 99 | Control de errores de captura | 28 | < 0.01 % |
| 7 | Duración menor a 1 min (`short_trip`) | `duracion_min` < 1 | Retiros fallidos o errores del sistema | 1,677 | 0.01 % |
| 8 | Duración > 45 min, lunes a jueves (`long_trip_weekday`) | `duracion_min` > 45 y retiro de lunes a jueves | Criterio del equipo, pendiente de validar con el área operativa | 110,746 | 0.80 % |
| 9 | Duración > 60 min, viernes a domingo (`long_trip_weekend`) | `duracion_min` > 60 y retiro de viernes a domingo | Criterio del equipo, pendiente de validar con el área operativa | 49,994 | 0.36 % |
| | **Total** | | | **171,286** | **1.23 %** |

Ahora las dos reglas de duración máxima explican el 94 % de lo excluido (160,740 viajes). Las reglas 7 a 9 excluyen más viajes que en el avance 2 porque antes una parte de esos viajes ya la había excluido «origen igual a destino».

## 5. Conciliación de registros

`conciliacion.csv` tiene una fila por mes, una columna por regla y el total. El código detiene la ejecución si no se cumple **leídos = repetidas + excluidos + conservados**, o si la suma de las 9 reglas no es igual a los excluidos. `listos` deriva de los conservados y no se suma otra vez.

| Mes | Leídos | Repetidas | Excluidos | Conservados | % conservado |
|---|---|---|---|---|---|
| Enero | 1,525,302 | 0 | 16,729 | 1,508,573 | 98.90 |
| Febrero | 1,528,610 | 0 | 17,797 | 1,510,813 | 98.84 |
| Marzo | 1,653,373 | 0 | 19,936 | 1,633,437 | 98.79 |
| Abril | 1,594,967 | 0 | 21,300 | 1,573,667 | 98.66 |
| Mayo | 1,615,360 | 0 | 19,893 | 1,595,467 | 98.77 |
| Junio | 1,494,265 | 0 | 21,364 | 1,472,901 | 98.57 |
| Julio | 1,493,484 | 0 | 17,695 | 1,475,789 | 98.82 |
| Agosto | 1,473,683 | 0 | 18,363 | 1,455,320 | 98.75 |
| Septiembre | 1,498,934 | 0 | 18,209 | 1,480,725 | 98.79 |
| **Total** | **13,877,978** | **0** | **171,286** | **13,706,692** | **98.77** |

**13,877,978 = 0 + 171,286 + 13,706,692.** Los conteos de las 9 reglas suman exactamente 171,286. Además, la clave Bici + fecha y hora de retiro no se repite entre los viajes conservados de los 9 archivos. Cada viaje excluido está en `excluidos/` con la columna `regla_excluyente`.

## 6. Análisis estadístico descriptivo (Nota 10)

Las cinco medidas se calculan sobre los **13,706,692 viajes conservados**. Los resultados completos están en `estadistica/`: CSV, `resultados.json` y cinco gráficas.

| # | Pregunta analítica | Variable y medida | Por qué esa medida | Resultado |
|---|---|---|---|---|
| M1 | ¿Qué estaciones concentran más y menos viajes? | Estación de retiro: frecuencia, porcentaje y media y desviación estándar de los viajes diarios | La estación es categórica: se cuenta. La media diaria con su desviación compara nivel y estabilidad | Máximo `271-272` con 93,101 (0.68 %). Mínimo `665` con 2,483 (0.018 %) |
| M2 | ¿Cómo varía el uso por hora y por día? | Hora y día de retiro: porcentaje de viajes | Comparar momentos del día y de la semana | 16 a 19 h: 28.5 %. 18 h: 8.0 %. 8 h: 7.5 %. Lunes a viernes: 79.8 % |
| M3 | ¿Qué rutas tienen mayor y menor afluencia? | Par origen–destino: frecuencia | La ruta es una combinación de dos categorías | 338,165 rutas distintas. Máximo 621 → 618 con 6,055 (0.044 %) |
| M4 | ¿Cambia el horario según la edad? | Grupo de edad por hora: % dentro del grupo | Normalizar por grupo permite comparar grupos de tamaño distinto | Pico: 18 a 44 años a las 18 h, 45 a 59 a las 8 h, 60 y más a las 13 h |
| M5 | ¿Cuánto dura un viaje típico? | Duración: media, mediana, desviación estándar, percentiles y regla de 1.5 RIC | La duración es asimétrica: se compara la media con la mediana | Mediana 11.8 min, media 14.6, desviación 9.9, P10 4.6, P90 29.4 |

**M1. Estaciones.** El uso está concentrado, con una cola larga. La estación más usada (`271-272`) tiene unas 37 veces los viajes de la menos usada (`665`). El 10 % de las estaciones con más retiros (68 de 677) concentra el 23.7 % de los viajes. En promedio, `271-272` registra 340 retiros diarios (desviación de 135), contra 9.1 diarios (desviación de 4.9) en `665`. La estación típica tiene una media de 64 retiros por día. Las cinco menos usadas tienen códigos del 662 al 687. Falta validar si son estaciones recientes, lo que explicaría su menor uso.

**M2. Hora y día.** Entre las 16 y las 19 h ocurren 3.90 millones de viajes (28.5 %), con el máximo a las 18 h (1.09 millones, 8.0 %). Hay otro pico a las 8 h (7.5 %). Corresponden a horas de entrada y salida. De lunes a viernes se hacen 10.93 millones de viajes (79.8 %) y en sábado y domingo 2.77 millones (20.2 %). Martes a jueves son los días con más uso (16.3 % a 16.6 % cada uno).

**M3. Rutas.** El uso está muy distribuido: la ruta con más viajes (621 → 618, 6,055 viajes) es apenas el 0.04 % del total. Las 100 rutas más frecuentes suman solo el 2.1 %, y la ruta típica tiene 10 viajes en 9 meses. El par 621 ↔ 618 aparece en ambos sentidos entre las cinco rutas principales. Como ahora se conservan los viajes circulares, 15 de las 200 rutas más frecuentes empiezan y terminan en la misma estación. Para analizar desplazamientos entre dos puntos hay que filtrarlas.

**M4. Tipos de usuario.** Las personas de 18 a 44 años tienen su pico a las 18 h, las de 45 a 59 a las 8 h y las de 60 años o más a las 13 h. Por número de viajes: 18 a 29 años, 4.75 millones; 30 a 44, 6.86 millones; 45 a 59, 1.77 millones; 60 y más, 0.33 millones.

**M5. Duración.** La mediana es de 11.8 min (Q1 = 7.1, Q3 = 19.7). La media (14.6 min) es mayor que la mediana porque la distribución tiene una cola de viajes largos, así que la mediana describe mejor el viaje típico. En sábado y domingo los viajes son más largos y más dispersos (mediana de 12.9 min y desviación de 11.5) que de lunes a viernes (11.6 y 9.4). La regla de 1.5 RIC marca como atípicos los viajes de más de 38.5 min (428,099 viajes conservados). Es un criterio estadístico, no una regla del servicio: por eso no se usa para excluir.

**Respuesta preliminar a la pregunta principal.** Entre estaciones, el uso está concentrado en pocas de ellas. En el tiempo, se concentra de lunes a viernes y en los picos de las 8 h y de 16 a 19 h. El horario cambia con la edad. Para la operación, conviene reforzar la disponibilidad de bicicletas en las estaciones de mayor demanda antes de esos picos. La parte territorial es parcial: ya están las coordenadas de las 677 estaciones, pero el cruce con alcaldías y con la demografía de cada zona está pendiente. Estas medidas describen lo observado entre enero y septiembre de 2026. No prueban por qué una estación se usa más.

## 7. Bitácora automática (Nota 11)

`anotar()` conserva los campos de la Nota 11 (`fecha`, `archivo`, `paso`, `filas_antes`, `filas_despues`, `detalle`) y agrega `responsable`, `regla`, `resultado` y `observaciones`. Por cada mes registra extraer, retirar repetidas, normalizar, integrar, **cada una de las 9 reglas** (filas antes y después), preparar y guardar. Al final registra la conciliación global, la estadística y la comprobación de reproducibilidad: 141 renglones en total. Las reglas de duración máxima quedan como «Con observaciones» porque su umbral está pendiente de validar. El archivo se exporta solo a la carpeta de la ejecución y a `bitacora/bitacora.csv`, y no se edita a mano.

La bitácora breve del equipo (tareas, responsables y retroalimentación) está en `bitacora/bitacora_equipo.md`.

## 8. Reproducibilidad

1. Con Python 3.10 o superior: `pip install -r requirements.txt`.
2. Desde la raíz: `python src/etl_ecobici.py`. Tarda unos 7 minutos con los 9 meses en una computadora con 16 GB de RAM. Para probar con un solo mes: `--meses 09`.
3. Para comprobar la reproducibilidad: `python src/etl_ecobici.py --comparar_con data/processed/avance3/<ejecucion_anterior>`. El script compara la huella SHA-256 de `listos` de cada mes con la de la ejecución anterior.

**Resultado:** el proceso se ejecutó dos veces desde los crudos y la tabla preparada fue idéntica en los 9 meses (paso `reproducibilidad` de la bitácora). Solo cambian la fecha de la bitácora y el nombre de la carpeta.

## 9. Limitaciones y pendientes

- **Reglas de duración máxima.** Afectan al 1.16 % de los viajes y su umbral es un criterio del equipo, pendiente de validar con el área operativa. El equipo también discutió aplicar los 45 min de lunes a viernes; se mantiene lunes a jueves.
- **Género «?».** Cerca del 3 % de los viajes conservados tiene género «?». Se conservan, pero cualquier análisis por género debe filtrarlos.
- **Viajes circulares.** Cerca del 2.7 % de los viajes empieza y termina en la misma estación. Ahora se conservan: cuentan como uso de la estación, pero hay que filtrarlos para analizar rutas entre dos puntos.
- **Códigos compuestos.** Hay 12 códigos como `271-272` que se tratan como una sola estación, porque así están en el catálogo.
- **Catálogo.** Es una sola versión, de noviembre de 2026.
- **Territorio.** Falta el cruce con alcaldías y con la demografía (Censo 2020 por AGEB). Las coordenadas ya están en `listos`.
- **Tamaño.** `listos/` pesa unos 600 MB comprimidos. Se puede regenerar con el script.
- **Siguiente etapa.** Carga a PostgreSQL en un modelo dimensional y reportes en Power BI.
