# Base de datos Ecobici · Pasos 1 a 4

Guía para el equipo **Los Campechanos** (Carlos, Edson, Francisco). Explica cómo pasamos los viajes limpios del ETL (Avance 3) a PostgreSQL, siguiendo la Nota 12.

## La idea en una frase

El ETL nos dejó 9 archivos limpios (`viajes_listos_2026_01.csv.gz` a `_09`). Ahora los metemos a una base de datos para poder consultarlos con SQL y después conectarlos a Power BI.

```
CSV limpios  →  stg  →  nucleo  →  bi  →  Power BI
 (Python)      (recibe)  (valida)   (estrella)
```

La base tiene tres "cajones" (en PostgreSQL se llaman **esquemas**):

| Esquema | Para qué sirve | Ejemplo de la vida real |
|---|---|---|
| `stg` | Recibe el CSV tal cual, todo como texto. | La bodega donde se descargan las cajas sin abrir. |
| `nucleo` | Guarda los datos con su tipo correcto y con reglas. | El almacén ordenado, donde se revisa cada caja. |
| `bi` | El modelo estrella, listo para gráficas. | El aparador de la tienda. |

## Paso 1. Instalar PostgreSQL

- PostgreSQL 17 desde postgresql.org (instalador de EDB). Trae **pgAdmin 4**, que es el programa con ventanas para usar la base.
- Al instalar pide una contraseña para el usuario `postgres`. **Hay que apuntarla**, la pide Python después.
- Puerto 5432 y lo demás por defecto.

## Paso 2. Crear la base

En pgAdmin: *Servers > PostgreSQL 17 > Databases*, clic derecho, *Create > Database*, nombre **`ecobici_bi`**.

## Paso 3. Crear las tablas · `sql/01_crear_estructura.sql`

Clic derecho en `ecobici_bi` > *Query Tool*, se abre el archivo y se ejecuta con ▶ (F5). Crea **8 tablas**:

- `stg.viajes_listos`: las 16 columnas del CSV, **todas como texto**. Así la carga nunca truena por un tipo de dato.
- `nucleo.estacion`: una fila por estación. El código es el número CE del nombre (`059`, `271-272`).
- `nucleo.viaje`: una fila por viaje, ya con números, fechas, etc.
- `bi.dim_estacion`, `bi.dim_fecha`, `bi.dim_hora`, `bi.dim_perfil` y `bi.hecho_viaje`: la estrella (se llenan en el paso 5).

Tres conceptos que aparecen en el script:

- **Llave primaria (PK)**: el dato que identifica cada fila sin repetirse. Como la matrícula de un alumno. En `nucleo.estacion` es el código; en `nucleo.viaje` es un número automático (`GENERATED ALWAYS AS IDENTITY`).
- **Llave foránea (FK)**: un dato que apunta a otra tabla. `nucleo.viaje.estacion_retiro` tiene que existir en `nucleo.estacion`. Si no existe, la base no deja guardar el viaje.
- **CHECK**: una regla que la base revisa sola. Por ejemplo: edad entre 18 y 99, duración de al menos 1 minuto, género solo `M`, `F`, `O` o `?`, y que la llegada sea después de la salida. Son las mismas reglas del ETL, pero ahora "blindadas" dentro de la base.

## Paso 4. Cargar los viajes · `src/cargar_bd.py`

En la terminal de VS Code, desde la carpeta del proyecto:

```
pip install "psycopg[binary]"
python src/cargar_bd.py
```

Pide la contraseña de `postgres` y carga **mes por mes**. Para cada mes:

1. Vacía `stg`.
2. Copia el CSV.gz a `stg` con `COPY`, leyéndolo en pedacitos de 1 MB. No se abre en pandas, por eso funciona en una laptop de 8 GB de RAM.
3. Agrega a `nucleo.estacion` las estaciones que todavía no estén.
4. Pasa los viajes a `nucleo.viaje` convirtiendo el texto a su tipo real. Aquí actúan los CHECK y las FK.
5. **Concilia**: filas en `stg` = filas en `nucleo`. Si no cuadra, se deshace ese mes.

Detalles importantes:

- **Todo o nada**: cada mes es una transacción. Si algo falla a la mitad, ese mes no queda guardado a medias.
- **Se puede volver a correr**: si un mes ya está en `nucleo.viaje`, se lo salta. No duplica.
- **Bitácora**: cada paso queda en `data/processed/bd/bitacora_carga.csv` (fecha, etapa, archivo, filas, resultado), igual que `anotar()` de la Nota 11.

**Resultado:** 9 meses cargados, **13,706,692 viajes** en `nucleo.viaje`, los mismos que dejó el ETL.

### Cómo comprobarlo en pgAdmin

```sql
-- viajes por archivo (deben ser 9 filas)
SELECT archivo_origen, COUNT(*) AS viajes
FROM nucleo.viaje
GROUP BY archivo_origen
ORDER BY archivo_origen;

-- total de viajes y de estaciones
SELECT (SELECT COUNT(*) FROM nucleo.viaje)    AS viajes,
       (SELECT COUNT(*) FROM nucleo.estacion) AS estaciones;
```

## Lo que sigue: paso 5

Correr `sql/02_cargar_bi.sql` para llenar la estrella: primero las dimensiones (fecha, hora, estación y perfil), luego el hecho (1 fila = 1 viaje), los índices y la vista `bi.v_viajes_powerbi`. Power BI importa las tablas del esquema `bi` (ver `docs/final/power_query_y_modelo.md`).
