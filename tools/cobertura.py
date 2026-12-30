"""Tabla de cobertura por generación desde la persona raíz.

Uso:  python tools/cobertura.py [data/arbol.ged] [--raiz @I1@]

Cuenta, para cada generación, cuántos antepasados posibles hay (2^n), cuántos están en el
árbol y cuántos llegaron por un vínculo PROVEN. Una línea directa documentada muestra
2 personas por generación (antepasado + cónyuge): eso no es amplitud.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gedcom import cargar, generaciones_de  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent


def cobertura(ruta: Path, raiz_id: str | None = None, max_gen: int = 24):
    arbol = cargar(ruta)
    if raiz_id is None:
        archivo_raiz = RAIZ / "data" / "raiz.txt"
        if archivo_raiz.exists():
            raiz_id = archivo_raiz.read_text(encoding="utf-8").strip()
    if raiz_id is None or raiz_id not in arbol.personas:
        raise SystemExit("Indica la persona raíz con --raiz @I1@ o crea data/raiz.txt")

    # generación -> {persona_id: confianza del vínculo que la trajo} (mismo recorrido que
    # la puerta de fase y el informe de rama: `gedcom.recorrer_antepasados`)
    gens = generaciones_de(arbol, raiz_id, max_gen)

    filas = []
    for n, g in enumerate(gens):
        posibles = 1 if n == 0 else 2 ** n
        encontrados = len(g)
        probados = sum(1 for c in g.values() if c == "PROVEN")
        filas.append((n, posibles, encontrados, probados))
    return arbol, filas


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ruta = Path(args[0]) if args else RAIZ / "data" / "arbol.ged"
    raiz = None
    if "--raiz" in sys.argv:
        raiz = sys.argv[sys.argv.index("--raiz") + 1]

    arbol, filas = cobertura(ruta, raiz)
    print(f"{'Gen':>4} {'Posibles':>9} {'Encontrados':>12} {'Con registro':>13} {'%':>6}")
    for n, posibles, enc, pro in filas:
        pct = f"{100 * pro / posibles:.0f}%" if posibles else "-"
        print(f"{n:>4} {posibles:>9} {enc:>12} {pro:>13} {pct:>6}")
    total = sum(f[2] for f in filas)
    print(f"\nPersonas en el árbol: {len(arbol.personas)} · alcanzables desde la raíz: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
