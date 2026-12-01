# BI_Ecobici2026 · Patrones de uso y comportamiento territorial de Ecobici CDMX

**Equipo LOS CAMPECHANOS** · Inteligencia de Negocios, semestre 2026-2 · UACM
Carlos Josafat Fragoso Palma · Edson Joel Carrera Ávila · Francisco Javier García Rojas

**Pregunta de negocio:** ¿Cómo varía el uso de Ecobici entre las estaciones y zonas donde opera el sistema, y qué características presentan los lugares con mayor y menor utilización? La información está pensada para la Dirección de Movilidad Sostenible de SEMOVI.

Este README explica, paso a paso, cómo ejecutar el ETL del Avance 3 (`src/etl_ecobici.py`), qué genera y cómo comprobar que los conteos cuadran.

---

## Qué hace el script en una sola ejecución

1. **Extraer:** lee las reglas, el catálogo de estaciones y cada archivo mensual de viajes.
2. **Retirar repetidas:** quita filas exactamente iguales.
3. **Normalizar:** convierte fechas y horas, calcula la duración en minutos y la edad numérica.
4. **Integrar:** une cada viaje con el catálogo GBFS por `short_name` (una vez para la estación de retiro y otra para la de arribo). Es un left join muchos a uno, así que el número de filas no cambia.
5. **Aplicar las 9 reglas** de `scripts/cleaning_rules.json`, en orden. Cada viaje queda excluido por la primera regla que cumple.
6. **Preparar:** agrega a los viajes conservados las variables de análisis (hora, día, tipo de día, grupo de edad, ruta y banderas).
7. **Guardar:** escribe listos, excluidos, repetidas y controles, y la huella SHA-256 de cada mes.
8. **Conciliar:** comprueba por mes y en total que leídos = repetidas + excluidos + conservados.
9. **Estadística descriptiva:** estaciones, hora y día, rutas, edad por hora y duración, con tablas y gráficas.
10. **Bitácora:** cada paso queda registrado con `anotar()` en `bitacora.csv`.

---

## Paso 1. Requisitos

- **Python 3.10 o superior.** Para revisar tu versión usa `python --version`. En algunas computadoras el comando es `python3`.
- **RAM:** con los 9 meses se recomiendan 16 GB. Si tu equipo tiene menos, procesa un mes a la vez (ver el paso 4).
- **Espacio en disco:** unos 900 MB para los datos crudos y unos 700 MB por cada ejecución completa.

## Paso 2. Instalar las librerías

Abre una terminal en la carpeta raíz del repositorio (donde está este README) y ejecuta:

```bash
pip install -r requirements.txt
```

Esto instala `pandas`, `numpy` y `matplotlib`.

**Opcional:** si quieres que las librerías queden aparte del resto de tu computadora, crea primero un entorno virtual.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS o Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

## Paso 3. Colocar los datos

El script busca los archivos en estas rutas, siempre relativas a la raíz del repositorio:

```
BI_Ecobici2026/
├── data/
│   └── raw/
│       ├── trips/
│       │   ├── viajes_ecobici_2026_01.csv
│       │   ├── viajes_ecobici_2026_02.csv
│       │   └── ... hasta viajes_ecobici_2026_09.csv
│       └── stations/
│           └── station_information.json
├── scripts/
│   └── cleaning_rules.json
└── src/
    └── etl_ecobici.py
```

| Archivo | De dónde sale | Qué debe cumplir |
|---|---|---|
| `data/raw/trips/viajes_ecobici_2026_MM.csv` | Portal de datos abiertos de Ecobici: https://ecobici.cdmx.gob.mx/datos-abiertos/ | El nombre debe ser `viajes_ecobici_AAAA_MM.csv`, por ejemplo `viajes_ecobici_2026_09.csv`. El script solo lee los archivos con ese nombre. Debe tener exactamente estas 9 columnas: `Genero_Usuario, Edad_Usuario, Bici, Ciclo_Estacion_Retiro, Fecha_Retiro, Hora_Retiro, Ciclo_EstacionArribo, Fecha_Arribo, Hora_Arribo`. Las fechas van como `dd/mm/aaaa` y las horas como `hh:mm:ss`. |
| `data/raw/stations/station_information.json` | API GBFS de Ecobici, recurso `station_information` | Debe incluir `data.stations` con `short_name` único. Usamos la versión del 8 de noviembre de 2026, con 677 estaciones. |
| `scripts/cleaning_rules.json` | Ya viene en el repositorio | Las 9 reglas, en el orden en que se aplican. |

