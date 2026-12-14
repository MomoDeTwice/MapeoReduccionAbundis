const salida = document.querySelector('.salida');

export function mostrarProgreso(mensaje) {
    const contenedor = document.createElement("p");
    contenedor.className = "progreso-texto";
    const texto = document.createElement("span");
    texto.textContent = mensaje;
    const puntos = document.createElement("span");
    puntos.className = "progreso-puntos";

    contenedor.append(texto, puntos);
    salida.appendChild(contenedor);

    let cantidad = 0;

    const intervalo = setInterval(() => {
        cantidad = (cantidad + 1) % 4;
        puntos.textContent = ".".repeat(cantidad);
    }, 500);

    contenedor.scrollIntoView({ behavior: "smooth", block: "end" });

    return {
        elemento: contenedor,
        intervalo,
        texto,
        puntos
    };
}

export function actualizarProgreso(progreso, mensaje) {
    progreso.texto.textContent = mensaje;
    progreso.elemento.scrollIntoView({ behavior: "smooth", block: "end" });
}

export function finalizarProgreso(progreso, mensaje = "Completado", error = false) {
    clearInterval(progreso.intervalo);

    progreso.elemento.textContent = error
        ? `[✗] ${mensaje}`
        : `[✓] ${mensaje}`;

    progreso.elemento.classList.add(
        error ? "progreso-error" : "progreso-completado"
    );

    progreso.elemento.scrollIntoView({ behavior: "smooth", block: "end" });
}
