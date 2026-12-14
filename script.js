import * as PR from "./progreso.js";

const form = document.getElementById('terminal-form');
const input = document.getElementById('linea-comando');
const salida = document.querySelector('.salida');

let indexComando = 0;
let historialComandos = [];
let modo = "normal";

const API_URL = "http://localhost:8000";

async function descargarLibros(num) {
    const res = await fetch(`${API_URL}/descargar/${num}`);

    if (!res.ok) {
        const error = await res.json();
        throw new Error(error.detail || "Error al descargar libros");
    }

    return await res.json();
}

async function buscarLibros(query) {
    const res = await fetch(`${API_URL}/buscar`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            query: query,
            limite: 10
        })
    });

    if (!res.ok) {
        const error = await res.json();
        throw new Error(error.detail || "Error en la búsqueda");
    }

    return await res.json();
}

async function obtenerLibros() {
    const res = await fetch(`${API_URL}/libros`);

    if (!res.ok) {
        throw new Error("No se pudieron consultar los libros");
    }

    return await res.json();
}

async function procesarLibros() {
    const res = await fetch(`${API_URL}/procesar`, {
        method: "POST"
    });

    const data = await res.json();

    if (!res.ok) {
        throw new Error(data.detail || "Error al procesar los libros.");
    }

    return data;
}

async function describirLibro(libro, cantidad) {
    const res = await fetch(`${API_URL}/describir`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            libro: libro,
            cantidad: cantidad
        })
    });

    const data = await res.json();

    if (!res.ok) {
        throw new Error(data.detail || "Error al describir el libro.");
    }

    return data;
}

async function recomendarLibro(libro, cantidad) {
    const res = await fetch(`${API_URL}/recomendar`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            libro: libro,
            cantidad: cantidad
        })
    });

    const data = await res.json();

    if (!res.ok) {
        throw new Error(data.detail || "Error al recomendar libros.");
    }

    return data;
}

function imprimir(html) {
    const elemento = document.createElement("div");
    elemento.className = "resultado";
    elemento.innerHTML = html;

    salida.appendChild(elemento);
    salida.scrollTop = salida.scrollHeight;
}

const comandos = {

    help: () => `
        <h2>Comandos disponibles:</h2>

        <p><span class="resaltado">descargar [n]</span> - Descarga los primeros N libros.</p>
        <p><span class="resaltado">procesar</span> - Calcula TF-IDF y la matriz de similitudes.</p>
        <p><span class="resaltado">libros</span> - Muestra los libros disponibles.</p>
        <p><span class="resaltado">buscar [frase]</span> - Busca por el contenido de los libros.</p>
        <p><span class="resaltado">describir [n] [cantidad]</span> - Describe un libro.</p>
        <p><span class="resaltado">recomendar [n] [cantidad]</span> - Recomienda libros similares.</p>
        <p><span class="resaltado">integrantes</span> - Muestra los integrantes.</p>
        <p><span class="resaltado">clear</span> - Limpia la terminal.</p>
        <br>
        <p>Ejemplo: describir 1 10</p>
    `,

    integrantes: () => `
        <h2>Integrantes del equipo:</h2>
        <p>- Kevin Alberto Medina Cardenas</p>
        <p>- Martin Inda Rubio</p>
        <p>- Cesar Alfredo Burgos Contreras</p>
        <p>- Carlo Cesar Avila Gomez</p>
    `,

    clear: () => {
        salida.innerHTML = "";
        return null;
    },

};

async function ejecutarDescarga(num) {
    if (!Number.isInteger(num) || num < 1 || num > 100) {
        imprimir("<p>Error: Ingresa un número entre 1 y 100.</p>");
        return;
    }

    const progreso = await PR.mostrarProgreso(
        "Conectando con Project Gutenberg"
    );

    try {
        PR.actualizarProgreso(
            progreso,
            `Descargando los primeros ${num} libros`
        );

        const data = await descargarLibros(num);

        PR.finalizarProgreso(
            progreso,
            "Descarga completada correctamente."
        );

        imprimir(`
            <h3>Descarga completada</h3>
            <p>Libros solicitados: ${data.cantidad_solicitada}</p>
            <p>Libros descargados: ${data.total_descargados}</p>
            <p>Libros omitidos: ${data.total_omitidos}</p>
            <br>
            <p>El siguiente paso es ejecutar:</p>
            <p class="resaltado">procesar</p>
        `);

    } catch (error) {
        PR.finalizarProgreso(
            progreso,
            `Error durante la descarga: ${error.message}`,
            true
        );
    }
}

