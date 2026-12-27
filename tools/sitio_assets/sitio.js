const P = D.personas, F = D.familias, S = D.fuentes;
const VISTAS = [["familia","Familia"],["arbol","Árbol"],["tiempo","Tiempo"],["lugares","Lugares"],
                ["registros","Registros"],["grupos","Grupos"],["busqueda","Búsqueda"],
                ["pistas","Pistas"],["preguntas","Preguntas"]];
let vista = "familia";
let actual = (D.meta.raiz && P[D.meta.raiz]) ? D.meta.raiz : Object.keys(P)[0] || "";
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"}[c]));
const nom = id => (P[id] ? P[id].nombre : id);
const anios = p => [p.nac, p.defun].filter(Boolean).join(" – ");
const norm = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const chip = c => `<span class="chip c-${esc(c)}">${esc(c)}</span>`;
const lnk = id => P[id] ? `<button class="lnk" data-id="${esc(id)}">${esc(nom(id))}</button>` : esc(id);
const fuentesDe = p => {
  const ids = [...(p.fuentes || [])];
  (p.famc || []).forEach(e => (e.fuentes || []).forEach(s => { if (!ids.includes(s)) ids.push(s); }));
  return ids;
};
let silencioHash = false;
function ponerHash(){
  const conId = vista === "familia" || vista === "arbol";
  const h = "#/" + vista + (conId && actual ? "/" + actual : "");
  if (location.hash !== h){ silencioHash = true; location.hash = h; }
}
function ir(v){ vista = v; ponerHash(); pintar(); $("contenido").focus(); }
function abrir(id){ if (!P[id]) return; actual = id; vista = "familia"; ponerHash(); pintar(); window.scrollTo(0, 0); }
function leerHash(){
  const partes = decodeURIComponent((location.hash || "").replace(/^#\/?/, "")).split("/");
  if (VISTAS.some(x => x[0] === partes[0])) vista = partes[0];
  if (partes[1] && P[partes[1]]) actual = partes[1];
}
window.addEventListener("hashchange", () => {
  if (silencioHash){ silencioHash = false; return; }
  leerHash(); pintar();
});

function ficha(id){
  const p = P[id]; if (!p) return "<p class='vacio'>Sin persona seleccionada.</p>";
  const activos = (p.famc || []).filter(e => e.conf !== "REFUTED");
  const refutados = (p.famc || []).filter(e => e.conf === "REFUTED");
  let h = `<div class="card"><h2>${esc(p.nombre)} <span class="sub">${esc(p.id)}${p.privada ? " · RESN privacy" : ""}</span></h2>`;
  h += `<dl class="kv">
    <dt>Sexo</dt><dd>${esc(p.sexo || "—")}</dd>
    <dt>Nacimiento</dt><dd>${esc(p.nac || "—")}${p.lugar_nac ? " · " + esc(p.lugar_nac) : ""}</dd>
    <dt>Defunción</dt><dd>${esc(p.defun || "—")}${p.lugar_defun ? " · " + esc(p.lugar_defun) : ""}</dd></dl>`;
  if (p.nota) h += `<p>${esc(p.nota)}</p>`;
  h += "</div>";
  const cron = [];
  if (p.nac) cron.push({fecha: p.nac, etiqueta: "Nacimiento", lugar: p.lugar_nac || "", fuentes: []});
  (p.eventos || []).forEach(ev => cron.push({fecha: ev.fecha, etiqueta: ev.etiqueta || ev.tipo, lugar: ev.lugar || "", fuentes: ev.fuentes || []}));
  (p.fams || []).forEach(fid => { const f = F[fid]; if (f && f.matrimonio) cron.push({fecha: f.matrimonio, etiqueta: "Matrimonio", lugar: f.lugar_matrimonio || "", fuentes: []}); });
  if (p.defun) cron.push({fecha: p.defun, etiqueta: "Defunción", lugar: p.lugar_defun || "", fuentes: []});
  cron.sort((a, b) => (anioDe(a.fecha) || 9999) - (anioDe(b.fecha) || 9999));
  h += `<div class="card"><h3>Cronología</h3>`;
  if (!cron.length) h += "<p class='vacio'>Sin hechos fechados.</p>";
  else {
    h += `<table class="t"><thead><tr><th>Fecha</th><th>Hecho</th><th>Lugar</th><th>Fuentes</th></tr></thead><tbody>`;
    cron.forEach(c => { h += `<tr><td>${esc(c.fecha || "—")}</td><td>${esc(c.etiqueta)}</td><td>${esc(c.lugar || "—")}</td><td>${(c.fuentes || []).map(esc).join(", ") || "—"}</td></tr>`; });
    h += "</tbody></table>";
  }
  h += "</div>";
  h += `<div class="card"><h3>Padres</h3>`;
  if (activos.length){
    h += "<ul class='limpia'>";
    activos.forEach(e => {
      const f = F[e.fam]; if (!f) return;
      [["Padre", f.marido], ["Madre", f.mujer]].forEach(([rol, x]) => {
        if (x && P[x]) h += `<li>${rol}: ${lnk(x)} ${chip(e.conf)} <span class="sub">${(e.fuentes||[]).map(esc).join(", ") || "sin fuente"}${e.nota ? " · " + esc(e.nota) : ""}</span></li>`;
      });
    });
    h += "</ul>";
  } else { h += "<p class='vacio'>Sin padres activos en el árbol.</p>"; }
  if (refutados.length){
    h += "<h3>Vínculos refutados</h3><ul class='limpia'>";
    refutados.forEach(e => {
      const f = F[e.fam] || {};
      const quien = [f.marido, f.mujer].filter(x => x && P[x]).map(lnk).join(" y ") || e.fam;
      h += `<li>${quien} ${chip(e.conf)} <span class="sub">${esc(e.nota || "")} · ${(e.fuentes||[]).map(esc).join(", ")}</span></li>`;
    });
    h += "</ul>";
  }
  h += "</div>";
  h += `<div class="card"><h3>Cónyuge e hijos</h3>`;
  if ((p.fams || []).length){
    (p.fams || []).forEach(fid => {
      const f = F[fid]; if (!f) return;
      const otro = f.marido === id ? f.mujer : f.marido;
      const hayDatos = !!(f.matrimonio || (f.hijos || []).length);
      h += `<p>${otro && P[otro] ? "Cónyuge: " + lnk(otro) : (hayDatos ? "Cónyuge no visible en esta edición" : "Sin cónyuge en el árbol")}` +
           `${f.matrimonio ? " · matrimonio " + esc(f.matrimonio) : ""}${f.lugar_matrimonio ? " · " + esc(f.lugar_matrimonio) : ""}</p>`;
      if ((f.hijos || []).length){
        h += "<ul class='limpia'>";
        f.hijos.forEach(c => {
          const hc = P[c]; if (!hc) return;
          const e = (hc.famc || []).find(x => x.fam === fid);
          h += `<li>${lnk(c)} <span class="sub">${anios(hc) ? esc(anios(hc)) : ""}</span> ${e ? chip(e.conf) : ""} <span class="sub">${e ? (e.fuentes||[]).map(esc).join(", ") || "sin fuente" : ""}</span></li>`;
        });
        h += "</ul>";
      }
    });
  } else h += "<p class='vacio'>Sin matrimonios registrados.</p>";
  h += "</div>";
  const fs = fuentesDe(p);
  h += `<div class="card"><h3>Fuentes citadas</h3>`;
  if (!fs.length) h += "<p class='vacio'>Sin fuentes citadas.</p>";
  fs.forEach(sid => {
    const s = S[sid]; if (!s) return;
    h += `<p><strong>${esc(sid)} · ${esc(s.titulo)}</strong> <span class="sub">${esc(s.tipo)}${s.archivo ? " · " + esc(s.archivo) : ""}${s.consultado ? " · consultado " + esc(s.consultado) : ""}</span></p>`;
    if (s.cita) h += `<blockquote>${esc(s.cita)}</blockquote>`;
  });
  h += "</div>";
  return h;
}

function vFamilia(){
  const ids = Object.keys(P).sort((a, b) => norm(nom(a)).localeCompare(norm(nom(b))));
  let h = `<div class="cols"><div class="lado"><input id="filtro" placeholder="filtrar por nombre…" aria-label="Filtrar personas">`;
  ids.forEach(id => {
    h += `<button class="persona" data-id="${esc(id)}" aria-current="${id === actual}"><span>${esc(nom(id))}</span><small>${esc(anios(P[id]))}</small></button>`;
  });
  h += `</div><div id="ficha">${ficha(actual)}</div></div>`;
  return h;
}

function ancestros(id, prof){
  const out = [];
  let nivel = [{id, conf: ""}];
  out.push(nivel);
  for (let g = 1; g <= prof; g++){
    const sig = [];
    nivel.forEach(n => {
      const p = P[n.id]; if (!p) return;
      const e = (p.famc || []).find(x => x.conf !== "REFUTED");
      const f = e ? F[e.fam] : null;
      [f && f.marido, f && f.mujer].forEach((x, i) => {
        sig.push(x && P[x] ? {id: x, conf: e.conf} : {id: "", conf: ""});
      });
    });
    out.push(sig);
    nivel = sig;
    if (!sig.some(n => n.id)) break;
  }
  return out;
}

function vArbol(){
  const p = P[actual]; if (!p) return "<p class='vacio'>Sin persona.</p>";
  return `<h2>Árbol de ${esc(p.nombre)} <button class="lnk" id="volver-ficha">Ver ficha</button></h2>
    <div class="gcontroles" role="toolbar" aria-label="Controles del árbol">
      <div class="gseg" id="g-vistas" role="group" aria-label="Vista del grafo">
        <button type="button" data-gvista="pedigri">Pedigrí</button>
        <button type="button" data-gvista="descendencia">Descendencia</button>
        <button type="button" data-gvista="hourglass">Reloj de arena</button>
        <button type="button" data-gvista="abanico">Abanico</button>
      </div>
      <label class="sub">Generaciones <select id="g-prof" aria-label="Generaciones"><option>2</option><option>3</option><option>4</option><option>5</option><option>6</option></select></label>
      <label class="sub"><input type="checkbox" id="g-refutados" aria-label="Mostrar vínculos refutados"> mostrar refutados</label>
      <button type="button" class="icono" id="g-fit" title="Ajustar a la pantalla">Ajustar</button>
      <button type="button" class="icono" id="g-exportar" title="Descargar el grafo como SVG vectorial">Descargar SVG</button>
      <button type="button" class="icono" id="g-imprimir" title="Imprimir o guardar como PDF">Imprimir / PDF</button>
    </div>
    <p class="sub gleyenda"><span class="gl c-PROVEN">— PROVEN</span> <span class="gl c-PROBABLE">– – PROBABLE</span> <span class="gl c-PROVISIONAL">··· PROVISIONAL</span> <span class="gl c-REFUTED">- - × REFUTED</span> · clic: panel · doble clic o Enter: ficha · rueda/arrastre: zoom · «Abanico»: radial de ascendientes</p>
    <div class="grafo-layout">
      <div class="grafo-wrap" id="grafo-wrap"></div>
      <aside class="gpanel card" id="grafo-panel" aria-live="polite"></aside>
    </div>
    <details class="card g-lista"><summary>Lista en texto (accesible)</summary><div id="grafo-lista"></div></details>`;
}

function vTiempo(){
  const filas = [];
  Object.keys(P).forEach(id => {
    const p = P[id];
    if (p.nac) filas.push({id, anio: anioDe(p.nac), fecha: p.nac, etiqueta: "Nacimiento", lugar: p.lugar_nac || ""});
    (p.eventos || []).forEach(ev => filas.push({id, anio: anioDe(ev.fecha), fecha: ev.fecha, etiqueta: ev.etiqueta || ev.tipo, lugar: ev.lugar || ""}));
    if (p.defun) filas.push({id, anio: anioDe(p.defun), fecha: p.defun, etiqueta: "Defunción", lugar: p.lugar_defun || ""});
  });
  const por = {};
  filas.forEach(f => { const k = f.anio ? f.anio : "sin fecha"; (por[k] = por[k] || []).push(f); });
  const claves = Object.keys(por).sort((a, b) => a === "sin fecha" ? 1 : b === "sin fecha" ? -1 : a - b);
  let max = 1; claves.forEach(k => { if (k !== "sin fecha") max = Math.max(max, por[k].length); });
  let h = `<h2>Tiempo: hechos por año</h2><table class="t"><thead><tr><th>Año</th><th>Hechos</th></tr></thead><tbody>`;
  claves.forEach(k => {
    const cuantos = por[k].length;
    const items = por[k].map(f => `${lnk(f.id)} <span class="sub">${esc(f.etiqueta)}${f.lugar ? " · " + esc(f.lugar) : ""}${k === "sin fecha" && f.fecha ? " · " + esc(f.fecha) : ""}</span>`).join(" · ");
    h += `<tr><td>${esc(k)}</td><td>` + (k === "sin fecha" ? "" : `<div class="barra" style="width:${Math.max(4, Math.round(100 * cuantos / max))}%;max-width:180px"></div>`) +
         `<div>${items}</div></td></tr>`;
  });
  h += "</tbody></table>";
  return h;
}
function anioDe(f){ const m = /(\d{4})/.exec(f || ""); return m ? +m[1] : 0; }

function vLugares(){
  if (!D.lugares.length) return "<h2>Lugares</h2><p class='vacio'>Sin lugares (PLAC) en el árbol.</p>";
  let h = `<h2>Lugares</h2><table class="t"><thead><tr><th>Lugar</th><th>Nacimientos</th><th>Defunciones</th><th>Matrimonios</th><th>Otros hechos</th></tr></thead><tbody>`;
  D.lugares.forEach(l => {
    const b = ids => ids.map(id => id.startsWith("@F") ? (() => { const f = F[id]; return f ? `${f.marido && P[f.marido] ? esc(nom(f.marido)) : "?"} &amp; ${f.mujer && P[f.mujer] ? esc(nom(f.mujer)) : "?"} <span class="sub">${esc(f.matrimonio || "")}</span>` : esc(id); })() : `${lnk(id)} <span class="sub">${esc(anios(P[id]))}</span>`).join("<br>");
    const otros = (l.otros || []).map(o => o.id.startsWith("@F") ? `Familia ${esc(o.id)} <span class="sub">${esc(o.etiqueta)} ${esc(o.fecha || "")}</span>` : `${lnk(o.id)} <span class="sub">${esc(o.etiqueta)} ${esc(o.fecha || "")}</span>`).join("<br>");
    h += `<tr><td><strong>${esc(l.lugar)}</strong></td><td>${b(l.nac) || "—"}</td><td>${b(l.def) || "—"}</td><td>${b(l.matr) || "—"}</td><td>${otros || "—"}</td></tr>`;
  });
  return h + "</tbody></table>";
}

function vRegistros(){
  const ids = Object.keys(S);
  let h = `<h2>Registros: fuentes${D.meta.modo === "privado" ? " y transcripciones" : ""}</h2>`;
  if (!ids.length) return h + "<p class='vacio'>Sin fuentes.</p>";
  ids.forEach(sid => {
    const s = S[sid];
    h += `<div class="card"><h3>${esc(sid)} · ${esc(s.titulo)}</h3><p class="sub">${esc(s.tipo)}${s.archivo ? " · " + esc(s.archivo) : ""}${s.paginas ? " · págs. " + esc(s.paginas) : ""}${s.consultado ? " · consultado " + esc(s.consultado) : ""}</p>`;
    if (s.url) h += `<p class="sub">URL: ${esc(s.url)}</p>`;
    if (s.cita) h += `<blockquote>${esc(s.cita)}</blockquote>`;
    if (s.nota) h += `<p class="sub">${esc(s.nota)}</p>`;
    if (s.texto) h += `<pre class="trans">${esc(s.texto)}</pre>`;
    else if (s.transcripcion) h += `<p class="sub">Transcripción en ${esc(s.transcripcion)} (solo en modo privado).</p>`;
    h += "</div>";
  });
  return h;
}

function vGrupos(){
  let h = `<h2>Grupos</h2>`;
  if (!D.grupos.length) return h + "<p class='vacio'>Sin grupos definidos (data/grupos.json).</p>";
  D.grupos.forEach(g => {
    h += `<div class="card"><h3>${esc(g.nombre)}</h3><p class="sub">${esc(g.criterio)}</p><p>`;
    const ids = g.miembros.length ? g.miembros : Object.keys(P).sort((a,b)=>norm(nom(a)).localeCompare(norm(nom(b))));
    h += ids.map(id => P[id] ? lnk(id) : "").filter(Boolean).join(" · ") + "</p></div>";
  });
  return h;
}

function vBusqueda(){
  let h = `<h2>Búsqueda por nombre</h2><div class="card"><input id="q" placeholder="nombre, apellido o variante (sin tildes)…" aria-label="Buscar por nombre" style="width:100%;font:inherit;font-size:15px;padding:8px 10px;border:1px solid var(--line);border-radius:8px"></div><div id="res"></div>`;
  return h;
}
function buscar(){
  const q = norm(($("q") || {}).value || "").trim();
  const cont = $("res"); if (!cont) return;
  if (!q){ cont.innerHTML = `<p class="vacio">Escribe para filtrar (p. ej. «ibarra», «robledal lozano»).</p>`; return; }
  const pal = q.split(/\s+/);
  const hits = Object.keys(P).filter(id => pal.every(p => norm(nom(id)).includes(p)));
  cont.innerHTML = hits.length ? hits.sort((a,b)=>norm(nom(a)).localeCompare(norm(nom(b)))).map(id =>
    `<div class="res"><button class="lnk" data-id="${esc(id)}">${esc(nom(id))}</button><span class="sub">${esc(id)} · ${esc(anios(P[id]))}</span></div>`).join("")
    : `<p class="vacio">Sin coincidencias.</p>`;
}

function vPistas(){
  let h = `<h2>Pistas y cabos sueltos</h2>`;
  h += `<div class="card"><h3>Personas sin padres en el árbol (${D.pistas.sin_padres.length})</h3><ul class="limpia">`;
  h += D.pistas.sin_padres.map(id => `<li>${lnk(id)} <span class="sub">${esc(anios(P[id]))}</span></li>`).join("") || "<li class='vacio'>Ninguna.</li>";
  h += `</ul></div><div class="card"><h3>Vínculos PROVISIONAL (${D.pistas.provisionales.length})</h3><ul class="limpia">`;
  h += D.pistas.provisionales.map(v => `<li>${lnk(v.persona)} → ${esc(v.fam)} ${chip("PROVISIONAL")} <span class="sub">${esc(v.nota || "")}${(v.fuentes||[]).length ? " · " + v.fuentes.map(esc).join(", ") : ""}</span></li>`).join("") || "<li class='vacio'>Ninguno.</li>";
  return h + "</ul></div>";
}

function vPreguntas(){
  let h = `<h2>Preguntas</h2><div class="card"><h3>Cola de investigación (${D.preguntas.length})</h3>`;
  if (!D.preguntas.length) h += "<p class='vacio'>Sin preguntas en la cola.</p>";
  else {
    h += `<table class="t"><thead><tr><th>Id</th><th>Pregunta</th><th>Estado</th><th>Siguiente paso</th></tr></thead><tbody>`;
    D.preguntas.forEach(q => {
      h += `<tr><td>${esc(q.id || "—")}</td><td>${esc(q.texto)}${q.bloque ? `<div class="sub">${esc(q.bloque)}</div>` : ""}</td><td>${esc(q.estado)}</td><td>${esc(q.siguiente || "—")}</td></tr>`;
    });
    h += "</tbody></table>";
  }
  h += `</div><div class="card"><h3>Cobertura negativa (${D.cobertura.length})</h3>`;
  if (!D.cobertura.length) h += "<p class='vacio'>Sin búsquedas registradas.</p>";
  D.cobertura.forEach(c => {
    h += `<p><strong>${esc(c.id)} — ${esc(c.objetivo)}</strong> <span class="sub">${esc(c.archivo)} · ${esc(c.fecha)} · ${esc(c.estado)}</span></p><p class="sub">Resultado: ${esc(c.resultado)}<br>Control: ${esc(c.control)}</p>`;
  });
  h += `</div><div class="card"><h3>Descartes de homónimos (${D.homonimos.length})</h3>`;
  if (!D.homonimos.length) h += "<p class='vacio'>Sin entradas en data/homonimos.json.</p>";
  D.homonimos.forEach(x => {
    h += `<p><strong>${esc(x.id)} · ${esc(x.nombre)}</strong> <span class="sub">${x.nuestro_id && P[x.nuestro_id] ? lnk(x.nuestro_id) : esc(x.nuestro_id)} · ${esc(x.decision)} · ${esc(x.fecha)}</span></p><p class="sub">${esc(x.evidencia_que_desempata)}</p>`;
  });
  return h + "</div>";
}

const RENDER = {familia: vFamilia, arbol: vArbol, tiempo: vTiempo, lugares: vLugares,
                registros: vRegistros, grupos: vGrupos, busqueda: vBusqueda, pistas: vPistas,
                preguntas: vPreguntas};

function pintar(){
  document.querySelectorAll("#tabs button").forEach(b => b.setAttribute("aria-selected", b.dataset.vista === vista));
  $("contenido").innerHTML = RENDER[vista]();
  if (vista === "familia"){
    const f = $("filtro");
    if (f) f.oninput = () => {
      const q = norm(f.value);
      document.querySelectorAll(".lado .persona").forEach(b => { b.style.display = norm(b.textContent).includes(q) ? "" : "none"; });
    };
  }
  if (vista === "busqueda"){ const q = $("q"); if (q){ q.oninput = buscar; q.focus(); buscar(); } }
  if (vista === "arbol"){
    const v = $("volver-ficha"); if (v) v.onclick = () => abrir(actual);
    if (window.grafoMontar) window.grafoMontar();
  }
}

document.addEventListener("click", ev => {
  const t = ev.target.closest("[data-vista]");
  if (t){ ir(t.dataset.vista); return; }
  const b = ev.target.closest("[data-id]");
  if (b && !b.classList.contains("persona")){ abrir(b.dataset.id); return; }
  if (b && b.classList.contains("persona")) abrir(b.dataset.id);
});
$("tabs").innerHTML = VISTAS.map(([v, n]) => `<button role="tab" class="tab" data-vista="${v}" id="tab-${v}">${n}</button>`).join("");
document.addEventListener("keydown", ev => {
  const tabs = [...document.querySelectorAll("#tabs button")];
  const i = tabs.indexOf(document.activeElement);
  if (ev.key === "ArrowRight" && i >= 0){ ev.preventDefault(); const b = tabs[(i + 1) % tabs.length]; b.focus(); ir(b.dataset.vista); }
  if (ev.key === "ArrowLeft" && i >= 0){ ev.preventDefault(); const b = tabs[(i - 1 + tabs.length) % tabs.length]; b.focus(); ir(b.dataset.vista); }
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k"){ ev.preventDefault(); palAbrir(); }
  if (ev.key === "Escape" && !$("paleta").classList.contains("oculto")){ ev.preventDefault(); palCerrar(); }
});

// --- paleta de comandos (Ctrl+K): personas, lugares, fuentes y vistas ---
let palIdx = 0, palItems = [];
function palAbrir(){ palIdx = 0; $("paleta").classList.remove("oculto"); const q = $("paleta-q"); q.value = ""; palPintar(); q.focus(); }
function palCerrar(){ $("paleta").classList.add("oculto"); }
function palPintar(){
  const q = norm($("paleta-q").value.trim());
  const items = [];
  VISTAS.forEach(([v, n]) => { if (!q || norm(n).includes(q)) items.push({tipo: "Vista", texto: n, extra: "", go: () => ir(v)}); });
  Object.keys(P).forEach(id => { if (!q || norm(nom(id)).includes(q)) items.push({tipo: "Persona", texto: nom(id), extra: anios(P[id]), go: () => abrir(id)}); });
  if (q) D.lugares.forEach(l => { if (norm(l.lugar).includes(q)) items.push({tipo: "Lugar", texto: l.lugar, extra: "", go: () => ir("lugares")}); });
  if (q) Object.keys(S).forEach(sid => { const s = S[sid]; if (norm((s.titulo || "") + " " + sid).includes(q)) items.push({tipo: "Fuente", texto: s.titulo || sid, extra: sid, go: () => ir("registros")}); });
  palItems = items.slice(0, 14);
  if (palIdx >= palItems.length) palIdx = 0;
  $("paleta-res").innerHTML = palItems.length ? palItems.map((it, i) =>
    `<li role="option" data-pal="${i}" class="${i === palIdx ? "sel" : ""}"><span class="chip">${esc(it.tipo)}</span><span>${esc(it.texto)}</span><span class="sub">${esc(it.extra || "")}</span></li>`).join("")
    : "<li class='vacio'>Sin resultados</li>";
}
function palElegir(i){ const it = palItems[i]; if (!it) return; palCerrar(); it.go(); }
$("paleta-q").addEventListener("input", () => { palIdx = 0; palPintar(); });
$("paleta-q").addEventListener("keydown", ev => {
  if (ev.key === "ArrowDown"){ ev.preventDefault(); palIdx = Math.min(palIdx + 1, palItems.length - 1); palPintar(); }
  else if (ev.key === "ArrowUp"){ ev.preventDefault(); palIdx = Math.max(palIdx - 1, 0); palPintar(); }
  else if (ev.key === "Enter"){ ev.preventDefault(); palElegir(palIdx); }
});
$("paleta").addEventListener("click", ev => {
  if (ev.target === $("paleta")){ palCerrar(); return; }
  const li = ev.target.closest("[data-pal]"); if (li) palElegir(+li.dataset.pal);
});
$("btn-buscar").addEventListener("click", palAbrir);

// --- tema claro / oscuro (preferencia del sistema, luego botón manual) ---
function aplicarTema(t){
  document.documentElement.dataset.tema = t;
  try{ localStorage.setItem("sitio-tema", t); }catch(e){}
  const b = $("btn-tema"); if (b){ b.textContent = t === "oscuro" ? "☀︎" : "☾"; b.title = t === "oscuro" ? "Tema claro" : "Tema oscuro"; }
}
function initTema(){
  let t = null;
  try{ t = localStorage.getItem("sitio-tema"); }catch(e){}
  if (!t) t = (window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches) ? "oscuro" : "claro";
  aplicarTema(t);
  $("btn-tema").addEventListener("click", () => aplicarTema(document.documentElement.dataset.tema === "oscuro" ? "claro" : "oscuro"));
}
initTema();
leerHash();
$("titulo-sitio").textContent = D.meta.titulo;
$("modo").textContent = D.meta.modo === "publico" ? "edición pública (sin personas privadas)" : "modo privado — uso local";
$("modo").className = "badge " + (D.meta.modo === "publico" ? "pub" : "priv");
$("resumen").textContent = `${Object.keys(P).length} personas · ${Object.keys(F).length} familias · ${Object.keys(S).length} fuentes · generado ${D.meta.generado}`;
pintar();
