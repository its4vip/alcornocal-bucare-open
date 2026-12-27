# Criterios de diseño del sitio

Qué se sigue al crear o revisar vistas del sitio de consulta (`tools/sitio.py`,
`tools/sitio_assets/`). Son pocos, comprobables y con origen declarado. El objetivo es un
sitio sobrio de consulta y archivo, legible en claro y oscuro, que no parezca generado por
una máquina ni invente datos.

## Fuentes evaluadas (2026-12-27)

Lista difundida en <https://x.com/maxinspo/status/2137138320056476066> («AI slop got killed
with these»): repositorios de *skills* de diseño para agentes de código. Se adoptaron como
**concepto y criterios**, sin instalar nada ni copiar código; las licencias se comprobaron
por la API de GitHub.

| Repo | Licencia | Qué es | Qué se toma |
|------|----------|--------|-------------|
| [Nutlope/hallmark](https://github.com/Nutlope/hallmark) | MIT | Skill anti-slop (Together AI): *Floor* / *Reflex* / *Finish*, lint en navegador | *Floor* (nada de etiquetas en mayúsculas espaciadas; titular + una frase + acción visible a 1280×800; ~80 palabras por pantalla; sin datos inventados) |
| [LeoStehlik/no-slop-ui](https://github.com/LeoStehlik/no-slop-ui) | MIT | Revisión de tablas, formularios, estados vacíos y acciones enterradas | Tablas que se escanean, estados vacíos explícitos, acción principal no escondida |
| [prathameshagrawal/design-anti-slop](https://github.com/prathameshagrawal/design-anti-slop) | sin licencia | Catálogo de 25 patrones «slop» (visual, estructural, conceptual) | Lista negra de ideas; **no** se copia texto ni código |
| [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | Apache-2.0 | Vocabulario de diseño y revisión (`critique`, `audit`, `craft-floor`) | Cómo auditar antes de publicar; idea de tokens únicos y variantes oscuras |
| [emilkowalski/skills](https://github.com/emilkowalski/skills) | MIT | Skills de animación y diseño de interfaz | Transiciones europeas y breves; respetar `prefers-reduced-motion` |
| [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | MIT | Dirección de arte y comprobación en navegador | Revisión final en navegador a 1280/700 px |
| [adeline-ai/moodboard-first](https://github.com/adeline-ai/moodboard-first) | MIT | Fija dirección de arte en un archivo rector | Ya cubierto por `docs/DISENO-SITIO.md` |
| [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | MIT | Reglas UX multi-plataforma | Poco aplicable (catálogo genérico); solo accesibilidad básica |
| [anthropics/skills](https://github.com/anthropics/skills) | sin licencia | Repo oficial de Agent Skills | Solo lectura de ideas |
| [flohoeller/affectui](https://github.com/flohoeller/affectui) | MIT | Componentes React para UI de agentes | No aplica: el sitio es HTML/CSS/SVG sin framework |

## Criterios adoptados

| # | Criterio | Origen | Cómo se comprueba |
|---|----------|--------|-------------------|
| 1 | Sin etiquetas en mayúsculas espaciadas (*tracked caps*): rótulos, `h4` y cabeceras de tabla en caja de frase, sin `letter-spacing` | Hallmark *Floor* #9 | `TestDiseno.test_css_sin_etiquetas_espaciadas` (prohíbe `text-transform:uppercase` y `letter-spacing` en `sitio.css`) |
| 2 | Ficha: nombre, años y acciones principales visibles a 1280×800 sin desplazar | Hallmark *Floor* #12–13 | Revisión en navegador; el hero agrupa `h2`, años y botones en una tarjeta (`TestDiseno`) |
| 3 | Foco visible en todo control (`button`, `a`, `input`, `select`, `summary`) con `:focus-visible` | Hallmark *Floor* / accesibilidad | `TestDiseno` (regla global `:focus-visible{outline:2px solid var(--accent)}`) + navegación con teclado |
| 4 | Movimiento discreto y desactivable: transiciones ≤ 350 ms y bloque global `prefers-reduced-motion` | Hallmark / emilkowalski | `TestDiseno` y CSS de impresión |
| 5 | Estados vacíos explícitos y sobrios: caja punteada con texto, jamás cifras o personas inventadas | no-slop-ui | Clase `.vacio` con borde discontinuo; `—` para ausencias; `TestDiseno` |
| 6 | Tablas que se escanean: cabecera con fondo y sin saltos, filas alternas tenues, scroll horizontal en móvil | no-slop-ui | `table.t` con `nth-child(even)` y variante oscura; `TestDiseno` |
| 7 | La acción principal no se entierra: enlace «Saltar al contenido», botones del hero (Árbol/Abanico/Imprimir), filtros visibles encima de la lista | no-slop-ui | `TestDiseno` (ancla `.saltar` → `#contenido`) |
| 8 | Textos de una frase: el relato, los estados vacíos y las ayudas no superan ~80 palabras por bloque; las vistas de datos quedan exentas | Hallmark *Floor* #13 | Revisión editorial; `D.relato` en `test_tools.py` |
| 9 | Un dato, una prueba: nada de relleno; lo ausente se muestra como ausente y enlaza a su fuente | AGENTS.md + Hallmark *Floor* «no invented facts» | `verify.py`, `sitio.py` (modo público) y `TestSitio` |
| 10 | Legible en claro y oscuro con los mismos tokens; contraste de texto ≥ 4.5:1 | impeccable | Tokens en `:root` y `html[data-tema="oscuro"]`; revisión en navegador |
| 11 | En móvil (≤ 700 px) las columnas colapsan, los SVG escalan (`max-width:100%`) y los controles tienen ≥ 34 px de alto | taste-skill / no-slop-ui | Revisión a 700 px; CSS responsive |
| 12 | Sin código copiado sin licencia: los repos sin licencia solo inspiran ideas citadas | convención del proyecto | Esta página y la wiki |

## Descartado

- Instalar `npx skills`, plugins o catálogos de 50 temas: el sitio se genera con **Python
  stdlib** y assets versionados (`tools/sitio_assets/`), sin pasos de build externos.
- Temas de *landing page*, heroes fotográficos y bento grids: no es un sitio de marketing.
- `affectui` (React/TS) y mocks de dashboards: tecnología y propósito distintos.
- Lints en Node (`sloplint.mjs`): aquí la comprobación vive en `tools/test_tools.py` (clase
  `TestDiseno`) y en la revisión con navegador.

## Dónde encaja

- Plan gráfico y catálogo de referencias de visualización: `docs/DISENO-SITIO.md`.
- Flujo y vistas: `docs/FLUJO-DE-TRABAJO.md`.
- Puerta de integridad: `tools/verify.py`; pruebas: `tools/test_tools.py` (`TestDiseno`).
