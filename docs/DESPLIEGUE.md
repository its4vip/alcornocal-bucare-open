# Despliegue en Cloudflare Pages (issue #22)

El sitio público de ejemplo se publica en **Cloudflare Pages** como *Direct Upload*:
GitHub Actions corre todas las puertas, construye la edición web pública y solo entonces
sube `sitio/web/` con `wrangler`. Cloudflare no compila nada por su cuenta.

- URL de producción: <https://alcornocal-bucare-open.pages.dev>
- Proyecto Pages: `alcornocal-bucare-open` (rama de producción: `main`)
- Workflow: `.github/workflows/pages.yml`

## Regla de privacidad

Solo se despliega la **edición pública** que genera `python tools/sitio.py --edicion web`
(el defecto es público: excluye a las personas con `1 RESN privacy` y el texto de las
transcripciones). **Nunca** se despliega la carpeta de trabajo, `export/` ni la edición
`--privado`. Antes del deploy, `python tools/chequeo_artefacto.py sitio/web` falla si en
el artefacto aparece el ID o el nombre de una persona `RESN privacy`, texto de una
transcripción, un token secreto del canario, `fetch(`, una carga remota o un `datos.json`
que no sea de modo público.

## Secretos del repositorio

Se añaden una sola vez en **Settings → Secrets and variables → Actions → Repository
secrets** (o en el entorno `cloudflare-pages`):

| Secreto | Dónde se obtiene |
|---|---|
| `CLOUDFLARE_API_TOKEN` | `dash.cloudflare.com/profile/api-tokens` → *Create Token* → *Create Custom Token* → permiso **Account · Cloudflare Pages · Edit**, recursos de la cuenta. Se muestra una sola vez. |
| `CLOUDFLARE_ACCOUNT_ID` | Panel de Cloudflare → *Workers & Pages* → *Account ID* (32 caracteres hex), o `npx wrangler whoami`. |

El proyecto Pages se crea una vez en **Workers & Pages → Create → Pages → Upload assets
(Direct Upload)** con el nombre `alcornocal-bucare-open`, o por CLI:

```bash
npx wrangler pages project create alcornocal-bucare-open --production-branch main
```

**Sin secretos** el job `publicar` sigue en verde: ejecuta las puertas, construye y
comprueba el artefacto, y el paso de deploy se salta dejando un aviso (`::notice`).

El entorno `cloudflare-pages` es opcional; si existe (como en este repo) se puede usar
para exigir revisión manual antes de publicar en `main` o para guardar los secretos a
nivel de entorno. Con reglas de protección vacías no añade esperas.

## Qué hace cada disparador

| Disparador | Rama de Pages | Resultado |
|---|---|---|
| `push` a `main` | `main` | Producción: `https://alcornocal-bucare-open.pages.dev` |
| `pull_request` (misma rama del repo) | `pr-<número>` | Preview: `https://pr-<número>.alcornocal-bucare-open.pages.dev` |
| `pull_request` desde un fork | — | No despliega (los secrets no llegan a forks); las puertas sí corren |
| `workflow_dispatch` | `main` u otra rama | Deploy manual |

Pasos del job: `test_tools.py`, `verify.py data/arbol.ged`, `canario.py`,
`pii_check.py --history`, `sitio.py --edicion web`, `chequeo_artefacto.py sitio/web` y, si
hay secretos, `npx wrangler@4 pages deploy sitio/web --project-name alcornocal-bucare-open
--branch <rama> --commit-dirty=true`.

## Cabeceras y caché

`sitio.py --edicion web` escribe `sitio/web/_headers` (formato de Cloudflare Pages):

- `/*` → `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`
- `/index.html` y `/datos.json` → `Cache-Control: no-cache`
- `/assets/*` → `Cache-Control: public, max-age=3600` (los nombres no llevan hash; si se
  quiere `immutable` habría que versionar los nombres)

No hay CDN ni terceros: `assets/` se sirve desde el mismo origen (`pages.dev`).

## Deploy a mano (emergencia o prueba local)

```bash
python tools/sitio.py --edicion web
python tools/chequeo_artefacto.py sitio/web
export CLOUDFLARE_API_TOKEN=...
export CLOUDFLARE_ACCOUNT_ID=...
npx wrangler@4 pages deploy sitio/web \
  --project-name alcornocal-bucare-open --branch main --commit-dirty=true
```

Con `--branch otra-cosa` se crea un preview en vez de tocar producción.

## Ver y borrar previews

- Listar despliegues: panel → *Workers & Pages* → `alcornocal-bucare-open` → *Deployments*,
  o `npx wrangler pages deployment list --project-name alcornocal-bucare-open`.
- Borrar un preview: *Deployments* → `⋯` → *Delete deployment*, o
  `npx wrangler pages deployment delete <id> --project-name alcornocal-bucare-open`.
  (El despliegue de producción vigente no se borra desde aquí: se reemplaza con otro
  deploy en `main`.)

## Versiones fijadas y CSP

El workflow fija las actions a un **SHA** completo con la versión en comentario
(`actions/checkout@11d5960…  # v4.2.2`) y `wrangler` a una versión exacta
(`npx --yes wrangler@4.177.0`): una etiqueta móvil (`@v4`, `@4`) cambiaría el código que corre
en CI sin pasar por revisión. Para actualizar una action se consulta su commit con
`gh api repos/actions/checkout/git/ref/tags/v4` (y el mismo patrón para
`actions/setup-python`, `actions/setup-node`), se sustituye el SHA y su comentario en los dos
workflows; para subir `wrangler` se cambia la versión exacta y se comprueba en el siguiente
run. La CSP de `sitio/web/_headers` es cerrada y del mismo origen: `default-src 'self'`,
`script-src 'self'`, `style-src 'self' 'unsafe-inline'`, `img-src 'self' data:`,
`connect-src 'none'`, `object-src 'none'`, `frame-ancestors 'none'` (sin CDN ni terceros).

## Dominio propio (opcional)

Proyecto Pages → *Custom domains* → *Set up a custom domain* y seguir el asistente (CNAME
al dominio del proyecto o zona en Cloudflare). El certificado y el HTTPS los gestiona
Cloudflare. No hace falta cambiar nada en el workflow.

## Comprobación rápida tras un deploy

```bash
curl -sI https://alcornocal-bucare-open.pages.dev/ | head -12
curl -sI https://alcornocal-bucare-open.pages.dev/assets/datos.js | grep -i cache
curl -s https://alcornocal-bucare-open.pages.dev/assets/datos.js | head -c 120
```

Debe responder HTTPS, `public, max-age=3600` en `assets/`, `x-content-type-options: nosniff`
y `referrer-policy: strict-origin-when-cross-origin` en `/`. Cloudflare normaliza `/` a
`cache-control: public, max-age=0, must-revalidate` (equivalente a `no-cache`) y
`assets/datos.js` debe empezar por `const D = {` con `"meta": { … "modo": "publico"`.
