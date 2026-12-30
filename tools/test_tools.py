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
import exportar_gedcom  # noqa: E402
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


class TestEdadAvisos(Base):
    """H-10: edad parental 71–80 y nacimiento el año siguiente a la defunción: aviso, no error."""

    def _texto(self, nace_padre, muere_padre, nace_hijo):
        return ged(
            "0 @I1@ INDI\n1 NAME Padre /Mayor/\n1 SEX M\n1 BIRT\n2 DATE " + nace_padre +
            "\n1 DEAT\n2 DATE " + muere_padre + "\n1 FAMS @F1@\n",
            "0 @I2@ INDI\n1 NAME Hijo /Tardio/\n1 SEX M\n1 BIRT\n2 DATE " + nace_hijo +
            "\n1 DEAT\n2 DATE 2020\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S1@\n",
            "0 @F1@ FAM\n1 HUSB @I1@\n1 CHIL @I2@\n", FUENTE)

    def test_padre_de_71_avisa_y_pasa(self):
        avisos = []
        errores = verificar(self.escribir(self._texto("1860", "1940", "1931")), self.fuentes, avisos)
        self.assertEqual(errores, [])
        self.assertTrue(any("71 años" in a for a in avisos), avisos)

    def test_hijo_al_ano_siguiente_de_la_defuncion_avisa_y_pasa(self):
        avisos = []
        errores = verificar(self.escribir(self._texto("1870", "1940", "1941")), self.fuentes, avisos)
        self.assertEqual(errores, [])
        self.assertTrue(any("al año siguiente" in a for a in avisos), avisos)

    def test_padre_de_81_es_error(self):
        errores = self.errores(self._texto("1860", "1950", "1941"))
        self.assertTrue(any("81 años" in e and "imposible" in e for e in errores), errores)

    def test_hijo_dos_anos_despues_de_la_defuncion_es_error(self):
        errores = self.errores(self._texto("1860", "1940", "1942"))
        self.assertTrue(any("después de morir" in e for e in errores), errores)

    def test_padre_de_11_es_error(self):
        errores = self.errores(self._texto("1930", "1990", "1941"))
        self.assertTrue(any("11 años" in e and "imposible" in e for e in errores), errores)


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
            "0 @I1@ INDI\n1 NAME Antiguo /Sin Fechas/\n1 RESN privacy\n"
            "0 @I2@ INDI\n1 NAME Antepasado /Viejo/\n1 SEX M\n1 BIRT\n2 DATE 1700\n1 FAMS @F1@\n"
            "0 @I3@ INDI\n1 NAME Hijo /Viejo/\n1 SEX M\n1 BIRT\n2 DATE 1730\n1 DEAT\n2 DATE 1800\n"
            "1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n"
            "0 @F1@ FAM\n1 HUSB @I2@\n1 CHIL @I3@\n", FUENTE)
        self.assertEqual(self.errores(texto), [])

    def test_sin_fechas_ni_datos_se_presume_viva(self):
        # fail-closed: sin nacimiento, defunción ni hijos de quien tirar, no se puede probar
        # que murió hace más de 110 años → se presume viva y exige RESN
        texto = ged("0 @I1@ INDI\n1 NAME Antiguo /Sin Fechas/\n", FUENTE)
        errores = self.errores(texto)
        self.assertTrue(any("se presume viva" in e and "RESN privacy" in e for e in errores), errores)
        texto = ged("0 @I1@ INDI\n1 NAME Antiguo /Sin Fechas/\n1 RESN privacy\n", FUENTE)
        self.assertEqual(self.errores(texto), [])

    def test_sin_fecha_propia_pero_hijo_antiguo_no_requiere_resn(self):
        # cota por el hijo más joven: 1730 - 12 = 1718, hace más de 110 años → no es viva
        texto = ged(
            "0 @I1@ INDI\n1 NAME Sin /Fecha Propia/\n1 SEX M\n1 FAMS @F1@\n"
            "0 @I2@ INDI\n1 NAME Hijo /Antiguo/\n1 SEX M\n1 BIRT\n2 DATE 1730\n1 DEAT\n2 DATE 1800\n"
            "1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n"
            "0 @F1@ FAM\n1 HUSB @I1@\n1 CHIL @I2@\n", FUENTE)
        self.assertEqual(self.errores(texto), [])

    def test_sin_fecha_propia_pero_hijo_reciente_se_presume_viva(self):
        anio_hijo = date.today().year - 30
        texto = ged(
            "0 @I1@ INDI\n1 NAME Sin /Fecha Propia/\n1 SEX M\n1 FAMS @F1@\n"
            "0 @I2@ INDI\n1 NAME Hijo /Reciente/\n1 SEX M\n1 RESN privacy\n"
            f"1 BIRT\n2 DATE {anio_hijo}\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n"
            "0 @F1@ FAM\n1 HUSB @I1@\n1 CHIL @I2@\n", FUENTE)
        errores = self.errores(texto)
        self.assertTrue(any("@I1@" in e and "descendientes" in e for e in errores), errores)

    def test_nacido_hace_cien_anios_sin_defuncion_requiere_resn(self):
        anio_vivo = date.today().year - 100
        texto = ged(
            "0 @I1@ INDI\n1 NAME Antepasado /Viejo/\n1 SEX M\n1 BIRT\n2 DATE 1800\n1 DEAT\n2 DATE 1850\n1 FAMS @F1@\n"
            "0 @I3@ INDI\n1 NAME Reciente /Sin Defuncion/\n1 SEX M\n"
            f"1 BIRT\n2 DATE {anio_vivo}\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n"
            "0 @F1@ FAM\n1 HUSB @I1@\n1 CHIL @I3@\n", FUENTE)
        self.assertTrue(any("RESN privacy" in e for e in self.errores(texto)))


class TestReportePublico(Base):
    """H-03: estado y fuentes con --publico; sin --publico es informe local."""

    def test_estado_publico_no_nombra_raiz_privada(self):
        base = TOOLS.parent
        md_pub = reporte.generar_estado(base, hoy="2026-12-25", publico=True).markdown()
        md_loc = reporte.generar_estado(base, hoy="2026-12-25").markdown()
        self.assertNotIn("@I1@", md_pub)
        self.assertNotIn("Lucía", md_pub)
        self.assertIn("omitida en modo público", md_pub)
        self.assertIn("@I1@", md_loc)             # local sí puede nombrarla
        self.assertIn("Lucía", md_loc)

    def test_estado_publico_filtra_refutados_y_disputados_privados(self):
        texto = ged(
            "0 @I1@ INDI\n1 NAME Raiz /Prueba/\n1 SEX F\n1 RESN privacy\n"
            "1 FAMC @F1@\n2 _CONF REFUTED\n2 SOUR @S9@\n2 NOTE privado: motivo secreto\n",
            "0 @I2@ INDI\n1 NAME Publica /Prueba/\n1 SEX F\n1 DEAT\n2 DATE 1950\n"
            "1 FAMC @F1@\n2 _CONF DISPUTED\n2 SOUR @S1@\n2 NOTE DOS versiones públicas\n",
            "0 @F1@ FAM\n1 CHIL @I1@\n1 CHIL @I2@\n",
            "0 @S1@ SOUR\n1 TITL Publica\n",
            "0 @S9@ SOUR\n1 TITL Solo privada\n",
        )
        ruta = self.escribir(texto)
        (self.dir / "data").mkdir(exist_ok=True)
        # raiz.txt junto al ged
        raiz = ruta.parent / "raiz.txt"
        raiz.write_text("@I1@", encoding="utf-8")
        datos = json.loads(self.fuentes.read_text(encoding="utf-8"))
        datos["fuentes"]["@S9@"] = {"tipo": "registro_civil", "titulo": "Solo privada",
                                    "cita": "CITA-SECRETA-9"}
        (self.dir / "data" / "fuentes.json").write_text(json.dumps(datos, ensure_ascii=False),
                                                       encoding="utf-8")
        md = reporte.generar_estado(self.dir, ged=ruta, fuentes=self.dir / "data" / "fuentes.json",
                                    hoy="2026-12-27", publico=True).markdown()
        self.assertNotIn("@I1@", md)
        self.assertNotIn("Raiz /Prueba/", md)
        self.assertNotIn("motivo secreto", md)
        self.assertIn("@I2@", md)
        self.assertIn("DOS versiones públicas", md)

    def test_fuentes_publico_omite_solo_privadas(self):
        base = TOOLS.parent
        datos = json.loads((base / "data" / "fuentes.json").read_text(encoding="utf-8"))
        cita_s1 = datos["fuentes"]["@S1@"]["cita"]
        cita_s2 = datos["fuentes"]["@S2@"]["cita"]
        md_pub = reporte.generar_fuentes(base, hoy="2026-12-25", publico=True).markdown()
        md_loc = reporte.generar_fuentes(base, hoy="2026-12-25").markdown()
        self.assertNotIn(cita_s1, md_pub)          # S1 solo la cita una persona RESN
        self.assertNotIn("@S1@", md_pub)
        self.assertIn(cita_s2, md_pub)             # S2 es pública: control
        self.assertIn(cita_s1, md_loc)             # local sí la incluye

    def test_cli_estado_y_fuentes_publico(self):
        out = self.dir / "out"
        rc = reporte.main(["estado", "--base", str(TOOLS.parent), "--publico",
                           "--salida", str(out), "--fecha", "2026-12-25"])
        self.assertEqual(rc, 0)
        md = (out / "estado-publico.md").read_text(encoding="utf-8")
        self.assertNotIn("@I1@", md)
        rc = reporte.main(["fuentes", "--base", str(TOOLS.parent), "--publico",
                           "--salida", str(out), "--fecha", "2026-12-25"])
        self.assertEqual(rc, 0)
        self.assertTrue((out / "fuentes-publico.md").exists())
        rc = reporte.main(["rama", "--base", str(TOOLS.parent), "--publico",
                           "--salida", str(out), "--fecha", "2026-12-25"])
        self.assertEqual(rc, 2)                    # la raíz del ejemplo es RESN

    def test_guardia_canario_estado_publico_raiz_privada(self):
        import canario
        orig = reporte.generar_estado
        reporte.generar_estado = (lambda base, ged=None, fuentes=None, raiz=None,
                                  hoy=None, publico=False:
                                  orig(base, ged, fuentes, raiz, hoy, publico=False))
        try:
            res = canario.auditar(self.dir / "base", self.dir / "exp")
        finally:
            reporte.generar_estado = orig
        self.assertTrue(any(tok == "CANARIO-VIVO-7F3A" for _, tok in res["fugas"]),
                        res["fugas"])


class TestSitioPrivacidad(Base):
    """H-05: el sitio público no copia preguntas/búsquedas/ledger que nombren a una persona RESN."""

    def _base(self):
        base = self.dir / "base"
        (base / "data").mkdir(parents=True)
        (base / "investigacion").mkdir(parents=True)
        (base / "data" / "arbol.ged").write_text(
            "0 HEAD\n1 GEDC\n2 VERS 7.0\n1 CHAR UTF-8\n"
            "0 @I1@ INDI\n1 NAME Ana /Privada/\n1 SEX F\n1 RESN privacy\n1 BIRT\n2 DATE 1980\n"
            "0 @I2@ INDI\n1 NAME Luis /Publico/\n1 SEX M\n1 BIRT\n2 DATE 1900\n"
            "1 DEAT\n2 DATE 1970\n0 TRLR\n", encoding="utf-8")
        (base / "data" / "fuentes.json").write_text(
            '{"tipos": [], "fuentes": {}}', encoding="utf-8")
        (base / "data" / "grupos.json").write_text('{"grupos": []}', encoding="utf-8")
        (base / "data" / "raiz.txt").write_text("@I1@", encoding="utf-8")
        (base / "data" / "cobertura_busquedas.json").write_text(
            '{"busquedas": ['
            '{"id": "C01", "fecha": "2026-12-01", "personas": ["I1"], '
            '"objetivo": "Hallar la partida de Ana Privada", "estado": "abierta"}, '
            '{"id": "C02", "fecha": "2026-12-01", "personas": ["I2"], '
            '"objetivo": "Hallar el acta de Luis", "control": "CONTROL-COB-42", '
            '"estado": "abierta"}]}', encoding="utf-8")
        (base / "data" / "homonimos.json").write_text(
            '{"homonimos": ['
            '{"id": "H01", "nombre": "Homónimo de @I1@", "nuestro_id": "@I2@", '
            '"decision": "descartado", "evidencia_que_desempata": "x", "fecha": "2026-12-01"}, '
            '{"id": "H02", "nombre": "Homónimo de Luis /Publico/", "nuestro_id": "@I2@", '
            '"decision": "descartado", "evidencia_que_desempata": "CONTROL-HOM-7", '
            '"fecha": "2026-12-01"}]}', encoding="utf-8")
        (base / "investigacion" / "preguntas.md").write_text(
            "## Q-01 · ¿Quién era @I1@? — `ABIERTA`\n"
            "- **Siguiente paso**: preguntar por Ana Privada\n\n"
            "## Q-02 · ¿Dónde nació Luis? — `ABIERTA`\n"
            "- **Siguiente paso**: buscar en el archivo CONTROL-Q02\n", encoding="utf-8")
        return base

    def test_recolectar_publico_filtra_textos_que_nombran_resn(self):
        import sitio
        base = self._base()
        pub = sitio.recolectar(base, publico=True, hoy="2026-12-27")
        textos_q = " ".join(q["texto"] + " " + q["siguiente"] for q in pub["preguntas"])
        self.assertNotIn("@I1@", textos_q)
        self.assertNotIn("Ana", textos_q)
        self.assertIn("CONTROL-Q02", textos_q)             # control: la búsqueda sí funciona
        self.assertEqual([c["id"] for c in pub["cobertura"]], ["C02"])
        self.assertIn("CONTROL-COB-42", str(pub["cobertura"]))
        self.assertEqual([h["id"] for h in pub["homonimos"]], ["H02"])
        self.assertIn("CONTROL-HOM-7", str(pub["homonimos"]))
        # sin público, todo entra
        priv = sitio.recolectar(base, publico=False, hoy="2026-12-27")
        textos_priv = " ".join(q["texto"] + " " + q["siguiente"] for q in priv["preguntas"])
        self.assertIn("@I1@", textos_priv)
        self.assertEqual([c["id"] for c in priv["cobertura"]], ["C01", "C02"])
        self.assertEqual([h["id"] for h in priv["homonimos"]], ["H01", "H02"])

    def test_verify_workflow_genera_sitio_web_y_chequea_artefacto(self):
        wf = (TOOLS.parent / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8")
        self.assertIn("python tools/sitio.py --edicion web", wf)
        self.assertIn("python tools/chequeo_artefacto.py sitio/web", wf)

    def test_ejemplo_publico_pasa_chequeo_actual(self):
        import sitio
        import chequeo_artefacto
        out = self.dir / "web" / "index.html"
        sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", edicion="web",
                            salida=out, datos_json=out.parent / "datos.json")
        self.assertEqual(chequeo_artefacto.revisar(out.parent, TOOLS.parent), [])


class TestSeguridadSitioCI(unittest.TestCase):
    """H-13: escape de comillas en el sitio, CSP en _headers y pines de CI."""

    def test_esc_escapa_comillas_simples_y_dobles(self):
        import subprocess
        js = (TOOLS / "sitio_assets" / "sitio.js").read_text(encoding="utf-8")
        linea = next(l for l in js.splitlines() if l.startswith("const esc = "))
        expr = linea[len("const esc = "):].rstrip(";")
        script = ("const f = (" + expr + ");"
                  "const s = f(\"O'Hara \\\"x\\\" <b>&\");"
                  "console.log(s); console.log(s.includes(\"'\"));")
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        salida, esconde = r.stdout.strip().splitlines()
        self.assertEqual(salida, "O&#39;Hara &quot;x&quot; &lt;b&gt;&amp;")
        self.assertEqual(esconde, "false")

    def test_headers_lleva_csp_cerrada(self):
        import sitio
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "web" / "index.html"
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", edicion="web",
                                salida=out, datos_json=out.parent / "datos.json")
            h = (out.parent / "_headers").read_text(encoding="utf-8")
            self.assertIn("Content-Security-Policy: default-src 'self'; script-src 'self';", h)
            self.assertIn("style-src 'self' 'unsafe-inline'", h)
            self.assertIn("connect-src 'none'", h)
            self.assertIn("frame-ancestors 'none'", h)
            self.assertIn("X-Content-Type-Options: nosniff", h)
            self.assertNotIn("unsafe-eval", h)
            self.assertNotIn("http", h)

    def test_workflows_pineados(self):
        raiz = TOOLS.parent / ".github" / "workflows"
        for nombre in ("verify.yml", "pages.yml"):
            wf = (raiz / nombre).read_text(encoding="utf-8")
            self.assertNotIn("actions/checkout@v4", wf)
            self.assertNotIn("actions/setup-python@v5", wf)
            self.assertNotIn("actions/setup-node@v4", wf)
            self.assertIn("actions/checkout@11d5960a326750d5838078e36cf38b85af677262", wf)
            self.assertIn("actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065", wf)
        wf = (raiz / "pages.yml").read_text(encoding="utf-8")
        self.assertIn("npx --yes wrangler@4.177.0 pages deploy", wf)
        self.assertNotIn("wrangler@4 pages", wf)
        self.assertIn("actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020", wf)
        self.assertNotIn("setup-python@v5", wf)


