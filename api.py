import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from automatizacionLibros import descargarLibros
from similitud import (
    RUTA,
    preparar,
    procesar_libros,
    buscarPorContenido,
    palabrasRepresentativas,
    recomendarLibros
)

app = FastAPI(title="API libros")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500", "http://localhost:5500",
        "http://127.0.0.1:5501", "http://localhost:5501"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

indice = None


def actualizar_indice():
    global indice
    indice = preparar()
    return len(indice["documentos"])


@app.on_event("startup")
def iniciar():
    global indice
    try:
        actualizar_indice()
    except FileNotFoundError:
        indice = None


class ConsultaTexto(BaseModel):
    query: str = Field(min_length=1)
    limite: int = Field(default=10, ge=1, le=100)


class ConsultaLibro(BaseModel):
    libro: str = Field(min_length=1)
    cantidad: int = Field(default=10, ge=1, le=100)


@app.get("/")
def inicio():
    return {"mensaje": "API funcionando"}


@app.get("/descargar/{num}")
def obtener_libros(num: int):
    global indice

    if not 1 <= num <= 100:
        raise HTTPException(
            status_code=400,
            detail="La cantidad debe estar entre 1 y 100."
        )

    try:
        resultado = descargarLibros(num)
        indice = None

        return {
            "mensaje": "Descarga terminada.",
            "cantidad_solicitada": resultado["solicitados"],
            "total_descargados": resultado["descargados"],
            "total_omitidos": resultado["omitidos"]
        }

    except Exception as error:
        print("Error al descargar:", error)
        raise HTTPException(status_code=500, detail=str(error))


@app.post("/procesar")
def procesar():
    global indice
    try:
        indice = procesar_libros()
        return {
            "mensaje": "Vectores y matriz calculados y guardados.",
            "total_libros": len(indice["documentos"])
        }
    except Exception as error:
        print("Error al procesar:", error)
        raise HTTPException(status_code=500, detail=str(error))


@app.get("/libros")
def listar_libros():
    if indice is not None:
        libros = [titulo for titulo, _ in indice["documentos"]]
    else:
        RUTA.mkdir(parents=True, exist_ok=True)
        libros = sorted(
            archivo.name
            for archivo in RUTA.iterdir()
            if archivo.is_file() and archivo.suffix.lower() == ".txt"
        )

    return {"total": len(libros), "libros": libros}


@app.post("/describir")
def describir(datos: ConsultaLibro):
    if indice is None:
        raise HTTPException(
            status_code=409,
            detail="Primero descarga y procesa los libros."
        )

    try:
        palabras = palabrasRepresentativas(datos.libro, datos.cantidad, indice)
        return {
            "libro": datos.libro,
            "total": len(palabras),
            "palabras": palabras
        }
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/recomendar")
def recomendar_por_libro(datos: ConsultaLibro):
    if indice is None:
        raise HTTPException(
            status_code=409,
            detail="Primero descarga y procesa los libros."
        )

    try:
        resultados = recomendarLibros(datos.libro, datos.cantidad, indice)
        return {
            "libro": datos.libro,
            "total_resultados": len(resultados),
            "resultados": resultados
        }
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/buscar")
def buscar_libros(datos: ConsultaTexto):
    if indice is None:
        raise HTTPException(
            status_code=409,
            detail="Primero descarga y procesa los libros."
        )

    try:
        resultados = buscarPorContenido(datos.query, indice, datos.limite)
        return {
            "consulta": datos.query,
            "tipo_busqueda": "similitud_por_contenido",
            "total_resultados": len(resultados),
            "resultados": resultados
        }
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


if __name__ == "__main__":
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)