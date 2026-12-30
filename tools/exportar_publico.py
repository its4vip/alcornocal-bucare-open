"""Exporta una versión pública (redactada) del árbol: sin personas privadas.

Uso:
    python tools/exportar_publico.py [--ged data/arbol.ged] [--fuentes data/fuentes.json]
                                     [--salida export/]

Qué hace:
  - Excluye las personas con `1 RESN privacy` (o confidential/private) y todas las
    referencias a ellas en las familias (HUSB/WIFE/CHIL) y en las personas (FAMS/FAMC).
  - Conserva una familia si le queda algún miembro; elimina solo las que quedan vacías.
  - Omite cualquier nota (`NOTE` o `_NOTE`, en cualquier nivel, de persona o de familia)
    cuyo texto empiece por el marcador `privado:`, junto con sus líneas `CONT`/`CONC`.
  - Del catálogo `fuentes.json` exporta solo las fuentes citadas por lo que queda y vacía
    las rutas locales (`imagen`, `transcripcion`).
  - Escribe `arbol.ged`, `fuentes.json`, `INFORME.md` (y `salida/informe.json`).
  - Pasa la puerta de integridad sobre el resultado: si el export no es válido, sale 1.

Límites (ver docs/PRIVACIDAD.md): excluir a los marcados NO es anonimato. Fechas, lugares
y oficios de fallecidos pueden señalar a vivos. Revisa la exportación antes de publicarla.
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
from verify import verificar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
MARCA_PRIVADA = "privado:"
RE_XREF = re.compile(r"^0\s+(?:(@[^@]+@)\s+)?(\S+)")  # HEAD/TRLR no llevan xref
RE_SOUR = re.compile(r"^\d+\s+SOUR\s+(@[^@]+@)\s*$")
RE_FAM_MIEMBRO = re.compile(r"^1\s+(HUSB|WIFE|CHIL)\s+(@[^@]+@)\s*$")


def _registros(texto: str) -> list[list[str]]:
    """Parte un GEDCOM en registros de nivel 0 (cada uno, lista de líneas)."""
    regs: list[list[str]] = []
    for linea in texto.splitlines():
        if not linea.strip():
            continue
        if linea.startswith("0 "):
            regs.append([linea])
        elif regs:
            regs[-1].append(linea)
    return regs


def _xid(registro: list[str]) -> tuple[str | None, str | None]:
    m = RE_XREF.match(registro[0])
    return (m.group(1), m.group(2)) if m else (None, None)


RE_NOTA = re.compile(r"^\s*\d+\s+(?:NOTE|_NOTE)(?:\s(.*))?$")
RE_NOTAS_CONT = re.compile(r"^\s*\d+\s+(?:CONT|CONC)(?:\s.*)?$")


def _nota_privada(linea: str) -> bool:
    m = re.match(r"^\d+\s+(?:NOTE|_NOTE)\s+(.*)$", linea)
    return bool(m) and m.group(1).strip().lower().startswith(MARCA_PRIVADA)


def _sin_notas_privadas(registro: list[str]) -> list[str]:
    """Quita las notas que empiezan por `privado:` (NOTE/_NOTE a cualquier nivel) y las
    líneas CONT/CONC que las continúan. Deja intactas las demás notas y sus CONT/CONC."""
    salida: list[str] = []
    saltando = False
    for linea in registro:
        m = RE_NOTA.match(linea)
        if m:
            saltando = (m.group(1) or "").strip().lower().startswith(MARCA_PRIVADA)
            if not saltando:
                salida.append(linea)
            continue
        if saltando:
            if RE_NOTAS_CONT.match(linea):
                continue
            saltando = False
        salida.append(linea)
    return salida


def exportar(ged: Path, fuentes_json: Path, salida: Path, hoy: str | None = None) -> dict:
    hoy = hoy or date.today().isoformat()
    arbol = cargar(ged)
    datos = json.loads(fuentes_json.read_text(encoding="utf-8"))
    privadas = {pid for pid, p in arbol.personas.items() if privada(p)}
    regs = _registros(ged.read_text(encoding="utf-8"))

    head: list[str] = []
    indi: list[list[str]] = []
    fam: list[list[str]] = []
    sour: list[list[str]] = []
    trlr: list[str] = []
    for r in regs:
        xid, tag = _xid(r)
        if tag == "HEAD":
            head = r
        elif tag == "INDI":
            indi.append(r)
        elif tag == "FAM":
            fam.append(r)
        elif tag == "SOUR":
            sour.append(r)
        elif tag == "TRLR":
            trlr = r

    # 1. Familias: quitar miembros privados; conservar si queda alguien
    fam_kept: list[list[str]] = []
    familias_eliminadas: set[str] = set()
    for r in fam:
        fid, _ = _xid(r)
        nuevas = []
        for linea in r:
            m = RE_FAM_MIEMBRO.match(linea)
            if m and m.group(2) in privadas:
                continue
            nuevas.append(linea)
        nuevas = _sin_notas_privadas(nuevas)
        if any(RE_FAM_MIEMBRO.match(x) for x in nuevas[1:]):
            fam_kept.append(nuevas)
        else:
            familias_eliminadas.add(fid)

    # 2. Personas: quitar las privadas y las referencias a familias eliminadas
    indi_kept: list[list[str]] = []
    for r in indi:
        pid, _ = _xid(r)
        if pid in privadas:
            continue
        nuevas: list[str] = []
        saltar = False
        for linea in r:
            if linea.startswith("1 "):
                saltar = False
                m_fam = re.match(r"^1\s+(FAMC|FAMS)\s+(@[^@]+@)\s*$", linea)
                if m_fam and m_fam.group(2) in familias_eliminadas:
                    saltar = True
                    continue
            elif saltar and linea.startswith("2 "):
                continue
            elif not linea.startswith(" "):
                saltar = False
            nuevas.append(linea)
        indi_kept.append(_sin_notas_privadas(nuevas))

    # 3. Fuentes: solo las citadas por lo que queda
    referenciadas: set[str] = set()
    for r in (*indi_kept, *fam_kept):
        for linea in r:
            m = RE_SOUR.match(linea)
            if m:
                referenciadas.add(m.group(1))
    sour_kept = [r for r in sour if _xid(r)[0] in referenciadas]
    fuentes_omitidas = sorted(
        set(datos.get("fuentes", {})) - referenciadas
    )

    # 4. Cabecera con nota de la exportación
    head = list(head) + [
        f"1 NOTE Exportación pública ({hoy}): se excluyeron {len(privadas)} persona(s) "
        "privada(s) (RESN privacy) según tools/exportar_publico.py."
    ]

    texto = "\n".join(linea for r in (*[head], *indi_kept, *fam_kept, *sour_kept, trlr)
                      for linea in r) + "\n"

    # 5. Catálogo público: solo fuentes citadas, sin rutas locales ni notas privadas
    fichas: dict[str, dict] = {}
    for sid, ficha in datos.get("fuentes", {}).items():
        if sid not in referenciadas:
            continue
        f = dict(ficha)
        f["imagen"] = ""
        f["transcripcion"] = ""
        if str(f.get("nota", "")).strip().lower().startswith(MARCA_PRIVADA):
            f["nota"] = ""
        fichas[sid] = f
    publico = {"tipos": datos.get("tipos", []), "fuentes": fichas}

    salida.mkdir(parents=True, exist_ok=True)
    (salida / "arbol.ged").write_text(texto, encoding="utf-8", newline="\n")
    (salida / "fuentes.json").write_text(
        json.dumps(publico, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    informe = {
        "fecha": hoy,
        "personas_en_origen": len(arbol.personas),
        "personas_excluidas_resn": sorted(privadas),
        "personas_publicas": len(indi_kept),
        "familias_publicas": len(fam_kept),
        "familias_eliminadas": sorted(familias_eliminadas),
        "fuentes_publicas": sorted(fichas),
        "fuentes_omitidas": fuentes_omitidas,
        "nota": "Excluir a los marcados no es anonimato: revisa el resultado antes de publicarlo.",
    }
    (salida / "informe.json").write_text(
        json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    lineas = [
        "# Informe de exportación pública",
        "",
        f"- Fecha: {hoy}",
        f"- Personas en el árbol: {informe['personas_en_origen']} · excluidas por RESN: "
        f"{len(privadas)} · públicas: {informe['personas_publicas']}",
        f"- Personas excluidas: {', '.join(informe['personas_excluidas_resn']) or '—'}",
        f"- Familias eliminadas (sin miembros públicos): {', '.join(informe['familias_eliminadas']) or '—'}",
        f"- Fuentes públicas: {len(fichas)} · omitidas: {', '.join(fuentes_omitidas) or '—'}",
        "",
        "> Excluir a los marcados con `1 RESN privacy` no es anonimato: revisa fechas, lugares y",
        "> notas antes de publicar. Ver `docs/PRIVACIDAD.md`.",
        "",
    ]
    (salida / "INFORME.md").write_text("\n".join(lineas), encoding="utf-8", newline="\n")
    return informe


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ged", default=str(RAIZ / "data" / "arbol.ged"))
    ap.add_argument("--fuentes", default=str(RAIZ / "data" / "fuentes.json"))
    ap.add_argument("--salida", default=str(RAIZ / "export"))
    ap.add_argument("--fecha", default=None, help="fecha ISO para la nota de exportación (por defecto hoy)")
    a = ap.parse_args()
    salida = Path(a.salida)
    informe = exportar(Path(a.ged), Path(a.fuentes), salida, a.fecha)

    errores = verificar(salida / "arbol.ged", salida / "fuentes.json")
    print(f"Exportación pública → {salida}")
    print(f"  personas: {informe['personas_en_origen']} → {informe['personas_publicas']} "
          f"(excluidas por RESN: {len(informe['personas_excluidas_resn'])})")
    print(f"  familias públicas: {informe['familias_publicas']} · "
          f"eliminadas: {len(informe['familias_eliminadas'])}")
    print(f"  fuentes públicas: {len(informe['fuentes_publicas'])} · "
          f"omitidas: {len(informe['fuentes_omitidas'])}")
    if errores:
        print(f"✗ la exportación no pasa la puerta ({len(errores)} problema(s)):")
        for e in errores:
            print("  -", e)
        return 1
    print("✓ export/arbol.ged pasa la puerta de integridad")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
