# Registro de indicadores y validaciones

Este documento junta las medidas del informe de Power BI (`powerbi/Ecobici_Dashboard/`), cómo se calculan, qué pregunta contestan y cómo comprobamos que dan lo mismo que SQL.

Población de todos los indicadores: 13,706,692 viajes válidos de enero a septiembre de 2026 (tabla `bi.hecho_viaje`), salvo que se diga otra cosa. Las medidas están en la tabla `_Medidas` del modelo.

## Dónde se calcula cada cosa

| Cálculo | Dónde | Por qué |
|---|---|---|
| Limpieza, duración en minutos, edad numérica | Python (`src/etl_ecobici.py`) | Es parte del ETL del avance 3 y queda registrado en la bitácora |
| Fecha, hora, tipo de día, franja, grupo de edad | SQL (`sql/02_cargar_bi.sql`), en las dimensiones | Son atributos fijos de cada fila; así cualquier consulta SQL los usa igual que Power BI |
| Ruta (`Código retiro → Código arribo`) | Columna calculada en DAX, tabla Hecho viaje | Es un atributo por fila que sólo se usa para contar rutas en el informe |
| Conteos, porcentajes, medianas, rankings | Medidas DAX | Tienen que cambiar con los filtros, por eso no se guardan en la base |

En Power Query no se repite el ETL: sólo se eligen las columnas, se ponen los tipos y se renombran las columnas de estación (ver `docs/final/power_query_y_modelo.md`).

Atributos derivados (por fila): `tipo_dia`, `franja`, `grupo_edad`, `nombre_mes`, `nombre_dia`, `Ruta`. Medidas (se evalúan según los filtros): todas las de la tabla siguiente.

## Registro de indicadores

| Pregunta | Indicador | Fórmula DAX | Unidad | Filtros y alcance | Control SQL | Resultado sin filtros |
|---|---|---|---|---|---|---|
| Todas | Viajes | `COUNTROWS('Hecho viaje')` | viajes | Responde a todos los filtros | K1, V1 | 13,706,692 |
| Sec. 1 | Días del periodo | `COUNTROWS(Fecha)` | días | Mes y tipo de día | K6 | 274 |
| Sec. 1 | Viajes por día | `DIVIDE([Viajes], [Días del periodo])` | viajes por día | Denominador: días de la tabla Fecha dentro del filtro | C7 | 50,024 |
| Principal, Sec. 1 | % del total | `DIVIDE([Viajes], CALCULATE([Viajes], ALLSELECTED()))` | % de viajes | Denominador: viajes con los segmentadores elegidos | C1 | 271-272: 0.68 % |
| Sec. 1 | Ranking estación | `RANKX(ALLSELECTED('Estación retiro'), [Viajes], , DESC, DENSE)` | lugar | Sólo cuando hay una estación en contexto | C1, C2 | 271-272 es la 1 |
| Principal | Estaciones con viajes | `DISTINCTCOUNT('Hecho viaje'[id_estacion_retiro])` | estaciones | Estación de retiro | C3 | 677 |
| Principal | Viajes promedio por estación | `AVERAGEX(VALUES('Estación retiro'[Código retiro]), [Viajes])` | viajes | Promedio sobre estaciones con viajes | C3 | 20,246 |
| Principal | Latitud, Longitud | `AVERAGE` de la coordenada de la estación | grados | Sólo para el mapa | No aplica | Ubicación de cada estación |
| Sec. 1 | Viajes fin de semana | `CALCULATE([Viajes], Fecha[tipo_dia] = "Fin de semana")` | viajes | Sábado y domingo | V2, V5 | 2,774,498 |
| Sec. 1 | % fin de semana | `DIVIDE([Viajes fin de semana], [Viajes])` | % de viajes | Denominador: viajes del filtro actual | V5 | 20.24 % |
| Sec. 1 | Viajes hora pico tarde | `CALCULATE([Viajes], Hora[hora] >= 16 && Hora[hora] <= 19)` | viajes | Retiros de 16:00 a 19:59 | C8, V5 | 3,903,142 |
| Sec. 1 | % hora pico tarde | `DIVIDE([Viajes hora pico tarde], [Viajes])` | % de viajes | Denominador: viajes del filtro actual | C8, V5 | 28.47 % |
| Sec. 2 | Rutas distintas | `DISTINCTCOUNT('Hecho viaje'[Ruta])` | rutas | Par retiro → arribo, incluye misma estación | C10 | 338,165 |
| Sec. 2 | Rutas con un solo viaje | `COUNTROWS(FILTER(VALUES('Hecho viaje'[Ruta]), [Viajes] = 1))` | rutas | Dentro del filtro actual | C10 | 43 mil |
| Sec. 1, 3 | Duración media (min) | `AVERAGE('Hecho viaje'[duracion_min])` | minutos | Responde a todos los filtros | K3, C14 | 14.61 |
| Sec. 1, 3 | Duración mediana (min) | `MEDIAN('Hecho viaje'[duracion_min])` | minutos | Se usa la mediana porque la duración está cargada a la derecha | V1, C14 | 11.82 |
| Sec. 3 | Duración P90 (min) | `PERCENTILE.INC('Hecho viaje'[duracion_min], 0.90)` | minutos | Responde a todos los filtros | C14 | 29.42 |
| Sec. 3 | Duración desv. est. (min) | `STDEV.S('Hecho viaje'[duracion_min])` | minutos | Responde a todos los filtros | C14 | 9.88 |
| Sec. 3 | CV duración | `DIVIDE([Duración desv. est. (min)], [Duración media (min)])` | % | Responde a todos los filtros | C14 (desv. est. entre media) | 67.6 % |
| Sec. 3 | Edad promedio | `AVERAGEX('Hecho viaje', RELATED(Perfil[edad]))` | años | Promedio por viaje, no por persona | V1 | 34.7 |
| Sec. 3 | % viajes de mujeres | `DIVIDE(CALCULATE([Viajes], Perfil[genero] = "F"), [Viajes])` | % de viajes | Denominador: todos los viajes del filtro, incluye género "?" | V1, V4 | 27.79 % |
| Sec. 3 | Bicis distintas | `DISTINCTCOUNT('Hecho viaje'[bici])` | bicicletas | Responde a todos los filtros | V1 | 7,468 |
| Sec. 3 | % dentro del grupo | `DIVIDE([Viajes], CALCULATE([Viajes], ALLSELECTED(Hora)))` | % de viajes | Denominador: viajes del mismo grupo de edad en todas las horas | C12 | Depende del grupo |

