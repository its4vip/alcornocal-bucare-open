/* Grafo SVG interactivo del sitio de consulta (v0.7.0, issue #16).
   - Layout puro y determinista (sin DOM) → usable desde node en pruebas.
   - Vistas: pedigrí (ascendientes), descendencia, reloj de arena.
   - D3 (ISC, vendorizado): zoom/arrastre y transiciones.
   - Estilos de vínculo por _CONF: PROVEN continua, PROBABLE discontinua,
     PROVISIONAL punteada, REFUTED roja (solo si se piden).
   Requiere: d3, y en el navegador los globales de sitio.js (P, F, esc, chip, lnk, actual, ponerHash, pintar). */

(function (global) {
  "use strict";

  // --- geometría fija de las fichas ---
  var W = 188, H = 54, GX = 26, GY = 58, PAD = 24;
  var TRUNCA = 23;

  // --- layout pedigrí: ascendientes del foco, con poda y colapso ---
  // Devuelve {nodos, enlaces, ancho, alto}
  function layoutPedigri(P, F, raiz, prof, opts) {
    var o = opts || {};
    var col = o.colapsados instanceof Set ? o.colapsados : new Set(o.colapsados || []);
    var refut = !!o.refutados;
    var nodos = [], enlaces = [], vistos = {};
    if (!P[raiz]) return { nodos: nodos, enlaces: enlaces, ancho: W, alto: H };
    var profMax = Math.max(0, Math.min(prof, 8));

    function medida(pid, gen, prefijo) {
      if (!pid || !P[pid] || gen >= profMax || col.has("a:" + pid)) return W;
      var e = (P[pid].famc || []).filter(function (x) { return refut || x.conf !== "REFUTED"; })[0];
      var f = e ? F[e.fam] : null;
      if (!f || (!f.marido && !f.mujer)) return W;
      var a = f.marido ? medida(f.marido, gen + 1, prefijo) : 0;
      var b = f.mujer ? medida(f.mujer, gen + 1, prefijo) : 0;
      var hijos = (f.marido ? a : 0) + (f.mujer ? b : 0) + ((f.marido && f.mujer) ? GX : 0);
      return Math.max(W, hijos || W);
    }

    function coloca(pid, gen, x0, ancho) {
      if (!pid || !P[pid] || vistos[pid + ":" + gen]) return;
      vistos[pid + ":" + gen] = true;
      var nodo = { id: pid, gen: gen, x: x0 + (ancho - W) / 2, y: PAD + gen * (H + GY), w: W, h: H,
                   rol: gen === 0 ? "foco" : (gen % 2 === 1 ? "arriba" : "arriba"),
                   lados: "a" };
      nodos.push(nodo);
      if (gen >= profMax) return;
      if (!col.has("a:" + pid)) {
        var e = (P[pid].famc || []).filter(function (x) { return refut || x.conf !== "REFUTED"; })[0];
        var f = e ? F[e.fam] : null;
        if (f && (f.marido || f.mujer)) {
          var a = f.marido ? medida(f.marido, gen + 1, "a") : 0;
          var b = f.mujer ? medida(f.mujer, gen + 1, "a") : 0;
          var total = (f.marido ? a : 0) + (f.mujer ? b : 0) + ((f.marido && f.mujer) ? GX : 0);
          var inicio = x0 + (ancho - total) / 2;
          var cx = x0 + ancho / 2, cy = PAD + gen * (H + GY);
          var posX = inicio;
          if (f.marido) { enlaces.push({ de: pid, a: f.marido, conf: e.conf, gen: gen, x1: cx, y1: cy, x2: posX + a / 2, y2: PAD + (gen + 1) * (H + GY) }); coloca(f.marido, gen + 1, posX, a); posX += a + GX; }
          if (f.mujer) { enlaces.push({ de: pid, a: f.mujer, conf: e.conf, gen: gen, x1: cx, y1: cy, x2: posX + b / 2, y2: PAD + (gen + 1) * (H + GY) }); coloca(f.mujer, gen + 1, posX, b); }
        }
      }
    }

    var anchoTotal = medida(raiz, 0, "a");
    coloca(raiz, 0, 0, anchoTotal);
    var maxGen = 0;
    nodos.forEach(function (n) { if (n.gen > maxGen) maxGen = n.gen; });
    return { nodos: nodos, enlaces: enlaces, ancho: Math.max(anchoTotal, W) + 2 * PAD,
             alto: PAD * 2 + (maxGen + 1) * H + maxGen * GY };
  }

  // --- layout descendencia: pareja + hijos debajo ---
  function layoutDescendencia(P, F, raiz, prof, opts) {
    var o = opts || {};
    var col = o.colapsados instanceof Set ? o.colapsados : new Set(o.colapsados || []);
    var refut = !!o.refutados;
    var nodos = [], enlaces = [], enCamino = {};
    if (!P[raiz]) return { nodos: nodos, enlaces: enlaces, ancho: W, alto: H };
    var profMax = Math.max(0, Math.min(prof, 8));

    function parejaDe(pid) {
      // primera familia con cónyuge o hijos (no REFUTED si no se piden)
      var out = [];
      (P[pid].fams || []).forEach(function (fid) {
        var f = F[fid]; if (!f) return;
        var otro = f.marido === pid ? f.mujer : f.marido;
        out.push({ fam: fid, pareja: otro || null, hijos: (f.hijos || []).filter(function (h) { return h !== pid && P[h]; }) });
      });
      return out;
    }

    function medida(pid, gen) {
      if (!pid || !P[pid] || gen >= profMax || col.has("d:" + pid) || enCamino[pid]) return W;
      var fams = parejaDe(pid);
      var hijoTot = 0, conHijos = 0;
      enCamino[pid] = true;
      fams.forEach(function (fm) {
        if (!fm.hijos.length) return;
        conHijos++;
        var w = 0;
        fm.hijos.forEach(function (h, i) { w += medida(h, gen + 1) + (i ? GX : 0); });
        hijoTot = Math.max(hijoTot, w);
      });
      delete enCamino[pid];
      var parejaW = fams.some(function (fm) { return fm.pareja && P[fm.pareja]; }) ? W + 14 : 0;
      var propio = W + parejaW;
      return Math.max(propio, hijoTot);
    }

    function coloca(pid, gen, x0, ancho) {
      if (!pid || !P[pid] || enCamino[pid]) return;
      var y = PAD + gen * (H + GY);
      var fams = parejaDe(pid);
      var pareja = null;
      for (var i = 0; i < fams.length; i++) { if (fams[i].pareja && P[fams[i].pareja] && !enCamino[fams[i].pareja]) { pareja = fams[i].pareja; break; } }
      var conyuge = fams.find(function (fm) { return fm.pareja === pareja; });
      var anchoP = pareja ? W + 14 + W : W;
      var px = x0 + (ancho - anchoP) / 2;
      nodos.push({ id: pid, gen: gen, x: px, y: y, w: W, h: H, lados: "d" });
      if (pareja) nodos.push({ id: pareja, gen: gen, x: px + W + 14, y: y, w: W, h: H, lados: "d", pareja: true });
      if (gen >= profMax || col.has("d:" + pid)) return;
      enCamino[pid] = true;
      var hijos = [];
      (conyuge ? [conyuge] : []).concat(fams).forEach(function (fm) {
        (fm.hijos || []).forEach(function (h) {
          var e = (P[h].famc || []).find(function (x) { return x.fam === fm.fam; });
          if (!e) e = { conf: "SIN_CONF" };
          if (e.conf === "REFUTED" && !refut) return;
          if (hijos.some(function (x) { return x.id === h; })) return;
          hijos.push({ id: h, fam: fm.fam, conf: e.conf });
        });
      });
      if (hijos.length) {
        var anchos = hijos.map(function (h) { return medida(h.id, gen + 1); });
        var total = anchos.reduce(function (a, b) { return a + b; }, 0) + GX * (hijos.length - 1);
        var inicio = x0 + (ancho - total) / 2;
        var cx = px + anchoP / 2, cy = y + H;
        var posX = inicio;
        hijos.forEach(function (h, idx) {
          var w = anchos[idx];
          enlaces.push({ de: pid, a: h.id, conf: h.conf, gen: gen, x1: cx, y1: cy, x2: posX + w / 2, y2: y + H + GY });
          coloca(h.id, gen + 1, posX, w);
          posX += w + GX;
        });
      }
      delete enCamino[pid];
    }

    var anchoTotal = medida(raiz, 0);
    coloca(raiz, 0, 0, anchoTotal);
    var maxGen = 0;
    nodos.forEach(function (n) { if (n.gen > maxGen) maxGen = n.gen; });
    return { nodos: nodos, enlaces: enlaces, ancho: Math.max(anchoTotal, W) + 2 * PAD,
             alto: PAD * 2 + (maxGen + 1) * H + maxGen * GY };
  }

  // --- layout reloj de arena: ascendientes arriba + descendientes abajo ---
  function layoutHourglass(P, F, raiz, prof, opts) {
    if (!P[raiz]) return { nodos: [], enlaces: [], ancho: W, alto: H };
    var up = layoutPedigri(P, F, raiz, prof, opts);
    var down = layoutDescendencia(P, F, raiz, prof, opts);
    // posiciones relativas al propio layout
    var focoUp = up.nodos.find(function (n) { return n.id === raiz && n.gen === 0; });
    var focoDown = down.nodos.find(function (n) { return n.id === raiz && n.gen === 0; });
    var arribaAlto = 0, abajoAlto = 0;
    up.nodos.forEach(function (n) { arribaAlto = Math.max(arribaAlto, n.y + n.h); });
    down.nodos.forEach(function (n) { abajoAlto = Math.max(abajoAlto, n.y + n.h); });
    var baseFoco = arribaAlto + GY;                 // fila del foco
    var yFin = baseFoco + abajoAlto - PAD;          // altura total estimada
    // desplazamientos horizontales: alinear el foco del descendiente con el del pedigrí
    var dxUp = 0, dxDown = 0;
    if (focoUp && focoDown) { var xFoco = focoUp.x; dxDown = xFoco - focoDown.x; }
    var minX = Infinity, maxX = -Infinity;
    function acum(n, dx, dy) { var x = n.x + dx, y = n.y + dy; if (x < minX) minX = x; if (x + n.w > maxX) maxX = x + n.w; }
    up.nodos.forEach(function (n) { acum(n, dxUp, 0); });
    down.nodos.forEach(function (n) { if (n.gen === 0) acum(n, dxDown, baseFoco - PAD); });
    var shift = minX < PAD ? PAD - minX : 0;
    var nodos = [], vistos = {};
    up.nodos.forEach(function (n) {
      var y = baseFoco - (n.y - PAD);              // invierte: gen 0 (foco) en baseFoco, ancestros arriba
      var nn = { id: n.id, gen: n.gen, x: n.x + shift, y: y, w: n.w, h: n.h, lados: "a" };
      if (n.gen === 0) nn.gen = 0;
      nodos.push(nn); vistos["a:" + n.id] = nn;
    });
    down.nodos.forEach(function (n) {
      if (n.gen === 0 && n.id === raiz) return;    // el foco ya está; la pareja sí se muestra
      var nn = { id: n.id, gen: n.gen, x: n.x + dxDown + shift, y: n.y + baseFoco - PAD, w: n.w, h: n.h, lados: "d", pareja: n.pareja };
      if (n.pareja) nn.id = n.id;
      nodos.push(nn);
    });
    var enlaces = [];
    up.enlaces.forEach(function (e) {
      var x1 = e.x1 + shift, y1 = baseFoco - (e.y1 - PAD), x2 = e.x2 + shift, y2 = baseFoco - (e.y2 - PAD);
      enlaces.push({ de: e.de, a: e.a, conf: e.conf, x1: x1, y1: y1, x2: x2, y2: y2, gen: e.gen, sube: true });
    });
    down.enlaces.forEach(function (e) {
      enlaces.push({ de: e.de, a: e.a, conf: e.conf, x1: e.x1 + dxDown + shift, y1: e.y1 + baseFoco - PAD,
                     x2: e.x2 + dxDown + shift, y2: e.y2 + baseFoco - PAD, gen: e.gen, sube: false });
    });
    // recorta alto para incluir el de abajo
    var maxY = 0, maxX = 0, minXf = Infinity;
    nodos.forEach(function (n) { maxY = Math.max(maxY, n.y + n.h); maxX = Math.max(maxX, n.x + n.w); minXf = Math.min(minXf, n.x); });
    if (minXf < 0) { nodos.forEach(function (n) { n.x -= minXf; }); enlaces.forEach(function (e) { e.x1 -= minXf; e.x2 -= minXf; }); maxX -= minXf; }
    return { nodos: nodos, enlaces: enlaces, ancho: maxX + PAD, alto: Math.max(yFin, maxY) + PAD };
  }

  var P_ = {}, F_ = {}, OPT_ = {};
  var API = { layoutPedigri: layoutPedigri, layoutDescendencia: layoutDescendencia,
              layoutHourglass: layoutHourglass, W: W, H: H };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  global.SitioGrafoLayout = API;

  // ============================ navegador =================================================
  if (typeof document === "undefined") return;

  var G = { vista: "pedigri", prof: 4, refutados: false, colapsados: new Set(), sel: null };

  function el(html) { var t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstChild; }
  function etiqueta(id) { return id && P[id] ? P[id].nombre : id; }

  function enlacePath(e) {
    var sube = e.y2 < e.y1;
    var mid = sube ? e.y1 - GY / 2 : e.y1 + GY / 2;
    return "M " + e.x1 + " " + e.y1 + " C " + e.x1 + " " + mid + ", " + e.x2 + " " + mid + ", " + e.x2 + " " + e.y2;
  }

  function montar() {
    var wrap = document.getElementById("grafo-wrap");
    if (!wrap) return;
    P_ = P; F_ = F; OPT_ = { colapsados: G.colapsados, refutados: G.refutados };
    var fn = G.vista === "descendencia" ? SitioGrafoLayout.layoutDescendencia
           : G.vista === "hourglass" ? SitioGrafoLayout.layoutHourglass
           : SitioGrafoLayout.layoutPedigri;
    var datos = fn(P, F, actual, G.prof, OPT_);
    var panel = document.getElementById("grafo-panel");
    var lista = document.getElementById("grafo-lista");

    var svgNS = "http://www.w3.org/2000/svg";
    wrap.innerHTML = "";
    var svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("id", "grafo-svg");
    svg.setAttribute("class", "grafo-svg");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Árbol de " + etiqueta(actual) + " — vista " + G.vista);
    svg.setAttribute("tabindex", "0");
    var g = document.createElementNS(svgNS, "g");
    g.setAttribute("id", "grafo-g");
    svg.appendChild(g);
    wrap.appendChild(svg);

    // enlaces
    datos.enlaces.forEach(function (e) {
      var p = document.createElementNS(svgNS, "path");
      p.setAttribute("d", enlacePath(e));
      p.setAttribute("class", "glink c-" + (e.conf || "SIN_CONF"));
      p.setAttribute("data-de", e.de);
      p.setAttribute("data-a", e.a);
      var t = document.createElementNS(svgNS, "title");
      t.textContent = (e.conf || "SIN_CONF") + " · " + etiqueta(e.de) + " → " + etiqueta(e.a);
      p.appendChild(t);
      g.appendChild(p);
      if (e.conf === "REFUTED") {
        var x = document.createElementNS(svgNS, "text");
        x.setAttribute("x", (e.x1 + e.x2) / 2);
        x.setAttribute("y", (e.y1 + e.y2) / 2);
        x.setAttribute("class", "grefut");
        x.textContent = "×";
        g.appendChild(x);
      }
    });

    // nodos
    datos.nodos.forEach(function (n) {
      var per = P[n.id]; if (!per) return;
      var ng = document.createElementNS(svgNS, "g");
      ng.setAttribute("class", "gnodo" + (n.id === actual ? " foco" : "") + (n.pareja ? " pareja" : ""));
      ng.setAttribute("transform", "translate(" + n.x + "," + n.y + ")");
      ng.setAttribute("tabindex", "0");
      ng.setAttribute("role", "button");
      ng.setAttribute("data-gid", n.id);
      var etiquetaAria = per.nombre + (anios(per) ? ", " + anios(per) : "") + (per.privada ? ", privada" : "");
      ng.setAttribute("aria-label", etiquetaAria + ". Enter abre la ficha");
      var r = document.createElementNS(svgNS, "rect");
      r.setAttribute("width", n.w); r.setAttribute("height", n.h); r.setAttribute("rx", 8);
      ng.appendChild(r);
      var t1 = document.createElementNS(svgNS, "text");
      t1.setAttribute("x", 10); t1.setAttribute("y", 22); t1.setAttribute("class", "gnombre");
      var nombre = per.nombre.length > TRUNCA ? per.nombre.slice(0, TRUNCA - 1) + "…" : per.nombre;
      t1.textContent = (per.sexo === "F" ? "♀ " : per.sexo === "M" ? "♂ " : "") + nombre;
      ng.appendChild(t1);
      var t2 = document.createElementNS(svgNS, "text");
      t2.setAttribute("x", 10); t2.setAttribute("y", 41); t2.setAttribute("class", "gsub");
      t2.textContent = anios(per) || "sin fechas";
      ng.appendChild(t2);
      var tit = document.createElementNS(svgNS, "title");
      tit.textContent = per.nombre + (anios(per) ? " · " + anios(per) : "");
      ng.appendChild(tit);
      // botón colapsar/expandir si tiene rama en esa dirección
      var esDesc = n.lados === "d";
      var tieneRama = esDesc
        ? (per.fams || []).some(function (f) { return F[f] && (F[f].hijos || []).length; })
        : (per.famc || []).some(function (e) { return G.refutados || e.conf !== "REFUTED"; });
      if (tieneRama) {
        var clave = (esDesc ? "d:" : "a:") + n.id;
        var colapsado = G.colapsados.has(clave);
        var c = document.createElementNS(svgNS, "g");
        c.setAttribute("class", "gtoggle");
        c.setAttribute("data-toggle", n.id);
        c.setAttribute("data-clave", clave);
        c.setAttribute("role", "button");
        c.setAttribute("aria-label", (colapsado ? "Expandir" : "Colapsar") + " rama de " + per.nombre);
        var cr = document.createElementNS(svgNS, "circle");
        cr.setAttribute("cx", n.w - 6); cr.setAttribute("cy", n.h - 4); cr.setAttribute("r", 9);
        c.appendChild(cr);
        var ct = document.createElementNS(svgNS, "text");
        ct.setAttribute("x", n.w - 6); ct.setAttribute("y", n.h); ct.setAttribute("text-anchor", "middle");
        ct.textContent = colapsado ? "+" : "−";
        c.appendChild(ct);
        ng.appendChild(c);
      }
      g.appendChild(ng);
    });

    // zoom/arrastre con D3
    var reducido = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    var vw = Math.max(320, wrap.clientWidth || 900);
    var vh = Math.max(300, Math.min(760, datos.alto + 20));
    svg.setAttribute("width", vw); svg.setAttribute("height", vh);
    var zoom = d3.zoom().scaleExtent([0.25, 2.5]).on("zoom", function (ev) {
      g.setAttribute("transform", ev.transform.toString());
    });
    var sel = d3.select(svg);
    sel.call(zoom);
    function ajustar(anim) {
      var k = Math.min(1, (vw - 8) / datos.ancho, (vh - 8) / datos.alto);
      var tx = (vw - datos.ancho * k) / 2, ty = (vh - datos.alto * k) / 2;
      var tr = d3.zoomIdentity.translate(tx, ty).scale(k);
      if (anim && !reducido && sel.transition) sel.transition().duration(220).call(zoom.transform, tr);
      else sel.call(zoom.transform, tr);
      G.fit = ajustar;
    }
    ajustar(false);
    if (G.sel && P[G.sel]) g.querySelectorAll(".gnodo").forEach(function (ng) {
      if (ng.getAttribute("data-gid") === G.sel) ng.classList.add("sel");
    });

    // panel lateral
    mostrarPanel(panel, G.sel && P[G.sel] ? G.sel : actual);

    // lista alternativa accesible
    if (lista) {
      var porGen = {};
      datos.nodos.forEach(function (n) { (porGen[n.gen] = porGen[n.gen] || []).push(n); });
      var html = "";
      Object.keys(porGen).map(Number).sort(function (a, b) { return a - b; }).forEach(function (gn) {
        html += "<h4>" + (gn === 0 ? "Generación 0 (foco)" : "Generación " + gn) + "</h4><ul class='limpia'>";
        porGen[gn].forEach(function (n) {
          var per = P[n.id]; if (!per) return;
          var enl = datos.enlaces.filter(function (e) { return e.a === n.id; })
            .map(function (e) { return e.conf; }).join(", ");
          html += "<li>" + lnk(n.id) + " <span class='sub'>" + esc(anios(per) || "") + (enl ? " · " + esc(enl) : "") + "</span></li>";
        });
        html += "</ul>";
      });
      lista.innerHTML = html || "<p class='vacio'>Sin personas en el grafo.</p>";
    }

    // eventos del grafo
    svg.addEventListener("click", function (ev) {
      var tg = ev.target.closest("[data-toggle]");
      if (tg) {
        ev.stopPropagation();
        var clave = tg.getAttribute("data-clave");
        if (G.colapsados.has(clave)) G.colapsados.delete(clave); else G.colapsados.add(clave);
        montar();
        return;
      }
      var ng = ev.target.closest(".gnodo");
      if (!ng) return;
      var id = ng.getAttribute("data-gid");
      if (!P[id]) return;
      if (G.sel === id) { abrir(id); return; }   // segundo clic en el mismo nodo → ficha
      G.sel = id;
      g.querySelectorAll(".gnodo").forEach(function (x) { x.classList.toggle("sel", x === ng); });
      mostrarPanel(panel, id);
    });
    svg.addEventListener("dblclick", function (ev) {
      var ng = ev.target.closest(".gnodo"); if (ng) abrir(ng.getAttribute("data-gid"));
    });
    svg.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" && ev.key !== " ") return;
      var foco = document.activeElement;
      if (foco && foco.getAttribute && foco.getAttribute("data-toggle")) return;
      var ng = ev.target.closest(".gnodo"); if (!ng) return;
      ev.preventDefault();
      abrir(ng.getAttribute("data-gid"));
    });
    // controles
    document.querySelectorAll("[data-gvista]").forEach(function (b) {
      b.classList.toggle("act", b.getAttribute("data-gvista") === G.vista);
      b.onclick = function () { G.vista = b.getAttribute("data-gvista"); G.colapsados.clear(); montar(); };
    });
    var sp = document.getElementById("g-prof");
    if (sp) { sp.value = String(G.prof); sp.onchange = function () { G.prof = parseInt(sp.value, 10) || 4; montar(); }; }
    var sr = document.getElementById("g-refutados");
    if (sr) { sr.checked = G.refutados; sr.onchange = function () { G.refutados = sr.checked; montar(); }; }
    var fit = document.getElementById("g-fit");
    if (fit) fit.onclick = function () { if (G.fit) G.fit(true); };
    var centro = document.getElementById("g-centro");
    if (centro) centro.onclick = function () { enfocarGrafo(actual); };
  }

  function mostrarPanel(panel, id) {
    if (!panel) return;
    var per = P[id]; if (!per) { panel.innerHTML = ""; return; }
    var evs = (per.eventos || []).map(function (e) {
      return "<li>" + esc((e.fecha || "s. f.") + " · " + (e.etiqueta || e.tipo) + (e.lugar ? " · " + e.lugar : "")) + "</li>";
    }).join("");
    panel.innerHTML = "<h3>" + esc(per.nombre) + "</h3>" +
      "<p class='sub'>" + esc(per.id) + (per.privada ? " · RESN privacy" : "") + "</p>" +
      "<dl class='kv'><dt>Nacimiento</dt><dd>" + esc(per.nac || "—") + (per.lugar_nac ? " · " + esc(per.lugar_nac) : "") + "</dd>" +
      "<dt>Defunción</dt><dd>" + esc(per.defun || "—") + (per.lugar_defun ? " · " + esc(per.lugar_defun) : "") + "</dd>" +
      "<dt>Fuentes</dt><dd>" + esc((per.fuentes || []).join(", ") || "—") + "</dd></dl>" +
      (evs ? "<h4>Hechos</h4><ul class='limpia sub'>" + evs + "</ul>" : "") +
      "<p><button class='lnk' data-id='" + esc(id) + "' id='g-verficha'>Ver ficha completa</button> · " +
      "<button class='lnk' id='g-centro'>Centrar aquí</button></p>";
    var bc = document.getElementById("g-centro");
    if (bc) bc.onclick = function () { enfocarGrafo(id); };
    var bf = document.getElementById("g-verficha");
    if (bf) bf.onclick = function () { abrir(id); };
  }

  function enfocarGrafo(id) {
    if (!P[id]) return;
    actual = id; G.sel = null; G.colapsados.clear();
    if (typeof ponerHash === "function") ponerHash();
    if (typeof pintar === "function") pintar(); else montar();
  }

  global.grafoMontar = montar;
  global.grafoEnfocar = enfocarGrafo;
  if (typeof vista !== "undefined" && vista === "arbol") montar();
})(typeof window !== "undefined" ? window : globalThis);
