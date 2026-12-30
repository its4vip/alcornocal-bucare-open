# Flujo de trabajo

El repositorio es el laboratorio; la investigación se organiza en torno a **preguntas** y
**sesiones**, no a impulsos.

```mermaid
flowchart TD
  A[Pregunta de investigación] --> B[Rama pregunta/nombre-corto]
  B --> C[Buscar en archivos y fuentes]
  C --> D{¿Un registro responde?}
  D -- sí --> E[Anotar fuente y cita textual en fuentes.json]
  D -- no --> F[Control + anotar en cobertura_busquedas.json]
  E --> G[Editar la semilla de arbol.ged]
  F --> G
  G --> H[verify.py y test_tools.py]
  H --> I[CHANGELOG y commit]
  I --> J[CI verify.yml]
  J --> K[Tag y release]
```

## Una pregunta = una rama

- Cada pregunta de investigación se escribe en `investigacion/preguntas.md` con estado
  (`ABIERTA`, `EN CURSO`, `RESUELTA`, `BLOQUEADA`) y siguiente paso concreto.
- Se trabaja en una rama `pregunta/<nombre-corto>` (p. ej. `pregunta/padres-de-julian`).
- Al cerrar: se fusiona a `main`, se actualiza la entrada (resuelta + qué lo prueba) y se
  añade línea en `CHANGELOG.md`.

## Sesión con reloj

Antes de empezar, un presupuesto y un reparto aproximado. Ejemplo (4 h):

| Fase | Tiempo | Qué se hace |
|---|---|---|
| Entrada | 20 min | releer la pregunta, el estado del árbol y la última bitácora; fijar el objetivo de la sesión |
| Primer barrido | 2 h | búsquedas amplias: archivo familiar, archivos en línea, directorios |
| Pistas fuertes | 1 h 15 | abrir los registros localizados, transcribir, subir de nivel |
| Verificación y entrega | 25 min | `verify.py`, `test_tools.py`, `CHANGELOG.md`, commit, notas |

Reglas de la sesión:

- Anota la **hora de inicio** en `investigacion/bitacora.md`.
- **Checkpoint cada 30 min**: una línea con qué se hizo, qué se encontró, qué sigue.
- Si una pista se atasca (muro, acceso bloqueado, lectura imposible), **cambia de rama**
  antes de gastar el presupuesto restante en ella.
- Lo que sale vacío **también se anota**: qué se buscó y por qué ruta, para no repetirlo.

## Bitácora y cola

- `investigacion/bitacora.md`: diario compartido, en orden cronológico inverso o directo
  (elige una convención y respétala). Una entrada por sesión; dentro, checkpoints.
- `investigacion/preguntas.md`: la cola priorizada de preguntas, no un listado de deseos.
  Cada una con: pregunta, por qué importa, dónde se buscaría, estado, siguiente paso.
- `investigacion/directorios.md`: guías de fondos por país/archivo aplicables a tu familia.
- `data/cobertura_busquedas.json`: **cobertura negativa** — registro estructurado de las
  búsquedas que salieron vacías, cada una con su **búsqueda de control** (regla 5) y su
  estado (`abierta: …`, `cerrada`). Antes de buscar, consulta qué bandas ya están agotadas;
  después de una búsqueda vacía, anota la entrada (id `C01`, `C02`…, fecha ISO, personas,
  objetivo, archivo, consultas, resultado, control, estado). Valida y resume con:

  ```bash
  python tools/cobertura_negativa.py            # valida y resume
  python tools/cobertura_negativa.py --check    # salida 1 si hay problemas
  ```

  `verify.py` lo valida automáticamente si el archivo existe junto al GEDCOM. El campo
  `control` debe empezar por «Sí» (control hecho y con resultado) o decir «pendiente» /
  «No aplica»; sin eso, la entrada no sirve para concluir ausencia.

## Puerta de fase

Antes de cambiar de fase de trabajo (de «tener el método» a «documentar», de «documentar» a
«escalar/publicar») el árbol debe pasar una **puerta** con umbrales de generaciones. Se
cuenta desde la persona raíz: gen 1 = padres, gen 2 = abuelos… Cada generación tiene `2^n`
**puestos de antepasado**; la puerta mide qué porcentaje está ocupado por un vínculo
`PROVEN`.