Cuando un filtro deja sin datos, `DIVIDE` regresa vacío en lugar de error y las tarjetas muestran "(En blanco)".

## Validación SQL contra Power BI

Las consultas están en `sql/04_controles.sql`. En Power BI se ponen los mismos filtros con los segmentadores y se lee la tarjeta o la tabla.

| Prueba | Filtro en Power BI | Indicador | SQL | Power BI | Coincide |
|---|---|---|---|---|---|
| V1 total general | Ninguno | Viajes | 13,706,692 | 13,706,692 | Sí |
| V1 total general | Ninguno | Duración mediana (min) | 11.82 | 11.82 | Sí |
| V1 total general | Ninguno | % viajes de mujeres | 27.79 % | 27.79 % | Sí |
| V1 total general | Ninguno | Edad promedio | 34.7 | 34.7 | Sí |
| V1 total general | Ninguno | Bicis distintas | 7,468 | 7,468 | Sí |
| V5 denominador | Ninguno | % fin de semana | 20.24 % | 20.24 % | Sí |
| V5 denominador | Ninguno | % hora pico tarde | 28.47 % | 28.47 % | Sí |
| C10 rutas | Ninguno | Rutas distintas | 338,165 | 338 mil | Sí |
| C3 estaciones | Ninguno | Estaciones con viajes | 677 | 677 | Sí |

### Validación con filtros

Para el segmento, la combinación de filtros y la estación se usa el mismo filtro en los dos lados: en SQL con `WHERE` y en Power BI con los segmentadores. El resultado de Power BI se lee en las tarjetas de Viajes, Duración mediana (min) y % viajes de mujeres.

| Prueba | Filtro en Power BI | Indicador | Resultado SQL |
|---|---|---|---|
| V2 segmento | tipo_dia = Fin de semana | Viajes y mediana | 2,774,498 viajes y 12.88 min |
| V3 combinación | tipo_dia = Fin de semana y franja = 4 Noche (18-23) | Viajes y mediana | 591,740 viajes y 12.40 min |
| V4 una estación | Estación CE-271-272 | Viajes y % mujeres | 93,101 viajes y 21.15 % |

En V2 los viajes de fin de semana (2,774,498) son el 20.24 % del total, igual que la tarjeta "% fin de semana" del informe sin filtros.

## Pruebas de interacción

| Página | Acción | Qué debe pasar |
|---|---|---|
| 1. Resumen | Elegir un mes en el segmentador `nombre_mes` | Todas las tarjetas y la gráfica de viajes por día se limitan a ese mes |
| 2. Estaciones | Clic en una barra del top 10 | El mapa y la tabla de detalle resaltan esa estación |
| 3. Cuándo se usa | Elegir una estación en el segmentador de la derecha | Las gráficas por hora, por día y el mapa de calor muestran sólo esa estación |
| 3. Cuándo se usa | tipo_dia = Fin de semana | El pico de las 8 y de las 18 h baja y el uso se recorre al mediodía |
| 4. Rutas | franja = 2 Mañana (6-11) | El top 10 de rutas cambia y las tarjetas de rutas bajan |
| 5. Usuarios | Elegir un grupo en el segmentador "Grupo de edad" | La distribución horaria muestra sólo ese grupo y sus porcentajes suman 100 % |
| 5. Usuarios | Género = F | Edad promedio y duraciones se recalculan sólo con viajes de mujeres |
| Todas | Quitar todos los filtros | Viajes regresa a 13,706,692 |

## Discrepancias encontradas y cómo se corrigieron

| Problema | Causa | Corrección |
|---|---|---|
| El INSERT de `bi.hecho_viaje` fallaba por llave foránea | `dim_fecha` empezaba el 1 de enero y 77 viajes se retiraron el 31 de diciembre de 2025 | `dim_fecha` empieza el 31 de diciembre de 2025 (274 días) |
| En "Viajes por mes" aparece una barra de Diciembre | Son esos mismos 77 viajes | Se dejan porque sí ocurrieron; se explican en el informe |
| Gráfica por alcaldía sale "(En blanco)" | `alcaldia` y `colonia` están vacías en `dim_estacion` | Queda como limitación; la zona se analiza con el mapa de coordenadas |
| Los grupos de edad no coinciden con el avance 3 | El avance 3 usó 18-29, 30-44, 45-59 y 60+; la base usa 18-24 a 65+ | Se usan los grupos de la base en todo el informe final |
| "Rutas distintas" en DAX y en SQL | Se revisó que la columna Ruta incluya viajes con la misma estación de origen y destino | Las dos dan 338,165 |
