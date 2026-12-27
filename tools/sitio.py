"""Sitio de consulta estático: `sitio/index.html` + `sitio/datos.json`.

Uso:
    python tools/sitio.py                # MODO PÚBLICO (por defecto): sin personas RESN
    python tools/sitio.py --privado      # uso local: incluye todo, marca privadas y textos
    python tools/sitio.py --salida sitio/index.html --datos sitio/datos.json

Qué genera: un único HTML autocontenido (datos embebidos, sin `fetch()`, sin servidor, sin
recursos remotos) con nueve vistas — Familia, Árbol, Tiempo, Lugares, Registros, Grupos,
Búsqueda, Pistas y Preguntas — y un `datos.json` con lo mismo para reutilizar.

Modo público (defecto, para publicar): excluye las personas con `1 RESN privacy` (o
confidential/private), sus vínculos y las fuentes que solo ellas citan; omite las notas que
empiezan por `privado:`; no incluye el texto de las transcripciones (puede nombrar vivos).
Modo privado (`--privado`, solo local): lo incluye todo y marca las privadas.

Datos de entrada: `data/arbol.ged`, `data/fuentes.json`, `data/grupos.json`,
`data/cobertura_busquedas.json`, `data/homonimos.json`, `data/raiz.txt`,
`data/transcripciones/S*.md` y `investigacion/preguntas.md`.

Solo biblioteca estándar. El sitio es un derivado: se regenera cuando cambia el árbol.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gedcom import anio, cargar, privada  # noqa: E402
from transcribir_anexos import leer_transcripcion  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
VISTAS = ("familia", "arbol", "tiempo", "lugares", "registros", "grupos",
          "busqueda", "pistas", "preguntas")


def _json(ruta: Path, defecto):
    if not ruta.exists():
        return defecto
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return defecto


def _norm_id(valor: str) -> str:
    v = str(valor or "").strip()
    return v if not v or (v.startswith("@") and v.endswith("@")) else f"@{v}@"


def _privado_txt(texto: str) -> bool:
    return str(texto or "").strip().lower().startswith("privado:")


def leer_preguntas(ruta: Path) -> list[dict]:
    """Cola `investigacion/preguntas.md`: formato `## Q-01 · … — `ESTADO`` (con «Siguiente
    paso») y lista de tareas `- [ ] **…**`. Devuelve [{id, texto, estado, bloque, abierta,
    siguiente}]."""
    if not ruta.exists():
        return []
    re_q = re.compile(r"^##\s+(Q-\d+)\s+·\s+(.*?)\s+—\s+`?([^`]+)`?\s*$")
    re_chk = re.compile(r"^-\s+\[( |x|X)\]\s+\*\*(.+?)\*\*\s*(.*)$")
    salida: list[dict] = []
    bloque = ""
    actual_q: dict | None = None
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re_q.match(linea)
        if m:
            estado = m.group(3).strip()
            actual_q = {"id": m.group(1), "texto": m.group(2).strip(), "estado": estado,
                        "bloque": bloque,
                        "abierta": estado.upper().startswith(("ABIERTA", "EN CURSO", "BLOQUEADA")),
                        "siguiente": ""}
            salida.append(actual_q)
            continue
        if linea.startswith("## "):
            bloque, actual_q = linea[3:].strip(), None
            continue
        m = re_chk.match(linea)
        if m:
            hecho = m.group(1).lower() == "x"
            salida.append({"id": "", "texto": m.group(2).strip(),
                           "estado": "resuelta" if hecho else "abierta", "bloque": bloque,
                           "abierta": not hecho, "siguiente": ""})
            continue
        if actual_q is not None:
            ms = re.match(r"^-\s+\*\*Siguiente paso\*\*:\s*(.+)$", linea.strip())
            if ms:
                actual_q["siguiente"] = ms.group(1).strip()
    return salida


def _texto_transcripcion(base: Path, ruta_rel: str) -> str:
    if not ruta_rel:
        return ""
    ruta = base / ruta_rel
    if not ruta.exists():
        return ""
    d = leer_transcripcion(ruta)
    partes = []
    for n in sorted(d["paginas"]):
        partes.append(f"[Página {n} · {d['paginas'][n]['metodo']}]\n{d['paginas'][n]['texto']}")
    return "\n\n".join(partes)


def recolectar(base: Path, publico: bool = True, hoy: str | None = None) -> dict:
    """Construye el diccionario de datos del sitio (personas, familias, fuentes, lugares,
    grupos, preguntas, cobertura, homónimos, pistas)."""
    base = Path(base)
    hoy = hoy or date.today().isoformat()
    arbol = cargar(base / "data" / "arbol.ged")
    fichas = _json(base / "data" / "fuentes.json", {}).get("fuentes", {})
    grupos = _json(base / "data" / "grupos.json", {}).get("grupos", [])
    cob = _json(base / "data" / "cobertura_busquedas.json", {}).get("busquedas", [])
    hom = _json(base / "data" / "homonimos.json", {}).get("homonimos", [])
    f_raiz = base / "data" / "raiz.txt"
    raiz = _norm_id(f_raiz.read_text(encoding="utf-8").strip()) if f_raiz.exists() else ""

    vis = {pid for pid, p in arbol.personas.items() if (not publico) or (not privada(p))}

    # Familias visibles: sin miembros privados; se eliminan si no queda nadie
    familias: dict[str, dict] = {}
    for fid, f in arbol.familias.items():
        marido = f.marido if f.marido in vis else None
        mujer = f.mujer if f.mujer in vis else None
        hijos = [h for h in f.hijos if h in vis]
        if not (marido or mujer or hijos):
            continue
        familias[fid] = {"id": fid, "marido": marido, "mujer": mujer, "hijos": hijos,
                         "matrimonio": f.matrimonio, "lugar_matrimonio": f.lugar_matrimonio,
                         "eventos": [{"tipo": ev.tipo, "etiqueta": ev.etiqueta,
                                      "fecha": ev.fecha, "lugar": ev.lugar,
                                      "fuentes": [s for s in ev.fuentes if s in arbol.fuentes],
                                      "nota": "" if (publico and _privado_txt(ev.nota)) else ev.nota}
                                     for ev in f.eventos]}

    # Personas visibles
    referenciadas: set[str] = set()
    personas: dict[str, dict] = {}
    for pid in sorted(vis, key=lambda x: int(re.sub(r"\D", "", x) or 0)):
        p = arbol.personas[pid]
        famc = []
        for e in p.famc:
            if e.familia not in familias:
                continue
            nota = "" if (publico and _privado_txt(e.nota)) else e.nota
            fuentes = [s for s in e.fuentes if s in arbol.fuentes]
            referenciadas.update(fuentes)
            famc.append({"fam": e.familia, "conf": e.confianza or "SIN_CONF",
                         "fuentes": fuentes, "nota": nota})
        fams = [f for f in p.fams if f in familias]
        fuentes_p = [s for s in p.fuentes if s in arbol.fuentes]
        referenciadas.update(fuentes_p)
        eventos = []
        for ev in p.eventos:
            ev_fuentes = [s for s in ev.fuentes if s in arbol.fuentes]
            referenciadas.update(ev_fuentes)
            eventos.append({"tipo": ev.tipo, "etiqueta": ev.etiqueta, "fecha": ev.fecha,
                            "lugar": ev.lugar, "fuentes": ev_fuentes,
                            "nota": "" if (publico and _privado_txt(ev.nota)) else ev.nota})
        nota = "" if (publico and _privado_txt(p.nota)) else p.nota
        personas[pid] = {
            "id": pid, "nombre": p.nombre, "sexo": p.sexo,
            "nac": p.nacimiento, "defun": p.defuncion,
            "lugar_nac": p.lugar_nacimiento, "lugar_defun": p.lugar_defuncion,
            "eventos": eventos,
            "famc": famc, "fams": fams, "fuentes": fuentes_p, "nota": nota,
            "privada": privada(p),
        }

    # Fuentes: solo las citadas por lo visible; en modo público sin rutas ni texto
    fuentes: dict[str, dict] = {}
    for sid in sorted(referenciadas, key=lambda x: int(re.sub(r"\D", "", x) or 0)):
        f = dict(fichas.get(sid, {}))
        transc = str(f.get("transcripcion", "") or "")
        fuentes[sid] = {
            "id": sid, "titulo": f.get("titulo", ""), "tipo": f.get("tipo", ""),
            "archivo": f.get("archivo", ""), "paginas": f.get("paginas", ""),
            "url": f.get("url", ""), "consultado": f.get("consultado", ""),
            "cita": f.get("cita", ""), "nota": "" if (publico and _privado_txt(f.get("nota", "")))
            else f.get("nota", ""),
            "transcripcion": "" if publico else transc,
            "texto": "" if publico else _texto_transcripcion(base, transc),
        }

    # Lugares (PLAC): nacimiento, defunción, matrimonio y eventos
    lugares: dict[str, dict] = {}

    def _lugar(nombre: str) -> dict:
        return lugares.setdefault(nombre, {"lugar": nombre, "nac": [], "def": [], "matr": [],
                                           "otros": []})

    for pid, p in personas.items():
        for lugar, clave in ((p["lugar_nac"], "nac"), (p["lugar_defun"], "def")):
            lugar = lugar.strip()
            if lugar:
                _lugar(lugar)[clave].append(pid)
        for ev in p["eventos"]:
            lugar = ev["lugar"].strip()
            if lugar:
                _lugar(lugar)["otros"].append(
                    {"id": pid, "etiqueta": ev["etiqueta"] or ev["tipo"], "fecha": ev["fecha"]})
    for fid, f in familias.items():
        lugar = (f.get("lugar_matrimonio") or "").strip()
        if lugar:
            _lugar(lugar)["matr"].append(fid)
        for ev in f.get("eventos", []):
            lugar = ev["lugar"].strip()
            if lugar:
                _lugar(lugar)["otros"].append(
                    {"id": fid, "etiqueta": ev["etiqueta"] or ev["tipo"], "fecha": ev["fecha"]})
    lista_lugares = sorted(lugares.values(),
                           key=lambda x: (-(len(x["nac"]) + len(x["def"]) + len(x["matr"])
                                            + len(x["otros"])), x["lugar"]))

    # Pistas: sin padres en el árbol y vínculos PROVISIONAL
    sin_padres = [pid for pid, p in personas.items()
                  if pid != raiz and not any(e["conf"] != "REFUTED" for e in p["famc"])]
    provisionales = [{"persona": pid, "fam": e["fam"], "nota": e["nota"],
                      "fuentes": e["fuentes"]}
                     for pid, p in personas.items() for e in p["famc"]
                     if e["conf"] == "PROVISIONAL"]

    # Preguntas, cobertura negativa y ledger de homónimos (visibles)
    preguntas = leer_preguntas(base / "investigacion" / "preguntas.md")
    cobertura = [{"id": b.get("id", ""), "fecha": b.get("fecha", ""),
                  "personas": b.get("personas", []), "objetivo": b.get("objetivo", ""),
                  "archivo": b.get("archivo", ""), "resultado": b.get("resultado", ""),
                  "control": b.get("control", ""), "estado": b.get("estado", "")}
                 for b in cob]
    homonimos = []
    for h in hom:
        nid = _norm_id(h.get("nuestro_id", ""))
        if nid and nid not in personas:
            continue
        homonimos.append({"id": h.get("id", ""), "nombre": h.get("nombre", ""),
                          "nuestro_id": nid, "decision": h.get("decision", ""),
                          "evidencia_que_desempata": h.get("evidencia_que_desempata", ""),
                          "fecha": h.get("fecha", ""), "homonimo": h.get("homonimo", {})})

    grupos_vis = []
    for g in grupos:
        miembros = [m for m in g.get("miembros", []) if m in personas]
        grupos_vis.append({"id": g.get("id", ""), "nombre": g.get("nombre", ""),
                           "criterio": g.get("criterio", ""), "miembros": miembros})

    raiz_vis = raiz if raiz in personas else ""
    return {
        "meta": {"titulo": "Sitio de consulta — Proyecto Alcornocal Bucare",
                 "generado": hoy, "modo": "publico" if publico else "privado",
                 "raiz": raiz_vis},
        "personas": personas, "familias": familias, "fuentes": fuentes,
        "lugares": lista_lugares, "grupos": grupos_vis, "preguntas": preguntas,
        "cobertura": cobertura, "homonimos": homonimos,
        "pistas": {"sin_padres": sin_padres, "provisionales": provisionales},
    }


def generar_sitio(base: Path, publico: bool = True, hoy: str | None = None,
                  salida: Path | None = None, datos_json: Path | None = None) -> dict:
    """Escribe `sitio/index.html` y `sitio/datos.json`. Devuelve resumen."""
    base = Path(base)
    datos = recolectar(base, publico=publico, hoy=hoy)
    salida = Path(salida) if salida else base / "sitio" / "index.html"
    datos_json = Path(datos_json) if datos_json else base / "sitio" / "datos.json"
    salida.parent.mkdir(parents=True, exist_ok=True)
    datos_json.parent.mkdir(parents=True, exist_ok=True)
    datos_json.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8", newline="\n")
    salida.write_text(plantilla(datos), encoding="utf-8", newline="\n")
    return {"html": salida, "json": datos_json, "modo": datos["meta"]["modo"],
            "personas": len(datos["personas"]), "familias": len(datos["familias"]),
            "fuentes": len(datos["fuentes"]), "lugares": len(datos["lugares"])}


# ----------------------------------------------------------------------------- plantilla
def plantilla(datos: dict) -> str:
    js = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    return _HTML.replace("__TITULO__", datos["meta"]["titulo"]).replace("__DATOS__", js)


_HTML = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITULO__</title>
<style>
  :root{
    --bg:#f7f6f3; --panel:#fff; --ink:#1d1d1b; --muted:#6b6a66; --line:#e3e1db;
    --accent:#004C97; --ok:#1f7a3d; --warn:#a8620a; --bad:#a3261b;
    --mono: ui-monospace,"SFMono-Regular",Menlo,Consolas,monospace;
    --sans: ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  }
  *{box-sizing:border-box}
  html,body{margin:0;min-height:100%}
  body{font-family:var(--sans);color:var(--ink);background:var(--bg);display:flex;flex-direction:column}
  header.top{background:var(--panel);border-bottom:1px solid var(--line);padding:10px 16px;
             display:flex;gap:12px;align-items:center;flex-wrap:wrap}
  header.top h1{font-size:15px;margin:0;font-weight:600}
  .badge{font-size:11px;border:1px solid currentColor;border-radius:99px;padding:1px 8px}
  .badge.pub{color:var(--ok)} .badge.priv{color:var(--warn)}
  .meta{font-size:12px;color:var(--muted);margin-left:auto}
  nav.tabs{display:flex;gap:4px;padding:8px 12px;background:var(--panel);border-bottom:1px solid var(--line);
           overflow-x:auto;white-space:nowrap}
  nav.tabs button{font:inherit;font-size:13px;padding:6px 11px;border-radius:7px;border:1px solid transparent;
                  background:transparent;cursor:pointer;color:var(--ink)}
  nav.tabs button:hover{background:#f0efeb}
  nav.tabs button[aria-selected="true"]{background:#e8eef7;color:var(--accent);font-weight:600;border-color:#cfdcee}
  main{flex:1;padding:14px 16px;max-width:1400px;width:100%;margin:0 auto}
  h2{font-size:16px;margin:4px 0 10px;border-bottom:1px solid var(--line);padding-bottom:4px}
  h3{font-size:13.5px;margin:16px 0 6px}
  .cols{display:grid;grid-template-columns:270px minmax(0,1fr);gap:14px;align-items:start}
  .lado{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:8px;max-height:78vh;overflow:auto}
  .lado input{width:100%;font:inherit;font-size:13px;padding:6px 8px;border:1px solid var(--line);border-radius:7px;margin-bottom:6px}
  .persona{display:flex;justify-content:space-between;gap:6px;width:100%;text-align:left;font:inherit;font-size:13px;
           padding:6px 8px;border-radius:7px;border:0;background:transparent;cursor:pointer;color:var(--ink)}
  .persona:hover{background:#f0efeb}
  .persona[aria-current="true"]{background:#e8eef7;color:var(--accent);font-weight:600}
  .persona small{color:var(--muted);font-weight:400}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin-bottom:12px}
  .lnk{font:inherit;color:var(--accent);background:none;border:0;padding:0;cursor:pointer;text-decoration:underline}
  .const{font:inherit;color:var(--ink);background:none;border:0;padding:0}
  .chip{font-size:10.5px;border-radius:99px;border:1px solid currentColor;padding:1px 7px;white-space:nowrap}
  .c-PROVEN{color:var(--ok)} .c-PROBABLE{color:#2a6f97} .c-PROVISIONAL{color:var(--warn)}
  .c-REFUTED,.c-SIN_CONF{color:var(--bad)}
  .kv{display:grid;grid-template-columns:120px minmax(0,1fr);gap:4px 10px;font-size:13.5px;margin:6px 0}
  .kv dt{color:var(--muted)} .kv dd{margin:0}
  table.t{width:100%;border-collapse:collapse;font-size:13px}
  table.t th,table.t td{border:1px solid var(--line);padding:5px 7px;text-align:left;vertical-align:top}
  table.t th{background:#efede7}
  .sub{font-size:12px;color:var(--muted)}
  .arbol{display:grid;gap:8px;overflow-x:auto}
  .gen{display:flex;gap:8px;flex-wrap:nowrap}
  .nodo{min-width:180px;max-width:230px;background:var(--panel);border:1px solid var(--line);border-radius:9px;
        padding:6px 8px;font-size:12.5px}
  .nodo .n{width:100%;text-align:left;font:inherit;font-size:12.5px;border:0;background:none;padding:0;cursor:pointer;color:var(--accent)}
  .vacio{color:var(--muted)}
  blockquote{margin:6px 0;padding:4px 10px;border-left:3px solid #999;color:#333;font-style:italic;font-size:12.5px}
  pre.trans{white-space:pre-wrap;font:12.5px/1.5 var(--sans);background:#faf9f6;border:1px solid var(--line);
            border-radius:8px;padding:8px 10px;max-height:260px;overflow:auto}
  ul.limpia{list-style:none;margin:0;padding:0}
  ul.limpia li{margin:4px 0}
  .barra{height:10px;background:#d9e4f2;border-radius:3px}
  .res{display:flex;justify-content:space-between;gap:8px;border-bottom:1px dashed var(--line);padding:5px 0}
  @media (max-width:900px){
    .cols{grid-template-columns:210px minmax(0,1fr);gap:10px}
    .kv{grid-template-columns:104px minmax(0,1fr)}
    main{padding:10px 12px}
  }
  @media (max-width:700px){
    .cols{grid-template-columns:1fr}
    .lado{max-height:220px}
    header.top .meta{width:100%;margin-left:0}
    .nodo{min-width:150px}
    .kv{grid-template-columns:1fr}
    table.t{display:block;overflow-x:auto}
  }
</style>
</head>
<body>
<header class="top">
  <h1 id="titulo-sitio"></h1>
  <span class="badge" id="modo"></span>
  <span class="meta" id="resumen"></span>
</header>
<nav class="tabs" id="tabs" role="tablist" aria-label="Vistas del sitio"></nav>
<main id="contenido" tabindex="-1"></main>
<script>
const D = __DATOS__;
const P = D.personas, F = D.familias, S = D.fuentes;
const VISTAS = [["familia","Familia"],["arbol","Árbol"],["tiempo","Tiempo"],["lugares","Lugares"],
                ["registros","Registros"],["grupos","Grupos"],["busqueda","Búsqueda"],
                ["pistas","Pistas"],["preguntas","Preguntas"]];
let vista = "familia";
let actual = (D.meta.raiz && P[D.meta.raiz]) ? D.meta.raiz : Object.keys(P)[0] || "";
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;"}[c]));
const nom = id => (P[id] ? P[id].nombre : id);
const anios = p => [p.nac, p.defun].filter(Boolean).join(" – ");
const norm = s => String(s || "").normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();
const chip = c => `<span class="chip c-${esc(c)}">${esc(c)}</span>`;
const lnk = id => P[id] ? `<button class="lnk" data-id="${esc(id)}">${esc(nom(id))}</button>` : esc(id);
const fuentesDe = p => {
  const ids = [...(p.fuentes || [])];
  (p.famc || []).forEach(e => (e.fuentes || []).forEach(s => { if (!ids.includes(s)) ids.push(s); }));
  return ids;
};
function ir(v){ vista = v; pintar(); $("contenido").focus(); }
function abrir(id){ if (!P[id]) return; actual = id; vista = "familia"; pintar(); window.scrollTo(0, 0); }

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
  const niveles = ancestros(actual, 3);
  let h = `<h2>Árbol de ${esc(p.nombre)}</h2><p class="sub">Cuatro generaciones de ascendientes directos (vínculos REFUTED no se muestran). <button class="lnk" id="volver-ficha">Ver ficha</button></p>`;
  h += `<div class="arbol">`;
  niveles.forEach((niv, g) => {
    h += `<div class="gen"><div class="sub" style="min-width:54px">Gen ${g + 1}</div>`;
    niv.forEach(n => {
      if (n.id && P[n.id]) h += `<div class="nodo"><button class="n" data-id="${esc(n.id)}">${esc(nom(n.id))}</button><div class="sub">${esc(anios(P[n.id]))}</div>${n.conf ? chip(n.conf) : ""}</div>`;
      else h += `<div class="nodo vacio">—</div>`;
    });
    h += "</div>";
  });
  h += "</div>";
  return h;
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
function anioDe(f){ const m = /(\\d{4})/.exec(f || ""); return m ? +m[1] : 0; }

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
  const pal = q.split(/\\s+/);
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
  if (vista === "arbol"){ const v = $("volver-ficha"); if (v) v.onclick = () => abrir(actual); }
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
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k"){ ev.preventDefault(); ir("busqueda"); }
});
$("titulo-sitio").textContent = D.meta.titulo;
$("modo").textContent = D.meta.modo === "publico" ? "edición pública (sin personas privadas)" : "modo privado — uso local";
$("modo").className = "badge " + (D.meta.modo === "publico" ? "pub" : "priv");
$("resumen").textContent = `${Object.keys(P).length} personas · ${Object.keys(F).length} familias · ${Object.keys(S).length} fuentes · generado ${D.meta.generado}`;
pintar();
</script>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Genera el sitio estático de consulta (público por defecto).")
    ap.add_argument("--base", default=str(RAIZ))
    ap.add_argument("--privado", action="store_true",
                    help="modo privado (uso local): incluye RESN y textos de transcripciones")
    ap.add_argument("--salida", default=None, help="HTML de salida (por defecto sitio/index.html)")
    ap.add_argument("--datos", default=None, help="JSON de salida (por defecto sitio/datos.json)")
    ap.add_argument("--fecha", default=None)
    a = ap.parse_args(argv)
    res = generar_sitio(Path(a.base), publico=not a.privado, hoy=a.fecha,
                        salida=Path(a.salida) if a.salida else None,
                        datos_json=Path(a.datos) if a.datos else None)
    print(f"Sitio ({res['modo']}) → {res['html']}")
    print(f"  personas: {res['personas']} · familias: {res['familias']} · fuentes: {res['fuentes']} · lugares: {res['lugares']}")
    print(f"  datos: {res['json']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