| Fase | Para qué | Umbral |
|---|---|---|
| **1** | método, pipeline y semilla | gen 1–2 al 100 % `PROVEN` · gen 3 ≥ 80 % `PROVEN` · `verify.py` en verde |
| **2** | documentación «publicable» (sitio familiar privado) | gen 1–3 al 100 % `PROVEN` · gen 4 ≥ 60 % `PROVEN` · toda persona de gen 1–3 con ambos padres en el árbol · `verify.py` en verde |
| **3** | automatización, agentes en paralelo, publicación | gen 1–5 al 100 % `PROVEN` · gen 6 con ≥ 50 % de los 64 puestos hallados y **ningún hueco sin justificar** · cada una de las 4 líneas de abuelo (gen 2) llega 4 generaciones más arriba con ≥ 50 % `PROVEN` · cobertura negativa registrada y **válida junto al GEDCOM** (`cobertura_busquedas.json`; la valida `puerta_fase.py`) · `verify.py` en verde |

Se cumplen (equivalente a lo que hacía «3 generaciones / 4 / 6»): **3 generaciones** son 14
puestos, **4** son 30, **6** son 63.

**Muros.** Un *hueco* de la generación `n` es un puesto de padre/madre que falta a una
persona de gen `n-1`. Se justifica si esa persona **declara el muro** en su nota:

```
1 NOTE MURO: sin registros anteriores a 1700; búsqueda de control hecha (libro 3, folios 1-40)
```

La puerta comprueba la nota (prefijo `MURO`); que la búsqueda de control se haya hecho de
verdad es responsabilidad de quien la escribe, como en la regla 5.

```bash
python tools/puerta_fase.py --fase 2      # por defecto; salida 0 si pasa, 1 si no
python tools/puerta_fase.py --todas       # las tres fases en una pasada
```

Qué NO es: un sustituto de la calidad. Un `PROVEN` falso o una cita copiada de un índice
pasan la puerta igual; la puerta mide **cobertura y rigor declarado**, no tu criterio del
nivel (para eso están `verify.py`, las reglas de evidencia y la revisión humana).

## Informes para la familia

`tools/reporte.py` convierte los datos en documentos legibles e imprimibles (Markdown y
HTML autocontenido con CSS de impresión; sin `fetch` ni recursos remotos). Se escriben en
`informes/` (ignorada por Git):

```bash
python tools/reporte.py estado  --formato todos   # diagnóstico (local: puede nombrar la raíz RESN)
python tools/reporte.py estado  --publico         # versión para compartir (sin raíz RESN, sin notas privado:)
python tools/reporte.py fuentes --formato todos   # anexo bibliográfico numerado (local)
python tools/reporte.py fuentes --publico         # anexo sin fuentes solo de personas RESN
python tools/reporte.py persona @I4@ --formato todos   # dossier de una persona
python tools/reporte.py rama --formato todos           # informe de la línea directa
python tools/reporte.py rama --pdf                     # ... y PDF con Edge/Chrome (opcional)
python tools/exportar_gedcom.py                        # GEDCOM del componente familiar de la raíz → export/raiz/
python tools/exportar_gedcom.py --raiz @I4@ --salida export/rama-de-tomas   # otra raíz o carpeta
```

- **estado / fuentes**: **sin `--publico` son informes locales** (pueden nombrar una raíz
  `RESN` y todas las fuentes) y **no se comparten tal cual**. Con `--publico` no se nombra
  a la raíz si es `RESN` (id y nombre fuera), las tablas `REFUTED`/`DISPUTED` omiten
  personas privadas, `fuentes` deja fuera las fuentes que solo sostienen a personas `RESN`
  y se ocultan las notas `privado:` y las rutas locales de transcripción. El canario
  genera `estado` y `fuentes` en modo público y un `estado` con raíz privada.
