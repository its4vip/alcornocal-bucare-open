"""Pruebas de herramientas: python tools/test_tools.py  (o python -m unittest discover tools)

Cada prueba construye un GEDCOM mínimo en un directorio temporal y comprueba que la puerta
de integridad acepta lo válido y rechaza lo que debe rechazar.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

from cobertura import cobertura  # noqa: E402
from cobertura_negativa import validar as validar_cobertura  # noqa: E402
from exportar_publico import exportar  # noqa: E402
from gedcom import anio, cargar, privada  # noqa: E402
import puerta_fase as pf  # noqa: E402
import reporte  # noqa: E402
from verify import verificar  # noqa: E402

CABECERA = "0 HEAD\n1 GEDC\n2 VERS 7.0\n1 CHAR UTF-8\n"
TIPOS = ["registro_civil", "registro_parroquial", "entrevista", "arbol_ajeno"]


def ged(*cuerpos: str) -> str:
    return CABECERA + "\n".join(cuerpos) + "\n0 TRLR\n"


PADRES = (
    "0 @I1@ INDI\n1 NAME Padre /De Ejemplo/\n1 SEX M\n1 BIRT\n2 DATE 1910\n1 DEAT\n2 DATE 1980\n1 FAMS @F1@\n"
    "0 @I2@ INDI\n1 NAME Madre /De Ejemplo/\n1 SEX F\n1 BIRT\n2 DATE 1912\n1 DEAT\n2 DATE 1990\n1 FAMS @F1@\n"
    "0 @F1@ FAM\n1 HUSB @I1@\n1 WIFE @I2@\n1 CHIL @I3@\n"
)
HIJO = (
    "0 @I3@ INDI\n1 NAME Hijo /De Ejemplo/\n1 SEX M\n1 BIRT\n2 DATE 1940\n1 DEAT\n2 DATE 2010\n"
    "1 FAMC @F1@\n"
)
FUENTE = (
    "0 @S1@ SOUR\n1 TITL Partida de nacimiento\n"
    "0 @S2@ SOUR\n1 TITL Árbol público de terceros\n"
)
FICHA_S1 = {
    "tipo": "registro_civil", "titulo": "Partida de nacimiento",
    "archivo": "Registro Civil, libro 1, folio 2",
    "cita": "Nació el doce de mayo de mil novecientos cuarenta, hijo de...",
    "consultado": "2026-11-03", "imagen": "acopio/partida.jpg", "transcripcion": "data/t/S1.md",
}


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.fuentes = self.dir / "fuentes.json"
        self.fuentes.write_text(
            json.dumps({"tipos": TIPOS, "fuentes": {
                "@S1@": dict(FICHA_S1),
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
        texto = ged("0 @I1@ INDI\n1 NAME Solo /Uno/\n1 RESN privacy\n1 FAMC @F9@\n"
                    "2 _CONF PROVISIONAL\n2 SOUR @S2@\n", FUENTE)
        self.assertTrue(any("inexistente" in e for e in self.errores(texto)))

    def test_ciclo_falla(self):
        texto = ged(
            "0 @I1@ INDI\n1 NAME A /Uno/\n1 BIRT\n2 DATE 1900\n1 DEAT\n2 DATE 1970\n1 FAMC @F1@\n"
            "2 _CONF PROVISIONAL\n2 SOUR @S2@\n1 FAMS @F2@\n"
            "0 @I2@ INDI\n1 NAME B /Dos/\n1 BIRT\n2 DATE 1902\n1 DEAT\n2 DATE 1972\n1 FAMC @F2@\n"
            "2 _CONF PROVISIONAL\n2 SOUR @S2@\n1 FAMS @F1@\n"
            "0 @F1@ FAM\n1 HUSB @I2@\n1 CHIL @I1@\n"
            "0 @F2@ FAM\n1 WIFE @I1@\n1 CHIL @I2@\n", FUENTE)
        self.assertTrue(any("ciclo" in e for e in self.errores(texto)))

    def test_edad_imposible_falla(self):
        texto = ged(
            "0 @I1@ INDI\n1 NAME Padre /Viejo/\n1 SEX M\n1 BIRT\n2 DATE 1800\n1 DEAT\n2 DATE 1850\n1 FAMS @F1@\n"
            "0 @I3@ INDI\n1 NAME Hijo /Tardio/\n1 SEX M\n1 BIRT\n2 DATE 1940\n1 DEAT\n2 DATE 2000\n1 FAMC @F1@\n"
            "2 _CONF PROVISIONAL\n2 SOUR @S2@\n"
            "0 @F1@ FAM\n1 HUSB @I1@\n1 CHIL @I3@\n", FUENTE)
        self.assertTrue(any("imposible" in e for e in self.errores(texto)))

    def test_defuncion_anterior_al_nacimiento_falla(self):
        texto = ged(PADRES, "0 @I3@ INDI\n1 NAME Hijo /De Ejemplo/\n1 BIRT\n2 DATE 1940\n"
                            "1 DEAT\n2 DATE 1930\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n", FUENTE)
        self.assertTrue(any("anterior al nacimiento" in e for e in self.errores(texto)))


class TestPrivacidad(Base):
    VIVO = ("0 @I3@ INDI\n1 NAME Hijo /Vivo/\n1 SEX M\n1 BIRT\n2 DATE 1940\n1 FAMC @F1@\n"
            "2 _CONF PROVISIONAL\n2 SOUR @S2@\n")

    def test_sin_defuncion_sin_resn_falla(self):
        errores = self.errores(ged(PADRES, self.VIVO, FUENTE))
        self.assertTrue(any("RESN privacy" in e for e in errores), errores)

    def test_sin_defuncion_con_resn_pasa(self):
        texto = ged(PADRES, self.VIVO.replace("1 FAMC", "1 RESN privacy\n1 FAMC"), FUENTE)
        self.assertEqual(self.errores(texto), [])

    def test_parser_lee_resn_y_privada(self):
        arbol = cargar(self.escribir(ged("0 @I1@ INDI\n1 NAME X /Y/\n1 RESN privacy,confidential\n", FUENTE)))
        self.assertEqual(arbol.personas["@I1@"].resn, ["privacy", "confidential"])
        self.assertTrue(privada(arbol.personas["@I1@"]))

    def test_proven_sin_cita_falla(self):
        self.fuentes.write_text(json.dumps({"tipos": TIPOS, "fuentes": {
            "@S1@": {"tipo": "registro_civil", "titulo": "Partida", "archivo": "libro 1, folio 2"},
            "@S2@": {"tipo": "arbol_ajeno", "titulo": "Árbol"}}}), encoding="utf-8")
        texto = ged(PADRES, HIJO + "2 _CONF PROVEN\n2 SOUR @S1@\n", FUENTE)
        self.assertTrue(any("cita" in e for e in self.errores(texto)))

    def test_proven_sin_archivo_falla(self):
        self.fuentes.write_text(json.dumps({"tipos": TIPOS, "fuentes": {
            "@S1@": {"tipo": "registro_civil", "titulo": "Partida", "cita": "Nació..."},
            "@S2@": {"tipo": "arbol_ajeno", "titulo": "Árbol"}}}), encoding="utf-8")
        texto = ged(PADRES, HIJO + "2 _CONF PROVEN\n2 SOUR @S1@\n", FUENTE)
        self.assertTrue(any("archivo" in e for e in self.errores(texto)))

    def test_antepasados_sin_defuncion_no_requieren_resn(self):
        texto = ged(
            "0 @I1@ INDI\n1 NAME Antiguo /Sin Fechas/\n"
            "0 @I2@ INDI\n1 NAME Antepasado /Viejo/\n1 SEX M\n1 BIRT\n2 DATE 1700\n1 FAMS @F1@\n"
            "0 @I3@ INDI\n1 NAME Hijo /Viejo/\n1 SEX M\n1 BIRT\n2 DATE 1730\n1 DEAT\n2 DATE 1800\n"
            "1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n"
            "0 @F1@ FAM\n1 HUSB @I2@\n1 CHIL @I3@\n", FUENTE)
        self.assertEqual(self.errores(texto), [])

    def test_nacido_hace_cien_anios_sin_defuncion_requiere_resn(self):
        anio_vivo = date.today().year - 100
        texto = ged(
            "0 @I1@ INDI\n1 NAME Antepasado /Viejo/\n1 SEX M\n1 BIRT\n2 DATE 1800\n1 DEAT\n2 DATE 1850\n1 FAMS @F1@\n"
            "0 @I3@ INDI\n1 NAME Reciente /Sin Defuncion/\n1 SEX M\n"
            f"1 BIRT\n2 DATE {anio_vivo}\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n"
            "0 @F1@ FAM\n1 HUSB @I1@\n1 CHIL @I3@\n", FUENTE)
        self.assertTrue(any("RESN privacy" in e for e in self.errores(texto)))


class TestExport(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.datos = TOOLS.parent / "data"

    def tearDown(self):
        self._tmp.cleanup()

    def _export_ejemplo(self, nombre: str = "out"):
        out = self.dir / nombre
        informe = exportar(self.datos / "arbol.ged", self.datos / "fuentes.json", out, "2026-12-24")
        return out, informe

    def test_export_saca_privadas_y_pasa_puerta(self):
        out, _ = self._export_ejemplo()
        texto = (out / "arbol.ged").read_text(encoding="utf-8")
        for pid in ("@I1@", "@I3@", "@I8@"):
            self.assertNotIn(f"0 {pid} INDI", texto)
        self.assertIsNone(re.search(r"^1 RESN ", texto, re.M))
        self.assertEqual(verificar(out / "arbol.ged", out / "fuentes.json"), [])

    def test_export_sin_fuentes_huerfanas(self):
        out, _ = self._export_ejemplo()
        texto = (out / "arbol.ged").read_text(encoding="utf-8")
        fuentes = json.loads((out / "fuentes.json").read_text(encoding="utf-8"))["fuentes"]
        citadas = set(re.findall(r"SOUR (@S\d+@)", texto))
        self.assertEqual(citadas, set(fuentes))
        self.assertNotIn("@S1@", fuentes)  # solo la citaba una persona privada

    def test_export_informe_cuenta(self):
        out, inf = self._export_ejemplo()
        self.assertEqual(inf["personas_excluidas_resn"], ["@I1@", "@I3@", "@I8@"])
        self.assertEqual(inf["personas_publicas"], 10)
        self.assertEqual(inf["fuentes_omitidas"], ["@S1@", "@S3@", "@S6@"])
        self.assertTrue((out / "INFORME.md").exists())

    def test_export_vacia_rutas_locales(self):
        out, _ = self._export_ejemplo()
        fuentes = json.loads((out / "fuentes.json").read_text(encoding="utf-8"))["fuentes"]
        for f in fuentes.values():
            self.assertEqual(f["imagen"], "")
            self.assertEqual(f["transcripcion"], "")

    def test_export_familia_solo_con_hijo(self):
        g = self.dir / "a.ged"
        g.write_text(ged(
            "0 @I1@ INDI\n1 NAME Madre /Privada/\n1 RESN privacy\n1 FAMS @F1@\n"
            "0 @I2@ INDI\n1 NAME Padre /Privado/\n1 RESN privacy\n1 FAMS @F1@\n"
            "0 @I3@ INDI\n1 NAME Hijo /Publico/\n1 BIRT\n2 DATE 1940\n1 DEAT\n2 DATE 2010\n"
            "1 FAMC @F1@\n2 _CONF PROVEN\n2 SOUR @S1@\n"
            "0 @F1@ FAM\n1 HUSB @I2@\n1 WIFE @I1@\n1 CHIL @I3@\n", FUENTE), encoding="utf-8")
        f = self.dir / "f.json"
        f.write_text(json.dumps({"tipos": TIPOS, "fuentes": {"@S1@": dict(FICHA_S1)}},
                                ensure_ascii=False), encoding="utf-8")
        out = self.dir / "o"
        inf = exportar(g, f, out, "2026-12-24")
        texto = (out / "arbol.ged").read_text(encoding="utf-8")
        self.assertNotIn("HUSB", texto)
        self.assertNotIn("WIFE", texto)
        self.assertIn("1 CHIL @I3@", texto)
        self.assertIn("2 _CONF PROVEN", texto)
        self.assertEqual(inf["personas_publicas"], 1)
        self.assertEqual(verificar(out / "arbol.ged", out / "fuentes.json"), [])

    def test_export_omite_nota_privada(self):
        g = self.dir / "n.ged"
        g.write_text(ged(
            PADRES,
            "0 @I3@ INDI\n1 NAME Hijo /De Ejemplo/\n1 BIRT\n2 DATE 1940\n1 DEAT\n2 DATE 2010\n"
            "1 NOTE privado: teléfono 555-0100\n1 NOTE Público: jornalero\n"
            "1 FAMC @F1@\n2 _CONF PROVEN\n2 SOUR @S1@\n", FUENTE), encoding="utf-8")
        f = self.dir / "nf.json"
        f.write_text(json.dumps({"tipos": TIPOS, "fuentes": {
            "@S1@": dict(FICHA_S1), "@S2@": {"tipo": "arbol_ajeno", "titulo": "Árbol"}}},
            ensure_ascii=False), encoding="utf-8")
        out = self.dir / "no"
        exportar(g, f, out, "2026-12-24")
        texto = (out / "arbol.ged").read_text(encoding="utf-8")
        self.assertNotIn("555-0100", texto)
        self.assertIn("jornalero", texto)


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


def arbol_binario(gen: int, conf_nivel: dict[int, str] | None = None,
                  muros_nivel: dict[int, bool] | None = None) -> str:
    """GEDCOM de un árbol binario completo de `gen` generaciones (nivel 0 = raíz).
    conf_nivel[nivel] fuerza la confianza del enlace FAMC de las personas de ese nivel
    (el que trae a la generación siguiente; por defecto PROVEN);
    muros_nivel[nivel] añade `1 NOTE MURO: …` a las personas de ese nivel."""
    conf_nivel = conf_nivel or {}
    muros_nivel = muros_nivel or {}
    indi: list[str] = []
    for n in range(gen + 1):
        for i in range(2 ** n):
            nac = 2000 - 30 * n
            l = [f"0 @I{n}_{i}@ INDI", f"1 NAME P{n} /{i}/", "1 SEX M",
                 "1 BIRT", f"2 DATE {nac}", "1 DEAT", f"2 DATE {nac + 80}"]
            if n < gen:
                l += [f"1 FAMC @F{n + 1}_{i}@", f"2 _CONF {conf_nivel.get(n, 'PROVEN')}", "2 SOUR @S1@"]
            if n > 0:
                l.append(f"1 FAMS @F{n}_{i // 2}@")
            if muros_nivel.get(n):
                l.append("1 NOTE MURO: sin registros anteriores; búsqueda de control hecha")
            indi.append("\n".join(l))
    fam = [f"0 @F{n}_{i}@ FAM\n1 HUSB @I{n}_{2 * i}@\n1 WIFE @I{n}_{2 * i + 1}@\n1 CHIL @I{n - 1}_{i}@"
           for n in range(1, gen + 1) for i in range(2 ** (n - 1))]
    return ged(*indi, *fam, FUENTE)


class TestPuertaFase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.fuentes = self.dir / "fuentes.json"
        self.fuentes.write_text(json.dumps({"tipos": TIPOS, "fuentes": {
            "@S1@": dict(FICHA_S1), "@S2@": {"tipo": "arbol_ajeno", "titulo": "Árbol"}}},
            ensure_ascii=False), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _evaluar(self, texto: str, fase: int):
        ruta = self.dir / "t.ged"
        ruta.write_text(texto, encoding="utf-8")
        arbol = cargar(ruta)
        ok_verify = not verificar(ruta, self.fuentes)
        gens = pf.generaciones(arbol, "@I0_0@")
        return pf.evaluar(arbol, gens, fase, ok_verify)

    def _pasa(self, crit) -> bool:
        return all(ok for ok, _ in crit)

    def test_es_muro_por_prefijo(self):
        ruta = self.dir / "m.ged"
        ruta.write_text(ged("0 @I1@ INDI\n1 NAME A /B/\n1 BIRT\n2 DATE 1800\n1 DEAT\n2 DATE 1850\n"
                            "1 NOTE MURO: sin registros anteriores\n",
                            "0 @I2@ INDI\n1 NAME C /D/\n1 BIRT\n2 DATE 1800\n1 DEAT\n2 DATE 1850\n"
                            "1 NOTE muro de piedra en la pared\n",
                            "0 @I3@ INDI\n1 NAME E /F/\n1 BIRT\n2 DATE 1800\n1 DEAT\n2 DATE 1850\n"), encoding="utf-8")
        arbol = cargar(ruta)
        self.assertTrue(pf.es_muro(arbol.personas["@I1@"]))
        self.assertTrue(pf.es_muro(arbol.personas["@I2@"]))
        self.assertFalse(pf.es_muro(arbol.personas["@I3@"]))

    def test_fase1_pasa_con_3_generaciones_completas(self):
        crit = self._evaluar(arbol_binario(3), 1)
        self.assertTrue(self._pasa(crit), [t for ok, t in crit if not ok])

    def test_fase1_falla_si_gen3_no_llega_al_80(self):
        crit = self._evaluar(arbol_binario(3, conf_nivel={2: "PROBABLE"}), 1)
        self.assertFalse(self._pasa(crit))
        self.assertTrue(any("gen 3" in t for ok, t in crit if not ok))

    def test_fase2_pasa_con_4_generaciones_completas(self):
        crit = self._evaluar(arbol_binario(4), 2)
        self.assertTrue(self._pasa(crit), [t for ok, t in crit if not ok])

    def test_fase2_falla_si_gen4_todo_probable(self):
        crit = self._evaluar(arbol_binario(4, conf_nivel={3: "PROBABLE"}), 2)
        self.assertFalse(self._pasa(crit))

    def test_fase3_pasa_con_6_generaciones_completas(self):
        crit = self._evaluar(arbol_binario(6), 3)
        self.assertTrue(self._pasa(crit), [t for ok, t in crit if not ok])

    def test_fase3_huecos_sin_muro_fallan_y_con_muro_se_justifican(self):
        sin = self._evaluar(arbol_binario(5), 3)
        txt = [t for ok, t in sin if "huecos de gen 6" in t][0]
        self.assertIn(", 64 sin justificar", txt)
        con = self._evaluar(arbol_binario(5, muros_nivel={5: True}), 3)
        txt2 = [t for ok, t in con if "huecos de gen 6" in t][0]
        self.assertIn("64 justificados, 0 sin justificar", txt2)
        # pero sin gen 6 hallada sigue sin pasar la fase
        self.assertFalse(self._pasa(con))

    def test_ejemplo_del_repo_no_pasa_fase2(self):
        datos = TOOLS.parent / "data"
        arbol = cargar(datos / "arbol.ged")
        gens = pf.generaciones(arbol, "@I1@")
        crit = pf.evaluar(arbol, gens, 2, not verificar(datos / "arbol.ged", datos / "fuentes.json"))
        self.assertFalse(self._pasa(crit))


class TestCoberturaNegativa(unittest.TestCase):
    """data/cobertura_busquedas.json: formato, regla del control y gancho en verify.py."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _archivo(self, busquedas):
        ruta = self.dir / "cobertura_busquedas.json"
        ruta.write_text(json.dumps({"version": 1, "busquedas": busquedas}, ensure_ascii=False),
                        encoding="utf-8")
        return ruta

    def _entrada(self, **cambios):
        b = {
            "id": "C01", "fecha": "2026-12-25", "personas": ["I6"],
            "objetivo": "prueba", "archivo": "Archivo de ejemplo",
            "consultas": ["libro 1, índice"], "resultado": "vacío",
            "control": "Sí: la misma consulta da resultado cuando el dato existe",
            "estado": "abierta",
        }
        b.update(cambios)
        return b

    def test_cobertura_de_ejemplo_valida(self):
        datos = TOOLS.parent / "data"
        self.assertEqual(
            validar_cobertura(datos / "cobertura_busquedas.json", datos / "arbol.ged"), []
        )

    def test_rechaza_sin_control(self):
        errores = validar_cobertura(self._archivo([self._entrada(control="")]))
        self.assertTrue(any("control" in e for e in errores))

    def test_rechaza_control_sin_forma(self):
        errores = validar_cobertura(self._archivo([self._entrada(control="lo busqué y nada")]))
        self.assertTrue(any("«Sí»" in e for e in errores))

    def test_rechaza_persona_inexistente(self):
        errores = validar_cobertura(
            self._archivo([self._entrada(personas=["I9999"])]),
            TOOLS.parent / "data" / "arbol.ged",
        )
        self.assertTrue(any("I9999" in e for e in errores))

    def test_rechaza_fecha_no_iso_e_id_duplicado(self):
        errores = validar_cobertura(self._archivo([
            self._entrada(fecha="25/12/2026"),
            self._entrada(id="C02"),
            self._entrada(id="C02"),
        ]))
        self.assertTrue(any("fecha" in e for e in errores))
        self.assertTrue(any("duplicado" in e for e in errores))

    def test_verify_valida_la_cobertura_junto_al_gedcom(self):
        (self.dir / "t.ged").write_text(ged(PADRES, HIJO, FUENTE), encoding="utf-8")
        fuentes = self.dir / "fuentes.json"
        fuentes.write_text(json.dumps({"tipos": TIPOS, "fuentes": {
            "@S1@": dict(FICHA_S1), "@S2@": {"tipo": "arbol_ajeno", "titulo": "Árbol"}}},
            ensure_ascii=False), encoding="utf-8")
        self._archivo([self._entrada(control="")])  # inválida
        errores = verificar(self.dir / "t.ged", fuentes)
        self.assertTrue(any(e.startswith("cobertura:") for e in errores), errores)


