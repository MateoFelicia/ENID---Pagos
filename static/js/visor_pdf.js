// Visor del PDF de la clase: pide cada página como imagen (ya con la marca de agua) y la
// pinta en un <canvas>, recién cuando se acerca a la pantalla. No hay enlace al PDF.
// Bloquear el clic derecho, arrastrar, imprimir y Ctrl+S solo frena al alumno curioso:
// una captura de pantalla siempre se puede sacar, para eso está el logo de ENID encima.
(function () {
    "use strict";
    var visor = document.querySelector("[data-visor-pdf]");
    if (!visor) return;

    var base = visor.getAttribute("data-url").replace(/\/0$/, "/");
    var hojas = visor.querySelector("[data-visor-hojas]");
    var contador = visor.querySelector("[data-visor-contador]");
    var lienzos = Array.prototype.slice.call(visor.querySelectorAll("canvas[data-pagina]"));
    var total = lienzos.length;

    function pintar(lienzo) {
        if (lienzo.dataset.estado) return;
        lienzo.dataset.estado = "cargando";
        fetch(base + lienzo.dataset.pagina, {
            credentials: "same-origin",
            cache: "no-store",
            headers: { "X-ENID-Visor": "1" }
        }).then(function (r) {
            if (!r.ok) throw new Error(r.status);
            return r.blob();
        }).then(function (blob) {
            return createImageBitmap(blob);
        }).then(function (imagen) {
            lienzo.width = imagen.width;
            lienzo.height = imagen.height;
            lienzo.getContext("2d").drawImage(imagen, 0, 0);
            if (imagen.close) imagen.close();
            lienzo.dataset.estado = "lista";
        }).catch(function () {
            lienzo.dataset.estado = "";   // se reintenta la próxima vez que aparezca
        });
    }

    if ("IntersectionObserver" in window) {
        var cerca = new IntersectionObserver(function (entradas) {
            entradas.forEach(function (e) { if (e.isIntersecting) pintar(e.target); });
        }, { root: hojas, rootMargin: "800px 0px" });
        lienzos.forEach(function (l) { cerca.observe(l); });

        var visible = new IntersectionObserver(function (entradas) {
            entradas.forEach(function (e) {
                if (e.isIntersecting && contador) contador.textContent = "Página " + e.target.dataset.pagina + " de " + total;
            });
        }, { root: hojas, threshold: 0.5 });
        lienzos.forEach(function (l) { visible.observe(l); });
    } else {
        lienzos.forEach(pintar);
    }

    // Saltar a una página: desde el índice por temas (?desde=) o desde un enlace del propio PDF
    function ir(numero) {
        var hoja = lienzos[numero - 1] && lienzos[numero - 1].parentNode;
        if (hoja) hojas.scrollTop += hoja.getBoundingClientRect().top - hojas.getBoundingClientRect().top - 8;
    }
    document.addEventListener("click", function (e) {
        var boton = e.target.closest && e.target.closest("[data-ir-pagina]");
        if (boton) ir(Number(boton.dataset.irPagina));
    });
    ir(Number(visor.dataset.desde));

    // Sin menú contextual, sin arrastrar y sin seleccionar dentro del visor
    ["contextmenu", "dragstart", "selectstart", "copy"].forEach(function (evento) {
        visor.addEventListener(evento, function (e) { e.preventDefault(); });
    });

    // Ctrl/Cmd + P (imprimir) y Ctrl/Cmd + S (guardar) no hacen nada en esta página
    document.addEventListener("keydown", function (e) {
        var tecla = (e.key || "").toLowerCase();
        if ((e.ctrlKey || e.metaKey) && (tecla === "p" || tecla === "s")) e.preventDefault();
    });

    var pantalla = visor.querySelector("[data-visor-pantalla]");
    if (pantalla) {
        if (!visor.requestFullscreen) {
            pantalla.hidden = true;
        } else {
            pantalla.addEventListener("click", function () {
                if (document.fullscreenElement) document.exitFullscreen();
                else visor.requestFullscreen();
            });
            document.addEventListener("fullscreenchange", function () {
                pantalla.textContent = document.fullscreenElement ? "Salir de pantalla completa" : "Pantalla completa";
            });
        }
    }
})();
