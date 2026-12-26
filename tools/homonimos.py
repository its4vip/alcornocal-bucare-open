"""Ledger de homónimos y conflaciones: `data/homonimos.json`.

Uso:
    python tools/homonimos.py                      # valida el archivo del repo y resume
    python tools/homonimos.py --ruta X.json --ged data/arbol.ged
    python tools/homonimos.py --check              # solo valida (salida 0/1)

Qué es: la forma legible por máquina de la regla 12 («nuestro X vs homónimo Y»). Una
entrada = un homónimo estudiado (o una conflación de un árbol ajeno), con la evidencia que
lo desempata y la decisión tomada. Así nadie vuelve a «descubrir» el mismo homónimo ni lo
fusiona por error.

Esquema (`version` 1):
    {
      "version": 1,
      "actualizado": "AAAA-MM-DD",            (opcional)
      "descripcion": "…",                      (opcional)
      "homonimos": [
        {
          "id": "H01",                         único, ^H\\d{2,}$
          "nombre": "Nombre Apellido",         el nombre en disputa
          "nuestro_id": "@I11@",               DEBE existir en el GEDCOM (con o sin @)
          "homonimo": {                        al menos un campo no vacío
            "id_externo": "árbol público … / ficha de X",
            "fechas": "1905-04-02 – 1978-10-12",
            "padres": "…",
            "cónyuge": "…",
            "lugar": "…"
          },
          "evidencia_que_desempata": "…",      no vacío: el documento que decide
          "decision": "descartado" | "sin_confirmar",
          "fecha": "AAAA-MM-DD"                fecha de la decisión
        }
      ]
    }
Solo biblioteca estándar. `verify.py` lo valida si existe junto al GEDCOM.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DECISIONES = ("descartado", "sin_confirmar")
CAMPOS_HOMONIMO = ("id_externo", "fechas", "padres", "cónyuge", "lugar")
RE_ID = re.compile(r"^H\d{2,}$")
RE_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _norm_id(valor: str) -> str:
    v = str(valor or "").strip()
    if not v:
        return ""
    return v if v.startswith("@") and v.endswith("@") else f"@{v}@"


def _valida_fecha(texto: str) -> bool:
    if not RE_FECHA.match(texto or ""):
        return False
    a, m, d = (int(x) for x in texto.split("-"))
    return 1 <= m <= 12 and 1 <= d <= 31 and 1900 <= a <= 2100


def _ids_gedcom(ged: Path) -> set[str]:
    ids: set[str] = set()
    for linea in ged.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^0\s+(@[^@]+@)\s+INDI\b", linea)
        if m:
            ids.add(m.group(1))
    return ids


def validar(ruta: Path, ged: Path | None = None) -> list[str]:
    """Errores del ledger `ruta` (lista vacía = válido). Comprueba también que `nuestro_id`
    exista en el GEDCOM `ged` si se pasa (y exista)."""
    errores: list[str] = []
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        return [f"JSON inválido: {e}"]
    if not isinstance(datos, dict):
        return ["el archivo debe ser un objeto JSON"]
    if datos.get("version") != 1:
        errores.append("version debe ser 1")
    if "actualizado" in datos and not _valida_fecha(str(datos.get("actualizado", ""))):
        errores.append("actualizado: fecha ISO AAAA-MM-DD esperada")
    entradas = datos.get("homonimos")
    if not isinstance(entradas, list):
        return errores + ["falta la lista `homonimos`"]
    ids_ged = _ids_gedcom(Path(ged)) if ged and Path(ged).exists() else None
    vistos: set[str] = set()
    for i, h in enumerate(entradas, 1):
        donde = f"homonimos[{i}]"
        if not isinstance(h, dict):
            errores.append(f"{donde}: debe ser un objeto")
            continue
        hid = str(h.get("id", "")).strip()
        if not RE_ID.match(hid):
            errores.append(f"{donde}: id inválido {hid!r} (usa H01, H02…)")
        elif hid in vistos:
            errores.append(f"{donde}: id duplicado {hid}")
        else:
            vistos.add(hid)
            donde = f"{hid}"
        if not str(h.get("nombre", "")).strip():
            errores.append(f"{donde}: falta `nombre`")
        nid = _norm_id(h.get("nuestro_id", ""))
        if not nid:
            errores.append(f"{donde}: falta `nuestro_id`")
        elif ids_ged is not None and nid not in ids_ged:
            errores.append(f"{donde}: `nuestro_id` {nid} no existe en el GEDCOM")
        hom = h.get("homonimo")
        if not isinstance(hom, dict):
            errores.append(f"{donde}: falta el objeto `homonimo`")
        elif not any(str(hom.get(c, "")).strip() for c in CAMPOS_HOMONIMO):
            errores.append(f"{donde}: `homonimo` vacío (rellena al menos uno de {', '.join(CAMPOS_HOMONIMO)})")
        if not str(h.get("evidencia_que_desempata", "")).strip():
            errores.append(f"{donde}: falta `evidencia_que_desempata`")
        if h.get("decision") not in DECISIONES:
            errores.append(f"{donde}: decision inválida {h.get('decision')!r} ({'/'.join(DECISIONES)})")
        if not _valida_fecha(str(h.get("fecha", ""))):
            errores.append(f"{donde}: `fecha` debe ser ISO AAAA-MM-DD")
    return errores


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Valida el ledger de homónimos (data/homonimos.json).")
    ap.add_argument("--ruta", default=str(RAIZ / "data" / "homonimos.json"))
    ap.add_argument("--ged", default=str(RAIZ / "data" / "arbol.ged"))
    ap.add_argument("--check", action="store_true", help="solo valida (sin resumen)")
    a = ap.parse_args(argv)
    ruta = Path(a.ruta)
    if not ruta.exists():
        print(f"No existe {ruta}", file=sys.stderr)
        return 1
    errores = validar(ruta, Path(a.ged) if a.ged else None)
    if errores:
        print(f"✗ homonimos.json: {len(errores)} problema(s)")
        for e in errores:
            print("  -", e)
        return 1
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    entradas = datos.get("homonimos", [])
    if a.check:
        return 0
    desc = sum(1 for h in entradas if h.get("decision") == "descartado")
    print(f"✓ homonimos.json: {len(entradas)} entrada(s) válida(s) "
          f"({desc} descartado(s), {len(entradas) - desc} sin confirmar)")
    for h in entradas:
        print(f"  {h['id']} · {h['nombre']} · {h.get('nuestro_id')} · {h['decision']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
