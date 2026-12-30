# Reglas de evidencia

Lo que distingue a este método de «un árbol más» es que **cada afirmación tiene un nivel
explícito y una fuente comprobable**, y que las propias herramientas lo verifican.

## Los cinco niveles

Cada vínculo hijo→familia (`1 FAMC @Fx@`) lleva `2 _CONF` y, salvo `REFUTED`, al menos un
`2 SOUR @Sx@`; de forma opcional lleva `2 _BASIS` con el origen de la evidencia:

```
1 FAMC @F1@
2 _CONF PROVEN
2 _BASIS original_record
2 SOUR @S1@
```

| Nivel | Cuándo se usa | Qué lo sostiene |
|---|---|---|
| `PROVEN` | el vínculo está probado | registro primario que nombra el vínculo, o informe documentado que lo cita con libro/folio/acta. La puerta exige que la fuente tenga `cita` textual y `archivo` |
| `PROBABLE` | muy probable, falta la cita exacta | compilación o informe sin aparato de citas; entrevista o memoria familiar; literatura genealógica |
| `PROVISIONAL` | es una pista | solo un árbol ajeno, un índice sin imagen, una tradición oral sin fecha |
| `DISPUTED` | hay evidencia documentada **en conflicto**, aún sin dirimir | se conservan las dos versiones: `2 NOTE` con «A dice X · B dice Y» y al menos un `2 SOUR` (dos fuentes si salen de dos documentos). No es `REFUTED`: aquí no hay veredicto todavía |
| `REFUTED` | se investigó y no cuadra | se conserva el enlace y un `2 NOTE` con el motivo y la fuente que lo desmiente |

La puerta rechaza un `DISPUTED` sin `2 NOTE` o con una nota que no describa las dos versiones
(«dos versiones» a secas no vale: hacen falta dos cláusulas, `A dice X · B dice Y`, o las dos
fuentes citadas), un `REFUTED` sin motivo y un vínculo no `REFUTED` sin ninguna fuente. En cobertura, puerta de fase, export e informes, `DISPUTED`
cuenta como **no-`PROVEN`** (ocupa el puesto, no suma como probado).

### `_BASIS`: de dónde sale la evidencia (opcional)

`2 _BASIS` separa **cuánto** confiamos (`_CONF`) de **de dónde** viene. Es opcional: sin
`_BASIS` el comportamiento es exactamente el de siempre (compatible hacia atrás). Valores
cerrados (`verify.py` rechaza cualquier otro):

| `_BASIS` | Qué es | Nivel que suele acompañar |
|---|---|---|
| `original_record` | registro original o acta contemporánea | `PROVEN`, `PROBABLE` |
| `parish_transcription` | transcripción publicada de un registro parroquial | `PROVEN`, `PROBABLE` |
| `secondary_compilation` | compilación, índice o informe secundario (p. ej. costados) | `PROBABLE`, `PROVISIONAL` |
| `indirect_records` | registros indirectos que convergen (censos, padrones, prensa) | `PROBABLE` |
| `family_memory` | memoria familiar, entrevista sin documento, árbol familiar importado | `PROBABLE`, `PROVISIONAL` |
| `obituary` | esquela o nota necrológica | `PROBABLE` |
| `dna` | prueba de ADN | `PROBABLE` |
| `estimated` | fecha o vínculo estimado por cálculo | `PROVISIONAL` |
| `provisional_reading` | lectura dudosa de un manuscrito (`[?]`) | `PROVISIONAL` |

- Sirve para frases como «`PROBABLE` porque es memoria familiar» =
  `2 _CONF PROBABLE` + `2 _BASIS family_memory`, sin inventar niveles nuevos.
- `_BASIS` **no rebaja ni sube** nada por sí solo: las exigencias de la puerta para `PROVEN`
  (fuente con `cita` y `archivo`, nunca `arbol_ajeno`) siguen intactas. La coherencia entre
  `_CONF` y `_BASIS` (p. ej. un `PROVEN` con `family_memory`) es criterio humano, no algo
  que la puerta corrija sola.
- Uno de los importadores de GEDCOM ajeno (`tools/importar_gedcom.py`, v0.5.0) emitirá
  `_BASIS family_memory` en lo importado (ver `investigacion/notas-importacion.md`).

### Independencia de las fuentes

Una evidencia no vale más por repetirla en dos sitios que dicen lo mismo a partir del mismo
papel:

- **Un índice y la imagen del mismo registro cuentan una vez**: son la misma fuente; la
  imagen (o la partida) es la que sostiene, el índice solo localiza.
