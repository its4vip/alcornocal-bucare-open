# Changelog

Formato: una línea por cambio relevante, la más reciente arriba. Referencia la pregunta o
la fuente cuando aplique. Versionado semántico (`vMAYOR.MENOR.PARCHE`): la versión de cada
entrada coincide con la etiqueta (`git tag`) y con la *release* de GitHub.

## [Unreleased]

- **H-16 (auditoría) — un solo corte GEDCOM y un solo recorrido de generaciones**:
  `gedcom.partir_registros()` / `gedcom.xid_registro()` son el único corte de registros;
  `exportar_publico.py` y `exportar_gedcom.py` los importan (sin copias). `gedcom.recorrer_antepasados()`
  es el único recorrido de ascendientes; cobertura, `puerta_fase.generaciones()` y
  `reporte._detalle()` lo usan. Regla escrita en `gedcom.PRIORIDAD_CONF`: si una persona entra
  por dos caminos, cuenta la confianza más alta (PROVEN > PROBABLE > PROVISIONAL > DISPUTED)
  en las tres herramientas. 2 pruebas (`TestNucleoAncestros` → 207). El troceo de `test_tools.py`
  por herramienta queda como seguimiento (no en este cambio, para no tocar el runner de CI).
- **H-15 (auditoría) — documentada la raíz `RESN` del ejemplo**: `README.md` (y
  `README.en.md`) y `docs/PRIVACIDAD.md` explican que una raíz `RESN` deja el sitio público
  sin foco (`meta.raiz` vacío) y hace que `rama --publico` salga 2 (opción segura); no se
  cambia la raíz ni se quita el `RESN`. El ejemplo público sigue sin ids ni nombres `RESN`
  y la prueba de `rama --publico` (salida 2) sigue en verde.
- **H-14 (auditoría) — pruebas de rama y de PDF separadas**: `test_rama_cli_y_pdf` se
  parte en `test_rama_cli_informe_y_publico_sin_navegador` (md/html y salida 2 de `--publico`,
  sin lanzar Chrome) y `test_rama_cli_pdf_cuando_hay_navegador` (se salta si no hay Edge/Chrome;
  si lo hay, falla cuando el PDF no aparece o está vacío). `--pdf` sigue siendo opcional y no
  cambia la salida 0 del comando. 2 pruebas en lugar de 1.
- **H-13 (auditoría) — escape de `'` en el sitio, CSP y pines de CI**: `esc()` del sitio
  escapa también la comilla simple (`&#39;`) para los atributos con comillas simples de
  `tiempo.js`; `sitio.py --edicion web` escribe en `_headers` una CSP cerrada del mismo origen
  (`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'
  data:; connect-src 'none'; object-src 'none'; base-uri 'self'; form-action 'none';
  frame-ancestors 'none'`) y `X-Frame-Options: DENY`; los workflows fijan checkout, setup-python
  y setup-node a SHA completos (con versión en comentario) y `wrangler@4.177.0` exacto;
  `docs/DESPLIEGUE.md` explica cómo actualizarlos. 3 pruebas (`TestSeguridadSitioCI` → 204).
- **H-12 (auditoría) — documentación al día**: README ES/EN pasan a v0.7.0 (con
  `[Unreleased]`), 201 pruebas y los cinco niveles; `01-PLAN-DESARROLLO.md` actualiza
  principios, esquema (`DISPUTED`/`_BASIS`), herramientas, pruebas (201) y marca hechas las
  fases 3–5 y 7 (visor, sitio, exportación pública, publicación); `docs/REPLICAR.md` repite
  la regla 10 completa (cota por descendientes con 12 años por generación y «sin datos se
  presume viva»); `investigacion/bitacora.md` añade una nota de estado actual sin tocar el
  diario. Sin cambios en el árbol.
- **H-11 (auditoría) — `DISPUTED`: la puerta exige que la nota describa las dos versiones**:
  `verify.py` añade `_nota_dos_versiones()`: la `2 NOTE` de un vínculo `DISPUTED` debe tener
  ≥25 caracteres y dos cláusulas (separadas por `;`, `.`, `|` o `·`), o mencionar dos de las
  fuentes citadas; «dos versiones» a secas falla. Sin exigir `·` (la nota del ejemplo pasa
  tal cual). `REGLAS-EVIDENCIA.md` y el docstring de `verify.py` lo dicen igual que
  `AGENTS.md`. Pruebas actualizadas (`dos versiones` ya no vale) y 2 nuevas (`TestEsquemaDisputedYBase`
  → 201).
- **H-10 (auditoría) — edad parental 71–80 y nacimiento el año siguiente a la defunción:
  aviso, no error**: `verify.py` mantiene error para edad <12 y >80 (`EDAD_MAXIMA_PADRE`),
  avisa entre 71 y 80 (`EDAD_AVISO_PADRE`), avisa si el hijo nace el año siguiente a la
  defunción del padre/madre y sigue siendo error si nace dos o más años después. Los avisos
  se imprimen (no cambian la salida 0) y se pueden recoger con `verificar(..., avisos=[])`.
  5 pruebas (`TestEdadAvisos` → 199).
- **H-09 (auditoría) — `1 DEAT` y `1 DEAT Y` son fallecida sin fecha conocida**:
  `gedcom.py` marca `Persona.fallecido` siempre que hay `DEAT` (con o sin `2 DATE`); `es_vivo()`
  documenta la regla: sin fecha de defunción, la privacidad se decide con la cota de
  nacimiento o descendientes; si es reciente o no hay cota, se trata como privada y `verify.py`
  exige `1 RESN privacy` (una nacida hace más de 110 años con `DEAT` sin fecha no la necesita).
  `docs/PRIVACIDAD.md` recoge el criterio. 2 pruebas (`TestVivos` → 194).
- **H-08 (auditoría) — reciprocidad `FAMC`↔`CHIL` y `FAMS`↔`HUSB`/`WIFE`, y `SOUR` vital
  declarada**: `verify.py` falla si una persona declara `FAMC @F@` y `@F@` no la lista en
  `CHIL`, si una familia lista `CHIL` sin `FAMC` recíproco, si alguien declara `FAMS` sin ser
  `HUSB`/`WIFE` o un cónyuge no declara `FAMS`. `gedcom.py` lee las `SOUR` bajo `BIRT`,
  `DEAT` y `MARR` y `verify.py` exige que estén declaradas como registro `SOUR` y, si hay
  `fuentes.json`, con ficha, tipo y taxonomía. 7 pruebas (`TestReciprocidad` → 192).
