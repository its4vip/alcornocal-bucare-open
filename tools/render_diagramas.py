#!/usr/bin/env python3
"""Pre-renderiza los diagramas Mermaid de `docs/` a SVG (desarrollo, issue #21).

Uso:
    python tools/render_diagramas.py            # renderiza los que falten
    python tools/render_diagramas.py --forzar   # re-renderiza todos

Necesita `node`/`npx` y `@mermaid-js/mermaid-cli` (MIT); no es dependencia del build
del sitio: `sitio.py` solo lee `tools/sitio_assets/diagramas/indice.json`. Los SVG se
versionan y el sitio los incrusta sin cargar `mermaid.js` en runtime.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
DESTINO = Path(__file__).resolve().parent / "sitio_assets" / "diagramas"
MMD = "@mermaid-js/mermaid-cli@11"
RE_MERMAID = re.compile(r"^```mermaid\s*\n(.*?)^```", re.S | re.M)


def clave(fuente: str) -> str:
    """Hash estable del código Mermaid (primeros 12 hex de sha1)."""
    return hashlib.sha1(fuente.strip().encode("utf-8")).hexdigest()[:12]


def bloques(docs_dir: Path = DOCS) -> dict[str, str]:
    """{clave: fuente mermaid} de todos los docs/*.md."""
    out: dict[str, str] = {}
    for md in sorted(docs_dir.glob("*.md")):
        for m in RE_MERMAID.finditer(md.read_text(encoding="utf-8")):
            out[clave(m.group(1))] = m.group(1).strip()
    return out


def render(fuente: str, destino: Path) -> None:
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        raise SystemExit("falta npx (Node.js)")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "d.mmd").write_text(fuente, encoding="utf-8")
        (d / "pp.json").write_text('{"args":["--no-sandbox"]}', encoding="utf-8")
        cmd = [npx, "-y", MMD, "-i", "d.mmd", "-o", "d.svg", "-p", "pp.json",
               "-b", "transparent", "-t", "neutral"]
        r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not (d / "d.svg").exists():
            raise SystemExit(f"mermaid-cli falló:\n{r.stderr[-800:]}")
        destino.write_text((d / "d.svg").read_text(encoding="utf-8"), encoding="utf-8",
                           newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--forzar", action="store_true", help="re-renderizar todo")
    ap.add_argument("--docs", default=str(DOCS))
    args = ap.parse_args()
    DESTINO.mkdir(parents=True, exist_ok=True)
    indice_path = DESTINO / "indice.json"
    indice = json.loads(indice_path.read_text(encoding="utf-8")) if indice_path.exists() else {}
    fuentes = bloques(Path(args.docs))
    nuevos = 0
    for k, src in fuentes.items():
        f = f"{k}.svg"
        indice[k] = f
        if not args.forzar and (DESTINO / f).exists():
            continue
        print(f"render {k} → {f}")
        render(src, DESTINO / f)
        nuevos += 1
    # limpia huérfanos (diagramas que ya no están en docs/)
    for k, f in list(indice.items()):
        if k not in fuentes:
            (DESTINO / f).unlink(missing_ok=True)
            del indice[k]
    indice_path.write_text(json.dumps(dict(sorted(indice.items())), indent=2) + "\n",
                           encoding="utf-8", newline="\n")
    print(f"diagramas: {len(fuentes)} ({nuevos} renderizados) → {DESTINO.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