- **estado**: resumen del árbol (personas, familias, fuentes, vínculos por nivel `_CONF`,
  personas `RESN`), veredicto de las tres fases de la puerta de fase con sus criterios, tabla
  de cobertura por generación, vínculos `REFUTED` con su motivo, fuentes por tipo, búsquedas
  negativas abiertas y preguntas abiertas de la cola (`## Q-01 · … — `ESTADO`` o lista de
  tareas `- [ ] **…**`).
- **fuentes**: cada fuente numerada (`#1 @S1@ …`) con su cita textual, dónde está el
  original (`archivo`), páginas, fecha de consulta y enlace a su transcripción.
- **persona** (dossier): datos y cronología (nacimiento, matrimonios, defunción); **padres**,
  **cónyuge** e **hijos** con el **nivel `_CONF` y las fuentes de cada vínculo** (`#n (@Sx@)`,
  o «sin fuente» si el `FAMC` no cita ninguna; los `REFUTED` no se listan como padres y
  aparecen en su sección con el motivo); **fuentes citadas** con su número de anexo y la cita
  textual; notas. Con `--publico`: edición pública, se ocultan las personas `RESN privacy`
  (padres, cónyuge, hijos, fuentes citadas solo por ellos) y las notas `privado:`; si la
  persona consultada es `RESN`, no se genera (salida 2). Persona inexistente: salida 1.
  Salida: `persona-<id>.md|html` (y `-publico` si aplica).
- **rama** (informe de línea directa, por defecto desde `data/raiz.txt`): **cadena directa**
  generación a generación (posición, persona, fechas, nivel `_CONF`, fuentes del enlace);
  **cobertura**; **frontera `PROVEN`** y veredicto de las tres fases con los criterios de la
  siguiente puerta; **muros declarados** (`1 NOTE MURO:`); **búsquedas negativas de la
  línea** (las de `cobertura_busquedas.json` que tocan a sus personas, ids con o sin `@`);
  **preguntas abiertas** de la cola; **`REFUTED`** de la línea. Opciones: `--raiz @Ix@`,
  `--hasta N` (generaciones), `--publico` (oculta `RESN`; raíz `RESN` → salida 2), `--pdf`
  (tras el HTML intenta `--print-to-pdf` con Edge/Chrome en perfil temporal; si no hay
  navegador avisa y deja el HTML; nunca cambia la salida 0). Salida: `rama-<id>.md|html|pdf`.
- Opciones comunes: `--base DIR` (raíz del repo, por defecto la del script), `--ged`,
  `--fuentes`, `--raiz`, `--salida DIR`, `--formato md|html|todos`, `--fecha AAAA-MM-DD`.
- `informes/` es local y privado salvo que se pase `--publico`. Para imprimir a PDF: abrir
  el HTML y «Imprimir → Guardar como PDF».

## Transcripciones y visor de anexos

```bash
python tools/transcribir_anexos.py --fuente S2 --pdf acopio/anexo.pdf         # todas las páginas
python tools/transcribir_anexos.py --fuente S2 --pdf acopio/anexo.pdf --paginas 3-5
python tools/transcribir_anexos.py --fuente S3 --pdf acopio/manuscrito.pdf --manuscrito
python tools/render_visor.py                    # → sitio/visor.html (imagen + transcripción)
python tools/render_visor.py --pdf acopio/anexo.pdf   # rasteriza las páginas citadas (PyMuPDF)
```

- **`transcribir_anexos.py`** escribe `data/transcripciones/S<n>.md` con cabecera (fuente,
  tipo, archivo, páginas, original, **calidad de lectura**, método) y un bloque
  `## Página N · método` por página. Métodos: `capa de texto` (PDF digital, vía PyMuPDF o
  `pdftotext`), `OCR (escaneo)` (opcional: PyMuPDF + pytesseract + tesseract con `-l spa`),
  `escaneo (sin texto)` y `manuscrito (requiere lectura humana)` con `--manuscrito` (no se
  rellena con OCR; lo dudoso se marca `[?]`). Sin `--forzar` no pisa una transcripción
  existente. Si no hay lector de PDF sale 2 con el mensaje de qué instalar.
