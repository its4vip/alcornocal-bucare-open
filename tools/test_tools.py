"""Pruebas de herramientas: python tools/test_tools.py  (o python -m unittest discover tools)

Cada prueba construye un GEDCOM mínimo en un directorio temporal y comprueba que la puerta
de integridad acepta lo válido y rechaza lo que debe rechazar.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

from cobertura import cobertura  # noqa: E402
from gedcom import cargar  # noqa: E402
from verify import verificar  # noqa: E402

CABECERA = "0 HEAD\n1 GEDC\n2 VERS 7.0\n1 CHAR UTF-8\n"
TIPOS = ["registro_civil", "registro_parroquial", "entrevista", "arbol_ajeno"]


def ged(*cuerpos: str) -> str:
    return CABECERA + "\n".join(cuerpos) + "\n0 TRLR\n"


PADRES = (
    "0 @I1@ INDI\n1 NAME Padre /De Ejemplo/\n1 SEX M\n1 BIRT\n2 DATE 1910\n1 FAMS @F1@\n"
    "0 @I2@ INDI\n1 NAME Madre /De Ejemplo/\n1 SEX F\n1 BIRT\n2 DATE 1912\n1 FAMS @F1@\n"
    "0 @F1@ FAM\n1 HUSB @I1@\n1 WIFE @I2@\n1 CHIL @I3@\n"
)
HIJO = "0 @I3@ INDI\n1 NAME Hijo /De Ejemplo/\n1 SEX M\n1 BIRT\n2 DATE 1940\n1 FAMC @F1@\n"
FUENTE = (
    "0 @S1@ SOUR\n1 TITL Partida de nacimiento\n"
    "0 @S2@ SOUR\n1 TITL Árbol público de terceros\n"
)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.fuentes = self.dir / "fuentes.json"
        self.fuentes.write_text(
            json.dumps({"tipos": TIPOS, "fuentes": {
                "@S1@": {"tipo": "registro_civil", "titulo": "Partida"},
                "@S2@": {"tipo": "arbol_ajeno", "titulo": "Árbol público"},
            }}, ensure_ascii=False),
            encoding="utf-8",
        )

    def tearDown(self):
        self._tmp.cleanup()

    def escribir(self, texto: str, nombre: str = "t.ged") -> Path:
        ruta = self.dir / nombre
        ruta.write_text(texto, encoding="utf-8")
        return ruta

    def errores(self, texto: str) -> list[str]:
        return verificar(self.escribir(texto), self.fuentes)


class TestParser(Base):
    def test_lee_personas_familias_y_nombre_sin_barras(self):
        arbol = cargar(self.escribir(ged(PADRES, HIJO, FUENTE)))
        self.assertEqual(len(arbol.personas), 3)
        self.assertEqual(len(arbol.familias), 1)
        self.assertEqual(arbol.personas["@I3@"].nombre, "Hijo De Ejemplo")
        self.assertEqual(sorted(arbol.fuentes), ["@S1@", "@S2@"])

    def test_sin_xref_con_arroba_no_hay_personas(self):
        texto = "0 HEAD\n1 GEDC\n2 VERS 7.0\n0 I1 INDI\n1 NAME Sin /Formato/\n0 TRLR\n"
        errores = verificar(self.escribir(texto), self.fuentes)
        self.assertTrue(any("ninguna persona" in e for e in errores), errores)

    def test_enlace_lee_confianza_fuentes_y_nota(self):
        texto = ged(PADRES, "0 @I3@ INDI\n1 NAME Hijo /De Ejemplo/\n1 FAMC @F1@\n"
                            "2 _CONF REFUTED\n2 SOUR @S2@\n2 NOTE motivo del descarte\n", FUENTE)
        e = cargar(self.escribir(texto)).personas["@I3@"].famc[0]
        self.assertEqual((e.confianza, e.fuentes, e.nota), ("REFUTED", ["@S2@"], "motivo del descarte"))


class TestPuerta(Base):
    def test_valido_pasa(self):
        texto = ged(PADRES, HIJO + "2 _CONF PROVEN\n2 SOUR @S1@\n", FUENTE)
        self.assertEqual(self.errores(texto), [])

    def test_proven_sin_conf_falla(self):
        errores = self.errores(ged(PADRES, HIJO, FUENTE))
        self.assertTrue(any("sin _CONF" in e for e in errores), errores)

    def test_proven_solo_con_arbol_ajeno_falla(self):
        texto = ged(PADRES, HIJO + "2 _CONF PROVEN\n2 SOUR @S2@\n", FUENTE)
        errores = self.errores(texto)
        self.assertTrue(any("árbol ajeno no puede sostener PROVEN" in e for e in errores), errores)

    def test_conf_invalida_falla(self):
        texto = ged(PADRES, HIJO + "2 _CONF SEGURO\n2 SOUR @S1@\n", FUENTE)
        self.assertTrue(any("_CONF inválido" in e for e in self.errores(texto)))

    def test_vinculo_sin_fuente_falla(self):
        texto = ged(PADRES, HIJO + "2 _CONF PROBABLE\n", FUENTE)
        self.assertTrue(any("sin ninguna fuente" in e for e in self.errores(texto)))

    def test_fuente_no_declarada_falla(self):
        texto = ged(PADRES, HIJO + "2 _CONF PROVEN\n2 SOUR @S9@\n", FUENTE)
        self.assertTrue(any("no declarada" in e for e in self.errores(texto)))

    def test_fuente_fuera_de_taxonomia_falla(self):
        self.fuentes.write_text(json.dumps({"tipos": TIPOS, "fuentes": {
            "@S1@": {"tipo": "cotilleo", "titulo": "x"}}}), encoding="utf-8")
        texto = ged(PADRES, HIJO + "2 _CONF PROVEN\n2 SOUR @S1@\n", FUENTE)
        self.assertTrue(any("fuera de la taxonomía" in e for e in self.errores(texto)))

    def test_refuted_sin_motivo_falla(self):
        texto = ged(PADRES, HIJO + "2 _CONF REFUTED\n2 SOUR @S2@\n", FUENTE)
        errores = self.errores(texto)
        self.assertTrue(any("REFUTED sin motivo" in e for e in errores), errores)

    def test_refuted_con_motivo_pasa(self):
        texto = ged(PADRES, HIJO + "2 _CONF REFUTED\n2 SOUR @S2@\n2 NOTE otro registro lo desmiente\n", FUENTE)
        self.assertEqual(self.errores(texto), [])

    def test_id_duplicado_falla(self):
        self.assertTrue(any("ID duplicado" in e for e in self.errores(ged(PADRES, HIJO, HIJO, FUENTE))))

    def test_referencia_colgante_falla(self):
        texto = ged("0 @I1@ INDI\n1 NAME Solo /Uno/\n1 FAMC @F9@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n", FUENTE)
        self.assertTrue(any("inexistente" in e for e in self.errores(texto)))

    def test_ciclo_falla(self):
        texto = ged(
            "0 @I1@ INDI\n1 NAME A /Uno/\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n1 FAMS @F2@\n"
            "0 @I2@ INDI\n1 NAME B /Dos/\n1 FAMC @F2@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n1 FAMS @F1@\n"
            "0 @F1@ FAM\n1 HUSB @I2@\n1 CHIL @I1@\n"
            "0 @F2@ FAM\n1 WIFE @I1@\n1 CHIL @I2@\n", FUENTE)
        self.assertTrue(any("ciclo" in e for e in self.errores(texto)))

    def test_edad_imposible_falla(self):
        texto = ged(
            "0 @I1@ INDI\n1 NAME Padre /Viejo/\n1 SEX M\n1 BIRT\n2 DATE 1800\n1 FAMS @F1@\n"
            "0 @I3@ INDI\n1 NAME Hijo /Tardio/\n1 SEX M\n1 BIRT\n2 DATE 1940\n1 FAMC @F1@\n"
            "2 _CONF PROVISIONAL\n2 SOUR @S2@\n"
            "0 @F1@ FAM\n1 HUSB @I1@\n1 CHIL @I3@\n", FUENTE)
        self.assertTrue(any("imposible" in e for e in self.errores(texto)))

    def test_defuncion_anterior_al_nacimiento_falla(self):
        texto = ged(PADRES, "0 @I3@ INDI\n1 NAME Hijo /De Ejemplo/\n1 BIRT\n2 DATE 1940\n"
                            "1 DEAT\n2 DATE 1930\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n", FUENTE)
        self.assertTrue(any("anterior al nacimiento" in e for e in self.errores(texto)))


class TestEjemploYCoordenadas(Base):
    def test_arbol_de_ejemplo_pasa_la_puerta(self):
        datos = TOOLS.parent / "data"
        self.assertEqual(verificar(datos / "arbol.ged", datos / "fuentes.json"), [])

    def test_cobertura_del_ejemplo(self):
        datos = TOOLS.parent / "data"
        arbol, filas = cobertura(datos / "arbol.ged", "@I1@")
        self.assertEqual(len(arbol.personas), 13)
        self.assertEqual(len(arbol.familias), 5)
        gens = {n: (enc, pro) for n, _, enc, pro in filas}
        self.assertEqual(gens[1], (2, 2))   # Andrés y Carmen, ambos PROVEN
        # la cobertura cuenta la confianza del vínculo que trae a la pareja: un matrimonio
        # documentado (PROVEN) suma dos personas PROVEN en la generación siguiente
        self.assertEqual(gens[2], (4, 4))
        # Tomás llegó por PROVEN (Evaristo y Paula cuentan PROVEN); Julián por PROVISIONAL
        self.assertEqual(gens[3], (4, 2))
        self.assertEqual(len(filas), 4)

    def test_raiz_en_archivo(self):
        self.assertEqual((TOOLS.parent / "data" / "raiz.txt").read_text(encoding="utf-8").strip(), "@I1@")


if __name__ == "__main__":
    unittest.main(verbosity=2)