Los archivos de `data/raw/` no se modifican: el script solo los lee.

## Paso 4. Ejecutar

Todos los comandos se ejecutan **desde la raíz del repositorio**.

### a) Prueba rápida con un solo mes (recomendado la primera vez)

```bash
python src/etl_ecobici.py --meses 09
```

Tarda alrededor de 1 minuto. Sirve para comprobar que todo está bien instalado antes de procesar el año completo.

### b) Ejecución completa (enero a septiembre)

```bash
python src/etl_ecobici.py
```

Tarda alrededor de 7 minutos.

### c) Varios meses específicos

```bash
python src/etl_ecobici.py --meses 01 02 03
```

### d) Solo la limpieza, sin la estadística ni las gráficas

```bash
python src/etl_ecobici.py --sin_estadistica
```

### e) Comprobar reproducibilidad contra una ejecución anterior

```bash
python src/etl_ecobici.py --comparar_con data/processed/avance3/ejecucion_20261123_053034
```

Cambia el nombre de la carpeta por el de tu ejecución anterior. El script compara la huella SHA-256 de los viajes listos de cada mes con la de esa ejecución.

### Resumen de opciones

| Opción | Qué hace | Ejemplo |
|---|---|---|
| *(ninguna)* | Procesa todos los archivos de `data/raw/trips/` | `python src/etl_ecobici.py` |
| `--meses MM [MM ...]` | Procesa solo esos meses | `--meses 09` |
| `--reglas RUTA` | Usa otro archivo de reglas, por ejemplo para probar un umbral | `--reglas scripts/reglas_prueba.json` |
| `--comparar_con CARPETA` | Compara las huellas con una ejecución anterior | `--comparar_con data/processed/avance3/ejecucion_...` |
| `--sin_estadistica` | Omite la estadística descriptiva y las gráficas | `--sin_estadistica` |

Para ver la ayuda en la terminal usa `python src/etl_ecobici.py --help`.

## Paso 5. Leer lo que aparece en la terminal

Por cada mes se imprime una línea `[OK]` con la cuenta del mes:

```
[OK] viajes_ecobici_2026_09.csv: 1,498,934 leídos = 0 repetidas + 18,209 excluidos + 1,480,725 conservados
```

Si usaste `--comparar_con`, también aparece:

```
Reproducibilidad: 9 de 9 meses idénticos
```

Al final se indica dónde quedaron los resultados:

```
Salidas en: .../data/processed/avance3/ejecucion_AAAAMMDD_HHMMSS
```

Si algo no cuadra, el script **se detiene con un error** y no muestra la línea `[OK]` de ese mes. Consulta el paso 8.

## Paso 6. Revisar las salidas

Cada ejecución crea una carpeta nueva con la fecha y la hora, para no borrar las anteriores:

```
data/processed/avance3/ejecucion_AAAAMMDD_HHMMSS/
├── listos/              viajes_listos_2026_MM.csv.gz
├── excluidos/           viajes_excluidos_2026_MM.csv.gz
├── repetidas/           filas duplicadas retiradas
├── controles/           controles_2026_MM.csv.gz
├── estadistica/         tablas CSV, resultados.json y gráficas PNG
├── conciliacion.csv
├── huellas_listos.json
└── bitacora.csv
```

