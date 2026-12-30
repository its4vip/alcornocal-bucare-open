# Proyecto Alcornocal Bucare

*Read this in [English](README.en.md).*

Método **abierto y replicable** para investigar la historia de una familia como si fuera
un proyecto de software: **GEDCOM 7 como única fuente de verdad**, control de versiones con
Git, **evidencia graduada en cada vínculo** y una puerta de integridad automática que
impide que una pista disfrazada de prueba entre en el árbol.

**Versión actual: [v0.7.0](CHANGELOG.md) — 2026-12-27** (y cambios `[Unreleased]` en curso).

No es un árbol familiar: la familia **Robledal–Ibarra** de este repositorio es **ficticia**.
Es la plantilla y el banco de pruebas para que tú montes el tuyo sin publicar datos reales.

## La idea en una regla

Ningún vínculo padre-hijo existe sin dos cosas: un **nivel de confianza** y una **fuente**.

```
1 FAMC @F2@
2 _CONF PROVEN
2 SOUR @S2@
```

| Nivel | Significado | Qué lo sostiene |
|---|---|---|
| `PROVEN` | probado | registro primario (civil, parroquial, testamento, expediente) o informe documentado que lo cita con libro/folio |
| `PROBABLE` | muy probable | compilación o informe genealógico sin cita de registro; entrevista en fechas exactas |
| `PROVISIONAL` | pista | solo un árbol ajeno, un índice, una tradición oral sin fecha |
| `REFUTED` | refutado | se conserva el enlace y se anota el motivo (`2 NOTE`) |

Esto no existe en el estándar GEDCOM: las etiquetas `_CONF` y `2 SOUR` bajo `FAMC` son la
extensión que aporta este método, y `tools/verify.py` es quien la hace cumplir.

## Estructura

```
AGENTS.md                  reglas obligatorias para los agentes que trabajen en el repo
01-PLAN-DESARROLLO.md      fases, principios, modelo de datos, riesgos
02-ENTREVISTA-Y-ACOPIO.md  cómo convertir papel, fotos y voz en un GEDCOM
docs/
  REGLAS-EVIDENCIA.md      qué sostiene cada nivel, cómo citar, conflictos entre fuentes
  FLUJO-DE-TRABAJO.md      ramas por pregunta, sesión con reloj, bitácora, worktrees, agentes
  DISENO-SITIO.md          diseño del sitio gráfico (v0.7.0): D3, Mermaid, Cloudflare Pages, referencias
  RECURSOS.md              hardware, software y fuentes de donde salen los registros
  REPLICAR.md              lista de pasos para adoptar el método con tu propia familia
data/
  arbol.ged                árbol de EJEMPLO (GEDCOM 7, UTF-8) — generado por un script
  fuentes.json             taxonomía de tipos de fuente + catálogo con citas textuales
  grupos.json  raiz.txt    grupos curados y persona raíz
  transcripciones/S1.md    ejemplo de transcripción por anexo
tools/
  gedcom.py                lector GEDCOM mínimo (solo biblioteca estándar)
  verify.py                puerta de integridad (incluye privacidad y citas)
  cobertura.py             tabla posibles / encontrados / con registro por generación
  cobertura_negativa.py    valida y resume data/cobertura_busquedas.json (búsquedas vacías)
  homonimos.py             valida data/homonimos.json (ledger de homónimos y conflaciones)
  exportar_publico.py      versión pública: sin vivos (RESN), sin notas privadas → export/
  exportar_gedcom.py       copia GEDCOM del componente familiar de la raíz (con privados) → export/raiz/
  puerta_fase.py           puerta de fase: ¿hay base mínima para la siguiente fase?
  reporte.py               informes legibles: estado, fuentes, persona y rama → informes/
  transcribir_anexos.py    PDF de un anexo → data/transcripciones/S<n>.md (capa de texto; OCR opcional)
  render_visor.py          visor autónomo imagen + transcripción → sitio/visor.html
  sitio.py                 sitio de consulta estático (público por defecto) → sitio/index.html o sitio/web/
  sitio_assets/            CSS, JS (grafo SVG incluido) y vendor (D3, ISC) del sitio de consulta
  canario.py               canario de fuga: secretos ficticios que no deben salir a export/
  pii_check.py             PII y secretos en el árbol y la historia de Git (--history)
  semilla_ejemplo.py       genera el árbol de ejemplo (= el diff y la procedencia)
  test_tools.py            207 pruebas de las herramientas
investigacion/             preguntas.md (cola), bitacora.md (diario), directorios.md (guías)
acopio/                    originales: no versionado
export/                    versión pública generada: no versionado
informes/                  informes generados (estado, fuentes): no versionado
```

## Arranque en 5 minutos

Requisito único: **Python 3.11 o superior** (sin dependencias; biblioteca estándar) y Git.

