# Reglas de evidencia

Lo que distingue a este método de «un árbol más» es que **cada afirmación tiene un nivel
explícito y una fuente comprobable**, y que las propias herramientas lo verifican.

## Los cuatro niveles

Cada vínculo hijo→familia (`1 FAMC @Fx@`) lleva `2 _CONF` y, salvo `REFUTED`, al menos un
`2 SOUR @Sx@`:

```
1 FAMC @F1@
2 _CONF PROVEN
2 SOUR @S1@
```

| Nivel | Cuándo se usa | Qué lo sostiene |
|---|---|---|
| `PROVEN` | el vínculo está probado | registro primario que nombra el vínculo, o informe documentado que lo cita con libro/folio/acta. La puerta exige que la fuente tenga `cita` textual y `archivo` |
| `PROBABLE` | muy probable, falta la cita exacta | compilación o informe sin aparato de citas; entrevista o memoria familiar; literatura genealógica |
| `PROVISIONAL` | es una pista | solo un árbol ajeno, un índice sin imagen, una tradición oral sin fecha |
| `REFUTED` | se investigó y no cuadra | se conserva el enlace y un `2 NOTE` con el motivo y la fuente que lo desmiente |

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

## Homónimos y conflaciones

Dos personas con el mismo nombre y la misma época **no son la misma persona**. Antes de
aceptar un vínculo que viene de un árbol ajeno (o de una compilación):

1. Compara **padres, cónyuge, oficio y lugar** de las dos personas; si algo no encaja, son
   dos.
2. Busca al homónimo en los registros: puede tener su propia partida de bautismo, su
   matrimonio y su entierro, y ser de otra familia.
3. Si el árbol ajeno **mezcla dos personas** en una (conflación), el vínculo se marca
   `REFUTED` con `2 NOTE` explicando la conflación, y se anota en la nota de investigación
   (tabla «nuestro X vs homónimo Y»).
4. No fusiones nunca dos fichas «porque el nombre coincide»; si dudas, quedan dos fichas
   separadas y una pregunta en `investigacion/preguntas.md`.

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