async function ejecutarProcesamiento() {
    const progreso = await PR.mostrarProgreso(
        "Iniciando procesamiento con PySpark"
    );

    try {
        PR.actualizarProgreso(
            progreso,
            "Cargando libros y limpiando el texto"
        );

        const data = await procesarLibros();

        PR.finalizarProgreso(
            progreso,
            "Procesamiento terminado correctamente."
        );

        imprimir(`
            <h3>Procesamiento completado</h3>
            <p>${escapeHTML(data.mensaje)}</p>
            <p>Libros procesados: ${data.total_libros}</p>
            <br>
            <p>Ya puedes utilizar los comandos:</p>
            <p>buscar, describir y recomendar.</p>
        `);

    } catch (error) {
        PR.finalizarProgreso(
            progreso,
            `Error durante el procesamiento: ${error.message}`,
            true
        );
    }
}

async function ejecutarRecomendacion(numero, cantidad) {
    try {
        const dataLibros = await obtenerLibros();

        if (!Number.isInteger(numero) ||
            numero < 1 ||
            numero > dataLibros.libros.length) {

            imprimir("<p>Número de libro inválido. Ejecuta libros para consultar la lista.</p>");
            return;
        }

        if (!Number.isInteger(cantidad) || cantidad < 1 || cantidad > 100) {
            imprimir("<p>La cantidad de recomendaciones debe estar entre 1 y 100.</p>");
            return;
        }

        const libro = dataLibros.libros[numero - 1];

        imprimir(`<p>Libro seleccionado: ${escapeHTML(libro)}</p>`);
        imprimir("<p>Calculando recomendaciones</p>");

        const data = await recomendarLibro(libro, cantidad);

        imprimir(`<h3>Libros recomendados</h3>`);

        data.resultados.forEach((item, index) => {
            imprimir(`
                <p>
                    <span class="resaltado">#${index + 1}</span>
                    ${escapeHTML(item.titulo)}
                </p>
                <p>Similitud: ${(item.similitud * 100).toFixed(2)}%</p>
                <br>
            `);
        });

    } catch (error) {
        imprimir(`<p>Error: ${escapeHTML(error.message)}</p>`);
    }
}

async function ejecutarDescripcion(numero, cantidad) {
    try {
        const dataLibros = await obtenerLibros();

        if (!Number.isInteger(numero) ||
            numero < 1 ||
            numero > dataLibros.libros.length) {

            imprimir("<p>Número de libro inválido. Ejecuta libros para consultar la lista.</p>");
            return;
        }

        if (!Number.isInteger(cantidad) || cantidad < 1 || cantidad > 100) {
            imprimir("<p>La cantidad de palabras debe estar entre 1 y 100.</p>");
            return;
        }

        const libro = dataLibros.libros[numero - 1];
        imprimir(`<p>Analizando: ${escapeHTML(libro)}</p>`);
        imprimir("<p>Obteniendo palabras representativas</p>");
        const data = await describirLibro(libro, cantidad);

        imprimir(`<h3>Palabras representativas</h3>`);
        imprimir(`<p>Libro: ${escapeHTML(data.libro)}</p>`);

        data.palabras.forEach((item, index) => {
            imprimir(`
                <p>
                    #${index + 1}
                    <span class="resaltado">${escapeHTML(item.palabra)}</span>
                    — TF-IDF: ${Number(item.peso).toFixed(6)}
                </p>
            `);
        });

    } catch (error) {
        imprimir(`<p>Error: ${escapeHTML(error.message)}</p>`);
    }
}

async function ejecutarBusqueda(query) {

    if (!query.trim()) {
        imprimir("<p>Debes escribir una consulta.</p>");
        return;
    }

    imprimir(`<h3>Buscando: ${escapeHTML(query)}</h3>`);
    imprimir("<p>Calculando similitud</p>");

    try {

        const data = await buscarLibros(query);

        if (data.resultados.length === 0) {
            imprimir(`
                <p>No se encontraron libros relacionados con tu consulta.</p>
                <p>Intenta utilizar otras palabras.</p>
            `);
            return;
        }

        imprimir(`
            <h3>Resultados encontrados: ${data.total_resultados}</h3>
        `);

        data.resultados.forEach((libro, index) => {

            const porcentaje = (libro.similitud * 100).toFixed(2);

            imprimir(`
                <p>
                    <span class="resaltado">#${index + 1}</span>
                    ${escapeHTML(libro.titulo)}
                </p>

                <p>Similitud: ${porcentaje}%</p>
                <br>
            `);

        });

    } catch (error) {

        imprimir(`<p>Error: ${error.message}</p>`);

    }
}

