"""ETL reproducible de viajes Ecobici CDMX 2026 (Avance 3).

Extrae los archivos mensuales de viajes y el catálogo de estaciones, los
integra, aplica en orden las 9 reglas de negocio de scripts/cleaning_rules.json
(en el avance 3 se retiraron 'género desconocido' y 'origen igual a destino'),
separa conservados y excluidos (con la regla que los excluyó), concilia los
conteos, calcula la estadística descriptiva y genera la bitácora automática.

Uso (desde la raíz del repositorio):
    python src/etl_ecobici.py
    python src/etl_ecobici.py --meses 09            # prueba rápida con un mes
    python src/etl_ecobici.py --comparar_con data/processed/avance3/<ejecucion_anterior>

Los archivos crudos de data/raw/ no se modifican.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DIR_VIAJES = RAIZ / "data" / "raw" / "trips"
ARCHIVO_CATALOGO = RAIZ / "data" / "raw" / "stations" / "station_information.json"
ARCHIVO_REGLAS = RAIZ / "scripts" / "cleaning_rules.json"
DIR_SALIDAS = RAIZ / "data" / "processed" / "avance3"
DIR_BITACORA = RAIZ / "bitacora"

#sirve para vaidar que el aarchivo venga completo 
COLUMNAS = [
    "Genero_Usuario", "Edad_Usuario", "Bici", "Ciclo_Estacion_Retiro",
    "Fecha_Retiro", "Hora_Retiro", "Ciclo_EstacionArribo", "Fecha_Arribo", "Hora_Arribo",
]
#conesto panta jala las fechas horarios
FORMATO_FECHA = "%d/%m/%Y %H:%M:%S"
#nombres cortos de las columnas que se van a usar en el proceso 
CAMPOS = {"genero": "Genero_Usuario", "edad": "edad", "duracion_min": "duracion_min"}
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
#nuestra division de edades que vamos a utilizarn pregunta 3
GRUPOS_EDAD = [(18, 30, "18-29"), (30, 45, "30-44"), (45, 60, "45-59"), (60, 100, "60+")]
RESPONSABLES = {
    "extraer": "Edson Joel Carrera Ávila",
    "retirar_repetidas": "Edson Joel Carrera Ávila",
    "normalizar": "Edson Joel Carrera Ávila",
    "integrar_catalogo": "Edson Joel Carrera Ávila",
    "regla": "Edson Joel Carrera Ávila",
    "preparar": "Carlos Josafat Fragoso Palma",
    "guardar": "Carlos Josafat Fragoso Palma",
    "conciliar": "Carlos Josafat Fragoso Palma",
    "estadistica": "Francisco Javier García Rojas",
    "reproducibilidad": "Carlos Josafat Fragoso Palma",
}

bitacora = [] #lista donde guarda los renglones de la bitacora
ARCHIVO_ACTUAL = {"nombre": ""}

#nota 11 
# anotar() es la bitácora automática
#cada paso del ETL registra filas antes y después
# quién lo hizo y qué regla aplicó. Al final se guarda en bitacora.csv y 
# con eso hacemos la conciliación.
def anotar(paso, antes, despues, detalle, regla="", resultado="Correcto", observaciones=""):
    """Adaptación de anotar() de la Nota 11 con responsable, regla, resultado y observaciones."""
    bitacora.append({
        "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
        "archivo": ARCHIVO_ACTUAL["nombre"],
        "paso": paso,
        "filas_antes": int(antes),
        "filas_despues": int(despues),
        "detalle": detalle,
        "responsable": RESPONSABLES.get(paso.split(" ")[0], ""),
        "regla": regla,
        "resultado": resultado,
        "observaciones": observaciones,
    })


# ---------------------------------------------------------------- extracción
#Las reglas están en un JSON aparte para no tocar el código. 
#Esta función las carga y valida que no venga vacío ni traiga reglas que decidimos 
#quitar en el Avance 3, para no borrar viajes que sí son válidos ejmp los viajes redondos
def cargar_reglas(archivo):
    with open(archivo, encoding="utf-8") as f:
        reglas = json.load(f)["rules"]
    if not reglas:
        raise ValueError("El archivo de reglas está vacío.")
    retiradas = {"unknown_gender", "same_origin_destination"} & {r["id"] for r in reglas}
    if retiradas:
        raise ValueError(f"Reglas retiradas en el avance 3 siguen en el archivo: {sorted(retiradas)}")
    return reglas

#extraer_catalogo lee las estaciones oficiales
def extraer_catalogo(archivo):
    #abre el JSON de estaciones y lo vuelve datos de Python.
    with open(archivo, encoding="utf-8") as f:
        datos = json.load(f)
    catalogo = pd.json_normalize(datos["data"]["stations"])
    #se queda solo con 6 columnas id, código corto,
    # nombre, latitud, longitud y capacidad. El resto se tir
    catalogo = catalogo[["station_id", "short_name", "name", "lat", "lon", "capacity"]]
    catalogo = catalogo.astype({"station_id": "string", "short_name": "string"})
    if catalogo["short_name"].duplicated().any():
        raise ValueError("El catálogo tiene short_name repetidos: la unión dejaría de ser muchos a uno.")
    return catalogo

#lee un CSV de viajes un mes todo entra como texto los tipos se ponen en la normalizacion
def extraer(archivo):
    tabla = pd.read_csv(archivo, dtype="string", keep_default_na=False, na_values=["", "NULL"])
    if list(tabla.columns) != COLUMNAS:
        raise ValueError(f"{archivo.name}: columnas inesperadas {list(tabla.columns)}")
    return tabla


def periodo_de(archivo):
    m = re.search(r"(\d{4})_(\d{2})", archivo.stem)
    if not m:
        raise ValueError(f"{archivo.name}: el nombre no contiene AAAA_MM")
    return int(m.group(1)), int(m.group(2))
#En la extracción validamos la entrada antes de limpiar que el CSV traiga 
#exactamente las columnas esperadas, que el catálogo no tenga códigos repetidos
#para que la unión con estaciones no duplique viajes, y que cada archivo diga su mes 
# en el nombre.

# ----------------------------------------------------------- transformación
#normalizar() pone cada dato con su tipo correcto. Quita espacios sobrantes, convierte
#la edad a número y junta fecha + hora en una fecha real. Si alguna fecha no se puede
#leer, truena. Luego calcula tres columnas nuevas: la duración en minutos
#(arribo menos retiro), el día de la semana y la hora del retiro que respondes las questions
def normalizar(tabla):
    r = tabla.copy()
    for col in ["Genero_Usuario", "Ciclo_Estacion_Retiro", "Ciclo_EstacionArribo", "Bici"]:
        r[col] = r[col].str.strip()
    r["edad"] = pd.to_numeric(r["Edad_Usuario"], errors="coerce")
    r["fecha_hora_retiro"] = pd.to_datetime(r["Fecha_Retiro"] + " " + r["Hora_Retiro"],
                                            format=FORMATO_FECHA, errors="coerce")
    r["fecha_hora_arribo"] = pd.to_datetime(r["Fecha_Arribo"] + " " + r["Hora_Arribo"],
                                            format=FORMATO_FECHA, errors="coerce")
    fallos = int(r["fecha_hora_retiro"].isna().sum() + r["fecha_hora_arribo"].isna().sum())
    if fallos:
        raise ValueError(f"{fallos} fechas u horas no válidas: revisar la fuente antes de continuar")
    r["duracion_min"] = (r["fecha_hora_arribo"] - r["fecha_hora_retiro"]).dt.total_seconds() / 60
    r["dia_semana"] = r["fecha_hora_retiro"].dt.dayofweek  # 0 = lunes
    r["hora"] = r["fecha_hora_retiro"].dt.hour
    return r

#integrar() pega a cada viaje los datos de su estación de retiro y de arribo 
#nombre, lat, lon, capacidad desde el catálogo. Es un left join muchos a uno, 
#y al final revisa que no haya cambiado el número de filas osea que no se dupliquen viajes
def integrar(tabla, catalogo):
    """Left join muchos a uno con el catálogo, una vez por cada extremo del viaje."""
    cat = catalogo.rename(columns={"name": "nombre", "capacity": "capacidad"})
    r = tabla.merge(cat.add_suffix("_retiro"), how="left", left_on="Ciclo_Estacion_Retiro",
                    right_on="short_name_retiro", validate="m:1", indicator="_union_retiro")
    r = r.merge(cat.add_suffix("_arribo"), how="left", left_on="Ciclo_EstacionArribo",
                right_on="short_name_arribo", validate="m:1", indicator="_union_arribo")
    if len(r) != len(tabla):
        raise ValueError("La unión con el catálogo cambió el número de filas.")
    r.index = tabla.index
    return r

#recibe una regla del JSON y dice qué viajes la rompen True = se excluye.
#Sabe evaluar varios tipos viaje fuera del mes del archivo, estaciones con cierto 
#código, campo vacío, igual a, menor que o mayor que ej duración < 1 min
def condicion(tabla, regla, periodo):
    """Devuelve True en las filas que la regla excluye (misma lógica que scripts/clean_trips.py)."""
    op = regla["operator"]
    if op == "outside_period":
        anio, mes = periodo
        return (tabla["fecha_hora_arribo"].dt.year != anio) | (tabla["fecha_hora_arribo"].dt.month != mes)
    if op == "same_station":
        return tabla["Ciclo_Estacion_Retiro"] == tabla["Ciclo_EstacionArribo"]
    if op in ("station_pattern", "station_equals"):
        def prueba(s):
            s = s.fillna("")
            return s.str.match(regla["pattern"]) if op == "station_pattern" else s == regla["value"]
        return prueba(tabla["Ciclo_Estacion_Retiro"]) | prueba(tabla["Ciclo_EstacionArribo"])
    serie = tabla[CAMPOS[regla["field"]]]
    if op == "is_null":
        mascara = serie.isna()
    elif op == "eq":
        mascara = serie == regla["value"]
    elif op == "lt":
        mascara = serie < regla["value"]
    elif op == "gt":
        mascara = serie > regla["value"]
    else:
        raise ValueError(f"Operador no soportado: {op}")
    if "days" in regla:
        mascara = mascara & tabla["dia_semana"].isin(regla["days"])
    return mascara.fillna(False).astype(bool)

#recorre todas las reglas en orden le pone por k se excluyeron 
def aplicar_reglas(tabla, reglas, periodo):
    """Aplica las reglas en orden. Cada una solo cuenta lo que no excluyó una anterior."""
    motivo = pd.Series(pd.NA, index=tabla.index, dtype="string")
    controles = {}
    for regla in reglas:
        mascara = condicion(tabla, regla, periodo)
        controles[regla["id"]] = mascara
        nuevas = mascara & motivo.isna()
        antes = int(motivo.isna().sum())
        motivo[nuevas] = regla["id"]
        anotar(f"regla {regla['id']}", antes, antes - int(nuevas.sum()), regla["description"][:200],
               regla=f"{regla['operator']} {regla.get('field', '')} {regla.get('value', regla.get('pattern', ''))}"
                     + (f" días {regla['days']}" if "days" in regla else ""),
               resultado="Con observaciones" if regla["id"].startswith("long_trip") else "Correcto",
               observaciones=(f"{int(nuevas.sum())} excluidos; {int(mascara.sum())} cumplen la condición sin importar el orden"
                              + ("; umbral pendiente de validar con el área operativa" if regla["id"].startswith("long_trip") else "")))
    return motivo, pd.DataFrame(controles).astype("int8")


#arma la tabla final con las columans que ocupamos revisa que nungun viaje 
#conservado tenga estación que no esté en el catálogo y ordena por fecha lo warda
#en lsitos
def preparar(limpios):
    s = pd.DataFrame({
        "bici": limpios["Bici"],
        "genero": limpios["Genero_Usuario"],
        "edad": limpios["edad"].astype("Int64"),
        "estacion_retiro": limpios["Ciclo_Estacion_Retiro"],
        "nombre_retiro": limpios["nombre_retiro"],
        "lat_retiro": limpios["lat_retiro"],
        "lon_retiro": limpios["lon_retiro"],
        "estacion_arribo": limpios["Ciclo_EstacionArribo"],
        "nombre_arribo": limpios["nombre_arribo"],
        "lat_arribo": limpios["lat_arribo"],
        "lon_arribo": limpios["lon_arribo"],
        "fecha_hora_retiro": limpios["fecha_hora_retiro"],
        "fecha_hora_arribo": limpios["fecha_hora_arribo"],
        "duracion_min": limpios["duracion_min"].round(2),
        "dia_semana": limpios["dia_semana"].astype("int8"),
        "hora": limpios["hora"].astype("int8"),
    })
    if s["nombre_retiro"].isna().any() or s["nombre_arribo"].isna().any():
        raise ValueError("Hay viajes conservados sin estación en el catálogo.")
    return s.sort_values(["fecha_hora_retiro", "bici"]).reset_index(drop=True)

#usamos una firma si e corre el etl y sale la misima huella el resuiltado es identico
#esto muestra la reproducibilidad del proceso y que no se modificaron los datos
def huella(tabla):
    """Huella SHA-256 del contenido, para comparar ejecuciones."""
    valores = pd.util.hash_pandas_object(tabla, index=False).to_numpy()
    return hashlib.sha256(valores.tobytes()).hexdigest()


# ----------------------------------------------------------------- un mes
#etl completo de un mes llama a todos los anteriores bro en orden y despues a anotar
def procesar_mes(archivo, catalogo, reglas, carpeta, compactos):
    ARCHIVO_ACTUAL["nombre"] = str(archivo.relative_to(RAIZ))
    periodo = periodo_de(archivo)
    etiqueta = f"{periodo[0]}_{periodo[1]:02d}"

    crudos = extraer(archivo)
    anotar("extraer", len(crudos), len(crudos), "Lectura completa del CSV mensual como texto",
           regla="Nueve columnas esperadas en el mismo orden; NULL y vacío se leen como ausentes",
           observaciones=f"Edad ausente: {int(crudos['Edad_Usuario'].isna().sum())}")

    repetidas = crudos.loc[crudos.duplicated()].copy()
    sin_repetir = crudos.drop_duplicates().copy()
    anotar("retirar_repetidas", len(crudos), len(sin_repetir), "Conservar una copia de cada fila idéntica",
           regla="Eliminar copias exactas en las nueve columnas", observaciones=f"{len(repetidas)} copias exactas")

    normalizados = normalizar(sin_repetir)
    anotar("normalizar", len(sin_repetir), len(normalizados),
           "Edad numérica, fechas datetime, duracion_min, día de la semana y hora",
           regla="Formato declarado %d/%m/%Y %H:%M:%S; si una fecha no convierte el proceso se detiene",
           observaciones="0 fallos de conversión de fecha")

    integrados = integrar(normalizados, catalogo)
    sin_ret = int(integrados["_union_retiro"].ne("both").sum())
    sin_arr = int(integrados["_union_arribo"].ne("both").sum())
    codigos = sorted(set(integrados.loc[integrados["_union_retiro"].ne("both"), "Ciclo_Estacion_Retiro"])
                     | set(integrados.loc[integrados["_union_arribo"].ne("both"), "Ciclo_EstacionArribo"]))
    anotar("integrar_catalogo", len(normalizados), len(integrados),
           "Left join muchos a uno con el catálogo por código de estación (retiro y arribo)",
           regla="short_name único en el catálogo; validate='m:1'; filas antes = filas después",
           resultado="Correcto" if not codigos else "Con observaciones",
           observaciones=f"Sin correspondencia: {sin_ret} retiros y {sin_arr} arribos; códigos {codigos}; los excluyen las reglas 2 y 3")

    motivo, controles = aplicar_reglas(integrados, reglas, periodo)
    conserva = motivo.isna()
    limpios = integrados.loc[conserva]
    excluidos = integrados.loc[~conserva, COLUMNAS].copy()
    excluidos["regla_excluyente"] = motivo[~conserva]

    listos = preparar(limpios)
    anotar("preparar", len(limpios), len(listos), "Columnas y tipos acordados para la carga posterior",
           regla="Una fila por viaje; edad Int64; nombre y coordenadas de ambas estaciones",
           observaciones="Todos los viajes conservados tienen estación en el catálogo")

    por_regla = excluidos["regla_excluyente"].value_counts()
    if (len(crudos) != len(repetidas) + len(limpios) + len(excluidos)
            or int(por_regla.sum()) != len(excluidos) or len(listos) != len(limpios)):
        raise ValueError(f"{archivo.name}: los conteos no cuadran")

    gz = {"method": "gzip", "compresslevel": 6, "mtime": 0}
    for sub in ["listos", "excluidos", "repetidas", "controles"]:
        (carpeta / sub).mkdir(exist_ok=True)
    listos.to_csv(carpeta / "listos" / f"viajes_listos_{etiqueta}.csv.gz", index=False,
                  date_format="%Y-%m-%d %H:%M:%S", compression=gz)
    excluidos.to_csv(carpeta / "excluidos" / f"viajes_excluidos_{etiqueta}.csv.gz", index=False, compression=gz)
    repetidas.to_csv(carpeta / "repetidas" / f"viajes_repetidos_{etiqueta}.csv", index=False)
    pd.concat([integrados[["Bici", "Fecha_Retiro", "Hora_Retiro"]], controles], axis=1) \
        .to_csv(carpeta / "controles" / f"controles_{etiqueta}.csv.gz", index=False, compression=gz)
    anotar("guardar", len(listos), len(listos), "listos, excluidos (con regla_excluyente), repetidas y controles",
           regla="Exportar sin índice; los crudos de data/raw no se modifican",
           observaciones=str(carpeta.relative_to(RAIZ)))

    compactos.append(pd.DataFrame({
        "estacion_retiro": limpios["Ciclo_Estacion_Retiro"].astype("category"),
        "estacion_arribo": limpios["Ciclo_EstacionArribo"].astype("category"),
        "fecha": limpios["fecha_hora_retiro"].dt.normalize(),
        "hora": limpios["hora"].astype("int8"),
        "dia_semana": limpios["dia_semana"].astype("int8"),
        "edad": limpios["edad"].astype("int16"),
        "genero": limpios["Genero_Usuario"].astype("category"),
        "duracion_min": limpios["duracion_min"].astype("float32"),
        "bici": limpios["Bici"],
        "fecha_hora_retiro": limpios["fecha_hora_retiro"],
    }))

    print(f"[OK] {archivo.name}: {len(crudos):,} leídos = {len(repetidas):,} repetidas + "
          f"{len(excluidos):,} excluidos + {len(limpios):,} conservados")
    return {
        "mes": etiqueta, "leidos": len(crudos), "repetidas": len(repetidas),
        "excluidos": len(excluidos), "conservados": len(limpios),
        "pct_conservado": round(100 * len(limpios) / len(crudos), 2),
        **{f"excl_{r['id']}": int(por_regla.get(r["id"], 0)) for r in reglas},
        "huella_listos": huella(listos),
    }


# --------------------------------------------------------- conciliación global
#Conciliamos a dos niveles, por mes y global. El total cumple leídos = repetidas + excluidos + conservados
#cada excluido tiene una sola regla y revisamos que no haya viajes duplicados entre meses. 
#El resultado queda en conciliacion.csv y en la bitácora Esos conservados son los 13,706,692 que después cuadran con PostgreSQL
def conciliar(filas, compacto, reglas, carpeta):
    ARCHIVO_ACTUAL["nombre"] = "todos los meses"
    tabla = pd.DataFrame(filas)
    num = tabla.drop(columns=["mes", "huella_listos", "pct_conservado"]).sum()
    total = {"mes": "total", **{k: int(v) for k, v in num.items()},
             "pct_conservado": round(100 * num["conservados"] / num["leidos"], 2), "huella_listos": ""}
    tabla = pd.concat([tabla, pd.DataFrame([total])], ignore_index=True)
    tabla.to_csv(carpeta / "conciliacion.csv", index=False)

    suma_reglas = sum(total[f"excl_{r['id']}"] for r in reglas)
    cuadra = (total["leidos"] == total["repetidas"] + total["excluidos"] + total["conservados"]
              and suma_reglas == total["excluidos"])
    rep_entre = int(compacto[["bici", "fecha_hora_retiro"]].duplicated(keep=False).sum())
    anotar("conciliar", total["leidos"], total["conservados"],
           f"{total['leidos']} leídos = {total['repetidas']} repetidas + {total['excluidos']} excluidos + {total['conservados']} conservados",
           regla="leídos = repetidas + excluidos + conservados; la suma de las reglas = excluidos; listos deriva de conservados",
           resultado="Correcto" if cuadra and rep_entre == 0 else "Con observaciones",
           observaciones=f"Suma por regla: {suma_reglas}; claves Bici + retiro repetidas entre archivos: {rep_entre}")
    if not cuadra:
        raise ValueError("La conciliación global no cuadra")
    return tabla


# ------------------------------------------------------------- estadística
def estadistica(c, carpeta):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ARCHIVO_ACTUAL["nombre"] = "listos (todos los meses)"
    dest = carpeta / "estadistica"
    dest.mkdir(exist_ok=True)
    n = len(c)
    res = {"viajes": n}

    # M1. Estaciones: frecuencia de retiros y viajes diarios (media y desviación estándar)
    f = c["estacion_retiro"].astype(str).value_counts()
    t1 = pd.DataFrame({"estacion": f.index, "viajes": f.values, "porcentaje": (100 * f.values / n).round(3)})
    t1["porcentaje_acumulado"] = t1["porcentaje"].cumsum().round(2)
    fechas = pd.date_range(c["fecha"].min(), c["fecha"].max(), freq="D")
    diarios = (c.groupby([c["estacion_retiro"].astype(str), "fecha"]).size()
               .unstack(fill_value=0).reindex(columns=fechas, fill_value=0))
    t1 = t1.merge(pd.DataFrame({"estacion": diarios.index, "media_diaria": diarios.mean(axis=1).round(2).values,
                                "desv_est_diaria": diarios.std(axis=1, ddof=1).round(2).values}), on="estacion")
    t1.to_csv(dest / "m1_estaciones.csv", index=False)
    k = int(np.ceil(len(t1) * .10))
    res["m1_estaciones"] = {
        "estaciones": len(t1), "max": t1.iloc[0].to_dict(), "min": t1.iloc[-1].to_dict(),
        "razon_max_min": round(float(t1.iloc[0]["viajes"] / t1.iloc[-1]["viajes"]), 1),
        "pct_10pct_estaciones": round(float(t1["porcentaje"].head(k).sum()), 2), "n_10pct": k,
        "mediana_media_diaria": round(float(t1["media_diaria"].median()), 1),
        "menos_usadas": t1.tail(5)["estacion"].tolist(),
    }

    # M2. Hora y día de la semana: frecuencias y porcentajes
    fh = c["hora"].value_counts().reindex(range(24), fill_value=0)
    fd = c["dia_semana"].value_counts().reindex(range(7), fill_value=0)
    t2h = pd.DataFrame({"hora": fh.index, "viajes": fh.values, "porcentaje": (100 * fh.values / n).round(2)})
    t2d = pd.DataFrame({"dia": DIAS, "viajes": fd.values, "porcentaje": (100 * fd.values / n).round(2)})
    t2h.to_csv(dest / "m2_hora.csv", index=False)
    t2d.to_csv(dest / "m2_dia.csv", index=False)
    res["m2_tiempo"] = {
        "pct_16_19": round(float(t2h.loc[t2h["hora"].between(16, 19), "porcentaje"].sum()), 2),
        "viajes_16_19": int(t2h.loc[t2h["hora"].between(16, 19), "viajes"].sum()),
        "hora_max": t2h.loc[t2h["viajes"].idxmax()].to_dict(),
        "pct_8h": float(t2h.loc[8, "porcentaje"]),
        "lun_vie": int(fd[:5].sum()), "pct_lun_vie": round(100 * float(fd[:5].sum()) / n, 2),
        "sab_dom": int(fd[5:].sum()), "pct_sab_dom": round(100 * float(fd[5:].sum()) / n, 2),
    }

    # M3. Rutas origen-destino: frecuencias
    rutas = (c.groupby(["estacion_retiro", "estacion_arribo"], observed=True).size()
             .rename("viajes").reset_index().sort_values("viajes", ascending=False))
    rutas["porcentaje"] = (100 * rutas["viajes"] / n).round(4)
    rutas.head(200).to_csv(dest / "m3_rutas_top200.csv", index=False)
    res["m3_rutas"] = {"rutas_distintas": len(rutas), "top5": rutas.head(5).astype(str).to_dict(orient="records"),
                       "pct_top100": round(float(rutas["porcentaje"].head(100).sum()), 2),
                       "mediana_viajes_por_ruta": float(rutas["viajes"].median())}

    # M4. Grupo de edad por hora: porcentaje dentro del grupo
    etiquetas = pd.cut(c["edad"], bins=[g[0] for g in GRUPOS_EDAD] + [GRUPOS_EDAD[-1][1]],
                       right=False, labels=[g[2] for g in GRUPOS_EDAD])
    t4 = pd.crosstab(c["hora"], etiquetas, normalize="columns").mul(100).round(2)
    t4.to_csv(dest / "m4_edad_hora.csv")
    res["m4_edad"] = {"hora_pico_por_grupo": {g: int(t4[g].idxmax()) for g in t4.columns},
                      "pct_en_hora_pico": {g: float(t4[g].max()) for g in t4.columns},
                      "viajes_por_grupo": etiquetas.value_counts().sort_index().astype(int).to_dict()}

    # M5. Duración: media, mediana, desviación estándar, percentiles y regla 1.5 RIC
    d = c["duracion_min"].astype("float64")
    q = d.quantile([.1, .25, .5, .75, .9])
    ric = q[.75] - q[.25]
    res["m5_duracion"] = {"media": round(d.mean(), 2), "mediana": round(q[.5], 2), "desv_est": round(d.std(ddof=1), 2),
                          "p10": round(q[.1], 2), "q1": round(q[.25], 2), "q3": round(q[.75], 2), "p90": round(q[.9], 2),
                          "ric": round(ric, 2), "limite_1_5_ric": round(q[.75] + 1.5 * ric, 2),
                          "atipicos_1_5_ric": int((d > q[.75] + 1.5 * ric).sum())}
    tipo = np.where(c["dia_semana"] >= 5, "sábado y domingo", "lunes a viernes")
    t5 = d.groupby(tipo).describe(percentiles=[.25, .5, .75]).round(2)
    t5.to_csv(dest / "m5_duracion_tipo_dia.csv")
    res["m5_por_tipo_dia"] = t5[["mean", "50%", "std", "25%", "75%"]].to_dict(orient="index")

    with open(dest / "resultados.json", "w", encoding="utf-8") as fh_:
        json.dump(res, fh_, ensure_ascii=False, indent=2, default=str)

    # Gráficas
    azul, naranja = "#2a6f97", "#e07a1f"
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(t2h["hora"], t2h["porcentaje"], color=[naranja if 16 <= h <= 19 or h == 8 else azul for h in t2h["hora"]])
    ax.set(xlabel="Hora de retiro", ylabel="% de los viajes", xticks=range(0, 24, 2),
           title="Viajes por hora de retiro (ene–sep 2026)")
    fig.tight_layout(); fig.savefig(dest / "fig_hora.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(t2d["dia"], t2d["porcentaje"], color=[azul] * 5 + [naranja] * 2)
    ax.set(ylabel="% de los viajes", title="Viajes por día de la semana")
    fig.tight_layout(); fig.savefig(dest / "fig_dia.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(range(1, len(t1) + 1), t1["porcentaje_acumulado"], color=azul)
    ax.axvline(k, color="#b23a48", ls="--", label=f"10 % de las estaciones ({k}) = {res['m1_estaciones']['pct_10pct_estaciones']} % de los viajes")
    ax.set(xlabel="Estaciones ordenadas de más a menos retiros", ylabel="% acumulado de viajes",
           title="Concentración de viajes por estación")
    ax.legend(loc="lower right"); ax.grid(alpha=.3); fig.tight_layout(); fig.savefig(dest / "fig_estaciones.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    for g, col in zip(t4.columns, [azul, "#6a994e", naranja, "#b23a48"]):
        ax.plot(t4.index, t4[g], marker="o", ms=3, label=g, color=col)
    ax.set(xlabel="Hora de retiro", ylabel="% de los viajes del grupo", xticks=range(0, 24, 2),
           title="Hora de retiro por grupo de edad")
    ax.legend(title="Edad"); ax.grid(alpha=.3); fig.tight_layout(); fig.savefig(dest / "fig_edad_hora.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(d.clip(upper=60), bins=range(0, 62, 2), color=azul, edgecolor="white")
    ax.axvline(q[.5], color=naranja, label=f"Mediana {q[.5]:.1f} min")
    ax.axvline(d.mean(), color="#b23a48", ls="--", label=f"Media {d.mean():.1f} min")
    ax.set(xlabel="Duración (min)", ylabel="Viajes", title="Duración de los viajes conservados")
    ax.legend(); fig.tight_layout(); fig.savefig(dest / "fig_duracion.png", dpi=150); plt.close(fig)

    anotar("estadistica", n, n, "Cinco medidas descriptivas y cinco gráficas sobre los viajes conservados",
           regla="M1 frecuencia y media/desviación diaria por estación; M2 % por hora y día; M3 frecuencia de rutas; "
                 "M4 % por hora dentro de cada grupo de edad; M5 media, mediana, desviación, percentiles y 1.5 RIC de la duración",
           observaciones=f"Resultados en {dest.relative_to(RAIZ)}")
    return res


# -------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description="ETL Ecobici 2026 (Avance 3)")
    parser.add_argument("--meses", nargs="*", help="Procesar solo estos meses (MM)")
    parser.add_argument("--reglas", default=str(ARCHIVO_REGLAS))
    parser.add_argument("--comparar_con", help="Carpeta de una ejecución anterior para comprobar reproducibilidad")
    parser.add_argument("--sin_estadistica", action="store_true")
    args = parser.parse_args()

    archivos = sorted(DIR_VIAJES.glob("viajes_ecobici_*.csv"))
    if args.meses:
        archivos = [a for a in archivos if periodo_de(a)[1] in {int(m) for m in args.meses}]
    if not archivos:
        sys.exit("No hay archivos de viajes en data/raw/trips")

    carpeta = DIR_SALIDAS / f"ejecucion_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    carpeta.mkdir(parents=True, exist_ok=False)

    ARCHIVO_ACTUAL["nombre"] = str(Path(args.reglas).resolve().relative_to(RAIZ))
    reglas = cargar_reglas(args.reglas)
    anotar("extraer", len(reglas), len(reglas), "Lectura de las reglas de negocio",
           regla="Se aplican en el orden del archivo", observaciones=", ".join(r["id"] for r in reglas))
    ARCHIVO_ACTUAL["nombre"] = str(ARCHIVO_CATALOGO.relative_to(RAIZ))
    catalogo = extraer_catalogo(ARCHIVO_CATALOGO)
    anotar("extraer", len(catalogo), len(catalogo), "Lectura del catálogo GBFS (data.stations)",
           regla="short_name único; se conservan station_id, short_name, name, lat, lon y capacity",
           observaciones=f"{len(catalogo)} estaciones; columnas de pago y kiosco descartadas")

    filas, compactos = [], []
    for archivo in archivos:
        filas.append(procesar_mes(archivo, catalogo, reglas, carpeta, compactos))
    compacto = pd.concat(compactos, ignore_index=True)
    for col in ["estacion_retiro", "estacion_arribo", "genero"]:
        compacto[col] = compacto[col].astype("category")
    del compactos

    conciliar(filas, compacto, reglas, carpeta)
    if not args.sin_estadistica:
        estadistica(compacto, carpeta)

    huellas = {f["mes"]: f["huella_listos"] for f in filas}
    with open(carpeta / "huellas_listos.json", "w", encoding="utf-8") as f:
        json.dump(huellas, f, indent=2)
    if args.comparar_con:
        ARCHIVO_ACTUAL["nombre"] = "huellas_listos.json"
        with open(Path(args.comparar_con) / "huellas_listos.json", encoding="utf-8") as f:
            anteriores = json.load(f)
        iguales = sum(anteriores.get(m) == h for m, h in huellas.items())
        anotar("reproducibilidad", len(huellas), iguales,
               "Comparación de la huella SHA-256 de listos por mes contra otra ejecución",
               regla="Misma entrada y mismas reglas deben dar la misma tabla preparada",
               resultado="Correcto" if iguales == len(huellas) else "Con observaciones",
               observaciones=f"Comparado con {Path(args.comparar_con).name}: {iguales} de {len(huellas)} meses idénticos")
        print("Reproducibilidad:", f"{iguales} de {len(huellas)} meses idénticos")

    ARCHIVO_ACTUAL["nombre"] = "bitacora.csv"
    anotar("guardar", 0, 0, "Exportar bitácora automática", regla="Generada por anotar(); no se edita a mano",
           observaciones=f"{carpeta.relative_to(RAIZ)}/bitacora.csv y bitacora/bitacora.csv")
    bit = pd.DataFrame(bitacora)
    bit.to_csv(carpeta / "bitacora.csv", index=False)
    DIR_BITACORA.mkdir(exist_ok=True)
    bit.to_csv(DIR_BITACORA / "bitacora.csv", index=False)
    print("Salidas en:", carpeta)


if __name__ == "__main__":
    main()
