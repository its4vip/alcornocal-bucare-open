"""Lector/escritor GEDCOM mínimo (GEDCOM 7, UTF-8).

Uso:
    from gedcom import cargar
    arbol = cargar("data/arbol.ged")
    arbol.personas["@I1@"].nombre

Convenciones del proyecto (etiquetas propias, prefijo _):
    1 FAMC @F1@
    2 _CONF PROVEN|PROBABLE|PROVISIONAL|REFUTED|DISPUTED
    2 _BASIS original_record|parish_transcription|secondary_compilation|indirect_records|
             family_memory|obituary|dna|estimated|provisional_reading   (opcional)
    2 SOUR @S1@          cita que sostiene el vínculo
    2 NOTE ...           motivo (obligatorio si REFUTED o DISPUTED; en DISPUTED, las dos versiones)

Privacidad (etiqueta estándar de GEDCOM 7):
    1 RESN privacy       persona viva o privada: queda fuera de la exportación pública
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

LINEA = re.compile(r"^(\d+)\s+(?:(@[^@]+@)\s+)?([A-Za-z_0-9]+)(?:\s(.*))?$")
CONFIANZAS = ("PROVEN", "PROBABLE", "PROVISIONAL", "REFUTED", "DISPUTED")
# Origen de la evidencia (`2 _BASIS`, opcional): separa el grado de confianza (`_CONF`)
# de de dónde sale. Sin `_BASIS` el comportamiento es el de siempre.
BASES = (
    "original_record",
    "parish_transcription",
    "secondary_compilation",
    "indirect_records",
    "family_memory",
    "obituary",
    "dna",
    "estimated",
    "provisional_reading",
)
# Tipos de fuente que nunca sostienen un vínculo PROVEN (son pistas, no pruebas).
NO_SOSTIENEN_PROVEN = ("", "arbol_ajeno")
# Valores de RESN que marcan a una persona como privada (viva o no exportable).
RESN_PRIVADAS = ("privacy", "confidential", "private")
# Se presume viva a quien no tiene fecha de defunción y nació en los últimos N años.
ANIOS_VIVOS = 110
# Edad mínima a la que se puede ser padre/madre (misma cota que usa verify.py).
EDAD_MINIMA_PADRE = 12


@dataclass
class Nodo:
    nivel: int
    tag: str
    valor: str = ""
    xref: str | None = None
    hijos: list["Nodo"] = field(default_factory=list)

    def buscar(self, tag: str) -> list["Nodo"]:
        return [h for h in self.hijos if h.tag == tag]

    def primero(self, tag: str) -> "Nodo | None":
        r = self.buscar(tag)
        return r[0] if r else None


@dataclass
class Enlace:
    familia: str
    confianza: str | None = None
    base: str | None = None
    fuentes: list[str] = field(default_factory=list)
    nota: str = ""


@dataclass
class Evento:
    """Hecho no vital de una persona o familia (`RESI`, `OCCU`, `BAPM`, `EVEN`+`TYPE`…)."""
    tipo: str
    etiqueta: str = ""
    fecha: str = ""
    lugar: str = ""
    fuentes: list[str] = field(default_factory=list)
    nota: str = ""


# Etiquetas de evento que se leen además de BIRT/DEAT/MARR → etiqueta legible
TAGS_EVENTO: dict[str, str] = {
    "BAPM": "Bautismo",
    "CHR": "Bautismo",
    "RESI": "Residencia",
    "OCCU": "Oficio",
    "EMIG": "Emigración",
    "IMMI": "Inmigración",
    "NATU": "Naturalización",
    "CONF": "Confirmación",
    "WILL": "Testamento",
    "PROB": "Tramitación de testamento",
    "BURI": "Sepultura",
    "CREM": "Cremación",
    "ADOP": "Adopción",
    "GRAD": "Graduación",
    "RETI": "Jubilación",
    "EVEN": "Evento",
}


def _texto_nota(nodo: Nodo) -> str:
    """Texto de una nota con sus `CONT` (línea nueva) y `CONC` (concatena) hijos."""
    partes = [nodo.valor]
    for h in nodo.hijos:
        if h.tag == "CONT":
            partes.append("\n" + h.valor)
        elif h.tag == "CONC":
            partes.append(h.valor)
    return "".join(partes).strip()


def _evento(h: Nodo) -> Evento:
    """Lee un evento: `DATE`, `PLAC`, `SOUR`, `NOTE` y, en `EVEN`, `TYPE` como etiqueta.
    En etiquetas con valor (`1 OCCU Jornalero`) la etiqueta queda «Oficio: Jornalero»."""
    d = h.primero("DATE")
    pl = h.primero("PLAC")
    tipo_txt = h.primero("TYPE")
    nota = h.primero("NOTE")
    if h.tag == "EVEN":
        etiqueta = tipo_txt.valor.strip() if tipo_txt else ""
    elif h.valor.strip():
        etiqueta = f"{TAGS_EVENTO[h.tag]}: {h.valor.strip()}"
    else:
        etiqueta = TAGS_EVENTO.get(h.tag, h.tag)
    return Evento(
        tipo=h.tag,
        etiqueta=etiqueta,
        fecha=d.valor if d else "",
        lugar=pl.valor if pl else "",
        fuentes=[x.valor for x in h.hijos if x.tag == "SOUR" and x.valor],
        nota=_texto_nota(nota) if nota else "",
    )


@dataclass
class Persona:
    id: str
    nombre: str = ""
    sexo: str = ""
    nacimiento: str = ""
    defuncion: str = ""
    fallecido: bool = False             # hay `1 DEAT` (con o sin `2 DATE`; `1 DEAT Y` cuenta)
    famc: list[Enlace] = field(default_factory=list)
    fams: list[str] = field(default_factory=list)
    fuentes: list[str] = field(default_factory=list)
    nota: str = ""                      # todas las notas unidas por saltos de línea
    notas: list[str] = field(default_factory=list)      # cada `1 NOTE` (con CONT/CONC)
    fuentes_nacimiento: list[str] = field(default_factory=list)    # SOUR bajo BIRT
    fuentes_defuncion: list[str] = field(default_factory=list)     # SOUR bajo DEAT
    nombres_alt: list[str] = field(default_factory=list)  # `1 NAME` posteriores (variantes)
    resn: list[str] = field(default_factory=list)
    lugar_nacimiento: str = ""
    lugar_defuncion: str = ""
    eventos: list[Evento] = field(default_factory=list)


@dataclass
class Familia:
    id: str
    marido: str | None = None
    mujer: str | None = None
    hijos: list[str] = field(default_factory=list)
    matrimonio: str = ""
    lugar_matrimonio: str = ""
    fuentes_matrimonio: list[str] = field(default_factory=list)    # SOUR bajo MARR
    eventos: list[Evento] = field(default_factory=list)


@dataclass
class Arbol:
    personas: dict[str, Persona] = field(default_factory=dict)
    familias: dict[str, Familia] = field(default_factory=dict)
    fuentes: dict[str, dict] = field(default_factory=dict)


def _parsear(texto: str) -> list[Nodo]:
    raices: list[Nodo] = []
    pila: list[Nodo] = []
    for n, cruda in enumerate(texto.splitlines(), 1):
        cruda = cruda.rstrip()
        if not cruda.strip():
            continue
        m = LINEA.match(cruda)
        if not m:
            raise ValueError(f"Línea {n} inválida: {cruda!r}")
        nivel, xref, tag, valor = int(m.group(1)), m.group(2), m.group(3), (m.group(4) or "").strip()
        nodo = Nodo(nivel, tag, valor, xref)
        while pila and pila[-1].nivel >= nivel:
            pila.pop()
        if pila:
            pila[-1].hijos.append(nodo)
        else:
            raices.append(nodo)
        pila.append(nodo)
    return raices


def _enlace(nodo_famc: Nodo) -> Enlace:
    e = Enlace(familia=nodo_famc.valor)
    for h in nodo_famc.hijos:
        if h.tag == "_CONF":
            e.confianza = h.valor.upper()
        elif h.tag == "_BASIS":
            e.base = h.valor.strip().lower()
        elif h.tag == "SOUR":
            e.fuentes.append(h.valor)
        elif h.tag in ("NOTE", "_NOTE"):
            e.nota = (e.nota + " " + _texto_nota(h)).strip()
    return e


def cargar(ruta: str | Path) -> Arbol:
    raices = _parsear(Path(ruta).read_text(encoding="utf-8"))
    arbol = Arbol()
    for r in raices:
        if r.tag == "INDI" and r.xref:
            p = Persona(id=r.xref)
            for h in r.hijos:
                if h.tag == "NAME":
                    nombre = h.valor.replace("/", "").replace("  ", " ").strip()
                    if not p.nombre:
                        p.nombre = nombre      # el primer NAME es el nombre principal
                    elif nombre and nombre not in p.nombres_alt:
                        p.nombres_alt.append(nombre)   # los siguientes, variantes
                elif h.tag == "SEX":
                    p.sexo = h.valor
                elif h.tag == "BIRT":
                    d = h.primero("DATE")
                    p.nacimiento = d.valor if d else ""
                    pl = h.primero("PLAC")
                    p.lugar_nacimiento = pl.valor if pl else ""
                    p.fuentes_nacimiento = [x.valor for x in h.hijos
                                            if x.tag == "SOUR" and x.valor]
                elif h.tag == "DEAT":
                    p.fallecido = True          # `1 DEAT` / `1 DEAT Y`: fallecida, fecha tal vez desconocida
                    d = h.primero("DATE")
                    p.defuncion = d.valor if d else ""
                    pl = h.primero("PLAC")
                    p.lugar_defuncion = pl.valor if pl else ""
                    p.fuentes_defuncion = [x.valor for x in h.hijos
                                           if x.tag == "SOUR" and x.valor]
                elif h.tag == "FAMC":
                    p.famc.append(_enlace(h))
                elif h.tag == "FAMS":
                    p.fams.append(h.valor)
                elif h.tag == "SOUR":
                    p.fuentes.append(h.valor)
                elif h.tag == "NOTE":
                    texto = _texto_nota(h)
                    if texto:
                        p.notas.append(texto)
                        p.nota = "\n".join(p.notas)
                elif h.tag == "RESN":
                    p.resn = [x.strip().lower() for x in h.valor.split(",") if x.strip()]
                elif h.tag in TAGS_EVENTO:
                    p.eventos.append(_evento(h))
            arbol.personas[p.id] = p
        elif r.tag == "FAM" and r.xref:
            f = Familia(id=r.xref)
            for h in r.hijos:
                if h.tag == "HUSB":
                    f.marido = h.valor
                elif h.tag == "WIFE":
                    f.mujer = h.valor
                elif h.tag == "CHIL":
                    f.hijos.append(h.valor)
                elif h.tag == "MARR":
                    d = h.primero("DATE")
                    f.matrimonio = d.valor if d else ""
                    pl = h.primero("PLAC")
                    f.lugar_matrimonio = pl.valor if pl else ""
                    f.fuentes_matrimonio = [x.valor for x in h.hijos
                                            if x.tag == "SOUR" and x.valor]
                elif h.tag in TAGS_EVENTO:
                    f.eventos.append(_evento(h))
            arbol.familias[f.id] = f
        elif r.tag == "SOUR" and r.xref:
            titulo = r.primero("TITL")
            arbol.fuentes[r.xref] = {"titulo": titulo.valor if titulo else ""}
    return arbol


def anio(fecha: str) -> int | None:
    """Primer año de cuatro cifras de la fecha (para mostrar y comparar a grosso modo)."""
    m = re.search(r"\b(\d{4})\b", fecha or "")
    return int(m.group(1)) if m else None


def anio_cota(fecha: str) -> int | None:
    """Año más tardío que la fecha permitiría para un nacimiento, o None si no se puede
    afirmar nada (para la cota fail-closed de privacidad).

    - Fecha con año normal (`1900`, `14 MAY 1900`, `ABT 1900`): ese año.
    - `BEF 1950`: 1950 (es lo más tarde que pudo ocurrir).
    - `BET 1890 AND 1920`: el extremo reciente, 1920.
    - `FROM 1890 TO 1910`: el extremo reciente, 1910.
    - `AFT 1900` o `FROM 1890` (intervalo abierto): **desconocido** (None): no hay
      extremo tardío, así que no se puede afirmar que ocurriera hace más de 110 años.
    """
    f = (fecha or "").strip().upper()
    if not f:
        return None
    anios = [int(a) for a in re.findall(r"\b(\d{4})\b", f)]
    if not anios:
        return None
    if f.startswith("AFT"):
        return None
    if f.startswith("FROM") and " TO " not in f:
        return None
    if f.startswith(("BET", "FROM", "BEF")):
        return anios[-1]
    return anios[0]


def privada(p: Persona) -> bool:
    """¿La persona lleva RESN privacy/confidential/private? (queda fuera de la exportación)."""
    return any(r in RESN_PRIVADAS for r in p.resn)


def anio_nacimiento_cota(p: Persona, arbol: "Arbol | None" = None) -> int | None:
    """Cota superior (conservadora) del año de nacimiento: su propia fecha de nacimiento o,
    si falta, la del descendiente con fecha más favorable: el hijo más joven menos
    `EDAD_MINIMA_PADRE` años y, transitivamente, cada nieto/nieto… menos 12 años por
    generación (nadie puede ser padre/madre antes de los 12). Se toma la cota MÁS ALTA
    (la más débil), que es la dirección segura para privacidad: presume viva en caso de duda.

    La fecha se lee con `anio_cota()` (fail-closed): `BET 1890 AND 1920` y
    `FROM 1890 TO 1910` usan su extremo reciente (1920 y 1910), `BEF 1950` usa 1950,
    `AFT 1900` (sin extremo tardío) y `FROM 1890` (intervalo abierto) cuentan como
    **fecha desconocida** (`None`): esa persona se presume viva salvo que otra cota
    segura (un descendiente datado) demuestre lo contrario. `ABT 1900` usa 1900.

    Devuelve None si no hay ningún dato que permita situar el nacimiento."""
    n = anio_cota(p.nacimiento)
    if n is not None:
        return n
    if arbol is None:
        return None
    cota: int | None = None
    frontera: list[tuple[str, int]] = [(p.id, 0)]   # (persona, profundidad)
    vistos = {p.id}
    while frontera:
        pid, prof = frontera.pop(0)
        for fid in arbol.personas[pid].fams:
            fam = arbol.familias.get(fid)
            for cid in (fam.hijos if fam else []):
                if cid in vistos:
                    continue
                vistos.add(cid)
                h = arbol.personas.get(cid)
                if not h:
                    continue
                hn = anio_cota(h.nacimiento)
                if hn is not None:
                    cand = hn - EDAD_MINIMA_PADRE * (prof + 1)
                    cota = cand if cota is None else max(cota, cand)
                frontera.append((cid, prof + 1))
    return cota


def es_vivo(p: Persona, arbol: "Arbol | None" = None, anio_ref: int | None = None,
            max_anios: int = ANIOS_VIVOS) -> bool:
    """¿Hay que tratarla como viva/privada (y exigir `1 RESN privacy`)? Fail-closed.

    - Con una fecha de defunción parseable (`2 DATE`) no se presume viva.
    - `1 DEAT` o `1 DEAT Y` sin fecha significan «fallecida, fecha desconocida»
      (`Persona.fallecido`): la privacidad se decide con la otra cota documentada
      (nacimiento propio o descendiente datado menos 12 años por generación). Si esa cota
      la sitúa hace más de `max_anios` (110) años, no se presume viva; si es reciente
      (dentro de 110 años) o no hay cota, se trata como viva/privada: no se puede
      demostrar que muriera hace más de 110 años.
    - Sin `DEAT` y sin datos para situar el nacimiento, se presume viva (regla 10).
    """
    if (p.defuncion or "").strip():
        return False
    ref = anio_ref if anio_ref is not None else date.today().year
    cota = anio_nacimiento_cota(p, arbol)
    if cota is None:
        return True                     # sin cota: ni viva ni fallecida sin fecha se sitúan
    return cota > ref - max_anios

# --------------------------------------------------------------------------- registros
RE_XREF_REGISTRO = re.compile(r"^0\s+(?:(@[^@]+@)\s+)?(\S+)")


def partir_registros(texto: str) -> list[list[str]]:
    """Parte un GEDCOM en registros de nivel 0 (cada uno, lista de líneas). Único punto de
    corte para exportadores y herramientas; ignora líneas en blanco."""
    regs: list[list[str]] = []
    for linea in texto.splitlines():
        if not linea.strip():
            continue
        if linea.startswith("0 "):
            regs.append([linea])
        elif regs:
            regs[-1].append(linea)
    return regs


def xid_registro(registro: list[str]) -> tuple[str | None, str | None]:
    """(xref, etiqueta) de la línea `0` de un registro (HEAD/TRLR no llevan xref)."""
    m = RE_XREF_REGISTRO.match(registro[0])
    return (m.group(1), m.group(2)) if m else (None, None)


# --------------------------------------------------------------------------- antepasados
# Si una persona se alcanza por varios caminos, gana la confianza MÁS ALTA: PROVEN >
# PROBABLE > PROVISIONAL > DISPUTED > SIN_CONF. La misma regla vale para cobertura,
# puerta de fase e informe de rama (todos usan `recorrer_antepasados`).
PRIORIDAD_CONF = {"PROVEN": 0, "PROBABLE": 1, "PROVISIONAL": 2, "DISPUTED": 3, "SIN_CONF": 4}


def recorrer_antepasados(arbol: "Arbol", raiz_id: str, max_gen: int = 24) -> list[dict[str, dict]]:
    """niveles[n][pid] = {confianza, familia, hijo, rol, fuentes} del enlace que trajo a ese
    antepasado desde su hijo en el nivel n-1 (nivel 0: la raíz, `confianza` = "RAIZ").
    Excluye `REFUTED`. Si un antepasado entra por dos caminos, se queda la confianza más alta
    (`PRIORIDAD_CONF`); el resto de campos, del camino de esa confianza."""
    niveles: list[dict[str, dict]] = [{
        raiz_id: {"confianza": "RAIZ", "familia": "", "hijo": "", "rol": "", "fuentes": []}
    }]
    for _ in range(max_gen):
        sig: dict[str, dict] = {}
        for child in niveles[-1]:
            for e in arbol.personas[child].famc:
                if e.confianza == "REFUTED":
                    continue
                fam = arbol.familias.get(e.familia)
                if not fam:
                    continue
                for rol, padre in (("Padre", fam.marido), ("Madre", fam.mujer)):
                    if not padre or padre not in arbol.personas:
                        continue
                    conf = e.confianza or "SIN_CONF"
                    reg = {"confianza": conf, "familia": e.familia, "hijo": child,
                           "rol": rol, "fuentes": list(e.fuentes)}
                    prev = sig.get(padre)
                    if prev is None or (PRIORIDAD_CONF.get(conf, 9)
                                        < PRIORIDAD_CONF.get(prev["confianza"], 9)):
                        sig[padre] = reg
        if not sig:
            break
        niveles.append(sig)
    return niveles


def generaciones_de(arbol: "Arbol", raiz_id: str, max_gen: int = 24) -> list[dict[str, str]]:
    """Vista simple de `recorrer_antepasados`: {pid: confianza} por generación."""
    return [{pid: d["confianza"] for pid, d in nivel.items()}
            for nivel in recorrer_antepasados(arbol, raiz_id, max_gen)]