- **H-07 (auditoría) — notas, `CONT`/`CONC`, muro y primer nombre completos**:
  `gedcom.py` guarda en `Persona` el primer `1 NAME` como nombre principal y los siguientes
  en `nombres_alt` (antes cada `NAME` pisaba al anterior); conserva **todas** las `1 NOTE`
  en `notas` (y `nota` como texto unido) con sus `CONT` (nueva línea) y `CONC` (concatena),
  igual en notas de enlace y de evento; `puerta_fase.es_muro()` es verdadero si **alguna**
  nota empieza por `MURO` (una nota posterior ya no oculta el muro). El sitio y los informes
  públicos filtran las notas `privado:` una a una. 3 pruebas (`TestNotasYNombre` → 185).
- **H-06 (auditoría) — la fase 3 exige cobertura negativa válida junto al `--ged`**:
  `puerta_fase.py` valida `cobertura_busquedas.json` de la carpeta del GEDCOM indicado con
  `cobertura_negativa.validar()` (mismo criterio que `verify.py`); ausente o inválida es un
  criterio fallido que devuelve salida 1 y el mensaje «llega en v0.4.0» desaparece. El
  criterio entra en `evaluar(..., ok_cobertura=...)` y se imprime como uno más. 4 pruebas
  (`TestFase3Cobertura` → 182): sin archivo, inválida, válida junto al `--ged` (y no vale la
  de `data/` del repo si `--ged` apunta a otro sitio) y el ejemplo sigue sin pasar fase 3.
- **H-05 (auditoría) — sitio público sin preguntas/búsquedas que nombren a personas `RESN`
  y chequeo del artefacto en `verify.yml`**: en modo público `recolectar()` omite preguntas
  (texto, bloque, siguiente paso), búsquedas negativas y filas del ledger que contengan el
  id o el nombre (`Nombre Apellido`) de una persona `RESN`; el modo `--privado` los conserva.
  `.github/workflows/verify.yml` genera `sitio/web` y pasa `chequeo_artefacto.py` en cada
  push/PR. `FLUJO` aclara que CI verifica la edición web (no la archivo). 3 pruebas
  (`TestSitioPrivacidad` → 178) con token de control.
- **H-04 (auditoría) — `pii_check.py --history` falla si no leyó la historia**:
  `escanear_historia()` lanza `HistoriaNoLeida` si `git log` no se puede ejecutar, da error o
  agota el tiempo; `main()` con `--history` devuelve **2** con un mensaje que dice que la
  historia de Git no se leyó. Antes `git log` fallaba en silencio y el directorio sin `.git`
  salía 0 anunciando «sin hallazgos en el árbol e historia». 2 pruebas (`TestPiiCheck` →
  175).
- **H-03 (auditoría) — modo público en `reporte.py estado` y `fuentes`**: ambos subcomandos
  aceptan `--publico`. En público, `estado` no nombra a la raíz si es `RESN` (id y nombre
  fuera), filtra las personas privadas de las tablas `REFUTED` y `DISPUTED` y oculta notas
  `privado:`; `fuentes` omite las fichas que solo citan personas `RESN` (mismo criterio que
  `exportar_publico.py`, vía `_fuentes_visibles()`), las notas `privado:` y las rutas
  locales de transcripción. `--publico` se mantiene en `persona`/`rama` (rama sigue saliendo
  2 con raíz `RESN`). El canario genera `estado` y `fuentes` públicos y un `estado` con raíz
  privada; guarda que apaga el modo público del estado y ve la fuga. `FLUJO` y `AGENTS`
  documentan que `estado`/`fuentes` sin `--publico` no se comparten. 5 pruebas
  (`TestReportePublico` → 173).
- **H-02 (auditoría) — toda nota `privado:` fuera del export público**: `exportar_publico.py` filtra ahora cualquier `NOTE`/`_NOTE` (en cualquier nivel, de persona o
de familia) cuyo texto empiece por `privado:` (sin distinguir mayúsculas), junto con sus
líneas `CONT`/`CONC`; antes solo miraba `1 NOTE` de persona y dejaba salir notas de `FAM`,
de hechos vitales y de eventos. El canario planta dos tokens nuevos en una `FAM`
(`CANARIO-FAM-21FA`) y en un `2 NOTE` bajo `BIRT` (`CANARIO-HIJO-22BB`); prueba de guarda
que apaga el filtro y comprueba que el canario los caza. Tabla de `docs/PRIVACIDAD.md`
ampliada a cualquier nivel. 3 pruebas (`TestNotasPrivadas` → 168).
- **H-01 (auditoría) — cota de nacimiento fail-closed con intervalos**: `anio_cota()` en
  `tools/gedcom.py` lee el año más tardío compatible con la fecha: `BET 1890 AND 1920` → 1920
  y `FROM 1890 TO 1910` → 1910 (extremo reciente), `BEF 1950` → 1950; `AFT 1900` y `FROM
  1890` (sin extremo) → desconocido (`None`), así que `es_vivo()`/`verify.py` presumen viva
  a la persona salvo cota por descendiente datado. `anio_nacimiento_cota()` usa `anio_cota()`
  también para los descendientes. Regla documentada en `docs/PRIVACIDAD.md`. 4 pruebas
  nuevas (`TestVivos` → 165). Nota: la sonda `FROM 1890 TO 1910` del brief no puede fallar
  en 2026 porque 1910 queda fuera de 110 años (corte 1916); se prueba con `FROM 1890 TO 1925`
  y se verifica que `1910` usa el extremo reciente correcto.
- **Exportar el árbol de la persona raíz en GEDCOM (`tools/exportar_gedcom.py`)**:
  función `exportar(ged, fuentes_json, salida, raiz_id=None, hoy=None)` y CLI (`--raiz`,
  por defecto `data/raiz.txt`; `--salida`, por defecto `export/raiz/`). Recorre el
  componente familiar conectado a la raíz por `FAMC`/`FAMS`/`HUSB`/`WIFE`/`CHIL`
  (ascendientes, descendientes, hermanos, cónyuges y sus familias; lo desconectado queda
  fuera), copia literales INDI/FAM y las `SOUR` citadas conservando IDs, `_CONF`,
  `_BASIS`, notas y `1 RESN privacy` (**copia fiel, no redacta**), escribe `arbol.ged` +
  `fuentes.json` + `informe.json`/`INFORME.md`, anota la cabecera y valida con
  `verify.py`. **Bug corregido**: `exportar_publico.py` perdía `0 HEAD` y `0 TRLR` (la
  regex de xref no admitía registros sin `@xref@`); ahora ambos exports son GEDCOM
  completos y `verify.py` comprueba cabecera y cierre. 5 pruebas (`TestExportarGedcom`).
