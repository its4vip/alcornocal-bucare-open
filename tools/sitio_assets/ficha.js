/* Ficha narrativa (v0.7.0, issue #19): ego-grafo SVG de 1–2 saltos.
   - layoutEgo(P, F, id, opts): función pura y determinista (sin DOM), usable desde node.
   - Devuelve {nodos, enlaces, refutados, padres, hermanos, pareja, hijos, nietos, ancho, alto}.
   - Render: monta el SVG en #ego-wrap dentro de la vista Familia.
   Requiere: los globales de sitio.js (P, F, esc, anios, abrir). */

(function (global) {
  "use strict";

  var W = 150, H = 42, GX = 18, GY = 54, PAD = 16, TRUNCA = 20;

  function layoutEgo(P, F, id, opts) {
    var o = opts || {};
    var refut = !!o.refutados;
    var vacio = { nodos: [], enlaces: [], refutados: [], padres: [], hermanos: [], pareja: [],
                  hijos: [], nietos: [], ancho: 2 * PAD + W, alto: 2 * PAD + H };
    if (!P[id]) return vacio;
    var p = P[id];
    var padres = [], hermanos = [], pareja = [], hijos = [], nietos = [];
    var refutados = [];
    var usados = {}; usados[id] = true;

    function addUp(lista, x) { if (x && P[x] && !usados[x]) { usados[x] = true; lista.push(x); } }

    // famc: padres y hermanos
    (p.famc || []).forEach(function (e) {
      var f = F[e.fam]; if (!f) return;
      if (e.conf === "REFUTED" && !refut) {
        refutados.push({ fam: e.fam, conf: "REFUTED", nota: e.nota || "", fuentes: e.fuentes || [],
                         padres: [f.marido, f.mujer].filter(function (x) { return x && P[x]; }),
                         direccion: "arriba" });
        return;
      }
      addUp(padres, f.marido); addUp(padres, f.mujer);
      (f.hijos || []).forEach(function (h) {
        if (h === id || !P[h] || usados[h]) return;
        var eh = (P[h].famc || []).find(function (x) { return x.fam === e.fam; });
        if (eh && eh.conf === "REFUTED" && !refut) {
          refutados.push({ fam: e.fam, conf: "REFUTED", nota: eh.nota || "", fuentes: eh.fuentes || [],
                           hermano: h, padres: [], direccion: "hermano" });
          return;
        }
        usados[h] = true; hermanos.push(h);
      });
    });

    // fams: pareja e hijos
    (p.fams || []).forEach(function (fid) {
      var f = F[fid]; if (!f) return;
      var otro = f.marido === id ? f.mujer : f.marido;
      if (otro && P[otro] && !usados[otro] && !pareja.length) { usados[otro] = true; pareja.push(otro); }
      (f.hijos || []).forEach(function (h) {
        if (h === id || !P[h] || usados[h]) return;
        var eh = (P[h].famc || []).find(function (x) { return x.fam === fid; });
        if (eh && eh.conf === "REFUTED" && !refut) {
          refutados.push({ fam: fid, conf: "REFUTED", nota: eh.nota || "", fuentes: eh.fuentes || [],
                           hijo: h, padres: [], direccion: "abajo" });
          return;
        }
        usados[h] = true; hijos.push(h);
      });
    });

    // nietos: hijos de los hijos
    hijos.forEach(function (h) {
      var ph = P[h]; if (!ph) return;
      (ph.fams || []).forEach(function (fid) {
        var f = F[fid]; if (!f) return;
        (f.hijos || []).forEach(function (n) {
          if (n === h || !P[n] || usados[n]) return;
          var en = (P[n].famc || []).find(function (x) { return x.fam === fid; });
          if (en && en.conf === "REFUTED" && !refut) return;
          usados[n] = true; nietos.push(n);
        });
      });
    });

    // filas: 0 padres · 1 hermanos+yo+pareja · 2 hijos · 3 nietos
    var filas = [padres.slice(), hermanos.concat([id]).concat(pareja), hijos.slice(), nietos.slice()];
    var presentes = filas.map(function (f, i) { return f.length ? i : -1; }).filter(function (i) { return i >= 0; });
    var nodos = [], enlaces = [];
    var xSelf = hermanos.length * (W + GX);
    var minX = 0, maxX = 0;
    function posFila(items, filaIdx, centroSobre) {
      var total = items.length * W + (items.length - 1) * GX;
      var inicio = centroSobre !== null ? centroSobre - total / 2 : 0;
      var y = PAD + filaIdx * (H + GY);
      items.forEach(function (pid, i) {
        var x = inicio + i * (W + GX);
        nodos.push({ id: pid, fila: filaIdx, x: x, y: y, w: W, h: H });
        if (x < minX) minX = x;
        if (x + W > maxX) maxX = x + W;
      });
    }
    var selfCenter = xSelf + W / 2;
    var cont = 0;
    var yDe = {};
    presentes.forEach(function (fila) {
      var idx = cont++;
      yDe[fila] = idx;
      var items = filas[fila];
      if (fila === 1) posFila(items, idx, null);
      else if (fila === 0) posFila(items, idx, selfCenter);
      else if (fila === 2) posFila(items, idx, selfCenter);
      else {
        // nietos centrados sobre los hijos
        var hijosCentro = selfCenter;
        if (hijos.length) {
          var tot = hijos.length * W + (hijos.length - 1) * GX;
          hijosCentro = selfCenter; // la fila de hijos está centrada en selfCenter
        }
        posFila(items, idx, hijosCentro);
      }
    });
    var shift = PAD - minX;
    nodos.forEach(function (n) { n.x += shift; });
    var xy = {};
    nodos.forEach(function (n) { xy[n.id] = n; });
    function c(pid) { var n = xy[pid]; return n ? { x: n.x + n.w / 2, y: n.y, yb: n.y + n.h, fila: n.fila } : null; }

    function enl(de, a, conf) {
      var A = c(de), B = c(a); if (!A || !B) return;
      enlaces.push({ de: de, a: a, conf: conf || "SIN_CONF", x1: A.x, y1: B.fila > A.fila ? A.yb : A.y,
                     x2: B.x, y2: B.fila > A.fila ? B.y : B.yb });
    }
    // padres → yo / hermanos
    (p.famc || []).forEach(function (e) {
      if (e.conf === "REFUTED" && !refut) return;
      var f = F[e.fam]; if (!f) return;
      [f.marido, f.mujer].forEach(function (par) {
        if (par && xy[par]) {
          if (xy[id]) enl(par, id, e.conf);
          hermanos.forEach(function (h) {
            if (!xy[h]) return;
            var eh = (P[h].famc || []).find(function (x) { return x.fam === e.fam; });
            enl(par, h, eh ? eh.conf : e.conf);
          });
        }
      });
    });
    // pareja ↔ yo (línea sin conf)
    pareja.forEach(function (sp) { if (xy[sp] && xy[id]) enl(id, sp, "PAREJA"); });
    // yo → hijos, hijo → nietos
    hijos.forEach(function (h) {
      var conf = "SIN_CONF";
      (p.fams || []).forEach(function (fid) {
        var f = F[fid]; if (!f || (f.hijos || []).indexOf(h) < 0) return;
        var e = (P[h].famc || []).find(function (x) { return x.fam === fid; });
        if (e) conf = e.conf;
      });
      enl(id, h, conf);
      (P[h].fams || []).forEach(function (fid) {
        var f = F[fid]; if (!f) return;
        (f.hijos || []).forEach(function (n) {
          if (!xy[n]) return;
          var e = (P[n].famc || []).find(function (x) { return x.fam === fid; });
          enl(h, n, e ? e.conf : "SIN_CONF");
        });
      });
    });

    return { nodos: nodos, enlaces: enlaces, refutados: refutados,
             padres: padres, hermanos: hermanos, pareja: pareja, hijos: hijos, nietos: nietos,
             ancho: Math.max(maxX + shift, W) + PAD,
             alto: PAD + cont * H + Math.max(0, cont - 1) * GY + PAD };
  }

  var API = { layoutEgo: layoutEgo, W: W, H: H };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  global.SitioFichaLayout = API;

  // ============================ navegador =================================================
  if (typeof document === "undefined") return;

  function ruta(e) {
    var mid = (e.y1 + e.y2) / 2;
    return "M " + e.x1 + " " + e.y1 + " C " + e.x1 + " " + mid + ", " + e.x2 + " " + mid + ", " + e.x2 + " " + e.y2;
  }

  function montarEgo() {
    var wrap = document.getElementById("ego-wrap");
    if (!wrap) return;
    var datos = SitioFichaLayout.layoutEgo(P, F, actual, {});
    wrap.innerHTML = "";
    if (!datos.nodos.length) return;
    var svgNS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("id", "ego-svg");
    svg.setAttribute("class", "grafo-svg gego");
    svg.setAttribute("viewBox", "0 0 " + datos.ancho + " " + datos.alto);
    svg.setAttribute("width", Math.round(datos.ancho));
    svg.setAttribute("height", Math.round(datos.alto));
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Ego-grafo de " + nom(actual) + ": padres, hermanos, pareja, hijos y nietos");
    var g = document.createElementNS(svgNS, "g");
    svg.appendChild(g);
    datos.enlaces.forEach(function (e) {
      var p = document.createElementNS(svgNS, "path");
      p.setAttribute("d", ruta(e));
      p.setAttribute("class", "glink c-" + e.conf);
      var tit = document.createElementNS(svgNS, "title");
      tit.textContent = e.conf + " · " + nom(e.de) + " → " + nom(e.a);
      p.appendChild(tit);
      g.appendChild(p);
    });
    datos.nodos.forEach(function (n) {
      var per = P[n.id]; if (!per) return;
      var ng = document.createElementNS(svgNS, "g");
      ng.setAttribute("class", "gnodo" + (n.id === actual ? " foco" : ""));
      ng.setAttribute("transform", "translate(" + n.x.toFixed(1) + "," + n.y.toFixed(1) + ")");
      ng.setAttribute("tabindex", "0");
      ng.setAttribute("role", "button");
      ng.setAttribute("data-id", n.id);
      ng.setAttribute("aria-label", per.nombre + (anios(per) ? ", " + anios(per) : "") + ". Enter abre la ficha");
      var r = document.createElementNS(svgNS, "rect");
      r.setAttribute("width", n.w); r.setAttribute("height", n.h); r.setAttribute("rx", 7);
      ng.appendChild(r);
      var t1 = document.createElementNS(svgNS, "text");
      t1.setAttribute("x", 9); t1.setAttribute("y", 17); t1.setAttribute("class", "gnombre");
      t1.setAttribute("font-size", 11.5);
      t1.textContent = per.nombre.length > TRUNCA ? per.nombre.slice(0, TRUNCA - 1) + "…" : per.nombre;
      ng.appendChild(t1);
      var t2 = document.createElementNS(svgNS, "text");
      t2.setAttribute("x", 9); t2.setAttribute("y", 32); t2.setAttribute("class", "gsub");
      t2.setAttribute("font-size", 10);
      t2.textContent = anios(per) || "sin fechas";
      ng.appendChild(t2);
      var tit = document.createElementNS(svgNS, "title");
      tit.textContent = per.nombre + (anios(per) ? " · " + anios(per) : "");
      ng.appendChild(tit);
      g.appendChild(ng);
    });
    wrap.appendChild(svg);
    svg.addEventListener("click", function (ev) {
      var el = ev.target.closest("[data-id]"); if (!el) return;
      if (el.getAttribute("data-id") !== actual) abrir(el.getAttribute("data-id"));
    });
    svg.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" && ev.key !== " ") return;
      var el = ev.target.closest("[data-id]"); if (!el) return;
      ev.preventDefault(); abrir(el.getAttribute("data-id"));
    });
    // acciones del hero
    var bArbol = document.getElementById("f-arbol");
    if (bArbol) bArbol.onclick = function () { ir("arbol"); };
    var bAb = document.getElementById("f-abanico");
    if (bAb) bAb.onclick = function () { if (window.grafoAbrir) window.grafoAbrir(actual, "abanico"); else ir("arbol"); };
    var bImp = document.getElementById("f-imprimir");
    if (bImp) bImp.onclick = function () { window.print(); };
  }

  global.fichaMontar = montarEgo;
  if (typeof vista !== "undefined" && vista === "familia") montarEgo();
})(typeof window !== "undefined" ? window : globalThis);