- **`render_visor.py`** lee las transcripciones y escribe `sitio/visor.html` **autónomo**:
  dataset embebido, imágenes por ruta relativa en `sitio/visor/paginas/<S>-<p>.jpg|png`
  (gitignored), sin `fetch` ni recursos remotos. Si falta la imagen de una página genera
  un placeholder PNG (solo stdlib) y el visor lo marca como «imagen de ejemplo».
  - Interfaz: lista con chip de calidad, rejilla imagen | transcripción, `←`/`→` entre
    páginas, *Ampliar/Ajustar*, aviso en manuscritos; dos columnas y, por debajo de 760 px,
    apilado con la lista oculta.
  - **Calidades**: `Buena` / `Aceptable` / `Regular` / `Mala`; se toman de la cabecera de la
    transcripción (`- Calidad de lectura:`) y, si falta, del diccionario `CALIDADES` de
    `tools/render_visor.py` (se declara ahí por anexo; el ejemplo trae `S1: Buena`).
  - El visor es un archivo de **trabajo**: lleva vivos y notas; no se publica ni se comparte
    (ver `docs/PRIVACIDAD.md`).

## Sitio de consulta

```bash
python tools/sitio.py                 # MODO PÚBLICO (por defecto), edición archivo: sin RESN → sitio/index.html + sitio/datos.json
python tools/sitio.py --privado       # uso local: con RESN, privadas marcadas y texto de transcripciones
python tools/sitio.py --edicion web   # edición para hospedar: sitio/web/ + assets/{sitio.css,sitio.js,datos.js,vendor/d3.min.js}
python tools/chequeo_artefacto.py sitio/web   # falla si el artefacto filtra privados, canario o carga remota
```
- **Copia GEDCOM de la raíz** (`tools/exportar_gedcom.py`): recorre el componente
  familiar conectado a la persona raíz (`data/raiz.txt` o `--raiz @Ix@`): padres,
  hijos, hermanos, cónyuges y sus familias; lo desconectado de la raíz queda fuera.
  Copia literales personas, familias y fuentes citadas (conserva `_CONF`, `_BASIS`,
  notas, eventos y `1 RESN privacy`: **no redacta**), escribe `arbol.ged` +
  `fuentes.json` + `INFORME.md` en `export/raiz/` y valida con `verify.py`.
- **Sitio público y comprobación en CI**: el workflow `verify.yml` genera la edición web
  (`python tools/sitio.py --edicion web`) y pasa `python tools/chequeo_artefacto.py sitio/web`
  (busca ids/nombres de personas `RESN`, texto de transcripciones, tokens del canario, `fetch` o
  cargas remotas). La **edición archivo** (`python tools/sitio.py`) se genera a mano y no la
  chequea la CI. En modo público, `recolectar()` no copia preguntas, cobertura negativa ni
  filas del ledger que nombren a una persona `RESN` (id o nombre).

- **`sitio.py`** (solo stdlib) lee `data/` y escribe el sitio. **Dos ediciones**:
  - `archivo` (defecto): un único `sitio/index.html` **autónomo** (CSS, datos y JS
    embebidos; sin `fetch`, sin servidor, sin recursos remotos) más `sitio/datos.json`.
  - `web`: `sitio/web/index.html` + `assets/` con rutas relativas (sin CDN) y `_headers`
    (cabeceras de caché de Cloudflare Pages), para servir con caché y hospedar. El despliegue
    lo hace `.github/workflows/pages.yml` (puertas → `chequeo_artefacto.py` → `wrangler pages
    deploy`); secretos, deploy manual, previews por rama y cómo borrarlos: `docs/DESPLIEGUE.md`.
  CSS y JS viven versionados en `tools/sitio_assets/` (`sitio.css`, `sitio.js`,
  `grafo.js`, `tiempo.js`, `ficha.js`, `narrativa.js`) y el subconjunto de **D3** (ISC) en `tools/sitio_assets/vendor/`.
  Derivados → `.gitignore`. En la edición archivo D3 se embebe junto al resto (un solo
  archivo, ~300 KB); en la web va como asset cacheable.