- **Dos transcripciones, dos copias o dos fichas del mismo acta tampoco son dos fuentes.**
- **Un árbol ajeno que copia a otro no añade independencia**: se cuenta una vez.
- Sí se refuerzan dos registros **distintos** que dicen lo mismo (p. ej. bautismo y
  matrimonio que coinciden en los padres), o un registro y una entrevista independiente.

### Qué cuenta como registro primario

- Partida o acta **de nacimiento, bautismo, matrimonio, defunción** (civil o parroquial).
- **Testamento**, escritura de dote, capitulaciones, expedientes de hidalguía, protocolos
  notariales, expedientes militares o de migración, ejecutorias.
- **Informe o compilación documentada**: vale si cita el registro (libro, folio, acta) y se
  transcribe la cita; si no lo cita, es `PROBABLE` como máximo.

### Qué NUNCA sostiene un PROVEN

- **Árboles ajenos** (plataformas de genealogía, árboles familiares publicados, GEDCOMs
  descargados): son pistas. Si un vínculo solo descansa en ellos → `PROVISIONAL`.
- **Índices y bases de datos de solo resultados**: localizar la partida (libro X, folio Y,
  nº Z) es una cita, no la prueba; el vínculo queda `PROBABLE` («partida localizada; imagen
  pendiente») hasta abrir la imagen.
- **Literatura y compilaciones genealógicas** (repertorios nobiliarios, historias locales,
  genealogías impresas): `PROBABLE`.
- **Directorios y guías** («los registros de tal país están en tal archivo»): nunca son
  prueba; se cita el registro o su índice.
- **Memorias y entrevistas**: fiables para lo que solo la familia sabe (fechas y lugares
  exactos de defunción, direcciones, anécdotas); aproximadas para fechas de la línea
  principal. Se cargan como `PROBABLE` y el registro manda en cuanto cubra la fecha.
- **Compilaciones familiares** (revistas de una familia, libros de un apellido, «costados»
  encargados por un pariente): `PROBABLE` como máximo; se registran con tipo
  `compilacion_familiar` y, si no citan el registro, no sostienen `PROVEN`.

*(Idea de la regla de independencia adoptada de `IsaacGemal/family-history-starter`; ver
«Ideas adoptadas» en la wiki.)*

### Importar un GEDCOM ajeno

*(Decidido tras revisar `import-gedcom` de `grod220/genealogy-harness` (MIT), issue #5; detalle
en `investigacion/notas-importacion.md`.)*

- **Un archivo = una fuente `arbol_ajeno`**: cada GEDCOM importado recibe su `@S<n>@` con
  título «GEDCOM importado: `<archivo>`», nombre original, **SHA-256**, tamaño y fecha; la
  nota lleva autor/fecha del `HEAD` y los títulos de los `SOUR` internos como procedencia.
  Esos `0 @Sx@ SOUR` internos **no** se copian a `fuentes.json`: no son citas verificables
  (si uno resulta ser un registro real, se cataloga aparte al abrirlo). El original va a
  `acopio/` con nombre normalizado (regla 13), sin versionar.
- **Todo `1 FAMC` importado entra `PROVISIONAL`**: `2 _CONF PROVISIONAL`, `2 SOUR @S<n>@`
  y `2 NOTE Importado de GEDCOM: <archivo> (pista, no prueba)`. **La ingesta nunca emite
  `PROVEN` ni `PROBABLE`**; no se mira el `QUAY`/`_CONF`/`REFUTED` del archivo de origen:
  lo que allí era «verificado» o «refutado» aquí es una pista sin graduar.
- **Sin fusión automática**: no se pisa un `FAMC` existente ni se fusionan fichas por
  nombre. Lo nuevo entra con IDs nuevos; los candidatos a fusión se listan en el informe
  y en `investigacion/preguntas.md` (y, si se descartan, en `data/homonimos.json`).
- **Conflictos = pista**: si el archivo contradice algo existente, manda el existente y se
  anota «A dice X · B dice Y» para revisión humana. `REFUTED` solo tras investigación y
  con `2 NOTE` de motivo. Dos GEDCOM ajenos que copian la misma plataforma cuentan como
  **una** fuente (independencia).
- **Eventos**: se importan `DATE`/`PLAC`/`EVEN` de la persona con `2 SOUR @S<n>@` y nota de
  pista; **un evento no crea ni sube un `FAMC`**. `PEDI` adoptivo/foster/legal se importa
  como `PROVISIONAL` con esa nota; no se convierte en biológico ni se toma como prueba.
- **Privacidad fail-closed**: se ignora el `RESN` del archivo y se aplica la regla 10 de
  `AGENTS.md` (sin defunción y no situable a más de 110 años, o con descendiente datado
  menos 12 años por generación → `1 RESN privacy`; sin datos, privada).
