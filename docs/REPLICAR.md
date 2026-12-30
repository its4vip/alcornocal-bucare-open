# Cómo replicar este método con tu propia familia

Sigue los pasos en orden; cada uno termina en algo verificable.

## 1. Quédate una copia privada

1. En GitHub pulsa **Use this template → Create a new repository** (no un *fork*).
2. Nómbrala como quieras (`arbol-<familia>`). Márcala **privada** si vas a cargar datos
   reales de personas vivas.
3. Clónala: `git clone <url>`.
4. Renombra el propósito en `README.md` (sustituye la familia de ejemplo por la tuya) y
   borra el árbol ficticio cuando tengas el tuyo. Guarda el script de ejemplo como
   referencia mientras tanto.

> Consejo: haz todo el trabajo real en privado. Si más adelante quieres publicar, publica
> el método (esta plantilla) o una exportación redactada; nunca la carpeta de trabajo.

## 2. Reúne el material de entrada (`acopio/`)

1. Pide a los parientes mayores: fotos, documentos, cartas, partidas, el «informe» que
   alguien haya hecho.
2. Copia a `acopio/<rama>/` solo lo usado, **con su nombre original**. No copies
   pasaportes, cédulas, cartas militares ni documentos con datos sensibles.
3. Haz un inventario (una hoja o `acopio/LEEME.md`): qué es, de quién, fecha aproximada,
   quién lo guarda.
4. Entrevista a los mayores: guion en `02-ENTREVISTA-Y-ACOPIO.md`. Graba, transcribe, cita.

## 3. Arranca el árbol (semilla)

1. Decide tu **persona raíz** (usualmente tú) y escribe su ID en `data/raiz.txt`.
2. Escribe un script `tools/semilla_<familia>.py` que genere `data/arbol.ged`,
   `data/fuentes.json` y `data/raiz.txt` desde estructuras de datos Python. Usa
   `tools/semilla_ejemplo.py` como plantilla: así el diff es revisable y la procedencia es
   clara. No escribas el GEDCOM a mano para cargas grandes.
3. Da de alta cada fuente en `data/fuentes.json` (tipo de la taxonomía + `cita` textual +
   `archivo` con libro/folio).
4. Al principio todo lo que solo venga de un árbol ajeno o de una entrevista es
   `PROVISIONAL` o `PROBABLE`; es lo correcto.

## 4. Prime la puerta de integridad

```bash
python tools/verify.py data/arbol.ged    # Hasta el primer error: corrígelo antes de seguir
python tools/cobertura.py                # ¿cuántos antepasados tengo por generación?
```

No pases al paso 5 hasta que `verify.py` quede en verde con los vínculos que tengas.

## 5. Empieza a probar (la primera sesión)

1. Escribe en `investigacion/preguntas.md` la pregunta más concreta y útil (p. ej. «¿quiénes
   son los padres de X?»).
2. Rama `pregunta/<nombre>`. Anota la hora de inicio en `investigacion/bitacora.md`.
3. Busca en el orden de `docs/RECURSOS.md`. Checkpoint cada 30 min.
4. Al encontrar la **imagen** del registro (no solo el índice): transcribe la cita en
   `fuentes.json`, añade o sube el vínculo a `PROVEN`, corre `verify.py`, actualiza
   `CHANGELOG.md`, commit y fusiona.
5. Si algo no cuadra, marca `REFUTED` con el motivo en `2 NOTE` (no borres) y anota la
   lección en `LECCIONES.md`.

## 6. Repite, amplía y publica con cuidado

- Cuando la línea directa esté sólida, amplía a hermanos, cónyuges y «costados» (los padres
  de los cónyuges que los registros nombran de pasada): `PROBABLE` si el informe no los
  documenta.
- Para publicar: exporta solo hasta las personas fallecidas o con autorización explícita,
  y redacta cualquier dato de vivos antes de compartir.
- Añade tus fuentes y tus mejoras al método por PR si quieres que otros se beneficien.

## Lista de verificación

- [ ] Repo privado creado desde la plantilla.
- [ ] `acopio/` con inventario y originales fuera de Git.
- [ ] `data/raiz.txt` con mi ID.
- [ ] `tools/semilla_<familia>.py` genera el árbol.
- [ ] `python tools/verify.py data/arbol.ged` en verde.
- [ ] `python tools/test_tools.py` en verde.
- [ ] `python tools/puerta_fase.py --fase 1` en verde antes de ampliar a hermanos y colaterales
      (umbrales y fases en `docs/FLUJO-DE-TRABAJO.md`).
- [ ] Primera pregunta en `investigacion/preguntas.md` y primera sesión con bitácora.
- [ ] Primer vínculo `PROVEN` con imagen abierta y cita textual.
- [ ] Toda persona **sin fecha de defunción que no se pueda situar hace más de 110 años**
      marcada con `1 RESN privacy`: la cota es su fecha de nacimiento o, si falta, la de su
      descendiente con fecha menos 12 años por generación (nadie es padre/madre antes de los
      12); si no hay datos, **sin datos se presume viva** (fail-closed). Revisa
      `python tools/exportar_publico.py` (ver `docs/PRIVACIDAD.md`).
- [ ] Cada búsqueda vacía anotada en `data/cobertura_busquedas.json` con su control
      (`python tools/cobertura_negativa.py`; ver `docs/FLUJO-DE-TRABAJO.md`).
- [ ] Nada de vivos ni de documentos con copyright en el repositorio.