- **Esquema epistémico: `DISPUTED` y `_BASIS` opcional (issue #4)**: `gedcom.py` añade
  `DISPUTED` a `CONFIANZAS` y lee `2 _BASIS` opcional (`BASES` de 9 valores: `original_record`,
  `parish_transcription`, `secondary_compilation`, `indirect_records`, `family_memory`,
  `obituary`, `dna`, `estimated`, `provisional_reading`). `verify.py` acepta `DISPUTED`,
  exige `2 NOTE` con las dos versiones y al menos un `2 SOUR` (como todo no-`REFUTED`) y
  rechaza `_BASIS` inválido o vacío. `DISPUTED` cuenta como no-`PROVEN` en cobertura,
  puerta de fase e informes (columna `DISPUTED`, sección «Vínculos DISPUTED» en `estado`);
  el export lo conserva y el sitio lo pinta morado raya-punto (grafo, abanico, ego-grafo,
  leyenda) con filtro «Solo DISPUTED». Ejemplo: `_BASIS family_memory` en Julián (`@I6@`) y
  nueva Manuela Robledal Lozano (`@I14@`, 1944–2015) con vínculo `DISPUTED` (`@F2@`, S7 vs
  S8) — 14 personas, 5 familias, 9 fuentes. `REGLAS-EVIDENCIA.md` («Los cinco niveles» +
  tabla `_BASIS`), `AGENTS.md` regla 3, READMEs, `FLUJO`. 12 pruebas.
- **Nota de importación (issue #5, v0.5.0)**: revisado `import-gedcom` de
  `grod220/genealogy-harness` (MIT, `main` @ `a1542f5`): todo lo importado entra
  `likely`/`family_memory`; cada `SOUR` interno acaba como `secondary reference`; los vivos
  se infieren solo por fechas (sin leer `RESN`) y se redactan solo al exportar con
  `--no-living`; no hay `REFUTED` en la ingesta. Nuevo `investigacion/notas-importacion.md`
  y sección «Importar un GEDCOM ajeno» en `docs/REGLAS-EVIDENCIA.md`: una fuente
  `arbol_ajeno` por archivo con SHA-256, vínculos `PROVISIONAL` (la ingesta nunca emite
  `PROVEN`/`PROBABLE`), sin fusión automática, conflictos como pista, `RESN` fail-closed.
  Issues nuevas de v0.5.0: #23 (`tools/importar_gedcom.py`) y #24 (`tools/conflictos.py`).

## [v0.7.0] — 2026-12-27

- **Cloudflare Pages: despliegue de la edición pública (issue #22, v0.7.0)**: nuevo
  workflow `.github/workflows/pages.yml` (nombre `pages`, job `publicar`, entorno
  `cloudflare-pages`): en `push` a `main`, `pull_request` y `workflow_dispatch` corre
  `test_tools.py`, `verify.py data/arbol.ged`, `canario.py`, `pii_check.py --history`,
  genera `python tools/sitio.py --edicion web` (público por defecto) y pasa
  `tools/chequeo_artefacto.py sitio/web`; solo entonces `npx wrangler@4 pages deploy sitio/web
  --project-name alcornocal-bucare-open --branch <rama>` (`main` = producción; `pr-<n>` o
  rama = preview; forks sin secrets no despliegan). Sin `CLOUDFLARE_API_TOKEN` /
  `CLOUDFLARE_ACCOUNT_ID` el job queda verde con un aviso y no despliega.
  `tools/chequeo_artefacto.py` (nuevo, stdlib): falla si el artefacto cita el ID o el nombre
  de una persona `RESN privacy`, contiene texto de una transcripción, un token secreto del
  canario, `fetch(`, una carga remota (`script/link/img` http) o un `datos.json` que no sea
  de modo público; exige los 12 archivos imprescindibles y `_headers`. `sitio.py --edicion
  web` escribe `_headers` (Cloudflare Pages): `nosniff` y `Referrer-Policy` en `/*`,
  `no-cache` en `/index.html` y `/datos.json`, `public, max-age=3600` en `/assets/*`.
  Nuevo `docs/DESPLIEGUE.md` (secretos, proyecto Direct Upload, patrones de URL por rama,
  deploy manual, ver/borrar previews, dominio propio, comprobación con `curl`). 4 pruebas
  nuevas (`TestDespliegue` → **144**): workflow (puertas, secretos, guardas, sin `--privado`),
  cabeceras + chequeo (fuga por nombre privado, canario, `fetch(`, recurso remoto, falta de
  `_headers`), modo público/transcripciones, y documentación enlazada desde `FLUJO`.

- **Documentación en el sitio y diagramas Mermaid pre-renderizados (issue #21, v0.7.0)**:
  nueva vista **Documentación** (décima): `sitio.py` convierte a HTML en el build — con
  `markdown_minimo`, solo stdlib, sin JS de terceros ni `fetch` — los docs públicos de
  `docs/` (`DOCS_SITIO`: Reglas de evidencia, Flujo de trabajo, Replicar el método,
  Criterios de diseño, Recursos; títulos, listas, tablas, código, citas, enlaces y
  `mermaid`). Los docs se excluyen si citan rutas internas (`NO_PUBLICABLE`:
  `../alcornocal…`, OneDrive, rutas de usuario); `PRIVACIDAD.md` queda fuera porque su
  ejemplo de GEDCOM nombra a la persona `RESN` del árbol de ejemplo. Los diagramas Mermaid
  (`docs/FLUJO-DE-TRABAJO.md` ×2, `docs/DISENO-SITIO.md` ×1) se ven nativos en GitHub y se
  pre-renderizan con `tools/render_diagramas.py` (`@mermaid-js/mermaid-cli` MIT, por `npx`)
  a `tools/sitio_assets/diagramas/<sha1>.svg` + `indice.json`; el sitio los incrusta como
  data URI (edición archivo) o `assets/diagramas/*.svg` (web) — sin `mermaid.js` en runtime;
  si falta un SVG, cae al fuente en `<pre class="mermaid-src">`. Ruta `#/docs[/<id>]`,
  «← Todos los documentos», enlaces internos entre docs (`*.md` → `#/docs/<id>`), entrada
  en la paleta `Ctrl+K`, estilos `.doc`, en presentación se oculta la ruta del archivo.
  5 pruebas nuevas (`TestDocs` → **140**): `markdown_minimo`, Mermaid con SVG o fallback,
  exclusión de docs internos, sitio/archivo/web (data URI, 2 SVG como assets, sin CDN ni
  `fetch`), y cobertura Mermaid↔`indice.json` en ambos docs. Revisado en navegador:
  índice de 5 docs, FLUJO con sus 2 diagramas visibles, vuelta y carga directa por hash.

- **Criterios de diseño del sitio (evaluación de skills anti-slop, 2026-12-27)**:
  `docs/CRITERIOS-DISENO.md` recoge la evaluación de los 10 repos de la lista de @maxinspo
  (licencias verificadas, MIT/Apache-2.0/sin licencia) y **12 criterios comprobables**
  adoptados como concepto (Hallmark *Floor* #9/#12–13; no-slop-ui tablas/estados vacíos/acción
  visible; impeccable tokens y oscuro; emilkowalski motion). Aplicado al sitio: fuera las
  **etiquetas en mayúsculas espaciadas** (`hero-etiqueta`, `card h4` ahora en caja de frase,
  sin `letter-spacing`); **`:focus-visible` global**; enlace **«Saltar al contenido»**
  (`.saltar` + `#contenido`); **estado vacío** sobrio (`.vacio` con borde discontinuo y
  fondo); **tablas que se escanean** (zebra tenue en claro y oscuro, cabecera sin saltos,
  `line-height`); controles con `min-height:34px` en móvil; cabecera en una línea a 1280 px
  (badge y resumen compactos, fecha de generación como `title`). Nota: el artículo del
  criterio 1 se comprueba con `TestDiseno` (3 pruebas nuevas → **135**), que también valida
  el HTML accesible, el orden del hero y la documentación con sus licencias. Revisado en
  navegador: `Tab` enfoca «Saltar al contenido» (`left:0`, outline 2px), cabecera 47 px de
  alto, hero de la ficha termina en y=355 a 1280×800, vacío de Búsqueda con borde
  discontinuo, zebra en Lugares.

- **Narrativa: recorrido guiado, modo presentación y resaltar evidencia (issue #20, v0.7.0)**:
  `tools/sitio_assets/narrativa.js` + `D.relato` (paradas generadas desde los datos en
  `sitio.py`, sin IDs ni jerga): 6 paradas en el ejemplo — portada de la ficha, árbol en
  pedigrí, abanico radial, **vínculo refutado** (Amalia, con motivo y homónimo H01 del
  ledger), línea de tiempo y «lo que aún falta». Barra del recorrido fija abajo con progreso,
  ◀ Anterior / Siguiente ▶ / Fin, flechas ← → y Esc; cada parada fija persona y vista/grafo
  (`grafoAbrir`) con transición fade (respetando `prefers-reduced-motion`). Selector
  **Evidencia** en la cabecera (PROVEN / PROBABLE / PROVISIONAL / REFUTED): atenúa
  (`opacity:.12`) los vínculos y sectores de otro nivel y engrosa los elegidos. Botón
  **Presentar**: `body.presentacion` oculta IDs (`span.cid`), chips de jerga, meta,
  controles de grafo/tiempo, leyendas y filtros; pestañas y enlaces siguen navegables; Esc o
  «Salir (Esc)» salen; oculto al imprimir. 3 pruebas nuevas (132): relato válido en público
  (vistas, personas, grafos, sin marcas «@I/@S/@F/RESN/_CONF», parada del refutado con
  homónimo) y en privado; presencia de controles, CSS y `assets/narrativa.js`. Revisado en
  navegador: recorrido 1→6 con navegación real (ficha, pedigrí 5 nodos, abanico 4 sectores,
  tiempo, preguntas), Esc, presentación (chips/meta ocultos, nav intacta) y evidencia
  (PROVEN normal; PROBABLE → op 0.12).

- **Ficha narrativa y ego-grafo (issue #19, v0.7.0)**: la vista **Familia** se rehace como
  página de persona: **hero** (nombre, años, lugar, chips, nota y botones **Árbol**,
  **Abanico**, **Imprimir**), **Familia cercana** con **ego-grafo SVG** de 1–2 saltos
  (`tools/sitio_assets/ficha.js`, layout puro `SitioFichaLayout.layoutEgo`): padres,
  hermanos, pareja (línea punteada), hijos y nietos en filas por generación, estilos de
  línea por `_CONF`, `REFUTED` **aparte** (no entran en el grafo y se listan con su motivo);
  nodos clicables y con Enter; `Grafo` admite abrir el abanico desde la ficha
  (`grafoAbrir`). **Cronología** como lista vertical con hitos (fecha, hecho, lugar,
  fuentes). **«Cómo se sabe»**: por cada vínculo con los padres y cada hecho con fuente, la
  cita textual de la fuente (título, tipo, archivo, `blockquote`); motivo de los refutados;
  enlace a Registros. **«Qué falta»**: preguntas abiertas que la mencionan (con siguiente
  paso), banda «sin fecha de padres», vínculos `PROVISIONAL`, cobertura negativa y
  homónimos descartados que le tocan. Funciona en modo público (Andrés sin Carmen `RESN`)
  y privado. 2 pruebas nuevas (129): ego-grafo exacto del ejemplo (Tomás: 5 nodos/4
  enlaces, Amalia en refutados como hermana; Andrés público; Amalia solo refutado;
  Evaristo hija refutada abajo) sin solapes y determinista; presencia de bloques y assets
  web (`ficha.js`). Revisado en navegador a 1280 y 700 px.

- **Línea de tiempo de vidas (issue #18, v0.7.0)**: la vista **Tiempo** pasa de tabla a SVG
  con `tools/sitio_assets/tiempo.js`: layout puro `SitioTiempoLayout.layoutTimeline` (carril
  por persona ordenado por nacimiento; barra nacimiento→defunción; **punto** si falta la
  defunción; dominio redondeado a décadas; banda «sin fecha» para quien no tiene fechas) y
  render D3 (`d3.axisTop`, `d3.scaleLinear`, `d3.zoom`): eje de años con **zoom/arrastre
  horizontal** y «Ajustar», nombres a la izquierda, marcas de color por hito (`Bautismo`,
  `Residencia`, `Oficio`, `Censo`…), tooltip al pasar/enfocar, clic o Enter → ficha. Filtros
  por **generación** (distancia BFS al foco del árbol), **rama** (primer apellido) y **hito**
  (todos / solo vitales / un tipo). Tabla «Lista en texto (accesible)» debajo. Datos: sitio
  añade `anio_nac`/`anio_defun` a cada persona. 3 pruebas nuevas (127): layout (orden,
  dominio 1900–1970, barras vs puntos, x de borde y punto medio), caso sin fechas (vacío sin
  error) y HTML (controles, SVG, ejes, zoom, assets web). Revisado en navegador: 10 carriles
  y 4 marcas en el ejemplo, tooltip, filtros (Rama Robledal → 4; hito Residencia → 1), rueda
  hace zoom y «Ajustar» restaura, clic abre la ficha.

- **Abanico radial y export vectorial (issue #17, v0.7.0)**: cuarta vista del grafo
  («Abanico») con `SitioGrafoLayout.layoutAbanico` (puro, determinista): semicírculo
  superior, foco en el disco central, anillos por generación (hasta 6), **colores por rama
  de abuelos** (4 paletas), opacidad creciente con la generación, etiquetas giradas y
  truncadas según el ancho del arco, años en las dos primeras generaciones, **arcos vacíos
  rayados** cuando falta un antepasado conocido (sin cascada en ramas terminadas); los
  `REFUTED` no entran en el abanico. Clic → panel, doble clic/Enter → ficha, «Centrar aquí»
  reenfoca el abanico en esa persona. **«Descargar SVG»** (cualquier vista: clona el SVG con
  estilos resueltos inline, `arbol-<id>-<vista>.svg`) e **«Imprimir / PDF»** (CSS de
  impresión: el grafo sale solo, a página completa y conservando colores). «Ajustar» escala
  hasta 1,6× para no dejar diminuto un abanico pequeño. 2 pruebas nuevas (124): geometría del
  abanico (sectores por generación, arco total π, radios y ramas, sin solapes) y arcos
  vacíos; presencia de botones/vistas en el HTML. Revisado en navegador (abanico, reenfoque,
  descarga SVG).

- **Grafo SVG interactivo (issue #16, v0.7.0)**: la vista Árbol pasa de rejilla a SVG con
  `tools/sitio_assets/grafo.js` (D3 ya vendorizado, ISC): **pedigrí** de ascendientes,
  **descendencia** y **reloj de arena**; layout propio determinista
  (`SitioGrafoLayout.layoutPedigri/layoutDescendencia/layoutHourglass`, sin DOM) con poda de
  ramas vacías; zoom/arrastre (`d3.zoom`), «Ajustar», generaciones 2–6, colapsar/expandir
  ramas (+/−), clic → panel lateral con resumen (doble clic o Enter → ficha), interruptor
  «mostrar refutados» (ocultos por defecto), leyenda y **estilos de línea por `_CONF`**
  (continua `PROVEN`, discontinua `PROBABLE`, punteada `PROVISIONAL`, roja con × `REFUTED`),
  «Centrar aquí», `aria-label`/`<title>` por nodo y **lista en texto** equivalente.
  `grafo.js` va en ambas ediciones (en archivo se embebe D3+grafo con el resto); CSS del
  grafo en `sitio.css`. 5 pruebas nuevas (122): layouts con node (árbol binario de 6
  generaciones sin solapes, refutados, colapso, descendencia y hourglass) y presencia de
  grafo/lista/estilos. Revisado en navegador (pedigrí, descendencia, hourglass, refutados y
  colapso, tema oscuro).

- **Base del sitio gráfico (issue #15, v0.7.0)**: CSS/JS salen del string Python a
  `tools/sitio_assets/{sitio.css,sitio.js}`; **D3 vendorizado** (subconjunto ISC:
  selection, array, shape, scale, axis, zoom, transition, hierarchy; 159 KB min / ~51 KB gz,
  + `d3.LICENSE.txt`). `sitio.py --edicion web` genera `sitio/web/index.html` + `assets/`
  (rutas relativas, sin CDN); la edición `archivo` (defecto) sigue siendo un único HTML.
  Navegación por hash (`#/familia/@I4@`, `#/lugares`, atrás/adelante), paleta de comandos
  `Ctrl+K` (vistas, personas, lugares, fuentes; ↑↓/Enter/Esc), tema oscuro por
  `prefers-color-scheme` con botón y `localStorage`, CSS de impresión y
  `prefers-reduced-motion`. Nota de diseño `docs/DISENO-SITIO.md` (decisiones, referencias y
  licencias: Topola Apache-2.0, family-chart MIT, Gramps Web AGPL-3.0, webtrees GPL-3.0 —
  ideas; D3 ISC vendorizado) y milestone **v0.7.0 — Sitio gráfico** con issues #16–#22.
  Probado en navegador: enlace profundo, paleta, tema oscuro y atrás. 3 pruebas nuevas (117).

- **Eventos y lugares del GEDCOM (issue #14, v0.5.0)**: `tools/gedcom.py` lee hechos no
  vitales (`BAPM/CHR`, `RESI`, `OCCU`, `EMIG`, `IMMI`, `NATU`, `CONF`, `WILL/PROB`,
  `BURI/CREM`, `ADOP`, `GRAD`, `RETI`, `EVEN`+`2 TYPE`) en personas y familias, con `DATE`,
  `PLAC`, `SOUR` y `NOTE`, en `Persona.eventos` / `Familia.eventos` (`OCCU Jornalero` →
  «Oficio: Jornalero»). `verify.py` check 2b: `EVEN` sin `TYPE`, fecha de evento sin año o
  `2 SOUR` no declarada son errores. Sitio: cronología en la ficha (tabla Fecha/Hecho/
  Lugar/Fuentes), Tiempo con todos los hechos con año, Lugares con columna «Otros hechos»
  (personas y familias). `reporte.py`: los eventos entran en la cronología del dossier.
  Ejemplo (`semilla_ejemplo.py` → `data/arbol.ged` +22 líneas): `OCCU Jornalero` y `RESI`
  (Tomás), `BAPM` (Amalia, 1905-04-09, S9), `EVEN Censo` (Andrés, 1955) y `EVEN Censo
  familiar` (`@F2@`, 1950) en «Puerto Nuevo, País de Ejemplo». Docs: `REGLAS-EVIDENCIA.md`
  §«Eventos y lugares», `FLUJO-DE-TRABAJO.md` vistas, READMEs. 7 pruebas nuevas (114).

- **Reglas de evidencia: independencia de las fuentes** (`docs/REGLAS-EVIDENCIA.md`): nueva
  sección «Independencia de las fuentes» — un índice y la imagen del mismo registro cuentan
  una vez; copias o transcripciones del mismo acta tampoco son dos fuentes; un árbol ajeno
  que copia a otro no añade independencia; dos registros distintos concordantes sí se
  refuerzan. Idea adoptada de `IsaacGemal/family-history-starter` (sin licencia; solo
  concepto, citado en la wiki).
- **Issue #14 (v0.5.0)**: «Hechos y eventos del GEDCOM (`EVEN`/`RESI`/`OCCU`/`BAPM`… con
  `PLAC` y `SOUR`)» — leer, mostrar en ficha/Tiempo/Lugares e informes, y poblar lugares del
  árbol de trabajo (hoy 0 `PLAC`).
- **Corrección en `tools/sitio.py`**: `leer_preguntas()` ya no descarta las tareas
  `- [ ] **…**` / `- [x] **…**` que aparecen dentro de un bloque `Q-xx` (las de fuera
  siempre se leían). Detectado al portar v0.4.0 al árbol de trabajo real. Sin cambios en el
  ejemplo (107 pruebas siguen en verde).

## [v0.4.0] — 2026-12-25

**Sitio de consulta** (issues #3, #12 y #13): de `data/` a `sitio/index.html` — un solo
archivo autónomo con nueve vistas para leer el árbol, la evidencia y lo que falta; por
defecto en **edición pública** (sin personas `RESN` ni textos que las nombren). 107 pruebas.

- **`tools/sitio.py`** (issue #12, solo stdlib): `python tools/sitio.py` escribe
  `sitio/index.html` + `sitio/datos.json` (datos embebidos; sin `fetch()`, sin servidor, sin
  recursos remotos). Modo público por defecto: excluye personas `RESN privacy`, sus vínculos
  y las fuentes que solo ellas citan, omite notas `privado:` y no incluye texto de
  transcripciones; `--privado` (uso local) lo incluye todo y marca las privadas. Datos:
  personas, familias, fuentes (cita/archivo), lugares, grupos, preguntas, cobertura negativa
  y ledger de homónimos. `--salida`, `--datos`, `--base`, `--fecha`.
- **Lugares de verdad**: `tools/gedcom.py` lee `2 PLAC` en `BIRT`, `DEAT` y `MARR`
  (`lugar_nacimiento`, `lugar_defuncion`, `lugar_matrimonio`); el ejemplo añade lugares a
  todas las personas y familias (`semilla_ejemplo.py`, `data/arbol.ged` +28 líneas `PLAC`).
- **Vistas** (issue #13): Familia (lista + ficha con relaciones y `_CONF`, vínculos
  `REFUTED` aparte, fuentes con cita), Árbol (pedigrí de 4 generaciones, refutados fuera),
  Tiempo (año de nacimiento), Lugares (nac./def./matrimonios por lugar), Registros (fuentes
  y transcripciones), Grupos (`data/grupos.json`), Búsqueda (sin tildes ni mayúsculas),
  Pistas (personas sin padres en el árbol y vínculos `PROVISIONAL`) y Preguntas (cola con
  estado y siguiente paso, cobertura negativa completa con control, descartes de homónimos).
  Teclado: pestañas `<button>`, flechas `←`/`→`, `Ctrl+K` a la búsqueda. CSS a 1280 / 900 /
  700 px. Revisado en navegador (Familia, Árbol, Preguntas; 1280 px).
- **Ledger de homónimos** (issue #3): `data/homonimos.json` (1 caso ficticio: Amalia Robledal
  Marín, `@I11@`, conflación del árbol `@S8@` frente al bautismo `@S9@`) y `tools/homonimos.py`:
  valida `version`, ids únicos `H01`…, `nombre`, `nuestro_id` existente en el GEDCOM (con o
  sin `@`), objeto `homonimo` con al menos un campo, `evidencia_que_desempata` no vacía,
  `decision` (`descartado`/`sin_confirmar`) y `fecha` ISO; `verify.py` check 7 lo valida si
  está junto al GEDCOM (prefijo `homónimos:`); esquema en `docs/REGLAS-EVIDENCIA.md`;
  `AGENTS.md` regla 12 y comando.
- **Recursos: directorio europeo** (`docs/RECURSOS.md`): «Archivos digitales europeos
  (directorio)» con la selección de los 95 portales de *The Ancestor Hunt* (dic-2026) útil
  para el método, enlaces oficiales comprobados, atribución y tres avisos: no cubre
  Latinoamérica, faltan los archivos departamentales franceses (Córcega) y muchos portales
  bloquean bots (403).
- **Docs y pruebas**: `docs/FLUJO-DE-TRABAJO.md` §«Sitio de consulta», README ES/EN,
  `AGENTS.md`, `.gitignore` (`sitio/index.html`, `sitio/datos.json`); 12 pruebas nuevas
  (TestSitio 5 + TestHomonimos 7) → **107**.

## [v0.3.0] — 2026-12-25

**Transcripciones y visor de anexos** (issues #10 y #11): de un PDF en `acopio/` a
`sitio/visor.html` con imagen y transcripción al lado, sin salir del repositorio local.
95 pruebas.

- **`tools/transcribir_anexos.py`** (issue #10): `--fuente S2 --pdf acopio/x.pdf
  [--paginas A-B] [--manuscrito] [--ocr] [--calidad Buena|Aceptable|Regular|Mala]
  [--forzar]`; capa de texto con PyMuPDF o `pdftotext` (ambos opcionales: si no hay
  ninguno, salida 2 con instrucciones), OCR opcional (PyMuPDF + pytesseract + tesseract),
  páginas escaneadas marcadas `escaneo (sin texto)`, manuscritos con
  `manuscrito (requiere lectura humana)` y `[?]`; escribe
  `data/transcripciones/S<n>.md` con cabecera (fuente, tipo, archivo, páginas, original,
  calidad de lectura, método) y `## Página N · método`; `leer_transcripcion()` compartido;
  no pisa una transcripción existente sin `--forzar`.
- **`tools/render_visor.py`** (issue #11): visor `sitio/visor.html` autónomo (dataset
  embebido, imágenes relativas en `sitio/visor/paginas/`, sin `fetch()` ni recursos
  remotos); lista con chip de calidad (Buena/Aceptable/Regular/Mala), rejilla
  imagen | transcripción, ←/→, ampliar/ajustar, aviso en manuscritos, apilado por debajo
  de 760 px; `--pdf` rasteriza con PyMuPDF si está; si falta imagen genera un placeholder
  PNG (solo stdlib, `zlib`) marcado como «imagen de ejemplo»; `CALIDADES` declarado en el
  script (y cabecera `- Calidad de lectura:` en la transcripción).
- `data/transcripciones/S1.md`: línea `- Calidad de lectura: Buena`; `.gitignore`:
  `sitio/visor.html` y `sitio/visor/paginas/` como derivados.
- 10 pruebas nuevas (95 en total): rangos, ida y vuelta de la transcripción, no pisar,
  falta de lector (salida 2), manuscrito, HTML autónomo sin red, JSON embebido, chips,
  imagen real frente a placeholder, CLI. Docs: README ES/EN,
  `docs/FLUJO-DE-TRABAJO.md` (sección propia), `AGENTS.md`.

## [v0.2.4] — 2026-12-25

**Endurecimiento del CI y la privacidad**: canario de fuga, vivos fail-closed con cota por
descendientes, pruebas generativas y de quitar guarda, y `pii_check.py` (árbol + historia de
Git). 85 pruebas.

- **PII y secretos (issue #1, parte 2; cierra la issue)**: `tools/pii_check.py` (solo
  stdlib) escanea los archivos versionados y, con `--history`, todas las líneas añadidas en
  la historia de Git (`git log -p --all --unified=0`): rutas con nombre de usuario,
  correos personales (excluye dominios de ejemplo y noreply), tokens (GitHub, GitHub fino,
  AWS, OpenAI/Anthropic, Slack, Google), bloques de clave privada y una **denylist** local
  (`--denylist` o `PII_DENYLIST_FILE`, normaliza acentos/mayúsculas). Respeta
  `# pii-guard: allow` por línea; **nunca imprime el valor** (solo ubicación, categoría y
  vista enmascarada). CI: paso `pii_check.py --history` con `fetch-depth: 0`. 6 pruebas
  nuevas (85 en total); `CONTRIBUTING.md`, `docs/PRIVACIDAD.md` §3b, `FLUJO-DE-TRABAJO.md`,
  READMEs y `AGENTS.md`.
- **Endurecimiento de privacidad y pruebas (issue #1, parte 1; ideas adoptadas de
  `0xBreadguy/found`, MIT)**: (a) `tools/canario.py` — canario de fuga en directorio
  temporal: planta una persona viva `RESN`, una nota `privado:`, una fuente que solo ella
  cita, un correo y una dirección; exporta, genera los informes públicos y comprueba que
  ningún token secreto sale y que el de control sí entra (regla 5); paso nuevo en CI.
  (b) vivos **fail-closed** en `gedcom.py` (`es_vivo`, `anio_nacimiento_cota`) y en
  `verify.py` 3b: sin defunción, la cota de nacimiento es la propia fecha o la de un
  descendiente con fecha menos 12 años por generación (transitiva); sin datos se presume
  viva y se exige `RESN`. (c) pruebas generativas: árboles aleatorios deterministas
  (invariantes de export y de informes públicos) y "quitar la guarda" (sin `_CONF`, sin
  `2 SOUR` o sin `1 RESN` la puerta falla); 15 pruebas nuevas (79 en total). Docs
  (`PRIVACIDAD.md`, `FLUJO-DE-TRABAJO.md`, READMEs, `AGENTS.md`).
- **PDF en CI/root**: `exportar_pdf` añade `--no-sandbox` cuando se ejecuta como root
  (runners Linux de GitHub Actions); el test que lanza el navegador headless se omite con
  `CI` definida (la ruta `--pdf` se prueba en local). Sin cambio de interfaz.

## [v0.6.0] — 2026-12-25

**Informes para la familia** (`tools/reporte.py`): estado, anexo de fuentes, dossier de
persona e informe de línea directa; Markdown + HTML autocontenido con CSS de impresión;
modo `--publico`; PDF opcional. 64 pruebas.

- **Cobertura negativa** (issue #2, adelanto de v0.4.0; portada del repo privado, donde entró
  en `0e6b716`): `data/cobertura_busquedas.json` con 3 búsquedas ficticias de ejemplo;
  `tools/cobertura_negativa.py` valida y resume (`--check`, fechas ISO, ids `C01`…, personas
  existentes en el GEDCOM, regla del `control`: empieza por «Sí» o dice «pendiente»/«No
  aplica»); `verify.py` valida el archivo si existe junto al GEDCOM; 6 pruebas nuevas (47 en
  total); `AGENTS.md` regla 5 y comando; `docs/FLUJO-DE-TRABAJO.md`,
  `01-PLAN-DESARROLLO.md`, `docs/REPLICAR.md` y READMEs.
- **Informes (issue #7, v0.6.0)**: `tools/reporte.py` con `estado` (resumen, puerta de fase,
  cobertura, `REFUTED`, fuentes por tipo, búsquedas negativas y preguntas abiertas — admite
  `## Q-01 · … — `ESTADO`` y la lista `- [ ] **…**` del repo privado) y `fuentes` (anexo
  numerado con cita textual y `archivo`); `Doc` con render Markdown y HTML autocontenido con
  CSS de impresión; salida a `informes/` (gitignored); 5 pruebas nuevas (52 en total);
  `AGENTS.md` y READMEs con el comando.
- **Dossier de persona (issue #8, v0.6.0)**: `reporte.py persona @ID` — datos, cronología,
  padres/cónyuge/hijos con nivel `_CONF` y fuentes de cada vínculo (`#n (@Sx@)` o «sin
  fuente»), `REFUTED` fuera de la lista de padres y con su motivo, fuentes citadas numeradas
  como el anexo, notas; `--publico` oculta personas `RESN` y notas `privado:` y rechaza (salida
  2) una persona privada; 7 pruebas nuevas (59 en total); docs y wiki.
- **Informe de línea directa (issue #9, v0.6.0)**: `reporte.py rama [--raiz @I1@] [--hasta N]`
  — cadena de antepasados generación a generación con nivel `_CONF` y fuente de cada enlace
  (o «sin fuente»), cobertura, frontera `PROVEN`, veredicto de la puerta de fase con los
  criterios de la siguiente puerta, muros declarados, búsquedas negativas de la línea
  (`cobertura_busquedas.json`, ids con o sin `@`), preguntas abiertas de la cola y vínculos
  `REFUTED` de la línea; `--publico` (si la raíz es `RESN`, sale 2) y `--pdf` (Edge/Chrome
  headless con perfil temporal y sondeo del PDF; si no hay navegador, avisa y deja el HTML);
  5 pruebas nuevas (64 en total); docs y wiki.

## [v0.2.3] — 2026-12-24

Puerta de fase: umbrales de generaciones para pasar de fase de trabajo.

- **`tools/puerta_fase.py`** (nuevo): tabla por generación (puestos, hallados, `PROVEN`,
  `PROBABLE`, `PROVISIONAL`, % `PROVEN`, huecos) y veredicto de tres fases con salida 0/1:
  - Fase 1 (método y semilla, 3 generaciones): gen 1–2 al 100 % `PROVEN`, gen 3 ≥ 80 %.
  - Fase 2 (documentación publicable, 4 generaciones): gen 1–3 al 100 % `PROVEN`,
    gen 4 ≥ 60 %, toda persona de gen 1–3 con ambos padres en el árbol.
  - Fase 3 (escalado y publicación, 6 generaciones): gen 1–5 al 100 % `PROVEN`, gen 6 con
    ≥ 50 % de los 64 puestos y ningún hueco sin justificar, cada línea de abuelo (gen 2)
    a 4 generaciones con ≥ 50 % `PROVEN`, cobertura negativa registrada.
  - `--fase N` (por defecto 2), `--todas`, `--ged`, `--fuentes`, `--raiz`.
- **Muros**: un hueco se justifica con `1 NOTE MURO: <motivo; búsqueda de control>` en la
  persona frontera; la puerta comprueba el prefijo.
- `docs/FLUJO-DE-TRABAJO.md`: sección «Puerta de fase» con umbrales, convención de muros y
  advertencia de lo que la puerta no mide. `AGENTS.md` (comando + flujo), READMEs,
  `docs/REPLICAR.md` actualizados.
- `tools/test_tools.py`: 41 pruebas (antes 33), incluido un generador de árbol binario en
  memoria para probar 3/4/5/6 generaciones, muros, y que el árbol de ejemplo (a medias a
  propósito) no pasa la fase 2.
- Roadmap (wiki): ideas adoptadas de `grod220/genealogy-harness` (MIT) con issues #1–#5;
  milestone `v0.2.3` y reordenado el endurecimiento del CI a v0.2.4.

## [v0.2.2] — 2026-12-24

- **`AGENTS.md` al día** (cierra el pendiente de v0.2.0/v0.2.1): regla 10 con
  `1 RESN privacy`, la ventana de 110 años y `tools/exportar_publico.py`; nueva **regla 12**
  de homónimos y conflaciones; `exportar_publico.py` en la lista de comandos.
- **Regla de privacidad afinada**: `verify.py` exige `1 RESN privacy` solo a las personas sin
  fecha de defunción **nacidas en los últimos 110 años** (`ANIOS_VIVOS` en `gedcom.py`); los
  antepasados antiguos sin fecha de defunción (o sin fechas) ya no se marcan privados.
- `verify.py` acepta la taxonomía en `tipos` o en `tipos_validos` (compatibilidad con
  catálogos que usan el otro nombre).
- 33 pruebas (antes 31): antepasado sin fechas no exige `RESN`; nacido hace 100 años sin
  defunción sí. Documentación alineada (`docs/PRIVACIDAD.md`, `docs/REPLICAR.md`, READMEs).
- Sin cambios en el GEDCOM de ejemplo ni en la exportación.

## [v0.2.1] — 2026-12-24

Lecciones del árbol de trabajo real portadas al método (solo documentación y taxonomía).

- `docs/REGLAS-EVIDENCIA.md`: nueva sección **«Homónimos y conflaciones»** (mismo nombre y
  época no es la misma persona; conflación de un árbol ajeno → `REFUTED` con motivo y tabla
  «nuestro X vs homónimo Y») y tipo `compilacion_familiar` (revistas y libros de familia →
  `PROBABLE` como máximo).
- `docs/RECURSOS.md`: sección **«Notas de campo»** — anotar el identificador completo
  (colección, `film/item`, *ark*, libro/folio) en `archivo`; portales que bloquean el
  navegador automático se consultan a mano; fecha de inicio del registro civil y tablas
  decenales; control de homónimos.
- `LECCIONES.md`: primeras diez lecciones (antes era una plantilla vacía).
- Taxonomía de ejemplo ampliada con `compilacion_familiar` (`tools/semilla_ejemplo.py`,
  `data/fuentes.json`, `01-PLAN-DESARROLLO.md`).
- Sin cambios en las herramientas ni en el GEDCOM de ejemplo.
- Pendiente: la actualización de `AGENTS.md` (regla 10 con `RESN`/`exportar_publico.py` y
  regla 12 de homónimos) sigue bloqueada a la espera de aprobación del editor.

## [v0.2.0] — 2026-12-24

Privacidad exigible y exportación redactada.

- **Privacidad exigible**: las personas vivas (o no publicables) llevan la etiqueta estándar
  `1 RESN privacy`; `tools/verify.py` falla si una persona sin fecha de defunción no la
  lleva. Árbol de ejemplo actualizado (`@I1@`, `@I3@`, `@I8@`).
- `tools/verify.py`: un vínculo `PROVEN` exige que su fuente tenga `cita` textual y
  `archivo` (dónde está el original) en `fuentes.json`.
- `tools/exportar_publico.py` (nuevo): genera `export/arbol.ged`, `export/fuentes.json`,
  `export/INFORME.md` e `export/informe.json` — sin personas con `RESN`, sin referencias a
  ellas en las familias, sin notas marcadas `privado:`, solo las fuentes citadas y sin rutas
  locales — y valida el resultado con la puerta de integridad.
- `tools/gedcom.py`: lee `RESN` (helper `privada()`).
- `tools/test_tools.py`: 31 pruebas (antes 20): privacidad, citas/archivo del `PROVEN` y
  exportación (sin fuentes huérfanas, familia con solo hijos, notas privadas, informe).
- `docs/PRIVACIDAD.md`: qué se marca, qué excluye la exportación, revisión antes de publicar
  y límites; CI comprueba también la exportación pública; `export/` al `.gitignore`.
- Wiki publicada (portada, roadmap v0.2.0 – v1.0.0, versionado y releases) y enlazada desde
  el README; *milestones* por versión en Issues.
- Pendiente de aprobación: actualizar la regla 10 y la lista de comandos de `AGENTS.md`
  (referencia a `RESN` y a `tools/exportar_publico.py`).

## [v0.1.0] — 2026-12-24

- Publicado el método abierto **Proyecto Alcornocal Bucare**: GEDCOM 7 como fuente de
  verdad, confianza por vínculo (`_CONF`), puerta de integridad y flujo de trabajo con
  evidencia graduada.
- `tools/gedcom.py`, `tools/verify.py`, `tools/cobertura.py`, `tools/semilla_ejemplo.py`
  y `tools/test_tools.py` (20 pruebas).
- Árbol de EJEMPLO con familia ficticia Robledal–Ibarra: 13 personas, 5 familias, 9 fuentes;
  incluye vínculos `PROVEN`, `PROVISIONAL` y `REFUTED` con su motivo.
- Reglas de evidencia, flujo de trabajo, recursos y guía de réplica en `docs/`.
- Créditos del mantenedor y sección de contribuidores en el README.

[Unreleased]: https://github.com/its4vip/alcornocal-bucare-open/compare/v0.7.0...HEAD
[v0.7.0]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.7.0
[v0.4.0]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.4.0
[v0.3.0]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.3.0
[v0.2.4]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.2.4
[v0.6.0]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.6.0
[v0.2.3]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.2.3
[v0.2.2]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.2.2
[v0.2.1]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.2.1
[v0.2.0]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.2.0
[v0.1.0]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.1.0