| Salida | Qué contiene | Valor con los 9 meses |
|---|---|---|
| `listos/` | Viajes conservados, integrados con el catálogo (nombre, latitud, longitud y capacidad de cada estación) y con las variables de análisis | 13,706,692 viajes |
| `excluidos/` | Viajes excluidos. La columna `regla_excluyente` dice qué regla los sacó | 171,286 viajes |
| `repetidas/` | Copias exactas retiradas antes de aplicar las reglas | 0 en 2026 |
| `controles/` | Una columna 1/0 por regla y por viaje: indica si el viaje cumple la condición, sin importar el orden. Sirve para ver cuántos viajes caen en más de una regla | Una fila por viaje leído |
| `conciliacion.csv` | Una fila por mes y una fila `total`: leídos, repetidas, excluidos, conservados, % conservado, excluidos por regla y huella | Ver el paso 7 |
| `huellas_listos.json` | La huella SHA-256 de los listos de cada mes | Para `--comparar_con` |
| `bitacora.csv` | Bitácora automática: fecha, archivo, paso, filas antes y después, detalle, responsable, regla, resultado y observaciones | 141 filas en la ejecución completa |
| `estadistica/` | `m1_estaciones.csv`, `m2_hora.csv`, `m2_dia.csv`, `m3_rutas_top200.csv`, `m4_edad_hora.csv`, `m5_duracion_tipo_dia.csv`, `resultados.json` y las gráficas `fig_*.png` | Se interpretan en la sección 6 del informe |

La bitácora de la última ejecución también se copia a `bitacora/bitacora.csv`.

Los `.csv.gz` se abren directamente con pandas (`pd.read_csv("archivo.csv.gz")`). En Excel primero hay que descomprimirlos con 7-Zip o WinRAR. Los listos pesan unos 600 MB comprimidos, así que conviene abrirlos con pandas y no con Excel.

## Paso 7. Comprobar que los conteos cuadran

El script ya hace estas revisiones y se detiene si fallan. Aun así, conviene verlas a mano para el informe y la exposición.

**1. La cuenta por mes.** En cada fila de `conciliacion.csv` debe cumplirse:

```
leidos = repetidas + excluidos + conservados
```

**2. La suma de las reglas.** La suma de las columnas `excl_*` de un mes debe ser igual a su columna `excluidos`. Esto pasa porque cada viaje se cuenta en una sola regla, la primera que cumple.

**3. El total.** La fila `total` de la ejecución completa debe dar:

| leídos | repetidas | excluidos | conservados | % conservado |
|---|---|---|---|---|
| 13,877,978 | 0 | 171,286 | 13,706,692 | 98.77 % |

Excluidos por regla, en el orden en que se aplican:

| # | Regla | Excluidos |
|---|---|---|
| 1 | `arrival_outside_period`: arribo fuera del mes del archivo | 0 |
| 2 | `temporary_stations`: estación temporal (Copa Mundial 2026) | 1,326 |
| 3 | `workshop_bikes`: taller de mantenimiento (estación 1000) | 407 |
| 4 | `missing_age`: sin edad | 440 |
| 5 | `minor_users`: menor de 18 años | 6,668 |
| 6 | `over_99_users`: mayor de 99 años | 28 |
| 7 | `short_trip`: menos de 1 minuto | 1,677 |
| 8 | `long_trip_weekday`: más de 45 minutos, de lunes a jueves | 110,746 |
| 9 | `long_trip_weekend`: más de 60 minutos, de viernes a domingo | 49,994 |
| | **Total** | **171,286** |

**4. Revisión rápida con Python.** Para comprobarlo con un comando:

```bash
python -c "import pandas as pd; c = pd.read_csv('data/processed/avance3/ejecucion_AAAAMMDD_HHMMSS/conciliacion.csv'); r = [x for x in c if x.startswith('excl_')]; print((c.leidos == c.repetidas + c.excluidos + c.conservados).all(), (c[r].sum(axis=1) == c.excluidos).all())"
```

Debe imprimir `True True`.

**5. La bitácora.** En `bitacora.csv`, la columna `resultado` dice `Correcto` o `Con observaciones`. `Con observaciones` no es un error: marca avisos que se deben leer. En la ejecución completa son 25 filas, que corresponden a dos tipos de aviso:

- La unión con el catálogo dejó viajes sin estación porque eran del taller (1000) o de estaciones temporales. Las reglas 2 y 3 los excluyen después.
- Las dos reglas de viaje largo tienen un umbral que falta validar con el área operativa.

Para cada regla, `filas_antes - filas_despues` es el número de viajes que excluyó.

