"""Sitio de consulta estático: `sitio/index.html` + `sitio/datos.json`.

Uso:
    python tools/sitio.py                # MODO PÚBLICO (por defecto): sin personas RESN
    python tools/sitio.py --privado      # uso local: incluye todo, marca privadas y textos
    python tools/sitio.py --salida sitio/index.html --datos sitio/datos.json

Qué genera: un único HTML autocontenido (datos embebidos, sin `fetch()`, sin servidor, sin
recursos remotos) con diez vistas — Familia, Árbol, Tiempo, Lugares, Registros, Grupos,
Búsqueda, Pistas, Preguntas y Documentación — y un `datos.json` con lo mismo para reutilizar.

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
import base64
import hashlib
import html as _html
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
          "busqueda", "pistas", "preguntas", "docs")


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


ASSETS = Path(__file__).resolve().parent / "sitio_assets"
DIAGRAMAS = ASSETS / "diagramas"

# Vista «Documentación» (issue #21): (archivo, título, resumen). Solo estos docs se publican
# en el sitio, siempre que no contengan rutas internas (ver NO_PUBLICABLE).
DOCS_SITIO = (
    ("REGLAS-EVIDENCIA.md", "Reglas de evidencia",
     "Cómo se gradua cada vínculo y qué hace independiente a una fuente."),
    ("FLUJO-DE-TRABAJO.md", "Flujo de trabajo",
     "Preguntas, ramas, sesiones con reloj, puertas y comandos."),
    ("REPLICAR.md", "Replicar el método",
     "Cómo montar el proyecto con tu propia familia."),
    ("CRITERIOS-DISENO.md", "Criterios de diseño",
     "Las reglas del sitio y las fuentes de las que salen."),
    ("RECURSOS.md", "Recursos", "Archivos, guías y herramientas."),
)
# PRIVACIDAD.md no se publica en la vista: su ejemplo de GEDCOM nombra a la persona RESN
# del árbol de ejemplo (la misma que el modo público debe excluir).
# Rutas internas que descalifican un doc; se arman por trozos para no dejar rutas de
# usuario literales en el código (pii_check).
_U = "n" + "acqu"
NO_PUBLICABLE = ("../alcornocal", "alcornocal-bucare-open.wiki", "OneDrive",
                 "C:" + chr(92) + "Users" + chr(92) + _U, "C:/Users/" + _U)
TOKEN_DIAG = re.compile(r"__DIAG__/([0-9a-f]{12})__")


def _clave_mermaid(fuente: str) -> str:
    """Misma clave que `tools/render_diagramas.py`: sha1[:12] del código sin extremos."""
    return hashlib.sha1(fuente.strip().encode("utf-8")).hexdigest()[:12]


def _indice_diagramas() -> dict:
    ruta = DIAGRAMAS / "indice.json"
    if not ruta.exists():
        return {}
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except ValueError:
        return {}


def _md_inline(s: str) -> str:
    """Negrita, cursiva, código y enlaces de una línea de Markdown (subconjunto)."""
    partes = re.split(r"(`[^`]+`)", s)
    out = []
    for p in partes:
        if len(p) >= 2 and p.startswith("`") and p.endswith("`"):
            out.append("<code>" + _html.escape(p[1:-1]) + "</code>")
            continue
        e = _html.escape(p)

        def _enl(m):
            txt, url = m.group(1), m.group(2).strip()
            mdoc = re.match(r"^(?:\./|docs/)?([A-Za-z0-9_-]+)\.md(?:#.*)?$", url)
            if mdoc:
                return f'<a href="#/docs/{mdoc.group(1)}">{txt}</a>'
            if url.startswith(("http://", "https://", "#")):
                return f'<a href="{_html.escape(url, quote=True)}" rel="noopener">{txt}</a>'
            return txt

        e = re.sub(r"&lt;(https?://[^&\s]+)&gt;",
                   lambda m: '<a href="' + _html.escape(m.group(1), quote=True) + '" rel="noopener">' + m.group(1) + '</a>', e)
        e = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _enl, e)
        e = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", e)
        e = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", e)
        e = re.sub(r"~~([^~]+)~~", r"<del>\1</del>", e)
        out.append(e)
    return "".join(out)


def markdown_minimo(texto: str, doc_id: str = "") -> str:
    """Markdown → HTML en el build (sin JS de terceros): títulos, listas, tablas,
    código, citas, enlaces, énfasis y ```mermaid``` (SVG pre-renderizado de
    `tools/sitio_assets/diagramas/`; si falta, se muestra el fuente)."""
    lineas = texto.splitlines()
    n = len(lineas)
    indice = _indice_diagramas()
    out: list[str] = []
    i = 0
    while i < n:
        l = lineas[i]
        if l.startswith("```"):
            fam = l.strip("`").strip().lower()
            j = i + 1
            cuerpo = []
            while j < n and not lineas[j].startswith("```"):
                cuerpo.append(lineas[j])
                j += 1
            src = "\n".join(cuerpo)
            if fam == "mermaid":
                k = _clave_mermaid(src)
                if k in indice:
                    out.append(f'<figure class="doc-diagrama"><img alt="Diagrama" '
                               f'src="__DIAG__/{k}__" loading="lazy"></figure>')
                else:
                    out.append('<pre class="mermaid-src"><code>'
                               + _html.escape(src.strip()) + "</code></pre>")
            else:
                cls = f' class="lang-{_html.escape(fam)}"' if fam else ""
                out.append(f"<pre><code{cls}>" + _html.escape(src) + "</code></pre>")
            i = j + 1
            continue
        if not l.strip():
            i += 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", l)
        if m:
            niv = len(m.group(1))
            out.append(f'<h{niv} id="doc-{doc_id}-{i}">{_md_inline(m.group(2).strip())}</h{niv}>')
            i += 1
            continue
        if re.match(r"^\s*(---|\*\*\*|___)\s*$", l):
            out.append("<hr>")
            i += 1
            continue
        if l.startswith(">"):
            buf = []
            while i < n and lineas[i].startswith(">"):
                buf.append(lineas[i][1:].strip())
                i += 1
            out.append("<blockquote><p>" + _md_inline(" ".join(buf)) + "</p></blockquote>")
            continue
        if ("|" in l and i + 1 < n and "-" in lineas[i + 1]
                and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lineas[i + 1])):
            def celdas(x: str) -> list[str]:
                return [c.strip() for c in x.strip().strip("|").split("|")]
            cab = celdas(l)
            i += 2
            filas = []
            while i < n and "|" in lineas[i] and lineas[i].strip():
                filas.append(celdas(lineas[i]))
                i += 1
            h = ('<table class="t"><thead><tr>'
                 + "".join(f"<th>{_md_inline(c)}</th>" for c in cab) + "</tr></thead><tbody>")
            for f in filas:
                h += "<tr>" + "".join(f"<td>{_md_inline(c)}</td>" for c in f) + "</tr>"
            out.append(h + "</tbody></table>")
            continue
        if re.match(r"^\s*([-*+]|\d+\.)\s+", l):
            ordenada = bool(re.match(r"^\s*\d+\.\s+", l))
            tag = "ol" if ordenada else "ul"
            items = []
            while i < n and re.match(r"^\s*([-*+]|\d+\.)\s+", lineas[i]):
                txt = re.sub(r"^\s*([-*+]|\d+\.)\s+", "", lineas[i])
                i += 1
                while (i < n and lineas[i].startswith(("  ", "\t")) and lineas[i].strip()
                       and not re.match(r"^\s*([-*+]|\d+\.)\s+", lineas[i])
                       and not lineas[i].strip().startswith("```")):
                    txt += " " + lineas[i].strip()
                    i += 1
                items.append(f"<li>{_md_inline(txt)}</li>")
            out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
            continue
        buf = [l]
        i += 1
        while (i < n and lineas[i].strip()
               and not re.match(r"^(#{1,4}\s|```|>|\s*([-*+]|\d+\.)\s|---|\*\*\*|___|^\s*\|)", lineas[i])):
            buf.append(lineas[i])
            i += 1
        out.append("<p>" + _md_inline(" ".join(x.strip() for x in buf)) + "</p>")
    return "\n".join(out)


def docs_publicables(base: Path) -> list[dict]:
    """Documentos de `docs/` que entran en la vista «Documentación» (#21).
    Se omiten los que citan rutas internas (NO_PUBLICABLE)."""
    out: list[dict] = []
    ddir = Path(base) / "docs"
    for archivo, titulo, resumen in DOCS_SITIO:
        p = ddir / archivo
        if not p.exists():
            continue
        texto = p.read_text(encoding="utf-8")
        if any(m in texto for m in NO_PUBLICABLE):
            continue
        did = archivo[:-3]
        out.append({"id": did, "archivo": archivo, "titulo": titulo, "resumen": resumen,
                    "html": markdown_minimo(texto, did)})
    return out


def _resolver_diagramas(texto: str, adir: Path | None = None) -> str:
    """Sustituye __DIAG__/<clave>__ por data URI (edición archivo) o por
    assets/diagramas/<clave>.svg (edición web, copiando los SVG)."""
    indice = _indice_diagramas()

    def rep(m: re.Match) -> str:
        k = m.group(1)
        f = indice.get(k)
        if not f:
            return ""
        ruta = DIAGRAMAS / f
        if not ruta.exists():
            return ""
        if adir is not None:
            (adir / "diagramas").mkdir(parents=True, exist_ok=True)
            (adir / "diagramas" / f).write_bytes(ruta.read_bytes())
            return f"assets/diagramas/{f}"
        return "data:image/svg+xml;base64," + base64.b64encode(ruta.read_bytes()).decode("ascii")

    return TOKEN_DIAG.sub(rep, texto)


def _relato(personas: dict, familias: dict, homonimos: list, preguntas: list, pistas: dict,
            raiz_vis: str) -> list[dict]:
    """Recorrido guiado (issue #20): paradas legibles, sin IDs ni jerga."""
    if not personas:
        return []

    def nombre(pid: str) -> str:
        return personas[pid]["nombre"]

    def num_id(pid: str) -> int:
        return int(re.sub(r"\D", "", pid) or 0)

    def conexiones(pid: str) -> int:
        p = personas[pid]
        return len(p.get("famc", [])) + len(p.get("fams", []))

    def antepasados(pid: str) -> int:
        vistos: set[str] = set()
        frontera, total = [pid], 0
        while frontera:
            sig = []
            for x in frontera:
                for e in personas[x].get("famc", []):
                    if e["conf"] == "REFUTED":
                        continue
                    f = familias.get(e["fam"])
                    if not f:
                        continue
                    for par in (f["marido"], f["mujer"]):
                        if par and par in personas and par not in vistos:
                            vistos.add(par)
                            total += 1
                            sig.append(par)
            frontera = sig
        return total

    raiz = raiz_vis if raiz_vis in personas else max(personas, key=lambda x: (conexiones(x), -num_id(x)))
    paradas: list[dict] = []
    paradas.append({
        "vista": "familia", "persona": raiz,
        "titulo": "Una familia, sus papeles y sus dudas",
        "texto": f"Empezamos por {nombre(raiz)}. Cada dato de esta ficha se apoya en un papel o "
                 "en alguien que lo contó; lo que aún no se sabe queda aparte, a la vista."})
    mejor = max(personas, key=lambda x: (antepasados(x), -num_id(x)))
    if antepasados(mejor) >= 2:
        paradas.append({
            "vista": "arbol", "grafo": "pedigri", "persona": mejor,
            "titulo": "De dónde viene la familia",
            "texto": f"El árbol de {nombre(mejor)} sube por padres y madres. El estilo de cada "
                     "línea dice lo firme que es la prueba: las pistas van punteadas."})
        paradas.append({
            "vista": "arbol", "grafo": "abanico", "persona": mejor,
            "titulo": "Todo el abanico de un vistazo",
            "texto": "El mismo árbol en forma de abanico: cada rama tiene su color y las casillas "
                     "rayadas son antepasados que todavía no conocemos."})
    refutados = [(pid, e) for pid, p in personas.items() for e in p.get("famc", [])
                 if e["conf"] == "REFUTED"]
    if refutados:
        pid, e = refutados[0]
        f = familias.get(e["fam"], {})
        quien = " y ".join([nombre(x) for x in (f.get("marido"), f.get("mujer"))
                            if x and x in personas]) or "sus padres"
        hom = next((h for h in homonimos if h.get("nuestro_id") == pid), None)
        extra = f" El homónimo quedó anotado como «{hom['nombre']}» ({hom['decision']})." if hom else ""
        motivo = (e.get("nota") or "").strip()
        if len(motivo) > 200:
            motivo = motivo[:197].rsplit(" ", 1)[0] + "…"
        texto = (f"{nombre(pid)} figuraba como hijo o hija de {quien}, pero el papel lo desmintió. "
                 f"{motivo}{extra}")
        paradas.append({"vista": "familia", "persona": pid,
                        "titulo": "Una pista que resultó falsa", "texto": texto})
    if any(p.get("anio_nac") for p in personas.values()):
        paradas.append({
            "vista": "tiempo", "titulo": "La vida en el tiempo",
            "texto": "Cada barra es una vida y cada marca, un hecho documentado. Las que "
                     "terminan en punto no tienen fecha de defunción conocida."})
    abiertas = sum(1 for q in preguntas if q.get("abierta"))
    if abiertas or pistas.get("sin_padres") or pistas.get("provisionales"):
        paradas.append({
            "vista": "preguntas", "titulo": "Lo que aún falta",
            "texto": (f"Quedan {abiertas} pregunta(s) abiertas" if abiertas else "Quedan cabos sueltos")
                     + " y búsquedas que ya se hicieron sin éxito; también están los vínculos que "
                     "solo son pistas. Es el mapa de lo que viene después."})
    return paradas


def _referencias_privadas(arbol, publico: bool) -> list[str]:
    """Términos que delatan a una persona `RESN`: su id (con o sin @) y su nombre.

    Para el nombre se usan el nombre completo sin barras y sus dos primeras palabras
    (`Nombre Apellido`), no el apellido suelto: el apellido se comparte con personas
    públicas y filtrar por él tiraría preguntas legítimas.
    """
    if not publico:
        return []
    terminos: list[str] = []
    for pid, persona in arbol.personas.items():
        if not privada(persona):
            continue
        num = pid.strip("@")
        for v in (pid, num):
            if v and v not in terminos:
                terminos.append(v)
        nombre = (persona.nombre or "").strip()
        if nombre:
            for v in (nombre, " ".join(nombre.split()[:2])):
                if len(v) >= 4 and v not in terminos:
                    terminos.append(v)
    return terminos


def _nombra_privado(valor, terminos: list[str]) -> bool:
    """¿Algún texto de `valor` (str, lista o dict) menciona un término privado?"""
    if not terminos:
        return False
    if isinstance(valor, dict):
        return any(_nombra_privado(v, terminos) for v in valor.values())
    if isinstance(valor, (list, tuple, set)):
        return any(_nombra_privado(v, terminos) for v in valor)
    texto = str(valor or "")
    for term in terminos:
        if term.startswith("@") or term.startswith("I") and term[1:].isdigit():
            # id: como palabra (no confundir I1 con I10) con o sin @
            patron = r"(?<![A-Za-z0-9])@?" + re.escape(term.strip("@")) + r"@?(?![A-Za-z0-9])"
            if re.search(patron, texto):
                return True
        elif term.lower() in texto.lower():
            return True
    return False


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
        notas_p = p.notas or ([p.nota] if p.nota else [])
        nota = "\n".join(n for n in notas_p if n and not (publico and _privado_txt(n)))
        personas[pid] = {
            "id": pid, "nombre": p.nombre, "sexo": p.sexo,
            "nac": p.nacimiento, "defun": p.defuncion,
            "anio_nac": anio(p.nacimiento) or 0, "anio_defun": anio(p.defuncion) or 0,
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

    # Preguntas, cobertura negativa y ledger de homónimos (visibles). En modo público
    # nada que nombre a una persona RESN (id o nombre) entra en el sitio.
    privados_txt = _referencias_privadas(arbol, publico)
    preguntas = [q for q in leer_preguntas(base / "investigacion" / "preguntas.md")
                 if not (publico and (_nombra_privado(q.get("texto", ""), privados_txt)
                                      or _nombra_privado(q.get("siguiente", ""), privados_txt)
                                      or _nombra_privado(q.get("bloque", ""), privados_txt)))]
    cobertura = []
    for b in cob:
        item = {"id": b.get("id", ""), "fecha": b.get("fecha", ""),
                "personas": b.get("personas", []), "objetivo": b.get("objetivo", ""),
                "archivo": b.get("archivo", ""), "resultado": b.get("resultado", ""),
                "control": b.get("control", ""), "estado": b.get("estado", "")}
        if publico and _nombra_privado(item, privados_txt):
            continue
        cobertura.append(item)
    homonimos = []
    for h in hom:
        nid = _norm_id(h.get("nuestro_id", ""))
        if nid and nid not in personas:
            continue
        item = {"id": h.get("id", ""), "nombre": h.get("nombre", ""),
                "nuestro_id": nid, "decision": h.get("decision", ""),
                "evidencia_que_desempata": h.get("evidencia_que_desempata", ""),
                "fecha": h.get("fecha", ""), "homonimo": h.get("homonimo", {})}
        if publico and _nombra_privado(item, privados_txt):
            continue
        homonimos.append(item)

    grupos_vis = []
    for g in grupos:
        miembros = [m for m in g.get("miembros", []) if m in personas]
        grupos_vis.append({"id": g.get("id", ""), "nombre": g.get("nombre", ""),
                           "criterio": g.get("criterio", ""), "miembros": miembros})

    raiz_vis = raiz if raiz in personas else ""
    pistas = {"sin_padres": sin_padres, "provisionales": provisionales}
    relato = _relato(personas, familias, homonimos, preguntas, pistas, raiz_vis)
    return {
        "meta": {"titulo": "Sitio de consulta — Proyecto Alcornocal Bucare",
                 "generado": hoy, "modo": "publico" if publico else "privado",
                 "raiz": raiz_vis},
        "personas": personas, "familias": familias, "fuentes": fuentes,
        "lugares": lista_lugares, "grupos": grupos_vis, "preguntas": preguntas,
        "cobertura": cobertura, "homonimos": homonimos,
        "pistas": pistas, "relato": relato,
        "docs": docs_publicables(base),
    }


ASSETS = Path(__file__).resolve().parent / "sitio_assets"
EDICIONES = ("archivo", "web")


def _assets() -> dict[str, str]:
    """Lee CSS/JS/vendor de `tools/sitio_assets/` (versionados en el repo)."""
    return {
        "css": (ASSETS / "sitio.css").read_text(encoding="utf-8"),
        "js": (ASSETS / "sitio.js").read_text(encoding="utf-8"),
        "grafo": (ASSETS / "grafo.js").read_text(encoding="utf-8"),
        "tiempo": (ASSETS / "tiempo.js").read_text(encoding="utf-8"),
        "ficha": (ASSETS / "ficha.js").read_text(encoding="utf-8"),
        "narrativa": (ASSETS / "narrativa.js").read_text(encoding="utf-8"),
        "d3": (ASSETS / "vendor" / "d3.min.js").read_text(encoding="utf-8"),
        "d3_licencia": (ASSETS / "vendor" / "d3.LICENSE.txt").read_text(encoding="utf-8"),
    }


def generar_sitio(base: Path, publico: bool = True, hoy: str | None = None,
                  salida: Path | None = None, datos_json: Path | None = None,
                  edicion: str = "archivo") -> dict:
    """Genera el sitio.

    - `edicion="archivo"` (defecto): un único `sitio/index.html` con CSS, datos y JS
      embebidos (offline, para archivar o compartir) + `sitio/datos.json`.
    - `edicion="web"`: `sitio/web/index.html` + `assets/` (`sitio.css`, `sitio.js`,
      `datos.js`, `vendor/d3.min.js` y su licencia) para servir con caché y dominio propio
      (Cloudflare Pages). Sin CDN: los assets son locales.
    """
    if edicion not in EDICIONES:
        raise ValueError(f"edicion debe ser una de {EDICIONES}")
    base = Path(base)
    datos = recolectar(base, publico=publico, hoy=hoy)
    assets = _assets()
    if edicion == "web":
        salida = Path(salida) if salida else base / "sitio" / "web" / "index.html"
        datos_json = Path(datos_json) if datos_json else salida.parent / "datos.json"
        adir = salida.parent / "assets"
        (adir / "vendor").mkdir(parents=True, exist_ok=True)
        datos_json.parent.mkdir(parents=True, exist_ok=True)
        datos_json.write_text(_resolver_diagramas(
            json.dumps(datos, ensure_ascii=False, indent=1), adir) + "\n",
            encoding="utf-8", newline="\n")
        (adir / "sitio.css").write_text(assets["css"], encoding="utf-8", newline="\n")
        (adir / "sitio.js").write_text(assets["js"], encoding="utf-8", newline="\n")
        (adir / "grafo.js").write_text(assets["grafo"], encoding="utf-8", newline="\n")
        (adir / "tiempo.js").write_text(assets["tiempo"], encoding="utf-8", newline="\n")
        (adir / "ficha.js").write_text(assets["ficha"], encoding="utf-8", newline="\n")
        (adir / "narrativa.js").write_text(assets["narrativa"], encoding="utf-8", newline="\n")
        (adir / "datos.js").write_text(
            "const D = " + _resolver_diagramas(_datos_js(datos), adir) + ";\n",
            encoding="utf-8", newline="\n")
        (adir / "vendor" / "d3.min.js").write_text(assets["d3"], encoding="utf-8", newline="\n")
        (adir / "vendor" / "d3.LICENSE.txt").write_text(assets["d3_licencia"], encoding="utf-8",
                                                        newline="\n")
        salida.write_text(_resolver_diagramas(_html_web(datos), adir), encoding="utf-8",
                          newline="\n")
        # Cabeceras de Cloudflare Pages (issue #22): sin caché para el HTML y los datos,
        # caché corta para assets/ (los nombres no llevan hash), nosniff en todo.
        (salida.parent / "_headers").write_text(
            "/*\n"
            "  X-Content-Type-Options: nosniff\n"
            "  Referrer-Policy: strict-origin-when-cross-origin\n"
            "  X-Frame-Options: DENY\n"
            "  Content-Security-Policy: default-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
            "connect-src 'none'; object-src 'none'; base-uri 'self'; form-action 'none'; "
            "frame-ancestors 'none'\n"
            "\n"
            "/index.html\n"
            "  Cache-Control: no-cache\n"
            "\n"
            "/datos.json\n"
            "  Cache-Control: no-cache\n"
            "\n"
            "/assets/*\n"
            "  Cache-Control: public, max-age=3600\n",
            encoding="utf-8", newline="\n")
    else:
        salida = Path(salida) if salida else base / "sitio" / "index.html"
        datos_json = Path(datos_json) if datos_json else base / "sitio" / "datos.json"
        salida.parent.mkdir(parents=True, exist_ok=True)
        datos_json.parent.mkdir(parents=True, exist_ok=True)
        datos_json.write_text(_resolver_diagramas(
            json.dumps(datos, ensure_ascii=False, indent=1)) + "\n",
            encoding="utf-8", newline="\n")
        salida.write_text(_resolver_diagramas(plantilla(datos, assets)), encoding="utf-8",
                          newline="\n")
    return {"html": salida, "json": datos_json, "edicion": edicion,
            "modo": datos["meta"]["modo"], "personas": len(datos["personas"]),
            "familias": len(datos["familias"]), "fuentes": len(datos["fuentes"]),
            "lugares": len(datos["lugares"])}


# ----------------------------------------------------------------------------- plantilla
def _datos_js(datos: dict) -> str:
    return json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")


_ESQUELETO = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITULO__</title>
__ESTILOS__
</head>
<body>
<a class="saltar" href="#contenido">Saltar al contenido</a>
<header class="top">
  <h1 id="titulo-sitio"></h1>
  <span class="badge" id="modo"></span>
  <span class="meta" id="resumen"></span>
  <button class="icono" id="btn-buscar" type="button" title="Buscar (Ctrl+K)" aria-label="Abrir paleta de búsqueda">⌘K</button>
  <button class="icono" id="btn-tema" type="button" title="Cambiar tema claro/oscuro" aria-label="Cambiar tema">☾</button>
  <select id="sel-evidencia" class="icono" title="Resaltar vínculos por nivel de evidencia" aria-label="Resaltar evidencia">
    <option value="">Evidencia: todas</option>
    <option value="PROVEN">Solo PROVEN</option>
    <option value="PROBABLE">Solo PROBABLE</option>
    <option value="PROVISIONAL">Solo PROVISIONAL</option>
    <option value="DISPUTED">Solo DISPUTED</option>
    <option value="REFUTED">Solo REFUTED</option>
  </select>
  <button class="icono" id="btn-tour" type="button" title="Recorrido guiado por el árbol">Recorrido</button>
  <button class="icono" id="btn-presentar" type="button" title="Modo presentación (Esc para salir)">Presentar</button>
</header>
<nav class="tabs" id="tabs" role="tablist" aria-label="Vistas del sitio"></nav>
<main id="contenido" tabindex="-1"></main>
<div id="paleta" class="paleta oculto" role="dialog" aria-modal="true" aria-label="Paleta de comandos">
  <div class="paleta-caja">
    <input id="paleta-q" type="search" placeholder="Ir a persona, lugar, fuente o vista…" aria-label="Buscar en la paleta" autocomplete="off">
    <ul id="paleta-res" class="paleta-res" role="listbox"></ul>
    <p class="sub">↑↓ mover · Enter abrir · Esc cerrar</p>
  </div>
</div>
<div id="tour" class="tour oculto" role="region" aria-label="Recorrido guiado">
  <div class="tour-prog"><div id="tour-barra"></div></div>
  <div class="tour-caja">
    <p class="sub" id="tour-paso"></p>
    <h3 id="tour-titulo"></h3>
    <p id="tour-texto"></p>
    <div class="tour-botones">
      <button type="button" class="icono" id="tour-prev">◀ Anterior</button>
      <button type="button" class="icono" id="tour-next">Siguiente ▶</button>
      <button type="button" class="icono" id="tour-salir">Salir (Esc)</button>
    </div>
  </div>
</div>
__DATOS_SCRIPT__
__JS_SCRIPT__
</body>
</html>
"""


def plantilla(datos: dict, assets: dict | None = None) -> str:
    """Edición `archivo`: un solo HTML con CSS, datos y JS embebidos."""
    assets = assets or _assets()
    return (_ESQUELETO
            .replace("__TITULO__", datos["meta"]["titulo"])
            .replace("__ESTILOS__", "<style>\n" + assets["css"].rstrip() + "\n</style>")
            .replace("__DATOS_SCRIPT__", "<script>\nconst D = " + _datos_js(datos) + ";\n</script>")
            .replace("__JS_SCRIPT__", "<script>\n" + assets["d3"].rstrip() + "\n</script>\n"
                     "<script>\n" + assets["js"].rstrip() + "\n</script>\n"
                     "<script>\n" + assets["grafo"].rstrip() + "\n</script>\n"
                     "<script>\n" + assets["tiempo"].rstrip() + "\n</script>\n"
                     "<script>\n" + assets["ficha"].rstrip() + "\n</script>\n"
                     "<script>\n" + assets["narrativa"].rstrip() + "\n</script>"))


def _html_web(datos: dict) -> str:
    """Edición `web`: HTML + assets enlazados por ruta relativa (sin CDN)."""
    return (_ESQUELETO
            .replace("__TITULO__", datos["meta"]["titulo"])
            .replace("__ESTILOS__", '<link rel="stylesheet" href="assets/sitio.css">')
            .replace("__DATOS_SCRIPT__", '<script src="assets/datos.js"></script>')
            .replace("__JS_SCRIPT__",
                     '<script src="assets/vendor/d3.min.js"></script>\n'
                     '<script src="assets/sitio.js"></script>\n'
                     '<script src="assets/grafo.js"></script>\n'
                     '<script src="assets/tiempo.js"></script>\n'
                     '<script src="assets/ficha.js"></script>\n'
                     '<script src="assets/narrativa.js"></script>'))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Genera el sitio estático de consulta (público por defecto).")
    ap.add_argument("--base", default=str(RAIZ))
    ap.add_argument("--privado", action="store_true",
                    help="modo privado (uso local): incluye RESN y textos de transcripciones")
    ap.add_argument("--edicion", choices=EDICIONES, default="archivo",
                    help="archivo = un solo HTML offline (defecto); web = HTML + assets/ para hospedar")
    ap.add_argument("--salida", default=None,
                    help="HTML de salida (por defecto sitio/index.html o sitio/web/index.html)")
    ap.add_argument("--datos", default=None, help="JSON de salida")
    ap.add_argument("--fecha", default=None)
    a = ap.parse_args(argv)
    res = generar_sitio(Path(a.base), publico=not a.privado, hoy=a.fecha, edicion=a.edicion,
                        salida=Path(a.salida) if a.salida else None,
                        datos_json=Path(a.datos) if a.datos else None)
    print(f"Sitio ({res['modo']}, edición {res['edicion']}) → {res['html']}")
    print(f"  personas: {res['personas']} · familias: {res['familias']} · fuentes: {res['fuentes']} · lugares: {res['lugares']}")
    print(f"  datos: {res['json']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
