/* Reseñas rotativas de la portada.
   Cada una queda en pantalla según lo que se tarda en leerla. Se frena con el mouse encima, con el foco
   del teclado adentro o con la pestaña oculta, y deja de rotar sola cuando la persona elige una a mano. */
(function () {
    const caja = document.getElementById("resenas");
    const controles = caja && caja.querySelector(".resenas-controles");
    if (!controles) return;

    const resenas = [...caja.querySelectorAll(".resena")];
    const puntos = [...controles.querySelectorAll("[data-ir]")];
    const pausa = controles.querySelector("[data-resena=pausa]");
    let actual = 0;
    let reloj = null;
    let encima = false;
    // Quien pidió menos movimiento en su dispositivo la recibe quieta, y puede ponerla en marcha
    let rotando = !matchMedia("(prefers-reduced-motion: reduce)").matches;

    function tiempo() {
        const palabras = resenas[actual].querySelector("blockquote").textContent.trim().split(/\s+/).length;
        return Math.max(7000, 3000 + palabras * 330);  // unas 180 palabras por minuto, más un margen
    }

    function programar() {
        clearTimeout(reloj);
        if (rotando && !encima && !document.hidden) reloj = setTimeout(() => mostrar(actual + 1), tiempo());
    }

    function mostrar(n) {
        actual = (n + resenas.length) % resenas.length;
        resenas.forEach((r, i) => {
            r.classList.toggle("visible", i === actual);
            r.setAttribute("aria-hidden", i === actual ? "false" : "true");
        });
        puntos.forEach((p, i) => p.setAttribute("aria-current", i === actual ? "true" : "false"));
        programar();
    }

    function rotar(si) {
        rotando = si;
        pausa.textContent = si ? "Pausar" : "Rotar";
        // Si rota sola, que el lector de pantalla no la vaya leyendo encima de lo demás
        caja.querySelector(".resenas-pista").setAttribute("aria-live", si ? "off" : "polite");
        programar();
    }

    function elegir(n) {
        rotar(false);
        mostrar(n);
    }

    controles.addEventListener("click", (e) => {
        const boton = e.target.closest("button");
        if (!boton) return;
        if (boton.dataset.ir !== undefined) elegir(Number(boton.dataset.ir));
        else if (boton.dataset.resena === "anterior") elegir(actual - 1);
        else if (boton.dataset.resena === "siguiente") elegir(actual + 1);
        else {
            encima = false;
            rotar(!rotando);
        }
    });

    const pista = caja.querySelector(".resenas-pista");
    pista.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") { encima = true; programar(); } });
    pista.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") { encima = false; programar(); } });
    pista.addEventListener("focusin", () => { encima = true; programar(); });
    pista.addEventListener("focusout", () => { encima = false; programar(); });
    document.addEventListener("visibilitychange", programar);

    let inicio = null;
    pista.addEventListener("touchstart", (e) => { inicio = e.touches[0]; }, { passive: true });
    pista.addEventListener("touchend", (e) => {
        if (!inicio) return;
        const dx = e.changedTouches[0].clientX - inicio.clientX;
        const dy = e.changedTouches[0].clientY - inicio.clientY;
        inicio = null;
        if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.5) elegir(actual + (dx < 0 ? 1 : -1));
    });

    caja.classList.add("rota");
    controles.hidden = false;
    rotar(rotando);
    mostrar(0);
})();
