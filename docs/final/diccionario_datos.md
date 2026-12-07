# Modelo dimensional y diccionario de datos

Base de datos: `ecobici_bi` en PostgreSQL 17. Se crea con `sql/01_crear_estructura.sql` y se llena con `src/cargar_bd.py` y `sql/02_cargar_bi.sql`.

## Proceso de negocio y granularidad

- **Proceso de negocio:** el préstamo de una bicicleta Ecobici, desde que se retira en una estación hasta que se entrega en otra (o en la misma).
- **Granularidad de la tabla de hechos:** una fila de `bi.hecho_viaje` es un viaje. Hay 13,706,692 filas (enero a septiembre de 2026, después de las 9 reglas del ETL).
- **Medidas base:** el conteo de viajes (cada fila vale 1) y `duracion_min`. La bicicleta (`bici`) se guarda como dimensión degenerada para contar bicis distintas.
- **No hay ID de usuario** en los datos abiertos, así que todo se mide en viajes y no en personas.

## Separación por etapas

| Esquema | Para qué sirve | Tablas |
|---|---|---|
| `stg` | Recibe un mes del CSV tal cual, todo como texto. Se vacía después de cada mes. | `stg.viajes_listos` |
| `nucleo` | Datos con su tipo correcto, llaves y restricciones. | `nucleo.estacion`, `nucleo.viaje` |
| `bi` | Modelo estrella que consume Power BI. | `bi.dim_fecha`, `bi.dim_hora`, `bi.dim_estacion`, `bi.dim_perfil`, `bi.hecho_viaje`, vista `bi.v_viajes_powerbi` |

## Diagrama del modelo estrella

GitHub dibuja este diagrama automáticamente.

```mermaid
erDiagram
    dim_fecha    ||--o{ hecho_viaje : "id_fecha"
    dim_hora     ||--o{ hecho_viaje : "id_hora"
    dim_estacion ||--o{ hecho_viaje : "id_estacion_retiro"
    dim_estacion ||--o{ hecho_viaje : "id_estacion_arribo"
    dim_perfil   ||--o{ hecho_viaje : "id_perfil"

    hecho_viaje {
        bigint id_viaje PK
        int id_fecha FK
        smallint id_hora FK
        int id_estacion_retiro FK
        int id_estacion_arribo FK
        int id_perfil FK
        text bici
        numeric duracion_min
    }
    dim_fecha {
        int id_fecha PK
        date fecha
        smallint anio
        smallint mes
        text nombre_mes
        smallint dia
        smallint dia_semana
        text nombre_dia
        text tipo_dia
    }
    dim_hora {
        smallint id_hora PK
        text franja
    }
    dim_estacion {
        int id_estacion PK
        text codigo
        text nombre
        numeric lat
        numeric lon
        text alcaldia
        text colonia
    }
    dim_perfil {
        int id_perfil PK
        text genero
        smallint edad
        text grupo_edad
    }
```

Todas las relaciones son de uno a muchos, de la dimensión hacia el hecho. `dim_estacion` se usa dos veces: una para la estación de retiro y otra para la de arribo (dimensión de rol).

## Diccionario de la capa bi

### bi.hecho_viaje (1 fila = 1 viaje, 13,706,692 filas)

| Campo | Tipo | Llave | Descripción | Unidad o valores |
|---|---|---|---|---|
| id_viaje | BIGINT | PK | Mismo identificador que `nucleo.viaje` | Entero |
| id_fecha | INTEGER | FK a dim_fecha | Fecha del retiro en formato AAAAMMDD | 20251231 a 20260930 |
| id_hora | SMALLINT | FK a dim_hora | Hora del retiro | 0 a 23 |
| id_estacion_retiro | INTEGER | FK a dim_estacion | Estación donde se tomó la bici | Entero |
| id_estacion_arribo | INTEGER | FK a dim_estacion | Estación donde se entregó | Entero |
| id_perfil | INTEGER | FK a dim_perfil | Combinación de género y edad de quien viajó | Entero |
| bici | TEXT | No | Número de la bicicleta | Texto |
| duracion_min | NUMERIC(6,2) | No | Arribo menos retiro | Minutos, mayor o igual a 1 |

### bi.dim_fecha (274 filas, del 31 de diciembre de 2025 al 30 de septiembre de 2026)

