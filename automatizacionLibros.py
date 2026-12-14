import requests
from bs4 import BeautifulSoup
from pathlib import Path
from urllib.parse import urljoin

BASE_DIR = Path(__file__).resolve().parent
RUTA_LIBROS = BASE_DIR / "Libros"


def descargarLibros(numLibros):
    URL = "https://www.gutenberg.org/browse/scores/top"
    RUTA_LIBROS.mkdir(parents=True, exist_ok=True)
    res = requests.get(URL, timeout=30)
    res.raise_for_status()

    soup = BeautifulSoup(res.text, "html.parser")
    seccion = soup.find(
        "h2",
        string=lambda texto: texto and "Top 100 EBooks" in texto
    )

    if seccion is None:
        raise Exception("No se encontró la sección de libros populares.")
    
    lista = seccion.find_next("ol")

    if lista is None:
        raise Exception("No se encontró la lista de libros.")

    libros = lista.find_all("li")[:numLibros]

    descargados = 0
    omitidos = 0

    for numero, libro in enumerate(libros, start=1):
        enlace = libro.find("a")
        if enlace is None or not enlace.get("href"):
            print(f"[{numero}/{numLibros}] No se encontró el enlace del libro.")
            omitidos += 1
            continue

        titulo = enlace.get_text(strip=True)
        urlLibro = urljoin(URL, enlace["href"])

        print(f"\n[{numero}/{numLibros}] {titulo}")

        try:
            res = requests.get(urlLibro, timeout=30)
            res.raise_for_status()
            paginaLibro = BeautifulSoup(res.text, "html.parser")
            enlaceTxt = None

            for enlace in paginaLibro.find_all("a"):
                href = enlace.get("href", "")

                if "txt.utf-8" in href:
                    enlaceTxt = href
                    break

            if enlaceTxt is None:
                print("El libro no tiene archivo TXT.")
                omitidos += 1
                continue

            urlDescarga = urljoin(urlLibro, enlaceTxt)
            print("Descargando:", urlDescarga)
            archivo = requests.get(urlDescarga, timeout=60)
            archivo.raise_for_status()
            nombreArchivo = f"{titulo}.txt"
            ruta = RUTA_LIBROS / nombreArchivo

            with open(ruta, "wb") as f:
                f.write(archivo.content)

            print("Guardado:", ruta)
            descargados += 1

        except requests.exceptions.RequestException as error:
            print(f"Error al descargar {titulo}: {error}")
            omitidos += 1

    return {
        "solicitados": numLibros,
        "descargados": descargados,
        "omitidos": omitidos
    }
