# Nota de importación — `import-gedcom` de `genealogy-harness`

**Issue #5 · revisión hecha el 2026-12-27**
Repositorio revisado: [`grod220/genealogy-harness`](https://github.com/grod220/genealogy-harness)
(MIT, 42 estrellas), rama `main` en el commit `a1542f541fa37f64d3a962ddd01de3df43daa1e3`
(2026-12-27). Archivos leídos: `src/genealogy_harness/gedcom_import.py` (444 líneas),
`src/genealogy_harness/engine/epistemic.py` (452), `src/genealogy_harness/engine/export_gedcom.py`
(1010), `README.md` y `docs/agent-playbook.md`. Se copió **la idea**, no el código (MIT, se cita).

## Qué hace su `import-gedcom`

| Pregunta | Lo que hace (referencia) |
|---|---|
| **Cómo gradúa personas y aristas** | Todo entra con `status: "likely"` y `basis: "family_memory"`: cada evento (`BIRT/CHR/BAPM/DEAT/BURI/MARR/RESI/OCCU`, `gedcom_import.py` 181–189), cada pareja `spouse` (327–334) y cada arista `parent` (353–364), con la nota «Imported from GEDCOM; verify against primary civil/parish records». **No infiere** nada del contenido ni de `SOUR`/`QUAY`/`_CONF`. Las personas no llevan nivel de confianza. `PEDI` se traduce a `parent_kind` (`biological/adoptive/foster/legal`, 20–28); aristas y parejas duplicadas se deduplican por extremos. Un `2 SOUR @Sx@` de evento solo cambia el `source` del evento, no su `status`/`basis`. |
| **Fuentes que no son registros** | No las distingue. El propio archivo es una fuente de intake `S001` de tipo `"family recollection"` (421–431). Cada `0 @Sx@ SOUR` embebido se importa como fuente extra de tipo `"secondary reference"` (264–277), mapeando `TITLE/AUTH/PUBL/NOTE` a `title/repository/publisher/review`. **No conserva la clase de fuente**: un registro civil y un árbol público acaban con el mismo tipo, y no hay cita textual ni archivo/folio (`cita`/`archivo`) que los separe. Las personas y eventos apuntan a esos IDs; eventos sin fecha, lugar ni nota se descartan (298). |
| **Vivos y redacción** | Al importar: `_infer_living` (81–96) marca no-vivo si hay `death`/`burial`, no-vivo si el nacimiento/bautismo es ≤ año actual − 110, vivo si es ≥ año actual − 100, y si no, **no** asigna `living`. **No lee `1 RESN`** y no usa descendientes. La privacidad es un **flag de exportación** (`--no-living`): `1 NAME Living`, sin eventos, notas ni `REFN` del vivo; suprime `MARR` y notas de familia si un cónyuge está vivo; omite fuentes usadas solo por vivos; limpia nombres de vivos de títulos/notas («Living», o «[Redacted private family note]» en recuerdos orales); personas sin fechas se presumen vivas si no tienen un descendiente no vivo (`is_living_person`, 78–119; `_has_historical_descendant`, 588–599). |
| **`REFUTED` y discrepancias** | **No existen en la importación**: no se leen `REFUTED`, `_CONF` ni `QUAY`; un vínculo refutado en el árbol de origen entra igual que cualquier otro. El esquema v2 sí tiene `disputed` (`epistemic.py`: `VALID_STATUSES`, mapa de `probable` con palabras de conflicto → `disputed`, 136–138 y 361–363) y el export separa las aristas `disputed`/`candidate` en familias aparte (430–433), pero la detección es de otras herramientas, no del ingestor. |

## Qué adoptamos y qué no

- **Adoptamos (idea):** el **intake explícito** —un archivo importado = una fuente propia y una nota—,
  la regla de **no inflar** (lo importado nunca sale como verificado), no deducir confianza del
  contenido del archivo, y una redacción de vivos más estricta cuanta menos información hay.
- **No adoptamos:** un único `likely` genérico (nosotros `PROVISIONAL` y `arbol_ajeno`),
  aplanar todas las fuentes a `secondary reference` (perdemos la taxonomía cerrada de
  `fuentes.json`), ignorar `1 RESN`, presumir vivos solo sin fechas y sin descendientes
  (nuestra regla fail-closed es más estricta), y posponer la privacidad a la exportación
  (nosotros marcamos `1 RESN privacy` en el árbol). Su export tampoco escribe `_CONF`/`_BASIS`:
  el GEDCOM no es la fuente de verdad; en este proyecto sí.
- **Enlaza con #4:** su `basis` (`family_memory`, `secondary_compilation`, `indirect_records`…)
  informa el conjunto de `_BASIS` propuesto; si se aprueba, lo importado llevará
  `_BASIS family_memory` sin cambiar su `_CONF PROVISIONAL`.

## Decisiones para nuestro importador (`tools/importar_gedcom.py`, v0.5.0)

1. **Una fuente `arbol_ajeno` por archivo** (`@S<n>@` nueva): `titulo` «GEDCOM importado:
   `<archivo>`», `archivo` con nombre original, **SHA-256**, tamaño y fecha de importación;
   `nota` con autor/fecha del `HEAD` y la lista de títulos de los `SOUR` internos como
   procedencia. El archivo original va a `acopio/` con nombre normalizado (regla 13), sin
   versionar. Los `0 @Sx@ SOUR` internos **no** se copian a `fuentes.json`: no son citas
   verificables; si alguno resulta ser un registro real, se cataloga aparte al abrirlo.
2. **Todo `1 FAMC` importado → `2 _CONF PROVISIONAL`**, `2 SOUR @S<n>@` (la fuente
   `arbol_ajeno` del archivo) y `2 NOTE Importado de GEDCOM: <archivo> (pista, no prueba)`.
   Nunca `PROVEN` ni `PROBABLE`. El importador **no puede emitir `PROVEN`** (prueba que lo fija).
3. **Sin fusión automática.** No se pisa un `FAMC` existente ni se fusionan fichas por nombre:
   lo nuevo entra con IDs nuevos (`@I9xx@`) y los candidatos a fusionar se listan en el
   informe y en `investigacion/preguntas.md`; si un homónimo se descarta, se anota en
   `data/homonimos.json`.
4. **Conflictos = pista.** Si el archivo contradice un vínculo existente, manda el existente;
   se anota «A dice X · B dice Y» en el informe/preguntas. `REFUTED` solo tras investigación
   humana y con `2 NOTE` de motivo. Dos GEDCOM ajenos que copian la misma plataforma cuentan
   como **una** fuente (regla de independencia).
5. **Eventos** (`DATE`/`PLAC` de `BIRT/CHR/BAPM/DEAT/BURI/RESI/OCCU/EVEN`…) se importan con
   `2 SOUR @S<n>@` y nota de pista; **un evento no crea ni sube un `FAMC`** (regla 14 de
   `REGLAS-EVIDENCIA.md`). `PEDI adoptive/foster/legal` se importa como `PROVISIONAL` con esa
   nota; no se convierte en biológico ni se toma como prueba.
6. **Privacidad fail-closed:** se ignora el `RESN` del archivo y se aplica nuestra regla (sin
   defunción y no situable a más de 110 años, o descendiente con fecha − 12 años por
   generación → `1 RESN privacy`; sin datos, privada). El informe cuenta cuántos privados
   salen.
7. **Idempotencia y trazabilidad:** reimportar el mismo SHA no duplica fuente ni vínculos
   (se niega sin `--forzar`); el informe de importación da personas, familias, vínculos
   `PROVISIONAL`, eventos, privados, candidatos a fusión y conflictos.

## Referencias

- `gedcom_import.py`: intake `likely`/`family_memory` (181–189, 327–364), fuentes `secondary
  reference` (264–277), `_infer_living` (81–96), informe (436–444).
- `epistemic.py`: `VALID_STATUSES`/`VALID_BASES` (22–44), conflicto→`disputed` (136–138, 361–363).
- `export_gedcom.py`: `--no-living` y limpieza de nombres (78–128, 581–647, 773–800), aristas
  `disputed`/`candidate` en familias aparte (430–433).
- Nuestra puerta y reglas: `docs/REGLAS-EVIDENCIA.md` («Importar un GEDCOM ajeno»), `AGENTS.md`
  reglas 1–4 y 10, `tools/verify.py`; issues abiertas #4 y las de v0.5.0.
