# BI_Ecobici2026 · Uso de Ecobici CDMX por estación, horario, ruta y perfil

**Equipo Los Campechanos** · Inteligencia de Negocios, semestre 2026-2 · UACM
Carlos Josafat Fragoso Palma · Edson Joel Carrera Ávila · Francisco Javier García Rojas

Este README es el documento principal del entregable final. Explica el problema, cómo se llega desde los datos abiertos hasta el informe de Power BI, qué indicadores se usan, cómo se validaron, qué encontramos y qué límites tiene.

## 1. Problema, usuario y decisión

| Elemento | Descripción |
|---|---|
| Problema | Ecobici tiene 677 estaciones, pero el uso no es parejo: hay estaciones, horarios y rutas muy cargados y otros casi sin viajes. Sin medirlo, la operación (rebalanceo, mantenimiento, expansión) se planea a ciegas. |
| Usuario del informe | Dirección de Movilidad Sostenible de SEMOVI, área que planea la operación y crecimiento de Ecobici. |
| Decisión que apoya | Dónde y cuándo reforzar la operación: qué estaciones y rutas priorizar y en qué horarios. |
| Fuente | 9 archivos mensuales de viajes de datos abiertos de Ecobici (enero a septiembre de 2026) y el catálogo GBFS `station_information` (677 estaciones). |
| Alcance | 13,706,692 viajes válidos de 13,877,978 recibidos (98.77 %). Retiros del 31 de diciembre de 2025 al 30 de septiembre de 2026. |

## 2. Preguntas del proyecto

- **Principal:** ¿Cómo varía el uso de Ecobici entre las estaciones y zonas donde actualmente opera el sistema, y qué características demográficas y territoriales presentan los lugares con mayor y menor utilización?
- **Secundaria 1:** ¿Qué estaciones concentran más y menos viajes y cómo varía su uso por día, hora y periodo?
- **Secundaria 2:** ¿Qué rutas tienen mayor y menor afluencia?
- **Secundaria 3:** ¿Qué patrones resultan de mayor interés para los diferentes tipos de usuario del sistema Ecobici?

La parte "territorial y demográfica" de la pregunta principal sólo se puede contestar en parte: los datos no traen la alcaldía ni la colonia de cada estación y no hay datos de población por zona. Por eso la zona se analiza con el mapa de coordenadas y el perfil con género y edad de quien viaja (ver limitaciones).

## 3. Recorrido de los datos

```
data/raw/trips/*.csv  ->  src/etl_ecobici.py  ->  viajes_listos_2026_MM.csv.gz
                                                      |
                                               src/cargar_bd.py
                                                      |
                          PostgreSQL ecobici_bi:  stg  ->  nucleo  ->  bi (estrella)
                                                                         |
                                                       Power BI: powerbi/Ecobici_Dashboard
```

| Etapa | Archivo | Entrada | Salida | Conteo |
|---|---|---|---|---|
| Fuente | `data/raw/trips/` | Datos abiertos Ecobici | 9 CSV | 13,877,978 viajes |
| ETL (Python) | `src/etl_ecobici.py` y `scripts/cleaning_rules.json` | CSV crudos y catálogo | `data/processed/avance3/ejecucion_*/listos/` | 13,706,692 válidos, 171,286 excluidos |
| Estructura | `sql/01_crear_estructura.sql` | Base `ecobici_bi` vacía | Esquemas `stg`, `nucleo`, `bi` y 8 tablas | 8 tablas |
| Carga | `src/cargar_bd.py` | Archivos listos | `nucleo.viaje` | 13,706,692 |
| Modelo estrella | `sql/02_cargar_bi.sql` | `nucleo` | `bi.hecho_viaje` y 4 dimensiones | 13,706,692 |
| Consultas | `sql/03_consultas_analiticas.sql` | `bi` | Respuestas a las preguntas | 14 consultas |
| Controles | `sql/04_controles.sql` | `nucleo` y `bi` | Conteos entre etapas y validación SQL contra DAX | 12 consultas |
| Informe | `powerbi/Ecobici_Dashboard/Ecobici_Dashboard.pbip` | `bi` | 6 páginas, 24 medidas | 13,706,692 |

La conciliación del ETL por mes está en `data/processed/avance3/ejecucion_20261130_195256/conciliacion.csv` y la de la carga a la base en `data/processed/bd/bitacora_carga.csv`.