class TestNucleoAncestros(Base):
    """H-16: un solo corte de registros GEDCOM y un solo recorrido de generaciones."""

    def _arbol(self):
        return ged(
            "0 @I1@ INDI\n1 NAME Raiz /Prueba/\n1 SEX M\n1 BIRT\n2 DATE 1950\n1 DEAT\n2 DATE 2010\n"
            "1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n",
            "0 @I2@ INDI\n1 NAME Padre /Prueba/\n1 SEX M\n1 BIRT\n2 DATE 1930\n1 DEAT\n2 DATE 2005\n"
            "1 FAMC @F2@\n2 _CONF PROVEN\n2 SOUR @S1@\n1 FAMS @F1@\n",
            "0 @I3@ INDI\n1 NAME Madre /Prueba/\n1 SEX F\n1 BIRT\n2 DATE 1930\n1 DEAT\n2 DATE 2006\n"
            "1 FAMC @F3@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n1 FAMS @F1@\n",
            "0 @I4@ INDI\n1 NAME Abuelo /Prueba/\n1 SEX M\n1 BIRT\n2 DATE 1900\n1 DEAT\n2 DATE 1970\n"
            "1 FAMS @F2@\n1 FAMS @F3@\n",
            "0 @I5@ INDI\n1 NAME Abuela /Prueba/\n1 SEX F\n1 BIRT\n2 DATE 1900\n1 DEAT\n2 DATE 1975\n"
            "1 FAMS @F2@\n1 FAMS @F3@\n",
            "0 @F1@ FAM\n1 HUSB @I2@\n1 WIFE @I3@\n1 CHIL @I1@\n",
            "0 @F2@ FAM\n1 HUSB @I4@\n1 WIFE @I5@\n1 CHIL @I2@\n",
            "0 @F3@ FAM\n1 HUSB @I4@\n1 WIFE @I5@\n1 CHIL @I3@\n",
            FUENTE,
        )

    def test_exportadores_usan_el_mismo_corte(self):
        import gedcom
        import exportar_gedcom
        import exportar_publico
        self.assertIs(exportar_publico._registros, gedcom.partir_registros)
        self.assertIs(exportar_gedcom._registros, gedcom.partir_registros)
        self.assertIs(exportar_publico._xid, gedcom.xid_registro)
        self.assertIs(exportar_gedcom._xid, gedcom.xid_registro)

    def test_mismo_recorrido_y_confianza_mas_alta_gana(self):
        import gedcom
        import puerta_fase as pf
        ruta = self.escribir(self._arbol())
        self.assertEqual(verificar(ruta, self.fuentes), [])
        arbol = cargar(ruta)
        gens = pf.generaciones(arbol, "@I1@")
        # el abuelo @I4@ se alcanza por @I2@ (PROVEN) y por @I3@ (PROVISIONAL): gana PROVEN
        self.assertEqual(gens[2]["@I4@"], "PROVEN")
        self.assertEqual(gens[2]["@I5@"], "PROVEN")
        self.assertEqual(pf.stats(gens, 2)["PROVEN"], 2)
        # cobertura usa el mismo recorrido
        arb2, filas = cobertura(ruta, "@I1@")
        self.assertEqual(filas[1], (1, 2, 2, 0))     # gen 1: hallados 2, PROVEN 0
        self.assertEqual(filas[2], (2, 4, 2, 2))     # gen 2: hallados 2, PROVEN 2
        # informes de rama usan el mismo recorrido y la misma regla
        det = reporte._detalle(arbol, "@I1@")
        self.assertEqual(det[2]["@I4@"]["confianza"], "PROVEN")
        proy = [{pid: d["confianza"] for pid, d in nivel.items()} for nivel in det[1:]]
        self.assertEqual(proy, gens[1:])
        self.assertEqual(gedcom.generaciones_de(arbol, "@I1@"), gens)


class TestNotasPrivadas(Base):
    """H-02: toda nota `privado:` (cualquier nivel, persona o familia) sale fuera del export."""

    def _arbol(self):
        return ged(
            "0 @I1@ INDI\n1 NAME Padre /Uno/\n1 SEX M\n1 BIRT\n2 DATE 1910\n1 DEAT\n"
            "2 DATE 1980\n1 FAMS @F1@\n",
            "0 @I2@ INDI\n1 NAME Madre /Uno/\n1 SEX F\n1 BIRT\n2 DATE 1912\n1 DEAT\n"
            "2 DATE 1990\n1 FAMS @F1@\n",
            "0 @I3@ INDI\n1 NAME Hija /Uno/\n1 SEX F\n1 BIRT\n2 DATE 1940\n"
            "2 NOTE privado: TEL-HIJO-2NOTE\n2 CONT TEL-CONT-888\n"
            "1 DEAT\n2 DATE 2020\n1 OCCU Jornalera\n2 NOTE privado: TEL-EVENTO\n"
            "1 NOTE Público: jornalera\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S1@\n",
            "0 @F1@ FAM\n1 NOTE privado: TEL-FAM-999\n1 HUSB @I1@\n1 WIFE @I2@\n"
            "1 CHIL @I3@\n",
            FUENTE,
        )

    def test_notas_privadas_familia_y_eventos_no_salen(self):
        ruta = self.escribir(self._arbol())
        out = self.dir / "exp"
        exportar(ruta, self.fuentes, out, hoy="2026-12-27")
        texto = (out / "arbol.ged").read_text(encoding="utf-8")
        for tok in ("TEL-FAM-999", "TEL-CONT-888", "TEL-HIJO-2NOTE", "TEL-EVENTO"):
            self.assertNotIn(tok, texto)
        self.assertNotIn("privado:", texto.lower())
        self.assertIn("1 NOTE Público: jornalera", texto)      # nota pública intacta
        self.assertEqual(verificar(out / "arbol.ged", out / "fuentes.json"), [])

    def test_nota_privada_con_conc_y_mayusculas(self):
        ruta = self.escribir(ged(
            "0 @I1@ INDI\n1 NAME Ana /Prueba/\n1 SEX F\n1 BIRT\n2 DATE 1850\n1 DEAT\n"
            "2 DATE 1920\n1 NOTE PRIVADO: TEL-OTRO-1\n2 CONC TEL-OTRO-2\n"
            "1 NOTE Visible\n2 CONT sigue\n",
            FUENTE,
        ))
        out = self.dir / "exp2"
        exportar(ruta, self.fuentes, out, hoy="2026-12-27")
        texto = (out / "arbol.ged").read_text(encoding="utf-8")
        self.assertNotIn("TEL-OTRO", texto)
        self.assertIn("1 NOTE Visible", texto)
        self.assertIn("2 CONT sigue", texto)

    def test_guardia_canario_detecta_fam_y_2note(self):
        import canario
        import exportar_publico
        orig = exportar_publico._sin_notas_privadas
        exportar_publico._sin_notas_privadas = lambda r: list(r)   # filtro desactivado
        try:
            res = canario.auditar(self.dir / "base", self.dir / "exp_canario")
        finally:
            exportar_publico._sin_notas_privadas = orig
        tokens = {tok for _, tok in res["fugas"]}
        self.assertIn("CANARIO-FAM-21FA", tokens)
        self.assertIn("CANARIO-HIJO-22BB", tokens)


class TestExportarGedcom(Base):
    """exportar_gedcom.py: GEDCOM del componente familiar de la persona raíz."""

    def _con_dos_componentes(self) -> str:
        return ged(
            "0 @I1@ INDI\n1 NAME Abuelo /Uno/\n1 SEX M\n1 BIRT\n2 DATE 1910\n1 DEAT\n"
            "2 DATE 1980\n1 FAMS @F1@\n",
            "0 @I2@ INDI\n1 NAME Abuela /Uno/\n1 SEX F\n1 BIRT\n2 DATE 1912\n1 DEAT\n"
            "2 DATE 1990\n1 FAMS @F1@\n",
            "0 @I3@ INDI\n1 NAME Raíz /Uno/\n1 SEX F\n1 BIRT\n2 DATE 1940\n1 DEAT\n"
            "2 DATE 2010\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S1@\n1 FAMS @F2@\n",
            "0 @I4@ INDI\n1 NAME Cónyuge /Dos/\n1 SEX M\n1 RESN privacy\n1 BIRT\n"
            "2 DATE 1942\n1 DEAT\n2 DATE 2015\n1 FAMS @F2@\n",
            "0 @I5@ INDI\n1 NAME Hijo /Tres/\n1 SEX M\n1 BIRT\n2 DATE 1970\n1 DEAT\n"
            "2 DATE 2020\n1 FAMC @F2@\n2 _CONF PROVISIONAL\n2 SOUR @S1@\n",
            "0 @I6@ INDI\n1 NAME Hermana /Uno/\n1 SEX F\n1 BIRT\n2 DATE 1945\n1 DEAT\n"
            "2 DATE 2015\n1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S1@\n",
            "0 @F1@ FAM\n1 HUSB @I1@\n1 WIFE @I2@\n1 CHIL @I3@\n1 CHIL @I6@\n",
            "0 @F2@ FAM\n1 HUSB @I4@\n1 WIFE @I3@\n1 CHIL @I5@\n",
            "0 @I7@ INDI\n1 NAME Otro /Aparte/\n1 SEX M\n1 BIRT\n2 DATE 1900\n1 DEAT\n"
            "2 DATE 1960\n1 FAMS @F3@\n",
            "0 @I8@ INDI\n1 NAME Otra /Aparte/\n1 SEX F\n1 BIRT\n2 DATE 1902\n1 DEAT\n"
            "2 DATE 1962\n1 FAMS @F3@\n",
            "0 @I9@ INDI\n1 NAME Hijo /Aparte/\n1 SEX M\n1 BIRT\n2 DATE 1930\n1 DEAT\n"
            "2 DATE 1990\n1 FAMC @F3@\n2 _CONF PROVISIONAL\n2 SOUR @S2@\n",
            "0 @F3@ FAM\n1 HUSB @I7@\n1 WIFE @I8@\n1 CHIL @I9@\n",
            FUENTE,
        )

    def test_exporta_solo_el_componente_de_la_raiz(self):
        ruta = self.escribir(self._con_dos_componentes())
        self.assertEqual(verificar(ruta, self.fuentes), [])
        out = self.dir / "raiz"
        inf = exportar_gedcom.exportar(ruta, self.fuentes, out, "@I3@", hoy="2026-12-27")
        self.assertEqual(inf["raiz"], "@I3@")
        self.assertEqual(inf["personas_exportadas"], ["@I1@", "@I2@", "@I3@", "@I4@", "@I5@", "@I6@"])
        self.assertEqual(inf["personas_fuera"], ["@I7@", "@I8@", "@I9@"])
        self.assertEqual(inf["familias_exportadas"], ["@F1@", "@F2@"])
        self.assertEqual(inf["fuentes_exportadas"], ["@S1@"])
        self.assertEqual(inf["fuentes_omitidas"], ["@S2@"])
        texto = (out / "arbol.ged").read_text(encoding="utf-8")
        self.assertTrue(texto.startswith("0 HEAD\n"))
        self.assertTrue(texto.endswith("0 TRLR\n"))
        self.assertIn("Exportación del árbol de la persona raíz @I3@ — Raíz Uno", texto)
        self.assertIn("1 RESN privacy", texto)          # conserva privados, no redacta
        self.assertNotIn("@I7@", texto)
        self.assertNotIn("@F3@", texto)
        self.assertNotIn("@S2@", texto)                 # fuente no citada por el componente
        self.assertNotIn(chr(10) + chr(10), texto)      # sin líneas en blanco
        fuentes = json.loads((out / "fuentes.json").read_text(encoding="utf-8"))
        self.assertEqual(list(fuentes["fuentes"]), ["@S1@"])
        self.assertEqual(verificar(out / "arbol.ged", out / "fuentes.json"), [])
        self.assertEqual(len(cargar(out / "arbol.ged").personas), 6)
        self.assertTrue((out / "INFORME.md").exists())
        self.assertIn("@I7@", (out / "INFORME.md").read_text(encoding="utf-8"))

    def test_raiz_inexistente_avisa(self):
        ruta = self.escribir(self._con_dos_componentes())
        with self.assertRaises(SystemExit) as ctx:
            exportar_gedcom.exportar(ruta, self.fuentes, self.dir / "x", "@I999@")
        self.assertIn("@I999@", str(ctx.exception))

    def test_cli_exporta_el_ejemplo_completo(self):
        out = self.dir / "cli"
        rc = exportar_gedcom.main(["--ged", str(TOOLS.parent / "data" / "arbol.ged"),
                                   "--fuentes", str(TOOLS.parent / "data" / "fuentes.json"),
                                   "--raiz", "@I1@", "--salida", str(out),
                                   "--fecha", "2026-12-27"])
        self.assertEqual(rc, 0)
        texto = (out / "arbol.ged").read_text(encoding="utf-8")
        for tok in ("0 HEAD", "0 TRLR", "2 _CONF DISPUTED", "2 _BASIS family_memory",
                    "1 RESN privacy", "Manuela /Robledal Lozano/"):
            self.assertIn(tok, texto)
        inf = json.loads((out / "informe.json").read_text(encoding="utf-8"))
        self.assertEqual(len(inf["personas_exportadas"]), 14)
        self.assertEqual(len(inf["familias_exportadas"]), 5)
        self.assertEqual(len(inf["fuentes_exportadas"]), 9)
        self.assertEqual(inf["personas_fuera"], [])
        self.assertEqual(verificar(out / "arbol.ged", out / "fuentes.json"), [])
        # no toca el origen
        self.assertEqual((TOOLS.parent / "data" / "arbol.ged").read_text(encoding="utf-8")
                         .count("Exportación del árbol de la persona raíz"), 0)

    def test_puerta_exige_head_y_trlr(self):
        cuerpo = PADRES + HIJO + "2 _CONF PROVISIONAL\n2 SOUR @S1@\n" + FUENTE
        sin_head = self.escribir(cuerpo + "0 TRLR\n", "sinhead.ged")
        errores = verificar(sin_head, self.fuentes)
        self.assertTrue(any("0 HEAD" in e for e in errores), errores)
        sin_trlr = self.escribir(CABECERA + cuerpo, "sintrlr.ged")
        errores = verificar(sin_trlr, self.fuentes)
        self.assertTrue(any("0 TRLR" in e for e in errores), errores)

    def test_export_publico_lleva_head_y_trlr(self):
        datos = TOOLS.parent / "data"
        out = self.dir / "publico"
        exportar(datos / "arbol.ged", datos / "fuentes.json", out, hoy="2026-12-27")
        texto = (out / "arbol.ged").read_text(encoding="utf-8")
        self.assertTrue(texto.startswith("0 HEAD\n"))
        self.assertTrue(texto.endswith("0 TRLR\n"))
        self.assertEqual(verificar(out / "arbol.ged", out / "fuentes.json"), [])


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
        self.assertEqual(inf["personas_publicas"], 11)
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


class TestEsquemaDisputedYBase(Base):
    """Issue #4: `_CONF DISPUTED` (evidencia en conflicto) y `2 _BASIS` opcional."""

    def test_disputed_con_nota_y_fuentes_pasa(self):
        texto = ged(PADRES, HIJO + "2 _CONF DISPUTED\n2 SOUR @S1@\n2 SOUR @S2@\n"
                    "2 NOTE Un registro dice X y otro dice Y; falta abrir la imagen.\n", FUENTE)
        self.assertEqual(self.errores(texto), [])

    def test_disputed_minuscula_se_normaliza(self):
        texto = ged(PADRES, HIJO + "2 _CONF disputed\n2 SOUR @S1@\n2 NOTE Un registro dice X; otro dice Y y falta la imagen\n", FUENTE)
        self.assertEqual(self.errores(texto), [])
        e = cargar(self.escribir(texto)).personas["@I3@"].famc[0]
        self.assertEqual(e.confianza, "DISPUTED")

    def test_disputed_sin_nota_falla(self):
        texto = ged(PADRES, HIJO + "2 _CONF DISPUTED\n2 SOUR @S1@\n2 SOUR @S2@\n", FUENTE)
        errores = self.errores(texto)
        self.assertTrue(any("DISPUTED sin motivo" in e for e in errores), errores)

    def test_disputed_con_nota_generica_falla(self):
        for nota in ("dos versiones", "nota generica sin dos versiones"):
            texto = ged(PADRES, HIJO + "2 _CONF DISPUTED\n2 SOUR @S1@\n2 NOTE " + nota + "\n",
                        FUENTE)
            errores = self.errores(texto)
            self.assertTrue(any("dos versiones en conflicto" in e for e in errores),
                            (nota, errores))

    def test_disputed_nota_con_dos_fuentes_mencionadas_pasa(self):
        texto = ged(PADRES, HIJO + "2 _CONF DISPUTED\n2 SOUR @S1@\n2 SOUR @S2@\n"
                    "2 NOTE S1 dice una cosa y S2 dice otra; falta abrir la imagen.\n", FUENTE)
        self.assertEqual(self.errores(texto), [])

    def test_disputed_sin_fuente_falla(self):
        texto = ged(PADRES, HIJO + "2 _CONF DISPUTED\n2 NOTE dos versiones\n", FUENTE)
        errores = self.errores(texto)
        self.assertTrue(any("sin ninguna fuente" in e for e in errores), errores)

    def test_disputed_no_es_proven(self):
        texto = ged(PADRES, HIJO + "2 _CONF DISPUTED\n2 SOUR @S1@\n2 NOTE Un registro dice X; otro dice Y\n", FUENTE)
        ruta = self.escribir(texto)
        _, filas = cobertura(ruta, "@I3@")
        self.assertEqual(filas[1], (1, 2, 2, 0))       # hallados 2, PROVEN 0

    def test_basis_valido_se_lee_y_pasa(self):
        texto = ged(PADRES, HIJO + "2 _CONF PROBABLE\n2 _BASIS secondary_compilation\n"
                    "2 SOUR @S2@\n", FUENTE)
        self.assertEqual(self.errores(texto), [])
        e = cargar(self.escribir(texto)).personas["@I3@"].famc[0]
        self.assertEqual(e.base, "secondary_compilation")

    def test_basis_mayusculas_se_normaliza(self):
        texto = ged(PADRES, HIJO + "2 _CONF PROVISIONAL\n2 _BASIS Family_Memory\n2 SOUR @S2@\n",
                    FUENTE)
        self.assertEqual(self.errores(texto), [])
        e = cargar(self.escribir(texto)).personas["@I3@"].famc[0]
        self.assertEqual(e.base, "family_memory")

    def test_sin_basis_pasa_y_queda_vacio(self):
        texto = ged(PADRES, HIJO + "2 _CONF PROBABLE\n2 SOUR @S2@\n", FUENTE)
        self.assertEqual(self.errores(texto), [])
        e = cargar(self.escribir(texto)).personas["@I3@"].famc[0]
        self.assertIsNone(e.base)

    def test_basis_invalido_falla(self):
        for malo in ("inventado", "family-memory", "heraldic_visitation", ""):
            texto = ged(PADRES, HIJO + "2 _CONF PROBABLE\n2 _BASIS " + malo + "\n2 SOUR @S2@\n",
                        FUENTE)
            errores = self.errores(texto)
            self.assertTrue(any("_BASIS inválido" in e for e in errores), (malo, errores))

    def test_ejemplo_trae_basis_y_disputed(self):
        datos = TOOLS.parent / "data"
        arbol = cargar(datos / "arbol.ged")
        enlaces = [(p.id, e) for p in arbol.personas.values() for e in p.famc]
        bases = [(pid, e.base) for pid, e in enlaces if e.base]
        self.assertEqual(bases, [("@I6@", "family_memory")])
        disp = [(pid, e) for pid, e in enlaces if e.confianza == "DISPUTED"]
        self.assertEqual(len(disp), 1)
        pid, e = disp[0]
        self.assertEqual((pid, e.familia), ("@I14@", "@F2@"))
        self.assertTrue(e.nota and len(e.fuentes) >= 2)

    def test_export_conserva_disputed_y_basis(self):
        out, _ = self._export_ejemplo() if hasattr(self, "_export_ejemplo") else (None, None)
        if out is None:
            tmp = self.dir / "exp"
            datos = TOOLS.parent / "data"
            exportar(datos / "arbol.ged", datos / "fuentes.json", tmp, hoy="2026-12-25")
            texto = (tmp / "arbol.ged").read_text(encoding="utf-8")
            self.assertIn("2 _CONF DISPUTED", texto)
            self.assertIn("2 _BASIS family_memory", texto)
            self.assertEqual(verificar(tmp / "arbol.ged", tmp / "fuentes.json"), [])

    def test_reporte_estado_muestra_disputed(self):
        md = reporte.generar_estado(TOOLS.parent, hoy="2026-12-25").markdown()
        self.assertIn("## Vínculos DISPUTED", md)
        self.assertIn("Manuela Robledal Lozano", md)
        self.assertIn("DISPUTED", md)