class TestReportes(unittest.TestCase):
    """reporte.py: estado y anexo de fuentes (Markdown + HTML autocontenido)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.base = TOOLS.parent

    def tearDown(self):
        self._tmp.cleanup()

    def test_estado_markdown(self):
        md = reporte.generar_estado(self.base, hoy="2026-12-25").markdown()
        self.assertIn("# Estado del árbol", md)
        self.assertIn("## Puerta de fase", md)
        self.assertIn("Fase 1 — ", md)
        self.assertIn("NO PASA", md)            # el ejemplo está a medias a propósito
        self.assertIn("Lucía Robledal Ibarra", md)
        self.assertIn("| Personas | 13 |", md)
        self.assertIn("| 1 | 2 | 2 | 2 | 0 | 0 | 100 % | 0/0 |", md)  # fila gen 1 de cobertura
        self.assertIn("Amalia Robledal Marín", md)   # tabla de REFUTED
        self.assertIn("## Búsquedas negativas abiertas", md)
        self.assertIn("| C01 |", md)
        self.assertNotIn("| C03 |", md)          # C03 está cerrada: no sale en "abiertas"
        self.assertIn("Q-001", md)               # pregunta abierta
        # las tablas markdown van pegadas (sin línea en blanco entre filas)
        self.assertIn("| Métrica | Valor |\n|---|---|", md)

    def test_fuentes_markdown(self):
        doc = reporte.generar_fuentes(self.base, hoy="2026-12-25")
        md = doc.markdown()
        self.assertIn("# Anexo de fuentes", md)
        self.assertEqual(md.count("\n### #"), 9)          # 9 fuentes numeradas
        self.assertIn("catorce de mayo", md)              # cita textual de S1
        self.assertIn("Archivo: Registro Civil de Vereda Alta, libro 4, folio 12", md)
        self.assertIn("Transcripción: data/transcripciones/S1.md", md)

    def test_html_autocontenido(self):
        for doc in (reporte.generar_estado(self.base), reporte.generar_fuentes(self.base)):
            h = doc.html()
            self.assertTrue(h.startswith("<!DOCTYPE html>"))
            self.assertIn("<style>", h)
            self.assertNotIn("<script", h)
            self.assertNotIn('src="http', h)
            self.assertNotIn('href="http', h)

    def test_preguntas_formato_checkbox(self):
        ruta = self.dir / "preguntas.md"
        ruta.write_text("# Cola\n\n## Prioridad 1 — muros\n\n"
                        "- [x] **P1 · Hecho** — RESUELTO\n- [ ] **P2 · Pendiente** — falta libro\n",
                        encoding="utf-8")
        q = reporte._preguntas(ruta)
        self.assertEqual([x["texto"] for x in q], ["P1 · Hecho", "P2 · Pendiente"])
        self.assertEqual([x["abierta"] for x in q], [False, True])
        self.assertEqual(q[1]["bloque"], "Prioridad 1 — muros")

    def test_cli_escribe_los_cuatro_archivos(self):
        salida = self.dir / "out"
        for cmd in ("estado", "fuentes"):
            rc = reporte.main([cmd, "--base", str(self.base), "--formato", "todos",
                               "--salida", str(salida), "--fecha", "2026-12-25"])
            self.assertEqual(rc, 0)
        for f in ("estado.md", "estado.html", "fuentes.md", "fuentes.html"):
            self.assertTrue((salida / f).exists(), f)


class TestDossierPersona(unittest.TestCase):
    """reporte.py persona: dossier con nivel y fuentes, REFUTED y modo público."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.base = TOOLS.parent

    def tearDown(self):
        self._tmp.cleanup()

    def _md(self, pid, publico=False):
        return reporte.generar_persona(self.base, pid, publico=publico, hoy="2026-12-25").markdown()

    def test_persona_proven(self):
        md = self._md("@I4@")
        self.assertIn("# Dossier: Tomás Robledal Lozano", md)
        self.assertIn("| Padre | Evaristo Robledal Ansó (@I9@) | PROVEN | #4 (@S4@) |", md)
        self.assertIn("| Madre | Paula Lozano Tejera (@I10@) | PROVEN | #4 (@S4@) |", md)
        self.assertIn("| Andrés Robledal Vela (@I2@) | 1948-03-22 | PROVEN | #2 (@S2@) |", md)
        self.assertIn("| 1943-11-20 | Matrimonio con Matilde Vela Pardo (@I5@) |", md)
        self.assertIn("#4 · @S4@", md)
        self.assertIn("bautizado el dieciocho de junio", md)   # cita textual de la fuente
        self.assertIn("Jornalero en Vereda Alta.", md)        # nota

    def test_persona_provisional(self):
        md = self._md("@I6@")
        self.assertIn("PROVISIONAL", md)
        self.assertIn("Rufino Ibarra Godoy (@I12@)", md)
        self.assertIn("#8 (@S8@)", md)                        # árbol público = pista
        self.assertIn("## Vínculos REFUTED que la tocan", md)
        self.assertIn("Ninguno.", md)

    def test_persona_refuted_no_lista_al_padre_refutado(self):
        md = self._md("@I11@")
        self.assertIn("Sin padres activos: el vínculo con la familia es `REFUTED`", md)
        self.assertNotIn("| Padre |", md)
        self.assertIn("| @F4@ | #8 (@S8@), #9 (@S9@) |", md)  # motivo conservado
        self.assertIn("Celestino Robledal", md)               # en el motivo / cita

    def test_persona_publica_oculta_privados(self):
        md = self._md("@I2@", publico=True)
        self.assertIn("edición pública", md)
        self.assertIn("Andrés Robledal Vela", md)
        self.assertIn("Tomás Robledal Lozano (@I4@)", md)
        for privado in ("Carmen", "Lucía", "Marcos"):
            self.assertNotIn(privado, md)                     # ni de pasada
        self.assertIn("Sin hijos visibles en el árbol.", md)

    def test_persona_publica_rechaza_privada(self):
        with self.assertRaises(reporte.PrivadaError):
            self._md("@I1@", publico=True)

    def test_persona_sin_fuente_lo_dice(self):
        (self.dir / "data").mkdir()
        (self.dir / "data" / "arbol.ged").write_text(ged(
            "0 @I1@ INDI\n1 NAME Padre /Sin Fuente/\n1 SEX M\n1 BIRT\n2 DATE 1900\n1 DEAT\n2 DATE 1950\n1 FAMS @F1@\n"
            "0 @I2@ INDI\n1 NAME Hijo /Sin Fuente/\n1 SEX M\n1 BIRT\n2 DATE 1930\n1 DEAT\n2 DATE 2000\n"
            "1 FAMC @F1@\n2 _CONF PROVISIONAL\n"
            "0 @F1@ FAM\n1 HUSB @I1@\n1 CHIL @I2@\n", FUENTE), encoding="utf-8")
        (self.dir / "data" / "fuentes.json").write_text(json.dumps({"fuentes": {}}), encoding="utf-8")
        md = reporte.generar_persona(self.dir, "@I2@", hoy="2026-12-25").markdown()
        self.assertIn("sin fuente", md)

    def test_persona_cli(self):
        salida = self.dir / "out"
        self.assertEqual(reporte.main(["persona", "@I4@", "--formato", "todos", "--base", str(self.base),
                                       "--salida", str(salida), "--fecha", "2026-12-25"]), 0)
        self.assertTrue((salida / "persona-i4.md").exists())
        self.assertTrue((salida / "persona-i4.html").exists())
        self.assertEqual(reporte.main(["persona", "@I1@", "--publico", "--base", str(self.base),
                                       "--salida", str(salida)]), 2)
        self.assertEqual(reporte.main(["persona", "@I999@", "--base", str(self.base),
                                       "--salida", str(salida)]), 1)


