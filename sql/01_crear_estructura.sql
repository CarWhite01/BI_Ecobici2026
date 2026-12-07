
-- BI Ecobici 2026 · Los Campechanos · Paso 1: crear la estructura
-- Base de datos: ecobici_bi  (PostgreSQL 17 + pgAdmin 4, como la Nota 12)
-- Ejecutar completo en Query Tool, conectado a la base ecobici_bi.
-- Se puede correr varias veces: usa IF NOT EXISTS.

-- 1. Los tres esquemasde la Nota 12

CREATE SCHEMA IF NOT EXISTS stg;     -- recepción: copia del CSV, todo texto
CREATE SCHEMA IF NOT EXISTS nucleo;  -- relacional: PK, FK y CHECK
CREATE SCHEMA IF NOT EXISTS bi;      -- dimensional: modelo estrella

-- 2. stg: misma forma que viajes_listos_2026_MM.csv.gz (16 columnas, TEXT)
--    Aquí se carga UN mes, se pasa a nucleo y se vacía.

CREATE TABLE IF NOT EXISTS stg.viajes_listos (
    bici               TEXT,
    genero             TEXT,
    edad               TEXT,
    estacion_retiro    TEXT,
    nombre_retiro      TEXT,
    lat_retiro         TEXT,
    lon_retiro         TEXT,
    estacion_arribo    TEXT,
    nombre_arribo      TEXT,
    lat_arribo         TEXT,
    lon_arribo         TEXT,
    fecha_hora_retiro  TEXT,
    fecha_hora_arribo  TEXT,
    duracion_min       TEXT,
    dia_semana         TEXT,
    hora               TEXT,
    archivo_origen     TEXT      -- de qué mes vino la fila (lo llena el script)
);

-- 3. nucleo: tablas relacionales con reglas

-- Estación: el código es el número CE del nombre ("059", "271-272")
CREATE TABLE IF NOT EXISTS nucleo.estacion (
    codigo  TEXT PRIMARY KEY,
    nombre  TEXT NOT NULL,
    lat     NUMERIC(10,7) NOT NULL CHECK (lat BETWEEN 19.0 AND 20.0),
    lon     NUMERIC(10,7) NOT NULL CHECK (lon BETWEEN -99.5 AND -98.8)
);

-- Viaje: 1 fila = 1 viaje
CREATE TABLE IF NOT EXISTS nucleo.viaje (
    id_viaje           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    bici               TEXT NOT NULL,
    genero             TEXT NOT NULL CHECK (genero IN ('M','F','O','?')),
    edad               SMALLINT NOT NULL CHECK (edad BETWEEN 18 AND 99),
    estacion_retiro    TEXT NOT NULL REFERENCES nucleo.estacion(codigo),
    estacion_arribo    TEXT NOT NULL REFERENCES nucleo.estacion(codigo),
    fecha_hora_retiro  TIMESTAMP NOT NULL,
    fecha_hora_arribo  TIMESTAMP NOT NULL,
    duracion_min       NUMERIC(6,2) NOT NULL CHECK (duracion_min >= 1),
    archivo_origen     TEXT NOT NULL,
    CHECK (fecha_hora_arribo > fecha_hora_retiro)
);


-- 4. bi: el modelo estrella

-- Dimensión estación (se usa dos veces: retiro y arribo)
CREATE TABLE IF NOT EXISTS bi.dim_estacion (
    id_estacion  INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo       TEXT UNIQUE NOT NULL,
    nombre       TEXT NOT NULL,
    lat          NUMERIC(10,7) NOT NULL,
    lon          NUMERIC(10,7) NOT NULL,
    alcaldia     TEXT,         
    colonia      TEXT           -- se llenan después con datos externos
);

-- Dimensión fecha (fecha del retiro). Llave tipo 20260115
CREATE TABLE IF NOT EXISTS bi.dim_fecha (
    id_fecha     INTEGER PRIMARY KEY,
    fecha        DATE UNIQUE NOT NULL,
    anio         SMALLINT NOT NULL,
    mes          SMALLINT NOT NULL CHECK (mes BETWEEN 1 AND 12),
    nombre_mes   TEXT NOT NULL,
    dia          SMALLINT NOT NULL,
    dia_semana   SMALLINT NOT NULL CHECK (dia_semana BETWEEN 1 AND 7), -- 1 = lunes
    nombre_dia   TEXT NOT NULL,
    tipo_dia     TEXT NOT NULL CHECK (tipo_dia IN ('Entre semana','Fin de semana'))
);

-- Dimensión hora (hora del retiro)
CREATE TABLE IF NOT EXISTS bi.dim_hora (
    id_hora  SMALLINT PRIMARY KEY CHECK (id_hora BETWEEN 0 AND 23),
    franja   TEXT NOT NULL
);

-- Dimensión perfil: no hay ID de usuario, así que se describe a quien viaja
CREATE TABLE IF NOT EXISTS bi.dim_perfil (
    id_perfil   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    genero      TEXT NOT NULL,
    edad        SMALLINT NOT NULL,
    grupo_edad  TEXT NOT NULL,
    UNIQUE (genero, edad)
);

-- Tabla de hechos: 1 fila = 1 viaje
CREATE TABLE IF NOT EXISTS bi.hecho_viaje (
    id_viaje            BIGINT PRIMARY KEY,  -- mismo id que nucleo.viaje
    id_fecha            INTEGER  NOT NULL REFERENCES bi.dim_fecha(id_fecha),
    id_hora             SMALLINT NOT NULL REFERENCES bi.dim_hora(id_hora),
    id_estacion_retiro  INTEGER  NOT NULL REFERENCES bi.dim_estacion(id_estacion),
    id_estacion_arribo  INTEGER  NOT NULL REFERENCES bi.dim_estacion(id_estacion),
    id_perfil           INTEGER  NOT NULL REFERENCES bi.dim_perfil(id_perfil),
    bici                TEXT     NOT NULL,
    duracion_min        NUMERIC(6,2) NOT NULL CHECK (duracion_min >= 1)
);


-- 5. Comprobación: deben salir 8 tablas (1 en stg, 2 en nucleo, 5 en bi)

SELECT table_schema AS esquema, table_name AS tabla
FROM information_schema.tables
WHERE table_schema IN ('stg','nucleo','bi')
ORDER BY 1, 2;