class TestEjemploYCoordenadas(Base):
    def test_arbol_de_ejemplo_pasa_la_puerta(self):
        datos = TOOLS.parent / "data"
        self.assertEqual(verificar(datos / "arbol.ged", datos / "fuentes.json"), [])

    def test_cobertura_del_ejemplo(self):
        datos = TOOLS.parent / "data"
        arbol, filas = cobertura(datos / "arbol.ged", "@I1@")
        self.assertEqual(len(arbol.personas), 14)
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


class TestFase3Cobertura(unittest.TestCase):
    """H-06: la fase 3 exige cobertura negativa válida junto al GEDCOM de --ged."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.fuentes = self.dir / "fuentes.json"
        self.fuentes.write_text(json.dumps({"tipos": TIPOS, "fuentes": {
            "@S1@": dict(FICHA_S1), "@S2@": {"tipo": "arbol_ajeno", "titulo": "Árbol"}}},
            ensure_ascii=False), encoding="utf-8")
        self.ged = self.dir / "arbol.ged"
        self.ged.write_text(arbol_binario(6), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = pf.main(["--fase", "3", "--ged", str(self.ged),
                          "--fuentes", str(self.fuentes), "--raiz", "@I0_0@"])
        return rc, out.getvalue()

    def _cob(self, texto):
        (self.dir / "cobertura_busquedas.json").write_text(texto, encoding="utf-8")

    def _entrada(self, control="Sí: prueba de control con resultado"):
        return {"id": "C01", "fecha": "2026-12-01", "personas": ["I0_0"],
                "objetivo": "buscar algo", "archivo": "archivo de prueba",
                "consultas": ["consulta de control"], "resultado": "sin resultado",
                "control": control, "estado": "abierta"}

    def test_sin_archivo_la_fase_3_falla(self):
        rc, salida = self._run()
        self.assertEqual(rc, 1)
        self.assertIn("cobertura negativa", salida)
        self.assertIn("no existe cobertura_busquedas.json", salida)
        self.assertNotIn("llega en v0.4.0", salida)

    def test_cobertura_invalida_hace_fallar_la_fase_3(self):
        self._cob(json.dumps({"busquedas": [self._entrada(control="")]}))
        rc, salida = self._run()
        self.assertEqual(rc, 1)
        self.assertIn("control", salida)
        self.assertIn("cobertura negativa", salida)

    def test_cobertura_valida_junto_al_ged_deja_pasar_la_fase_3(self):
        self._cob(json.dumps({"busquedas": [self._entrada()]}))
        rc, salida = self._run()
        self.assertEqual(rc, 0, salida)
        self.assertIn("[x] cobertura negativa registrada y válida", salida)
        # un archivo válido solo en data/ del repo no cuenta para otro --ged
        (self.dir / "data").mkdir()
        (self.dir / "data" / "cobertura_busquedas.json").write_text(
            json.dumps({"busquedas": [self._entrada()]}), encoding="utf-8")
        (self.dir / "cobertura_busquedas.json").unlink()
        rc2, salida2 = self._run()
        self.assertEqual(rc2, 1, salida2)
        self.assertIn("no existe cobertura_busquedas.json", salida2)

    def test_ejemplo_sigue_sin_pasar_fase_3_e_informa_cobertura(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = pf.main(["--fase", "3", "--raiz", "@I1@"])
        self.assertEqual(rc, 1)
        self.assertIn("[x] cobertura negativa registrada y válida", out.getvalue())


class TestNotasYNombre(Base):
    """H-07: primer NAME principal, variantes conservadas, todas las NOTE con CONT/CONC."""

    def _arbol(self):
        return ged(
            "0 @I1@ INDI\n1 NAME Primero /Uno/\n1 NAME Segundo /Dos/\n1 SEX M\n"
            "1 BIRT\n2 DATE 1850\n1 DEAT\n2 DATE 1920\n"
            "1 NOTE MURO: sin registros anteriores\n"
            "1 NOTE otra nota\n"
            "1 NOTE primera linea\n2 CONT continuacion\n2 CONC pegada\n",
            "0 @I2@ INDI\n1 NAME Sin /Muro/\n1 SEX F\n1 BIRT\n2 DATE 1850\n1 DEAT\n2 DATE 1920\n"
            "1 NOTE Habla de un muro de piedra en la pared\n"
            "1 NOTE nota posterior\n",
            FUENTE,
        )

    def test_primer_name_y_variantes(self):
        arbol = cargar(self.escribir(self._arbol()))
        p = arbol.personas["@I1@"]
        self.assertEqual(p.nombre, "Primero Uno")
        self.assertEqual(p.nombres_alt, ["Segundo Dos"])
        self.assertEqual(arbol.personas["@I2@"].nombre, "Sin Muro")

    def test_todas_las_notas_con_cont_y_conc(self):
        import puerta_fase as pf
        arbol = cargar(self.escribir(self._arbol()))
        p = arbol.personas["@I1@"]
        self.assertEqual(len(p.notas), 3)
        self.assertEqual(p.notas[0], "MURO: sin registros anteriores")
        self.assertIn("otra nota", p.nota)
        self.assertIn("primera linea\ncontinuacionpegada", p.notas[2])
        self.assertTrue(pf.es_muro(p))                    # MURO seguido de otra nota
        self.assertFalse(pf.es_muro(arbol.personas["@I2@"]))  # la nota no empieza por MURO

    def test_puerta_fase_justifica_hueco_con_muro_y_nota_posterior(self):
        import puerta_fase as pf
        texto = arbol_binario(5, muros_nivel={5: True})
        texto = texto.replace(
            "1 NOTE MURO: sin registros anteriores; búsqueda de control hecha",
            "1 NOTE MURO: sin registros anteriores; búsqueda de control hecha\n"
            "1 NOTE nota posterior que no tapa el muro")
        ruta = self.escribir(texto, "m.ged")
        arbol = cargar(ruta)
        gens = pf.generaciones(arbol, "@I0_0@")
        crit = pf.evaluar(arbol, gens, 3, True)
        txt = [t for ok, t in crit if "huecos de gen 6" in t][0]
        self.assertIn("64 justificados, 0 sin justificar", txt)


class TestReciprocidad(Base):
    """H-08: FAMC↔CHIL y FAMS↔HUSB/WIFE recíprocos; SOUR vital declarada."""

    PADRES_OK = (
        "0 @I1@ INDI\n1 NAME Padre /Uno/\n1 SEX M\n1 BIRT\n2 DATE 1910\n1 DEAT\n2 DATE 1980\n"
        "1 FAMS @F1@\n"
        "0 @I2@ INDI\n1 NAME Madre /Uno/\n1 SEX F\n1 BIRT\n2 DATE 1912\n1 DEAT\n2 DATE 1990\n"
        "1 FAMS @F1@\n"
    )
    HIJO_OK = (
        "0 @I3@ INDI\n1 NAME Hijo /Uno/\n1 SEX M\n1 BIRT\n2 DATE 1940\n1 DEAT\n2 DATE 2010\n"
        "1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S1@\n"
    )
    FAM_OK = "0 @F1@ FAM\n1 HUSB @I1@\n1 WIFE @I2@\n1 CHIL @I3@\n"

    def test_arbol_coherente_pasa(self):
        self.assertEqual(self.errores(ged(self.PADRES_OK, self.HIJO_OK, self.FAM_OK, FUENTE)), [])

    def test_famc_sin_chil_falla(self):
        texto = ged(self.PADRES_OK, self.HIJO_OK,
                    "0 @F1@ FAM\n1 HUSB @I1@\n1 WIFE @I2@\n", FUENTE)
        errores = self.errores(texto)
        self.assertTrue(any("@I3@: declara FAMC @F1@ pero la familia no la lista en CHIL" in e
                            for e in errores), errores)

    def test_chil_sin_famc_falla(self):
        hijo = ("0 @I3@ INDI\n1 NAME Hijo /Uno/\n1 SEX M\n1 BIRT\n2 DATE 1940\n"
                "1 DEAT\n2 DATE 2010\n")
        errores = self.errores(ged(self.PADRES_OK, hijo, self.FAM_OK, FUENTE))
        self.assertTrue(any("@F1@: lista CHIL @I3@ pero @I3@ no declara FAMC" in e
                            for e in errores), errores)

    def test_fams_sin_conyuge_falla(self):
        hijo = self.HIJO_OK.replace("1 FAMC", "1 FAMS @F2@\n1 FAMC")
        errores = self.errores(ged(
            self.PADRES_OK, hijo, self.FAM_OK,
            "0 @F2@ FAM\n1 HUSB @I1@\n1 WIFE @I2@\n", FUENTE))
        self.assertTrue(any("@I3@: declara FAMS @F2@ pero no es HUSB ni WIFE" in e
                            for e in errores), errores)

    def test_husb_sin_fams_falla(self):
        padre_sin_fams = ("0 @I1@ INDI\n1 NAME Padre /Uno/\n1 SEX M\n1 BIRT\n2 DATE 1910\n"
                          "1 DEAT\n2 DATE 1980\n")
        madre = self.PADRES_OK.split("0 @I2@")[1]
        errores = self.errores(ged(
            padre_sin_fams, "0 @I2@" + madre, self.HIJO_OK, self.FAM_OK, FUENTE))
        self.assertTrue(any("@F1@: HUSB @I1@ pero @I1@ no declara FAMS" in e
                            for e in errores), errores)

    def test_sour_vital_no_declarada_falla(self):
        hijo = ("0 @I3@ INDI\n1 NAME Hijo /Uno/\n1 SEX M\n1 BIRT\n2 DATE 1940\n"
                "2 SOUR @S99@\n1 DEAT\n2 DATE 2010\n2 SOUR @S98@\n"
                "1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S1@\n")
        fam = self.FAM_OK + "1 MARR\n2 DATE 1938\n2 SOUR @S97@\n"
        errores = self.errores(ged(self.PADRES_OK, hijo, fam, FUENTE))
        for tok in ("@S99@ de BIRT", "@S98@ de DEAT", "@S97@ de MARR"):
            self.assertTrue(any(tok in e and "no declarada" in e for e in errores),
                            (tok, errores))

    def test_sour_vital_declarada_pero_sin_tipo_falla(self):
        fuente_s3 = "0 @S3@ SOUR\n1 TITL Sin ficha\n"
        hijo = ("0 @I3@ INDI\n1 NAME Hijo /Uno/\n1 SEX M\n1 BIRT\n2 DATE 1940\n"
                "2 SOUR @S3@\n1 DEAT\n2 DATE 2010\n"
                "1 FAMC @F1@\n2 _CONF PROVISIONAL\n2 SOUR @S1@\n")
        errores = self.errores(ged(self.PADRES_OK, hijo, self.FAM_OK, FUENTE, fuente_s3))
        self.assertTrue(any("@S3@ de BIRT sin ficha/tipo" in e for e in errores), errores)
        # con tipo y ficha válidos pasa
        hijo_ok = hijo.replace("2 SOUR @S3@", "2 SOUR @S1@")
        self.assertEqual(self.errores(ged(self.PADRES_OK, hijo_ok, self.FAM_OK, FUENTE,
                                          fuente_s3)), [])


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
        self.assertIn("| Personas | 14 |", md)
        self.assertIn("| 1 | 2 | 2 | 2 | 0 | 0 | 0 | 100 % | 0/0 |", md)  # fila gen 1 (con DISPUTED)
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
        self.assertIn("| 3 | 8 | 4 | 2 | 0 | 2 | 0 | 25 % | 0/4 |", md)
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

    def test_rama_cli_informe_y_publico_sin_navegador(self):
        salida = self.dir / "out"
        rc = reporte.main(["rama", "--raiz", "@I1@", "--hasta", "2", "--formato", "todos",
                           "--base", str(self.base), "--salida", str(salida),
                           "--fecha", "2026-12-25"])
        self.assertEqual(rc, 0)
        self.assertTrue((salida / "rama-i1.md").exists())
        self.assertTrue((salida / "rama-i1.html").exists())
        self.assertEqual(reporte.main(["rama", "--raiz", "@I1@", "--base", str(self.base),
                                       "--publico", "--salida", str(salida)]), 2)

    def test_rama_cli_pdf_cuando_hay_navegador(self):
        if not reporte._navegador():
            self.skipTest("sin Edge/Chrome: el PDF es opcional y esta prueba no aplica")
        salida = self.dir / "out_pdf"
        rc = reporte.main(["rama", "--raiz", "@I1@", "--hasta", "1", "--pdf",
                           "--base", str(self.base), "--salida", str(salida),
                           "--fecha", "2026-12-25"])
        self.assertEqual(rc, 0)
        pdf = salida / "rama-i1.pdf"
        self.assertTrue(pdf.exists(), "hay navegador pero no se generó el PDF")
        self.assertGreater(pdf.stat().st_size, 0)


class TestVivos(unittest.TestCase):
    """es_vivo / cota de nacimiento (fail-closed; hijo más joven − 12)."""

    def _p(self, nac="", defu="", resn=()):
        from gedcom import Persona
        return Persona(id="@I1@", nombre="X", nacimiento=nac, defuncion=defu, resn=list(resn))

    def test_defuncion_basta(self):
        from gedcom import es_vivo
        self.assertFalse(es_vivo(self._p("1950-01-01", "2020-02-02"), None, 2026))

    def test_antiguo_sin_defuncion_no_es_vivo(self):
        from gedcom import es_vivo
        self.assertFalse(es_vivo(self._p("1700"), None, 2026))

    def test_reciente_sin_defuncion_es_vivo(self):
        from gedcom import es_vivo
        self.assertTrue(es_vivo(self._p("1950"), None, 2026))

    def test_sin_fechas_ni_datos_se_presume_viva(self):
        from gedcom import es_vivo
        self.assertTrue(es_vivo(self._p(), None, 2026))

    def test_cota_por_hijo_mas_joven(self):
        from gedcom import Arbol, Familia, Persona, anio_nacimiento_cota, es_vivo
        abuelo = Persona(id="@I1@", nombre="Sin fecha")
        h1 = Persona(id="@I2@", nombre="Mayor", nacimiento="1900", defuncion="1980")
        h2 = Persona(id="@I3@", nombre="Menor", nacimiento="1950", defuncion="2020")
        fam = Familia(id="@F1@", marido="@I1@", hijos=["@I2@", "@I3@"])
        a = Arbol(personas={"@I1@": abuelo, "@I2@": h1, "@I3@": h2}, familias={"@F1@": fam})
        abuelo.fams = ["@F1@"]
        self.assertEqual(anio_nacimiento_cota(abuelo, a), 1938)   # 1950 − 12 (hijo más joven)
        self.assertEqual(anio_nacimiento_cota(h1, a), 1900)       # su propia fecha manda
        self.assertTrue(es_vivo(abuelo, a, 2026))                 # 1938 > 1916 → se presume viva

    def test_cota_transitiva_por_nieto(self):
        from gedcom import Arbol, Familia, Persona, anio_nacimiento_cota, es_vivo
        abuelo = Persona(id="@I1@", nombre="Sin fecha", fams=["@F1@"])
        hijo = Persona(id="@I2@", nombre="Sin fecha tambien", fams=["@F2@"])
        hijo.famc = []
        nieto = Persona(id="@I3@", nombre="Nieto datado", nacimiento="1800", defuncion="1870")
        nieto.famc = []
        a = Arbol(personas={"@I1@": abuelo, "@I2@": hijo, "@I3@": nieto},
                  familias={"@F1@": Familia(id="@F1@", marido="@I1@", hijos=["@I2@"]),
                            "@F2@": Familia(id="@F2@", marido="@I2@", hijos=["@I3@"])})
        hijo.fams = ["@F2@"]
        self.assertEqual(anio_nacimiento_cota(abuelo, a), 1800 - 24)   # dos generaciones × 12
        self.assertFalse(es_vivo(abuelo, a, 2026))

    def test_aft_sin_extremo_reciente_presume_viva(self):
        from gedcom import anio_cota, anio_nacimiento_cota, es_vivo
        p = self._p("AFT 1900")
        self.assertIsNone(anio_cota("AFT 1900"))
        self.assertIsNone(anio_nacimiento_cota(p))
        self.assertTrue(es_vivo(p, None, 2026))                 # fecha desconocida → viva

    def test_bet_y_from_usan_extremo_reciente(self):
        from gedcom import anio_cota, anio_nacimiento_cota, es_vivo
        self.assertEqual(anio_cota("BET 1890 AND 1920"), 1920)
        self.assertEqual(anio_cota("FROM 1890 TO 1910"), 1910)
        self.assertEqual(anio_cota("BEF 1950"), 1950)
        self.assertIsNone(anio_cota("FROM 1890"))                # intervalo abierto
        self.assertEqual(anio_cota("ABT 1900"), 1900)
        for fecha in ("BET 1890 AND 1920", "FROM 1890 TO 1925", "BEF 1950"):
            p = self._p(fecha)
            self.assertTrue(es_vivo(p, None, 2026), fecha)
            self.assertGreater(anio_nacimiento_cota(p), 2026 - 110, fecha)
        # extremo reciente fuera de 110 años → no se presume viva (1910 < 1916 en 2026)
        self.assertEqual(anio_nacimiento_cota(self._p("FROM 1890 TO 1910")), 1910)
        self.assertFalse(es_vivo(self._p("FROM 1890 TO 1910"), None, 2026))
        self.assertFalse(es_vivo(self._p("BET 1700 AND 1750"), None, 2026))
        self.assertFalse(es_vivo(self._p("BEF 1800"), None, 2026))

    def test_cota_por_descendiente_lee_intervalos(self):
        from gedcom import Arbol, Familia, Persona, anio_nacimiento_cota, es_vivo
        padre = Persona(id="@I1@", nombre="Padre /Uno/", fams=["@F1@"])
        hijo = Persona(id="@I2@", nombre="Hijo /Uno/", nacimiento="BET 1940 AND 1950",
                       defuncion="2020")
        a = Arbol(personas={"@I1@": padre, "@I2@": hijo},
                  familias={"@F1@": Familia(id="@F1@", marido="@I1@", hijos=["@I2@"])})
        self.assertEqual(anio_nacimiento_cota(padre, a), 1938)  # 1950 − 12
        self.assertTrue(es_vivo(padre, a, 2026))
        hijo.nacimiento = "AFT 1940"                            # sin extremo → no da cota
        self.assertIsNone(anio_nacimiento_cota(padre, a))
        self.assertTrue(es_vivo(padre, a, 2026))

    def test_verify_presume_viva_con_aft_bet_from(self):
        from verify import verificar
        import json as _json, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "f.json").write_text(_json.dumps({"tipos": ["registro_civil"], "fuentes": {}}),
                                      encoding="utf-8")
            for fecha in ("AFT 1900", "BET 1890 AND 1920", "FROM 1890 TO 1925", "BEF 1950"):
                (d / "arbol.ged").write_text(
                    "0 HEAD\n1 GEDC\n2 VERS 7.0\n1 CHAR UTF-8\n"
                    "0 @I1@ INDI\n1 NAME Ana /Prueba/\n1 SEX F\n1 BIRT\n"
                    f"2 DATE {fecha}\n0 TRLR\n", encoding="utf-8")
                errores = verificar(d / "arbol.ged", d / "f.json")
                self.assertTrue(any("RESN" in e for e in errores), (fecha, errores))
                (d / "arbol.ged").write_text(
                    "0 HEAD\n1 GEDC\n2 VERS 7.0\n1 CHAR UTF-8\n"
                    "0 @I1@ INDI\n1 NAME Ana /Prueba/\n1 SEX F\n1 RESN privacy\n1 BIRT\n"
                    f"2 DATE {fecha}\n0 TRLR\n", encoding="utf-8")
                self.assertEqual(verificar(d / "arbol.ged", d / "f.json"), [], fecha)
            # una fecha antigua con defunción sigue pasando sin RESN
            (d / "arbol.ged").write_text(
                "0 HEAD\n1 GEDC\n2 VERS 7.0\n1 CHAR UTF-8\n"
                "0 @I1@ INDI\n1 NAME Ana /Prueba/\n1 SEX F\n1 BIRT\n2 DATE 1850\n"
                "1 DEAT\n2 DATE 1920\n0 TRLR\n", encoding="utf-8")
            self.assertEqual(verificar(d / "arbol.ged", d / "f.json"), [])

    def test_deat_sin_fecha_es_fallecida_fecha_desconocida(self):
        from gedcom import Arbol, Persona, cargar, es_vivo, privada
        import tempfile
        from pathlib import Path as _P
        texto = (
            "0 HEAD\n1 GEDC\n2 VERS 7.0\n1 CHAR UTF-8\n"
            "0 @I1@ INDI\n1 NAME Sin /Fecha/\n1 SEX M\n1 DEAT\n"
            "0 @I2@ INDI\n1 NAME Con /Y/\n1 SEX M\n1 BIRT\n2 DATE 1980\n1 DEAT Y\n"
            "0 @I3@ INDI\n1 NAME Antiguo /Sin Fecha/\n1 SEX M\n1 BIRT\n2 DATE 1850\n1 DEAT\n"
            "0 @I4@ INDI\n1 NAME Con /Fecha/\n1 SEX M\n1 BIRT\n2 DATE 1950\n1 DEAT\n2 DATE 2020\n"
            "0 @I5@ INDI\n1 NAME Vivo /Sin Nada/\n1 SEX F\n"
            "0 TRLR\n")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = _P(tmp) / "t.ged"
            ruta.write_text(texto, encoding="utf-8")
            a = cargar(ruta)
        self.assertTrue(a.personas["@I1@"].fallecido)
        self.assertEqual(a.personas["@I1@"].defuncion, "")
        self.assertTrue(es_vivo(a.personas["@I1@"], None, 2026))    # sin cota: privada
        self.assertTrue(a.personas["@I2@"].fallecido)
        self.assertTrue(es_vivo(a.personas["@I2@"], None, 2026))    # n. 1980: reciente
        self.assertTrue(a.personas["@I3@"].fallecido)
        self.assertFalse(es_vivo(a.personas["@I3@"], None, 2026))   # n. 1850: fuera de 110
        self.assertFalse(es_vivo(a.personas["@I4@"], None, 2026))   # fecha de defunción
        self.assertFalse(a.personas["@I5@"].fallecido)
        self.assertTrue(es_vivo(a.personas["@I5@"], None, 2026))    # sin DEAT: viva

    def test_verify_deat_sin_fecha_y_resn(self):
        from verify import verificar
        import json as _json, tempfile
        from pathlib import Path as _P
        with tempfile.TemporaryDirectory() as tmp:
            d = _P(tmp)
            (d / "f.json").write_text(_json.dumps({"tipos": [], "fuentes": {}}), encoding="utf-8")
            for cuerpo, espera_error in (
                ("1 NAME Ana /Prueba/\n1 SEX F\n1 DEAT\n", True),
                ("1 NAME Ana /Prueba/\n1 SEX F\n1 BIRT\n2 DATE 1980\n1 DEAT Y\n", True),
                ("1 NAME Ana /Prueba/\n1 SEX F\n1 BIRT\n2 DATE 1850\n1 DEAT\n", False),
                ("1 NAME Ana /Prueba/\n1 SEX F\n1 BIRT\n2 DATE 1950\n1 DEAT\n2 DATE 2020\n", False),
            ):
                (d / "arbol.ged").write_text(
                    "0 HEAD\n1 GEDC\n2 VERS 7.0\n1 CHAR UTF-8\n0 @I1@ INDI\n" + cuerpo +
                    "0 TRLR\n", encoding="utf-8")
                errores = verificar(d / "arbol.ged", d / "f.json")
                self.assertEqual(any("RESN" in e for e in errores), espera_error, (cuerpo, errores))
            # con RESN pasa el caso sin cota
            (d / "arbol.ged").write_text(
                "0 HEAD\n1 GEDC\n2 VERS 7.0\n1 CHAR UTF-8\n0 @I1@ INDI\n"
                "1 NAME Ana /Prueba/\n1 SEX F\n1 RESN privacy\n1 DEAT\n0 TRLR\n",
                encoding="utf-8")
            self.assertEqual(verificar(d / "arbol.ged", d / "f.json"), [])

    def test_cota_por_hijo_antiguo_no_es_vivo(self):
        from gedcom import Arbol, Familia, Persona, es_vivo
        abuelo = Persona(id="@I1@", nombre="Sin fecha", fams=["@F1@"])
        hijo = Persona(id="@I2@", nombre="Antiguo", nacimiento="1730", defuncion="1800")
        fam = Familia(id="@F1@", marido="@I1@", hijos=["@I2@"])
        a = Arbol(personas={"@I1@": abuelo, "@I2@": hijo}, familias={"@F1@": fam})
        self.assertFalse(es_vivo(abuelo, a, 2026))                # 1718 ≤ 1916


class TestCanario(unittest.TestCase):
    """Canario de fuga: los secretos ficticios no salen en export/ ni en informes públicos."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_canario_no_se_fuga_y_el_control_aparece(self):
        import canario
        base = self.dir / "base"
        res = canario.auditar(base, self.dir / "export")
        self.assertEqual(res["fugas"], [])
        self.assertEqual(res["control"], ["CANARIO-CONTROL-0K9K"])
        self.assertGreaterEqual(res["revisados"], 8)
        # la búsqueda de control debe estar en la exportación misma, no solo en los informes
        exportado = (self.dir / "export" / "arbol.ged").read_text(encoding="utf-8") + \
            (self.dir / "export" / "fuentes.json").read_text(encoding="utf-8")
        self.assertIn("CANARIO-CONTROL-0K9K", exportado)
        self.assertIn("Abuelo /Publico/", exportado)
        for tok in canario.TOKENS_SECRETOS:
            self.assertNotIn(tok, exportado)

    def test_el_escaner_detecta_una_fuga_plantada(self):
        import canario
        self.assertEqual(canario.escanear([("ok.md", "texto limpio sin nada")]), [])
        hallados = canario.escanear([("a.md", "limpio"), ("fuga.txt", "x CANARIO-VIVO-7F3A y")])
        self.assertEqual(hallados, [("fuga.txt", "CANARIO-VIVO-7F3A")])

    def test_canario_cli(self):
        import canario
        self.assertEqual(canario.main(), 0)


