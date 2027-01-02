// Índice por temas: muestra solo el tema tocado. El tema va en la dirección (#tema-2),
// así el botón «atrás» del navegador y los enlaces compartidos funcionan.
(function () {
    "use strict";
    var botones = Array.prototype.slice.call(document.querySelectorAll(".indice-temas a"));
    var temas = Array.prototype.slice.call(document.querySelectorAll(".indice-tema"));

    function mostrar(mover) {
        var elegido = temas.find(function (t) { return "#" + t.id === location.hash; }) || temas[0];
        temas.forEach(function (t, i) {
            t.hidden = t !== elegido;
            if (t === elegido) botones[i].setAttribute("aria-current", "true");
            else botones[i].removeAttribute("aria-current");
        });
        if (mover) {
            elegido.focus({ preventScroll: true });
            elegido.scrollIntoView({ block: "nearest" });
        }
    }
    window.addEventListener("hashchange", function () { mostrar(true); });
    mostrar(false);
})();