- Si se aprueba `_BASIS` (#4), lo importado llevará `_BASIS family_memory` sin cambiar su
  `_CONF PROVISIONAL`.

### Eventos y lugares (`RESI`, `OCCU`, `BAPM`, `EVEN`, …)

Además de nacimiento (`BIRT`), defunción (`DEAT`) y matrimonio (`MARR`), el árbol admite
**hechos no vitales** en personas y familias:

```gedcom
1 OCCU Jornalero
2 DATE 1940
2 SOUR @S7@
1 RESI
2 DATE 1950
2 PLAC Montemar, País de Ejemplo
2 SOUR @S7@
1 EVEN
2 TYPE Censo familiar
2 DATE 1950
2 PLAC Puerto Nuevo, País de Ejemplo
2 SOUR @S7@
1 BAPM
2 DATE 1905-04-09
2 PLAC Vereda Alta, Concejo de Montemar, País de Ejemplo
2 SOUR @S9@
```

- **Etiquetas leídas**: `BAPM`/`CHR` (bautismo), `RESI` (residencia), `OCCU` (oficio),
  `EMIG`, `IMMI`, `NATU` (naturalización), `CONF` (confirmación), `WILL`/`PROB`
  (testamento / tramitación), `BURI`/`CREM` (sepultura / cremación), `ADOP`, `GRAD`,
  `RETI` y la genérica `EVEN` con **`2 TYPE <texto>` obligatorio** (p. ej. `Censo`,
  `Censo familiar`, `Viaje`).
- Cada evento puede llevar `DATE`, `PLAC`, `SOUR` (una o varias) y `NOTE`.
- **La puerta lo exige**: `EVEN` sin `TYPE`, un evento con `DATE` sin año reconocible o un
  `2 SOUR` que no esté declarado en `fuentes.json` son errores (`verify.py`, check 2b).
- **Un evento documenta un hecho, no un parentesco**: el `2 SOUR` de un `BAPM` no convierte
  un `FAMC` en `PROVEN`; la confianza del vínculo se gradúa por la regla general (`2 SOUR`
  del `FAMC` + tipo de fuente + cita).
- En el sitio de consulta estos eventos salen en la **Cronología** de la ficha, en
  **Tiempo** (todos los hechos con año) y en **Lugares** (columna «Otros hechos»); los
  informes los incluyen en la cronología del dossier.
- En el árbol de trabajo: poblar `PLAC` y eventos **solo con fuente y tras la puerta**; no
  rellenar lugares «de memoria».

## Homónimos y conflaciones

Dos personas con el mismo nombre y la misma época **no son la misma persona**. Antes de
aceptar un vínculo que viene de un árbol ajeno (o de una compilación):

1. Compara **padres, cónyuge, oficio y lugar** de las dos personas; si algo no encaja, son
   dos.
2. Busca al homónimo en los registros: puede tener su propia partida de bautismo, su
   matrimonio y su entierro, y ser de otra familia.
3. Si el árbol ajeno **mezcla dos personas** en una (conflación), el vínculo se marca
   `REFUTED` con `2 NOTE` explicando la conflación, se anota en la nota de investigación
   (tabla «nuestro X vs homónimo Y») y se añade la entrada en `data/homonimos.json`.
4. No fusiones nunca dos fichas «porque el nombre coincide»; si dudas, quedan dos fichas
   separadas y una pregunta en `investigacion/preguntas.md`.

### Ledger `data/homonimos.json`

Forma legible por máquina de la tabla «nuestro X vs homónimo Y»: evita que un agente vuelva
a «descubrir» el mismo homónimo y lo fusione por error, y la vista de Preguntas del sitio
(v0.4.0) puede mostrar los descartes. Lo valida `tools/verify.py` (check 7) cuando el
archivo está junto al GEDCOM, y a mano con `python tools/homonimos.py`:

```json
{
  "version": 1,
  "actualizado": "2026-12-01",
  "homonimos": [
    {
      "id": "H01",
      "nombre": "Amalia Robledal Marín",
      "nuestro_id": "@I11@",
      "homonimo": {
        "id_externo": "árbol público «Familias de Vereda Alta» (@S8@)",
        "fechas": "1905-04-02 – 1978-10-12",
        "padres": "Evaristo Robledal Ansó y Paula Lozano Tejera (según el árbol ajeno)",
        "cónyuge": "no consta",
        "lugar": "Vereda Alta"
      },
      "evidencia_que_desempata": "El libro de bautismos (@S9@) la registra como hija de Celestino Robledal y de Ángela Marín…",
      "decision": "descartado",
      "fecha": "2026-12-01"
    }
  ]
}
```

| Campo | Regla |
|---|---|
| `id` | único, `H01`, `H02`… (dos o más cifras) |
| `nombre` | el nombre en disputa, no vacío |
| `nuestro_id` | **debe existir** en el GEDCOM (`@I11@` o `I11`; se normaliza con `@`) |
| `homonimo` | objeto con al menos uno de `id_externo`, `fechas`, `padres`, `cónyuge`, `lugar` |
| `evidencia_que_desempata` | no vacío: el documento (o la comparación) que decide |
| `decision` | `descartado` (no es la misma persona) o `sin_confirmar` (aún no se sabe) |
| `fecha` | ISO `AAAA-MM-DD` de la decisión |

El ejemplo trae un caso ficticio (Amalia Robledal Marín, `@I11@`, `@F4@` en `REFUTED` por
conflación del árbol `@S8@` frente al bautismo `@S9@`). El archivo es material de trabajo:
no se publica; `exportar_publico.py` no lo copia a `export/`.

## Nada se borra

Un vínculo que resulta falso no se elimina: pasa a `REFUTED` con `2 NOTE` explicando qué
lo desmiente. Así se conserva la memoria de la pista y nadie repite la búsqueda. La puerta
de integridad rechaza un `REFUTED` sin motivo.

```
1 FAMC @F4@
2 _CONF REFUTED
2 SOUR @S8@
2 SOUR @S9@
2 NOTE El árbol público (S8) la da por hija de Evaristo y Paula; el libro de bautismos
2 NOTE (S9) la registra como hija de Celestino Robledal y Ángela Marín.
```

*(en una sola línea `2 NOTE`: el formato GEDCOM admite una nota por línea; si necesitas
más texto, usa `1 NOTE` en la persona)*

## Cuando dos fuentes se contradicen

1. **Manda el registro**, no la memoria ni el árbol.
2. **Se escribe el conflicto**: tabla en la nota de investigación (`A dice X · B dice Y ·
   prevalece A porque …`).
3. **Nunca se promedia ni se oculta**: no se cambia una fecha documentada por la de una
   entrevista ni se «redondea» para que cuadre.
4. **Nunca se concluye ausencia sin control**: antes de escribir «no existe registro de…»,
   corre una búsqueda que sabes que debe dar resultado; si esa falla, falla tu búsqueda.

## Fusión y promoción de vínculos

- Un vínculo sube de nivel cuando se **abre la imagen** del registro y se transcribe la
  cita en `fuentes.json` (`cita`) y, si aplica, en `data/transcripciones/S<n>.md`.
- Un mismo registro puede probar varios vínculos (una partida de nacimiento con abuelos
  citados da pistas para la generación anterior, pero cada vínculo se confirma con **su**
  registro).
- Al corregir un vínculo, actualiza `CHANGELOG.md` y deja la pista en
  `investigacion/bitacora.md`.

## Taxonomía de tipos de fuente

`data/fuentes.json` declara una lista cerrada (`tipos`); el campo `tipo` de cada fuente debe
pertenecer a ella. Valor de partida (amplíala en tu copia y añádela a `tipos`):

`registro_civil`, `registro_parroquial`, `testamento`, `archivo_personal`, `entrevista`,
`informe_genealogico`, `compilacion_familiar`, `libro`, `prensa`, `arbol_ajeno`.

Solo `arbol_ajeno` está excluido por código de sostener un `PROVEN`. El resto es juicio
humano: la taxonomía evita trampas, no sustituye al criterio.

*(La separación `_CONF`/`_BASIS` está inspirada en el «Epistemic Schema v2» de
`grod220/genealogy-harness` (MIT), revisado en la issue #5; ver `investigacion/notas-importacion.md`.)*

## Ficha de fuente (`data/fuentes.json`)

```json
"@S4@": {
  "tipo": "registro_parroquial",
  "titulo": "Bautismo de Tomás Robledal Lozano (1918)",
  "archivo": "Parroquia de Santa Eulalia, libro de bautismos n.º 11, folio 63",
  "paginas": "",
  "url": "",
  "imagen": "",
  "consultado": "2026-11-20",
  "cita": "Tomás, hijo de Evaristo Robledal y de Paula Lozano, bautizado el 18-06-1918.",
  "nota": "Lectura de la imagen del folio.",
  "transcripcion": "data/transcripciones/S4.md"
}
```

- `cita`: el texto literal del registro (lo que se copia de la imagen), no un resumen.
- `archivo`: dónde está el original (archivo, libro, folio, acta).
- `imagen`: ruta local solo si la imagen está versionada; si no, déjalo vacío.
- `consultado`: fecha ISO de la consulta.
- Una fuente nueva = una ficha nueva; los IDs (`@S1@`, `@S2@`…) no se renumeran nunca.
