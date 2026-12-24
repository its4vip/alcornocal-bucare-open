# Changelog

Formato: una línea por cambio relevante, la más reciente arriba. Referencia la pregunta o
la fuente cuando aplique. Versionado semántico (`vMAYOR.MENOR.PARCHE`): la versión de cada
entrada coincide con la etiqueta (`git tag`) y con la *release* de GitHub.

## [Unreleased]

- Roadmap (wiki): ideas adoptadas de `grod220/genealogy-harness` (MIT) con issues #1–#5 y
  milestone nuevo `v0.2.3 — Endurecimiento del CI` (PII y secretos en la historia).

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

[Unreleased]: https://github.com/its4vip/alcornocal-bucare-open/compare/v0.2.2...HEAD
[v0.2.2]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.2.2
[v0.2.1]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.2.1
[v0.2.0]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.2.0
[v0.1.0]: https://github.com/its4vip/alcornocal-bucare-open/releases/tag/v0.1.0