## 4. Cómo reproducir todo

Requisitos: Python 3.10 o superior, PostgreSQL 17 con pgAdmin 4 y Power BI Desktop (Windows).

1. **Instalar librerías de Python**

   ```bash
   pip install -r requirements.txt
   pip install "psycopg[binary]"
   ```

2. **Correr el ETL** desde la raíz del repositorio. Tarda unos 7 minutos y crea una carpeta `data/processed/avance3/ejecucion_<fecha_hora>/`. La guía completa está en `docs/avance3/como_ejecutar_etl.md`.

   ```bash
   python src/etl_ecobici.py
   ```

3. **Crear la base.** En pgAdmin crear la base `ecobici_bi`, abrir Query Tool y ejecutar `sql/01_crear_estructura.sql`. Al final deben salir 8 tablas.

4. **Cargar los viajes.** Toma la ejecución más reciente del ETL. Pide la contraseña de `postgres` en pantalla (o la toma de la variable `PGPASSWORD`). Tarda más de una hora.

   ```bash
   python src/cargar_bd.py
   ```

5. **Llenar el modelo estrella.** En Query Tool ejecutar `sql/02_cargar_bi.sql`. La última consulta muestra los viajes por mes.

6. **Consultas y controles.** Ejecutar `sql/03_consultas_analiticas.sql` y `sql/04_controles.sql`. Los resultados esperados están en `docs/final/indicadores_y_validacion.md`.

7. **Abrir el informe.** Abrir `powerbi/Ecobici_Dashboard/Ecobici_Dashboard.pbip` con Power BI Desktop, dar clic en Inicio > Actualizar y escribir usuario `postgres` y su contraseña (tipo "Base de datos"). Si el servidor no es `localhost` o la base tiene otro nombre: Inicio > Transformar datos > Editar parámetros. Más detalle en `powerbi/Ecobici_Dashboard/LEEME.txt`.

Ningún archivo del repositorio guarda contraseñas.

**Archivos grandes.** Los CSV crudos sí están en `data/raw/trips/`. Los archivos `*.csv.gz` que genera el ETL (listos, excluidos y controles, unos 700 MB por ejecución) no se suben al repositorio (`.gitignore`) porque se regeneran con el paso 2. El informe se entrega como proyecto PBIP (texto) porque un PBIX con 13.7 millones de filas importadas pasa el límite de 100 MB de GitHub; en `powerbi/Ecobici_Dashboard.pdf` está la exportación del informe como respaldo.

## 5. Modelo dimensional

- **Proceso:** préstamo de una bicicleta. **Granularidad:** una fila de `bi.hecho_viaje` es un viaje.
- **Dimensiones:** `dim_fecha` (fecha de retiro), `dim_hora` (hora de retiro y franja), `dim_estacion` (usada dos veces: retiro y arribo), `dim_perfil` (género, edad y grupo de edad).
- **Medidas base:** conteo de viajes y `duracion_min`. La bici es dimensión degenerada en el hecho.
- Todas las relaciones son de uno a muchos de la dimensión al hecho, con filtro en una sola dirección.

Diagrama, tipos, llaves y diccionario completo: `docs/final/diccionario_datos.md`.
Conexión, pasos de Power Query, relaciones y páginas del informe: `docs/final/power_query_y_modelo.md`.

## 6. Indicadores

Las 24 medidas DAX están en la tabla `_Medidas`. Las principales:

| Indicador | Fórmula | Unidad | Pregunta |
|---|---|---|---|
| Viajes | `COUNTROWS('Hecho viaje')` | viajes | Todas |
| % del total | `DIVIDE([Viajes], CALCULATE([Viajes], ALLSELECTED()))` | % | Principal, Sec. 1 |
| Viajes por día | `DIVIDE([Viajes], [Días del periodo])` | viajes por día | Sec. 1 |
| % fin de semana | `DIVIDE([Viajes fin de semana], [Viajes])` | % | Sec. 1 |
| % hora pico tarde | `DIVIDE([Viajes hora pico tarde], [Viajes])` (16 a 19 h) | % | Sec. 1 |
| Rutas distintas | `DISTINCTCOUNT('Hecho viaje'[Ruta])` | rutas | Sec. 2 |
| Duración mediana (min) | `MEDIAN('Hecho viaje'[duracion_min])` | minutos | Sec. 1 y 3 |
| % viajes de mujeres | `DIVIDE(CALCULATE([Viajes], Perfil[genero] = "F"), [Viajes])` | % | Sec. 3 |
| % dentro del grupo | `DIVIDE([Viajes], CALCULATE([Viajes], ALLSELECTED(Hora)))` | % | Sec. 3 |