def _arbol_aleatorio(rng, hoy=None):
    """Genera un árbol GEDCOM válido por construcción. Devuelve (texto, fuentes, meta)."""
    from datetime import date as _date
    ref = hoy.year if isinstance(hoy, _date) else _date.today().year
    P, F = [], []
    fuentes = {"tipos": TIPOS, "fuentes": {
        "@S1@": {"tipo": "registro_civil", "titulo": "Partida", "archivo": "Registro Civil, libro 1, folio 1",
                 "cita": "Acta de control del árbol aleatorio.", "consultado": "2026-01-01"},
        "@S2@": {"tipo": "entrevista", "titulo": "Entrevista familiar", "cita": "Relato familiar de control."},
        "@S3@": {"tipo": "arbol_ajeno", "titulo": "Árbol público de terceros"},
        "@S4@": {"tipo": "entrevista", "titulo": "Entrevista privada", "cita": "nota privada de viva"},
    }}
    nseq = [0]

    def nueva(nombre, nac, defu="", resn=False, nota="", sour=()):
        nseq[0] += 1
        pid = f"@I{nseq[0]}@"
        P.append({"id": pid, "nombre": nombre, "nac": nac, "defu": defu, "resn": resn,
                  "nota": nota, "sour": list(sour), "famc": [], "fams": []})
        return pid

    def familia(padre, madre, hijos):
        fid = f"@F{nseq[0] + 1}@"
        F.append({"id": fid, "husb": padre, "wife": madre, "hijos": hijos})
        for h in hijos:
            next(x for x in P if x["id"] == h)["famc"].append(fid)
        for p in (padre, madre):
            if p:
                next(x for x in P if x["id"] == p)["fams"].append(fid)
        return fid

    y0 = rng.randint(1910, 1950)
    probando = nueva(f"Probando {rng.randint(1, 99)} Robledal",
                     y0, y0 + rng.randint(60, 90))
    nivel = [probando]
    for g in range(1, rng.randint(2, 4) + 1):
        siguiente = []
        for cid in nivel:
            hijo = next(x for x in P if x["id"] == cid)
            yn = int(hijo["nac"])
            padre, madre = None, None
            for rol, sexo in (("Padre", "M"), ("Madre", "F")):
                yp = yn - rng.randint(20, 45)
                yd = max(yp + rng.randint(55, 95), yn + rng.randint(1, 20))
                pid = nueva(f"{rol} {g} {nseq[0]} Apellido{g}", yp, yd)
                next(x for x in P if x["id"] == pid)["sexo"] = sexo
                if rol == "Padre":
                    padre = pid
                else:
                    madre = pid
                siguiente.append(pid)
            familia(padre, madre, [cid])
        nivel = siguiente

    # Un antepasado sin fecha propia pero con hijos antiguos: cota derivada válida
    if rng.random() < 0.7:
        candidatos = [x for x in P if x["defu"] and (x["famc"] or x["fams"])]
        if candidatos:
            elegido = rng.choice(candidatos)
            hijos = [h for fam in F for h in fam["hijos"]
                     if elegido["id"] in (fam["husb"], fam["wife"])]
            ys = [int(next(y for y in P if y["id"] == h)["nac"]) for h in hijos
                  if next((y for y in P if y["id"] == h), {}).get("nac")]
            if ys and max(ys) <= 1890:        # cota ≤ 1878: no se presume viva
                elegido["nac"] = ""

    # Tutor público fallecido + personas vivas (RESN) colgando de él
    vivos = []
    tutor = nueva("Tutor Publico", ref - 82, ref - 2)
    for k in range(rng.randint(1, 2)):
        yv = rng.randint(ref - 60, ref - 20)          # edad del tutor al nacer: 22–62 años
        vid = nueva(f"Vivo {k} {rng.randint(10, 99)} Reservado", yv, "", True,
                    "privado: nota privada de la persona viva", ["@S4@"])
        familia(tutor, None, [vid])
        vivos.append(vid)

    # Enlaces con confianza y fuente variadas
    for x in P:
        if not x["famc"]:
            continue
        conf = rng.choice(["PROVEN", "PROBABLE", "PROVISIONAL"])
        src = {"PROVEN": "@S1@", "PROBABLE": "@S2@", "PROVISIONAL": "@S3@"}[conf]
        x["enlace"] = {fid: (conf, src) for fid in x["famc"]}

    lineas = ["0 HEAD", "1 GEDC", "2 VERS 7.0", "1 CHAR UTF-8"]
    for x in P:
        lineas += [f"0 {x['id']} INDI", f"1 NAME {x['nombre']}"]
        if x["nac"]:
            lineas += ["1 BIRT", f"2 DATE {x['nac']}"]
        if x["defu"]:
            lineas += ["1 DEAT", f"2 DATE {x['defu']}"]
        if x["resn"]:
            lineas.append("1 RESN privacy")
        if x["nota"]:
            lineas.append(f"1 NOTE {x['nota']}")
        for s in x["sour"]:
            lineas.append(f"1 SOUR {s}")
        for fid in x["famc"]:
            conf, src = x.get("enlace", {}).get(fid, ("PROVISIONAL", "@S3@"))
            lineas += [f"1 FAMC {fid}", f"2 _CONF {conf}", f"2 SOUR {src}"]
        for fid in x["fams"]:
            lineas.append(f"1 FAMS {fid}")
    for f in F:
        lineas.append(f"0 {f['id']} FAM")
        if f["husb"]:
            lineas.append(f"1 HUSB {f['husb']}")
        if f["wife"]:
            lineas.append(f"1 WIFE {f['wife']}")
        for h in f["hijos"]:
            lineas.append(f"1 CHIL {h}")
    for sid in ("@S1@", "@S2@", "@S3@", "@S4@"):
        lineas += [f"0 {sid} SOUR", "1 TITL Fuente de prueba"]
    lineas.append("0 TRLR")
    meta = {"vivos": [x for x in P if x["resn"]], "publico": probando}
    return "\n".join(lineas) + "\n", fuentes, meta


