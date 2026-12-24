# Flujo de trabajo

El repositorio es el laboratorio; la investigación se organiza en torno a **preguntas** y
**sesiones**, no a impulsos.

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

## Sesiones en paralelo (worktrees)

- Un `git worktree add ../wt-nombre rama` por sesión simultánea (humana o agente).
- Antes de fusionar: comprobar que no se han creado IDs duplicados (`verify.py` lo rechaza:
  «ID duplicado»).
- Los IDs nuevos se reservan mentalmente por bloques (p. ej. una rama usa `@I200@–@I299@`).

## Cambios

1. Editar el GEDCOM **o el script semilla que lo genera** (`tools/semilla_ejemplo.py` es el
   modelo: el script es el diff y la procedencia). Para cargas grandes, nunca a mano.
2. `python tools/verify.py data/arbol.ged` — debe quedar en verde.
3. `python tools/test_tools.py` — las pruebas de las herramientas pasan.
4. `python tools/cobertura.py` — mira que la mejora se ve en la tabla.
5. Entrada en `CHANGELOG.md` (qué, por qué, fuente).
6. `git commit` con mensaje en una línea descriptiva.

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
