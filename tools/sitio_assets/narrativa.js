/* Narrativa del sitio (v0.7.0, issue #20):
   - Modo presentación (oculta IDs, jerga y controles; Esc para salir).
   - Resaltar evidencia (atenúa los vínculos de otro nivel, en grafo, abanico y ego-grafo).
   - Recorrido guiado sobre las paradas de D.relato (anterior/siguiente/progreso/Esc). */

(function (global) {
  "use strict";
  if (typeof document === "undefined") return;

  var N = { presentacion: false, tour: -1 };

  function $id(x) { return document.getElementById(x); }

  // ---------- modo presentación ----------
  function presentacion(on) {
    N.presentacion = !!on;
    document.body.classList.toggle("presentacion", N.presentacion);
    var b = $id("btn-presentar");
    if (b) b.textContent = N.presentacion ? "Salir (Esc)" : "Presentar";
  }

  // ---------- resaltar evidencia ----------
  function resaltar(ev) {
    var v = ev || "";
    if (v) document.body.setAttribute("data-evidencia", v);
    else document.body.removeAttribute("data-evidencia");
  }

  // ---------- recorrido guiado ----------
  function relato() { return (typeof D !== "undefined" && D && D.relato) ? D.relato : []; }

  function aplicarParada(i) {
    var paradas = relato();
    if (i < 0 || i >= paradas.length) return;
    N.tour = i;
    var p = paradas[i];
    var box = $id("tour");
    if (!box) return;
    box.classList.remove("oculto");
    $id("tour-paso").textContent = (i + 1) + " / " + paradas.length;
    $id("tour-titulo").textContent = p.titulo || "";
    $id("tour-texto").textContent = p.texto || "";
    var barra = $id("tour-barra");
    if (barra) barra.style.width = Math.round(100 * (i + 1) / paradas.length) + "%";
    $id("tour-prev").disabled = i === 0;
    $id("tour-next").textContent = i === paradas.length - 1 ? "Fin" : "Siguiente ▶";
    // navegar a la parada
    if (p.persona && typeof P !== "undefined" && P[p.persona]) actual = p.persona;
    if (p.vista === "arbol" && p.grafo && typeof window !== "undefined" && global.grafoAbrir) {
      global.grafoAbrir(actual, p.grafo);
    } else if (p.vista) {
      vista = p.vista;
      if (typeof ponerHash === "function") ponerHash();
      if (typeof pintar === "function") pintar();
    }
    // transición suave del contenido (salvo reduced-motion)
    var cont = $id("contenido");
    if (cont && !(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches)) {
      cont.classList.remove("destello");
      void cont.offsetWidth;
      cont.classList.add("destello");
    }
  }

  function tourIniciar() {
    var paradas = relato();
    if (!paradas.length) return;
    if (N.presentacion) presentacion(false);
    aplicarParada(0);
  }

  function tourSalir() {
    N.tour = -1;
    var box = $id("tour");
    if (box) box.classList.add("oculto");
  }

  function init() {
    var bPres = $id("btn-presentar");
    if (bPres) bPres.addEventListener("click", function () { presentacion(!N.presentacion); });
    var sel = $id("sel-evidencia");
    if (sel) sel.addEventListener("change", function () { resaltar(sel.value); });
    var bTour = $id("btn-tour");
    if (bTour) bTour.addEventListener("click", tourIniciar);
    var bPrev = $id("tour-prev");
    if (bPrev) bPrev.addEventListener("click", function () { if (N.tour > 0) aplicarParada(N.tour - 1); });
    var bNext = $id("tour-next");
    if (bNext) bNext.addEventListener("click", function () {
      var paradas = relato();
      if (N.tour >= paradas.length - 1) { tourSalir(); return; }
      aplicarParada(N.tour + 1);
    });
    var bSalir = $id("tour-salir");
    if (bSalir) bSalir.addEventListener("click", tourSalir);
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") {
        if (N.tour >= 0) { tourSalir(); return; }
        if (N.presentacion) { presentacion(false); return; }
      }
      if (N.tour >= 0 && (ev.key === "ArrowRight" || ev.key === "PageDown")) {
        ev.preventDefault(); aplicarParada(Math.min(N.tour + 1, relato().length - 1));
      }
      if (N.tour >= 0 && (ev.key === "ArrowLeft" || ev.key === "PageUp")) {
        ev.preventDefault(); aplicarParada(Math.max(N.tour - 1, 0));
      }
    });
  }

  global.Narrativa = { presentacion: presentacion, resaltar: resaltar, tourIniciar: tourIniciar,
                       tourSalir: tourSalir, aplicarParada: aplicarParada, estado: N };
  init();
})(typeof window !== "undefined" ? window : globalThis);
