-- BI Ecobici 2026 · Los Campechanos · Paso 5: controles y validación
-- Correr en Query Tool sobre ecobici_bi después de 02_cargar_bi.sql.
-- Las consultas de esta parte comprueban que el modelo está bien cargado y
-- dan los números contra los que se comparan las tarjetas de Power BI.


-- K1. Conteos entre etapas. Los tres deben dar 13,706,692.
-- stg se vacía después de cada mes, así que ahí debe salir 0.

SELECT 'stg.viajes_listos' AS tabla, COUNT(*) AS filas FROM stg.viajes_listos
UNION ALL SELECT 'nucleo.viaje',     COUNT(*) FROM nucleo.viaje
UNION ALL SELECT 'bi.hecho_viaje',   COUNT(*) FROM bi.hecho_viaje
UNION ALL SELECT 'bi.v_viajes_powerbi', COUNT(*) FROM bi.v_viajes_powerbi;


-- K2. Viajes por archivo de origen en nucleo. Se compara con
-- conciliacion.csv del ETL (columna conservados).

SELECT archivo_origen, COUNT(*) AS viajes
FROM nucleo.viaje
GROUP BY archivo_origen
ORDER BY archivo_origen;


-- K3. La duración total y media no cambian entre nucleo y bi.

SELECT 'nucleo' AS etapa, SUM(duracion_min) AS minutos_totales, ROUND(AVG(duracion_min), 4) AS media
FROM nucleo.viaje
UNION ALL
SELECT 'bi', SUM(duracion_min), ROUND(AVG(duracion_min), 4)
FROM bi.hecho_viaje;


-- K4. Unicidad de llaves. Todas las columnas deben dar 0.

SELECT
    (SELECT COUNT(*) - COUNT(DISTINCT id_viaje)     FROM bi.hecho_viaje)  AS hecho_repetidos,
    (SELECT COUNT(*) - COUNT(DISTINCT codigo)       FROM bi.dim_estacion) AS estacion_repetidos,
    (SELECT COUNT(*) - COUNT(DISTINCT fecha)        FROM bi.dim_fecha)    AS fecha_repetidos,
    (SELECT COUNT(*) - COUNT(DISTINCT (genero, edad)) FROM bi.dim_perfil) AS perfil_repetidos;


-- K5. Hechos sin dimensión (llaves huérfanas). Todas deben dar 0.
-- Las llaves foráneas ya lo impiden; esto lo deja comprobado.

SELECT
    (SELECT COUNT(*) FROM bi.hecho_viaje h LEFT JOIN bi.dim_fecha f    ON f.id_fecha = h.id_fecha                WHERE f.id_fecha IS NULL)    AS sin_fecha,
    (SELECT COUNT(*) FROM bi.hecho_viaje h LEFT JOIN bi.dim_hora hr    ON hr.id_hora = h.id_hora                 WHERE hr.id_hora IS NULL)    AS sin_hora,
    (SELECT COUNT(*) FROM bi.hecho_viaje h LEFT JOIN bi.dim_estacion e ON e.id_estacion = h.id_estacion_retiro  WHERE e.id_estacion IS NULL) AS sin_estacion_retiro,
    (SELECT COUNT(*) FROM bi.hecho_viaje h LEFT JOIN bi.dim_estacion e ON e.id_estacion = h.id_estacion_arribo  WHERE e.id_estacion IS NULL) AS sin_estacion_arribo,
    (SELECT COUNT(*) FROM bi.hecho_viaje h LEFT JOIN bi.dim_perfil p   ON p.id_perfil = h.id_perfil             WHERE p.id_perfil IS NULL)   AS sin_perfil;


-- K6. Tamaño de las dimensiones.
-- Esperado: 24 horas, 274 fechas (31 dic 2025 a 30 sep 2026), 677 estaciones.

