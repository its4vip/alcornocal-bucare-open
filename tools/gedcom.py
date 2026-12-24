"""Lector/escritor GEDCOM mínimo (GEDCOM 7, UTF-8).

Uso:
    from gedcom import cargar
    arbol = cargar("data/arbol.ged")
    arbol.personas["@I1@"].nombre

Convenciones del proyecto (etiquetas propias, prefijo _):
    1 FAMC @F1@
    2 _CONF PROVEN|PROBABLE|PROVISIONAL|REFUTED
    2 SOUR @S1@          cita que sostiene el vínculo
    2 NOTE ...           motivo (obligatorio si el vínculo está REFUTED)

Privacidad (etiqueta estándar de GEDCOM 7):
    1 RESN privacy       persona viva o privada: queda fuera de la exportación pública
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

LINEA = re.compile(r"^(\d+)\s+(?:(@[^@]+@)\s+)?([A-Za-z_0-9]+)(?:\s(.*))?$")
CONFIANZAS = ("PROVEN", "PROBABLE", "PROVISIONAL", "REFUTED")
# Tipos de fuente que nunca sostienen un vínculo PROVEN (son pistas, no pruebas).
NO_SOSTIENEN_PROVEN = ("", "arbol_ajeno")
# Valores de RESN que marcan a una persona como privada (viva o no exportable).
RESN_PRIVADAS = ("privacy", "confidential", "private")
# Se presume viva a quien no tiene fecha de defunción y nació en los últimos N años.
ANIOS_VIVOS = 110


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
    fuentes: list[str] = field(default_factory=list)
    nota: str = ""


@dataclass
class Persona:
    id: str
    nombre: str = ""
    sexo: str = ""
    nacimiento: str = ""
    defuncion: str = ""
    famc: list[Enlace] = field(default_factory=list)
    fams: list[str] = field(default_factory=list)
    fuentes: list[str] = field(default_factory=list)
    nota: str = ""
    resn: list[str] = field(default_factory=list)


@dataclass
class Familia:
    id: str
    marido: str | None = None
    mujer: str | None = None
    hijos: list[str] = field(default_factory=list)
    matrimonio: str = ""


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
        elif h.tag == "SOUR":
            e.fuentes.append(h.valor)
        elif h.tag in ("NOTE", "_NOTE"):
            e.nota = (e.nota + " " + h.valor).strip()
    return e


def cargar(ruta: str | Path) -> Arbol:
    raices = _parsear(Path(ruta).read_text(encoding="utf-8"))
    arbol = Arbol()
    for r in raices:
        if r.tag == "INDI" and r.xref:
            p = Persona(id=r.xref)
            for h in r.hijos:
                if h.tag == "NAME":
                    p.nombre = h.valor.replace("/", "").replace("  ", " ").strip()
                elif h.tag == "SEX":
                    p.sexo = h.valor
                elif h.tag == "BIRT":
                    d = h.primero("DATE")
                    p.nacimiento = d.valor if d else ""
                elif h.tag == "DEAT":
                    d = h.primero("DATE")
                    p.defuncion = d.valor if d else ""
                elif h.tag == "FAMC":
                    p.famc.append(_enlace(h))
                elif h.tag == "FAMS":
                    p.fams.append(h.valor)
                elif h.tag == "SOUR":
                    p.fuentes.append(h.valor)
                elif h.tag == "NOTE":
                    p.nota = h.valor
                elif h.tag == "RESN":
                    p.resn = [x.strip().lower() for x in h.valor.split(",") if x.strip()]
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
            arbol.familias[f.id] = f
        elif r.tag == "SOUR" and r.xref:
            titulo = r.primero("TITL")
            arbol.fuentes[r.xref] = {"titulo": titulo.valor if titulo else ""}
    return arbol


def anio(fecha: str) -> int | None:
    m = re.search(r"\b(\d{4})\b", fecha or "")
    return int(m.group(1)) if m else None


def privada(p: Persona) -> bool:
    """¿La persona lleva RESN privacy/confidential/private? (queda fuera de la exportación)."""
    return any(r in RESN_PRIVADAS for r in p.resn)
