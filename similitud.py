import csv
import os
import re
import string
from pathlib import Path

import nltk
import pandas as pd
from nltk.corpus import stopwords
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.functions import lower, split, explode

BASE_DIR = Path(__file__).resolve().parent
RUTA = BASE_DIR / "Libros"
RUTA_RESULTADOS = BASE_DIR / "Resultados"

_spark = None

def obtener_spark():
    global _spark
    if _spark is None:
        _spark = (SparkSession.builder
            .appName("SimilitudLibros")
            .master("local[*]")
            .config("spark.driver.memory", "4g")
            .config("spark.sql.codegen.wholeStage", "false")
            .config("spark.sql.pivotMaxValues", "30000")
            .getOrCreate())
    return _spark

try:
    STOP_WORDS = set(stopwords.words("english"))

except LookupError:
    nltk.download("stopwords", quiet=True)
    STOP_WORDS = set(stopwords.words("english"))

def cargar_libros():
    RUTA.mkdir(parents=True, exist_ok=True)
    data = []

    for archivo in sorted(os.listdir(RUTA)):

        if archivo.lower().endswith(".txt"):

            with open(RUTA / archivo, "r", encoding="utf-8", errors="replace") as f:
                data.append((archivo, f.read()))

    if not data:
        raise ValueError(f"No se encontraron archivos TXT en {RUTA}")
    
    return obtener_spark().createDataFrame(data, ["doc", "texto"])

def limpiar_libros(df):
    patron = "[" + re.escape(string.punctuation) + "]"
    df = df.withColumn("texto", F.regexp_replace("texto", patron, " "))
    df = df.withColumn("texto", lower("texto"))
    df = df.withColumn("palabra", explode(split("texto", r"\s+")))

    return df.filter((~F.col("palabra").isin(list(STOP_WORDS))) & (F.col("palabra") != ""))

def calcular_TF(df):

    frecuencias = df.groupBy("doc", "palabra").count()
    tamanos = df.groupBy("doc").count().withColumnRenamed("count", "total")
    frecuencias = frecuencias.join(tamanos, on="doc")

    return frecuencias.withColumn("TF", F.col("count") / F.col("total"))

def calcular_DF(df):
    return df.groupBy("palabra").agg(F.countDistinct("doc").alias("documentos"))

def calcular_pesos_TFIDF(df_tf, df_df, total_libros):
    df_df = df_df.withColumn("DF", F.col("documentos") / F.lit(total_libros))
    df_df = df_df.withColumn("IDF", F.log((F.lit(1.0) / F.col("DF")) + F.lit(1.0)))

    return df_tf.join(df_df, on="palabra").withColumn("peso", F.col("TF") * F.col("IDF"))

def calcular_magnitudes(df):
    resultado = df.groupBy("doc").agg(F.sum(F.pow("peso", 2)).alias("magnitud_cuadrada"))

    return resultado.withColumn("magnitud", F.sqrt("magnitud_cuadrada"))

def calcular_productos_punto(df):
    a, b = df.alias("a"), df.alias("b")
    productos = a.join(b, F.col("a.palabra") == F.col("b.palabra"))
    productos = productos.select(
        F.col("a.doc").alias("doc_a"),
        F.col("b.doc").alias("doc_b"),
        (F.col("a.peso") * F.col("b.peso")).alias("producto"))
    
    return productos.groupBy("doc_a", "doc_b").agg(F.sum("producto").alias("producto_punto"))

