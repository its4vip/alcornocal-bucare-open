"""Transcribe un anexo (PDF en `acopio/`, no versionado) → `data/transcripciones/S<n>.md`.

Uso:
    python tools/transcribir_anexos.py --fuente S2 --pdf acopio/anexo.pdf
    python tools/transcribir_anexos.py --fuente S2 --pdf acopio/anexo.pdf --paginas 3-5
    python tools/transcribir_anexos.py --fuente S3 --pdf acopio/manuscrito.pdf --manuscrito

Qué hace:
  - **Capa de texto** del PDF si existe: usa PyMuPDF (`pymupdf`) si está instalado; si no,
    `pdftotext` (poppler-utils). Si no hay ninguno de los dos, sale 2 con instrucciones.
  - Página **escaneada** (sin texto): con `--ocr` y `pytesseract` + `tesseract` (y PyMuPDF
    para rasterizar) se hace OCR; si no, la página se marca «escaneo (sin texto)» y NO se
    rellena.
  - **Manuscritos** (`--manuscrito`): todas las páginas se marcan «manuscrito (requiere
    lectura humana)»; no se intenta OCR. La lectura humana lo dudoso lo marca `[?]`.
  - Escribe cabecera (fuente, tipo, archivo, páginas, original, calidad, método) y un
    bloque `## Página N · método` por página. Sin `--forzar` no pisa una transcripción que
    ya exista (puede llevar trabajo humano).
  - El núcleo es solo biblioteca estándar; las dependencias de lectura son opcionales y se
    detectan al vuelo.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CALIDADES_VALIDAS = ("Buena", "Aceptable", "Regular", "Mala")


class SinHerramienta(RuntimeError):
    """No hay con qué leer el PDF (ni PyMuPDF ni pdftotext, o falta tesseract para OCR)."""


def rango(texto: str) -> tuple[int, int]:
    """'3' → (3, 3); '3-5' → (3, 5)."""
    m = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+)\s*)?", texto or "")
    if not m:
        raise ValueError(f"rango de páginas inválido: {texto!r} (usa 'N' o 'A-B')")
    a = int(m.group(1))
    b = int(m.group(2) or a)
    if a < 1 or b < a:
        raise ValueError(f"rango de páginas inválido: {texto!r}")
    return a, b


def herramientas_texto() -> list[str]:
    """['pymupdf'] y/o ['pdftotext'] según lo que haya en el sistema."""
    hay = []
    try:
        import pymupdf  # noqa: F401
        hay.append("pymupdf")
    except Exception:  # noqa: BLE001
        pass
    if shutil.which("pdftotext"):
        hay.append("pdftotext")
    return hay


def _texto_pymupdf(pdf: Path, nums: list[int]) -> dict[int, str]:
    import pymupdf
    doc = pymupdf.open(str(pdf))
    return {n: (doc[n - 1].get_text() if 1 <= n <= len(doc) else "") for n in nums}


def _texto_pdftotext(pdf: Path, nums: list[int]) -> dict[int, str]:
    salida: dict[int, str] = {}
    for n in nums:
        r = subprocess.run(["pdftotext", "-layout", "-f", str(n), "-l", str(n), str(pdf), "-"],
                           capture_output=True, text=True, timeout=120)
        salida[n] = r.stdout if r.returncode == 0 else ""
    return salida


def leer_capa_texto(pdf: Path, nums: list[int]) -> dict[int, str]:
    """{página: texto} por la capa de texto del PDF. Lanza SinHerramienta si no hay lector."""
    if not pdf.exists():
        raise FileNotFoundError(f"no existe el PDF: {pdf}")
    hay = herramientas_texto()
    if "pymupdf" in hay:
        return _texto_pymupdf(pdf, nums)
    if "pdftotext" in hay:
        return _texto_pdftotext(pdf, nums)
    raise SinHerramienta(
        "no hay lector de PDF: instala PyMuPDF (`pip install pymupdf`) o poppler-utils "
        "(`pdftotext`). El núcleo del repositorio no depende de ellos."
    )


def ocr_disponible() -> bool:
    if "pymupdf" not in herramientas_texto():
        return False
    if not shutil.which("tesseract"):
        return False
    try:
        import pytesseract  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def ocr_paginas(pdf: Path, nums: list[int], idioma: str = "spa+eng") -> dict[int, str]:
    """OCR opcional (PyMuPDF + pytesseract + tesseract). Lanza SinHerramienta si falta algo."""
    if not ocr_disponible():
        raise SinHerramienta(
            "OCR no disponible: requiere PyMuPDF + pytesseract + el binario `tesseract` "
            "(con el idioma `spa`). Sin OCR, la página queda como «escaneo (sin texto)»."
        )
    import pymupdf
    import pytesseract
    from PIL import Image  # noqa: F401  (pytesseract lo necesita)
    import io
    doc = pymupdf.open(str(pdf))
    salida: dict[int, str] = {}
    for n in nums:
        if not (1 <= n <= len(doc)):
            salida[n] = ""
            continue
        pix = doc[n - 1].get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        salida[n] = pytesseract.image_to_string(img, lang=idioma)
    return salida


def escribir_transcripcion(destino: Path, sid: str, titulo: str, tipo: str, archivo: str,
                           pdf_rel: str, paginas_txt: str, calidad: str,
                           bloques: list[tuple[int, str, str]], metodo: str = "") -> Path:
    """Escribe el Markdown de la transcripción. `bloques` = [(página, método, texto)]."""
    if calidad not in CALIDADES_VALIDAS:
        raise ValueError(f"calidad inválida: {calidad!r} (usa {'/'.join(CALIDADES_VALIDAS)})")
    lineas = [
        f"# {sid} — {titulo}",
        "",
        f"- Fuente: `@{sid}@` · tipo `{tipo or 'sin tipo'}`",
        f"- Archivo: {archivo or '—'}",
        f"- Páginas del PDF: {paginas_txt}",
        f"- Original: `{pdf_rel}`",
        f"- Calidad de lectura: {calidad}",
        f"- Método: {metodo or 'transcripción automática'} · {date.today().isoformat()}",
        "",
        "> Transcripción automática del anexo. Lo dudoso se marca `[?]`; los manuscritos los",
        "> lee una persona (el visor avisa). No sustituye al original en `acopio/`.",
        "",
    ]
    for n, met, texto in bloques:
        lineas += [f"## Página {n} · {met}", "", (texto or "_(sin texto reconocido)_").strip(), ""]
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    return destino


# --- parser (lo usa también render_visor.py) -------------------------------------------
def leer_transcripcion(ruta: Path) -> dict:
    """Lee `data/transcripciones/S<n>.md` → {'titulo', 'meta', 'paginas': {n: {metodo, texto}}}."""
    texto = ruta.read_text(encoding="utf-8")
    lineas = texto.splitlines()
    titulo = lineas[0].lstrip("# ").strip() if lineas else ruta.stem
    meta: dict[str, str] = {}
    for ln in lineas[:10]:
        m = re.match(r"^- ([^:]+):\s*(.*)$", ln)
        if m:
            meta[m.group(1).strip()] = m.group(2).strip()
    paginas: dict[int, dict] = {}
    actual: int | None = None
    metodo, buf = "", []
    for ln in lineas:
        m = re.match(r"^## Página (\d+) · (.+)$", ln)
        if m:
            if actual is not None:
                paginas[actual] = {"metodo": metodo, "texto": "\n".join(buf).strip()}
            actual, metodo, buf = int(m.group(1)), m.group(2).strip(), []
        elif actual is not None:
            buf.append(ln)
    if actual is not None:
        paginas[actual] = {"metodo": metodo, "texto": "\n".join(buf).strip()}
    return {"titulo": titulo, "meta": meta, "paginas": paginas}


# --- CLI -------------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Transcribe un anexo PDF a data/transcripciones/.")
    ap.add_argument("--fuente", required=True, help="id de la fuente, p. ej. S2")
    ap.add_argument("--pdf", required=True, help="ruta del PDF original (acopio/…, no versionado)")
    ap.add_argument("--paginas", default=None, help="páginas a transcribir: 'N' o 'A-B' (por defecto todas)")
    ap.add_argument("--titulo", default=None)
    ap.add_argument("--archivo", default=None)
    ap.add_argument("--tipo", default=None)
    ap.add_argument("--calidad", choices=CALIDADES_VALIDAS, default=None)
    ap.add_argument("--manuscrito", action="store_true",
                    help="marca las páginas como manuscrito: lectura humana, sin OCR")
    ap.add_argument("--ocr", action="store_true", help="OCR en páginas sin capa de texto (opcional)")
    ap.add_argument("--forzar", action="store_true", help="sobrescribe una transcripción existente")
    ap.add_argument("--base", default=str(RAIZ))
    ap.add_argument("--fuentes", default=None)
    ap.add_argument("--salida", default=None)
    a = ap.parse_args(argv)

    base = Path(a.base)
    sid = a.fuente.strip().lstrip("@").rstrip("@")
    pdf = Path(a.pdf) if Path(a.pdf).is_absolute() else (Path.cwd() / a.pdf)
    if not pdf.exists():
        print(f"No existe el PDF: {pdf}", file=sys.stderr)
        return 1
    fuentes_path = Path(a.fuentes) if a.fuentes else base / "data" / "fuentes.json"
    ficha: dict = {}
    if fuentes_path.exists():
        ficha = (json.loads(fuentes_path.read_text(encoding="utf-8")).get("fuentes", {})
                 .get(f"@{sid}@", {}))
    destino = (Path(a.salida) if a.salida else base / "data" / "transcripciones") / f"{sid}.md"
    if destino.exists() and not a.forzar:
        print(f"Ya existe {destino}: no se pisa (usa --forzar para regenerar)", file=sys.stderr)
        return 1

    try:
        total = None
        try:
            import pymupdf
            total = len(pymupdf.open(str(pdf)))
        except Exception:  # noqa: BLE001
            total = None
        if a.paginas:
            a1, b1 = rango(a.paginas)
        else:
            a1, b1 = 1, (total or 1)
        nums = list(range(a1, b1 + 1))
        por_pagina = leer_capa_texto(pdf, nums) if not a.manuscrito else {n: "" for n in nums}
    except SinHerramienta as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f"No se pudo leer el PDF: {e}", file=sys.stderr)
        return 1

    bloques: list[tuple[int, str, str]] = []
    metodos: list[str] = []
    ocr_hecho = False
    escaneadas = [n for n in nums if len(por_pagina.get(n, "").strip()) < 40]
    if a.manuscrito:
        for n in nums:
            bloques.append((n, "manuscrito (requiere lectura humana)",
                            f"[?] Manuscrito: pendiente de lectura humana (página PDF {n})."))
        metodos.append("manuscrito (requiere lectura humana)")
        if a.calidad is None:
            a.calidad = "Mala"
    else:
        textos_ocr: dict[int, str] = {}
        if a.ocr and escaneadas:
            try:
                textos_ocr = ocr_paginas(pdf, escaneadas)
                ocr_hecho = True
            except SinHerramienta as e:
                print(f"· aviso: {e}", file=sys.stderr)
        for n in nums:
            texto = por_pagina.get(n, "").strip()
            if len(texto) >= 40:
                bloques.append((n, "capa de texto", texto))
                metodos.append("capa de texto")
            elif n in textos_ocr:
                bloques.append((n, "OCR (escaneo)", textos_ocr[n].strip()))
                metodos.append("OCR (escaneo)")
            else:
                bloques.append((n, "escaneo (sin texto)",
                                "_(página escaneada sin capa de texto; OCR opcional no usado)_"))
                metodos.append("escaneo (sin texto)")
        if a.calidad is None:
            a.calidad = "Buena" if set(metodos) == {"capa de texto"} else "Regular"
    if a.calidad is None:
        a.calidad = "Regular"
    metodo_global = ", ".join(sorted(set(metodos)))

    titulo = a.titulo or ficha.get("titulo") or sid
    tipo = a.tipo or ficha.get("tipo") or ""
    archivo = a.archivo or ficha.get("archivo") or ""
    try:
        pdf_rel = pdf.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        pdf_rel = pdf.name
    escribir_transcripcion(destino, sid, titulo, tipo, archivo, pdf_rel,
                           f"{a1}-{b1}", a.calidad, bloques, metodo_global)

    print(f"escrito: {destino}")
    print(f"  {len(nums)} página(s) · calidad {a.calidad} · método: {metodo_global}"
          + (f" · OCR: {'sí' if ocr_hecho else 'no'}" if any(m.startswith('OCR') for m in metodos) else ""))
    print("  siguiente: python tools/render_visor.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
