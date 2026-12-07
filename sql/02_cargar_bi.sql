-- BI Ecobici 2026 · Los Campechanos · Paso 3: llenar el modelo estrella
-- Correr en Query Tool sobre ecobici_bi DESPUÉS de src/cargar_bd.py
-- Orden de la Nota 12: primero dimensiones, luego hechos, luego vista.
-- Se puede correr otra vez: las dimensiones usan ON CONFLICT y el hecho
-- solo inserta los viajes que todavía no estén.


INSERT INTO bi.dim_hora (id_hora, franja)
SELECT h,
       CASE WHEN h BETWEEN 0  AND 5  THEN '1 Madrugada (0-5)'
            WHEN h BETWEEN 6  AND 11 THEN '2 Mañana (6-11)'
            WHEN h BETWEEN 12 AND 17 THEN '3 Tarde (12-17)'
            ELSE                          '4 Noche (18-23)'
       END
FROM generate_series(0, 23) AS h
ON CONFLICT (id_hora) DO UPDATE SET franja = EXCLUDED.franja;

INSERT INTO bi.dim_fecha (id_fecha, fecha, anio, mes, nombre_mes, dia,
                          dia_semana, nombre_dia, tipo_dia)
SELECT TO_CHAR(d, 'YYYYMMDD')::int,
       d::date,
       EXTRACT(YEAR  FROM d)::smallint,
       EXTRACT(MONTH FROM d)::smallint,
       (ARRAY['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio',
              'Agosto','Septiembre','Octubre','Noviembre','Diciembre'])[EXTRACT(MONTH FROM d)],
       EXTRACT(DAY FROM d)::smallint,
       EXTRACT(ISODOW FROM d)::smallint,
       (ARRAY['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'])[EXTRACT(ISODOW FROM d)],
       CASE WHEN EXTRACT(ISODOW FROM d) IN (6, 7) THEN 'Fin de semana' ELSE 'Entre semana' END
FROM generate_series(
        DATE '2025-12-31',
        DATE '2026-09-30',
        INTERVAL '1 day') AS d
ON CONFLICT (fecha) DO NOTHING;

INSERT INTO bi.dim_estacion (codigo, nombre, lat, lon)
SELECT codigo, nombre, lat, lon
FROM nucleo.estacion
ORDER BY codigo
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO bi.dim_perfil (genero, edad, grupo_edad)
SELECT DISTINCT genero, edad,
       CASE WHEN edad < 25 THEN '18-24'
            WHEN edad < 35 THEN '25-34'
            WHEN edad < 45 THEN '35-44'
            WHEN edad < 55 THEN '45-54'
            WHEN edad < 65 THEN '55-64'
            ELSE                '65+'
       END
FROM nucleo.viaje
ORDER BY genero, edad
ON CONFLICT (genero, edad) DO NOTHING;

SELECT 'dim_hora' AS dimension, COUNT(*) AS registros FROM bi.dim_hora
UNION ALL SELECT 'dim_fecha',    COUNT(*) FROM bi.dim_fecha
UNION ALL SELECT 'dim_estacion', COUNT(*) FROM bi.dim_estacion
UNION ALL SELECT 'dim_perfil',   COUNT(*) FROM bi.dim_perfil;

INSERT INTO bi.hecho_viaje (id_viaje, id_fecha, id_hora, id_estacion_retiro,
                            id_estacion_arribo, id_perfil, bici, duracion_min)
SELECT v.id_viaje,
       TO_CHAR(v.fecha_hora_retiro, 'YYYYMMDD')::int,
       EXTRACT(HOUR FROM v.fecha_hora_retiro)::smallint,
       er.id_estacion,
       ea.id_estacion,
       p.id_perfil,
       v.bici,
       v.duracion_min
FROM nucleo.viaje AS v
JOIN bi.dim_estacion AS er ON er.codigo = v.estacion_retiro
JOIN bi.dim_estacion AS ea ON ea.codigo = v.estacion_arribo
JOIN bi.dim_perfil   AS p  ON p.genero = v.genero AND p.edad = v.edad
WHERE NOT EXISTS (SELECT 1 FROM bi.hecho_viaje h WHERE h.id_viaje = v.id_viaje);

CREATE INDEX IF NOT EXISTS ix_hecho_fecha   ON bi.hecho_viaje (id_fecha);
CREATE INDEX IF NOT EXISTS ix_hecho_hora    ON bi.hecho_viaje (id_hora);
CREATE INDEX IF NOT EXISTS ix_hecho_retiro  ON bi.hecho_viaje (id_estacion_retiro);
CREATE INDEX IF NOT EXISTS ix_hecho_arribo  ON bi.hecho_viaje (id_estacion_arribo);
CREATE INDEX IF NOT EXISTS ix_hecho_perfil  ON bi.hecho_viaje (id_perfil);
ANALYZE bi.hecho_viaje;

SELECT (SELECT COUNT(*) FROM nucleo.viaje)          AS viajes_nucleo,
       (SELECT COUNT(*) FROM bi.hecho_viaje)        AS viajes_hecho,
       (SELECT ROUND(AVG(duracion_min), 2) FROM nucleo.viaje)   AS duracion_media_nucleo,
       (SELECT ROUND(AVG(duracion_min), 2) FROM bi.hecho_viaje) AS duracion_media_hecho;

CREATE OR REPLACE VIEW bi.v_viajes_powerbi AS
SELECT h.id_viaje,
       f.fecha, f.anio, f.mes, f.nombre_mes, f.nombre_dia, f.dia_semana, f.tipo_dia,
       hr.id_hora AS hora, hr.franja,
       er.codigo AS estacion_retiro, er.nombre AS nombre_retiro,
       er.lat AS lat_retiro, er.lon AS lon_retiro, er.alcaldia AS alcaldia_retiro,
       ea.codigo AS estacion_arribo, ea.nombre AS nombre_arribo,
       ea.lat AS lat_arribo, ea.lon AS lon_arribo, ea.alcaldia AS alcaldia_arribo,
       er.codigo || ' → ' || ea.codigo AS ruta,
       p.genero, p.edad, p.grupo_edad,
       h.bici, h.duracion_min
FROM bi.hecho_viaje  AS h
JOIN bi.dim_fecha    AS f  ON f.id_fecha     = h.id_fecha
JOIN bi.dim_hora     AS hr ON hr.id_hora     = h.id_hora
JOIN bi.dim_estacion AS er ON er.id_estacion = h.id_estacion_retiro
JOIN bi.dim_estacion AS ea ON ea.id_estacion = h.id_estacion_arribo
JOIN bi.dim_perfil   AS p  ON p.id_perfil    = h.id_perfil;

SELECT anio, mes, nombre_mes, COUNT(*) AS viajes
FROM bi.v_viajes_powerbi
GROUP BY anio, mes, nombre_mes
ORDER BY anio, mes;