def calcular_similitud(df):
    magnitudes = calcular_magnitudes(df)
    productos = calcular_productos_punto(df)
    libros = df.select("doc").distinct()
    pares = libros.alias("a").crossJoin(libros.alias("b")).select(
        F.col("a.doc").alias("doc_a"), F.col("b.doc").alias("doc_b"))
    pares = pares.join(productos, ["doc_a", "doc_b"], "left")
    ma = magnitudes.select(F.col("doc").alias("doc_a"), F.col("magnitud").alias("magnitud_a"))
    mb = magnitudes.select(F.col("doc").alias("doc_b"), F.col("magnitud").alias("magnitud_b"))
    pares = pares.join(ma, "doc_a", "left").join(mb, "doc_b", "left")
    pares = pares.withColumn("similitud", F.when(
        (F.col("magnitud_a") > 0) & (F.col("magnitud_b") > 0),
        F.coalesce(F.col("producto_punto"), F.lit(0.0)) /
        (F.col("magnitud_a") * F.col("magnitud_b"))
    ).otherwise(F.lit(0.0)))

    return pares.select("doc_a", "doc_b", "similitud")

def construir_matriz_similitud(df_similitud):
    return df_similitud.groupBy("doc_a").pivot("doc_b").agg(F.first("similitud")).fillna(0)

