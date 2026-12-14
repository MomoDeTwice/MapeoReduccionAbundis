
# Sistema de recomendación de documentos con TF-IDF y similitud coseno.
# David Fuentes Rodríguez 5-1

import math
import string

from flask import Flask, render_template, request
from nltk.corpus import stopwords

# Las stopwords se guardan en un set para que buscar si una palabra está ahí sea rápido.
STOPWORDS = set(stopwords.words("english"))

ARCHIVOS = ["docs/doc1.txt", "docs/doc2.txt", "docs/doc3.txt"]


# Preprocesado

def preprocesar(texto):
    # acá se crea una tabla que borra los signos de puntuación.
    texto = texto.lower().translate(str.maketrans("", "", string.punctuation))
    # split() separa por espacios; se descartan las stopwords.
    return [word for word in texto.split() if word not in STOPWORDS]


def leer(filename):
    with open(filename, encoding="utf-8") as f:
        return f.read()


# MapReduce

# Entrada: (filename, (word1, word2, ..., wordM))
#   map1    -> ((filename, word), 1)              un 1 por cada aparición
#   group   -> ((filename, word), (1, 1, ...))    se juntan las llaves iguales
#   reduce1 -> ((filename, word), sum(v))         frecuencia de la palabra en el doc
#   map2    -> (word, 1)                          un 1 por cada doc donde aparece
#   group   -> (word, (1, 1, ...))
#   reduce2 -> (word, sum(v))                     DF: en cuántos docs aparece

def map1(K, V):
    L = []
    for word in V:
        L.append(((K, word), 1))
    return L


def reduce1(K, V):
    return (K, sum(V))


def map2(K, V):
    return (K[1], 1)


def reduce2(K, V):
    return (K, sum(V))


def group(pares):
    grupos = {}
    for K, v in pares:
        # setdefault crea la lista vacía la primera vez que aparece la llave
        grupos.setdefault(K, []).append(v)
    return grupos.items()


# TF-IDF y similitud coseno

def idf(df, N):
    # IDF = ln(N / DF + 1). Mientras menos documentos tengan la palabra, más pesa.
    return math.log(N / df + 1)


def vector(tokens, vocabulario, df, N):
    return [tokens.count(w) / len(tokens) * idf(df[w], N) for w in vocabulario]


def coseno(a, b):
    # Similitud coseno: (a · b) / (||a|| * ||b||).
    producto = sum(x * y for x, y in zip(a, b))
    normas = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return producto / normas if normas else 0


def modelo(filenames):
    # Entrada de MapReduce: [(archivo, [tokens]), ...]
    documentos = [(f, preprocesar(leer(f))) for f in filenames]

    # map1 a cada documento, group y reduce1 -> frecuencias
    pares = []
    for K, V in documentos:
        pares += map1(K, V)
    tf = [reduce1(K, V) for K, V in group(pares)]

    #  map2 a cada frecuencia, group y reduce2 -> DF
    df = dict(reduce2(K, V) for K, V in group([map2(K, V) for K, V in tf]))   # word -> DF

    N = len(filenames)
    vocabulario = list(df)
    vectores = [vector(tokens, vocabulario, df, N) for _, tokens in documentos]
    return vocabulario, df, vectores


def similitudes(filenames):
    _, _, vectores = modelo(filenames)
    return [[coseno(a, b) for b in vectores] for a in vectores]


def buscar(consulta, filenames):
    # Regresa [(archivo, similitud), ...] ordenado del más parecido al menos parecido.

    vocabulario, df, vectores = modelo(filenames)
    # Si la consulta queda vacía (solo stopwords) se usa [""] para no dividir
    # entre 0 en el TF; el vector resultante es cero.
    q = vector(preprocesar(consulta) or [""], vocabulario, df, len(filenames))
    ranking = [(f, coseno(q, v)) for f, v in zip(filenames, vectores)]
    return sorted(ranking, key=lambda r: r[1], reverse=True)


# Buscador web (Flask)

app = Flask(__name__, template_folder=".")


def documentos_compatibles(consulta):
    # Archivos ordenados por relevancia, sin los que no comparten ninguna palabra
    return [f for f, s in buscar(consulta, ARCHIVOS) if s > 0]


@app.route("/")
def inicio():
    consulta = request.args.get("nombre_documento")   # texto escrito en la caja
    resultados = []
    if consulta:
        resultados = [(f, leer(f)) for f in documentos_compatibles(consulta)]
    return render_template("index.html", consulta=consulta, resultados=resultados)


@app.route("/suerte")
def suerte():
    #Botón "Voy a tener suerte": Esto lo puse de puro adorno para que se viera más chilo, nada más abre el resultado más adecuado en otra pestaña.
    compatibles = documentos_compatibles(request.args["nombre_documento"])
    if not compatibles:
        return "Sin resultados"
    return f"<h1>{compatibles[0]}</h1><p>{leer(compatibles[0])}</p>"


if __name__ == "__main__":
    for fila in similitudes(ARCHIVOS):
        print(["%.2f" % s for s in fila])
    app.run(port=8000)
