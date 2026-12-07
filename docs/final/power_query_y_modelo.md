# Conexión, Power Query y modelo semántico

## Conexión

| Elemento | Valor |
|---|---|
| Conector | PostgreSQL database (`PostgreSQL.Database`) |
| Modo | Importar (Import). Se eligió porque con 13.7 millones de filas las visualizaciones responden más rápido que con DirectQuery y la base no cambia durante la presentación |
| Servidor | Parámetro `Servidor`, por defecto `localhost` (puerto 5432) |
| Base de datos | Parámetro `BaseDatos`, por defecto `ecobici_bi` |
| Credenciales | Tipo "Base de datos", usuario `postgres`. La contraseña la escribe cada quien al actualizar y no se guarda en el proyecto |
| Cifrado | Si Power BI avisa que no hay cifrado, se acepta la conexión sin cifrar (es local) |

Para cambiar de servidor: Inicio > Transformar datos > Editar parámetros.

## Tablas importadas y pasos de Power Query

Sólo se importan las tablas del esquema `bi`. No se usa la vista `bi.v_viajes_powerbi` porque es una tabla plana y lo que se quiere en Power BI es la estrella.

| Consulta en Power BI | Tabla de origen | Pasos aplicados |
|---|---|---|
| Hecho viaje | `bi.hecho_viaje` | Origen, elegir columnas (se quita `id_viaje`), cambiar tipos |
| Fecha | `bi.dim_fecha` | Origen, elegir columnas, cambiar tipos (`fecha` como fecha) |
| Hora | `bi.dim_hora` | Origen, elegir columnas, cambiar tipos, renombrar `id_hora` a `hora` |
| Estación retiro | `bi.dim_estacion` | Origen, elegir columnas, cambiar tipos, renombrar columnas con "retiro" |
| Estación arribo | `bi.dim_estacion` | Origen, elegir columnas, cambiar tipos, renombrar columnas con "arribo" |
| Perfil | `bi.dim_perfil` | Origen, elegir columnas, cambiar tipos |
| _Medidas | Tabla vacía | Sólo guarda las medidas DAX |

No se filtran filas ni se hacen cálculos en Power Query. La limpieza ya se hizo en el ETL de Python y las columnas derivadas en SQL, así que no se repite el ETL.

`dim_estacion` se importa dos veces porque el hecho tiene dos llaves de estación (retiro y arribo). Con dos copias cada relación queda activa y se puede filtrar por origen y por destino al mismo tiempo, sin usar `USERELATIONSHIP`.

## Comprobación de filas importadas

Después de actualizar, la tarjeta "Viajes" sin filtros debe dar 13,706,692, igual que `SELECT COUNT(*) FROM bi.hecho_viaje;` (consulta K1 de `sql/04_controles.sql`). En la vista de tabla de Power BI, Fecha tiene 274 filas, Hora 24 y cada tabla de estación 677.

## Relaciones

| Desde (muchos) | Hacia (uno) | Cardinalidad | Dirección del filtro | Activa |
|---|---|---|---|---|
| Hecho viaje[id_fecha] | Fecha[id_fecha] | Muchos a uno | Única (dimensión filtra al hecho) | Sí |
| Hecho viaje[id_hora] | Hora[hora] | Muchos a uno | Única | Sí |
| Hecho viaje[id_perfil] | Perfil[id_perfil] | Muchos a uno | Única | Sí |
| Hecho viaje[id_estacion_retiro] | Estación retiro[id_estacion] | Muchos a uno | Única | Sí |
| Hecho viaje[id_estacion_arribo] | Estación arribo[id_estacion] | Muchos a uno | Única | Sí |

No hay relaciones de muchos a muchos ni bidireccionales, así que una medida no se duplica al filtrar por dos dimensiones.

## Configuración del modelo

- Las llaves (`id_fecha`, `id_perfil`, `id_estacion_*`) y las coordenadas están ocultas en la vista de informe.
- Todas las medidas están en `_Medidas`, con formato de miles o de porcentaje.
- Ninguna columna se resume por defecto (`summarizeBy = none`): columnas como `edad`, `hora` o `duracion_min` no se suman solas, siempre se usan a través de las medidas.
- La columna calculada `Ruta` está en Hecho viaje y usa `RELATED` hacia las dos tablas de estación.

## Páginas del informe

| Página | Pregunta que responde | Visualizaciones principales |
|---|---|---|
| 1. Resumen | Vista general | Tarjetas (viajes, estaciones, rutas, mediana, % fin de semana), línea de viajes por día, barras por mes |
| 2. Estaciones | Secundaria 1 | Barras top 10 y 10 con menos viajes, mapa de estaciones por tamaño, tabla de detalle |
| 3. Cuándo se usa | Secundaria 1 | Barras por hora y por día, mapa de calor día por hora, viajes por día por mes y tipo de día, segmentador de estación |
| 4. Rutas | Secundaria 2 | Tarjetas de rutas, barras top 10 rutas, tabla top 20 rutas |
| 5. Usuarios | Secundaria 3 | Viajes por grupo de edad y género, distribución horaria de cada grupo (% del grupo), composición por edad en cada franja, duración por grupo de edad, segmentadores de género y grupo de edad |
| 6. Zonas y hallazgos | Principal | Mapa de estaciones y texto con hallazgos, recomendaciones y limitaciones |

Todas las páginas tienen segmentadores de mes, tipo de día y franja, y un pie con la fuente, el periodo y el número de viajes.
