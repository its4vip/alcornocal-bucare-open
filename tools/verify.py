"""Puerta de integridad del árbol. Falla (exit 1) si algo no cuadra.

Uso:  python tools/verify.py data/arbol.ged [--fuentes data/fuentes.json]

Comprueba:
  0. el archivo empieza por «0 HEAD», termina en «0 TRLR» y tiene personas
  1. IDs duplicados
  2. referencias colgantes (FAMC/FAMS/SOUR/HUSB/WIFE/CHIL) y reciprocidad FAMC↔CHIL y
     FAMS↔HUSB/WIFE; eventos: `EVEN` sin `TYPE`, fecha de evento sin año, `2 SOUR` de
     evento, y `2 SOUR` bajo BIRT/DEAT/MARR, no declaradas o sin ficha/tipo
  3. cada vínculo hijo→familia lleva _CONF válido y al menos una fuente declarada
     con tipo; PROVEN no puede sostenerse solo en árboles ajenos y exige que sus fuentes
     tengan `cita` textual y `archivo`; REFUTED y DISPUTED llevan motivo; en DISPUTED la
     `2 NOTE` debe describir las dos versiones en conflicto (no vale «dos versiones» a
     secas); `_BASIS`, si está, es uno de los valores admitidos
  3b. privacidad (fail-closed): toda persona sin fecha de defunción que no se pueda situar
     hace más de 110 años lleva `1 RESN privacy`. Cota de nacimiento: su fecha o, si falta,
     la del descendiente (hijo, nieto…) con fechas, menos 12 años por generación; sin datos
     suficientes se presume viva
  4. ciclos (nadie es su propio antepasado)
  5. fechas imposibles: defunción anterior al nacimiento; edad del padre/madre al nacer el
     hijo <12 (error) o >80 (error; 71–80 es aviso); hijo nacido más de un año después de
     morir el padre/madre (error; el año siguiente es aviso). Los avisos se imprimen y no
     cambian la salida 0
  6. cobertura negativa (si `cobertura_busquedas.json` existe junto al GEDCOM):
     valida el registro con `tools/cobertura_negativa.py`
  7. homónimos (si `homonimos.json` existe junto al GEDCOM): valida el ledger con
     `tools/homonimos.py` (ids únicos, `nuestro_id` existente, campos y decisión)
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from cobertura_negativa import validar as validar_cobertura  # noqa: E402
from homonimos import validar as validar_homonimos  # noqa: E402
from gedcom import (  # noqa: E402
    ANIOS_VIVOS,
    BASES,
    CONFIANZAS,
    EDAD_MINIMA_PADRE,
    NO_SOSTIENEN_PROVEN,
    anio,
    anio_nacimiento_cota,
    cargar,
    es_vivo,
    privada,
)

RAIZ = Path(__file__).resolve().parent.parent
EDAD_MAXIMA_PADRE = 80     # >80: error; 71–80: aviso (edad documentable, poco usual)
EDAD_AVISO_PADRE = 70      # por encima de 70: aviso


def _ids_duplicados(ruta: Path) -> list[str]:
    vistos, dup = set(), []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^0\s+(@[^@]+@)\s+", linea)
        if m:
            if m.group(1) in vistos:
                dup.append(m.group(1))
            vistos.add(m.group(1))
    return dup



def _nota_dos_versiones(nota: str, fuentes: list[str]) -> bool:
    """¿La nota de un vínculo DISPUTED deja distinguibles las dos versiones en conflicto?

    Acepta cualquiera de estas formas (sin exigir el carácter `·`):
      - texto de al menos 25 caracteres con dos cláusulas de ≥12 separadas por `;`, `.`, `|`
        o `·` (p. ej. «A dice X; B dice Y»);
      - mención de dos fuentes distintas citadas por el vínculo (sus ids `S1`, `S2`…);
      - separador explícito `·` o ` | `.
    Una nota genérica como «dos versiones» no pasa.
    """
    n = (nota or "").strip()
    if len(n) < 25:
        return False
    if "·" in n or " | " in n:
        return True
    ids = [re.sub(r"[^A-Za-z0-9]", "", s) for s in fuentes if s]
    if sum(1 for i in ids if i and re.search(
            r"(?<![A-Za-z0-9])" + re.escape(i) + r"(?![A-Za-z0-9])", n, re.I)) >= 2:
        return True
    partes = [x.strip() for x in re.split(r"[;.]", n)]
    return sum(1 for x in partes if len(x) >= 12) >= 2

def verificar(ruta: Path, fuentes_json: Path | None = None,
              avisos: list[str] | None = None) -> list[str]:
    """Devuelve la lista de errores (vacía = pasa). Si se pasa `avisos` (lista), se le
    añaden las advertencias: edad parental 71–80 años y nacimiento el año siguiente a la
    defunción del padre/madre. Los avisos no son errores y no cambian la salida."""
    errores: list[str] = []
    avisos = avisos if avisos is not None else []
    arbol = cargar(ruta)
    tipos: dict[str, str] = {}
    fichas: dict[str, dict] = {}
    permitidos: set[str] = set()
    if fuentes_json and fuentes_json.exists():
        datos = json.loads(fuentes_json.read_text(encoding="utf-8"))
        fichas = datos.get("fuentes", {})
        tipos = {k: v.get("tipo", "") for k, v in fichas.items()}
        permitidos = set(datos.get("tipos", []) or datos.get("tipos_validos", []))

    # 0. El archivo debe tener personas y la estructura mínima GEDCOM (HEAD … TRLR)
    if not arbol.personas:
        errores.append("el archivo no contiene ninguna persona (¿formato de xref incorrecto?)")
        return errores
    lineas_ged = [ln.strip() for ln in ruta.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if lineas_ged[0] != "0 HEAD":
        errores.append("el archivo no empieza por «0 HEAD»")
    if lineas_ged[-1] != "0 TRLR":
        errores.append("el archivo no termina en «0 TRLR»")

    # 1. IDs duplicados
    for d in _ids_duplicados(ruta):
        errores.append(f"ID duplicado: {d}")

    # 2. Referencias colgantes
    for p in arbol.personas.values():
        for e in p.famc:
            if e.familia not in arbol.familias:
                errores.append(f"{p.id}: FAMC apunta a {e.familia} inexistente")
        for f in p.fams:
            if f not in arbol.familias:
                errores.append(f"{p.id}: FAMS apunta a {f} inexistente")
        for s in p.fuentes:
            if s not in arbol.fuentes:
                errores.append(f"{p.id}: SOUR {s} no declarada")
    for f in arbol.familias.values():
        for ref in filter(None, [f.marido, f.mujer, *f.hijos]):
            if ref not in arbol.personas:
                errores.append(f"{f.id}: referencia a {ref} inexistente")

    # 2a. Reciprocidad FAMC↔CHIL y FAMS↔HUSB/WIFE (la cobertura y la cota caminan por ahí)
    for p in arbol.personas.values():
        for e in p.famc:
            fam = arbol.familias.get(e.familia)
            if fam and p.id not in fam.hijos:
                errores.append(
                    f"{p.id}: declara FAMC {e.familia} pero la familia no la lista en CHIL"
                )
        for fid in p.fams:
            fam = arbol.familias.get(fid)
            if fam and p.id not in (fam.marido, fam.mujer):
                errores.append(
                    f"{p.id}: declara FAMS {fid} pero no es HUSB ni WIFE de esa familia"
                )
    for f in arbol.familias.values():
        for ref in f.hijos:
            otro = arbol.personas.get(ref)
            if otro and not any(e.familia == f.id for e in otro.famc):
                errores.append(
                    f"{f.id}: lista CHIL {ref} pero {ref} no declara FAMC a esa familia"
                )
        for rol, ref in (("HUSB", f.marido), ("WIFE", f.mujer)):
            if not ref:
                continue
            otro = arbol.personas.get(ref)
            if otro and f.id not in otro.fams:
                errores.append(
                    f"{f.id}: {rol} {ref} pero {ref} no declara FAMS a esa familia"
                )

    # 2b. Eventos: etiqueta TYPE en EVEN, año en DATE y fuentes declaradas
    def _revisar_eventos(dueno: str, eventos) -> None:
        for ev in eventos:
            nombre_ev = ev.etiqueta or ev.tipo
            if ev.tipo == "EVEN" and not ev.etiqueta.strip():
                errores.append(f"{dueno}: EVEN sin 2 TYPE (¿qué evento es?)")
            if ev.fecha and anio(ev.fecha) is None:
                errores.append(f"{dueno}: evento «{nombre_ev}» con fecha sin año ({ev.fecha!r})")
            for s in ev.fuentes:
                if s not in arbol.fuentes:
                    errores.append(f"{dueno}: SOUR {s} del evento «{nombre_ev}» no declarada")

    def _revisar_fuentes_vitales(dueno: str, etiqueta: str, fuentes: list[str]) -> None:
        for s in fuentes:
            if s not in arbol.fuentes:
                errores.append(f"{dueno}: SOUR {s} de {etiqueta} no declarada")
            elif fichas and not tipos.get(s):
                errores.append(f"{dueno}: SOUR {s} de {etiqueta} sin ficha/tipo en fuentes.json")
            elif permitidos and tipos[s] not in permitidos:
                errores.append(
                    f"{dueno}: SOUR {s} de {etiqueta} con tipo {tipos[s]!r} fuera de la taxonomía"
                )

    for p in arbol.personas.values():
        _revisar_eventos(p.id, p.eventos)
        _revisar_fuentes_vitales(p.id, "BIRT", p.fuentes_nacimiento)
        _revisar_fuentes_vitales(p.id, "DEAT", p.fuentes_defuncion)
    for f in arbol.familias.values():
        _revisar_eventos(f.id, f.eventos)
        _revisar_fuentes_vitales(f.id, "MARR", f.fuentes_matrimonio)

    # 3. Confianza obligatoria, válida y sostenida por fuentes en cada vínculo hijo→familia
    for p in arbol.personas.values():
        for e in p.famc:
            donde = f"{p.id} ({e.familia})"
            if not e.confianza:
                errores.append(f"{donde}: vínculo sin _CONF")
                continue
            if e.confianza not in CONFIANZAS:
                errores.append(f"{donde}: _CONF inválido {e.confianza!r}")
                continue
            if e.base is not None and e.base not in BASES:
                errores.append(
                    f"{donde}: _BASIS inválido {e.base!r} (admitidos: {', '.join(BASES)})"
                )
            for s in e.fuentes:
                if s not in arbol.fuentes:
                    errores.append(f"{donde}: cita {s} no declarada")
                elif not tipos.get(s):
                    errores.append(f"{donde}: fuente {s} sin tipo en fuentes.json")
                elif permitidos and tipos[s] not in permitidos:
                    errores.append(f"{donde}: fuente {s} con tipo {tipos[s]!r} fuera de la taxonomía")
            if e.confianza != "REFUTED" and not e.fuentes:
                errores.append(f"{donde}: vínculo {e.confianza} sin ninguna fuente (2 SOUR)")
            if e.confianza == "PROVEN":
                validas = [
                    s for s in e.fuentes
                    if s in arbol.fuentes and tipos.get(s) not in NO_SOSTIENEN_PROVEN
                ]
                if not validas:
                    errores.append(
                        f"{donde}: vínculo PROVEN sin fuente propia "
                        "(un árbol ajeno no puede sostener PROVEN)"
                    )
                for s in validas:
                    ficha = fichas.get(s, {})
                    if not str(ficha.get("cita", "")).strip():
                        errores.append(
                            f"{donde}: la fuente {s} sostiene un PROVEN pero no tiene "
                            "«cita» textual en fuentes.json"
                        )
                    if not str(ficha.get("archivo", "")).strip():
                        errores.append(
                            f"{donde}: la fuente {s} sostiene un PROVEN pero no dice "
                            "dónde está el original («archivo» en fuentes.json)"
                        )
            if e.confianza == "REFUTED" and not e.nota:
                errores.append(f"{donde}: vínculo REFUTED sin motivo (falta 2 NOTE)")
            if e.confianza == "DISPUTED":
                if not e.nota:
                    errores.append(
                        f"{donde}: vínculo DISPUTED sin motivo (falta 2 NOTE con las dos versiones)"
                    )
                elif not _nota_dos_versiones(e.nota, e.fuentes):
                    errores.append(
                        f"{donde}: vínculo DISPUTED: la 2 NOTE debe describir las dos versiones "
                        "en conflicto (p. ej. «A dice X · B dice Y»); una nota genérica no vale"
                    )

    # 3b. Privacidad (fail-closed): sin defunción y sin poder situar el nacimiento hace más
    # de ANIOS_VIVOS años → `1 RESN privacy`. Cota: su fecha o, si falta, hijo más joven −12.
    anio_actual = date.today().year
    for p in arbol.personas.values():
        if privada(p) or not es_vivo(p, arbol, anio_actual):
            continue
        n = anio(p.nacimiento)
        cota = anio_nacimiento_cota(p, arbol)
        if n is not None:
            errores.append(
                f"{p.id}: sin fecha de defunción y nacida en {n} (últimos {ANIOS_VIVOS} años) "
                "sin `1 RESN privacy` (si está viva, márcala privada)"
            )
        elif cota is not None:
            errores.append(
                f"{p.id}: sin fecha de nacimiento ni defunción; por sus descendientes con "
                f"fecha pudo nacer en {cota} o después (últimos {ANIOS_VIVOS} años) → "
                f"falta `1 RESN privacy`"
            )
        else:
            errores.append(
                f"{p.id}: sin fecha de defunción y sin datos para situar el nacimiento hace "
                f"más de {ANIOS_VIVOS} años; se presume viva → falta `1 RESN privacy`"
            )

    # 4. Ciclos: nadie es su propio antepasado
    def padres(pid: str) -> list[str]:
        out = []
        for e in arbol.personas[pid].famc:
            fam = arbol.familias.get(e.familia)
            if fam:
                out += [x for x in (fam.marido, fam.mujer) if x]
        return out

    for pid in arbol.personas:
        vistos, pila = set(), list(padres(pid))
        while pila:
            x = pila.pop()
            if x == pid:
                errores.append(f"{pid}: es su propio antepasado (ciclo)")
                break
            if x in vistos:
                continue
            vistos.add(x)
            pila += padres(x)

    # 5. Fechas imposibles
    for p in arbol.personas.values():
        n, d = anio(p.nacimiento), anio(p.defuncion)
        if n and d and d < n:
            errores.append(f"{p.id}: defunción ({d}) anterior al nacimiento ({n})")
    for f in arbol.familias.values():
        for hijo_id in f.hijos:
            h = arbol.personas.get(hijo_id)
            if not h:
                continue
            hn = anio(h.nacimiento)
            if not hn:
                continue
            for padre_id in (f.marido, f.mujer):
                if not padre_id or padre_id not in arbol.personas:
                    continue
                pa = arbol.personas[padre_id]
                pn, pd = anio(pa.nacimiento), anio(pa.defuncion)
                if pn:
                    edad = hn - pn
                    if edad < EDAD_MINIMA_PADRE or edad > EDAD_MAXIMA_PADRE:
                        errores.append(
                            f"{h.id}: nace en {hn} y su padre/madre {padre_id} "
                            f"tiene {edad} años (imposible)"
                        )
                    elif edad > EDAD_AVISO_PADRE:
                        avisos.append(
                            f"{h.id}: nace en {hn} y su padre/madre {padre_id} tiene {edad} "
                            f"años (aviso: poco usual; se admite hasta {EDAD_MAXIMA_PADRE})"
                        )
                if pd and hn > pd:
                    if hn == pd + 1:
                        avisos.append(
                            f"{h.id}: nace en {hn}, al año siguiente de morir {padre_id} ({pd})"
                        )
                    else:
                        errores.append(
                            f"{h.id}: nace en {hn} después de morir {padre_id} ({pd})"
                        )

    # 6. Cobertura negativa: si el registro está junto al GEDCOM, debe ser válido
    cob = ruta.parent / "cobertura_busquedas.json"
    if cob.exists():
        errores += [f"cobertura: {e}" for e in validar_cobertura(cob, ruta)]

    # 7. Homónimos: si el ledger está junto al GEDCOM, debe ser válido
    hom = ruta.parent / "homonimos.json"
    if hom.exists():
        errores += [f"homónimos: {e}" for e in validar_homonimos(hom, ruta)]

    return errores


def main() -> int:
    args = sys.argv[1:]
    fuentes = RAIZ / "data" / "fuentes.json"
    if "--fuentes" in args:
        i = args.index("--fuentes")
        fuentes = Path(args[i + 1])
        del args[i:i + 2]
    ruta = Path(args[0]) if args else RAIZ / "data" / "arbol.ged"
    avisos: list[str] = []
    errores = verificar(ruta, fuentes, avisos)
    for a in avisos:
        print(f"  · aviso: {a}")
    if errores:
        print(f"✗ {ruta.name}: {len(errores)} problema(s)")
        for e in errores:
            print("  -", e)
        return 1
    print(f"✓ {ruta.name}: sin problemas" + (f" ({len(avisos)} aviso(s))" if avisos else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
