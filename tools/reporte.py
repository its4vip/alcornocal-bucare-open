"""Informes legibles para la familia: diagnóstico de estado y anexo de fuentes.

Uso:
    python tools/reporte.py estado  [--publico] [--formato md|html|todos] [--salida DIR]
    python tools/reporte.py fuentes [--publico] [--formato md|html|todos] [--salida DIR]
    python tools/reporte.py persona @I6@ [--publico] [--formato md|html|todos]
    python tools/reporte.py rama [--raiz @I1@] [--hasta N] [--publico] [--pdf]

- `estado`   situación del árbol: conteos, puerta de fase (las tres fases), tabla de
             cobertura por generación, vínculos REFUTED con su motivo, fuentes por tipo,
             búsquedas negativas abiertas y preguntas abiertas. Sin `--publico` es un
             informe local: puede nombrar la raíz aunque sea `RESN`. `--publico` omite
             el id y el nombre de la raíz si es `RESN`, filtra las tablas `REFUTED` y
             `DISPUTED` de personas privadas, cuenta solo fuentes citadas por personas
             visibles y omite notas `privado:`.
- `fuentes`  anexo bibliográfico numerado: cada fuente con su cita textual, dónde está el
             original (`archivo`), páginas, fecha de consulta y enlace a su transcripción.
             `--publico` omite las fuentes que solo sostienen a personas `RESN`, las
             notas `privado:` y las rutas locales de transcripción.
- `persona`  dossier de una persona: datos, cronología, padres/cónyuge/hijos con el nivel
             `_CONF` y la fuente de cada vínculo, fuentes citadas (con su número de anexo),
             vínculos `REFUTED` que la tocan y notas. `--publico` redacta como
             `exportar_publico.py` (sin personas `RESN privacy`, sin notas `privado:`); una
             persona privada no puede tener dossier público (sale 2).
- `rama`     informe de línea directa desde la raíz: cadena de antepasados generación a
             generación con nivel `_CONF` y fuente de cada enlace; cobertura; frontera
             `PROVEN` y veredicto de la puerta de fase; muros declarados; búsquedas negativas
             de la línea; preguntas abiertas; vínculos `REFUTED` de la línea. `--hasta N`
             limita las generaciones; `--publico` redacta personas `RESN` (si la raíz es
             `RESN`, sale 2); `--pdf` intenta `--print-to-pdf` con Edge/Chrome (opcional).

Salida: `informes/estado.md|html`, `informes/fuentes.md|html` (carpeta `--salida`; por
defecto `informes/` en la raíz del repo, ignorada por Git). `--formato` por defecto `md`.

Solo biblioteca estándar. El HTML es autocontenido, con CSS de impresión, sin recursos
remotos: se abre en el navegador y se imprime a PDF desde ahí.
"""
from __future__ import annotations

import argparse
import html as _html
import json
import os
import re
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gedcom import cargar, privada  # noqa: E402
import puerta_fase as pf  # noqa: E402
from verify import verificar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent

CSS = """
@page { size: A4; margin: 18mm 16mm; }
* { box-sizing: border-box; }
body { font: 10.5pt/1.45 Georgia, 'Times New Roman', serif; color: #1a1a1a; margin: 0;
       padding: 28px auto; max-width: 880px; margin-left: auto; margin-right: auto; }
h1 { font-size: 20pt; margin: 0 0 2px; border-bottom: 2px solid #1a1a1a; padding-bottom: 6px; }
h2 { font-size: 13pt; margin: 22px 0 6px; border-bottom: 1px solid #999; padding-bottom: 2px; }
h3 { font-size: 11pt; margin: 16px 0 4px; }
p.sub { color: #555; margin: 4px 0 14px; font-size: 9.5pt; }
p { margin: 4px 0; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 12px; font-size: 9.3pt; }
th, td { border: 1px solid #bbb; padding: 3px 5px; text-align: left; vertical-align: top; }
th { background: #f0f0f0; }
blockquote { margin: 4px 0 8px 0; padding: 3px 10px; border-left: 3px solid #888;
             color: #333; font-style: italic; }
ul { margin: 4px 0 10px 18px; padding: 0; }
li { margin: 2px 0; }
.ok { color: #0a6b2d; font-weight: bold; }
.no { color: #a11010; font-weight: bold; }
.meta { color: #666; font-size: 9pt; }
@media print { body { max-width: none; margin: 0; padding: 0; } h2, h3 { page-break-after: avoid; }
               table, blockquote { page-break-inside: avoid; } }
"""