El registro completo (fórmula, unidad, filtros, denominador, control SQL y resultado) está en `docs/final/indicadores_y_validacion.md`.

## 7. Validación

Cada indicador importante tiene una consulta SQL independiente en `sql/04_controles.sql`. Sin filtros, SQL y Power BI dan lo mismo: 13,706,692 viajes, mediana de 11.82 min, 27.79 % de viajes de mujeres, edad promedio de 34.7 años, 7,468 bicis distintas, 20.24 % en fin de semana y 28.47 % de 16 a 19 h. También se comparan un segmento (fin de semana: 2,774,498 viajes, mediana 12.88), una combinación de filtros (fin de semana y noche: 591,740 viajes, mediana 12.40) y una estación (271-272: 93,101 viajes, 21.15 % mujeres). Las pruebas de interacción y las discrepancias que se corrigieron están en el mismo documento.

## 8. Hallazgos

Todos los números son de enero a septiembre de 2026 y se cuentan en viajes, no en personas.

1. **El uso está concentrado en pocas estaciones.** El 10 % de las estaciones (68 de 677) junta el 23.73 % de los viajes. La más usada, CE-271-272 Jesús García - Carlos J. Meneses, tiene 93,101 viajes (unos 340 por día) y es 37.5 veces la menos usada, CE-665 (2,483 viajes). Las estaciones con más viajes están en la zona central (Buenavista, Santa María la Ribera, Reforma, Roma-Condesa y Polanco). De las 10 con menos viajes, 9 tienen códigos del 662 al 707.
2. **El uso es de traslado laboral.** El 79.76 % de los viajes es de lunes a viernes. El 28.47 % se hace de 16 a 19 h, la hora con más viajes es las 18 h (7.98 %) y hay un segundo pico a las 8 h. En fin de semana desaparecen esos picos y el uso se concentra al mediodía.
3. **Las rutas están muy repartidas.** Hay 338,165 rutas distintas (pares retiro → arribo); la mediana es de 10 viajes por ruta y unas 43 mil rutas tienen un solo viaje. La ruta más usada es 621 → 618 con 6,055 viajes, y varias de las primeras rutas son de ida y vuelta entre las mismas dos estaciones (621 ↔ 618, 494 ↔ 486).
4. **El perfil de quien viaja.** El 27.79 % de los viajes los hacen mujeres. La edad promedio es de 34.7 años y la mitad de los viajes (6,859,373) son de personas de 30 a 44 años. Las personas de 18 a 44 años tienen su pico a las 18 h, las de 45 a 59 a las 8 h y las de 60 o más a las 13 h.
5. **Los viajes son cortos.** La mediana es de 11.82 min y el 90 % dura menos de 29.42 min. En fin de semana son un poco más largos (mediana de 12.88 contra 11.58 entre semana).

## 9. Recomendaciones

Son propuestas para que SEMOVI las evalúe, no decisiones tomadas.

| Hallazgo | Recomendación | Criterio para priorizar | Información que faltaría |
|---|---|---|---|
| 1. Concentración | Revisar la capacidad (anclajes) y el rebalanceo de las 68 estaciones con más viajes; revisar las estaciones con menos de 20 viajes por día (consulta C4) antes de abrir más estaciones parecidas | Viajes por día por estación | Capacidad y ocupación de anclajes por hora |
| 2. Horario | Programar el rebalanceo antes de las 7 h y antes de las 15 h para llegar con bicis y anclajes libres a los picos | % de viajes por hora en cada estación | Disponibilidad de bicis en tiempo real |
| 3. Rutas | Usar los corredores más usados para priorizar ciclovías o señalización | Viajes por ruta | Trayecto real (sólo sabemos origen y destino) |
| 4. Perfil | Probar campañas para aumentar la participación de mujeres y de mayores de 45 años, en los horarios en que ya viajan | % de viajes por grupo | Encuestas de motivos de uso |

## 10. Matriz de congruencia

