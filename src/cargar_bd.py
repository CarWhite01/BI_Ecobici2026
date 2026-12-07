"""
BI Ecobici 2026 · Los Campechanos · Paso 2: cargar los viajes limpios a PostgreSQL.

Qué hace, mes por mes (para no llenar la RAM):
  1. Vacía stg.viajes_listos.
  2. Copia el CSV.gz del mes a stg con COPY, leyéndolo en streaming (no se abre en pandas).
  3. Pasa las estaciones nuevas a nucleo.estacion.
  4. Pasa los viajes a nucleo.viaje convirtiendo los tipos (aquí actúan los CHECK y las FK).
  5. Comprueba que filas en stg = filas insertadas en nucleo, y lo anota en la bitácora.
Si un mes ya está en nucleo.viaje, se lo salta (se puede correr otra vez sin duplicar).

Antes d correr sql/01_crear_estructura.sql en la base ecobici_bi.
Instalar:  pip install "psycopg[binary]"
Correr (desde la carpeta del proyecto):  python src/cargar_bd.py
La contraseña de postgres se pide en pantalla, o se toma de la variable PGPASSWORD.
"""

import csv
import getpass
import gzip
import os
import time
from datetime import datetime
from pathlib import Path

import psycopg

# ------------------------------------------------------------------ configuración
CONEXION = {
    "host": os.environ.get("PGHOST", "localhost"),
    "port": int(os.environ.get("PGPORT", 5432)),
    "dbname": "ecobici_bi",
    "user": "postgres",
}
RAIZ = Path(__file__).resolve().parents[1]
CARPETA_AVANCE3 = RAIZ / "data" / "processed" / "avance3"
BITACORA = RAIZ / "data" / "processed" / "bd" / "bitacora_carga.csv"

COLUMNAS_CSV = [
    "bici", "genero", "edad",
    "estacion_retiro", "nombre_retiro", "lat_retiro", "lon_retiro",
    "estacion_arribo", "nombre_arribo", "lat_arribo", "lon_arribo",
    "fecha_hora_retiro", "fecha_hora_arribo", "duracion_min", "dia_semana", "hora",
]

# ------------------------------------------------------------------ bitácora
def anotar(etapa, archivo, filas, resultado, observaciones=""):
    """Agrega una línea a la bitácora de carga (misma idea que anotar() de la Nota 11)."""
    BITACORA.parent.mkdir(parents=True, exist_ok=True)
    nuevo = not BITACORA.exists()
    with open(BITACORA, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["fecha_hora", "etapa", "archivo", "filas", "resultado", "observaciones"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    etapa, archivo, filas, resultado, observaciones])
    print(f"  [{etapa}] {archivo}: {filas:,} filas · {resultado} {observaciones}")


# ------------------------------------------------------------------ pasos
def ultima_ejecucion():
    """Toma la carpeta ejecucion_* más reciente que tenga la subcarpeta listos/."""
    ejecuciones = sorted(p for p in CARPETA_AVANCE3.glob("ejecucion_*") if (p / "listos").is_dir())
    if not ejecuciones:
        raise SystemExit(f"No encontré carpetas ejecucion_*/listos en {CARPETA_AVANCE3}")
    return ejecuciones[-1] / "listos"


def ya_cargado(cur, archivo):
    cur.execute("SELECT EXISTS (SELECT 1 FROM nucleo.viaje WHERE archivo_origen = %s)", (archivo,))
    return cur.fetchone()[0]


def copiar_a_stg(cur, ruta, archivo):
    """COPY del CSV.gz a stg, en bloques de 1 MB. Revisa que el encabezado sea el esperado."""
    cur.execute("TRUNCATE stg.viajes_listos")
    # truco: el valor por defecto llena archivo_origen sin tener que hacer UPDATE después
    cur.execute(f"ALTER TABLE stg.viajes_listos ALTER COLUMN archivo_origen SET DEFAULT '{archivo}'")
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        encabezado = f.readline().strip().split(",")
        if encabezado != COLUMNAS_CSV:
            raise SystemExit(f"{archivo}: columnas inesperadas {encabezado}")
        sql = f"COPY stg.viajes_listos ({', '.join(COLUMNAS_CSV)}) FROM STDIN WITH (FORMAT csv)"
        with cur.copy(sql) as copia:
            while bloque := f.read(1024 * 1024):
                copia.write(bloque)
    cur.execute("ALTER TABLE stg.viajes_listos ALTER COLUMN archivo_origen DROP DEFAULT")
    cur.execute("SELECT COUNT(*) FROM stg.viajes_listos")
    return cur.fetchone()[0]


