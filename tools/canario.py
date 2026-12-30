"""Canario de fuga: planta datos secretos ficticios y comprueba que NO salen del lado privado.

Uso:
    python tools/canario.py            # construye el árbol canario en un directorio temporal,
                                       # exporta a versión pública, genera los informes públicos
                                       # y busca los tokens secretos en todo lo producido
    (salida 0 = limpio; salida 1 = fuga o búsqueda de control fallida)

Idea (regla 5: no concluir ausencia sin control): si el escáner no encuentra tampoco los
tokens de CONTROL, que sí deben aparecer en la exportación, la búsqueda está mal, no el
archivo. Nada del repo se toca: todo ocurre en directorios temporales.

Tokens secretos (nunca deben aparecer en `export/` ni en informes `--publico`):
    CANARIO-VIVO-7F3A   persona viva marcada `1 RESN privacy`
    CANARIO-NOTA-11BB   nota de persona con prefijo `privado:`
    CANARIO-FAM-21FA    nota `privado:` en una FAMILIA (nivel 1)
    CANARIO-HIJO-22BB   nota `privado:` bajo el BIRT de una persona pública (`2 NOTE`)
    CANARIO-FUENTE-C9D2 fuente citada solo por la persona privada
    canario@example.invalid / Calle Canario 123   PII dentro de la nota privada
Tokens de control (deben aparecer en la exportación para creer al escáner):
    CANARIO-CONTROL-0K9K
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from exportar_publico import exportar  # noqa: E402
from gedcom import cargar, privada  # noqa: E402

try:  # `reporte.py` existe en el repo abierto; en otros árboles solo se escanea la exportación
    import reporte  # noqa: E402
except ImportError:  # pragma: no cover
    reporte = None

TOKENS_SECRETOS = (
    "CANARIO-VIVO-7F3A",
    "CANARIO-NOTA-11BB",
    "CANARIO-FAM-21FA",
    "CANARIO-HIJO-22BB",
    "CANARIO-FUENTE-C9D2",
    "canario@example.invalid",
    "Calle Canario 123",
)
TOKENS_CONTROL = ("CANARIO-CONTROL-0K9K",)
PERSONA_PRIVADA = "@I3@"
PERSONA_PUBLICA = "@I2@"

_GED = """0 HEAD
1 GEDC
2 VERS 7.0
1 CHAR UTF-8
0 @I1@ INDI
1 NAME Abuelo /Publico/
1 SEX M
1 BIRT
2 DATE 1890
1 DEAT
2 DATE 1950
1 NOTE Raíz pública. {control}.
1 FAMS @F1@
0 @I2@ INDI
1 NAME Padre /Publico/
1 SEX M
1 BIRT
2 DATE 1920
2 NOTE privado: {hijo2}
2 CONT línea que continúa la nota privada del hijo.
1 DEAT
2 DATE 1990
1 NOTE Nodo de control. {control}.
1 FAMC @F1@
2 _CONF PROVEN
2 SOUR @S1@
1 FAMS @F2@
0 @I3@ INDI
1 NAME {vivo} /Vivo/
1 SEX M
1 BIRT
2 DATE 1985
1 RESN privacy
1 NOTE privado: {nota}; {correo}; {direccion}
1 SOUR @S2@
1 FAMC @F2@
2 _CONF PROVEN
2 SOUR @S1@
0 @I4@ INDI
1 NAME Hermana /Publica/
1 SEX F
1 BIRT
2 DATE 1950
1 DEAT
2 DATE 2020
1 FAMC @F2@
2 _CONF PROVEN
2 SOUR @S1@
0 @F1@ FAM
1 NOTE privado: {fam}
1 HUSB @I1@
1 CHIL @I2@
0 @F2@ FAM
1 HUSB @I2@
1 CHIL @I3@
1 CHIL @I4@
0 @S1@ SOUR
1 TITL Partida de control
0 @S2@ SOUR
1 TITL {fuente}
0 TRLR
"""


def texto_canario() -> str:
    return _GED.format(
        control=TOKENS_CONTROL[0],
        vivo=TOKENS_SECRETOS[0],
        nota=TOKENS_SECRETOS[1],
        correo=TOKENS_SECRETOS[5],
        direccion=TOKENS_SECRETOS[6],
        fuente=TOKENS_SECRETOS[4],
        fam=TOKENS_SECRETOS[2],
        hijo2=TOKENS_SECRETOS[3],
    )


def fuentes_canario() -> dict:
    return {
        "tipos": ["registro_civil", "entrevista", "arbol_ajeno"],
        "fuentes": {
            "@S1@": {
                "tipo": "registro_civil",
                "titulo": "Partida de control",
                "archivo": "Registro Civil canario, libro 0, folio 0",
                "cita": f"Documento de control: {TOKENS_CONTROL[0]}.",
                "consultado": "2026-01-01",
            },
            "@S2@": {
                "tipo": "entrevista",
                "titulo": TOKENS_SECRETOS[2],
                "cita": f"Entrevista secreta {TOKENS_SECRETOS[2]}.",
            },
        },
    }


def escribir_canario(base: Path) -> tuple[Path, Path]:
    """Escribe data/arbol.ged, data/fuentes.json y data/raiz.txt del árbol canario."""
    import json
    datos = base / "data"
    datos.mkdir(parents=True, exist_ok=True)
    ged_path = datos / "arbol.ged"
    fuentes_path = datos / "fuentes.json"
    ged_path.write_text(texto_canario(), encoding="utf-8", newline="\n")
    fuentes_path.write_text(json.dumps(fuentes_canario(), ensure_ascii=False, indent=2),
                            encoding="utf-8", newline="\n")
    (datos / "raiz.txt").write_text(PERSONA_PUBLICA, encoding="utf-8")
    return ged_path, fuentes_path


def escanear(textos: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """[(donde, token)] para cada token secreto presente en alguno de los textos."""
    return [(donde, tok) for donde, texto in textos for tok in TOKENS_SECRETOS if tok in texto]


def auditar(base: Path, salida: Path, hoy: str = "2026-01-01") -> dict:
    """Construye el canario en `base`, exporta a `salida`, genera los informes públicos y
    escanea todo. Devuelve {'fugas': [(donde, token)], 'control': [tokens hallados],
    'revisados': nº de textos escaneados}."""
    ged_path, fuentes_path = escribir_canario(base)
    exportar(ged_path, fuentes_path, salida, hoy)

    textos: list[tuple[str, str]] = []
    for f in sorted(salida.rglob("*")):
        if f.is_file():
            textos.append((f"export/{f.relative_to(salida).as_posix()}",
                           f.read_text(encoding="utf-8", errors="replace")))
    if reporte is not None:
        doc_pub = reporte.generar_persona(base, PERSONA_PUBLICA, publico=True, hoy=hoy)
        doc_rama = reporte.generar_rama(base, PERSONA_PUBLICA, publico=True, hoy=hoy)
        doc_estado = reporte.generar_estado(base, hoy=hoy, publico=True)
        doc_fuentes = reporte.generar_fuentes(base, hoy=hoy, publico=True)
        # estado con la raíz privada: el modo público no debe nombrarla ni por id ni por nombre
        raiz_txt = base / "data" / "raiz.txt"
        raiz_txt.write_text(PERSONA_PRIVADA, encoding="utf-8")
        try:
            doc_estado_priv = reporte.generar_estado(base, hoy=hoy, publico=True)
        finally:
            raiz_txt.write_text(PERSONA_PUBLICA, encoding="utf-8")
        for nombre, doc in (("persona-publico", doc_pub), ("rama-publico", doc_rama),
                            ("estado-publico", doc_estado), ("estado-raiz-privada", doc_estado_priv),
                            ("fuentes-publico", doc_fuentes)):
            textos.append((f"informe:{nombre}.md", doc.markdown()))
            textos.append((f"informe:{nombre}.html", doc.html()))

    fugas = escanear(textos)
    juntos = "\n".join(t for _, t in textos)
    control = [tok for tok in TOKENS_CONTROL if tok in juntos]
    revisados = [donde for donde, _ in textos]
    return {"fugas": fugas, "control": control, "revisados": len(revisados), "textos": revisados}


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="canario-") as tmp:
        base = Path(tmp) / "base"
        salida = Path(tmp) / "export"
        res = auditar(base, salida)
    print(f"Canario de fuga · textos escaneados: {res['revisados']}")
    print(f"  control encontrado: {', '.join(res['control']) or '¡NINGUNO! (la búsqueda no es fiable)'}")
    if res["fugas"]:
        print(f"✗ FUGA: {len(res['fugas'])} hallazgo(s)")
        for donde, tok in res["fugas"]:
            print(f"  - {tok} en {donde}")
    if res["fugas"] or not res["control"]:
        return 1
    print("✓ canario de fuga: ningún secreto sale en export/ ni en los informes públicos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
