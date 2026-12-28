"""Chequeo del artefacto público antes de publicarlo (issue #22).

    python tools/chequeo_artefacto.py                # revisa sitio/web
    python tools/chequeo_artefacto.py otra/carpeta

Falla (código 1) si en el artefacto aparece:
  - una persona marcada `1 RESN privacy` (su nombre en cualquiera de sus formas)
  - el texto de una transcripción (`data/transcripciones/*.md`, puede nombrar vivos)
  - un token secreto del canario (`tools/canario.py`)
  - el ID o el nombre de una persona con `1 RESN privacy`
  - una llamada `fetch(` o una carga remota (`script src`, `link href`, `img src` http…)
  - un `datos.json` que no sea de modo público, o falta de un archivo imprescindible

Solo biblioteca estándar. Pensado para el workflow `.github/workflows/pages.yml`.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from canario import TOKENS_CONTROL, TOKENS_SECRETOS  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
IMPRESCINDIBLES = (
    ("index.html", "_headers", "datos.json", "assets/datos.js", "assets/sitio.css",
     "assets/sitio.js", "assets/grafo.js", "assets/tiempo.js", "assets/ficha.js",
     "assets/narrativa.js", "assets/vendor/d3.min.js", "assets/vendor/d3.LICENSE.txt"))

RE_REMOTO = re.compile(
    r"""<script[^>]+\bsrc\s*=\s*["']\s*(?:https?:)?//"""
    r"""|<link[^>]+\bhref\s*=\s*["']\s*(?:https?:)?//"""
    r"""|<img[^>]+\bsrc\s*=\s*["']\s*(?:https?:)?//""", re.I)


def personas_privadas(ged: Path) -> tuple[list[str], list[str]]:
    """IDs y nombres (tal cual y sin barras) de las personas con `1 RESN` privado."""
    ids, nombres, actual, resn, bruto = [], [], None, False, ""

    def cerrar():
        if actual and resn:
            ids.append(actual)
            plano = bruto.strip().replace("/", "").replace("  ", " ").strip()
            for n in (bruto.strip(), plano, " ".join(plano.split()[:2])):
                if len(n) >= 4 and n not in nombres:
                    nombres.append(n)

    for linea in ged.read_text(encoding="utf-8").splitlines():
        if linea.startswith("0 "):
            cerrar()
            partes = linea.split()
            actual, resn, bruto = None, False, ""
            if len(partes) >= 3 and partes[2] == "INDI":
                actual = partes[1]
        elif actual is not None:
            if linea.startswith("1 NAME "):
                bruto = linea[7:]
            elif linea.startswith("1 RESN "):
                resn = True
    cerrar()
    return ids, nombres


def textos_transcripcion(base: Path) -> list[tuple[str, str]]:
    """Líneas sustantivas de las transcripciones (pueden nombrar personas vivas)."""
    salida = []
    carpeta = base / "data" / "transcripciones"
    if not carpeta.is_dir():
        return salida
    for f in sorted(carpeta.glob("*.md")):
        for linea in f.read_text(encoding="utf-8").splitlines():
            t = linea.strip()
            if len(t) >= 30 and not t.startswith(("#", "-", ">", "|", "```")):
                salida.append((f.name, t))
    return salida


def revisar(carpeta: Path, base: Path = RAIZ) -> list[str]:
    """Devuelve la lista de hallazgos (vacía = artefacto publicable)."""
    carpeta = Path(carpeta)
    hallazgos: list[str] = []
    for rel in IMPRESCINDIBLES:
        if not (carpeta / rel).exists():
            hallazgos.append(f"falta {rel}")
    if hallazgos:
        return hallazgos

    try:
        meta = json.loads((carpeta / "datos.json").read_text(encoding="utf-8")).get("meta", {})
        if meta.get("modo") != "publico":
            hallazgos.append(f"datos.json no es de modo público (modo={meta.get('modo')!r})")
    except ValueError as e:
        hallazgos.append(f"datos.json ilegible: {e}")

    ids_priv, nombres = personas_privadas(base / "data" / "arbol.ged")
    transcripciones = textos_transcripcion(base)

    archivos = sorted(p for p in carpeta.rglob("*") if p.is_file())
    for p in archivos:
        rel = p.relative_to(carpeta).as_posix()
        try:
            texto = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            hallazgos.append(f"{rel}: archivo binario inesperado en el artefacto")
            continue
        for pid in ids_priv:
            if pid in texto:
                hallazgos.append(f"{rel}: cita a una persona con RESN privacy ({pid})")
        for tok in TOKENS_SECRETOS:
            if tok in texto:
                hallazgos.append(f"{rel}: contiene el token secreto del canario {tok}")
        for nom in nombres:
            if nom in texto:
                hallazgos.append(f"{rel}: nombra a una persona con RESN privacy ({nom})")
        for origen, linea in transcripciones:
            if linea in texto:
                hallazgos.append(f"{rel}: contiene texto de la transcripción {origen}")
        if rel == "index.html" or rel.startswith("assets/") and "vendor/" not in rel:
            if "fetch(" in texto:
                hallazgos.append(f"{rel}: contiene `fetch(`")
        if rel == "index.html" and RE_REMOTO.search(texto):
            hallazgos.append(f"{rel}: carga un recurso remoto (script/link/img con http)")

    # el canario de control sí debe estar en la salida del canario (no en el sitio)
    for tok in TOKENS_CONTROL:
        if any(tok in p.read_text(encoding="utf-8", errors="ignore") for p in archivos):
            hallazgos.append(f"el artefacto contiene el token de control {tok}")
    return hallazgos


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    carpeta = Path(args[0]) if args else RAIZ / "sitio" / "web"
    if not carpeta.is_dir():
        print(f"✗ no existe la carpeta del artefacto: {carpeta}")
        return 1
    hallazgos = revisar(carpeta)
    n = sum(1 for _ in carpeta.rglob("*") if _.is_file())
    if hallazgos:
        print(f"✗ artefacto NO publicable ({carpeta}, {n} archivos):")
        for h in hallazgos:
            print("  -", h)
        return 1
    print(f"✓ artefacto público sin fugas: {carpeta} ({n} archivos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