Empieza el 31 de diciembre porque 77 viajes del archivo de enero se retiraron ese día y terminaron el 1 de enero.

| Campo | Tipo | Llave | Descripción | Unidad o valores |
|---|---|---|---|---|
| id_fecha | INTEGER | PK | Fecha como número | AAAAMMDD |
| fecha | DATE | Única | Fecha | AAAA-MM-DD |
| anio | SMALLINT | No | Año | 2025, 2026 |
| mes | SMALLINT | No | Mes | 1 a 12 |
| nombre_mes | TEXT | No | Nombre del mes | Enero a Diciembre |
| dia | SMALLINT | No | Día del mes | 1 a 31 |
| dia_semana | SMALLINT | No | Día de la semana ISO | 1 = lunes, 7 = domingo |
| nombre_dia | TEXT | No | Nombre del día | Lunes a Domingo |
| tipo_dia | TEXT | No | Si es fin de semana | Entre semana, Fin de semana (sábado y domingo) |

### bi.dim_hora (24 filas)

| Campo | Tipo | Llave | Descripción | Unidad o valores |
|---|---|---|---|---|
| id_hora | SMALLINT | PK | Hora del retiro | 0 a 23 |
| franja | TEXT | No | Parte del día | 1 Madrugada (0-5), 2 Mañana (6-11), 3 Tarde (12-17), 4 Noche (18-23) |

### bi.dim_estacion (677 filas)

| Campo | Tipo | Llave | Descripción | Unidad o valores |
|---|---|---|---|---|
| id_estacion | INTEGER | PK | Llave sustituta | Entero |
| codigo | TEXT | Única | Código CE de la estación | "001", "271-272" |
| nombre | TEXT | No | Nombre del catálogo GBFS | "CE-027 Reforma- Havre" |
| lat | NUMERIC(10,7) | No | Latitud | Grados, 19.0 a 20.0 |
| lon | NUMERIC(10,7) | No | Longitud | Grados, -99.5 a -98.8 |
| alcaldia | TEXT | No | Alcaldía de la estación | Vacío por ahora (ver limitaciones) |
| colonia | TEXT | No | Colonia de la estación | Vacío por ahora |

### bi.dim_perfil (una fila por combinación de género y edad)

| Campo | Tipo | Llave | Descripción | Unidad o valores |
|---|---|---|---|---|
| id_perfil | INTEGER | PK | Llave sustituta | Entero |
| genero | TEXT | Única junto con edad | Género registrado | M, F, O, ? (sin dato) |
| edad | SMALLINT | Única junto con genero | Edad registrada | Años, 18 a 99 |
| grupo_edad | TEXT | No | Grupo de edad | 18-24, 25-34, 35-44, 45-54, 55-64, 65+ |

### bi.v_viajes_powerbi (vista)

Une el hecho con todas sus dimensiones en una sola tabla plana. No la usa el informe de Power BI (el informe importa las tablas por separado para respetar la estrella), pero sirve para consultas rápidas en pgAdmin.

## Diccionario de las capas stg y nucleo

| Tabla | Granularidad | Llaves y restricciones |
|---|---|---|
| `stg.viajes_listos` | 1 fila = 1 viaje del CSV `viajes_listos_2026_MM.csv.gz`, 17 columnas de texto | Ninguna. Se vacía después de pasar cada mes a nucleo |
| `nucleo.estacion` | 1 fila = 1 estación | PK `codigo`; CHECK de latitud y longitud dentro de la CDMX |
| `nucleo.viaje` | 1 fila = 1 viaje | PK `id_viaje`; FK de las dos estaciones; CHECK de género, edad entre 18 y 99, duración de al menos 1 minuto y arribo posterior al retiro |

## Comprobaciones del modelo

Las consultas están en `sql/04_controles.sql`:

- K1 y K2: los conteos de nucleo y bi son iguales (13,706,692) y cuadran por mes con `conciliacion.csv` del ETL.
- K3: la suma y la media de `duracion_min` son iguales en nucleo y bi.
- K4: no hay llaves repetidas en el hecho ni en las dimensiones.
- K5: no hay viajes sin fecha, hora, estación o perfil.
- K6 y K7: tamaño de cada dimensión y los 77 viajes del 31 de diciembre de 2025.