- **Árbol gráfico interactivo** (vista Árbol): cuatro vistas — **pedigrí** de ascendientes,
  **descendencia**, **reloj de arena** y **abanico radial** (ámbito de 4–6 generaciones con
  colores por rama de abuelos, foco en el centro y arcos vacíos rayados donde falta un
  antepasado); generaciones 2–6; zoom/arrastre (`d3-zoom`),
  «Ajustar», colapsar/expandir ramas (+/−), clic en una ficha → panel lateral con resumen
  (doble clic o Enter → ficha completa), interruptor «mostrar refutados», leyenda y estilos
  de línea por `_CONF` (continua `PROVEN`, discontinua `PROBABLE`, punteada `PROVISIONAL`,
  morada raya-punto `DISPUTED`, roja con × `REFUTED`); «Lista en texto» accesible bajo el grafo; **Descargar SVG**
  (vectorial, con estilos resueltos inline) e **Imprimir / PDF** (el grafo sale a página
  completa con el CSS de impresión; en el navegador es vectorial). El layout es puro y
  determinista (`SitioGrafoLayout` en `grafo.js`) y se prueba con node en `test_tools.py`.
- **Narrativa para familiares** (`tools/sitio_assets/narrativa.js`): botón **Recorrido**
  (recorrido guiado por `D.relato`, 4–6 paradas generadas desde los datos: portada de la
  ficha, árbol, abanico, vínculo refutado con el homónimo del ledger, línea de tiempo y «lo
  que aún falta»; barra de progreso, ◀ Anterior / Siguiente ▶ / Fin, flechas ← → y Esc; cada
  parada navega a la vista, persona y grafo correspondientes); selector **Evidencia** que
  atenúa los vínculos de otro nivel en grafo, abanico y ego-grafo (`body[data-evidencia]`); y
  **Presentar** (modo presentación: oculta IDs —clase `.cid`—, chips de jerga, meta,
  controles de grafo/tiempo y filtros; la navegación por pestañas y enlaces sigue activa;
  Esc o el botón «Salir (Esc)» vuelven a la normalidad).
- **Navegación**: rutas por hash (`#/familia/@I4@`, `#/arbol/@I4@`, `#/lugares`), atrás/adelante
  del navegador, paleta de comandos `Ctrl+K` (vistas, personas, lugares, fuentes con ↑↓ y
  Enter), tema claro/oscuro persistente (`localStorage`, arranca con el del sistema), CSS de
  impresión y `prefers-reduced-motion`. Diseño y plan gráfico: `docs/DISENO-SITIO.md`;
  criterios de diseño y fuentes evaluadas: `docs/CRITERIOS-DISENO.md` (los comprueba
  `TestDiseno` en `tools/test_tools.py`).
- **Modo público (defecto)**: excluye a las personas con `RESN privacy` (o
  confidential/private), sus vínculos y las fuentes que solo ellas citan; omite notas que
  empiezan por `privado:`; **no incluye el texto de las transcripciones** (puede nombrar
  vivos). Es lo que se comparte; aun así, revisar antes de publicar (ver `docs/PRIVACIDAD.md`).
