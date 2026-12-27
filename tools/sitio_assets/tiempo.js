/* Línea de tiempo de vidas del sitio de consulta (v0.7.0, issue #18).
   - layoutTimeline(P, opts): función pura y determinista (sin DOM), usable desde node.
   - Render SVG con D3 (escalas, eje y zoom horizontal) sobre la vista Tiempo.
   - Filtros por generación (distancia al foco del árbol), rama (primer apellido) y tipo de hecho.
   - Barra = vida (nacimiento → defunción); punto = sin fecha de defunción; marcas = eventos.
   Requiere: d3 y los globales de sitio.js (P, F, D, esc, lnk, anios, abrir, actual). */

(function (global) {
  "use strict";

  function anioDe(f) { var m = /(\d{4})/.exec(String(f || "")); return m ? +m[1] : 0; }

  // --- layout puro: carriles por persona ---
  // P: {id: {anio_nac, anio_defun, nac, defun, eventos:[{fecha}]}}
  // opts: {ancho, mIzq, mDer, arriba, carril, h}
  function layoutTimeline(P, opts) {
    var o = opts || {};
    var ancho = o.ancho || 960, mIzq = o.mIzq || 170, mDer = o.mDer || 20;
    var arriba = o.arriba || 34, carril = o.carril || 22, h = o.h || 14;
    var ids = Object.keys(P);
    var minA = Infinity, maxA = -Infinity;
    ids.forEach(function (id) {
      var p = P[id];
      var n = p.anio_nac || anioDe(p.nac), d = p.anio_defun || anioDe(p.defun);
      [n, d].forEach(function (y) { if (y) { if (y < minA) minA = y; if (y > maxA) maxA = y; } });
      (p.eventos || []).forEach(function (e) {
        var a = anioDe(e.fecha);
        if (a) { if (a < minA) minA = a; if (a > maxA) maxA = a; }
      });
    });
    if (minA === Infinity) {
      return { carriles: [], sinFecha: ids.slice(), a0: 0, a1: 0, ancho: ancho, alto: arriba + 30,
               mIzq: mIzq, mDer: mDer, arriba: arriba, carril: carril, h: h, vacio: true };
    }
    var a0 = Math.floor(minA / 10) * 10, a1 = Math.ceil(maxA / 10) * 10;
    if (a1 <= a0) a1 = a0 + 10;
    var con = [], sin = [];
    ids.forEach(function (id) {
      var p = P[id];
      var n = p.anio_nac || anioDe(p.nac), d = p.anio_defun || anioDe(p.defun);
      if (!n && !d) { sin.push(id); return; }
      var ini = n || d, fin = d || n;
      con.push({ id: id, anio_ini: ini, anio_fin: fin, punto: !(n && d) });
    });
    con.sort(function (a, b) { return a.anio_ini - b.anio_ini || (a.id < b.id ? -1 : 1); });
    var anchoPlot = Math.max(60, ancho - mIzq - mDer);
    function x(anio) { return mIzq + (anio - a0) / (a1 - a0) * anchoPlot; }
    var carriles = con.map(function (c, i) {
      return { id: c.id, y: arriba + i * carril + (carril - h) / 2, x_ini: x(c.anio_ini), x_fin: x(c.anio_fin),
               anio_ini: c.anio_ini, anio_fin: c.anio_fin, punto: c.punto };
    });
    return { carriles: carriles, sinFecha: sin, a0: a0, a1: a1, ancho: ancho,
             alto: arriba + Math.max(1, carriles.length) * carril + 18,
             mIzq: mIzq, mDer: mDer, arriba: arriba, carril: carril, h: h, vacio: false };
  }

  function xAnio(anio, a0, a1, ancho, mIzq, mDer) {
    var anchoPlot = Math.max(60, ancho - mIzq - mDer);
    return mIzq + (anio - a0) / (a1 - a0) * anchoPlot;
  }

  var API = { layoutTimeline: layoutTimeline, xAnio: xAnio, anioDe: anioDe };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  global.SitioTiempoLayout = API;

  // ============================ navegador =================================================
  if (typeof document === "undefined") return;

  var COL_EVENTO = { "Bautismo": "#1f7a3d", "Residencia": "#004C97", "Censo": "#7a3e9d" };
  function colorEvento(etiqueta) {
    if (COL_EVENTO[etiqueta]) return COL_EVENTO[etiqueta];
    if (/^Oficio/.test(etiqueta)) return "#a8620a";
    if (/^Censo/.test(etiqueta)) return "#7a3e9d";
    return "#6b6a66";
  }

  var T = { gen: "", rama: "", ev: "" };

  function apellidoDe(per) {
    var partes = String(per.nombre || "").trim().split(/\s+/);
    return partes.length > 1 ? partes[1] : "";
  }

  function generaciones() {
    // distancia al foco del árbol: padres −1, hijos +1 (BFS)
    var raiz = (D.meta.raiz && P[D.meta.raiz]) ? D.meta.raiz : (P[actual] ? actual : Object.keys(P)[0]);
    var dist = {}; if (!raiz) return dist;
    dist[raiz] = 0;
    var cola = [raiz];
    while (cola.length) {
      var id = cola.shift(), p = P[id]; if (!p) continue;
      var d = dist[id];
      (p.famc || []).forEach(function (e) {
        var f = F[e.fam]; if (!f) return;
        [f.marido, f.mujer].forEach(function (x) { if (x && P[x] && dist[x] === undefined && x !== id) { dist[x] = d - 1; cola.push(x); } });
      });
      (p.fams || []).forEach(function (fid) {
        var f = F[fid]; if (!f) return;
        [f.marido, f.mujer].concat(f.hijos || []).forEach(function (x) { if (x && P[x] && dist[x] === undefined && x !== id) { dist[x] = d + 1; cola.push(x); } });
      });
    }
    return dist;
  }

  function tiempoMontar() {
    var wrap = document.getElementById("tl-wrap");
    if (!wrap) return;
    var dist = generaciones();
    var svgNS = "http://www.w3.org/2000/svg";
    var tip = document.getElementById("tl-tip");
    var lista = document.getElementById("tl-lista");

    var gens = Object.keys(dist).map(function (k) { return dist[k]; });
    var genSel = document.getElementById("tl-gen");
    var ramaSel = document.getElementById("tl-rama");
    var evSel = document.getElementById("tl-evento");
    if (genSel && !genSel.dataset.listo) {
      genSel.dataset.listo = "1";
      var uniqG = gens.filter(function (v, i, a) { return a.indexOf(v) === i; }).sort(function (a, b) { return a - b; });
      genSel.innerHTML = "<option value=''>todas</option>" + uniqG.map(function (g) {
        return "<option value='" + g + "'>" + (g === 0 ? "0 (foco)" : g > 0 ? "+" + g + " (descendientes)" : g + " (ascendientes)") + "</option>";
      }).join("");
    }
    if (ramaSel && !ramaSel.dataset.listo) {
      ramaSel.dataset.listo = "1";
      var ramas = {};
      Object.keys(P).forEach(function (id) { var a = apellidoDe(P[id]); if (a) ramas[a] = (ramas[a] || 0) + 1; });
      ramaSel.innerHTML = "<option value=''>todas</option>" + Object.keys(ramas).sort().map(function (a) {
        return "<option value='" + esc(a) + "'>" + esc(a) + " (" + ramas[a] + ")</option>";
      }).join("");
    }
    if (evSel && !evSel.dataset.listo) {
      evSel.dataset.listo = "1";
      var evs = {};
      Object.keys(P).forEach(function (id) { (P[id].eventos || []).forEach(function (e) { var t = e.etiqueta || e.tipo; evs[t] = 1; }); });
      evSel.innerHTML = "<option value=''>todos los hitos</option><option value='__vitales'>solo vitales (sin eventos)</option>" +
        Object.keys(evs).sort().map(function (t) { return "<option value='" + esc(t) + "'>" + esc(t) + "</option>"; }).join("");
    }
    if (genSel) { genSel.value = T.gen; genSel.onchange = function () { T.gen = genSel.value; tiempoMontar(); }; }
    if (ramaSel) { ramaSel.value = T.rama; ramaSel.onchange = function () { T.rama = ramaSel.value; tiempoMontar(); }; }
    if (evSel) { evSel.value = T.ev; evSel.onchange = function () { T.ev = evSel.value; tiempoMontar(); }; }
    var fitBtn = document.getElementById("tl-fit");
    if (fitBtn) fitBtn.onclick = function () { if (window.__tlReset) window.__tlReset(); };

    // subconjunto filtrado
    var sub = {};
    Object.keys(P).forEach(function (id) {
      if (T.gen !== "" && dist[id] !== undefined && String(dist[id]) !== T.gen) return;
      if (T.gen !== "" && dist[id] === undefined) return;
      if (T.rama && apellidoDe(P[id]) !== T.rama) return;
      sub[id] = P[id];
    });

    var ancho = Math.max(640, wrap.clientWidth || 960);
    var datos = SitioTiempoLayout.layoutTimeline(sub, { ancho: ancho, mIzq: 170, mDer: 24 });
    wrap.innerHTML = "";
    var svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("id", "tl-svg");
    svg.setAttribute("class", "tl-svg");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Línea de tiempo de vidas: " + datos.carriles.length + " personas de " + datos.a0 + " a " + datos.a1);
    svg.setAttribute("width", ancho);
    svg.setAttribute("height", datos.alto);
    wrap.appendChild(svg);

    var defs = document.createElementNS(svgNS, "defs");
    svg.appendChild(defs);

    if (datos.vacio) {
      var vac = document.createElementNS(svgNS, "text");
      vac.setAttribute("x", 20); vac.setAttribute("y", 30); vac.setAttribute("class", "gsub");
      vac.textContent = "Sin fechas para dibujar la línea de tiempo (ni nacimiento ni defunción en el subconjunto).";
      svg.appendChild(vac);
      if (lista) lista.innerHTML = "<p class='vacio'>Sin fechas en este filtro.</p>";
      return;
    }

    var plot = document.createElementNS(svgNS, "g");
    svg.appendChild(plot);
    var gAxis = document.createElementNS(svgNS, "g");
    gAxis.setAttribute("class", "tl-eje");
    gAxis.setAttribute("transform", "translate(0," + (datos.arriba - 14) + ")");
    svg.appendChild(gAxis);

    var xBase = d3.scaleLinear().domain([datos.a0, datos.a1]).range([datos.mIzq, ancho - datos.mDer]);

    function mostrarTip(ev, texto) {
      if (!tip) return;
      tip.textContent = texto;
      tip.classList.remove("oculto");
      var x = ev.clientX + 14, y = ev.clientY - 10;
      tip.style.left = x + "px"; tip.style.top = y + "px";
    }
    function ocultarTip() { if (tip) tip.classList.add("oculto"); }

    function redibujar(dominio) {
      var a0 = dominio[0], a1 = dominio[1];
      var x = d3.scaleLinear().domain([a0, a1]).range([datos.mIzq, ancho - datos.mDer]);
      var eje = d3.axisTop(x).ticks(Math.max(4, Math.floor((ancho - datos.mIzq - datos.mDer) / 85))).tickFormat(function (v) { return String(Math.round(v)); });
      d3.select(gAxis).call(eje);
      var selPlot = d3.select(plot);
      selPlot.selectAll("*").remove();

      // banda de fondo por filas
      datos.carriles.forEach(function (c, i) {
        if (i % 2) {
          plot.appendChild((function () {
            var r = document.createElementNS(svgNS, "rect");
            r.setAttribute("x", datos.mIzq); r.setAttribute("y", c.y - (datos.carril - datos.h) / 2);
            r.setAttribute("width", Math.max(0, ancho - datos.mIzq - datos.mDer));
            r.setAttribute("height", datos.carril);
            r.setAttribute("class", "tl-fila");
            return r;
          })());
        }
      });

      // carriles
      var carrilesG = document.createElementNS(svgNS, "g");
      plot.appendChild(carrilesG);
      datos.carriles.forEach(function (c) {
        var per = sub[c.id]; if (!per) return;
        var xi = Math.max(datos.mIzq, Math.min(ancho - datos.mDer, x(c.anio_ini)));
        var xf = Math.max(datos.mIzq, Math.min(ancho - datos.mDer, x(c.anio_fin)));
        var g = document.createElementNS(svgNS, "g");
        g.setAttribute("class", "tl-fila-g");
        // nombre a la izquierda (fijo, no depende del zoom)
        var nom = document.createElementNS(svgNS, "text");
        nom.setAttribute("x", datos.mIzq - 8); nom.setAttribute("y", c.y + datos.h - 3);
        nom.setAttribute("text-anchor", "end"); nom.setAttribute("class", "tl-nombre");
        nom.textContent = per.nombre.length > 24 ? per.nombre.slice(0, 23) + "…" : per.nombre;
        nom.setAttribute("data-id", c.id);
        nom.setAttribute("tabindex", "0");
        nom.setAttribute("role", "link");
        nom.setAttribute("aria-label", per.nombre + (anios(per) ? ", " + anios(per) : "") + ". Enter abre la ficha");
        g.appendChild(nom);
        if (!c.punto) {
          var b = document.createElementNS(svgNS, "rect");
          b.setAttribute("x", xi); b.setAttribute("y", c.y);
          b.setAttribute("width", Math.max(2, xf - xi)); b.setAttribute("height", datos.h);
          b.setAttribute("rx", 4); b.setAttribute("class", "tl-barra");
          b.setAttribute("data-id", c.id);
          b.setAttribute("tabindex", "0"); b.setAttribute("role", "button");
          b.setAttribute("aria-label", per.nombre + ", " + c.anio_ini + "–" + c.anio_fin + ". Enter abre la ficha");
          g.appendChild(b);
        } else {
          var punto = document.createElementNS(svgNS, "circle");
          punto.setAttribute("cx", xi); punto.setAttribute("cy", c.y + datos.h / 2); punto.setAttribute("r", 5.5);
          punto.setAttribute("class", "tl-punto");
          punto.setAttribute("data-id", c.id);
          punto.setAttribute("tabindex", "0"); punto.setAttribute("role", "button");
          punto.setAttribute("aria-label", per.nombre + ", " + c.anio_ini + (per.defun ? "–" + per.defun : ", sin fecha de defunción") + ". Enter abre la ficha");
          g.appendChild(punto);
        }
        // marcas de eventos
        (per.eventos || []).forEach(function (ev) {
          if (T.ev === "__vitales") return;
          if (T.ev && T.ev !== "__vitales" && (ev.etiqueta || ev.tipo) !== T.ev) return;
          var a = anioDe(ev.fecha); if (!a) return;
          if (a < a0 || a > a1) return;
          var mx = x(a);
          if (mx < datos.mIzq || mx > ancho - datos.mDer) return;
          var m = document.createElementNS(svgNS, "circle");
          m.setAttribute("cx", mx); m.setAttribute("cy", c.y + datos.h / 2); m.setAttribute("r", 4);
          m.setAttribute("class", "tl-marca");
          m.setAttribute("fill", colorEvento(ev.etiqueta || ev.tipo));
          m.setAttribute("data-id", c.id);
          m.setAttribute("data-ev", (ev.etiqueta || ev.tipo) + "|" + (ev.fecha || "") + "|" + (ev.lugar || ""));
          m.setAttribute("tabindex", "0");
          m.setAttribute("role", "button");
          m.setAttribute("aria-label", per.nombre + ": " + (ev.etiqueta || ev.tipo) + " " + (ev.fecha || "") + (ev.lugar ? ", " + ev.lugar : "") + ". Enter abre la ficha");
          g.appendChild(m);
        });
        carrilesG.appendChild(g);
      });
    }

    // zoom horizontal
    var sel = d3.select(svg);
    var zoom = d3.zoom().scaleExtent([1, 24])
      .translateExtent([[datos.mIzq, 0], [ancho - datos.mDer, datos.alto]])
      .extent([[datos.mIzq, 0], [ancho - datos.mDer, datos.alto]])
      .on("zoom", function (ev) {
        var dom = ev.transform.rescaleX(xBase).domain();
        redibujar(dom);
      });
    sel.call(zoom);
    window.__tlReset = function () { sel.call(zoom.transform, d3.zoomIdentity); };
    redibujar([datos.a0, datos.a1]);

    // interacción: tooltip, clic y teclado
    var hoverId = null;
    function tooltipDe(el, ev) {
      var id = el.getAttribute("data-id"), per = P[id]; if (!per) return;
      var t = "", d = el.getAttribute("data-ev");
      if (d) {
        var p = d.split("|");
        t = per.nombre + " — " + p[0] + (p[1] ? " · " + p[1] : "") + (p[2] ? " · " + p[2] : "");
      } else {
        t = per.nombre + (anios(per) ? " · " + anios(per) : "") + (per.lugar_nac ? " · " + per.lugar_nac : "");
      }
      mostrarTip(ev, t);
    }
    svg.addEventListener("mousemove", function (ev) {
      var el = ev.target.closest ? ev.target.closest("[data-id]") : null;
      if (el) tooltipDe(el, ev); else ocultarTip();
    });
    svg.addEventListener("mouseleave", ocultarTip);
    svg.addEventListener("click", function (ev) {
      var el = ev.target.closest ? ev.target.closest("[data-id]") : null;
      if (!el) return;
      hoverId = el.getAttribute("data-id");
      if (P[hoverId]) abrir(hoverId);
    });
    svg.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" && ev.key !== " ") return;
      var el = ev.target.closest ? ev.target.closest("[data-id]") : null;
      if (!el) return;
      ev.preventDefault(); abrir(el.getAttribute("data-id"));
    });
    svg.addEventListener("focusin", function (ev) {
      var el = ev.target.closest ? ev.target.closest("[data-id]") : null;
      if (el) tooltipDe(el, ev);
    });
    svg.addEventListener("focusout", ocultarTip);

    // lista en texto alternativa (tabla por año)
    if (lista) {
      var filas = datos.carriles.map(function (c) {
        var per = sub[c.id];
        var evs = (per.eventos || []).map(function (ev) { return (ev.etiqueta || ev.tipo) + (ev.fecha ? " (" + ev.fecha + ")" : ""); }).join("; ");
        return { anio: c.anio_ini, id: c.id, txt: anios(per), evs: evs };
      }).sort(function (a, b) { return a.anio - b.anio; });
      var h = "<table class='t'><thead><tr><th>Año</th><th>Persona</th><th>Vida</th><th>Hitos</th></tr></thead><tbody>";
      filas.forEach(function (f) {
        h += "<tr><td>" + f.anio + "</td><td>" + lnk(f.id) + "</td><td>" + esc(f.txt || "—") + "</td><td>" + esc(f.evs || "—") + "</td></tr>";
      });
      h += "</tbody></table>";
      if (datos.sinFecha.length) {
        h += "<p class='sub'>Sin fechas (" + datos.sinFecha.length + "): " + datos.sinFecha.map(function (id) { return lnk(id); }).join(", ") + "</p>";
      }
      lista.innerHTML = h;
    }
  }

  global.tiempoMontar = tiempoMontar;
  if (typeof vista !== "undefined" && vista === "tiempo") tiempoMontar();
})(typeof window !== "undefined" ? window : globalThis);