# ----------------------------------------------------------------------------- documento
class Doc:
    """Documento mínimo con dos renderizadores: Markdown y HTML autocontenido."""

    def __init__(self, titulo: str, subtitulo: str = ""):
        self.titulo = titulo
        self.subtitulo = subtitulo
        self.bloques: list[tuple[str, object]] = []

    def h1(self, t: str) -> None:
        self.bloques.append(("h1", t))

    def h2(self, t: str) -> None:
        self.bloques.append(("h2", t))

    def h3(self, t: str) -> None:
        self.bloques.append(("h3", t))

    def p(self, t: str) -> None:
        self.bloques.append(("p", t))

    def cita(self, t: str) -> None:
        self.bloques.append(("cita", t))

    def lista(self, items: list[str]) -> None:
        self.bloques.append(("lista", items))

    def tabla(self, columnas: list[str], filas: list[list[str]]) -> None:
        self.bloques.append(("tabla", (columnas, filas)))

    # -- markdown
    def markdown(self) -> str:
        out = [f"# {self.titulo}"]
        if self.subtitulo:
            out.append(f"_{self.subtitulo}_")
        for tipo, val in self.bloques:
            if tipo in ("h1", "h2", "h3"):
                out.append(f"{'#' * int(tipo[1])} {val}")
            elif tipo == "p":
                out.append(str(val))
            elif tipo == "cita":
                out.append("\n".join(f"> {l}" for l in str(val).splitlines()))
            elif tipo == "lista":
                out.append("\n".join(f"- {i}" for i in val))  # type: ignore[union-attr]
            elif tipo == "tabla":
                cols, filas = val  # type: ignore[misc]
                esc = lambda c: str(c).replace("|", "\\|").replace("\n", " ")
                lineas = ["| " + " | ".join(esc(c) for c in cols) + " |",
                          "|" + "|".join("---" for _ in cols) + "|"]
                for f in filas:
                    lineas.append("| " + " | ".join(esc(c) for c in f) + " |")
                out.append("\n".join(lineas))
        return "\n\n".join(out) + "\n"

    # -- html
    def html(self) -> str:
        e = _html.escape
        partes = [f"<h1>{e(self.titulo)}</h1>"]
        if self.subtitulo:
            partes.append(f'<p class="sub">{e(self.subtitulo)}</p>')
        for tipo, val in self.bloques:
            if tipo in ("h1", "h2", "h3"):
                partes.append(f"<{tipo}>{e(str(val))}</{tipo}>")
            elif tipo == "p":
                partes.append(f"<p>{e(str(val))}</p>")
            elif tipo == "cita":
                partes.append(f"<blockquote>{e(str(val))}</blockquote>")
            elif tipo == "lista":
                partes.append("<ul>" + "".join(f"<li>{e(str(i))}</li>" for i in val) + "</ul>")  # type: ignore[union-attr]
            elif tipo == "tabla":
                cols, filas = val  # type: ignore[misc]
                th = "".join(f"<th>{e(str(c))}</th>" for c in cols)
                trs = "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in f) + "</tr>" for f in filas)
                partes.append(f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>")
        return (
            "<!DOCTYPE html>\n<html lang=\"es\">\n<head>\n<meta charset=\"utf-8\">\n"
            f"<title>{e(self.titulo)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n"
            + "\n".join(partes)
            + "\n</body>\n</html>\n"
        )


def _guardar(doc: Doc, salida: Path, nombre: str, formato: str) -> list[Path]:
    salida.mkdir(parents=True, exist_ok=True)
    escritos: list[Path] = []
    formatos = ("md", "html") if formato == "todos" else (formato,)
    for f in formatos:
        ruta = salida / f"{nombre}.{f}"
        ruta.write_text(doc.markdown() if f == "md" else doc.html(), encoding="utf-8", newline="\n")
        escritos.append(ruta)
    return escritos


# ----------------------------------------------------------------------------- utilidades
def _leer_json(ruta: Path) -> dict | None:
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


COBERTURA_PROBLEMAS = ("ABIERTA", "EN CURSO", "BLOQUEADA")
RE_PREGUNTA = re.compile(r"^##\s+(Q-\d+)\s+·\s+(.*?)\s+—\s+`?([^`]+)`?\s*$")
RE_CHECK = re.compile(r"^-\s+\[( |x|X)\]\s+\*\*(.+?)\*\*\s*(.*)$")


def _preguntas(ruta: Path) -> list[dict]:
    """Cola `investigacion/preguntas.md`. Admite dos formatos:
    `## Q-01 · pregunta — `ESTADO`` y las listas de tareas `- [ ] **Título** …` / `- [x] …`
    agrupadas bajo encabezados `## …` (el encabezado se guarda como `bloque`)."""
    if not ruta.exists():
        return []
    out: list[dict] = []
    bloque = ""
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = RE_PREGUNTA.match(linea)
        if m:
            estado = m.group(3).strip()
            out.append({"id": m.group(1), "texto": m.group(2).strip(), "estado": estado,
                        "bloque": bloque, "abierta": estado.upper().startswith(COBERTURA_PROBLEMAS)})
            continue
        if linea.startswith("## "):
            bloque = linea[3:].strip()
            continue
        m = RE_CHECK.match(linea)
        if m:
            hecho = m.group(1).lower() == "x"
            out.append({"id": "", "texto": m.group(2).strip(),
                        "estado": "resuelta" if hecho else "abierta",
                        "bloque": bloque, "abierta": not hecho})
    return out


def _pct(a: int, b: int) -> str:
    return "—" if not b else f"{100 * a / b:.0f} %"


# ----------------------------------------------------------------------------- estado
def _fuentes_visibles(ged: Path, arbol, privadas: set[str]) -> set[str]:
    """IDs de fuentes citadas por personas no RESN o por familias con algún miembro no RESN.

    Mismo criterio que `exportar_publico.exportar()`: las fuentes que solo sostienen a
    personas privadas quedan fuera.
    """
    import exportar_publico as _ep
    regs = _ep._registros(ged.read_text(encoding="utf-8"))
    citadas: set[str] = set()
    for r in regs:
        xid, tag = _ep._xid(r)
        if tag == "INDI":
            if xid in privadas:
                continue
        elif tag == "FAM":
            miembros = [m.group(2) for ln in r if (m := _ep.RE_FAM_MIEMBRO.match(ln))]
            if not any(m not in privadas for m in miembros):
                continue
        else:
            continue
        for ln in r:
            m = _ep.RE_SOUR.match(ln)
            if m:
                citadas.add(m.group(1))
    return citadas


def generar_estado(base: Path, ged: Path | None = None, fuentes: Path | None = None,
                   raiz: str | None = None, hoy: str | None = None,
                   publico: bool = False) -> Doc:
    hoy = hoy or date.today().isoformat()
    ged = ged or base / "data" / "arbol.ged"
    fuentes = fuentes or base / "data" / "fuentes.json"
    arbol = cargar(ged)
    datos_f = _leer_json(fuentes) or {}
    fichas = datos_f.get("fuentes", {})
    if raiz is None:
        f_raiz = ged.parent / "raiz.txt"
        raiz = f_raiz.read_text(encoding="utf-8").strip() if f_raiz.exists() else None

    doc = Doc("Estado del árbol", f"Generado por tools/reporte.py el {hoy} · {ged.name}")
    if not raiz or raiz not in arbol.personas:
        doc.p("Sin persona raíz: no se puede evaluar cobertura ni puerta de fase.")
        return doc

    # Resumen
    confs = Counter(e.confianza or "SIN_CONF" for p in arbol.personas.values() for e in p.famc)
    privadas = [p.id for p in arbol.personas.values() if privada(p)]
    privadas_set = set(privadas)
    raiz_privada = raiz in privadas_set
    if publico:
        visibles_f = _fuentes_visibles(ged, arbol, privadas_set)
        fichas = {sid: f for sid, f in fichas.items() if sid in visibles_f}
    raiz_txt = (f"{raiz} — {arbol.personas[raiz].nombre}" if not (publico and raiz_privada)
                else "— (persona con `1 RESN privacy`: omitida en modo público)")
    st = ged.stat()
    doc.h2("Resumen")
    doc.tabla(["Métrica", "Valor"], [
        ["Personas", str(len(arbol.personas))],
        ["Familias", str(len(arbol.familias))],
        ["Fuentes", str(len(fichas))],
        ["Vínculos hijo→familia", str(sum(confs.values()))],
        ["· PROVEN / PROBABLE / PROVISIONAL / REFUTED / DISPUTED",
         f"{confs.get('PROVEN', 0)} / {confs.get('PROBABLE', 0)} / {confs.get('PROVISIONAL', 0)} / "
         f"{confs.get('REFUTED', 0)} / {confs.get('DISPUTED', 0)}"],
        ["Personas con `1 RESN privacy`", str(len(privadas))],
        ["Personas raíz", raiz_txt],
        ["Fecha del archivo", datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")],
        [f"Tamaño de `{ged.name}`",
         f"{st.st_size / 1024:.0f} KB · {len(ged.read_text(encoding='utf-8').splitlines())} líneas"],
    ])

    # Puerta de fase
    errores = verificar(ged, fuentes)
    ok_verify = not errores
    gens = pf.generaciones(arbol, raiz)
    doc.h2("Puerta de fase")
    for fase in (1, 2, 3):
        crit = pf.evaluar(arbol, gens, fase, ok_verify)
        fallan = [t for ok, t in crit if not ok]
        veredicto = "PASA" if not fallan else f"NO PASA ({len(fallan)} criterio(s))"
        doc.h3(f"Fase {fase} — {pf.NOMBRE_FASE[fase]}: {veredicto}")
        doc.lista([f"[x] {t}" if ok else f"[ ] {t}" for ok, t in crit])

    # Cobertura por generación
    doc.h2("Cobertura por generación")
    filas = []
    for n in range(0, max(6, len(gens) - 1) + 1):
        s = pf.stats(gens, n)
        if n == 0:
            filas.append(["0", "1", "1", "—", "—", "—", "—", "—", "—"])
            continue
        just, inj = pf.huecos(arbol, gens, n)
        filas.append([str(n), str(s["slots"]), str(s["hallados"]), str(s["PROVEN"]),
                      str(s["PROBABLE"]), str(s["PROVISIONAL"]), str(s["DISPUTED"]),
                      _pct(s["PROVEN"], s["slots"]), f"{just}/{inj}"])
    doc.tabla(["Gen", "Puestos", "Hallados", "PROVEN", "PROBABLE", "PROVISIONAL", "DISPUTED",
               "% PROVEN", "Huecos (muro/sin)"], filas)

    # REFUTED
    doc.h2("Vínculos REFUTED (se conservan con su motivo)")
    def _motivo(nota: str) -> str:
        if publico and str(nota or "").strip().lower().startswith("privado:"):
            return "—"
        return nota or "—"

    ref = []
    for p in arbol.personas.values():
        if publico and p.id in privadas_set:
            continue
        for e in p.famc:
            if e.confianza == "REFUTED":
                ref.append([p.id, p.nombre, e.familia, ", ".join(e.fuentes) or "—",
                            _motivo(e.nota)])
    if ref:
        doc.tabla(["Persona", "Nombre", "Familia", "Fuentes", "Motivo"], ref)
    else:
        doc.p("Ninguno.")

    # DISPUTED: evidencia documentada en conflicto (no es REFUTED: aún no se decide)
    doc.h2("Vínculos DISPUTED (evidencia en conflicto, sin dirimir)")
    disp = []
    for p in arbol.personas.values():
        if publico and p.id in privadas_set:
            continue
        for e in p.famc:
            if e.confianza == "DISPUTED":
                disp.append([p.id, p.nombre, e.familia, ", ".join(e.fuentes) or "—",
                             e.base or "—", _motivo(e.nota)])
    if disp:
        doc.tabla(["Persona", "Nombre", "Familia", "Fuentes", "_BASIS", "Versiones en conflicto"],
                  disp)
    else:
        doc.p("Ninguno.")

    # Fuentes por tipo
    doc.h2("Fuentes por tipo")
    por_tipo = Counter(f.get("tipo", "") or "(sin tipo)" for f in fichas.values())
    filas = []
    for tipo, n in sorted(por_tipo.items()):
        con_cita = sum(1 for f in fichas.values() if f.get("tipo") == tipo and str(f.get("cita", "")).strip())
        con_trans = sum(1 for f in fichas.values() if f.get("tipo") == tipo and f.get("transcripcion"))
        filas.append([tipo, str(n), str(con_cita), str(con_trans)])
    doc.tabla(["Tipo", "Fuentes", "Con cita textual", "Con transcripción"], filas)

    # Cobertura negativa
    doc.h2("Búsquedas negativas abiertas")
    cob = _leer_json(base / "data" / "cobertura_busquedas.json")
    if cob and cob.get("busquedas"):
        abiertas = [b for b in cob["busquedas"]
                    if not str(b.get("estado", "")).lower().startswith("cerrada")]
        if abiertas:
            doc.tabla(["Id", "Fecha", "Personas", "Objetivo", "Estado"],
                      [[b.get("id", ""), b.get("fecha", ""), ", ".join(b.get("personas") or []),
                        b.get("objetivo", ""), b.get("estado", "")] for b in abiertas])
        else:
            doc.p("Ninguna abierta.")
        cerradas = len(cob["busquedas"]) - len(abiertas)
        doc.p(f"Total registradas: {len(cob['busquedas'])} ({cerradas} cerradas).")
    else:
        doc.p("Sin `data/cobertura_busquedas.json`.")

    # Preguntas abiertas
    doc.h2("Preguntas abiertas")
    ruta_preg = base / "investigacion" / "preguntas.md"
    preg = _preguntas(ruta_preg)
    if not ruta_preg.exists():
        doc.p("Sin `investigacion/preguntas.md`.")
    elif not preg:
        doc.p("Sin preguntas reconocibles (formato: `## Q-01 · … — `ESTADO`` o lista `- [ ] **…**`).")
    else:
        abiertas = [q for q in preg if q["abierta"]]
        if abiertas:
            doc.tabla(["Bloque", "Pregunta", "Estado"], [
                [q["bloque"] or "—",
                 (f"{q['id']} · {q['texto']}" if q["id"] else q["texto"]),
                 q["estado"]] for q in abiertas])
        else:
            doc.p("Ninguna abierta.")
        doc.p(f"Total en la cola: {len(preg)} "
              f"({len(preg) - sum(1 for q in preg if q['abierta'])} resueltas).")

    doc.p(f"_Fin del informe · verify.py: {'sin problemas' if ok_verify else f'{len(errores)} problema(s)'}._")
    return doc


# ----------------------------------------------------------------------------- fuentes
def generar_fuentes(base: Path, fuentes: Path | None = None, hoy: str | None = None,
                    publico: bool = False) -> Doc:
    hoy = hoy or date.today().isoformat()
    fuentes = fuentes or base / "data" / "fuentes.json"
    datos = _leer_json(fuentes) or {}
    fichas = datos.get("fuentes", {})
    if publico:
        ged = base / "data" / "arbol.ged"
        arbol = cargar(ged) if ged.exists() else None
        if arbol is not None:
            privadas = {p.id for p in arbol.personas.values() if privada(p)}
            visibles = _fuentes_visibles(ged, arbol, privadas)
            fichas = {sid: f for sid, f in fichas.items() if sid in visibles}
    orden = sorted(fichas, key=lambda s: int(re.sub(r"\D", "", s) or 0))
    doc = Doc("Anexo de fuentes", f"Generado por tools/reporte.py el {hoy} · {len(fichas)} fuente(s)")
    doc.p("Cada fuente lleva su número, la cita textual del registro y dónde está el original. "
          "Los demás informes citan estas fuentes por su número (#1, #2…).")
    for n, sid in enumerate(orden, 1):
        f = fichas[sid]
        doc.h3(f"#{n} · {sid} — {f.get('titulo', '')}")
        lineas = [f"Tipo: {f.get('tipo', '') or '(sin tipo)'}"]
        if f.get("archivo"):
            lineas.append(f"Archivo: {f['archivo']}")
        if f.get("paginas"):
            lineas.append(f"Páginas: {f['paginas']}")
        if f.get("url"):
            lineas.append(f"URL: {f['url']}")
        if f.get("consultado"):
            lineas.append(f"Consultado: {f['consultado']}")
        if f.get("transcripcion") and not publico:
            lineas.append(f"Transcripción: {f['transcripcion']}")
        doc.p(" · ".join(lineas))
        if str(f.get("cita", "")).strip():
            doc.cita(str(f["cita"]))
        nota_f = str(f.get("nota", ""))
        if nota_f.strip() and not (publico and nota_f.strip().lower().startswith("privado:")):
            doc.p(f"Nota: {nota_f}")
    return doc


# ----------------------------------------------------------------------------- persona
class PrivadaError(Exception):
    """Se pidió un informe público de una persona con `1 RESN privacy`."""


def _numeracion(fichas: dict) -> dict[str, int]:
    """Número de cita de cada fuente, igual que en el anexo `fuentes` (#1, #2…)."""
    orden = sorted(fichas, key=lambda s: int(re.sub(r"\D", "", s) or 0))
    return {sid: n for n, sid in enumerate(orden, 1)}


def _cita_fuentes(ids: list[str], num: dict[str, int], fichas: dict) -> str:
    if not ids:
        return "sin fuente"
    partes = []
    for s in ids:
        if s in num:
            partes.append(f"#{num[s]} ({s})")
        else:
            partes.append(f"{s} (no declarada)")
    return ", ".join(partes)


def _nombre_publico(p) -> str:
    return f"{p.nombre} ({p.id})"


def generar_persona(base: Path, pid: str, ged: Path | None = None, fuentes: Path | None = None,
                    publico: bool = False, hoy: str | None = None) -> Doc:
    """Dossier de una persona. En modo `publico` redacta como `exportar_publico.py`:
    no aparecen personas `RESN privacy`, ni notas `privado:`, y la persona consultada no
    puede ser privada (`PrivadaError`)."""
    hoy = hoy or date.today().isoformat()
    ged = ged or base / "data" / "arbol.ged"
    fuentes = fuentes or base / "data" / "fuentes.json"
    arbol = cargar(ged)
    datos_f = _leer_json(fuentes) or {}
    fichas = datos_f.get("fuentes", {})
    num = _numeracion(fichas)
    if pid not in arbol.personas:
        raise KeyError(pid)
    p = arbol.personas[pid]
    if publico and privada(p):
        raise PrivadaError(f"{pid} está marcada `1 RESN privacy`")

    def visible(x) -> bool:
        return (not publico) or (not privada(x))

    edicion = "edición pública (sin personas privadas)" if publico else "edición privada — uso local"
    doc = Doc(f"Dossier: {p.nombre}", f"{p.id} · {edicion} · generado el {hoy} por tools/reporte.py")
    if privada(p) and not publico:
        doc.p("**Aviso:** esta persona lleva `1 RESN privacy` (viva o no publicable). "
              "No compartir fuera del ámbito privado.")

    # Datos
    doc.h2("Datos")
    filas = [["Nombre", p.nombre], ["Sexo", p.sexo or "—"]]
    if p.nacimiento:
        filas.append(["Nacimiento", p.nacimiento])
    if p.defuncion:
        filas.append(["Defunción", p.defuncion])
    if not p.nacimiento and not p.defuncion:
        filas.append(["Fechas", "sin fechas de nacimiento ni defunción en el árbol"])
    if privada(p):
        filas.append(["Restricción", "`1 RESN privacy`"])
    doc.tabla(["Campo", "Valor"], filas)

    # Cronología
    eventos = []
    if p.nacimiento:
        eventos.append((p.nacimiento, "Nacimiento"))
    for fid in p.fams:
        fam = arbol.familias.get(fid)
        if fam and fam.matrimonio:
            otro = fam.mujer if fam.marido == pid else fam.marido
            otro_p = arbol.personas.get(otro) if otro else None
            if otro_p and visible(otro_p):
                eventos.append((fam.matrimonio, f"Matrimonio con {otro_p.nombre} ({otro_p.id})"))
    for ev in p.eventos:
        hecho = ev.etiqueta or ev.tipo
        if ev.lugar:
            hecho += f" — {ev.lugar}"
        if ev.fuentes:
            hecho += f" ({', '.join(ev.fuentes)})"
        eventos.append((ev.fecha or "s. f.", hecho))
    if p.defuncion:
        eventos.append((p.defuncion, "Defunción"))
    if eventos:
        doc.h2("Cronología")
        doc.tabla(["Fecha", "Hecho"], [[a, b] for a, b in sorted(eventos)])

    # Padres
    doc.h2("Padres")
    filas = []
    refutados = []
    for e in p.famc:
        fam = arbol.familias.get(e.familia)
        nivel = e.confianza or "SIN_CONF"
        fuentes_txt = _cita_fuentes(e.fuentes, num, fichas)
        if e.confianza == "REFUTED":
            refutados.append((e.familia, e.fuentes, e.nota or "—"))
            continue
        if not fam:
            filas.append(["—", f"familia {e.familia} no existe en el árbol", nivel, fuentes_txt])
            continue
        for rol, quien in (("Padre", fam.marido), ("Madre", fam.mujer)):
            if not quien:
                continue
            otro = arbol.personas.get(quien)
            if not otro:
                filas.append([rol, f"{quien} (no está en el árbol)", nivel, fuentes_txt])
            elif visible(otro):
                filas.append([rol, _nombre_publico(otro), nivel, fuentes_txt])
    if filas:
        doc.tabla(["Rol", "Persona", "Nivel del vínculo", "Fuentes"], filas)
    elif p.famc and publico:
        doc.p("Sin padres visibles en esta edición pública.")
    elif p.famc:
        doc.p("Sin padres activos: el vínculo con la familia es `REFUTED` (ver más abajo).")
    else:
        doc.p("Sin vínculo de padres (FAMC) en el árbol.")

    # Cónyuges y matrimonios
    doc.h2("Matrimonios y cónyuge")
    filas = []
    for fid in p.fams:
        fam = arbol.familias.get(fid)
        if not fam:
            filas.append([fid, "familia inexistente en el árbol", "—", "—"])
            continue
        otro = fam.mujer if fam.marido == pid else fam.marido
        otro_p = arbol.personas.get(otro) if otro else None
        if otro_p is None:
            filas.append([fid, f"{otro or '—'} (no está en el árbol)", fam.matrimonio or "—", "—"])
        elif visible(otro_p):
            filas.append([fid, _nombre_publico(otro_p), fam.matrimonio or "s. f.", "—"])
    if filas:
        doc.tabla(["Familia", "Cónyuge", "Matrimonio", "Notas"], filas)
    else:
        doc.p("Sin matrimonios registrados en el árbol.")

    # Hijos
    doc.h2("Hijos")
    filas = []
    for fid in p.fams:
        fam = arbol.familias.get(fid)
        if not fam:
            continue
        for cid in fam.hijos:
            h = arbol.personas.get(cid)
            if not h:
                filas.append([f"{cid} (no está en el árbol)", "—", "—", "—"])
                continue
            if not visible(h):
                continue
            e = next((x for x in h.famc if x.familia == fid), None)
            nivel = (e.confianza if e and e.confianza else "SIN_CONF") if e else "sin FAMC"
            f_txt = _cita_fuentes(e.fuentes if e else [], num, fichas)
            filas.append([_nombre_publico(h), h.nacimiento or "—", nivel, f_txt])
    if filas:
        doc.tabla(["Hijo/a", "Nacimiento", "Nivel del vínculo", "Fuentes"], filas)
    else:
        doc.p("Sin hijos visibles en el árbol.")

    # Fuentes citadas
    citadas: list[str] = []
    for s in list(p.fuentes):
        if s not in citadas:
            citadas.append(s)
    for e in p.famc:
        for s in e.fuentes:
            if s not in citadas:
                citadas.append(s)
    for fid in p.fams:
        fam = arbol.familias.get(fid)
        for cid in (fam.hijos if fam else []):
            h = arbol.personas.get(cid)
            if not h or not visible(h):
                continue
            for e in h.famc:
                if e.familia == fid:
                    for s in e.fuentes:
                        if s not in citadas:
                            citadas.append(s)
    doc.h2("Fuentes citadas")
    if not citadas:
        doc.p("Sin fuentes citadas.")
    else:
        citadas.sort(key=lambda s: num.get(s, 9999))
        for s in citadas:
            f = fichas.get(s)
            if not f:
                doc.p(f"- {s}: fuente no declarada en fuentes.json")
                continue
            cab = f"**#{num[s]} · {s}** — {f.get('titulo', '')} ({f.get('tipo', 'sin tipo')})"
            doc.p(cab)
            if f.get("archivo"):
                doc.p(f"Archivo: {f['archivo']}" + (f" · {f['paginas']}" if f.get("paginas") else "")
                      + (f" · consultado {f['consultado']}" if f.get("consultado") else ""))
            if str(f.get("cita", "")).strip():
                doc.cita(str(f["cita"]))
            else:
                doc.p("_Sin cita textual._")
        doc.p("El anexo completo de fuentes se genera con `python tools/reporte.py fuentes`.")

    # REFUTED
    doc.h2("Vínculos REFUTED que la tocan")
    if refutados:
        doc.tabla(["Familia", "Fuentes", "Motivo"],
                  [[fid, _cita_fuentes(fu, num, fichas), nota] for fid, fu, nota in refutados])
    else:
        doc.p("Ninguno.")

    # Notas
    notas = [n for n in (p.notas or ([p.nota] if p.nota else []))
             if n and not (publico and n.strip().lower().startswith("privado:"))]
    doc.h2("Notas")
    if notas:
        for n in notas:
            doc.p(n)
    else:
        doc.p("Sin notas.")

    doc.p(f"_Fin del dossier · {edicion}._")
    return doc



# ----------------------------------------------------------------------------- rama
def _detalle(arbol, raiz_id: str, max_gen: int = pf.MAX_GEN) -> list[dict]:
    """niveles[n][pid] = {hijo, familia, confianza, fuentes, rol} — el enlace que trajo a
    ese antepasado desde su hijo en el nivel n-1. niveles[0] = {raiz_id: None}."""
    niveles: list[dict] = [{raiz_id: None}]
    for _ in range(max_gen):
        sig: dict = {}
        for child in niveles[-1]:
            for e in arbol.personas[child].famc:
                if e.confianza == "REFUTED":
                    continue
                fam = arbol.familias.get(e.familia)
                if not fam:
                    continue
                for rol, padre in (("Padre", fam.marido), ("Madre", fam.mujer)):
                    if padre and padre in arbol.personas and padre not in sig:
                        sig[padre] = {"hijo": child, "familia": e.familia,
                                      "confianza": e.confianza or "SIN_CONF",
                                      "fuentes": list(e.fuentes), "rol": rol}
        if not sig:
            break
        niveles.append(sig)
    return niveles


def _frontera(gens: list[dict[str, str]]) -> int:
    """Mayor n tal que las generaciones 1..n tienen todos sus puestos en PROVEN."""
    frontera = 0
    for k in range(1, len(gens)):
        s = pf.stats(gens, k)
        if s["hallados"] < s["slots"] or s["PROVEN"] < s["slots"]:
            break
        frontera = k
    return frontera


def generar_rama(base: Path, raiz: str | None = None, ged: Path | None = None,
                 fuentes: Path | None = None, hasta: int | None = None,
                 publico: bool = False, hoy: str | None = None) -> Doc:
    """Informe de línea directa desde `raiz` (por defecto `data/raiz.txt`)."""
    hoy = hoy or date.today().isoformat()
    ged = ged or base / "data" / "arbol.ged"
    fuentes = fuentes or base / "data" / "fuentes.json"
    arbol = cargar(ged)
    fichas = (_leer_json(fuentes) or {}).get("fuentes", {})
    num = _numeracion(fichas)
    if raiz is None:
        f = ged.parent / "raiz.txt"
        raiz = f.read_text(encoding="utf-8").strip() if f.exists() else None
    if not raiz or raiz not in arbol.personas:
        raise KeyError(raiz or "(sin raíz)")
    p_raiz = arbol.personas[raiz]
    if publico and privada(p_raiz):
        raise PrivadaError(f"{raiz} está marcada `1 RESN privacy`")

    def visible(x) -> bool:
        return (not publico) or (not privada(x))

    def fechas(per) -> str:
        if not per.nacimiento and not per.defuncion:
            return "—"
        return f"{per.nacimiento or '?'} – {per.defuncion or '?'}"

    edicion = "edición pública (sin personas privadas)" if publico else "edición privada — uso local"
    doc = Doc("Informe de línea directa",
              f"{p_raiz.nombre} ({raiz}) · {edicion} · generado el {hoy} por tools/reporte.py")
    if privada(p_raiz) and not publico:
        doc.p("**Aviso:** la raíz lleva `1 RESN privacy` (viva o no publicable). "
              "No compartir fuera del ámbito privado.")

    niveles = _detalle(arbol, raiz)
    gens_full = pf.generaciones(arbol, raiz)
    if hasta is not None:
        if hasta < 0:
            raise ValueError("--hasta debe ser >= 0")
        niveles = niveles[: hasta + 1]
        gens = gens_full[: hasta + 1]
    else:
        gens = gens_full
    errores = verificar(ged, fuentes)
    ok_verify = not errores

    # 1. Cadena directa
    doc.h2("Cadena directa")
    if len(niveles) == 1:
        doc.p("Sin antepasados en el árbol.")
    for n in range(1, len(niveles)):
        doc.h3(f"Generación {n} — {len(niveles[n])} de {2 ** n} puesto(s)")
        filas = []
        for pid, d in niveles[n].items():
            per = arbol.personas[pid]
            if not visible(per):
                continue
            hijo = arbol.personas.get(d["hijo"])
            pos = (f"{d['rol']} de {_nombre_publico(hijo)}" if hijo and visible(hijo)
                   else f"{d['rol']} de una persona privada")
            filas.append([pos, _nombre_publico(per), fechas(per), d["confianza"],
                          _cita_fuentes(d["fuentes"], num, fichas)])
        if filas:
            doc.tabla(["Posición", "Persona", "Fechas", "Nivel", "Fuentes"], filas)
        else:
            doc.p("Sin antepasados visibles en esta edición.")

    # 2. Cobertura
    doc.h2("Cobertura por generación")
    filas = []
    for n in range(0, len(gens)):
        s = pf.stats(gens, n)
        if n == 0:
            filas.append(["0", "1", "1", "—", "—", "—", "—", "—", "—"])
            continue
        just, inj = pf.huecos(arbol, gens, n)
        filas.append([str(n), str(s["slots"]), str(s["hallados"]), str(s["PROVEN"]),
                      str(s["PROBABLE"]), str(s["PROVISIONAL"]), str(s["DISPUTED"]),
                      _pct(s["PROVEN"], s["slots"]), f"{just}/{inj}"])
    doc.tabla(["Gen", "Puestos", "Hallados", "PROVEN", "PROBABLE", "PROVISIONAL", "DISPUTED",
               "% PROVEN", "Huecos (muro/sin)"], filas)

    # 3. Frontera PROVEN y puerta de fase
    doc.h2("Frontera PROVEN y puerta de fase")
    fr = _frontera(gens_full)
    if fr >= 1:
        doc.p(f"Frontera PROVEN: **generación {fr}** — las generaciones 1–{fr} están completas "
              f"y al 100 % `PROVEN`.")
    else:
        doc.p("Frontera PROVEN: **generación 0** — la generación 1 no está completa en `PROVEN`.")
    s_sig = pf.stats(gens_full, fr + 1)
    doc.p(f"Siguiente puesto por probar (generación {fr + 1}): {s_sig['PROVEN']}/{s_sig['slots']} "
          f"`PROVEN`, {s_sig['hallados']} hallado(s).")
    filas_pf, primera_fallada = [], None
    for fase in (1, 2, 3):
        crit = pf.evaluar(arbol, gens_full, fase, ok_verify)
        fallan = [t for ok, t in crit if not ok]
        filas_pf.append([f"Fase {fase} — {pf.NOMBRE_FASE[fase]}",
                         "PASA" if not fallan else f"NO PASA ({len(fallan)} criterio(s))"])
        if fallan and primera_fallada is None:
            primera_fallada = (fase, crit)
    doc.tabla(["Fase", "Veredicto"], filas_pf)
    if primera_fallada:
        fase, crit = primera_fallada
        doc.p(f"Criterios de la siguiente puerta (Fase {fase}):")
        doc.lista([f"[x] {t}" if ok else f"[ ] {t}" for ok, t in crit])
    else:
        doc.p("Las tres fases de la puerta se cumplen.")
    if not ok_verify:
        doc.p(f"`verify.py` no está en verde: {len(errores)} problema(s).")

    # 4. Muros declarados
    doc.h2("Muros declarados")
    filas = []
    for n in range(1, len(niveles)):
        for pid in niveles[n]:
            per = arbol.personas[pid]
            if pf.es_muro(per) and visible(per):
                filas.append([str(n), _nombre_publico(per), per.nota])
    if filas:
        doc.tabla(["Generación", "Persona", "Nota (motivo y búsqueda de control)"], filas)
    else:
        doc.p("Ninguno.")

    # 5. Búsquedas negativas de la línea
    doc.h2("Búsquedas negativas de la línea")
    pids_linea = {pid.strip("@") for niv in niveles for pid in niv}
    cob = _leer_json(base / "data" / "cobertura_busquedas.json")
    if not cob or not cob.get("busquedas"):
        doc.p("Sin `data/cobertura_busquedas.json`.")
    else:
        rel = [b for b in cob["busquedas"]
               if {str(x).strip("@") for x in (b.get("personas") or [])} & pids_linea]
        if not rel:
            doc.p("Sin búsquedas negativas registradas para los antepasados de esta línea.")
        for b in rel:
            doc.h3(f"{b.get('id', '')} — {b.get('objetivo', '')}")
            doc.p(f"Fecha: {b.get('fecha', '—')} · Personas: {', '.join(b.get('personas') or [])} "
                  f"· Estado: {b.get('estado', '—')}")
            if b.get("archivo"):
                doc.p(f"Archivo: {b['archivo']}")
            doc.p(f"Resultado: {b.get('resultado', '—')}")
            doc.p(f"Control: {b.get('control', '—')}")
            consultas = b.get("consultas") or []
            if consultas:
                doc.lista([str(c) for c in consultas])

    # 6. Preguntas abiertas
    doc.h2("Preguntas abiertas de la cola")
    ruta_preg = base / "investigacion" / "preguntas.md"
    preg = _preguntas(ruta_preg)
    if not ruta_preg.exists():
        doc.p("Sin `investigacion/preguntas.md`.")
    elif not preg:
        doc.p("Sin preguntas reconocibles.")
    else:
        abiertas = [q for q in preg if q["abierta"]]
        if abiertas:
            doc.tabla(["Bloque", "Pregunta", "Estado"], [
                [q["bloque"] or "—",
                 (f"{q['id']} · {q['texto']}" if q["id"] else q["texto"]),
                 q["estado"]] for q in abiertas])
        else:
            doc.p("Ninguna abierta.")
        doc.p(f"Total en la cola: {len(preg)} "
              f"({len(preg) - len(abiertas)} resueltas).")

    # 7. Conflictos REFUTED de la línea
    doc.h2("Vínculos REFUTED en la línea")
    refs = []
    for niv in niveles:
        for pid in niv:
            per = arbol.personas[pid]
            for e in per.famc:
                if e.confianza == "REFUTED":
                    refs.append([_nombre_publico(per), e.familia,
                                 _cita_fuentes(e.fuentes, num, fichas), e.nota or "—"])
    if refs:
        doc.tabla(["Persona", "Familia", "Fuentes", "Motivo"], refs)
    else:
        doc.p("Ninguno.")

    doc.p(f"_Fin del informe · {edicion} · verify.py: "
          f"{'sin problemas' if ok_verify else f'{len(errores)} problema(s)'}._")
    return doc


# ----------------------------------------------------------------------------- PDF
def _navegador() -> str | None:
    """Ruta a Edge/Chrome si está instalado (para `--pdf`), o None."""
    import shutil
    for nombre in ("msedge", "microsoft-edge", "google-chrome", "google-chrome-stable",
                   "chromium", "chromium-browser", "chrome"):
        ruta = shutil.which(nombre)
        if ruta:
            return ruta
    for c in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"):
        if Path(c).exists():
            return c
    return None


def exportar_pdf(html_path: Path, pdf_path: Path) -> tuple[bool, str]:
    """Convierte un HTML a PDF con Edge/Chrome headless (`--print-to-pdf`). Opcional:
    si no hay navegador, devuelve (False, motivo) y el HTML queda listo para imprimir."""
    import subprocess
    import tempfile
    import time
    exe = _navegador()
    if not exe:
        return False, "no se encontró Edge/Chrome (el HTML queda listo para imprimir a mano)"
    uri = Path(html_path).resolve().as_uri()
    perfil = tempfile.mkdtemp(prefix="reporte-pdf-")   # perfil propio: no choca con el navegador abierto
    extra = ["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []  # CI/root
    try:
        for modo in ("--headless=new", "--headless"):
            pdf_path.unlink(missing_ok=True)
            try:
                # En Windows el lanzador devuelve el control antes de escribir el PDF: se sondea.
                subprocess.run(
                    [exe, modo, "--disable-gpu", "--no-first-run", "--disable-extensions",
                     *extra, f"--user-data-dir={perfil}", "--no-pdf-header-footer",
                     f"--print-to-pdf={pdf_path}", uri],
                    capture_output=True, text=True, timeout=90,
                )
            except Exception as e:  # noqa: BLE001
                return False, f"error llamando al navegador: {e}"
            limite = time.time() + 30
            while time.time() < limite:
                if pdf_path.exists() and pdf_path.stat().st_size > 0:
                    return True, str(pdf_path)
                time.sleep(0.25)
    finally:
        import shutil
        shutil.rmtree(perfil, ignore_errors=True)
    return False, "el navegador no generó el PDF (se intentó --headless=new y --headless)"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Informes legibles: estado, fuentes, persona y rama.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nombre in ("estado", "fuentes", "persona", "rama"):
        p = sub.add_parser(nombre)
        p.add_argument("--base", default=str(RAIZ))
        p.add_argument("--ged", default=None)
        p.add_argument("--fuentes", default=None)
        p.add_argument("--raiz", default=None)
        p.add_argument("--formato", choices=("md", "html", "todos"), default="md")
        p.add_argument("--salida", default=None)
        p.add_argument("--fecha", default=None)
        if nombre in ("estado", "fuentes"):
            p.add_argument("--publico", action="store_true",
                           help="edición pública: sin raíz RESN, fuentes solo privadas ni notas privadas")
        if nombre == "persona":
            p.add_argument("pid", help="ID de la persona, p. ej. @I6@")
            p.add_argument("--publico", action="store_true",
                           help="edición pública: sin personas RESN ni notas privadas")
        if nombre == "rama":
            p.add_argument("--hasta", type=int, default=None,
                           help="número máximo de generaciones hacia arriba (por defecto todas)")
            p.add_argument("--publico", action="store_true",
                           help="edición pública: sin personas RESN ni notas privadas")
            p.add_argument("--pdf", action="store_true",
                           help="además del HTML, intenta generar PDF con Edge/Chrome headless (opcional)")
    a = ap.parse_args(argv)
    base = Path(a.base)
    salida = Path(a.salida) if a.salida else base / "informes"
    ged = Path(a.ged) if a.ged else None
    fuentes = Path(a.fuentes) if a.fuentes else None
    formato = a.formato
    if a.cmd == "estado":
        doc = generar_estado(base, ged, fuentes, a.raiz, a.fecha, publico=a.publico)
        nombre = "estado" + ("-publico" if a.publico else "")
    elif a.cmd == "fuentes":
        doc = generar_fuentes(base, fuentes, a.fecha, publico=a.publico)
        nombre = "fuentes" + ("-publico" if a.publico else "")
    elif a.cmd == "persona":
        try:
            doc = generar_persona(base, a.pid, ged, fuentes, publico=a.publico, hoy=a.fecha)
        except KeyError:
            print(f"No existe la persona {a.pid} en el árbol", file=sys.stderr)
            return 1
        except PrivadaError as e:
            print(f"No se genera el dossier público: {e}", file=sys.stderr)
            return 2
        nombre = "persona-" + re.sub(r"\W", "", a.pid.lower()) + ("-publico" if a.publico else "")
    else:  # rama
        raiz_arg = a.raiz
        if raiz_arg is None:
            f = (ged.parent if ged else base / "data") / "raiz.txt"
            raiz_arg = f.read_text(encoding="utf-8").strip() if f.exists() else None
        try:
            doc = generar_rama(base, a.raiz, ged, fuentes, hasta=a.hasta,
                               publico=a.publico, hoy=a.fecha)
        except KeyError as e:
            print(f"Sin raíz válida ({e}); indica --raiz @I1@ o crea data/raiz.txt",
                  file=sys.stderr)
            return 1
        except PrivadaError as e:
            print(f"No se genera el informe público: {e}", file=sys.stderr)
            return 2
        if a.pdf:
            formato = "todos" if formato == "md" else formato
        nombre = "rama-" + re.sub(r"\W", "", (raiz_arg or "raiz").lower()) + (
            "-publico" if a.publico else "")
    rutas = _guardar(doc, salida, nombre, formato)
    for r in rutas:
        print(f"escrito: {r}")
    if a.cmd == "rama" and a.pdf:
        html_path = next((r for r in rutas if r.suffix == ".html"), None) or (salida / f"{nombre}.html")
        if not html_path.exists():
            _guardar(doc, salida, nombre, "html")
        ok, msg = exportar_pdf(html_path, salida / f"{nombre}.pdf")
        if ok:
            print(f"escrito: {msg}")
        else:
            print(f"· sin PDF: {msg}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