function escapeHTML(texto) {
    return String(texto).replace(/[&<>"']/g, caracter => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[caracter]);
}

async function ejecutarLibros() {

    try {
        const data = await obtenerLibros();

        if (data.total === 0) {
            imprimir("<p>No hay libros disponibles.</p>");
            return;
        }

        imprimir(`
            <h3>Libros disponibles: ${data.total}</h3>
        `);

        data.libros.forEach((titulo, index) => {
            imprimir(`
                <p>${index + 1}. ${escapeHTML(titulo)}</p>
            `);
        });

    } catch (error) {

        imprimir(`<p>Error: ${error.message}</p>`);

    }
}

async function ejecutarComando(comando) {

    if (!comando.trim()) return;

    const linea = document.createElement("div");
    linea.className = "linea-comando";
    const etiqueta = document.createElement("span");
    etiqueta.textContent = "user@ubuntu:~$ ";
    const texto = document.createElement("span");
    texto.textContent = comando;

    linea.append(etiqueta, texto);
    salida.appendChild(linea);

    const partes = comando.trim().split(/\s+/);
    const nombre = partes[0].toLowerCase();
    const argumento = comando.trim().slice(partes[0].length).trim();

    if (nombre === "descargar") {
        if (!argumento) {
            imprimir("<p>Uso: descargar [número]</p>");
            return;
        }

        await ejecutarDescarga(Number(argumento));
        return;
    }

    if (nombre === "procesar" || nombre === "procesarlibros") {
        await ejecutarProcesamiento();
        return;
    }

    if (nombre === "libros") {
        await ejecutarLibros();
        return;
    }

    if (nombre === "buscar") {
        if (!argumento) {
            imprimir('<p>Uso: buscar "frase de búsqueda"</p>');
            return;
        }

        const query = argumento.replace(/^["']|["']$/g, "");

        await ejecutarBusqueda(query);
        return;
    }

    if (nombre === "describir") {
        const argumentos = argumento.split(/\s+/);

        if (argumentos.length !== 2 ||
            !argumentos.every(valor => /^\d+$/.test(valor))) {
            imprimir("<p>Uso: describir [número de libro] [cantidad de palabras]</p>");
            imprimir("<p>Ejemplo: describir 1 10</p>");
            return;
        }

        await ejecutarDescripcion(
            Number(argumentos[0]),
            Number(argumentos[1])
        );

        return;
    }

    if (nombre === "recomendar") {
        const argumentos = argumento.split(/\s+/);

        if (argumentos.length !== 2 ||
            !argumentos.every(valor => /^\d+$/.test(valor))) {

            imprimir("<p>Uso: recomendar [número de libro] [cantidad]</p>");
            imprimir("<p>Ejemplo: recomendar 1 5</p>");
            return;
        }

        await ejecutarRecomendacion(
            Number(argumentos[0]),
            Number(argumentos[1])
        );

        return;
    }

    const resultado = comandos[nombre];

    if (resultado) {
        const respuesta = resultado();

        if (respuesta !== null) {
            imprimir(respuesta);
        }

    } else {
        imprimir(`
            <p>Comando no reconocido: ${escapeHTML(nombre)}</p>
            <p>Escribe help para ver los comandos disponibles.</p>
        `);
    }
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const comando = input.value.trim();
    if (!comando) return;

    historialComandos.push(comando);
    indexComando = 0;
    input.value = "";
    input.disabled = true;

    try {
        console.log("Antes de ejecutar:", comando);
        await ejecutarComando(comando);
        console.log("Después de ejecutar:", comando);

    } catch (error) {
        console.error("Error ejecutando comando:", error);

    } finally {
        input.disabled = false;
        input.focus();
    }

});


input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowUp") {
        event.preventDefault();

        if (historialComandos.length === 0) return;

        if (indexComando < historialComandos.length) {
            indexComando++;
        }

        input.value = historialComandos[
            historialComandos.length - indexComando
        ] || "";

    }

    else if (event.key === "ArrowDown") {
        event.preventDefault();

        if (indexComando > 1) {
            indexComando--;
            input.value = historialComandos[
                historialComandos.length - indexComando
            ];

        } else {
            indexComando = 0;
            input.value = "";
        }
    }

});