```bash
git clone <url de tu copia>
cd alcornocal-bucare-open
python tools/verify.py data/arbol.ged     # ✓ arbol.ged: sin problemas
python tools/canario.py                   # canario de fuga: ningún secreto ficticio sale
python tools/cobertura.py                 # tabla de generaciones del ejemplo
python tools/test_tools.py                # 207 pruebas, OK
python tools/pii_check.py --history       # PII y secretos: árbol e historia de Git
python tools/homonimos.py                 # valida data/homonimos.json (homónimos)
python tools/sitio.py                     # sitio de consulta (público, sin vivos) → sitio/index.html (un archivo)
python tools/sitio.py --privado           # ... modo local: con RESN, privadas marcadas y transcripciones
python tools/sitio.py --edicion web       # ... edición para hospedar: sitio/web/ + assets (CSS, JS, D3)
python tools/render_visor.py              # visor de anexos (ejemplo S1) → sitio/visor.html
python tools/transcribir_anexos.py --fuente S2 --pdf acopio/anexo.pdf   # transcripción de un PDF
python tools/semilla_ejemplo.py           # regenera el árbol de ejemplo desde el script
python tools/exportar_publico.py          # versión pública sin vivos → export/
python tools/exportar_gedcom.py            # GEDCOM del árbol de la persona raíz (raíz de data/raiz.txt)
python tools/puerta_fase.py --todas       # puerta de fase (ver docs/FLUJO-DE-TRABAJO.md)
python tools/cobertura_negativa.py        # valida la cobertura negativa
python tools/reporte.py estado --formato todos   # informes legibles → informes/
python tools/reporte.py fuentes --formato todos
python tools/reporte.py persona @I4@ --formato todos  # dossier de una persona
python tools/reporte.py rama --hasta 3 --formato todos  # informe de línea directa
python tools/reporte.py rama --pdf            # ... y además PDF (si hay Edge/Chrome)
```

El árbol de ejemplo trae los cinco niveles (`PROVEN`, `PROBABLE`, `PROVISIONAL`, `DISPUTED` y `REFUTED`) y un `2 _BASIS` de muestra para verlos en acción:

| Persona | Vínculo | Nivel | Fuente |
|---|---|---|---|
| Lucía Robledal Ibarra | hija de Andrés y Carmen | `PROVEN` | partida de nacimiento S1 |
| Andrés Robledal Vela | hijo de Tomás y Matilde | `PROVEN` | partida de nacimiento S2 |
| Tomás Robledal Lozano | hijo de Evaristo y Paula | `PROVEN` | bautismo S4 |
| Julián Ibarra Nadal | hijo de Rufino y Dolores | `PROVISIONAL` · `_BASIS family_memory` | árbol público S8, sin registro |
| Manuela Robledal Lozano | hija de Tomás y Matilde | `DISPUTED` | S7 dice una cosa y el árbol público S8 otra; falta su bautismo |
| Amalia Robledal Marín | atribuida a Evaristo y Paula | `REFUTED` | la desmiente el bautismo S9; se conserva con motivo |

## Por dónde seguir

- Si quieres **aplicarlo a tu familia**: [`docs/REPLICAR.md`](docs/REPLICAR.md).
- Si quieres **entender las reglas**: [`docs/REGLAS-EVIDENCIA.md`](docs/REGLAS-EVIDENCIA.md).
- Si vas a **compartir o publicar**: [`docs/PRIVACIDAD.md`](docs/PRIVACIDAD.md).
- Si quieres **trabajar con agentes**: [`AGENTS.md`](AGENTS.md) y
  [`docs/FLUJO-DE-TRABAJO.md`](docs/FLUJO-DE-TRABAJO.md).
- Si buscas **por dónde empezar a buscar**: [`docs/RECURSOS.md`](docs/RECURSOS.md).
- Si vas a **contribuir**: [`CONTRIBUTING.md`](CONTRIBUTING.md).
- Si quieres ver **qué viene después**: [Wiki — Roadmap](https://github.com/its4vip/alcornocal-bucare-open/wiki/Roadmap) y [Versionado y releases](https://github.com/its4vip/alcornocal-bucare-open/wiki/Versionado-y-releases).
- Si dudas **si ya puedes pasar a la siguiente fase**: `python tools/puerta_fase.py --todas` (umbrales en [`docs/FLUJO-DE-TRABAJO.md`](docs/FLUJO-DE-TRABAJO.md#puerta-de-fase)).

## Privacidad y derechos

- Los vivos llevan `1 RESN privacy` en el GEDCOM y la puerta lo exige a quien no tiene fecha
  de defunción y no se puede situar hace más de 110 años (su fecha o la de un descendiente
  −12 años por generación; **sin datos se presume viva**, fail-closed); `python tools/exportar_publico.py` genera la copia pública sin ellos, y `python tools/canario.py` comprueba con secretos ficticios que de verdad no sale ninguno
  (ver [`docs/PRIVACIDAD.md`](docs/PRIVACIDAD.md)). Los originales viven en `acopio/`,
  fuera de Git.
- **Raíz `RESN` (como la del ejemplo):** si `data/raiz.txt` apunta a una persona
  marcada `RESN privacy`, el sitio público queda **sin foco** (`meta.raiz` vacío: el árbol y
  las vistas se navegan por las demás personas, pero no se resalta ni se abre por defecto la
  raíz) y `python tools/reporte.py rama --publico` sale con código **2** (no genera informe
  público de la línea directa). Es la opción segura: la raíz no se filtra. Para verla en
  local usa los informes sin `--publico`; para desbloquearlo en público, cambia la raíz en
  la semilla a una persona pública (nunca quites el `RESN` de una persona viva).
- Un documento con copyright ajeno no entra en el repositorio: se cita su referencia.
- La familia de ejemplo es inventada. Cualquier parecido con personas reales es casualidad.

## Contribuidores

- **Mantenedor**: Neil Acquatella ([@its4vip](https://github.com/its4vip)) — creador del
  método y de las herramientas.
- ¿Quieres aparecer aquí? Mira [`CONTRIBUTING.md`](CONTRIBUTING.md): correcciones a las
  reglas, pruebas nuevas para la puerta de integridad, traducciones o herramientas
  opcionales son bienvenidas.

## Licencia

Código (`tools/`) bajo MIT; documentación y método bajo CC BY 4.0. Detalle en
[`NOTICE`](NOTICE).