class TestPropiedades(unittest.TestCase):
    """Pruebas generativas deterministas (semilla fija) + mutaciones que quitan guardas."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _escribir(self, texto, fuentes, nombre="arbol.ged"):
        d = self.base / "data"
        d.mkdir(parents=True, exist_ok=True)
        g, f = d / nombre, d / "fuentes.json"
        g.write_text(texto, encoding="utf-8", newline="\n")
        f.write_text(json.dumps(fuentes, ensure_ascii=False), encoding="utf-8", newline="\n")
        return g, f

    def test_arboles_aleatorios_invariantes(self):
        import random as _random
        from gedcom import CONFIANZAS
        for semilla in range(6):
            with self.subTest(semilla=semilla):
                texto, fuentes, meta = _arbol_aleatorio(_random.Random(1000 + semilla))
                g, f = self._escribir(texto, fuentes)
                (self.base / "data" / "raiz.txt").write_text(meta["publico"], encoding="utf-8")
                self.assertEqual(verificar(g, f), [])             # el generador produce válidos

                salida = self.base / "export"
                exportar(g, f, salida, "2026-01-01")
                ged_exp = (salida / "arbol.ged").read_text(encoding="utf-8")
                fuentes_exp = (salida / "fuentes.json").read_text(encoding="utf-8")
                self.assertEqual(verificar(salida / "arbol.ged", salida / "fuentes.json"), [])
                arbol_exp = cargar(salida / "arbol.ged")
                for p in arbol_exp.personas.values():             # ningún privado exportado
                    self.assertFalse(privada(p), p.id)
                    for e in p.famc:                              # todo enlace conserva _CONF y fuente
                        self.assertIn(e.confianza, CONFIANZAS)
                        self.assertTrue(e.fuentes, p.id)
                for v in meta["vivos"]:                           # ni rastro de los vivos
                    self.assertNotIn(v["nombre"], ged_exp)
                    self.assertNotIn(v["id"], ged_exp)
                self.assertNotIn("@S4@", fuentes_exp)             # fuente solo de vivos, fuera

                md_persona = reporte.generar_persona(
                    self.base, meta["publico"], publico=True, hoy="2026-01-01").markdown()
                md_rama = reporte.generar_rama(
                    self.base, meta["publico"], publico=True, hoy="2026-01-01").markdown()
                self.assertIn("edición pública", md_persona)
                for v in meta["vivos"]:
                    self.assertNotIn(v["nombre"], md_persona)
                    self.assertNotIn(v["nombre"], md_rama)

    def test_quitar_una_guarda_se_nota(self):
        """Lección del model checker: si se apaga una regla, la puerta debe verlo."""
        import random as _random
        for semilla in range(6):
            with self.subTest(semilla=semilla):
                texto, fuentes, _ = _arbol_aleatorio(_random.Random(2000 + semilla))
                self.assertEqual(self._errores(texto, fuentes), [])
                # 1) sin `_CONF` en un vínculo
                sin_conf = re.sub(r"\n2 _CONF [A-Z]+\n", "\n", texto, count=1)
                self.assertTrue(self._errores(sin_conf, fuentes), "sin _CONF no se detectó")
                # 2) sin `2 SOUR` en un vínculo
                sin_sour = re.sub(r"\n2 SOUR @S\d@\n", "\n", texto, count=1)
                self.assertTrue(self._errores(sin_sour, fuentes), "sin SOUR no se detectó")
                # 3) sin `1 RESN privacy`: el vivo queda al descubierto (fail-closed)
                sin_resn = texto.replace("\n1 RESN privacy\n", "\n", 1)
                errores = self._errores(sin_resn, fuentes)
                self.assertTrue(any("RESN privacy" in e for e in errores), errores)

    def _errores(self, texto, fuentes):
        g, f = self._escribir(texto, fuentes, nombre="mut.ged")
        return verificar(g, f)


class TestPiiCheck(unittest.TestCase):
    """pii_check.py: rutas, correos, tokens, claves, denylist, allow e historia de Git."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.bs = chr(92)          # barra invertida, sin escaparla en el fuente

    def tearDown(self):
        self._tmp.cleanup()

    def _git(self, *args):
        import subprocess
        return subprocess.run(["git", "-C", str(self.dir), *args],
                              capture_output=True, text=True, check=True)

    def _init(self):
        import subprocess
        subprocess.run(["git", "init", "-q", str(self.dir)], check=True, capture_output=True)
        self._git("config", "user.email", "bot@example.com")
        self._git("config", "user.name", "bot")

    def _commit(self, archivos: dict, mensaje="c"):
        for rel, texto in archivos.items():
            p = self.dir / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(texto, encoding="utf-8")
        self._git("add", "-A")
        self._git("commit", "-q", "-m", mensaje)

    def test_detecta_y_nunca_imprime_el_valor(self):
        import pii_check
        self._init()
        token = "gh" + "p_" + "A" * 30
        ruta = "C:" + self.bs + "Users" + self.bs + "nadie" + self.bs + "documentos" + self.bs + "a.txt"
        correo = "alguien" + "@" + "correo-personal.com"
        clave = "-----BEGIN " + "RSA PRIVATE KEY-----"
        self._commit({"f.txt": f"linea 1\n{token}\n{ruta}\n{correo}\n{clave}\n"})
        hallazgos = pii_check.escanear_árbol(self.dir)
        cats = {c for _, c, _ in hallazgos}
        self.assertTrue({"token_github", "ruta_usuario", "correo_personal", "clave_privada"} <= cats, cats)
        texto = "\n".join(f"{d} {c} {v}" for d, c, v in hallazgos)
        for prohibido in (token, "nadie", "alguien", "correo-personal.com"):
            self.assertNotIn(prohibido, texto)
        self.assertIn("ghp_…", texto)            # vista enmascarada del token

    def test_allow_excluye_la_linea(self):
        import pii_check
        self._init()
        token = "gh" + "p_" + "B" * 30
        self._commit({"ok.txt": f"{token}  # pii-guard: allow\n"})
        self.assertEqual(pii_check.escanear_árbol(self.dir), [])

    def test_denylist_normaliza_acentos_y_mayusculas(self):
        import pii_check
        self._init()
        self._commit({"carta.txt": "La familia de Juan  Pérez vivía allí.\n"})
        deny = self.dir / "deny.txt"             # fuera de Git: no se añade al índice
        deny.write_text("# nombres reales\njuan perez\n", encoding="utf-8")
        hallazgos = pii_check.escanear_árbol(self.dir, pii_check.cargar_denylist(deny))
        self.assertEqual([(c, v) for _, c, v in hallazgos], [("denylist", "término #1")])
        self.assertNotIn("Pérez", " ".join(v for _, _, v in hallazgos))

    def test_historia_detecta_lo_borrado(self):
        import pii_check
        self._init()
        token = "gh" + "p_" + "C" * 30
        self._commit({"borrado.txt": token + "\n"}, "añade")
        self._git("rm", "-q", "borrado.txt")
        self._git("commit", "-q", "-m", "quita")
        self.assertEqual(pii_check.escanear_árbol(self.dir), [])        # árbol actual limpio
        hist = pii_check.escanear_historia(self.dir)
        self.assertTrue(any(c == "token_github" and "historia" in d for d, c, _ in hist), hist)
        self.assertNotIn(token, " ".join(v for _, _, v in hist))

    def test_cli_sale_1_si_hay_hallazgo_y_0_si_limpio(self):
        import pii_check
        self._init()
        ruta = "C:" + self.bs + "Users" + self.bs + "persona" + self.bs + "x.txt"
        self._commit({"f.txt": ruta + "\n"})
        self.assertEqual(pii_check.main(["--raiz", str(self.dir)]), 1)
        self._commit({"f.txt": "contenido limpio\n"})
        self.assertEqual(pii_check.main(["--raiz", str(self.dir)]), 0)

    def test_history_sin_git_sale_distinto_de_cero(self):
        import pii_check
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            (pasta / "nota.txt").write_text("nada sensible\n", encoding="utf-8")
            self.assertEqual(pii_check.main(["--raiz", str(pasta), "--history"]), 2)
            with self.assertRaises(pii_check.HistoriaNoLeida):
                pii_check.escanear_historia(pasta)

    def test_history_en_este_repo_sale_0(self):
        import pii_check
        self.assertEqual(pii_check.escanear_historia(TOOLS.parent), [])
        self.assertEqual(pii_check.main(["--raiz", str(TOOLS.parent), "--history"]), 0)

    def test_repositorio_actual_limpio(self):
        import pii_check
        self.assertEqual(pii_check.escanear_árbol(TOOLS.parent), [])