**6. La reproducibilidad.** Si ejecutas dos veces con los mismos datos y usas `--comparar_con`, debe salir `9 de 9 meses idénticos`.

## Paso 8. Errores comunes

| Mensaje | Causa | Solución |
|---|---|---|
| `No hay archivos de viajes en data/raw/trips` | Los CSV no están en esa carpeta o tienen otro nombre | Revisa el paso 3. Ejecuta desde la raíz del repositorio. |
| `el nombre no contiene AAAA_MM` | El archivo se renombró, por ejemplo `septiembre.csv` | Renómbralo a `viajes_ecobici_2026_09.csv`. |
| `columnas inesperadas [...]` | El CSV tiene columnas distintas a las 9 esperadas | Descarga de nuevo el archivo del portal. No lo abras ni lo guardes en Excel, porque puede cambiar el formato. |
| `fechas u horas no válidas` | Hay fechas que no siguen `dd/mm/aaaa hh:mm:ss` | Revisa la fuente. Suele pasar cuando Excel reformatea las fechas. |
| `El catálogo tiene short_name repetidos` | El JSON de estaciones está alterado o es de otra fuente | Descarga de nuevo `station_information.json`. |
| `Hay viajes conservados sin estación en el catálogo` | Apareció una estación que no está en el catálogo | Actualiza el catálogo, o agrega una regla para esos casos. |
| `Reglas retiradas en el avance 3 siguen en el archivo` | Se volvieron a poner `unknown_gender` o `same_origin_destination` | Quítalas de `cleaning_rules.json`: el equipo las retiró en el Avance 3. |
| `los conteos no cuadran` o `La conciliación global no cuadra` | Algo se perdió o se duplicó en el proceso | No uses esas salidas. Revisa la bitácora para ver en qué paso cambió el conteo. |
| `MemoryError` o la computadora se congela | Falta RAM para los 9 meses | Procesa por partes, por ejemplo `--meses 01 02 03`, luego `--meses 04 05 06`, y así. |
| `ModuleNotFoundError: No module named 'pandas'` | Faltan las librerías | Repite el paso 2. Si usas un entorno virtual, actívalo antes. |

## Paso 9. Cambiar o probar una regla

Las reglas no están escritas en el código. Están en `scripts/cleaning_rules.json` y se aplican en el orden del archivo. Por ejemplo, para que los viajes largos entre semana se corten en 50 minutos en vez de 45, cambia `"value": 45` por `"value": 50` en la regla `long_trip_weekday`:

```json
{
  "id": "long_trip_weekday",
  "field": "duracion_min",
  "operator": "gt",
  "value": 45,
  "days": [0, 1, 2, 3],
  "description": "Excluir viajes mayores de 45 minutos de lunes a jueves."
}
```

- `field`: la columna que se revisa: `edad`, `duracion_min` o `genero`.
- `operator`: la comparación. `lt` es menor que, `gt` es mayor que e `is_null` es vacío. También están `outside_period`, `station_pattern` y `station_equals`.
- `days`: los días de la semana del retiro, de 0 (lunes) a 6 (domingo).

Para probar sin tocar el archivo oficial, copia el archivo a `scripts/reglas_prueba.json`, edita la copia y ejecuta:

```bash
python src/etl_ecobici.py --meses 09 --reglas scripts/reglas_prueba.json
```

Si cambias una regla, actualiza también la tabla del informe (`docs/avance3/informe_avance3.md`) y la bitácora del equipo (`bitacora/bitacora_equipo.md`).

---

## Organización del repositorio

- `src/`: ETL del Avance 3 (`etl_ecobici.py`).
- `scripts/`: reglas (`cleaning_rules.json`) y scripts del Avance 2 (limpieza por lotes y filtrado del catálogo).
- `notebooks/`: notebook del Avance 2.
- `data/raw/`: datos originales, que no se modifican. `data/processed/`: salidas preparadas.
- `bitacora/`: `bitacora.csv` (automática) y `bitacora_equipo.md` (tareas y responsables).
- `docs/`: informes. Avance 3: `docs/avance3/informe_avance3.md`.
- `presentacion/`: diapositivas de cada avance.
- `requirements.txt`: librerías de Python necesarias.
