"""Exporta el árbol genealógico de la persona raíz a un GEDCOM independiente.

Uso:
    python tools/exportar_gedcom.py                      # raíz de data/raiz.txt → export/raiz/
    python tools/exportar_gedcom.py --raiz @I4@
    python tools/exportar_gedcom.py --salida export/rama-tomas
    python tools/exportar_gedcom.py --ged data/arbol.ged --fuentes data/fuentes.json

Qué hace:
  - Parte de la persona raíz (por defecto la de `data/raiz.txt`) y recorre sus vínculos
    de parentesco y matrimonio: padres, hijos, hermanos, cónyuges, cuñados, nietos,
    abuelos… en ambas direcciones hasta cerrar el componente familiar conectado. Lo que
    está desconectado de la raíz (otra rama sin enlace) queda fuera.
  - Copia literales los registros del GEDCOM de origen: cabecera, personas, familias y
    fuentes citadas, con todos sus niveles (`_CONF`, `_BASIS`, `NOTE`, eventos, `RESN`…).
    Los IDs (`@I…@`, `@F…@`, `@S…@`) se conservan, así que el export se puede reimportar.
  - Escribe `arbol.ged`, `fuentes.json` (solo las fuentes citadas) e `INFORME.md` en
    `salida/`.
  - Comprueba el resultado con `verify.py`: si no pasa la puerta, sale con código 1.

Privacidad: esta exportación **no redacta**. Conserva a las personas privadas con su
`1 RESN privacy`, igual que el árbol de origen: sirve para copia de seguridad e
intercambio con programas de genealogía. Para publicar o compartir usa
`tools/exportar_publico.py`.

Solo biblioteca estándar.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gedcom import cargar  # noqa: E402
from verify import verificar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
RE_XREF = re.compile(r"^0\s+(?:(@[^@]+@)\s+)?(\S+)")  # HEAD/TRLR no llevan xref
RE_SOUR = re.compile(r"^\d+\s+SOUR\s+(@[^@]+@)\s*$")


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


def _raiz_por_defecto(base: Path) -> str:
    archivo = base / "data" / "raiz.txt"
    if not archivo.exists():
        raise SystemExit("No hay data/raiz.txt: indica la persona raíz con --raiz @I1@")
    rid = archivo.read_text(encoding="utf-8").strip()
    if not rid:
        raise SystemExit("data/raiz.txt está vacío: indica la persona raíz con --raiz @I1@")
    return rid


def _componente(arbol, raiz_id: str) -> tuple[set[str], set[str]]:
    """Personas y familias enlazadas a la raíz por parentesco o matrimonio (BFS).

    Recorre las referencias reales del GEDCOM (`FAMC`/`FAMS` de cada persona y
    `HUSB`/`WIFE`/`CHIL` de cada familia), así que entra todo el componente conectado:
    ascendientes, descendientes, hermanos, cónyuges y sus familias.
    """
    if raiz_id not in arbol.personas:
        raise SystemExit(f"La persona raíz {raiz_id} no está en el árbol")
    personas: set[str] = set()
    familias: set[str] = set()
    cola = deque([raiz_id])
    while cola:
        pid = cola.popleft()
        if pid in personas:
            continue
        personas.add(pid)
        p = arbol.personas[pid]
        for fid in (*[e.familia for e in p.famc], *p.fams):
            if fid in familias:
                continue
            fam = arbol.familias.get(fid)
            if not fam:
                continue
            familias.add(fid)
            for otro in (fam.marido, fam.mujer, *fam.hijos):
                if otro and otro not in personas:
                    cola.append(otro)
    return personas, familias


def exportar(ged: Path, fuentes_json: Path, salida: Path,
             raiz_id: str | None = None, hoy: str | None = None) -> dict:
    """Escribe el GEDCOM del componente familiar de `raiz_id` en `salida`.

    Devuelve un informe con los IDs incluidos y los contadores. No modifica el origen.
    """
    hoy = hoy or date.today().isoformat()
    ged, fuentes_json, salida = Path(ged), Path(fuentes_json), Path(salida)
    base = ged.resolve().parent.parent
    if raiz_id is None:
        archivo_raiz = base / "data" / "raiz.txt"
        raiz_id = (archivo_raiz.read_text(encoding="utf-8").strip()
                   if archivo_raiz.exists() else "")
        if not raiz_id:
            raise SystemExit("Indica la persona raíz con --raiz @I1@ o crea data/raiz.txt")
    arbol = cargar(ged)
    personas, familias = _componente(arbol, raiz_id)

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
        elif tag == "INDI" and xid in personas:
            indi.append(r)
        elif tag == "FAM" and xid in familias:
            fam.append(r)
        elif tag == "SOUR":
            sour.append(r)   # se filtra luego por las fuentes realmente citadas
        elif tag == "TRLR":
            trlr = r

    # Fuentes citadas por las personas y familias exportadas
    referenciadas: set[str] = set()
    for r in (*indi, *fam):
        for linea in r:
            m = RE_SOUR.match(linea)
            if m:
                referenciadas.add(m.group(1))
    sour = [r for r in sour if _xid(r)[0] in referenciadas]

    datos = json.loads(fuentes_json.read_text(encoding="utf-8"))
    fichas = {sid: ficha for sid, ficha in datos.get("fuentes", {}).items()
              if sid in referenciadas}
    fuente_sub = {"tipos": datos.get("tipos", []), "fuentes": fichas}

    nombre_raiz = arbol.personas[raiz_id].nombre
    cabecera = list(head) + [
        f"1 NOTE Exportación del árbol de la persona raíz {raiz_id} — {nombre_raiz} ({hoy}) "
        f"· {len(personas)} persona(s) y {len(familias)} familia(s) del componente conectado "
        "· tools/exportar_gedcom.py."
    ]
    texto = "\n".join(
        linea for r in (*[cabecera], *indi, *fam, *sour, trlr) for linea in r
    ) + "\n"

    salida.mkdir(parents=True, exist_ok=True)
    (salida / "arbol.ged").write_text(texto, encoding="utf-8", newline="\n")
    (salida / "fuentes.json").write_text(
        json.dumps(fuente_sub, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")

    informe = {
        "fecha": hoy,
        "raiz": raiz_id,
        "raiz_nombre": nombre_raiz,
        "personas_exportadas": sorted(personas),
        "familias_exportadas": sorted(familias),
        "personas_en_origen": len(arbol.personas),
        "personas_fuera": sorted(set(arbol.personas) - personas),
        "fuentes_exportadas": sorted(fichas),
        "fuentes_omitidas": sorted(set(datos.get("fuentes", {})) - referenciadas),
        "nota": "Copia fiel con privados (RESN privacy); para publicar usa exportar_publico.py.",
    }
    (salida / "informe.json").write_text(
        json.dumps(informe, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")

    lineas = [
        "# Exportación GEDCOM de la persona raíz",
        "",
        f"- Fecha: {hoy}",
        f"- Raíz: {nombre_raiz} ({raiz_id})",
        f"- Personas exportadas: {len(personas)} de {len(arbol.personas)}"
        + (f" · fuera: {', '.join(informe['personas_fuera'])}" if informe["personas_fuera"] else ""),
        f"- Familias exportadas: {len(familias)}",
        f"- Fuentes exportadas: {len(fichas)}"
        + (f" · omitidas: {', '.join(informe['fuentes_omitidas'])}"
           if informe["fuentes_omitidas"] else ""),
        "",
        "> Esta copia NO redacta: conserva a las personas privadas con `1 RESN privacy`.",
        "> Para compartir o publicar usa `python tools/exportar_publico.py`.",
        "",
    ]
    (salida / "INFORME.md").write_text("\n".join(lineas), encoding="utf-8", newline="\n")
    return informe


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ged", default=str(RAIZ / "data" / "arbol.ged"))
    ap.add_argument("--fuentes", default=str(RAIZ / "data" / "fuentes.json"))
    ap.add_argument("--raiz", default=None, help="ID de la persona raíz (por defecto data/raiz.txt)")
    ap.add_argument("--salida", default=str(RAIZ / "export" / "raiz"))
    ap.add_argument("--fecha", default=None, help="fecha ISO para la nota (por defecto hoy)")
    a = ap.parse_args(argv)
    salida = Path(a.salida)
    informe = exportar(Path(a.ged), Path(a.fuentes), salida, a.raiz, a.fecha)

    errores = verificar(salida / "arbol.ged", salida / "fuentes.json")
    print(f"Exportación GEDCOM → {salida}")
    print(f"  raíz: {informe['raiz_nombre']} ({informe['raiz']})")
    print(f"  personas: {len(informe['personas_exportadas'])} de "
          f"{informe['personas_en_origen']} · familias: {len(informe['familias_exportadas'])} · "
          f"fuentes: {len(informe['fuentes_exportadas'])}")
    if informe["personas_fuera"]:
        print(f"  fuera del componente de la raíz: {', '.join(informe['personas_fuera'])}")
    if errores:
        print(f"✗ la exportación no pasa la puerta ({len(errores)} problema(s)):")
        for e in errores:
            print("  -", e)
        return 1
    print(f"✓ {salida / 'arbol.ged'} pasa la puerta de integridad")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
