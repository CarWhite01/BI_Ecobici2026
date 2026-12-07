-- BI Ecobici 2026 · Los Campechanos · Paso 4: consultas analíticas
-- Correr en Query Tool sobre ecobici_bi después de 02_cargar_bi.sql.
-- Cada consulta responde una de las preguntas del proyecto y sirve como
-- referencia para comprobar las medidas de Power BI.
-- Población: los 13,706,692 viajes de bi.hecho_viaje (enero a septiembre de 2026).
-- En docs/final/indicadores_y_validacion.md está el resultado de cada una.


-- C1. Pregunta principal y secundaria 1: estaciones con más viajes.
-- Granularidad: una fila por estación de retiro. Fórmula: COUNT(*) y su
-- porcentaje sobre el total.

SELECT e.codigo,
       e.nombre,
       COUNT(*) AS viajes,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_total,
       ROUND(COUNT(*)::numeric / (SELECT COUNT(DISTINCT id_fecha) FROM bi.hecho_viaje), 2) AS viajes_por_dia
FROM bi.hecho_viaje h
JOIN bi.dim_estacion e ON e.id_estacion = h.id_estacion_retiro
GROUP BY e.codigo, e.nombre
ORDER BY viajes DESC
LIMIT 10;


-- C2. Estaciones con menos viajes.

SELECT e.codigo,
       e.nombre,
       COUNT(*) AS viajes,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 3) AS pct_total
FROM bi.hecho_viaje h
JOIN bi.dim_estacion e ON e.id_estacion = h.id_estacion_retiro
GROUP BY e.codigo, e.nombre
ORDER BY viajes ASC
LIMIT 10;


-- C3. Concentración: qué porcentaje de los viajes junta el 10 % de las
-- estaciones con más uso, y cuántas veces es la mayor respecto a la menor.

WITH por_estacion AS (
    SELECT id_estacion_retiro, COUNT(*) AS viajes
    FROM bi.hecho_viaje
    GROUP BY id_estacion_retiro
),
ordenadas AS (
    SELECT viajes,
           ROW_NUMBER() OVER (ORDER BY viajes DESC) AS lugar,
           COUNT(*) OVER () AS estaciones
    FROM por_estacion
)
SELECT MAX(estaciones) AS estaciones,
       ROUND(MAX(estaciones) * 0.10) AS estaciones_10pct,
       ROUND(100.0 * SUM(viajes) FILTER (WHERE lugar <= ROUND(estaciones * 0.10)) / SUM(viajes), 2) AS pct_viajes_10pct,
       MAX(viajes) AS viajes_max,
       MIN(viajes) AS viajes_min,
       ROUND(MAX(viajes)::numeric / MIN(viajes), 1) AS razon_max_min
FROM ordenadas;


-- C4. Estaciones con menos de 20 viajes por día en promedio.

SELECT e.codigo,
       e.nombre,
       COUNT(*) AS viajes,
       ROUND(COUNT(*)::numeric / (SELECT COUNT(DISTINCT id_fecha) FROM bi.hecho_viaje), 2) AS viajes_por_dia
FROM bi.hecho_viaje h
JOIN bi.dim_estacion e ON e.id_estacion = h.id_estacion_retiro
GROUP BY e.codigo, e.nombre
HAVING COUNT(*)::numeric / (SELECT COUNT(DISTINCT id_fecha) FROM bi.hecho_viaje) < 20
ORDER BY viajes;


-- C5. Secundaria 1: viajes por hora de retiro.

SELECT hr.id_hora AS hora,
       hr.franja,
       COUNT(*) AS viajes,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_total
FROM bi.hecho_viaje h
JOIN bi.dim_hora hr ON hr.id_hora = h.id_hora
GROUP BY hr.id_hora, hr.franja
ORDER BY hr.id_hora;


-- C6. Secundaria 1: viajes por día de la semana y por tipo de día.

SELECT f.dia_semana,
       f.nombre_dia,
       f.tipo_dia,
       COUNT(*) AS viajes,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_total
FROM bi.hecho_viaje h
JOIN bi.dim_fecha f ON f.id_fecha = h.id_fecha
GROUP BY f.dia_semana, f.nombre_dia, f.tipo_dia
ORDER BY f.dia_semana;


-- C7. Secundaria 1: viajes por mes y viajes promedio por día.
-- Diciembre de 2025 aparece con los viajes que empezaron el 31 de diciembre
-- y terminaron el 1 de enero.