class TestTranscripcion(unittest.TestCase):
    """transcribir_anexos.py: rangos, escritura/lectura, no pisar, manuscrito, herramienta."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_rangos(self):
        import transcribir_anexos as t
        self.assertEqual(t.rango("3"), (3, 3))
        self.assertEqual(t.rango("3-5"), (3, 5))
        for malo in ("x", "5-3", "0", ""):
            with self.assertRaises(ValueError):
                t.rango(malo)

    def test_escribir_y_leer_ida_y_vuelta(self):
        import transcribir_anexos as t
        destino = self.dir / "data" / "transcripciones" / "S2.md"
        t.escribir_transcripcion(
            destino, "S2", "Bautismo de prueba", "registro_parroquial", "Libro 1, folio 2",
            "acopio/x.pdf", "4-5", "Regular",
            [(4, "capa de texto", "Nació el cuatro de mayo."),
             (5, "escaneo (sin texto)", "_(página escaneada sin capa de texto; OCR opcional no usado)_")],
            "capa de texto, escaneo (sin texto)")
        texto = destino.read_text(encoding="utf-8")
        self.assertIn("# S2 — Bautismo de prueba", texto)
        self.assertIn("## Página 4 · capa de texto", texto)
        self.assertIn("## Página 5 · escaneo (sin texto)", texto)
        d = t.leer_transcripcion(destino)
        self.assertEqual(d["titulo"], "S2 — Bautismo de prueba")
        self.assertEqual(d["meta"]["Calidad de lectura"], "Regular")
        self.assertEqual(d["meta"]["Páginas del PDF"], "4-5")
        self.assertIn("tipo `registro_parroquial`", d["meta"]["Fuente"])
        self.assertEqual(sorted(d["paginas"]), [4, 5])
        self.assertEqual(d["paginas"][4]["metodo"], "capa de texto")
        self.assertIn("Nació el cuatro de mayo", d["paginas"][4]["texto"])

    def test_calidad_invalida(self):
        import transcribir_anexos as t
        with self.assertRaises(ValueError):
            t.escribir_transcripcion(self.dir / "x.md", "S1", "T", "t", "a", "p", "1",
                                     "Perfecta", [(1, "capa de texto", "x")])

    def _pdf_falso(self) -> Path:
        pdf = self.dir / "acopio" / "falso.pdf"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(b"%PDF-1.4\n%%EOF\n")
        return pdf

    def test_no_pisa_sin_forzar(self):
        import transcribir_anexos as t
        pdf = self._pdf_falso()
        (self.dir / "data" / "transcripciones").mkdir(parents=True)
        existente = self.dir / "data" / "transcripciones" / "S2.md"
        existente.write_text("# trabajo humano\n", encoding="utf-8")
        rc = t.main(["--fuente", "S2", "--pdf", str(pdf), "--base", str(self.dir)])
        self.assertEqual(rc, 1)
        self.assertEqual(existente.read_text(encoding="utf-8"), "# trabajo humano\n")

    def test_sin_herramienta_sale_2(self):
        import transcribir_anexos as t
        pdf = self._pdf_falso()
        original = t.herramientas_texto
        t.herramientas_texto = lambda: []
        try:
            rc = t.main(["--fuente", "S9", "--pdf", str(pdf), "--base", str(self.dir)])
        finally:
            t.herramientas_texto = original
        self.assertEqual(rc, 2)
        self.assertFalse((self.dir / "data" / "transcripciones" / "S9.md").exists())

    def test_manuscrito_marca_lectura_humana(self):
        import transcribir_anexos as t
        pdf = self._pdf_falso()
        rc = t.main(["--fuente", "S4", "--pdf", str(pdf), "--paginas", "2-3",
                     "--manuscrito", "--base", str(self.dir)])
        self.assertEqual(rc, 0)
        salida = self.dir / "data" / "transcripciones" / "S4.md"
        texto = salida.read_text(encoding="utf-8")
        self.assertIn("## Página 2 · manuscrito (requiere lectura humana)", texto)
        self.assertIn("## Página 3 · manuscrito (requiere lectura humana)", texto)
        self.assertIn("[?]", texto)
        self.assertIn("- Calidad de lectura: Mala", texto)
        self.assertNotIn("OCR", texto.replace("sin OCR", ""))


class TestVisor(unittest.TestCase):
    """render_visor.py: HTML autónomo, JSON embebido, chip, placeholder y CLI."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        import transcribir_anexos as t
        self.trans = t.escribir_transcripcion
        self.trans(self.base / "data" / "transcripciones" / "S1.md", "S1", "Partida de prueba",
                   "registro_civil", "Libro 1, folio 1", "acopio/x.pdf", "1-2", "Buena",
                   [(1, "capa de texto", "Nació el uno de mayo."),
                    (2, "manuscrito (requiere lectura humana)", "[?] pendiente")], "prueba")

    def tearDown(self):
        self._tmp.cleanup()

    def _datos(self, html: str) -> dict:
        import json as _json
        m = re.search(r"const DATOS = (\{.*?\});\n", html, re.S)
        return _json.loads(m.group(1).replace("<\\/", "</"))

    def test_html_autonomo_con_placeholder(self):
        import render_visor
        res = render_visor.generar_visor(self.base)
        html = res["html"].read_text(encoding="utf-8")
        self.assertEqual(res["anexos"], 1)
        self.assertEqual(res["placeholders"], 2)
        d = self._datos(html)
        a = d["anexos"][0]
        self.assertEqual(a["id"], "S1")
        self.assertEqual(a["nums"], [1, 2])
        self.assertEqual(a["calidad"], "Buena")
        self.assertEqual(a["textos"]["1"]["metodo"], "capa de texto")
        self.assertTrue(a["textos"]["2"]["metodo"].startswith("manuscrito"))
        self.assertEqual(a["placeholders"], ["1", "2"])
        self.assertTrue(a["imgs"]["1"].startswith("visor/paginas/S1-1"))
        img = self.base / "sitio" / a["imgs"]["1"]
        self.assertTrue(img.exists())
        self.assertTrue(img.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        # autónomo: sin red, sin fetch, sin JS externo
        self.assertNotIn("fetch(", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)
        self.assertNotIn("<script src", html)
        self.assertIn("@media(max-width:760px)", html.replace(" ", ""))
        self.assertEqual(a["tipo"], "registro_civil")
        self.assertIn("manuscrito", html.lower())
        self.assertIn("c-Buena", html)

    def test_usa_imagen_real_si_existe(self):
        import render_visor
        paginas = self.base / "sitio" / "visor" / "paginas"
        paginas.mkdir(parents=True)
        (paginas / "S1-1.jpg").write_bytes(b"\xff\xd8\xff\xe0jpeg-falso")
        res = render_visor.generar_visor(self.base)
        d = self._datos(res["html"].read_text(encoding="utf-8"))
        a = d["anexos"][0]
        self.assertEqual(a["imgs"]["1"], "visor/paginas/S1-1.jpg")
        self.assertEqual(a["placeholders"], ["2"])
        self.assertEqual(res["imagenes"], 1)
        self.assertEqual(res["placeholders"], 1)

    def test_cli_sin_transcripciones_sale_1(self):
        import render_visor
        with tempfile.TemporaryDirectory() as vacio:
            self.assertEqual(render_visor.main(["--base", vacio]), 1)

    def test_cli_sale_0_y_escribe(self):
        import render_visor
        self.assertEqual(render_visor.main(["--base", str(self.base)]), 0)
        self.assertTrue((self.base / "sitio" / "visor.html").exists())


class TestHomonimos(unittest.TestCase):
    """homonimos.py: esquema del ledger de homónimos y gancho en verify.py."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.ged = self.dir / "t.ged"
        self.ged.write_text(ged(
            "0 @I1@ INDI\n1 NAME Uno /Apellido/\n1 SEX M\n1 BIRT\n2 DATE 1900\n1 DEAT\n2 DATE 1950\n",
            "0 @I2@ INDI\n1 NAME Dos /Apellido/\n1 SEX F\n1 BIRT\n2 DATE 1902\n1 DEAT\n2 DATE 1960\n",
            FUENTE), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _archivo(self, homonimos):
        ruta = self.dir / "homonimos.json"
        ruta.write_text(json.dumps({"version": 1, "homonimos": homonimos}, ensure_ascii=False),
                        encoding="utf-8")
        return ruta

    def _entrada(self, **cambios):
        h = {
            "id": "H01", "nombre": "Amalia Robledal Marín", "nuestro_id": "@I1@",
            "homonimo": {"id_externo": "árbol público", "fechas": "1905 – 1978",
                         "padres": "X e Y", "cónyuge": "no consta", "lugar": "Vereda Alta"},
            "evidencia_que_desempata": "El bautismo (S9) la da por hija de Z.",
            "decision": "descartado", "fecha": "2026-12-01",
        }
        h.update(cambios)
        return h

    def test_real_valida(self):
        from homonimos import validar
        self.assertEqual(validar(TOOLS.parent / "data" / "homonimos.json",
                                 TOOLS.parent / "data" / "arbol.ged"), [])

    def test_valido_y_nuestro_id_sin_arroba(self):
        from homonimos import validar
        self.assertEqual(validar(self._archivo([self._entrada(nuestro_id="I1")]), self.ged), [])

    def test_rechaza_id_duplicado(self):
        from homonimos import validar
        errores = validar(self._archivo([self._entrada(), self._entrada()]), self.ged)
        self.assertTrue(any("duplicado" in e for e in errores), errores)

    def test_rechaza_nuestro_id_inexistente(self):
        from homonimos import validar
        errores = validar(self._archivo([self._entrada(nuestro_id="@I999@")]), self.ged)
        self.assertTrue(any("@I999@" in e and "no existe" in e for e in errores), errores)

    def test_rechaza_campos_decision_y_fecha(self):
        from homonimos import validar
        errores = validar(self._archivo([self._entrada(
            evidencia_que_desempata="", decision="fusionado", fecha="01/12/2026",
            homonimo={"id_externo": "", "fechas": ""}, id="X1")]), self.ged)
        for esperado in ("evidencia_que_desempata", "decision inválida", "ISO", "id inválido",
                         "`homonimo` vacío"):
            self.assertTrue(any(esperado in e for e in errores), (esperado, errores))

    def test_verify_valida_el_ledger_junto_al_gedcom(self):
        self._archivo([self._entrada(nuestro_id="@I999@")])   # inválido, junto al GEDCOM
        errores = verificar(self.ged)
        self.assertTrue(any(e.startswith("homónimos:") for e in errores), errores)
        self._archivo([self._entrada()])                      # corregido
        self.assertEqual(verificar(self.ged), [])

    def test_cli(self):
        import homonimos
        mala = self._archivo([self._entrada(decision="otra")])
        self.assertEqual(homonimos.main(["--ruta", str(mala), "--ged", str(self.ged)]), 1)
        buena = self._archivo([self._entrada()])
        self.assertEqual(homonimos.main(["--ruta", str(buena), "--ged", str(self.ged)]), 0)


class TestGrafo(unittest.TestCase):
    """Grafo SVG (#16): layout puro determinista (node), sin solapes, HTML con grafo y lista."""

    @staticmethod
    def _binaria():
        P, F = {}, {}
        cont = [0]

        def nuevo():
            cont[0] += 1
            pid = f"@P{cont[0]}@"
            P[pid] = {"famc": [], "fams": []}
            return pid

        raiz = nuevo()
        confs = ["PROVEN", "PROBABLE", "PROVISIONAL", "PROVEN", "REFUTED", "PROVEN"]
        frontera = [(raiz, 0)]
        while frontera:
            sig = []
            for pid, gen in frontera:
                if gen >= 6:
                    continue
                padre, madre = nuevo(), nuevo()
                fid = f"@F{len(F) + 1}@"
                F[fid] = {"marido": padre, "mujer": madre, "hijos": [pid]}
                P[pid]["famc"].append({"fam": fid, "conf": confs[gen]})
                P[padre]["fams"].append(fid)
                P[madre]["fams"].append(fid)
                sig += [(padre, gen + 1), (madre, gen + 1)]
            frontera = sig
        return P, F, raiz

    @staticmethod
    def _descendencia():
        P, F = {}, {}

        def add(pid, sexo="M"):
            P[pid] = {"famc": [], "fams": [], "sexo": sexo}
            return pid

        r0, s0 = add("@D0@"), add("@D1@", "F")
        c1, s1 = add("@D2@"), add("@D3@", "F")
        c2, s2 = add("@D4@"), add("@D5@", "F")
        g = [add(f"@D{i}@") for i in range(6, 10)]
        F["@FR0@"] = {"marido": r0, "mujer": s0, "hijos": [c1, c2]}
        F["@FR1@"] = {"marido": c1, "mujer": s1, "hijos": [g[0], g[1]]}
        F["@FR2@"] = {"marido": c2, "mujer": s2, "hijos": [g[2], g[3]]}
        P[r0]["fams"].append("@FR0@")
        P[s0]["fams"].append("@FR0@")
        P[c1]["fams"].append("@FR1@")
        P[c1]["famc"].append({"fam": "@FR0@", "conf": "PROVEN"})
        P[s1]["fams"].append("@FR1@")
        P[c2]["fams"].append("@FR2@")
        P[c2]["famc"].append({"fam": "@FR0@", "conf": "PROVEN"})
        P[s2]["fams"].append("@FR2@")
        for i, h in enumerate(g):
            P[h]["famc"].append({"fam": "@FR1@" if i < 2 else "@FR2@", "conf": "PROVEN"})
        return P, F, r0

    @staticmethod
    def _reloj():
        P = {pid: {"famc": [], "fams": [], "sexo": "M"} for pid in
             ("@H0@", "@H1@", "@H2@", "@H3@", "@H4@", "@H5@", "@H6@")}
        F = {"@FA@": {"marido": "@H1@", "mujer": "@H2@", "hijos": ["@H0@"]},
             "@FB@": {"marido": "@H0@", "mujer": "@H3@", "hijos": ["@H5@", "@H6@"]}}
        P["@H0@"]["famc"].append({"fam": "@FA@", "conf": "PROVEN"})
        P["@H0@"]["fams"].append("@FB@")
        P["@H3@"]["fams"].append("@FB@")
        P["@H1@"]["fams"].append("@FA@")
        P["@H2@"]["fams"].append("@FA@")
        for h in ("@H5@", "@H6@"):
            P[h]["famc"].append({"fam": "@FB@", "conf": "PROVEN"})
        return P, F, "@H0@"

    def _layouts(self):
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node no disponible")
        pp, pf, pr = self._binaria()
        dp, df, dr = self._descendencia()
        hp, hf, hr = self._reloj()
        entradas = {
            "pedigri": {"P": pp, "F": pf, "raiz": pr, "prof": 6, "opts": {}},
            "pedigri_ref": {"P": pp, "F": pf, "raiz": pr, "prof": 6, "opts": {"refutados": True}},
            "pedigri_col": {"P": pp, "F": pf, "raiz": pr, "prof": 6, "opts": {"colapsados": [f"a:{pr}"]}},
            "descendencia": {"P": dp, "F": df, "raiz": dr, "prof": 4, "opts": {}},
            "descendencia_col": {"P": dp, "F": df, "raiz": dr, "prof": 4,
                                 "opts": {"colapsados": [f"d:{dr}"]}},
            "hourglass": {"P": hp, "F": hf, "raiz": hr, "prof": 2, "opts": {}},
        }
        script = (
            "const fs=require('fs'); const g=require(process.argv[1]);"
            "const c=JSON.parse(fs.readFileSync(0,'utf8'));"
            "const fn={pedigri:'layoutPedigri',pedigri_ref:'layoutPedigri',pedigri_col:'layoutPedigri',"
            "descendencia:'layoutDescendencia',descendencia_col:'layoutDescendencia',hourglass:'layoutHourglass'};"
            "function run(nombre,e){const f=g[fn[nombre]];const a=f(e.P,e.F,e.raiz,e.prof,e.opts||{});"
            "const b=f(e.P,e.F,e.raiz,e.prof,e.opts||{});let sol=0;"
            "for(let i=0;i<a.nodos.length;i++)for(let j=i+1;j<a.nodos.length;j++){const x=a.nodos[i],y=a.nodos[j];"
            "if(x.x<y.x+y.w&&y.x<x.x+x.w&&x.y<y.y+y.h&&y.y<x.y+x.h)sol++;}"
            "return {nodos:a.nodos.length,enlaces:a.enlaces.length,det:JSON.stringify(a)===JSON.stringify(b),"
            "solapes:sol,ids:a.nodos.map(n=>n.id),ys:a.nodos.map(n=>[n.id,n.gen,Math.round(n.y)]),"
            "confs:a.enlaces.map(e=>e.conf)};}"
            "const o={};Object.keys(c).forEach(k=>{o[k]=run(k,c[k]);});console.log(JSON.stringify(o));"
        )
        r = subprocess.run([node, "-e", script, str(TOOLS / "sitio_assets" / "grafo.js")],
                           input=json.dumps(entradas), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        return json.loads(r.stdout)

    def test_pedigri_seis_generaciones_determinista_sin_solapes(self):
        o = self._layouts()
        p = o["pedigri"]
        self.assertTrue(p["det"])
        self.assertEqual(p["solapes"], 0)
        self.assertEqual(p["nodos"], 31)          # gen 0..4: 1+2+4+8+16 (el REFUTED de gen 4 corta)
        self.assertEqual(p["enlaces"], 30)        # 2 por persona con padres (15 × 2)
        self.assertEqual(set(p["confs"]), {"PROVEN", "PROBABLE", "PROVISIONAL"})

    def test_pedigri_refutados_y_colapso(self):
        o = self._layouts()
        pr = o["pedigri_ref"]
        self.assertEqual(pr["nodos"], 127)        # gen 0..6 completos: 1+2+4+8+16+32+64
        self.assertEqual(pr["enlaces"], 126)
        self.assertEqual(pr["solapes"], 0)
        self.assertEqual(pr["confs"].count("REFUTED"), 32)
        pc = o["pedigri_col"]
        self.assertEqual(pc["nodos"], 1)          # colapso de la raíz: sin padres
        self.assertEqual(pc["enlaces"], 0)

    def test_descendencia_y_colapso(self):
        o = self._layouts()
        d = o["descendencia"]
        self.assertTrue(d["det"])
        self.assertEqual(d["solapes"], 0)
        self.assertEqual(d["nodos"], 10)          # raíz+pareja, 2 hijos+parejas, 4 nietos
        self.assertEqual(d["enlaces"], 6)
        c = o["descendencia_col"]
        self.assertEqual(c["nodos"], 2)           # raíz + pareja, sin hijos
        self.assertEqual(c["enlaces"], 0)

    def test_hourglass_arriba_y_abajo(self):
        o = self._layouts()
        hg = o["hourglass"]
        self.assertTrue(hg["det"])
        self.assertEqual(hg["solapes"], 0)
        self.assertEqual(hg["nodos"], 6)          # padres, foco+pareja, 2 hijos
        ys = dict((i, y) for i, g, y in hg["ys"])
        self.assertLess(ys["@H1@"], ys["@H0@"])   # padres arriba
        self.assertLess(ys["@H2@"], ys["@H0@"])
        self.assertEqual(ys["@H3@"], ys["@H0@"])  # pareja al lado
        self.assertGreater(ys["@H5@"], ys["@H0@"])  # hijos abajo

    @staticmethod
    def _hueco():
        P = {pid: {"famc": [], "fams": [], "sexo": "M"} for pid in ("@R@", "@FA@", "@GA@")}
        F = {"@F0@": {"marido": "@FA@", "mujer": None, "hijos": ["@R@"]},
             "@F1@": {"marido": "@GA@", "mujer": None, "hijos": ["@FA@"]}}
        P["@R@"]["famc"].append({"fam": "@F0@", "conf": "PROVEN"})
        P["@FA@"]["famc"].append({"fam": "@F1@", "conf": "PROBABLE"})
        P["@FA@"]["fams"].append("@F0@")
        P["@GA@"]["fams"].append("@F1@")
        return P, F, "@R@"

    def _abanico(self):
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node no disponible")
        entradas = {"binaria": None, "hueco": None}
        pp, pf, pr = self._binaria()
        entradas["binaria"] = {"P": pp, "F": pf, "raiz": pr, "prof": 6}
        hp, hf, hr = self._hueco()
        entradas["hueco"] = {"P": hp, "F": hf, "raiz": hr, "prof": 2}
        script = (
            "const fs=require('fs'); const g=require(process.argv[1]);"
            "const c=JSON.parse(fs.readFileSync(0,'utf8'));"
            "function run(nombre,e){const a=g.layoutAbanico(e.P,e.F,e.raiz,e.prof,{});"
            "const b=g.layoutAbanico(e.P,e.F,e.raiz,e.prof,{});"
            "return {det:JSON.stringify(a)===JSON.stringify(b),sectores:a.sectores.length,"
            "vacios:a.vacios.length,prof:a.prof,R0:a.R0,T:a.T,cx:a.cx,cy:a.cy,ancho:a.ancho,alto:a.alto,"
            "s:a.sectores.map(s=>({id:s.id,gen:s.gen,i:s.i,a0:s.a0,a1:s.a1,r0:s.r0,r1:s.r1,conf:s.conf,rama:s.rama,mid:s.mid})),"
            "v:a.vacios.map(s=>({gen:s.gen,i:s.i,a0:s.a0,a1:s.a1}))};}"
            "const o={};Object.keys(c).forEach(k=>{o[k]=run(k,c[k]);});console.log(JSON.stringify(o));"
        )
        r = subprocess.run([node, "-e", script, str(TOOLS / "sitio_assets" / "grafo.js")],
                           input=json.dumps(entradas), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        return json.loads(r.stdout)

    def test_abanico_radial_sin_solapes_angulares(self):
        o = self._abanico()
        b = o["binaria"]
        self.assertTrue(b["det"])
        self.assertEqual(b["prof"], 4)            # el REFUTED de gen 4 corta el abanico
        self.assertEqual(b["sectores"], 30)       # 2+4+8+16
        self.assertEqual(b["vacios"], 0)
        import math
        for gen in (1, 2, 3, 4):
            s = [x for x in b["s"] if x["gen"] == gen]
            self.assertEqual(len(s), 2 ** gen)
            self.assertAlmostEqual(sum(x["a0"] - x["a1"] for x in s), math.pi, places=6)
            for x in s:
                self.assertAlmostEqual(x["r0"], b["R0"] + (gen - 1) * b["T"], places=6)
                self.assertAlmostEqual(x["r1"], b["R0"] + gen * b["T"], places=6)
                self.assertIn(x["conf"], ("PROVEN", "PROBABLE", "PROVISIONAL"))
                if gen == 1:
                    self.assertIn(x["rama"], (0, 1))
                else:
                    self.assertIn(x["rama"], (0, 1, 2, 3))
        # los sectores de la misma generación no se solapan (orden y arco > 0)
        for gen in (1, 2, 3, 4):
            s = sorted([x for x in b["s"] if x["gen"] == gen], key=lambda x: x["a1"])
            for a, c in zip(s, s[1:]):
                self.assertAlmostEqual(a["a0"], c["a1"], places=9)

    def test_abanico_marca_arcos_vacios(self):
        h = self._abanico()["hueco"]
        self.assertEqual(h["sectores"], 2)        # FA (gen 1) y GA (gen 2)
        self.assertEqual(h["vacios"], 2)          # madre desconocida (gen 1) y abuela (gen 2)
        gens = sorted(x["gen"] for x in h["v"])
        self.assertEqual(gens, [1, 2])

    def test_html_con_grafo_y_lista_accesible(self):
        import sitio
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", salida=d / "i.html",
                                datos_json=d / "d.json")
            html = (d / "i.html").read_text(encoding="utf-8")
            for token in ('id="grafo-wrap"', "SitioGrafoLayout", "grafoMontar", "d3.zoom",
                          "Lista en texto", "data-gvista", "glink", "gnodo", "grafo-panel",
                          "prefers-reduced-motion", "layoutAbanico", "gsector", "gvacio",
                          "gfoco", "g-exportar", "g-imprimir", "Descargar SVG",
                          "Imprimir / PDF"):
                self.assertIn(token, html)
            self.assertIn("Árbol", html)
            r = sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", edicion="web",
                                    salida=d / "w" / "index.html")
            wh = (d / "w" / "index.html").read_text(encoding="utf-8")
            self.assertIn('src="assets/grafo.js"', wh)
            self.assertTrue((d / "w" / "assets" / "grafo.js").exists())


class TestDocs(unittest.TestCase):
    """Vista Documentación y diagramas Mermaid pre-renderizados (#21)."""

    def test_markdown_minimo(self):
        import sitio
        md = ("# Título\n\nTexto **negrita** y `code` y [otro](REGLAS-EVIDENCIA.md) y "
              "<script>x</script>.\n\n- uno\n- dos\n\n```js\nlet a = 1 < 2;\n```\n\n"
              "> cita\n\n| A | B |\n|---|---|\n| 1 | 2 |\n")
        h = sitio.markdown_minimo(md, "T")
        self.assertIn("<h1 ", h) and self.assertIn("Título</h1>", h)
        self.assertIn("<strong>negrita</strong>", h)
        self.assertIn("<code>code</code>", h)
        self.assertIn('<a href="#/docs/REGLAS-EVIDENCIA">otro</a>', h)
        self.assertIn("&lt;script&gt;", h) and self.assertNotIn("<script>", h)
        self.assertIn("<ul><li>uno</li><li>dos</li></ul>", h)
        self.assertIn('<pre><code class="lang-js">let a = 1 &lt; 2;</code></pre>', h)
        self.assertIn("<blockquote><p>cita</p></blockquote>", h)
        self.assertIn('<table class="t"><thead><tr><th>A</th><th>B</th></tr></thead>', h)
        # autolink
        self.assertIn('href="https://ejemplo.invalid/x"', sitio.markdown_minimo("<https://ejemplo.invalid/x>"))

    def test_mermaid_con_svg_o_fallback(self):
        import sitio
        indice = sitio._indice_diagramas()
        self.assertTrue(indice, "falta tools/sitio_assets/diagramas/indice.json")
        # un bloque mermaid conocido usa el SVG pre-renderizado
        k, f = sorted(indice.items())[0]
        self.assertTrue((sitio.DIAGRAMAS / f).exists())
        import render_diagramas  # módulo hermano en tools/
        fuente = next(iter(render_diagramas.bloques().items()))
        h = sitio.markdown_minimo("```mermaid\n" + fuente[1] + "\n```", "d")
        self.assertIn(f'<img alt="Diagrama" src="__DIAG__/{fuente[0]}__"', h)
        # un bloque desconocido cae al fuente en <pre>, sin romper
        h2 = sitio.markdown_minimo("```mermaid\nflowchart LR\n  X --> Y\n```", "d")
        self.assertIn('<pre class="mermaid-src"><code>', h2)
        self.assertIn("X --&gt; Y", h2)

    def test_no_se_publican_docs_internos(self):
        import sitio
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "docs").mkdir()
            (base / "docs" / "PUB.md").write_text("# Público\n\nTexto.\n", encoding="utf-8")
            (base / "docs" / "INT.md").write_text(
                "# Interno\n\nVer ../alcornocal-bucare-open/tools.\n", encoding="utf-8")
            orig = sitio.DOCS_SITIO
            sitio.DOCS_SITIO = (("PUB.md", "Público", "ok"), ("INT.md", "Interno", "no"))
            try:
                docs = sitio.docs_publicables(base)
            finally:
                sitio.DOCS_SITIO = orig
            self.assertEqual([d["id"] for d in docs], ["PUB"])
            self.assertIn("<h1 ", docs[0]["html"])

    def test_documentacion_en_el_sitio_y_assets(self):
        import sitio
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", salida=d / "i.html",
                                datos_json=d / "d.json")
            html = (d / "i.html").read_text(encoding="utf-8")
            for token in ('["docs","Documentación"]', "data-doc", "vDocs", "doc-diagrama",
                          "doc-fuente", "Todos los documentos", "data:image/svg+xml;base64,",
                          "Flujo de trabajo"):
                self.assertIn(token, html)
            self.assertNotIn("__DIAG__/", html)            # tokens resueltos en la edición archivo
            self.assertNotIn("mermaid.min.js", html)
            datos = json.loads((d / "d.json").read_text(encoding="utf-8"))
            ids = [x["id"] for x in datos["docs"]]
            self.assertIn("FLUJO-DE-TRABAJO", ids)
            self.assertNotIn("PRIVACIDAD", ids)
            flujo = next(x for x in datos["docs"] if x["id"] == "FLUJO-DE-TRABAJO")
            self.assertEqual(flujo["html"].count("data:image/svg+xml;base64,"), 2)
            # edición web: los SVG van como assets (sin CDN)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", edicion="web",
                                salida=d / "w" / "index.html")
            wh = (d / "w" / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("cdn", wh.lower())
            self.assertNotIn("__DIAG__/", wh)
            diag = d / "w" / "assets" / "diagramas"
            self.assertTrue(diag.exists())
            svgs = list(diag.glob("*.svg"))
            self.assertEqual(len(svgs), 2)
            wjs = (d / "w" / "assets" / "datos.js").read_text(encoding="utf-8")
            self.assertIn("assets/diagramas/", wjs)
            self.assertNotIn("__DIAG__/", wjs)

    def test_mermaid_en_docs_y_svg_versionados(self):
        import render_diagramas
        import sitio
        for nombre in ("DISENO-SITIO.md", "FLUJO-DE-TRABAJO.md"):
            texto = (TOOLS.parent / "docs" / nombre).read_text(encoding="utf-8")
            self.assertIn("```mermaid", texto, nombre)
        fuentes = render_diagramas.bloques()
        self.assertGreaterEqual(len(fuentes), 4)
        indice = sitio._indice_diagramas()
        for k in fuentes:
            self.assertIn(k, indice)
            self.assertTrue((sitio.DIAGRAMAS / indice[k]).exists())
            self.assertIn("<svg", (sitio.DIAGRAMAS / indice[k]).read_text(encoding="utf-8")[:200])


class TestDespliegue(unittest.TestCase):
    """Cloudflare Pages (#22): workflow, cabeceras y chequeo del artefacto."""

    def _generar_web(self, d):
        import sitio
        sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", edicion="web",
                            salida=Path(d) / "index.html", datos_json=Path(d) / "datos.json")
        return Path(d)

    def test_workflow_pages(self):
        wf = (TOOLS.parent / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        for tok in ("python tools/test_tools.py", "python tools/verify.py data/arbol.ged",
                    "python tools/canario.py", "python tools/pii_check.py --history",
                    "python tools/sitio.py --edicion web",
                    "python tools/chequeo_artefacto.py sitio/web",
                    "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID",
                    "pages deploy sitio/web", "alcornocal-bucare-open",
                    "environment: cloudflare-pages", "github.event_name != 'pull_request'",
                    "head.repo.full_name == github.repository",
                    "CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}",
                    "CLOUDFLARE_ACCOUNT_ID: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}",
                    "env.CLOUDFLARE_API_TOKEN != ''", "env.CLOUDFLARE_ACCOUNT_ID != ''",
                    "branches: [main]", "pull_request:", "workflow_dispatch:",
                    "fetch-depth: 0"):
            self.assertIn(tok, wf)
        self.assertNotIn("--privado", wf)
        self.assertNotIn("if: ${{ secrets.", wf)   # GitHub no permite secrets en if:
        # sin secretos el trabajo no falla: hay aviso y el deploy queda condicionado
        self.assertIn("Aviso sin secretos", wf)
        self.assertIn("no se despliega", wf)
        self.assertIn("--commit-dirty=true", wf)

    def test_headers_y_chequeo_del_artefacto(self):
        import chequeo_artefacto
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            d = self._generar_web(Path(tmp) / "web")
            h = (d / "_headers").read_text(encoding="utf-8")
            self.assertIn("/assets/*", h)
            self.assertIn("Cache-Control: public, max-age=3600", h)
            self.assertIn("/index.html\n  Cache-Control: no-cache", h)
            self.assertIn("X-Content-Type-Options: nosniff", h)
            self.assertEqual(chequeo_artefacto.revisar(d, TOOLS.parent), [])
            self.assertEqual(chequeo_artefacto.main([str(d)]), 0)
            # la edición archivo no lleva _headers
            import sitio
            out = Path(tmp) / "arch" / "index.html"
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", salida=out)
            self.assertFalse((out.parent / "_headers").exists())

            ids, nombres = chequeo_artefacto.personas_privadas(TOOLS.parent / "data" / "arbol.ged")
            self.assertTrue(ids and nombres)
            # una persona privada en un asset → hallazgo
            copia = Path(tmp) / "fuga"
            shutil.copytree(d, copia)
            (copia / "assets" / "x.js").write_text("var a = '" + nombres[0] + "';", encoding="utf-8")
            self.assertTrue(any("RESN privacy" in x for x in chequeo_artefacto.revisar(copia, TOOLS.parent)))
            # token canario y fetch() → hallazgos
            (copia / "assets" / "x.js").write_text("var t = 'CANARIO-VIVO-7F3A'; fetch('x')", encoding="utf-8")
            hs = chequeo_artefacto.revisar(copia, TOOLS.parent)
            self.assertTrue(any("canario" in x for x in hs), hs)
            self.assertTrue(any("fetch(" in x for x in hs), hs)
            # carga remota y archivo imprescindible ausente
            (copia / "assets" / "x.js").unlink()
            idx = copia / "index.html"
            idx.write_text(idx.read_text(encoding="utf-8") + '<script src="https://cdn.invalid/x.js"></script>',
                           encoding="utf-8")
            self.assertTrue(any("remoto" in x for x in chequeo_artefacto.revisar(copia, TOOLS.parent)))
            (copia / "_headers").unlink()
            self.assertIn("falta _headers", chequeo_artefacto.revisar(copia, TOOLS.parent))
            self.assertEqual(chequeo_artefacto.main([str(copia)]), 1)

    def test_chequeo_exige_modo_publico_y_transcripciones(self):
        import chequeo_artefacto
        with tempfile.TemporaryDirectory() as tmp:
            d = self._generar_web(Path(tmp) / "web")
            # datos.json de modo privado → hallazgo
            dj = d / "datos.json"
            datos = json.loads(dj.read_text(encoding="utf-8"))
            datos["meta"]["modo"] = "privado"
            dj.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
            hs = chequeo_artefacto.revisar(d, TOOLS.parent)
            self.assertTrue(any("modo público" in x for x in hs), hs)
            # no texto de transcripciones en el artefacto
            datos["meta"]["modo"] = "publico"
            dj.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
            trans = chequeo_artefacto.textos_transcripcion(TOOLS.parent)
            self.assertTrue(trans)
            (d / "assets" / "doc.txt").write_text(trans[0][1], encoding="utf-8")
            hs = chequeo_artefacto.revisar(d, TOOLS.parent)
            self.assertTrue(any("transcripción" in x for x in hs), hs)

    def test_despliegue_documentado(self):
        doc = (TOOLS.parent / "docs" / "DESPLIEGUE.md").read_text(encoding="utf-8")
        for tok in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "pages deploy",
                    "Direct Upload", "pr-<número>", "Delete deployment",
                    "chequeo_artefacto.py", "_headers", "pages.dev"):
            self.assertIn(tok, doc)
        flujo = (TOOLS.parent / "docs" / "FLUJO-DE-TRABAJO.md").read_text(encoding="utf-8")
        self.assertIn("DESPLIEGUE.md", flujo)


