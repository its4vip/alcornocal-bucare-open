"""Informes legibles para la familia: diagnóstico de estado y anexo de fuentes.

Uso:
    python tools/reporte.py estado  [--formato md|html|todos] [--salida DIR]
    python tools/reporte.py fuentes [--formato md|html|todos] [--salida DIR]

- `estado`   situación del árbol: conteos, puerta de fase (las tres fases), tabla de
             cobertura por generación, vínculos REFUTED con su motivo, fuentes por tipo,
             búsquedas negativas abiertas y preguntas abiertas.
- `fuentes`  anexo bibliográfico numerado: cada fuente con su cita textual, dónde está el
             original (`archivo`), páginas, fecha de consulta y enlace a su transcripción.

Salida: `informes/estado.md|html`, `informes/fuentes.md|html` (carpeta `--salida`; por
defecto `informes/` en la raíz del repo, ignorada por Git). `--formato` por defecto `md`.

Solo biblioteca estándar. El HTML es autocontenido, con CSS de impresión, sin recursos
remotos: se abre en el navegador y se imprime a PDF desde ahí.
"""
from __future__ import annotations

import argparse
import html as _html
import json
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
def generar_estado(base: Path, ged: Path | None = None, fuentes: Path | None = None,
                   raiz: str | None = None, hoy: str | None = None) -> Doc:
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
    st = ged.stat()
    doc.h2("Resumen")
    doc.tabla(["Métrica", "Valor"], [
        ["Personas", str(len(arbol.personas))],
        ["Familias", str(len(arbol.familias))],
        ["Fuentes", str(len(fichas))],
        ["Vínculos hijo→familia", str(sum(confs.values()))],
        ["· PROVEN / PROBABLE / PROVISIONAL / REFUTED",
         f"{confs.get('PROVEN', 0)} / {confs.get('PROBABLE', 0)} / {confs.get('PROVISIONAL', 0)} / {confs.get('REFUTED', 0)}"],
        ["Personas con `1 RESN privacy`", str(len(privadas))],
        ["Personas raíz", f"{raiz} — {arbol.personas[raiz].nombre}"],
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
            filas.append(["0", "1", "1", "—", "—", "—", "—", "—"])
            continue
        just, inj = pf.huecos(arbol, gens, n)
        filas.append([str(n), str(s["slots"]), str(s["hallados"]), str(s["PROVEN"]),
                      str(s["PROBABLE"]), str(s["PROVISIONAL"]),
                      _pct(s["PROVEN"], s["slots"]), f"{just}/{inj}"])
    doc.tabla(["Gen", "Puestos", "Hallados", "PROVEN", "PROBABLE", "PROVISIONAL", "% PROVEN",
               "Huecos (muro/sin)"], filas)

    # REFUTED
    doc.h2("Vínculos REFUTED (se conservan con su motivo)")
    ref = []
    for p in arbol.personas.values():
        for e in p.famc:
            if e.confianza == "REFUTED":
                ref.append([p.id, p.nombre, e.familia, ", ".join(e.fuentes) or "—", e.nota or "—"])
    if ref:
        doc.tabla(["Persona", "Nombre", "Familia", "Fuentes", "Motivo"], ref)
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
def generar_fuentes(base: Path, fuentes: Path | None = None, hoy: str | None = None) -> Doc:
    hoy = hoy or date.today().isoformat()
    fuentes = fuentes or base / "data" / "fuentes.json"
    datos = _leer_json(fuentes) or {}
    fichas = datos.get("fuentes", {})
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
        if f.get("transcripcion"):
            lineas.append(f"Transcripción: {f['transcripcion']}")
        doc.p(" · ".join(lineas))
        if str(f.get("cita", "")).strip():
            doc.cita(str(f["cita"]))
        if str(f.get("nota", "")).strip():
            doc.p(f"Nota: {f['nota']}")
    return doc


# ----------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Informes legibles: estado y anexo de fuentes.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nombre in ("estado", "fuentes"):
        p = sub.add_parser(nombre)
        p.add_argument("--base", default=str(RAIZ))
        p.add_argument("--ged", default=None)
        p.add_argument("--fuentes", default=None)
        p.add_argument("--raiz", default=None)
        p.add_argument("--formato", choices=("md", "html", "todos"), default="md")
        p.add_argument("--salida", default=None)
        p.add_argument("--fecha", default=None)
    a = ap.parse_args(argv)
    base = Path(a.base)
    salida = Path(a.salida) if a.salida else base / "informes"
    if a.cmd == "estado":
        doc = generar_estado(base, Path(a.ged) if a.ged else None,
                             Path(a.fuentes) if a.fuentes else None, a.raiz, a.fecha)
    else:
        doc = generar_fuentes(base, Path(a.fuentes) if a.fuentes else None, a.fecha)
    rutas = _guardar(doc, salida, a.cmd, a.formato)
    for r in rutas:
        print(f"escrito: {r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