- **Modo privado** (`--privado`, solo local): lo incluye todo y marca las privadas.
- **Diez vistas**: **Familia** (lista + ficha narrativa: hero con años/lugares/botones
  Árbol·Abanico·Imprimir; **ego-grafo** SVG de 1–2 saltos —padres, hermanos, pareja, hijos,
  nietos— con `_CONF` por línea y los `REFUTED` aparte; **Cronología** en lista vertical;
  **«Cómo se sabe»** con cita textual por vínculo y hecho y motivo de los refutados;
  **«Qué falta»** con preguntas abiertas, pistas, cobertura negativa y homónimos del
  ledger), Árbol (grafo SVG
  interactivo: pedigrí, descendencia, reloj de arena y abanico; ver abajo), **Tiempo**:
  línea de vidas SVG (`tiempo.js`, `SitioTiempoLayout.layoutTimeline`): un carril por
  persona ordenado por nacimiento, barra de vida o **punto** si no hay defunción, marcas de
  color por tipo de hecho (`Bautismo` verde, `Residencia` azul, `Oficio` ámbar, `Censo`
  morado), eje de años con **zoom/arrastre horizontal** (`d3-zoom`) y «Ajustar», filtros por
  **generación** (distancia al foco del árbol), **rama** (primer apellido) y **hito**;
  tooltip al pasar el ratón o al enfocar; clic o Enter en nombre/barra/marca → ficha; lista
  en tabla accesible debajo y banda «sin fecha» al final,
  **Documentación**: los `.md` públicos de `docs/` convertidos a HTML en el build con
  `markdown_minimo` (sin JS de terceros ni `fetch`): índice de documentos y lectura con
  ruta `#/docs/<id>`; los diagramas Mermaid de los docs se ven nativos en GitHub y en el
  sitio salen como SVG pre-renderizado de `tools/sitio_assets/diagramas/` (regenerar con
  `python tools/render_diagramas.py`, que usa `mermaid-cli`; no es dependencia del build),
  embebidos como data URI en la edición archivo y como `assets/diagramas/*.svg` en la web,
  Lugares (`PLAC` de nacimiento, defunción, matrimonio y **eventos** — columna «Otros
  hechos»), Registros (fuentes; transcripciones solo en modo privado), Grupos
  (`data/grupos.json`), Búsqueda (sin tildes ni mayúsculas), Pistas
  (personas sin padres en el árbol y vínculos `PROVISIONAL`) y Preguntas (cola de
  `investigacion/preguntas.md` con estado y siguiente paso, cobertura negativa y descartes
  del ledger de homónimos).
- Teclado: pestañas con `<button>` y flechas `←`/`→`; `Ctrl+K` lleva a la búsqueda; todo
  enlace de persona es botón enfocable. CSS a una columna por debajo de 700 px (y lista más
  estrecha a 900 px).

## Sesiones en paralelo (worktrees)

- Un `git worktree add ../wt-nombre rama` por sesión simultánea (humana o agente).
- Antes de fusionar: comprobar que no se han creado IDs duplicados (`verify.py` lo rechaza:
  «ID duplicado»).
- Los IDs nuevos se reservan mentalmente por bloques (p. ej. una rama usa `@I200@–@I299@`).

## Cambios

```mermaid
flowchart LR
  E[Editar semilla o arbol.ged] --> V[verify.py]
  V --> T[test_tools.py]
  T --> C[canario.py]
  C --> P[pii_check.py --history]
  P --> X[exportar_publico.py]
  X --> CI[CI verify.yml]
  CI --> R[Tag y release]
```


1. Editar el GEDCOM **o el script semilla que lo genera** (`tools/semilla_ejemplo.py` es el
   modelo: el script es el diff y la procedencia). Para cargas grandes, nunca a mano.
2. `python tools/verify.py data/arbol.ged` — debe quedar en verde.
3. `python tools/test_tools.py` — las pruebas de las herramientas pasan.
4. `python tools/canario.py` — el canario de fuga: ningún secreto ficticio sale a `export/`
   ni a los informes públicos.
5. `python tools/pii_check.py --history` — sin rutas personales, correos, tokens ni claves
   en el árbol ni en la historia (`# pii-guard: allow` solo con motivo).
6. `python tools/cobertura.py` — mira que la mejora se ve en la tabla.
7. Entrada en `CHANGELOG.md` (qué, por qué, fuente).
8. `git commit` con mensaje en una línea descriptiva.

## Agentes

- Cada agente recibe **una pregunta concreta y un presupuesto**; escribe en la bitácora
  (qué buscó, qué encontró, qué salió vacío) y devuelve fuentes con cita textual.
- Para investigación en línea, los agentes aplican las reglas de `AGENTS.md`: solo lectura
  en sitios externos, nada de cuentas propias ni de contactar a nadie, y todo hallazgo se
  gradua al nivel que la fuente aguante.
- Un agente **no decide solo** que algo es `PROVEN`: propone, con la cita; la persona
  responsable o una segunda lectura lo confirma (`AGENTS.md` regla 8, doble lectura de
  manuscritos).
- Las instrucciones para agentes viven en `AGENTS.md`; no se duplican aquí.

## Lecciones

Cuando algo sale mal (una búsqueda mal planteada, una fuente repetida, un ID pisado), se
escribe una línea en `LECCIONES.md`, en imperativo, para que la próxima sesión no repita el
error.
