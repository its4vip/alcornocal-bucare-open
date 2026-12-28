"""Genera el árbol de EJEMPLO (familia ficticia Robledal–Ibarra) y sus fuentes.

El árbol de ejemplo existe para que quien adopte la plantilla vea el método funcionando:
una familia inventada, con un vínculo PROVEN por registro, uno PROVISIONAL por pista (con
`2 _BASIS`), uno REFUTED y uno DISPUTED (evidencia en conflicto) que se conservan con su
motivo.

Uso:  python tools/semilla_ejemplo.py     (escribe data/arbol.ged, fuentes.json, raiz.txt)
"""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"

# Ninguno de estos datos corresponde a personas reales: país, pueblo y personas son inventados.
TIPOS = [
    "registro_civil",
    "registro_parroquial",
    "testamento",
    "archivo_personal",
    "entrevista",
    "informe_genealogico",
    "compilacion_familiar",
    "libro",
    "prensa",
    "arbol_ajeno",
]

FUENTES = {
    "@S1@": {
        "tipo": "registro_civil",
        "titulo": "Partida de nacimiento de Lucía Robledal Ibarra (1979)",
        "archivo": "Registro Civil de Vereda Alta, libro 4, folio 12, acta 87",
        "paginas": "",
        "url": "",
        "imagen": "",
        "consultado": "2026-11-03",
        "cita": "Nació el día catorce de mayo de mil novecientos setenta y nueve... hija de "
                "Andrés Robledal Vela y de Carmen Ibarra Sanabria.",
        "nota": "Copia simple pedida en ventanilla; falta la imagen escaneada.",
        "transcripcion": "data/transcripciones/S1.md",
    },
    "@S2@": {
        "tipo": "registro_civil",
        "titulo": "Partida de nacimiento de Andrés Robledal Vela (1948)",
        "archivo": "Registro Civil de Vereda Alta, libro 2, folio 31, acta 14",
        "paginas": "",
        "url": "",
        "imagen": "",
        "consultado": "2026-11-03",
        "cita": "Nació el día veintidós de marzo de mil novecientos cuarenta y ocho... hijo de "
                "Tomás Robledal Lozano y de Matilde Vela Pardo.",
        "nota": "",
        "transcripcion": "",
    },
    "@S3@": {
        "tipo": "registro_civil",
        "titulo": "Partida de nacimiento de Carmen Ibarra Sanabria (1950)",
        "archivo": "Registro Civil de Vereda Alta, libro 3, folio 4, acta 52",
        "paginas": "",
        "url": "",
        "imagen": "",
        "consultado": "2026-11-03",
        "cita": "Nació el día treinta de agosto de mil novecientos cincuenta... hija de Julián "
                "Ibarra Nadal y de Antonia Sanabria Camps.",
        "nota": "",
        "transcripcion": "",
    },
    "@S4@": {
        "tipo": "registro_parroquial",
        "titulo": "Bautismo de Tomás Robledal Lozano (1918)",
        "archivo": "Parroquia de Santa Eulalia, Vereda Alta, libro de bautismos n.º 11, folio 63",
        "paginas": "",
        "url": "",
        "imagen": "",
        "consultado": "2026-11-20",
        "cita": "Tomás, hijo de Evaristo Robledal y de Paula Lozano, bautizado el dieciocho de "
                "junio de mil novecientos dieciocho.",
        "nota": "Lectura de la imagen del folio (manuscrito legible).",
        "transcripcion": "",
    },
    "@S5@": {
        "tipo": "registro_parroquial",
        "titulo": "Matrimonio de Julián Ibarra Nadal y Antonia Sanabria Camps (1943)",
        "archivo": "Parroquia de San Roque, Vereda Alta, libro de matrimonios n.º 9, folio 22",
        "paginas": "",
        "url": "",
        "imagen": "",
        "consultado": "2026-11-20",
        "cita": "Julián Ibarra Nadal, natural de Vereda Alta, y Antonia Sanabria Camps, "
                "contrajeron matrimonio el doce de septiembre de mil novecientos cuarenta y tres.",
        "nota": "",
        "transcripcion": "",
    },
    "@S6@": {
        "tipo": "entrevista",
        "titulo": "Entrevista grabada a Carmen Ibarra Sanabria (Vereda Alta, 2026-11-10)",
        "archivo": "Archivo familiar, audio de 42 min",
        "paginas": "",
        "url": "",
        "imagen": "",
        "consultado": "2026-11-10",
        "cita": "«Mis padres se casaron en San Roque; mi madre era de la casa de los Sanabria "
                "Camps, detrás de la plaza.»",
        "nota": "Fuente oral: fiable para lo que solo la familia sabe; las fechas exactas se "
                "confirman con el registro civil.",
        "transcripcion": "",
    },
    "@S7@": {
        "tipo": "informe_genealogico",
        "titulo": "Costados y entronques de la familia Robledal (1998)",
        "archivo": "Compilación de un genealogista local, Vereda Alta",
        "paginas": "14-17",
        "url": "",
        "imagen": "",
        "consultado": "2026-11-25",
        "cita": "«Tomás Robledal Lozano, casado con Matilde Vela Pardo; padres de Andrés, "
                "Antonio y Manuela.»",
        "nota": "Compilación sin aparato de citas: sirve de pista, no sostiene PROVEN.",
        "transcripcion": "",
    },
    "@S8@": {
        "tipo": "arbol_ajeno",
        "titulo": "Familias de Vereda Alta (árbol público de terceros)",
        "archivo": "Sitio de genealogía, autor desconocido",
        "paginas": "",
        "url": "https://ejemplo.invalid/arbol/robledal",
        "imagen": "",
        "consultado": "2026-12-01",
        "cita": "",
        "nota": "Árbol sin fuentes citadas: pistas, nunca prueba.",
        "transcripcion": "",
    },
    "@S9@": {
        "tipo": "registro_parroquial",
        "titulo": "Bautismo de Amalia Robledal Marín (1905)",
        "archivo": "Parroquia de Santa Eulalia, Vereda Alta, libro de bautismos n.º 10, folio 8",
        "paginas": "",
        "url": "",
        "imagen": "",
        "consultado": "2026-11-27",
        "cita": "Amalia, hija de Celestino Robledal y de Ángela Marín, bautizada el nueve de "
                "abril de mil novecientos cinco.",
        "nota": "",
        "transcripcion": "",
    },
}