class TestInformeRama(unittest.TestCase):
    """reporte.py rama: línea directa, cobertura, muros, negativas, preguntas y --publico."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.base = TOOLS.parent

    def tearDown(self):
        self._tmp.cleanup()

    def _md(self, raiz="@I1@", **kw):
        return reporte.generar_rama(self.base, raiz, hoy="2026-12-25", **kw).markdown()

    def test_rama_cadena_directa(self):
        md = self._md("@I1@", hasta=3)
        self.assertIn("# Informe de línea directa", md)
        self.assertIn("### Generación 1 — 2 de 2 puesto(s)", md)
        self.assertIn("| Padre de Lucía Robledal Ibarra (@I1@) | Andrés Robledal Vela (@I2@) | "
                      "1948-03-22 – 2015-01-09 | PROVEN | #1 (@S1@) |", md)
        self.assertIn("| Padre de Julián Ibarra Nadal (@I6@) | Rufino Ibarra Godoy (@I12@) | "
                      "ABT 1888 – 1959-10-10 | PROVISIONAL | #8 (@S8@) |", md)
        self.assertIn("### Generación 3 — 4 de 8 puesto(s)", md)
        self.assertNotIn("### Generación 4", md)

    def test_rama_secciones_y_conteos(self):
        md = self._md("@I1@", hasta=3)
        self.assertIn("## Cobertura por generación", md)
        self.assertIn("| 3 | 8 | 4 | 2 | 0 | 2 | 25 % | 0/4 |", md)
        self.assertIn("Frontera PROVEN: **generación 2**", md)
        self.assertIn("| Fase 1 — método y semilla (3 generaciones) | NO PASA (1 criterio(s)) |", md)
        self.assertIn("## Muros declarados", md)
        self.assertIn("## Búsquedas negativas de la línea", md)
        self.assertIn("C01 — Bautismo de Julián Ibarra Nadal", md)
        self.assertIn("C02 — Nacimiento de Matilde Vela Pardo", md)
        self.assertIn("## Preguntas abiertas de la cola", md)
        self.assertIn("Q-001", md)
        self.assertIn("## Vínculos REFUTED en la línea", md)

    def test_rama_publica_oculta_privados(self):
        md = self._md("@I4@", publico=True)
        self.assertIn("edición pública", md)
        self.assertIn("Evaristo Robledal Ansó (@I9@)", md)
        for privado in ("Lucía", "Carmen", "Marcos"):
            self.assertNotIn(privado, md)

    def test_rama_publica_rechaza_raiz_privada(self):
        with self.assertRaises(reporte.PrivadaError):
            self._md("@I1@", publico=True)

    def test_rama_cli_y_pdf(self):
        salida = self.dir / "out"
        rc = reporte.main(["rama", "--raiz", "@I1@", "--hasta", "2", "--formato", "todos",
                           "--base", str(self.base), "--salida", str(salida), "--fecha", "2026-12-25"])
        self.assertEqual(rc, 0)
        self.assertTrue((salida / "rama-i1.md").exists())
        self.assertTrue((salida / "rama-i1.html").exists())
        self.assertEqual(reporte.main(["rama", "--raiz", "@I1@", "--base", str(self.base),
                                       "--publico", "--salida", str(salida)]), 2)
        import os
        if not os.environ.get("CI"):                 # en CI no se lanza el navegador headless
            rc = reporte.main(["rama", "--raiz", "@I1@", "--hasta", "1", "--pdf",
                               "--base", str(self.base), "--salida", str(salida),
                               "--fecha", "2026-12-25"])
            self.assertEqual(rc, 0)                  # --pdf es opcional: sale 0 aunque no haya navegador
            pdf = salida / "rama-i1.pdf"
            if pdf.exists():
                self.assertGreater(pdf.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
