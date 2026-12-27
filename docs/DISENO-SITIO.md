# Diseño del sitio gráfico (v0.7.0)

Criterios de diseño y fuentes evaluadas: `docs/CRITERIOS-DISENO.md`.

Nota de diseño aprobada el 2026-12-26. Recoge el diagnóstico del sitio v0.4.0, las
decisiones tomadas (motor gráfico, Markdown con Mermaid, hospedaje), las referencias abiertas
en las que se inspira y el plan troceado en issues del milestone
[v0.7.0 — Sitio gráfico](https://github.com/its4vip/alcornocal-bucare-open/milestone/10).

## Diagnóstico de partida (v0.4.0)

- **Fortalezas que se conservan**: offline (sin `fetch` ni CDN), modo público por defecto
  (sin `RESN`), derivado regenerable (no se versiona), solo stdlib en Python, teclado,
  responsive 1280/900/700 y 114 pruebas.
- **Debilidades visuales**: todo es lista o tabla; sin `svg`, `canvas`, zoom ni rutas hash
  (no se puede compartir un enlace a una persona); el «Árbol» es una rejilla sin
  conectores; la ficha es un formulario; Tiempo es barras CSS; Lugares es una tabla plana;
  sin modo presentación ni impresión; la plantilla HTML+JS vivía en un string Python de
  700 líneas, difícil de hacer crecer.

## Decisiones

### 1. Motor de visualización: D3 vendorizado (subconjunto ISC) + layout propio

D3 no trae árboles genealógicos hechos; aporta las piezas caras de programar bien:

- `d3-selection`, `d3-array`, `d3-shape`, `d3-scale`, `d3-axis`, `d3-zoom`,
  `d3-transition`, `d3-hierarchy` — **159 KB min / ~51 KB gzip**, 212 funciones, licencia
  **ISC** (`tools/sitio_assets/vendor/d3.min.js` + `d3.LICENSE.txt`, construido una vez con
  esbuild y versionado; el proyecto sigue sin necesitar Node en runtime ni CI).
- El **layout genealógico** (parejas, segundas nupcias, hourglass, abanico, colisiones) es
  propio: ningún motor lo resuelve.
- En la **edición archivo** (un solo HTML offline) el subconjunto se embebe cuando las
  vistas gráficas lo usan; en la **edición web** se sirve como asset cacheable.
- Descartado: D3 completo por CDN (≈ 280 KB y dependencia de red), motor 100 % casero para
  zoom/transiciones (más trabajo y más bugs por el mismo resultado) y Canvas (164–500 nodos
  sobran en SVG, que además es accesible y seleccionable).

### 2. Mermaid en los `.md`; en el sitio, pre-renderizado a SVG

- **Documentación**: bloques ```` ```mermaid ```` en `docs/` y wiki — GitHub los renderiza
  nativamente (flujo, esquema, CI, arquitectura).
- **Sitio**: los diagramas Mermaid se pre-renderizan a SVG en desarrollo (mermaid-cli, MIT)
  y se versionan como assets; el sitio **no** carga `mermaid.js` en runtime (1–3 MB), así
  la edición archivo sigue siendo offline y ligera.

### 3. Hospedaje: Cloudflare Pages para la edición pública

- **Edición `web`** (`python tools/sitio.py --edicion web`): `sitio/web/index.html` +
  `assets/{sitio.css,sitio.js,datos.js,vendor/d3.min.js}` con rutas relativas; cacheable,
  sin CDN de terceros.
- **Edición `archivo`** (defecto): un solo `sitio/index.html` con todo embebido, para
  archivar o compartir un archivo.
- **Publicación**: GitHub Action con las puertas de CI (`verify`, `test_tools`, `canario`,
  `pii_check --history`, comprobación de que el artefacto público no lleva `RESN`) y
  `wrangler pages deploy`; secretos `CLOUDFLARE_API_TOKEN` y `CLOUDFLARE_ACCOUNT_ID` en el
  repo. Previews por rama/PR. **Solo se despliega la edición pública**; nunca la carpeta de
  trabajo ni `--privado`.
- La web no crea el dinamismo por sí sola (lo hace el JS); habilita assets cacheables,
  previews y, más adelante, Workers o Access si se decide (con revisión de privacidad).

## Referencias abiertas (ideas, no copia de código)

| Proyecto | Licencia | Qué se toma como referencia |
|---|---|---|
| [Topola Viewer](https://github.com/PeWu/topola-viewer) | Apache-2.0 | Vistas de árbol, foco con panel lateral, colapsar ramas, export PDF vectorial, abanico |
| [family-chart](https://github.com/donatso/family-chart) | MIT | Tarjetas y transiciones de foco sobre D3; matrimonios múltiples |
| [Gramps Web](https://grampsweb.org/user-guide/tree) | AGPL-3.0 | Catálogo de 6 gráficos (ancestros, descendientes, hourglass, parentesco, abanico, *lifespans*), timeline de vidas, mapa |
| [webtrees-pedigree-chart](https://github.com/HRN65/webtrees-pedigree-chart) | GPL-3.0 | Pedigrí SVG con D3, zoom, colores por rama |
| [D3](https://github.com/d3/d3) | **ISC** (vendorizado) | Zoom, transiciones, escalas, ejes, jerarquía, formas |

Los proyectos GPL/AGPL **no** se copian: son referencia de UX. Solo se vendoriza D3 (ISC).

## Arquitectura del sitio

```mermaid
flowchart LR
  SEM[tools/semilla_informe_2022.py] --> GED[data/arbol.ged]
  GED --> PY[tools/sitio.py]
  PY --> DJ[sitio/datos.json]
  PY --> A[Edición archivo: un HTML autocontenido]
  PY --> W[Edición web: index.html + assets/]
  D3[D3 subconjunto ISC vendorizado] --> A
  D3 --> W
  DOCS[docs/*.md] --> MD[Markdown a HTML en el build]
  SVG[tools/sitio_assets/diagramas/*.svg] --> MD
  MD --> A
  MD --> W
  W --> CF[Cloudflare Pages]
```

```mermaid
flowchart LR
  G[(data/arbol.ged)] --> P[tools/gedcom.py]
  F[data/fuentes.json<br/>grupos · cobertura · homónimos<br/>preguntas.md · transcripciones] --> S[tools/sitio.py]
  P --> S
  A[tools/sitio_assets/<br/>sitio.css · sitio.js · vendor/d3<br/>diagramas/*.svg] --> S
  S -->|--edicion archivo| AR[sitio/index.html<br/>autocontenido, offline]
  S -->|--edicion web| WB[sitio/web/<br/>index.html + assets/ + datos.js]
  WB -->|GitHub Actions + wrangler| CF[Cloudflare Pages<br/>solo edición pública]
  T[tools/test_tools.py] -.pruebas.-> S
```

- **Modo público (defecto)** y `--privado` (local) se aplican **antes** de generar los
  datos: los gráficos no pueden filtrar nombres privados.
- Rutas por hash: `#/familia/@I4@`, `#/arbol/@I4@`, `#/lugares`… (compartibles y con
  atrás/adelante).
- Evolución visual: gráficos con estilos de línea por `_CONF` (continua `PROVEN`,
  discontinua `PROBABLE`, punteada `PROVISIONAL`, roja `REFUTED`) y leyenda; alternativa en
  texto para accesibilidad; `prefers-reduced-motion` respetado.

## Entregables (issues del milestone v0.7.0)

1. **#15 Base edición web** — assets separados, D3 vendorizado, `--edicion web|archivo`,
   rutas hash, paleta `Ctrl+K`, tema oscuro, impresión. ✅ en `main` (2026-12-27).
2. **#16 Grafo SVG interactivo** — pedigrí, descendencia y hourglass; zoom/pan, foco,
   estilos `_CONF`, colapsar ramas, lista alternativa. ✅ en `main` (2026-12-27).
3. **#17 Abanico radial** — 4–6 generaciones, colores por rama, export SVG/PDF. ✅ en `main` (2026-12-27).
4. **#18 Línea de tiempo de vidas** — carriles, hitos, zoom de rango, filtros. ✅ en `main` (2026-12-27).
5. **#19 Ficha narrativa** — hero, ego-grafo, «Cómo se sabe», «Qué falta». ✅ en `main` (2026-12-27).
6. **#20 Narrativa** — modo presentación, resaltar evidencia, recorrido guiado. ✅ en `main` (2026-12-27).
7. **#21 Documentación y Mermaid** — vista Documentación, diagramas pre-renderizados. ✅ en `main` (2026-12-27).
8. **#22 Cloudflare Pages** — despliegue público con puertas de CI.

**Fuera de alcance por ahora**: mapa/territorio (requiere poblar `PLAC` y coordenadas),
fotos en el sitio (privacidad/licencias), grafo libre *force-directed* y frameworks JS
compilados.

## Criterios de aceptación globales

- `verify.py`, `test_tools.py`, `canario.py` y `pii_check.py --history` en verde en cada
  entrega; la versión pública no contiene `RESN` ni texto de transcripciones (probado).
- Navegación completa por teclado y revisión en 1280/900/700 px y tema claro/oscuro.
- Sin recursos remotos en runtime (CDN prohibido); el sitio sigue siendo un derivado.