def pasar_estaciones(cur):
    """Estaciones de retiro y arribo que aún no estén en nucleo.estacion."""
    cur.execute("""
        INSERT INTO nucleo.estacion (codigo, nombre, lat, lon)
        SELECT DISTINCT ON (codigo) codigo, nombre, lat::numeric, lon::numeric
        FROM (
            SELECT estacion_retiro AS codigo, nombre_retiro AS nombre,
                   lat_retiro AS lat, lon_retiro AS lon FROM stg.viajes_listos
            UNION ALL
            SELECT estacion_arribo, nombre_arribo, lat_arribo, lon_arribo FROM stg.viajes_listos
        ) AS e
        ORDER BY codigo
        ON CONFLICT (codigo) DO NOTHING
    """)
    return cur.rowcount


def pasar_viajes(cur):
    """De texto a tipos reales. Si una fila viola un CHECK o FK, falla todo el mes (y no se guarda nada)."""
    cur.execute("""
        INSERT INTO nucleo.viaje (bici, genero, edad, estacion_retiro, estacion_arribo,
                                  fecha_hora_retiro, fecha_hora_arribo, duracion_min, archivo_origen)
        SELECT bici, genero, edad::smallint, estacion_retiro, estacion_arribo,
               fecha_hora_retiro::timestamp, fecha_hora_arribo::timestamp,
               duracion_min::numeric, archivo_origen
        FROM stg.viajes_listos
    """)
    return cur.rowcount


def main():
    carpeta = ultima_ejecucion()
    archivos = sorted(carpeta.glob("viajes_listos_*.csv.gz"))
    print(f"Carpeta: {carpeta}\nArchivos: {len(archivos)}")

    password = os.environ.get("PGPASSWORD") or getpass.getpass("Contraseña de postgres: ")
    total = 0
    with psycopg.connect(**CONEXION, password=password) as con:
        for ruta in archivos:
            archivo = ruta.name
            inicio = time.time()
            with con.transaction(), con.cursor() as cur:  # cada mes es todo o nada
                if ya_cargado(cur, archivo):
                    anotar("omitido", archivo, 0, "OK", "ya estaba en nucleo.viaje")
                    continue
                filas_stg = copiar_a_stg(cur, ruta, archivo)
                anotar("stg", archivo, filas_stg, "OK")
                nuevas = pasar_estaciones(cur)
                anotar("nucleo.estacion", archivo, nuevas, "OK", "estaciones nuevas")
                filas_nucleo = pasar_viajes(cur)
                cuadra = filas_nucleo == filas_stg
                anotar("nucleo.viaje", archivo, filas_nucleo,
                       "OK" if cuadra else "ERROR",
                       f"stg={filas_stg:,} nucleo={filas_nucleo:,} · {time.time() - inicio:.0f} s")
                if not cuadra:
                    raise SystemExit("La conciliación no cuadra, se deshace este mes.")
                cur.execute("TRUNCATE stg.viajes_listos")
                total += filas_nucleo

        with con.cursor() as cur:
            cur.execute("SELECT COUNT(*), COUNT(DISTINCT archivo_origen) FROM nucleo.viaje")
            viajes, meses = cur.fetchone()
            cur.execute("SELECT COUNT(*) FROM nucleo.estacion")
            estaciones = cur.fetchone()[0]
    anotar("resumen", "nucleo", viajes, "OK",
           f"{meses} meses · {estaciones} estaciones · {total:,} cargados en esta corrida")


if __name__ == "__main__":
    main()