| Pregunta | Usuario y decisión | Indicador y fórmula | Visualización | Resultado validado | Interpretación | Recomendación | Limitación |
|---|---|---|---|---|---|---|---|
| Principal | SEMOVI: dónde reforzar la operación | Viajes por estación, % del total | Mapa de estaciones (págs. 2 y 6) | Máx./mín. = 37.5; 10 % de estaciones = 23.73 % | El uso se concentra en la zona central | Revisar capacidad del núcleo y las estaciones con menos de 20 viajes por día | Sin alcaldía, colonia ni datos de población |
| Sec. 1 | SEMOVI: cuándo rebalancear | Viajes por hora y día, % hora pico tarde | Barras por hora, mapa de calor (pág. 3) | 28.47 % de 16 a 19 h; 79.76 % entre semana | Uso ligado a traslados de trabajo o escuela | Rebalanceo antes de las 7 h y las 15 h | No hay ocupación de anclajes |
| Sec. 2 | SEMOVI: qué corredores priorizar | Rutas distintas, viajes por ruta | Top 10 y top 20 rutas (pág. 4) | 338,165 rutas; 621 → 618 con 6,055 | Pocas rutas con mucho uso y muchas con muy poco | Estudiar los corredores top | Origen y destino, no el trayecto |
| Sec. 3 | SEMOVI: a quién dirigir campañas | % viajes de mujeres, % dentro del grupo | Barras por edad y género, distribución horaria (pág. 5) | 27.79 % mujeres; edad promedio 34.7 | Horarios distintos según la edad | Campañas por perfil y horario | Se cuentan viajes, no personas |

## 11. Limitaciones

- No hay ID de usuario: todo se mide en viajes. Una persona que viaja diario pesa más que una que viaja una vez.
- `alcaldia` y `colonia` están vacías en `dim_estacion`, así que no hay gráficas por alcaldía y no se cruzan los datos con población o nivel socioeconómico. Para completarlo se tendría que unir con datos del INEGI o del catálogo de colonias de la CDMX.
- Sólo hay nueve meses de un año; no se pueden comparar temporadas entre años ni hablar de tendencia.
- La ruta es el par origen y destino; no se sabe por dónde circuló la bici.
- Las reglas de limpieza (por ejemplo, duración máxima de 45 min de lunes a jueves y 60 min de viernes a domingo) son decisiones del equipo y pueden excluir viajes válidos.
- Que dos cosas pasen juntas (por ejemplo, estación céntrica y muchos viajes) no demuestra que una cause la otra.

## 12. Cambios respecto a los avances anteriores

| Cambio | Motivo | Evidencia |
|---|---|---|
| De 11 a 9 reglas de limpieza | "Género desconocido" y "origen igual a destino" no eran errores de los datos | `scripts/cleaning_rules.json`, `bitacora/bitacora_equipo.md` |
| Se agregó la base PostgreSQL con tres esquemas | Separar entrada (`stg`), datos validados (`nucleo`) y consumo (`bi`) | `sql/01_crear_estructura.sql` |
| `dim_fecha` empieza el 31 de diciembre de 2025 | 77 viajes del archivo de enero empezaron ese día y rompían la llave foránea | `sql/02_cargar_bi.sql`, control K7 |
| Grupos de edad de 18-24 a 65+ | Se definieron al crear `dim_perfil`; el avance 3 usaba cuatro grupos (18-29 a 60+). El informe de Power BI usa los seis de la base | `sql/02_cargar_bi.sql` |

## 13. Organización del repositorio

| Carpeta | Contenido |
|---|---|
| `data/raw/` | Datos originales, no se modifican |
| `data/processed/` | Salidas del avance 2, del ETL del avance 3 (`avance3/ejecucion_*`) y bitácora de carga a la base (`bd/`) |
| `scripts/` | Reglas de limpieza y scripts del avance 2 |
| `src/` | `etl_ecobici.py` (ETL) y `cargar_bd.py` (carga a PostgreSQL) |
| `sql/` | `01` estructura, `02` modelo estrella, `03` consultas analíticas, `04` controles y validación |
| `powerbi/` | Proyecto de Power BI (`Ecobici_Dashboard/`) y PDF del informe |
| `docs/` | Avances 1, 2 y 3, guía de la base (`bd/`) y documentos finales (`final/`) |
| `bitacora/` | `bitacora.csv` (automática del ETL) y `bitacora_equipo.md` (tareas y responsables) |
| `notebooks/` | Notebook del avance 2 |
| `presentacion/` | Presentaciones de cada avance |
