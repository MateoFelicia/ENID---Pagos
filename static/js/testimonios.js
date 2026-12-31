/* Reseñas rotativas de la portada.
   La foto gira como un cubo mientras el texto sale para un lado y entra el siguiente por el otro.
   La línea roja sobre cada cara es el reloj: su animación depende del largo del texto, y al terminar
   pasa al que sigue. Tener el mouse encima no la frena: solo el botón de pausa, el teclado sobre
   «Leer completo», la pestaña oculta o que la sección no esté en pantalla. */
(function () {
    const caja = document.getElementById("resenas");
    const controles = caja && caja.querySelector(".resenas-controles");
    if (!controles || !caja.animate) return;

    const pista = caja.querySelector(".resenas-pista");
    const fotos = [...caja.querySelectorAll(".resena-foto")];
    const textos = [...caja.querySelectorAll(".resena-texto")];
    const personas = [...controles.querySelectorAll("[data-ir]")];
    const pausa = controles.querySelector("[data-resena=pausa]");
    // Quien pidió menos movimiento en su dispositivo la recibe quieta y sin giro, y puede ponerla en marcha
    const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let actual = 0;
    let girando = false;
    let pendiente = null;
    let reloj = null;
    let rotando = !quieto;
    let leyendo = false;
    let enPantalla = false;

    function tiempo() {
        const palabras = textos[actual].querySelector("blockquote").textContent.trim().split(/\s+/).length;
        // Ritmo ágil, pedido por Mateo: alcanza para la frase grande y una leída rápida del resto.
        // Para leer todo con calma hay que calcular unos 300 ms por palabra.
        return Math.max(5000, 1000 + palabras * 150);
    }

    function seguirOFrenar() {
        if (rotando && !leyendo && enPantalla && !document.hidden) reloj.play();
        else reloj.pause();
    }

    function arrancarReloj() {
        if (reloj) reloj.cancel();
        reloj = personas[actual].querySelector("i").animate(
            [{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: tiempo(), fill: "forwards" });
        reloj.onfinish = () => ir(actual + 1, 1);
        seguirOFrenar();
    }

    function marcar() {
        personas.forEach((p, i) => p.setAttribute("aria-current", i === actual ? "true" : "false"));
        [fotos, textos].forEach((lista) => lista.forEach(
            (x, i) => x.setAttribute("aria-hidden", i === actual ? "false" : "true")));
    }

    // Dos caras vecinas de un cubo: el eje queda detrás de la foto, a la mitad de su ancho
    function girar(sale, entra, sentido) {
        const m = sale.offsetWidth / 2;
        const cara = (grados, escala) =>
            `perspective(1700px) translateZ(${-m}px) scale(${escala}) rotateY(${grados}deg) translateZ(${m}px)`;
        const opciones = { duration: 1050, easing: "cubic-bezier(.7, 0, .2, 1)" };
        const sombra = { ...opciones, pseudoElement: "::after" };
        return [
            sale.animate([{ transform: cara(0, 1) }, { transform: cara(-45 * sentido, 0.86) }, { transform: cara(-90 * sentido, 1) }], opciones),
            entra.animate([{ transform: cara(90 * sentido, 1) }, { transform: cara(45 * sentido, 0.86) }, { transform: cara(0, 1) }], opciones),
            sale.animate([{ opacity: 0 }, { opacity: 0.75 }], sombra),
            entra.animate([{ opacity: 0.75 }, { opacity: 0 }], sombra),
        ];
    }

    const partes = (texto) => texto.querySelectorAll("blockquote > p, figcaption");

    async function ir(n, sentido) {
        n = (n + fotos.length) % fotos.length;
        if (girando) {
            pendiente = [n, sentido];  // un toque durante el giro no se pierde
            return;
        }
        if (n === actual) return;
        const anterior = actual;
        actual = n;
        marcar();
        arrancarReloj();
        if (quieto) {
            [fotos, textos].forEach((lista) => {
                lista[anterior].classList.remove("visible");
                lista[n].classList.add("visible");
            });
            return;
        }

        girando = true;
        fotos[n].classList.add("visible");
        const giro = girar(fotos[anterior], fotos[n], sentido);
        const salida = [...partes(textos[anterior])].map((p, i) => p.animate(
            [{ opacity: 1, transform: "none" }, { opacity: 0, transform: `translateX(${-40 * sentido}px)` }],
            { duration: 320, delay: i * 30, easing: "ease-in", fill: "both" }));
        await Promise.allSettled(salida.map((a) => a.finished));
        textos[anterior].classList.remove("visible");
        salida.forEach((a) => a.cancel());
        textos[n].classList.add("visible");
        partes(textos[n]).forEach((p, i) => p.animate(
            [{ opacity: 0, transform: `translateX(${56 * sentido}px)` }, { opacity: 1, transform: "none" }],
            { duration: 620, delay: i * 90, easing: "cubic-bezier(.2, .8, .2, 1)", fill: "backwards" }));
        await Promise.allSettled(giro.map((a) => a.finished));
        fotos[anterior].classList.remove("visible");
        girando = false;
        if (pendiente) {
            const sigue = pendiente;
            pendiente = null;
            ir(...sigue);
        }
    }

    function rotar(si) {
        rotando = si;
        pausa.setAttribute("aria-label", si ? "Pausar" : "Reanudar");
        pausa.querySelector("path").setAttribute("d", si ? "M9 6v12M15 6v12" : "M8 5l11 7-11 7z");
        // Si rota sola, que el lector de pantalla no la vaya leyendo encima de lo demás
        pista.setAttribute("aria-live", si ? "off" : "polite");
        seguirOFrenar();
    }

    controles.addEventListener("click", (e) => {
        const boton = e.target.closest("button");
        if (!boton) return;
        if (boton.dataset.ir !== undefined) {
            const n = Number(boton.dataset.ir);
            ir(n, n > actual ? 1 : -1);
        } else if (boton.dataset.resena === "anterior") ir(actual - 1, -1);
        else if (boton.dataset.resena === "siguiente") ir(actual + 1, 1);
        else rotar(!rotando);
    });

    const conTeclado = (si) => { leyendo = si; seguirOFrenar(); };
    textos.forEach((t) => {
        t.addEventListener("focusin", (e) => conTeclado(e.target.matches(":focus-visible")));
        t.addEventListener("focusout", () => conTeclado(false));
    });
    document.addEventListener("visibilitychange", seguirOFrenar);

    let inicio = null;
    pista.addEventListener("touchstart", (e) => { inicio = e.touches[0]; }, { passive: true });
    pista.addEventListener("touchend", (e) => {
        if (!inicio) return;
        const dx = e.changedTouches[0].clientX - inicio.clientX;
        const dy = e.changedTouches[0].clientY - inicio.clientY;
        inicio = null;
        if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.5) ir(actual + (dx < 0 ? 1 : -1), dx < 0 ? 1 : -1);
    });

    caja.classList.add("rota");
    controles.hidden = false;
    fotos[0].classList.add("visible");
    textos[0].classList.add("visible");
    marcar();
    arrancarReloj();
    rotar(rotando);
    new IntersectionObserver((entradas) => {
        enPantalla = entradas[entradas.length - 1].isIntersecting;
        seguirOFrenar();
    }, { threshold: 0.1 }).observe(pista);
})();