class TestDiseno(unittest.TestCase):
    """Criterios de diseño (docs/CRITERIOS-DISENO.md): comprobaciones baratas."""

    def test_css_cumple_los_criterios(self):
        css = (TOOLS / "sitio_assets" / "sitio.css").read_text(encoding="utf-8")
        self.assertNotIn("text-transform:uppercase", css)      # criterio 1
        self.assertNotIn("letter-spacing", css)                # criterio 1
        self.assertIn(":focus-visible{outline:2px solid var(--accent)", css)  # 3
        self.assertIn("@media (prefers-reduced-motion: reduce)", css)          # 4
        self.assertIn("table.t tbody tr:nth-child(even)", css)                # 6
        self.assertIn('html[data-tema="oscuro"] .vacio', css)                 # 5/10
        i = css.index(".vacio{")
        bloque = css[i:css.index("}", i)]
        self.assertIn("dashed", bloque) and self.assertIn("background", bloque)
        self.assertIn(".saltar{", css) and ".saltar:focus" in css             # 7
        self.assertIn("min-height:34px", css)                                 # 11
        self.assertIn('html[data-tema="oscuro"]', css)                        # 10

    def test_html_accesible_y_hero(self):
        import sitio
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", salida=d / "i.html",
                                datos_json=d / "d.json")
            html = (d / "i.html").read_text(encoding="utf-8")
            self.assertIn('<html lang="es">', html)
            self.assertIn('class="saltar" href="#contenido"', html)
            self.assertIn('id="contenido"', html)
            # hero de la ficha: nombre, años y acciones en la misma tarjeta, en ese orden
            self.assertIn('class="card ficha-hero"', html)
            i = html.index("function ficha(id)")
            j = html.index("hero-acciones", i)
            self.assertLess(html.index("<h2>", i), j)
            self.assertLess(html.index("hero-meta", i), j)
            # estados vacíos explícitos
            self.assertGreaterEqual(html.count("class='vacio'") + html.count('class="vacio"'), 6)

    def test_criterios_documentados_con_licencias(self):
        doc = (TOOLS.parent / "docs" / "CRITERIOS-DISENO.md").read_text(encoding="utf-8")
        for token in ("hallmark", "no-slop-ui", "design-anti-slop", "impeccable",
                      "emilkowalski", "MIT", "Apache-2.0", "sin licencia",
                      "text-transform:uppercase", "TestDiseno"):
            self.assertIn(token, doc)
        self.assertIn("CRITERIOS-DISENO.md", (TOOLS.parent / "docs" / "DISENO-SITIO.md").read_text(encoding="utf-8"))


class TestNarrativa(unittest.TestCase):
    """Narrativa (#20): recorrido guiado válido y controles de presentación/evidencia."""

    def test_relato_valido_en_el_ejemplo(self):
        import sitio
        d = sitio.recolectar(TOOLS.parent, publico=True)
        relato = d["relato"]
        self.assertGreaterEqual(len(relato), 4)
        for p in relato:
            self.assertIn(p["vista"], ("familia", "arbol", "tiempo", "lugares", "registros",
                                       "grupos", "busqueda", "pistas", "preguntas"))
            self.assertTrue(p["titulo"].strip())
            self.assertTrue(p["texto"].strip())
            texto = p["titulo"] + " " + p["texto"]
            for marca in ("@I", "@S", "@F", "RESN", "_CONF"):
                self.assertNotIn(marca, texto)
            if p.get("persona"):
                self.assertIn(p["persona"], d["personas"])
            if p.get("grafo"):
                self.assertIn(p["grafo"], ("pedigri", "descendencia", "hourglass", "abanico"))
        vistas = {p["vista"] for p in relato}
        self.assertEqual(vistas, {"familia", "arbol", "tiempo", "preguntas"})
        grafos = {p.get("grafo") for p in relato if p["vista"] == "arbol"}
        self.assertEqual(grafos, {"pedigri", "abanico"})
        ref = [p for p in relato if p.get("persona") == "@I11@"]
        self.assertEqual(len(ref), 1)                    # la parada del vínculo refutado
        self.assertIn("desmintió", ref[0]["texto"])
        self.assertIn("homónimo", ref[0]["texto"])       # cita el ledger de homónimos

    def test_relato_valido_en_privado(self):
        import sitio
        d = sitio.recolectar(TOOLS.parent, publico=False)
        for p in d["relato"]:
            if p.get("persona"):
                self.assertIn(p["persona"], d["personas"])
            self.assertNotIn("@I", p["texto"])

    def test_html_con_narrativa(self):
        import sitio
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", salida=d / "i.html",
                                datos_json=d / "d.json")
            html = (d / "i.html").read_text(encoding="utf-8")
            for token in ("btn-tour", "btn-presentar", "sel-evidencia", 'id="tour"',
                          "tour-barra", "tour-next", "tour-prev", "tour-salir",
                          "Narrativa", "aplicarParada", "presentacion", "data-evidencia",
                          'body.presentacion', ".destello", "Recorrido", "Presentar",
                          '"relato"', "relato"):
                self.assertIn(token, html)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", edicion="web",
                                salida=d / "w" / "index.html")
            wh = (d / "w" / "index.html").read_text(encoding="utf-8")
            self.assertIn('src="assets/narrativa.js"', wh)
            self.assertTrue((d / "w" / "assets" / "narrativa.js").exists())


class TestFicha(unittest.TestCase):
    """Ficha narrativa (#19): ego-grafo (layout puro) y bloques de la ficha."""

    def _ego(self):
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node no disponible")
        import sitio
        d = sitio.recolectar(TOOLS.parent, publico=True)
        entradas = {"P": d["personas"], "F": d["familias"],
                    "ids": ["@I4@", "@I2@", "@I11@", "@I9@"]}
        script = (
            "const fs=require('fs'); const g=require(process.argv[1]);"
            "const c=JSON.parse(fs.readFileSync(0,'utf8'));"
            "const out={}; c.ids.forEach(id=>{ const a=g.layoutEgo(c.P,c.F,id,{}); const b=g.layoutEgo(c.P,c.F,id,{});"
            "let sol=0; for(let i=0;i<a.nodos.length;i++)for(let j=i+1;j<a.nodos.length;j++){"
            "const x=a.nodos[i],y=a.nodos[j]; if(x.x<y.x+y.w&&y.x<x.x+x.w&&x.y<y.y+y.h&&y.y<x.y+x.h)sol++;}"
            "out[id]={padres:a.padres,hermanos:a.hermanos,pareja:a.pareja,hijos:a.hijos,nietos:a.nietos,"
            "nodos:a.nodos.length,enlaces:a.enlaces.map(e=>({de:e.de,a:e.a,conf:e.conf})),"
            "refutados:a.refutados.map(r=>({fam:r.fam,dir:r.direccion,padres:r.padres,hijo:r.hijo,hermano:r.hermano,nota:r.nota})),"
            "det:JSON.stringify(a)===JSON.stringify(b),solapes:sol}; });"
            "console.log(JSON.stringify(out));"
        )
        r = subprocess.run([node, "-e", script, str(TOOLS / "sitio_assets" / "ficha.js")],
                           input=json.dumps(entradas), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        return json.loads(r.stdout)

    def test_ego_grafo_exacto_en_el_ejemplo(self):
        o = self._ego()
        t = o["@I4@"]                                  # Tomás
        self.assertTrue(t["det"])
        self.assertEqual(t["solapes"], 0)
        self.assertEqual(t["padres"], ["@I9@", "@I10@"])
        self.assertEqual(t["pareja"], ["@I5@"])
        self.assertEqual(t["hijos"], ["@I2@", "@I14@"])
        self.assertEqual(t["hermanos"], [])
        self.assertEqual(t["nodos"], 6)
        self.assertEqual(len(t["enlaces"]), 5)
        self.assertEqual({e["conf"] for e in t["enlaces"]},
                         {"PROVEN", "PAREJA", "DISPUTED"})
        self.assertEqual(len(t["refutados"]), 1)       # hermana Amalia refutada
        self.assertEqual(t["refutados"][0]["dir"], "hermano")
        self.assertEqual(t["refutados"][0]["hermano"], "@I11@")

        a = o["@I2@"]                                  # Andrés en modo público
        self.assertEqual(a["padres"], ["@I4@", "@I5@"])
        self.assertEqual(a["pareja"], [])              # Carmen es RESN: no está en público
        self.assertEqual(a["nodos"], 4)                # padres + yo + hermana (DISPUTED)

        am = o["@I11@"]                                # Amalia: solo vínculo REFUTED aparte
        self.assertEqual(am["padres"], [])
        self.assertEqual(am["nodos"], 1)
        self.assertEqual(len(am["refutados"]), 1)
        self.assertEqual(am["refutados"][0]["dir"], "arriba")
        self.assertEqual(am["refutados"][0]["padres"], ["@I9@", "@I10@"])

        ev = o["@I9@"]                                 # Evaristo: Amalia fuera de hijos, en refutados
        self.assertEqual(ev["pareja"], ["@I10@"])
        self.assertEqual(ev["hijos"], ["@I4@"])
        self.assertEqual(len(ev["refutados"]), 1)
        self.assertEqual(ev["refutados"][0]["dir"], "abajo")
        self.assertEqual(ev["refutados"][0]["hijo"], "@I11@")

    def test_html_con_ficha_narrativa(self):
        import sitio
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", salida=d / "i.html",
                                datos_json=d / "d.json")
            html = (d / "i.html").read_text(encoding="utf-8")
            for token in ("ficha-hero", "ego-wrap", "fichaMontar", "SitioFichaLayout",
                          "Familia cercana", "Cronología", "Cómo se sabe", "Qué falta",
                          "fichaComoSabe", "fichaQueFalta", "fichaCita", "blockquote",
                          "f-arbol", "f-abanico", "f-imprimir", "Vínculo refutado",
                          "ul class=\"cron\"", "cs-fuente", "grafoAbrir"):
                self.assertIn(token, html)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", edicion="web",
                                salida=d / "w" / "index.html")
            wh = (d / "w" / "index.html").read_text(encoding="utf-8")
            self.assertIn('src="assets/ficha.js"', wh)
            self.assertTrue((d / "w" / "assets" / "ficha.js").exists())