SELECT f.anio,
       f.mes,
       f.nombre_mes,
       COUNT(*) AS viajes,
       COUNT(DISTINCT f.fecha) AS dias,
       ROUND(COUNT(*)::numeric / COUNT(DISTINCT f.fecha), 0) AS viajes_por_dia
FROM bi.hecho_viaje h
JOIN bi.dim_fecha f ON f.id_fecha = h.id_fecha
GROUP BY f.anio, f.mes, f.nombre_mes
ORDER BY f.anio, f.mes;


-- C8. Secundaria 1: hora pico de la tarde (16 a 19 h).

SELECT COUNT(*) FILTER (WHERE id_hora BETWEEN 16 AND 19) AS viajes_16_19,
       ROUND(100.0 * COUNT(*) FILTER (WHERE id_hora BETWEEN 16 AND 19) / COUNT(*), 2) AS pct_16_19
FROM bi.hecho_viaje;


-- C9. Secundaria 2: rutas con más viajes. Una ruta es el par estación de
-- retiro y estación de arribo.

SELECT er.codigo || ' → ' || ea.codigo AS ruta,
       er.nombre AS retiro,
       ea.nombre AS arribo,
       COUNT(*) AS viajes
FROM bi.hecho_viaje h
JOIN bi.dim_estacion er ON er.id_estacion = h.id_estacion_retiro
JOIN bi.dim_estacion ea ON ea.id_estacion = h.id_estacion_arribo
GROUP BY er.codigo, ea.codigo, er.nombre, ea.nombre
ORDER BY viajes DESC
LIMIT 10;


-- C10. Secundaria 2: cuántas rutas hay, cuántas tienen un solo viaje y la
-- mediana de viajes por ruta.

WITH rutas AS (
    SELECT id_estacion_retiro, id_estacion_arribo, COUNT(*) AS viajes
    FROM bi.hecho_viaje
    GROUP BY id_estacion_retiro, id_estacion_arribo
)
SELECT COUNT(*) AS rutas_distintas,
       COUNT(*) FILTER (WHERE viajes = 1) AS rutas_un_viaje,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY viajes) AS mediana_viajes_por_ruta,
       MAX(viajes) AS viajes_ruta_max
FROM rutas;


-- C11. Secundaria 3: viajes por género. No hay ID de usuario, así que se
-- cuentan viajes y no personas.

SELECT p.genero,
       COUNT(*) AS viajes,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_total
FROM bi.hecho_viaje h
JOIN bi.dim_perfil p ON p.id_perfil = h.id_perfil
GROUP BY p.genero
ORDER BY viajes DESC;


-- C12. Secundaria 3: distribución por franja horaria dentro de cada grupo
-- de edad. El denominador es el total de viajes del grupo.

SELECT p.grupo_edad,
       hr.franja,
       COUNT(*) AS viajes,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY p.grupo_edad), 2) AS pct_dentro_grupo
FROM bi.hecho_viaje h
JOIN bi.dim_perfil p ON p.id_perfil = h.id_perfil
JOIN bi.dim_hora hr  ON hr.id_hora  = h.id_hora
GROUP BY p.grupo_edad, hr.franja
ORDER BY p.grupo_edad, hr.franja;


-- C13. Secundaria 3: hora con más viajes en cada grupo de edad.

WITH por_hora AS (
    SELECT p.grupo_edad, h.id_hora, COUNT(*) AS viajes,
           ROW_NUMBER() OVER (PARTITION BY p.grupo_edad ORDER BY COUNT(*) DESC) AS lugar
    FROM bi.hecho_viaje h
    JOIN bi.dim_perfil p ON p.id_perfil = h.id_perfil
    GROUP BY p.grupo_edad, h.id_hora
)
SELECT grupo_edad, id_hora AS hora_pico, viajes
FROM por_hora
WHERE lugar = 1
ORDER BY grupo_edad;


-- C14. Duración del viaje por tipo de día (minutos).

SELECT f.tipo_dia,
       COUNT(*) AS viajes,
       ROUND(AVG(h.duracion_min), 2) AS media,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY h.duracion_min)::numeric, 2) AS mediana,
       ROUND(PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY h.duracion_min)::numeric, 2) AS p90,
       ROUND(STDDEV_SAMP(h.duracion_min), 2) AS desv_est
FROM bi.hecho_viaje h
JOIN bi.dim_fecha f ON f.id_fecha = h.id_fecha
GROUP BY f.tipo_dia
ORDER BY f.tipo_dia;
