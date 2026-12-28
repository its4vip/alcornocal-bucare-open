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

  // --- layout abanico radial: semicírculo superior, foco en el centro ---
  // PROF generaciones de ascendientes (1..6). Devuelve {sectores, vacios, cx, cy, radio, R0, T,
  // ancho, alto, prof}. Los vínculos REFUTED no entran en el abanico.
  function layoutAbanico(P, F, raiz, prof, opts) {
    var R0 = 46, T = 76, PAD = 16;
    var profMax = Math.max(1, Math.min(prof, 6));
    var sectores = [], vacios = [];
    if (!P[raiz]) return { sectores: [], vacios: [], cx: R0 + PAD, cy: R0 + PAD, radio: R0,
                           R0: R0, T: T, ancho: 2 * R0 + 2 * PAD, alto: 2 * R0 + 2 * PAD, prof: 0 };
    function activa(pid) {
      return (P[pid].famc || []).filter(function (x) { return x.conf !== "REFUTED"; })[0] || null;
    }
    function paso(pid, gen, i, conf) {
      var n = Math.pow(2, gen);
      var a0 = Math.PI * (1 - i / n), a1 = Math.PI * (1 - (i + 1) / n);
      var r0 = R0 + (gen - 1) * T, r1 = r0 + T;
      var mid = (a0 + a1) / 2, rMid = (r0 + r1) / 2;
      if (!pid || !P[pid]) { vacios.push({ gen: gen, i: i, a0: a0, a1: a1, r0: r0, r1: r1 }); return; }
      sectores.push({ id: pid, gen: gen, i: i, a0: a0, a1: a1, r0: r0, r1: r1, conf: conf,
                      mid: mid, rMid: rMid, anchoArco: (a0 - a1) * rMid,
                      rama: gen >= 2 ? Math.floor(i / (n / 4)) : i });
      if (gen >= profMax) return;
      var e = activa(pid);
      var f = e ? F[e.fam] : null;
      if (!f || (!f.marido && !f.mujer)) return;
      paso(f.marido || "", gen + 1, i * 2, e.conf);
      paso(f.mujer || "", gen + 1, i * 2 + 1, e.conf);
    }
    var e0 = activa(raiz);
    var f0 = e0 ? F[e0.fam] : null;
    var profReal = 0;
    if (f0 && (f0.marido || f0.mujer)) {
      paso(f0.marido || "", 1, 0, e0.conf);
      paso(f0.mujer || "", 1, 1, e0.conf);
      sectores.concat(vacios).forEach(function (s) { if (s.gen > profReal) profReal = s.gen; });
    }
    var radio = R0 + profReal * T;
    var ancho = 2 * radio + 2 * PAD, alto = radio + R0 + 2 * PAD;
    var cx = radio + PAD, cy = radio + PAD;
    return { sectores: sectores, vacios: vacios, cx: cx, cy: cy, radio: radio, R0: R0, T: T,
             ancho: ancho, alto: alto, prof: profReal };
  }

  var P_ = {}, F_ = {}, OPT_ = {};
  var API = { layoutPedigri: layoutPedigri, layoutDescendencia: layoutDescendencia,
              layoutHourglass: layoutHourglass, layoutAbanico: layoutAbanico, W: W, H: H };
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
    if (G.vista === "abanico") { montarAbanico(wrap); return; }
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
      var k = Math.min(1.6, (vw - 8) / datos.ancho, (vh - 8) / datos.alto);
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
    enlazarControles();
  }

  function enlazarControles() {
    document.querySelectorAll("[data-gvista]").forEach(function (b) {
      b.classList.toggle("act", b.getAttribute("data-gvista") === G.vista);
      b.onclick = function () { G.vista = b.getAttribute("data-gvista"); G.colapsados.clear(); montar(); };
    });
    var sp = document.getElementById("g-prof");
    if (sp) {
      sp.value = String(G.prof);
      sp.onchange = function () { G.prof = parseInt(sp.value, 10) || 4; montar(); };
    }
    var sr = document.getElementById("g-refutados");
    if (sr) {
      sr.checked = G.refutados;
      sr.disabled = G.vista === "abanico";
      sr.onchange = function () { G.refutados = sr.checked; montar(); };
    }
    var fit = document.getElementById("g-fit");
    if (fit) fit.onclick = function () { if (G.fit) G.fit(true); };
    var ex = document.getElementById("g-exportar");
    if (ex) ex.onclick = exportarSVG;
    var imp = document.getElementById("g-imprimir");
    if (imp) imp.onclick = function () { window.print(); };
    var centro = document.getElementById("g-centro");
    if (centro) centro.onclick = function () { enfocarGrafo(actual); };
  }

  // --- abanico radial (issue #17) ---
  var PALETA = ["#004C97", "#1f7a3d", "#a8620a", "#7a3e9d"];

  function pathSector(cx, cy, a0, a1, r0, r1) {
    function p(r, a) { return (cx + r * Math.cos(a)).toFixed(1) + " " + (cy - r * Math.sin(a)).toFixed(1); }
    return "M " + p(r1, a0) + " A " + r1 + " " + r1 + " 0 0 1 " + p(r1, a1) + " L " + p(r0, a1) +
           " A " + r0 + " " + r0 + " 0 0 0 " + p(r0, a0) + " Z";
  }

  function truncarA(texto, anchoPx, fs) {
    var max = Math.max(3, Math.floor(anchoPx / (fs * 0.56)));
    return texto.length > max ? texto.slice(0, max - 1) + "…" : texto;
  }

  function montarAbanico(wrap) {
    var svgNS = "http://www.w3.org/2000/svg";
    var datos = SitioGrafoLayout.layoutAbanico(P, F, actual, Math.max(G.prof, 3), {});
    var panel = document.getElementById("grafo-panel");
    var lista = document.getElementById("grafo-lista");
    wrap.innerHTML = "";
    var svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("id", "grafo-svg");
    svg.setAttribute("class", "grafo-svg");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Abanico de " + etiqueta(actual) + " — " + datos.prof + " generaciones");
    svg.setAttribute("tabindex", "0");
    var g = document.createElementNS(svgNS, "g");
    g.setAttribute("id", "grafo-g");
    svg.appendChild(g);
    wrap.appendChild(svg);

    // sectores vacíos primero (fondo)
    datos.vacios.forEach(function (s) {
      var p = document.createElementNS(svgNS, "path");
      p.setAttribute("d", pathSector(datos.cx, datos.cy, s.a0, s.a1, s.r0, s.r1));
      p.setAttribute("class", "gsector gvacio");
      g.appendChild(p);
    });
    // sectores con persona
    datos.sectores.forEach(function (s) {
      var per = P[s.id]; if (!per) return;
      var op = Math.min(0.9, 0.34 + 0.11 * s.gen);
      var p = document.createElementNS(svgNS, "path");
      p.setAttribute("d", pathSector(datos.cx, datos.cy, s.a0, s.a1, s.r0, s.r1));
      p.setAttribute("class", "gsector c-" + (s.conf || "SIN_CONF"));
      p.setAttribute("fill", PALETA[s.rama % PALETA.length]);
      p.setAttribute("fill-opacity", op.toFixed(2));
      p.setAttribute("data-gid", s.id);
      p.setAttribute("tabindex", "0");
      p.setAttribute("role", "button");
      p.setAttribute("aria-label", per.nombre + (anios(per) ? ", " + anios(per) : "") + ", " + (s.conf || "") + ". Enter abre la ficha");
      var tit = document.createElementNS(svgNS, "title");
      tit.textContent = per.nombre + (anios(per) ? " · " + anios(per) : "") + " · " + (s.conf || "");
      p.appendChild(tit);
      g.appendChild(p);
      var fs = s.gen <= 1 ? 12.5 : s.gen === 2 ? 11.5 : s.gen === 3 ? 10.5 : s.gen === 4 ? 9.5 : 8.5;
      var mx = datos.cx + s.rMid * Math.cos(s.mid), my = datos.cy - s.rMid * Math.sin(s.mid);
      var rot = 90 - s.mid * 180 / Math.PI;
      var t = document.createElementNS(svgNS, "text");
      t.setAttribute("class", "gsec-nombre");
      t.setAttribute("x", mx.toFixed(1)); t.setAttribute("y", my.toFixed(1));
      t.setAttribute("font-size", fs);
      t.setAttribute("text-anchor", "middle");
      t.setAttribute("transform", "rotate(" + rot.toFixed(1) + " " + mx.toFixed(1) + " " + my.toFixed(1) + ")");
      t.textContent = truncarA(per.nombre, s.anchoArco - 6, fs);
      g.appendChild(t);
      if (s.gen <= 2 && anios(per) && s.anchoArco > fs * 4.2) {
        var t2 = document.createElementNS(svgNS, "text");
        t2.setAttribute("class", "gsec-sub");
        t2.setAttribute("x", mx.toFixed(1)); t2.setAttribute("y", (my + fs).toFixed(1));
        t2.setAttribute("font-size", fs - 2);
        t2.setAttribute("text-anchor", "middle");
        t2.setAttribute("transform", "rotate(" + rot.toFixed(1) + " " + mx.toFixed(1) + " " + my.toFixed(1) + ")");
        t2.textContent = anios(per);
        g.appendChild(t2);
      }
    });

    // foco en el centro
    var fr = document.createElementNS(svgNS, "circle");
    fr.setAttribute("cx", datos.cx); fr.setAttribute("cy", datos.cy); fr.setAttribute("r", datos.R0 - 4);
    fr.setAttribute("class", "gfoco");
    fr.setAttribute("data-gid", actual);
    fr.setAttribute("tabindex", "0");
    fr.setAttribute("role", "button");
    fr.setAttribute("aria-label", etiqueta(actual) + ", foco del abanico. Enter abre la ficha");
    g.appendChild(fr);
    var fper = P[actual];
    if (fper) {
      var nombreLargo = fper.nombre.split(" ");
      var l1 = nombreLargo[0] || fper.nombre;
      var l2 = nombreLargo.slice(1).join(" ");
      var ft = document.createElementNS(svgNS, "text");
      ft.setAttribute("class", "gsec-nombre");
      ft.setAttribute("x", datos.cx); ft.setAttribute("y", datos.cy + (l2 ? -2 : 4));
      ft.setAttribute("font-size", 12); ft.setAttribute("text-anchor", "middle");
      ft.textContent = truncarA(l1, (datos.R0 - 8) * 1.7, 12);
      g.appendChild(ft);
      if (l2) {
        var ft2 = document.createElementNS(svgNS, "text");
        ft2.setAttribute("class", "gsec-sub");
        ft2.setAttribute("x", datos.cx); ft2.setAttribute("y", datos.cy + 12);
        ft2.setAttribute("font-size", 9.5); ft2.setAttribute("text-anchor", "middle");
        ft2.textContent = truncarA(l2, (datos.R0 - 8) * 1.8, 9.5);
        g.appendChild(ft2);
      }
    }

    // zoom
    var reducido = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    var vw = Math.max(320, wrap.clientWidth || 900);
    var vh = Math.max(300, Math.min(620, datos.alto + 20));
    svg.setAttribute("width", vw); svg.setAttribute("height", vh);
    var zoom = d3.zoom().scaleExtent([0.25, 2.5]).on("zoom", function (ev) {
      g.setAttribute("transform", ev.transform.toString());
    });
    var sel = d3.select(svg);
    sel.call(zoom);
    function ajustar(anim) {
      var k = Math.min(1.6, (vw - 8) / datos.ancho, (vh - 8) / datos.alto);
      var tr = d3.zoomIdentity.translate((vw - datos.ancho * k) / 2, (vh - datos.alto * k) / 2).scale(k);
      if (anim && !reducido && sel.transition) sel.transition().duration(220).call(zoom.transform, tr);
      else sel.call(zoom.transform, tr);
      G.fit = ajustar;
    }
    ajustar(false);

    if (G.sel && P[G.sel]) g.querySelectorAll(".gsector").forEach(function (n) {
      if (n.getAttribute("data-gid") === G.sel) n.classList.add("sel");
    });
    mostrarPanel(panel, G.sel && P[G.sel] ? G.sel : actual);

    if (lista) {
      var porGen = {};
      datos.sectores.forEach(function (s) { (porGen[s.gen] = porGen[s.gen] || []).push(s); });
      var html = "";
      Object.keys(porGen).map(Number).sort(function (a, b) { return a - b; }).forEach(function (gn) {
        html += "<h4>Generación " + gn + (gn === 1 ? " (padres)" : "") + "</h4><ul class='limpia'>";
        porGen[gn].forEach(function (s) {
          var per = P[s.id]; if (!per) return;
          html += "<li>" + lnk(s.id) + " <span class='sub'>" + esc(anios(per) || "") + " · " + esc(s.conf || "") + "</span></li>";
        });
        html += "</ul>";
      });
      var vac = datos.vacios.length ? "<p class='sub'>" + datos.vacios.length + " casilla(s) vacía(s) de antepasado desconocido.</p>" : "";
      lista.innerHTML = html ? html + vac : "<p class='vacio'>Sin ascendientes en el abanico.</p>" + vac;
    }

    svg.addEventListener("click", function (ev) {
      var n = ev.target.closest("[data-gid]"); if (!n) return;
      var id = n.getAttribute("data-gid"); if (!P[id]) return;
      if (G.sel === id) { abrir(id); return; }
      G.sel = id;
      g.querySelectorAll("[data-gid]").forEach(function (x) { x.classList.toggle("sel", x.getAttribute("data-gid") === id); });
      mostrarPanel(panel, id);
    });
    svg.addEventListener("dblclick", function (ev) {
      var n = ev.target.closest("[data-gid]"); if (n) abrir(n.getAttribute("data-gid"));
    });
    svg.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter" && ev.key !== " ") return;
      var n = ev.target.closest("[data-gid]"); if (!n) return;
      ev.preventDefault(); abrir(n.getAttribute("data-gid"));
    });
    enlazarControles();
  }

  var GRAFO_CSS = ".gnodo rect{fill:var(--panel);stroke:var(--line);stroke-width:1.2}" +
    ".gnodo.foco rect{stroke:var(--accent);stroke-width:2}.gnodo.pareja rect{stroke-dasharray:4 3}" +
    ".gnodo.sel rect{stroke:var(--warn);stroke-width:2.2}" +
    ".gnombre{font-size:12.5px;font-weight:600;fill:var(--ink);font-family:sans-serif}" +
    ".gsub{font-size:11px;fill:var(--muted);font-family:sans-serif}" +
    ".glink{fill:none;stroke:#8a8880;stroke-width:1.7}.glink.c-PROVEN{stroke:var(--ok)}" +
    ".glink.c-PROBABLE{stroke:#2a6f97;stroke-dasharray:9 5}.glink.c-PROVISIONAL{stroke:var(--warn);stroke-dasharray:2 5}" +
    ".glink.c-REFUTED{stroke:var(--bad);stroke-dasharray:5 4}.glink.c-DISPUTED{stroke:#8e3b8e;stroke-dasharray:10 4 2 4}" +
    ".glink.c-SIN_CONF{stroke:var(--bad);stroke-dasharray:2 4}" +
    ".grefut{fill:var(--bad);font-size:14px;font-weight:700;text-anchor:middle}" +
    ".gtoggle circle{fill:var(--panel);stroke:var(--line)}.gtoggle text{font-size:13px;fill:var(--muted);font-weight:700}" +
    ".gsector{stroke:var(--panel);stroke-width:1.5;cursor:pointer}" +
    ".gsector.c-PROVEN{stroke:var(--ok);stroke-width:1.8}.gsector.c-PROBABLE{stroke:#2a6f97;stroke-dasharray:5 3}" +
    ".gsector.c-PROVISIONAL{stroke:var(--warn);stroke-dasharray:2 3}.gsector.c-REFUTED{stroke:var(--bad);stroke-dasharray:4 3}" +
    ".gsector.c-DISPUTED{stroke:#8e3b8e;stroke-dasharray:10 4 2 4}" +
    ".gsector.sel{stroke:var(--warn);stroke-width:3}.gvacio{fill:#999;fill-opacity:.16;stroke:var(--line);stroke-dasharray:3 3}" +
    ".gsec-nombre{fill:var(--ink);font-family:sans-serif;font-weight:600}.gsec-sub{fill:var(--muted);font-family:sans-serif}" +
    ".gfoco{fill:var(--accent);fill-opacity:.14;stroke:var(--accent);stroke-width:2.4;cursor:pointer}";

  function exportarSVG() {
    var svg = document.getElementById("grafo-svg"); if (!svg) return;
    var clon = svg.cloneNode(true);
    clon.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    var cs = getComputedStyle(document.documentElement);
    function varDe(n) { return (cs.getPropertyValue(n) || "").trim() || "#333"; }
    var resueltas = {};
    ["--panel", "--ink", "--muted", "--line", "--accent", "--ok", "--warn", "--bad"].forEach(function (n) { resueltas[n] = varDe(n); });
    var css = GRAFO_CSS.replace(/var\((--[a-z-]+)\)/g, function (_m, n) { return resueltas[n] || "#333"; });
    var st = document.createElementNS("http://www.w3.org/2000/svg", "style");
    st.textContent = css;
    clon.insertBefore(st, clon.firstChild);
    var txt = new XMLSerializer().serializeToString(clon);
    var blob = new Blob([txt], { type: "image/svg+xml;charset=utf-8" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "arbol-" + String(actual).replace(/@/g, "") + "-" + G.vista + ".svg";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 800);
  }

  function mostrarPanel(panel, id) {
    if (!panel) return;
    var per = P[id]; if (!per) { panel.innerHTML = ""; return; }
    var evs = (per.eventos || []).map(function (e) {
      return "<li>" + esc((e.fecha || "s. f.") + " · " + (e.etiqueta || e.tipo) + (e.lugar ? " · " + e.lugar : "")) + "</li>";
    }).join("");
    panel.innerHTML = "<h3>" + esc(per.nombre) + "</h3>" +
      "<p class='sub'><span class='cid'>" + esc(per.id) + "</span>" + (per.privada ? " · RESN privacy" : "") + "</p>" +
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

  global.grafoAbrir = function (id, vz) {
    if (!P[id]) return;
    if (vz) G.vista = vz;
    if (typeof vista !== "undefined") vista = "arbol";
    actual = id; G.sel = null; G.colapsados.clear();
    if (typeof ponerHash === "function") ponerHash();
    if (typeof pintar === "function") pintar();
    window.scrollTo(0, 0);
  };
  global.grafoMontar = montar;
  global.grafoEnfocar = enfocarGrafo;
  if (typeof vista !== "undefined" && vista === "arbol") montar();
})(typeof window !== "undefined" ? window : globalThis);
