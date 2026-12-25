"""Cobertura negativa: valida y resume `data/cobertura_busquedas.json`.

Registro de las búsquedas que salieron **vacías**, cada una con la **búsqueda de control**
(regla 5: la que sabes que debe dar resultado y lo dio). Sin control, una búsqueda vacía no
sirve para concluir ausencia: el campo `control` debe empezar por «Sí» (control hecho y con
resultado) o decir «pendiente» / «No aplica».

Uso:
    python tools/cobertura_negativa.py            # valida y resume
    python tools/cobertura_negativa.py --check    # salida 1 si hay problemas

Esquema de cada entrada (campos obligatorios):
    id        C01, C02… (único)
    fecha     AAAA-MM-DD
    personas  lista de IDs del GEDCOM sin @ (p. ej. ["I6"]); deben existir en arbol.ged
    objetivo  qué se buscaba (una persona o pareja, no un tema)
    archivo   archivo / portal / colección consultados
    consultas lista de consultas o bandas barridas (no vacía)
    resultado qué devolvió (o no) la búsqueda
    control   búsqueda de control y su desenlace — ver arriba
    estado    abierta: <qué falta> | cerrada | cerrada para <X>
    nota      (opcional) siguiente paso o enlace

`verify.py` valida este archivo automáticamente si existe junto al GEDCOM.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RUTA = RAIZ / "data" / "cobertura_busquedas.json"
GED = RAIZ / "data" / "arbol.ged"

REQUERIDOS = ("id", "fecha", "personas", "objetivo", "archivo", "consultas", "resultado",
              "control", "estado")
RE_ID = re.compile(r"C\d{2,}")
RE_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")


def validar(ruta: Path = RUTA, ged: Path = GED) -> list[str]:
    errores: list[str] = []
    if not ruta.exists():
        return []  # el archivo es opcional
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [f"JSON inválido: {e}"]
    busquedas = datos.get("busquedas") if isinstance(datos, dict) else None
    if not isinstance(busquedas, list) or not busquedas:
        return ["falta la lista `busquedas` (no vacía)"]
    ids: set[str] = set()
    personas_ged: set[str] = set()
    if ged.exists():
        personas_ged = set(re.findall(r"^0 @(I\d+)@ INDI", ged.read_text(encoding="utf-8"), re.M))
    for i, b in enumerate(busquedas, 1):
        donde = f"busqueda #{i}"
        if not isinstance(b, dict):
            errores.append(f"{donde}: no es un objeto")
            continue
        for k in REQUERIDOS:
            if k not in b or b[k] in ("", None, []):
                errores.append(f"{donde}: falta `{k}`")
        bid = b.get("id", "")
        if not RE_ID.fullmatch(str(bid)):
            errores.append(f"{donde}: id no tiene la forma C01, C02… ({bid!r})")
        if bid in ids:
            errores.append(f"{donde}: id duplicado {bid}")
        ids.add(str(bid))
        fecha = str(b.get("fecha", ""))
        if fecha and not RE_FECHA.fullmatch(fecha):
            errores.append(f"{donde}: `fecha` no es ISO AAAA-MM-DD ({fecha!r})")
        for pid in b.get("personas") or []:
            if personas_ged and pid not in personas_ged:
                errores.append(f"{donde}: persona {pid} no está en arbol.ged")
        control = str(b.get("control", ""))
        if not control.strip():
            errores.append(f"{donde}: `control` vacío")
        elif not (control.startswith("Sí") or control.startswith("No aplica")
                  or "pendiente" in control.lower()):
            errores.append(
                f"{donde}: `control` debe empezar por «Sí» (control hecho y con resultado) "
                "o decir «pendiente»/«No aplica»"
            )
    return errores


def resumen(ruta: Path = RUTA) -> str:
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    filas = [f"{'id':4} {'fecha':10} {'personas':14} {'control':18} objetivo"]
    for b in datos["busquedas"]:
        ctrl = "sí" if str(b["control"]).startswith("Sí") else str(b["control"]).split(":")[0][:16]
        filas.append(f"{b['id']:4} {b['fecha']:10} {','.join(b['personas']):14} {ctrl:18} "
                     f"{b['objetivo'][:70]}")
    return "\n".join(filas)


def main() -> int:
    ap = argparse.ArgumentParser(description="Valida la cobertura negativa.")
    ap.add_argument("--check", action="store_true", help="salida 1 si hay problemas")
    ap.add_argument("--ruta", default=str(RUTA))
    ap.add_argument("--ged", default=str(GED))
    a = ap.parse_args()
    ruta, ged = Path(a.ruta), Path(a.ged)
    errores = validar(ruta, ged)
    if errores:
        for e in errores:
            print("✗", e)
        return 1
    if not ruta.exists():
        print(f"· {ruta.name}: no existe (opcional); nada que validar")
        return 0
    print(resumen(ruta))
    n = len(json.loads(ruta.read_text(encoding="utf-8"))["busquedas"])
    print(f"✓ {ruta.name}: {n} búsquedas, sin problemas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