SELECT 'dim_hora' AS dimension, COUNT(*) AS filas FROM bi.dim_hora
UNION ALL SELECT 'dim_fecha',    COUNT(*) FROM bi.dim_fecha
UNION ALL SELECT 'dim_estacion', COUNT(*) FROM bi.dim_estacion
UNION ALL SELECT 'dim_perfil',   COUNT(*) FROM bi.dim_perfil;


-- K7. Viajes que empiezan el 31 de diciembre de 2025 (vienen en el archivo
-- de enero). Esperado: 77. Por eso dim_fecha empieza ese día.

SELECT f.fecha, COUNT(*) AS viajes
FROM bi.hecho_viaje h
JOIN bi.dim_fecha f ON f.id_fecha = h.id_fecha
WHERE f.fecha < DATE '2026-01-01'
GROUP BY f.fecha;


-- V1. Validación SQL contra DAX: total general.
-- Se compara con las tarjetas Viajes, Duración mediana (min),
-- % viajes de mujeres, Edad promedio y Bicis distintas sin ningún filtro.

SELECT COUNT(*) AS viajes,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY h.duracion_min)::numeric, 2) AS duracion_mediana,
       ROUND(100.0 * COUNT(*) FILTER (WHERE p.genero = 'F') / COUNT(*), 2) AS pct_mujeres,
       ROUND(AVG(p.edad), 1) AS edad_promedio,
       COUNT(DISTINCT h.bici) AS bicis_distintas
FROM bi.hecho_viaje h
JOIN bi.dim_perfil p ON p.id_perfil = h.id_perfil;


-- V2. Validación: un segmento. En Power BI: tipo_dia = Fin de semana.

SELECT COUNT(*) AS viajes,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY h.duracion_min)::numeric, 2) AS duracion_mediana,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM bi.hecho_viaje), 2) AS pct_del_total
FROM bi.hecho_viaje h
JOIN bi.dim_fecha f ON f.id_fecha = h.id_fecha
WHERE f.tipo_dia = 'Fin de semana';


-- V3. Validación: combinación de filtros. En Power BI: tipo_dia = Fin de
-- semana y franja = 4 Noche (18-23).

SELECT COUNT(*) AS viajes,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY h.duracion_min)::numeric, 2) AS duracion_mediana
FROM bi.hecho_viaje h
JOIN bi.dim_fecha f ON f.id_fecha = h.id_fecha
JOIN bi.dim_hora hr ON hr.id_hora = h.id_hora
WHERE f.tipo_dia = 'Fin de semana'
  AND hr.franja = '4 Noche (18-23)';


-- V4. Validación: una estación. En Power BI: elegir CE-271-272 en el
-- segmentador de estación.

SELECT COUNT(*) AS viajes,
       ROUND(100.0 * COUNT(*) FILTER (WHERE p.genero = 'F') / COUNT(*), 2) AS pct_mujeres
FROM bi.hecho_viaje h
JOIN bi.dim_estacion e ON e.id_estacion = h.id_estacion_retiro
JOIN bi.dim_perfil p   ON p.id_perfil   = h.id_perfil
WHERE e.codigo = '271-272';


-- V5. Validación del denominador de % fin de semana y % hora pico tarde.

SELECT COUNT(*) AS viajes,
       COUNT(*) FILTER (WHERE f.tipo_dia = 'Fin de semana') AS viajes_fin_semana,
       ROUND(100.0 * COUNT(*) FILTER (WHERE f.tipo_dia = 'Fin de semana') / COUNT(*), 2) AS pct_fin_semana,
       COUNT(*) FILTER (WHERE h.id_hora BETWEEN 16 AND 19) AS viajes_16_19,
       ROUND(100.0 * COUNT(*) FILTER (WHERE h.id_hora BETWEEN 16 AND 19) / COUNT(*), 2) AS pct_16_19
FROM bi.hecho_viaje h
JOIN bi.dim_fecha f ON f.id_fecha = h.id_fecha;
