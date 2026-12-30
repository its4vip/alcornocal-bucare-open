"""Puerta de fase: ¿tiene el árbol la base mínima para pasar a la siguiente fase?

Las generaciones se cuentan desde la persona raíz: gen 1 = padres, gen 2 = abuelos…
Los umbrales son porcentajes de puestos de antepasado (2^n) ocupados por un vínculo PROVEN.

Fase 1 · Método y semilla (3 generaciones)
    gen 1 y 2 al 100 % PROVEN · gen 3 ≥ 80 % PROVEN · verify.py en verde
Fase 2 · Documentación publicable (4 generaciones)
    gen 1–3 al 100 % PROVEN · gen 4 ≥ 60 % PROVEN · toda persona de gen 1–3 con ambos
    padres en el árbol · verify.py en verde
Fase 3 · Escalado y publicación (6 generaciones)
    gen 1–5 al 100 % PROVEN (frontera PROVEN ≥ 5) · gen 6 con ≥ 50 % de los 64 puestos
    hallados y ningún hueco sin justificar · cada línea de abuelo (gen 2) llega a 4
    generaciones con ≥ 50 % PROVEN · verify.py en verde · cobertura negativa registrada y
    válida junto al GEDCOM (`cobertura_busquedas.json` en la carpeta de `--ged`)

Un hueco de la generación n es un puesto de padre/madre que falta a una persona de gen n-1.
Se justifica declarando un muro en esa persona:  `1 NOTE MURO: <motivo; búsqueda de control>`
(la nota empieza por MURO). Un muro sin búsqueda de control anotada no cierra el hueco a
ojos de un revisor humano, aunque la puerta no pueda comprobarlo.

Uso:
    python tools/puerta_fase.py --fase 2            (por defecto)
    python tools/puerta_fase.py --todas
    python tools/puerta_fase.py --fase 3 --ged data/arbol.ged --raiz @I1@
Salida 0 si se cumple la fase pedida; 1 si no, con la lista de criterios sin cumplir.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gedcom import Arbol, Persona, cargar  # noqa: E402
from verify import verificar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
MAX_GEN = 8
COBERTURA = "data/cobertura_busquedas.json"

NOMBRE_FASE = {
    1: "método y semilla (3 generaciones)",
    2: "documentación publicable (4 generaciones)",
    3: "escalado y publicación (6 generaciones)",
}


def es_muro(p: Persona) -> bool:
    """La persona declara un muro en alguna de sus notas: `1 NOTE MURO: motivo…`.

    Basta con que una nota empiece por `MURO`; una nota posterior no oculta el muro.
    """
    notas = getattr(p, "notas", None) or ([p.nota] if p.nota else [])
    return any(str(n).strip().upper().startswith("MURO") for n in notas)


def generaciones(arbol: Arbol, raiz_id: str, max_gen: int = MAX_GEN) -> list[dict[str, str]]:
    """gens[n] = {persona_id: confianza de la arista que la trajo desde la raíz}."""
    gens: list[dict[str, str]] = [{raiz_id: "RAIZ"}]
    for _ in range(max_gen):
        sig: dict[str, str] = {}
        for pid in gens[-1]:
            for e in arbol.personas[pid].famc:
                if e.confianza == "REFUTED":
                    continue
                fam = arbol.familias.get(e.familia)
                if not fam:
                    continue
                for padre in (fam.marido, fam.mujer):
                    if padre and padre in arbol.personas and padre not in sig:
                        sig[padre] = e.confianza or "SIN_CONF"
        if not sig:
            break
        gens.append(sig)
    return gens


def _padres(arbol: Arbol, pid: str) -> list[str]:
    for e in arbol.personas[pid].famc:
        if e.confianza == "REFUTED":
            continue
        fam = arbol.familias.get(e.familia)
        if fam:
            return [x for x in (fam.marido, fam.mujer) if x and x in arbol.personas]
    return []


def huecos(arbol: Arbol, gens: list[dict[str, str]], n: int) -> tuple[int, int]:
    """(justificados_por_muro, injustificados) de la generación n."""
    if n < 1 or n - 1 >= len(gens):
        return 0, 2 ** n
    just = inj = 0
    for pid in gens[n - 1]:
        faltan = 2 - len(_padres(arbol, pid))
        if faltan <= 0:
            continue
        if es_muro(arbol.personas[pid]):
            just += faltan
        else:
            inj += faltan
    return just, inj


def stats(gens: list[dict[str, str]], n: int) -> dict[str, int]:
    slots = 2 ** n
    d = gens[n] if n < len(gens) else {}
    c = Counter(d.values())
    return {
        "slots": slots, "hallados": len(d), "PROVEN": c.get("PROVEN", 0),
        "PROBABLE": c.get("PROBABLE", 0), "PROVISIONAL": c.get("PROVISIONAL", 0),
        "DISPUTED": c.get("DISPUTED", 0),
    }


def _pct(a: int, b: int) -> float:
    return 0.0 if not b else 100.0 * a / b


def _crit_gen(gens, n, minimo_pct) -> tuple[bool, str]:
    s = stats(gens, n)
    ok = s["slots"] > 0 and s["PROVEN"] * 100 >= minimo_pct * s["slots"]
    return ok, (
        f"gen {n}: {s['PROVEN']}/{s['slots']} PROVEN = {_pct(s['PROVEN'], s['slots']):.0f} % "
        f"(mínimo {minimo_pct} %)"
    )


def _linea_abuelo(arbol: Arbol, g2: str) -> tuple[bool, str]:
    """Cada línea de abuelo (gen 2) llega 4 generaciones más arriba con ≥ 50 % PROVEN."""
    locales = generaciones(arbol, g2, max_gen=4)
    total = sum(stats(locales, k)["slots"] for k in (1, 2, 3, 4))  # 2+4+8+16 = 30
    pro = sum(stats(locales, k)["PROVEN"] for k in (1, 2, 3, 4))
    llega = len(locales) > 4
    pct = _pct(pro, total)
    persona = arbol.personas[g2].nombre or g2
    ok = llega and pct >= 50.0
    return ok, (
        f"línea de {persona} ({g2}): {pro}/{total} PROVEN = {pct:.0f} % a 4 generaciones "
        f"(mínimo 50 % y llegar a gen +4)"
    )


def evaluar(arbol: Arbol, gens: list[dict[str, str]], fase: int, ok_verify: bool,
            ok_cobertura: bool | None = None,
            detalle_cobertura: str = "") -> list[tuple[bool, str]]:
    """Criterios de una fase. En fase 3, si se pasa `ok_cobertura`, se añade el criterio de
    cobertura negativa validada junto al GEDCOM (`detalle_cobertura` explica el fallo)."""
    crit: list[tuple[bool, str]] = []
    if fase == 1:
        for n, minimo in ((1, 100), (2, 100), (3, 80)):
            crit.append(_crit_gen(gens, n, minimo))
    elif fase == 2:
        for n in (1, 2, 3):
            crit.append(_crit_gen(gens, n, 100))
        crit.append(_crit_gen(gens, 4, 60))
        inj = sum(huecos(arbol, gens, n)[1] for n in (2, 3, 4))
        crit.append((inj == 0, f"personas de gen 1–3 con ambos padres en el árbol (huecos sin muro: {inj})"))
    elif fase == 3:
        for n in range(1, 6):
            crit.append(_crit_gen(gens, n, 100))
        s6 = stats(gens, 6)
        crit.append((
            s6["hallados"] * 2 >= s6["slots"],
            f"gen 6: {s6['hallados']}/{s6['slots']} puestos hallados (mínimo 50 %)",
        ))
        just, inj = huecos(arbol, gens, 6)
        crit.append((
            inj == 0,
            f"huecos de gen 6 justificados con `MURO:` ({just} justificados, {inj} sin justificar)",
        ))
        for g2 in sorted(gens[2]) if len(gens) > 2 else []:
            crit.append(_linea_abuelo(arbol, g2))
        if ok_cobertura is not None:
            txt = "cobertura negativa registrada y válida junto al GEDCOM (cobertura_busquedas.json)"
            if not ok_cobertura and detalle_cobertura:
                txt += f": {detalle_cobertura}"
            crit.append((ok_cobertura, txt))
    crit.append((ok_verify, "verify.py en verde"))
    return crit


def tabla(gens: list[dict[str, str]], arbol: Arbol) -> str:
    lineas = [f"{'Gen':>4} {'Puestos':>8} {'Hallados':>9} {'PROVEN':>7} {'PROBABLE':>9} "
              f"{'PROVISIONAL':>13} {'DISPUTED':>9} {'%PROVEN':>8} {'Huecos (muro/sin)':>18}"]
    for n in range(0, max(6, len(gens) - 1) + 1):
        s = stats(gens, n)
        if n == 0:
            lineas.append(f"{n:>4} {1:>8} {1:>9} {'-':>7} {'-':>9} {'-':>13} {'-':>9} {'-':>8} {'-':>18}")
            continue
        just, inj = huecos(arbol, gens, n)
        lineas.append(
            f"{n:>4} {s['slots']:>8} {s['hallados']:>9} {s['PROVEN']:>7} {s['PROBABLE']:>9} "
            f"{s['PROVISIONAL']:>13} {s['DISPUTED']:>9} {_pct(s['PROVEN'], s['slots']):>7.0f}% "
            f"{f'{just}/{inj}':>18}"
        )
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Puerta de fase del árbol")
    ap.add_argument("--fase", type=int, choices=(1, 2, 3), default=2)
    ap.add_argument("--todas", action="store_true", help="evalúa las tres fases y sale 0 si pasa la 3")
    ap.add_argument("--ged", default=str(RAIZ / "data" / "arbol.ged"))
    ap.add_argument("--fuentes", default=str(RAIZ / "data" / "fuentes.json"))
    ap.add_argument("--raiz", default=None)
    a = ap.parse_args(argv)

    ruta = Path(a.ged)
    arbol = cargar(ruta)
    raiz_id = a.raiz
    if raiz_id is None:
        f = RAIZ / "data" / "raiz.txt" if ruta.resolve() == (RAIZ / "data" / "arbol.ged").resolve() else ruta.parent / "raiz.txt"
        if f.exists():
            raiz_id = f.read_text(encoding="utf-8").strip()
    if not raiz_id or raiz_id not in arbol.personas:
        print("Indica la persona raíz con --raiz @I1@ o crea data/raiz.txt", file=sys.stderr)
        return 2

    gens = generaciones(arbol, raiz_id)
    errores = verificar(ruta, Path(a.fuentes))
    ok_verify = not errores

    print(f"Puerta de fase — {ruta.name} · raíz {raiz_id} "
          f"({len(arbol.personas)} personas, {len(arbol.familias)} familias)")
    print()
    print(tabla(gens, arbol))
    print()

    # Cobertura negativa: se valida el archivo que está junto al GEDCOM de --ged
    cob = ruta.parent / "cobertura_busquedas.json"
    if not cob.exists():
        ok_cob, detalle_cob = False, f"no existe {cob.name} en {cob.parent}"
    else:
        from cobertura_negativa import validar as _validar_cob
        errs_cob = _validar_cob(cob, ruta)
        ok_cob = not errs_cob
        detalle_cob = ("; ".join(errs_cob[:3]) + ("…" if len(errs_cob) > 3 else "")) if errs_cob else ""

    fases = [1, 2, 3] if a.todas else [a.fase]
    resultado = 0
    for fase in fases:
        crit = evaluar(arbol, gens, fase, ok_verify,
                       ok_cobertura=(ok_cob if fase == 3 else None),
                       detalle_cobertura=detalle_cob)
        fallan = [t for ok, t in crit if not ok]
        print(f"Fase {fase} — {NOMBRE_FASE[fase]}")
        for ok, txt in crit:
            print(f"  [{'x' if ok else ' '}] {txt}")
        if fallan:
            print(f"  → NO PASA: {len(fallan)} criterio(s) sin cumplir")
            resultado = resultado or 1
        else:
            print("  → PASA")
        print()

    if not ok_verify:
        print(f"✗ verify.py: {len(errores)} problema(s) — corre `python tools/verify.py data/arbol.ged`")
    return resultado


if __name__ == "__main__":
    raise SystemExit(main())