# famc: (familia, confianza, [fuentes], motivo/nota[, base])  — `base` = 2 _BASIS opcional
PERSONAS = [
    {"id": "@I1@", "nombre": "Lucía /Robledal Ibarra/", "sexo": "F", "nac": "1979-05-14",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "resn": ["privacy"],
     "famc": [("@F1@", "PROVEN", ["@S1@"], "")]},
    {"id": "@I2@", "nombre": "Andrés /Robledal Vela/", "sexo": "M", "nac": "1948-03-22",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "defun": "2015-01-09", "lugar_defun": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "famc": [("@F2@", "PROVEN", ["@S2@"], "")], "fams": ["@F1@"],
     "fuentes": ["@S7@"],
     "eventos": [{"tipo": "EVEN", "etiqueta": "Censo", "fecha": "1955",
                  "lugar": "Puerto Nuevo, País de Ejemplo", "fuentes": ["@S7@"]}]},
    {"id": "@I3@", "nombre": "Carmen /Ibarra Sanabria/", "sexo": "F", "nac": "1950-08-30",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "resn": ["privacy"],
     "famc": [("@F3@", "PROVEN", ["@S3@", "@S6@"], "")], "fams": ["@F1@"],
     "nota": "Entrevistada el 2026-11-10 (S6)."},
    {"id": "@I4@", "nombre": "Tomás /Robledal Lozano/", "sexo": "M", "nac": "1918-06-11",
     "defun": "1990-02-04",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "famc": [("@F4@", "PROVEN", ["@S4@"], "")], "fams": ["@F2@"],
     "fuentes": ["@S7@"], "nota": "Jornalero en Vereda Alta.",
     "eventos": [
         {"tipo": "OCCU", "valor": "Jornalero", "fecha": "1940", "fuentes": ["@S7@"]},
         {"tipo": "RESI", "fecha": "1950", "lugar": "Montemar, País de Ejemplo",
          "fuentes": ["@S7@"]}]},
    {"id": "@I5@", "nombre": "Matilde /Vela Pardo/", "sexo": "F", "nac": "1920-01-27",
     "defun": "2001-11-03",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Montemar, País de Ejemplo",
     "fams": ["@F2@"], "fuentes": ["@S7@"]},
    {"id": "@I6@", "nombre": "Julián /Ibarra Nadal/", "sexo": "M", "nac": "1915-02-17",
     "defun": "1988-07-30",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "famc": [("@F5@", "PROVISIONAL", ["@S8@"],
               "Solo un árbol público lo enlaza con sus padres; falta registro.",
               "family_memory")],
     "fams": ["@F3@"], "fuentes": ["@S5@"]},
    {"id": "@I7@", "nombre": "Antonia /Sanabria Camps/", "sexo": "F", "nac": "1917-06-05",
     "defun": "1995-04-21",
     "lugar_nac": "Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "fams": ["@F3@"], "fuentes": ["@S5@", "@S7@"]},
    {"id": "@I8@", "nombre": "Marcos /Robledal Ibarra/", "sexo": "M", "nac": "1981-09-09",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "resn": ["privacy"],
     "famc": [("@F1@", "PROVISIONAL", ["@S8@"],
               "Hermano citado en el árbol público (S8); falta partida de nacimiento.")]},
    {"id": "@I9@", "nombre": "Evaristo /Robledal Ansó/", "sexo": "M", "nac": "ABT 1885",
     "defun": "1961-03-14",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "fams": ["@F4@"]},
    {"id": "@I10@", "nombre": "Paula /Lozano Tejera/", "sexo": "F", "nac": "ABT 1887",
     "defun": "1972-01-30",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Montemar, País de Ejemplo",
     "fams": ["@F4@"]},
    {"id": "@I11@", "nombre": "Amalia /Robledal Marín/", "sexo": "F", "nac": "1905-04-02",
     "defun": "1978-10-12",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Montemar, País de Ejemplo",
     "famc": [("@F4@", "REFUTED", ["@S8@", "@S9@"],
               "El árbol público (S8) la da por hija de Evaristo y Paula; el libro de bautismos "
               "(S9) la registra como hija de Celestino Robledal y Ángela Marín. Se conserva "
               "el enlace para memoria de la pista.")],
     "eventos": [{"tipo": "BAPM", "fecha": "1905-04-09",
                  "lugar": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
                  "fuentes": ["@S9@"],
                  "nota": "Hija de Celestino Robledal y Ángela Marín (S9)."}]},
    {"id": "@I12@", "nombre": "Rufino /Ibarra Godoy/", "sexo": "M", "nac": "ABT 1888",
     "defun": "1959-10-10",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "fams": ["@F5@"]},
    {"id": "@I13@", "nombre": "Dolores /Nadal Vilar/", "sexo": "F", "nac": "ABT 1890",
     "defun": "1968-05-22",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "fams": ["@F5@"]},
    {"id": "@I14@", "nombre": "Manuela /Robledal Lozano/", "sexo": "F", "nac": "1944-02-08",
     "defun": "2015-10-03",
     "lugar_nac": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "lugar_defun": "Montemar, País de Ejemplo",
     "famc": [("@F2@", "DISPUTED", ["@S7@", "@S8@"],
               "La compilación (S7) la da por hija de Tomás y Matilde; el árbol público (S8) "
               "la dice hija de Evaristo y Paula. Las dos versiones no se promedian: falta "
               "su partida de bautismo.")],
     "nota": "Caso ficticio de evidencia en conflicto (vínculo DISPUTED)."},
]

FAMILIAS = [
    {"id": "@F1@", "marido": "@I2@", "mujer": "@I3@", "hijos": ["@I1@", "@I8@"],
     "matrimonio": "1977-06-18", "lugar_matr": "Vereda Alta, Concejo de Montemar, País de Ejemplo"},
    {"id": "@F2@", "marido": "@I4@", "mujer": "@I5@", "hijos": ["@I2@", "@I14@"],
     "matrimonio": "1943-11-20", "lugar_matr": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "eventos": [{"tipo": "EVEN", "etiqueta": "Censo familiar", "fecha": "1950",
                  "lugar": "Puerto Nuevo, País de Ejemplo", "fuentes": ["@S7@"]}]},
    {"id": "@F3@", "marido": "@I6@", "mujer": "@I7@", "hijos": ["@I3@"],
     "matrimonio": "1943-09-12", "lugar_matr": "Vereda Alta, Concejo de Montemar, País de Ejemplo",
     "fuentes": ["@S5@"]},
    {"id": "@F4@", "marido": "@I9@", "mujer": "@I10@", "hijos": ["@I4@", "@I11@"],
     "matrimonio": "ABT 1908", "lugar_matr": "Vereda Alta, Concejo de Montemar, País de Ejemplo"},
    {"id": "@F5@", "marido": "@I12@", "mujer": "@I13@", "hijos": ["@I6@"],
     "matrimonio": "ABT 1912", "lugar_matr": "Vereda Alta, Concejo de Montemar, País de Ejemplo"},
]

RAIZ_ID = "@I1@"

GRUPOS = {
    "grupos": [
        {"id": "todos", "nombre": "Todos", "criterio": "todas las personas del árbol", "miembros": []},
        {"id": "robledal", "nombre": "Rama Robledal (paterna)", "criterio": "linaje por vía paterna",
         "miembros": ["@I2@", "@I4@", "@I5@", "@I9@", "@I10@", "@I11@"]},
    ]
}


def _lineas_evento(ev: dict) -> list[str]:
    """Líneas GEDCOM de un evento no vital (`RESI`, `OCCU`, `BAPM`, `EVEN`+`TYPE`…)."""
    tipo = ev["tipo"]
    if tipo == "EVEN":
        l = ["1 EVEN"]
        if ev.get("etiqueta"):
            l.append(f"2 TYPE {ev['etiqueta']}")
    elif ev.get("valor"):
        l = [f"1 {tipo} {ev['valor']}"]
    else:
        l = [f"1 {tipo}"]
    if ev.get("fecha"):
        l.append(f"2 DATE {ev['fecha']}")
    if ev.get("lugar"):
        l.append(f"2 PLAC {ev['lugar']}")
    for s in ev.get("fuentes", []):
        l.append(f"2 SOUR {s}")
    if ev.get("nota"):
        l.append(f"2 NOTE {ev['nota']}")
    return l


def gedcom() -> str:
    l = [
        "0 HEAD",
        "1 GEDC",
        "2 VERS 7.0",
        "2 FORM LINEAGE-LINKED",
        "1 CHAR UTF-8",
        "1 SOUR ALCORNOCAL-BUCARE-EJEMPLO",
        "1 NOTE Árbol de EJEMPLO: familia ficticia (Robledal-Ibarra). Lo genera "
        "tools/semilla_ejemplo.py; no editar a mano.",
    ]
    for p in PERSONAS:
        l += [f"0 {p['id']} INDI", f"1 NAME {p['nombre']}", f"1 SEX {p['sexo']}"]
        if p.get("resn"):
            l.append(f"1 RESN {','.join(p['resn'])}")
        if p.get("nac"):
            l += ["1 BIRT", f"2 DATE {p['nac']}"]
            if p.get("lugar_nac"):
                l.append(f"2 PLAC {p['lugar_nac']}")
        if p.get("defun"):
            l += ["1 DEAT", f"2 DATE {p['defun']}"]
            if p.get("lugar_defun"):
                l.append(f"2 PLAC {p['lugar_defun']}")
        for ev in p.get("eventos", []):
            l += _lineas_evento(ev)
        for item in p.get("famc", []):
            fam, conf, fuentes, nota = item[:4]
            base = item[4] if len(item) > 4 else ""
            l += [f"1 FAMC {fam}", f"2 _CONF {conf}"]
            if base:
                l.append(f"2 _BASIS {base}")
            l += [f"2 SOUR {s}" for s in fuentes]
            if nota:
                l.append(f"2 NOTE {nota}")
        for fam in p.get("fams", []):
            l.append(f"1 FAMS {fam}")
        for s in p.get("fuentes", []):
            l.append(f"1 SOUR {s}")
        if p.get("nota"):
            l.append(f"1 NOTE {p['nota']}")
    for f in FAMILIAS:
        l.append(f"0 {f['id']} FAM")
        if f.get("marido"):
            l.append(f"1 HUSB {f['marido']}")
        if f.get("mujer"):
            l.append(f"1 WIFE {f['mujer']}")
        for h in f.get("hijos", []):
            l.append(f"1 CHIL {h}")
        if f.get("matrimonio"):
            l += ["1 MARR", f"2 DATE {f['matrimonio']}"]
            if f.get("lugar_matr"):
                l.append(f"2 PLAC {f['lugar_matr']}")
        for ev in f.get("eventos", []):
            l += _lineas_evento(ev)
        for s in f.get("fuentes", []):
            l.append(f"1 SOUR {s}")
    for sid, datos in FUENTES.items():
        l += [f"0 {sid} SOUR", f"1 TITL {datos['titulo']}"]
    l.append("0 TRLR")
    return "\n".join(l) + "\n"


def main() -> int:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "arbol.ged").write_text(gedcom(), encoding="utf-8", newline="\n")
    (DATA / "fuentes.json").write_text(
        json.dumps({"tipos": TIPOS, "fuentes": FUENTES}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )
    (DATA / "raiz.txt").write_text(RAIZ_ID + "\n", encoding="utf-8", newline="\n")
    (DATA / "grupos.json").write_text(
        json.dumps(GRUPOS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito: {len(PERSONAS)} personas, {len(FAMILIAS)} familias, {len(FUENTES)} fuentes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