def guardar_dataframe_csv(df, ruta):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    with open(ruta, "w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(df.columns)
        for fila in df.toLocalIterator():
            escritor.writerow([fila[c] for c in df.columns])

def guardar_resultados(pesos, matriz, similitud):
    RUTA_RESULTADOS.mkdir(parents=True, exist_ok=True)

    guardar_dataframe_csv(
        pesos.select("doc", "palabra", "peso"),
        RUTA_RESULTADOS / "vectores.csv"
    )

    guardar_dataframe_csv(
        pesos.select("palabra", "IDF").dropDuplicates(["palabra"]),
        RUTA_RESULTADOS / "idf.csv"
    )

    guardar_dataframe_csv(
        matriz,
        RUTA_RESULTADOS / "matriz_similitud.csv"
    )

    guardar_dataframe_csv(
        similitud,
        RUTA_RESULTADOS / "similitudes.csv"
    )

    print("Resultados guardados en:", RUTA_RESULTADOS)

def preparar():
    ruta_v = RUTA_RESULTADOS / "vectores.csv"
    ruta_m = RUTA_RESULTADOS / "matriz_similitud.csv"
    ruta_idf = RUTA_RESULTADOS / "idf.csv"

    if not ruta_v.exists() or not ruta_m.exists() or not ruta_idf.exists():
        raise FileNotFoundError(
            "Faltan archivos de resultados. Ejecuta nuevamente el procesamiento."
        )

    vectores = pd.read_csv(ruta_v, keep_default_na=False)
    matriz = pd.read_csv(ruta_m, keep_default_na=False)
    idf = pd.read_csv(ruta_idf, keep_default_na=False)

    vectores["peso"] = pd.to_numeric(
        vectores["peso"], errors="coerce"
    ).fillna(0.0)

    idf["IDF"] = pd.to_numeric(
        idf["IDF"], errors="coerce"
    ).fillna(0.0)

    for col in matriz.columns:
        if col != "doc_a":
            matriz[col] = pd.to_numeric(
                matriz[col], errors="coerce"
            ).fillna(0.0)

    documentos = sorted(vectores["doc"].unique().tolist())

    return {
        "documentos": [(d, None) for d in documentos],
        "vectores": vectores,
        "matriz": matriz,
        "idf": idf
    }

def procesar_libros():
    libros = cargar_libros()
    total = libros.select("doc").distinct().count()
    palabras = limpiar_libros(libros)
    pesos = calcular_pesos_TFIDF(calcular_TF(palabras), calcular_DF(palabras), total)
    similitud = calcular_similitud(pesos)
    matriz = construir_matriz_similitud(similitud)
    guardar_resultados(pesos, matriz, similitud)

    return preparar()

def palabrasRepresentativas(nombre_libro, cantidad, indice=None):
    if cantidad < 1:
        raise ValueError("La cantidad debe ser mayor que cero.")
    
    indice = indice or preparar()
    datos = indice["vectores"]
    datos = datos[datos["doc"].astype(str).str.casefold() == str(nombre_libro).casefold()]

    if datos.empty:
        raise ValueError(f"No se encontró el libro: {nombre_libro}")
    
    datos = datos.sort_values("peso", ascending=False).head(cantidad)

    return [{"palabra": str(r["palabra"]), "peso": float(r["peso"])} for _, r in datos.iterrows()]

def recomendarLibros(nombre_libro, cantidad, indice=None):
    if cantidad < 1:
        raise ValueError("La cantidad debe ser mayor que cero.")
    
    indice = indice or preparar()
    matriz = indice["matriz"]
    filas = matriz[matriz["doc_a"].astype(str).str.casefold() == str(nombre_libro).casefold()]

    if filas.empty:
        raise ValueError(f"No se encontró el libro en la matriz: {nombre_libro}")
    
    fila = filas.iloc[0]
    resultados = []

    for titulo in matriz.columns:

        if titulo == "doc_a" or titulo.casefold() == nombre_libro.casefold():
            continue

        valor = pd.to_numeric(fila[titulo], errors="coerce")
        resultados.append({"titulo": titulo, "similitud": 0.0 if pd.isna(valor) else float(valor)})

    resultados.sort(key=lambda x: x["similitud"], reverse=True)

    return resultados[:cantidad]

def recomendar(query, indice, limite=10):
    consulta = str(query).strip().casefold()
    documentos = [d for d, _ in indice["documentos"]]
    exactos = [d for d in documentos if d.casefold() == consulta]
    coincidencias = exactos or [d for d in documentos if consulta in d.casefold()]

    if not coincidencias:
        raise ValueError("No se encontró ese título. Usa el comando 'libros' para consultar los nombres.")
    
    if len(coincidencias) > 1:
        return [{"titulo": d, "similitud": None} for d in coincidencias[:limite]]
    
    return recomendarLibros(coincidencias[0], limite, indice)

def buscarPorContenido(query, indice, limite=10):
    from collections import Counter
    import math

    if limite < 1:
        raise ValueError("El límite debe ser mayor que cero.")

    patron = "[" + re.escape(string.punctuation) + "]"
    texto = re.sub(patron, " ", str(query).lower())

    palabras = [
        palabra
        for palabra in texto.split()
        if palabra and palabra not in STOP_WORDS
    ]

    if not palabras:
        raise ValueError(
            "La consulta no contiene palabras útiles después de limpiarla."
        )

    frecuencias = Counter(palabras)
    total_palabras = len(palabras)

    tabla_idf = indice["idf"]
    valores_idf = dict(zip(tabla_idf["palabra"], tabla_idf["IDF"]))

                                                
    vector_consulta = {}

    for palabra, frecuencia in frecuencias.items():
        if palabra in valores_idf:
            tf = frecuencia / total_palabras
            vector_consulta[palabra] = tf * float(valores_idf[palabra])

    if not vector_consulta:
        raise ValueError(
            "Ninguna palabra de la consulta aparece en el vocabulario de los libros."
        )

    magnitud_consulta = math.sqrt(
        sum(peso ** 2 for peso in vector_consulta.values())
    )

    vectores = indice["vectores"]
    resultados = []

    for titulo, grupo in vectores.groupby("doc"):
        pesos_libro = dict(zip(grupo["palabra"], grupo["peso"]))

        producto_punto = sum(
            peso_consulta * float(pesos_libro.get(palabra, 0.0))
            for palabra, peso_consulta in vector_consulta.items()
        )

        magnitud_libro = math.sqrt(
            sum(float(peso) ** 2 for peso in pesos_libro.values())
        )

        if magnitud_consulta == 0 or magnitud_libro == 0:
            similitud = 0.0
        else:
            similitud = producto_punto / (
                magnitud_consulta * magnitud_libro
            )

        if similitud > 0:
            resultados.append({
                "titulo": titulo,
                "similitud": float(similitud)
            })

    resultados.sort(
        key=lambda resultado: resultado["similitud"],
        reverse=True
    )

    return resultados[:limite]