class TestTiempo(unittest.TestCase):
    """Línea de tiempo de vidas (#18): layout puro determinista (node) y HTML."""

    _P = {
        "@A@": {"anio_nac": 1900, "anio_defun": 1970, "nac": "1900", "defun": "1970",
                "eventos": [{"fecha": "1940-02-01"}, {"fecha": "1950"}]},
        "@B@": {"anio_nac": 1925, "anio_defun": 0, "nac": "1925-03-01", "defun": "", "eventos": []},
        "@C@": {"anio_nac": 1910, "anio_defun": 1960, "nac": "ABT 1910", "defun": "ABT 1960",
                "eventos": []},
        "@D@": {"anio_nac": 0, "anio_defun": 0, "nac": "", "defun": "", "eventos": []},
        "@E@": {"anio_nac": 0, "anio_defun": 1930, "nac": "", "defun": "1930",
                "eventos": [{"fecha": "1920"}]},
    }

    def _layout(self, P=None, opts=None):
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node no disponible")
        entradas = {"P": P or self._P, "opts": opts or {"ancho": 1000, "mIzq": 170, "mDer": 30}}
        script = (
            "const fs=require('fs'); const g=require(process.argv[1]);"
            "const c=JSON.parse(fs.readFileSync(0,'utf8'));"
            "const a=g.layoutTimeline(c.P,c.opts); const b=g.layoutTimeline(c.P,c.opts);"
            "console.log(JSON.stringify({r:a, det:JSON.stringify(a)===JSON.stringify(b),"
            "x:g.xAnio(1935,a.a0,a.a1,a.ancho,a.mIzq,a.mDer), x0:g.xAnio(a.a0,a.a0,a.a1,a.ancho,a.mIzq,a.mDer),"
            "x1:g.xAnio(a.a1,a.a0,a.a1,a.ancho,a.mIzq,a.mDer)}));"
        )
        r = subprocess.run([node, "-e", script, str(TOOLS / "sitio_assets" / "tiempo.js")],
                           input=json.dumps(entradas), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        return json.loads(r.stdout)

    def test_carriles_orden_dominio_y_puntos(self):
        o = self._layout()
        r = o["r"]
        self.assertTrue(o["det"])
        self.assertFalse(r["vacio"])
        self.assertEqual((r["a0"], r["a1"]), (1900, 1970))
        self.assertEqual([c["id"] for c in r["carriles"]], ["@A@", "@C@", "@B@", "@E@"])
        self.assertEqual(r["sinFecha"], ["@D@"])
        por = {c["id"]: c for c in r["carriles"]}
        self.assertFalse(por["@A@"]["punto"])          # 1900–1970: barra
        self.assertFalse(por["@C@"]["punto"])          # ABT 1910–ABT 1960: barra
        self.assertTrue(por["@B@"]["punto"])           # sin defunción: punto
        self.assertTrue(por["@E@"]["punto"])           # solo defunción: punto
        self.assertEqual(por["@A@"]["x_ini"], 170)     # mIzq
        self.assertEqual(por["@A@"]["x_fin"], 970)     # ancho - mDer
        xs = [c["x_ini"] for c in r["carriles"]]
        self.assertEqual(xs, sorted(xs))
        self.assertAlmostEqual(o["x0"], 170)
        self.assertAlmostEqual(o["x1"], 970)
        self.assertAlmostEqual(o["x"], 170 + (1935 - 1900) / 70 * 800)
        ys = [c["y"] for c in r["carriles"]]
        self.assertEqual(ys, sorted(ys))
        self.assertGreater(r["alto"], ys[-1])

    def test_sin_fechas_es_vacio_y_sin_error(self):
        o = self._layout(P={"@X@": {"anio_nac": 0, "anio_defun": 0, "nac": "", "defun": "",
                                     "eventos": []}})
        r = o["r"]
        self.assertTrue(r["vacio"])
        self.assertEqual(r["carriles"], [])
        self.assertEqual(r["sinFecha"], ["@X@"])

    def test_html_con_linea_de_tiempo(self):
        import sitio
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", salida=d / "i.html",
                                datos_json=d / "d.json")
            html = (d / "i.html").read_text(encoding="utf-8")
            for token in ("tl-wrap", "tl-gen", "tl-rama", "tl-evento", "tl-fit", "tiempoMontar",
                          "tl-eje", "tl-barra", "tl-punto", "tl-marca", "d3.axisTop",
                          "d3.zoom", "Lista en texto", "anio_nac"):
                self.assertIn(token, html)
            datos = json.loads((d / "d.json").read_text(encoding="utf-8"))
            self.assertEqual(datos["personas"]["@I2@"]["anio_nac"], 1948)
            self.assertEqual(datos["personas"]["@I4@"]["anio_defun"], 1990)
            sitio.generar_sitio(TOOLS.parent, hoy="2026-12-26", edicion="web",
                                salida=d / "w" / "index.html")
            wh = (d / "w" / "index.html").read_text(encoding="utf-8")
            self.assertIn('src="assets/tiempo.js"', wh)
            self.assertTrue((d / "w" / "assets" / "tiempo.js").exists())


class TestEventos(unittest.TestCase):
    """Eventos no vitales: lectura, puerta (check 2b), ejemplo, sitio e informes."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.fuentes = self.dir / "fuentes.json"
        self.fuentes.write_text(json.dumps({"tipos": ["registro_civil", "entrevista", "arbol_ajeno"],
            "fuentes": {"@S1@": {"tipo": "registro_civil", "titulo": "Partida",
                                 "archivo": "Registro Civil", "cita": "cita textual"}}},
            ensure_ascii=False), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _errores(self, eventos: str) -> list[str]:
        ruta = self.dir / "t.ged"
        ruta.write_text(ged(
            "0 @I1@ INDI\n1 NAME Uno /De Ejemplo/\n1 SEX M\n1 BIRT\n2 DATE 1900\n"
            "1 DEAT\n2 DATE 1970\n" + eventos,
            "0 @S1@ SOUR\n1 TITL Partida\n"), encoding="utf-8")
        return verificar(ruta, self.fuentes)

    def test_lee_eventos_con_fecha_lugar_fuente_y_nota(self):
        from gedcom import cargar
        ruta = self.dir / "e.ged"
        ruta.write_text(ged(
            "0 @I1@ INDI\n1 NAME Uno /De Ejemplo/\n1 SEX M\n1 BIRT\n2 DATE 1900\n1 DEAT\n2 DATE 1970\n"
            "1 OCCU Jornalero\n2 DATE 1930\n1 RESI\n2 DATE 1935\n2 PLAC Vereda Alta, País de Ejemplo\n"
            "2 SOUR @S1@\n2 NOTE residía con su familia\n"
            "1 EVEN\n2 TYPE Censo\n2 DATE 1936\n2 PLAC Vereda Alta, País de Ejemplo\n"
            "1 BAPM\n2 DATE 1901-01-06\n2 SOUR @S1@\n",
            "0 @S1@ SOUR\n1 TITL Partida\n"), encoding="utf-8")
        p = cargar(ruta).personas["@I1@"]
        self.assertEqual([e.tipo for e in p.eventos], ["OCCU", "RESI", "EVEN", "BAPM"])
        self.assertEqual(p.eventos[0].etiqueta, "Oficio: Jornalero")
        self.assertEqual(p.eventos[1].lugar, "Vereda Alta, País de Ejemplo")
        self.assertEqual(p.eventos[1].fuentes, ["@S1@"])
        self.assertEqual(p.eventos[1].nota, "residía con su familia")
        self.assertEqual(p.eventos[2].etiqueta, "Censo")
        self.assertEqual(p.eventos[3].etiqueta, "Bautismo")
        self.assertEqual(p.nacimiento, "1900")

    def test_puerta_rechaza_even_sin_type(self):
        errores = self._errores("1 EVEN\n2 DATE 1936\n")
        self.assertTrue(any("EVEN sin 2 TYPE" in e for e in errores), errores)

    def test_puerta_rechaza_fecha_sin_anio_y_fuente_colgante(self):
        errores = self._errores("1 RESI\n2 DATE 'algún día'\n2 SOUR @S9@\n")
        self.assertTrue(any("fecha sin año" in e for e in errores), errores)
        self.assertTrue(any("no declarada" in e for e in errores), errores)

    def test_puerta_acepta_eventos_validos_y_de_familia(self):
        ruta = self.dir / "ok.ged"
        ruta.write_text(ged(
            "0 @I1@ INDI\n1 NAME Uno /De Ejemplo/\n1 SEX M\n1 BIRT\n2 DATE 1900\n1 DEAT\n2 DATE 1970\n"
            "1 RESI\n2 DATE 1935\n2 PLAC Vereda Alta\n2 SOUR @S1@\n1 FAMS @F1@\n",
            "0 @F1@ FAM\n1 HUSB @I1@\n1 EVEN\n2 TYPE Censo familiar\n2 DATE 1936\n2 PLAC Vereda Alta\n",
            "0 @S1@ SOUR\n1 TITL Partida\n"), encoding="utf-8")
        self.assertEqual(verificar(ruta, self.fuentes), [])

    def test_ejemplo_trae_eventos(self):
        from gedcom import cargar
        arbol = cargar(Path(__file__).resolve().parent.parent / "data" / "arbol.ged")
        i4 = arbol.personas["@I4@"]
        self.assertEqual([e.etiqueta for e in i4.eventos], ["Oficio: Jornalero", "Residencia"])
        self.assertEqual(arbol.familias["@F2@"].eventos[0].etiqueta, "Censo familiar")
        self.assertEqual(arbol.personas["@I11@"].eventos[0].tipo, "BAPM")

    def test_sitio_usa_eventos_en_lugares_y_cronologia(self):
        import sitio
        base = Path(__file__).resolve().parent.parent
        d = sitio.recolectar(base, publico=True)
        pn = next(l for l in d["lugares"] if l["lugar"].startswith("Puerto Nuevo"))
        self.assertEqual(sorted(o["etiqueta"] for o in pn["otros"]), ["Censo", "Censo familiar"])
        self.assertEqual(d["personas"]["@I4@"]["eventos"][0]["etiqueta"], "Oficio: Jornalero")
        html = sitio.generar_sitio(base, hoy="2026-12-26", salida=self.dir / "s.html",
                                   datos_json=self.dir / "s.json")["html"].read_text(encoding="utf-8")
        self.assertIn("Cronología", html)
        self.assertIn("Otros hechos", html)
        self.assertIn("Bautismo", html)

    def test_reporte_incluye_eventos_en_cronologia(self):
        import reporte
        md = reporte.generar_persona(Path(__file__).resolve().parent.parent, "@I4@",
                                     hoy="2026-12-26").markdown()
        self.assertIn("Oficio: Jornalero", md)
        self.assertIn("Residencia — Montemar, País de Ejemplo", md)


class TestSitio(unittest.TestCase):
    """sitio.py: modo público por defecto (sin RESN ni textos), datos embebidos y vistas."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.base = TOOLS.parent

    def tearDown(self):
        self._tmp.cleanup()

    def _datos(self, html: str) -> dict:
        import json as _json
        m = re.search(r"const D = (\{.*?\});\n", html, re.S)
        return _json.loads(m.group(1).replace("<\\/", "</"))

    def _html(self, publico=True, hoy="2026-12-26"):
        import sitio
        res = sitio.generar_sitio(self.base, publico=publico, hoy=hoy,
                                  salida=self.dir / "i.html", datos_json=self.dir / "d.json")
        return res, res["html"].read_text(encoding="utf-8")

    def test_publico_por_defecto_sin_vivos_ni_transcripciones(self):
        res, html = self._html(publico=True)
        self.assertEqual(res["modo"], "publico")
        d = self._datos(html)
        self.assertEqual(d["meta"]["modo"], "publico")
        self.assertEqual(len(d["personas"]), 11)
        self.assertNotIn("@I1@", d["personas"])          # Lucía (RESN)
        self.assertNotIn("@I3@", d["personas"])          # Carmen (RESN)
        for mal in ("Lucía", "Carmen", "Marcos"):
            self.assertNotIn(mal, html)
        self.assertNotIn("catorce de mayo", html)        # texto de la transcripción S1
        self.assertEqual(len(d["fuentes"]), 6)           # S1, S3 y S6 solo las citan privados
        for s in ("@S1@", "@S3@", "@S6@"):
            self.assertNotIn(s, d["fuentes"])
        self.assertIn("edición pública", html)

    def test_privado_incluye_todo_y_textos(self):
        res, html = self._html(publico=False)
        d = self._datos(html)
        self.assertEqual(len(d["personas"]), 14)
        self.assertIn("@I1@", d["personas"])
        self.assertTrue(d["personas"]["@I1@"]["privada"])
        self.assertIn("catorce de mayo", html)          # texto de la transcripción S1
        self.assertIn("modo privado", html)

    def test_vistas_y_teclado(self):
        _, html = self._html()
        for v in ("familia", "arbol", "tiempo", "lugares", "registros", "grupos",
                  "busqueda", "pistas", "preguntas"):
            self.assertIn(v, html)
        for token in ("const RENDER", "keydown", "ArrowRight", "ArrowLeft",
                      "aria-selected", "data-id", "max-width:900px", "max-width:700px"):
            self.assertIn(token, html)
        self.assertNotIn("fetch(", html)
        self.assertNotIn("<script src", html)
        self.assertNotIn('href="http', html)

    def test_datos_clave(self):
        import sitio
        d = sitio.recolectar(self.base, publico=True)
        self.assertTrue(any("Vereda Alta" in l["lugar"] for l in d["lugares"]))
        self.assertIn("@I5@", d["pistas"]["sin_padres"])
        self.assertTrue(any(v["persona"] == "@I6@" for v in d["pistas"]["provisionales"]))
        self.assertEqual([q["id"] for q in d["preguntas"]], ["Q-001", "Q-002", "Q-003"])
        self.assertTrue(d["preguntas"][0]["siguiente"].startswith("pedir imagen"))
        self.assertEqual([c["id"] for c in d["cobertura"]], ["C01", "C02", "C03"])
        self.assertEqual([h["id"] for h in d["homonimos"]], ["H01"])
        self.assertEqual([g["id"] for g in d["grupos"]], ["todos", "robledal"])
        self.assertIn("@I4@", d["grupos"][1]["miembros"])

    def test_edicion_web_artefactos_y_sin_vivos(self):
        import sitio
        d = self.dir / "web"
        res = sitio.generar_sitio(self.base, publico=True, hoy="2026-12-26", edicion="web",
                                  salida=d / "index.html")
        self.assertEqual(res["edicion"], "web")
        para = ["index.html", "datos.json", "assets/sitio.css", "assets/sitio.js",
                "assets/datos.js", "assets/vendor/d3.min.js", "assets/vendor/d3.LICENSE.txt"]
        for nombre in para:
            self.assertTrue((d / nombre).exists(), nombre)
        html = (d / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="assets/sitio.css"', html)
        self.assertIn('src="assets/sitio.js"', html)
        self.assertIn('src="assets/vendor/d3.min.js"', html)
        self.assertIn('src="assets/datos.js"', html)
        self.assertNotIn('href="http', html)
        self.assertNotIn('src="http', html)
        self.assertIn("ISC", (d / "assets/vendor/d3.LICENSE.txt").read_text(encoding="utf-8"))
        self.assertIn("zoom", (d / "assets/vendor/d3.min.js").read_text(encoding="utf-8"))
        datos_js = (d / "assets/datos.js").read_text(encoding="utf-8")
        for mal in ("Lucía", "Carmen", "Marcos"):
            self.assertNotIn(mal, datos_js)
            self.assertNotIn(mal, html)

    def test_routing_paleta_tema_e_impresion(self):
        _, html = self._html()
        for token in ('id="paleta"', 'id="btn-tema"', 'id="btn-buscar"', "palAbrir",
                      "leerHash", "hashchange", "ponerHash", "prefers-color-scheme",
                      "data-tema", "matchMedia"):
            self.assertIn(token, html)
        for token in ("@media print", "prefers-reduced-motion", 'html[data-tema="oscuro"]'):
            self.assertIn(token, html)
        self.assertIn("const D = ", html)

    def test_cli_web(self):
        import sitio
        rc = sitio.main(["--base", str(self.base), "--edicion", "web",
                         "--salida", str(self.dir / "w" / "index.html"), "--fecha", "2026-12-26"])
        self.assertEqual(rc, 0)
        self.assertTrue((self.dir / "w" / "index.html").exists())
        self.assertTrue((self.dir / "w" / "assets" / "sitio.js").exists())

    def test_cli(self):
        import sitio
        rc = sitio.main(["--base", str(self.base), "--salida", str(self.dir / "x.html"),
                         "--datos", str(self.dir / "x.json"), "--fecha", "2026-12-26"])
        self.assertEqual(rc, 0)
        self.assertTrue((self.dir / "x.json").exists())
        self.assertTrue((self.dir / "x.html").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
