# Entrevista y acopio: de papel, fotos y voz a un GEDCOM

## 1. Inventario primero

Antes de fotografiar nada, haz una lista:

| Documento | ¿Qué es? | De quién | Fecha aprox. | Quién lo guarda | Copiado a |
|---|---|---|---|---|---|
| Partida de nacimiento | registro civil | abuela materna | 1950 | tía M. | `acopio/materna/1950_nacimiento_abuela.jpg` |

Los documentos con datos sensibles (pasaporte, cédula, historial médico, cartas militares)
**no se copian**; se anotan si acaso existen.

## 2. Cómo fotografiar / escanear

- Luz natural y difusa; sin flash ni sombras.
- El documento entero y plano, con una hoja en blanco al lado si aporta escala.
- Resolución completa; el archivo original de la cámara, no el reenviado por mensajería.
- Nombres de archivo: `AAAA-MM-DD_<tipo>_<persona>_<n>.jpg` (fecha del documento o de la
  foto; elige uno y mantenlo).
- Guarda los originales en `acopio/<rama>/`; las transcripciones en `data/transcripciones/`.

## 3. Guion de la nota de voz / entrevista

Duración objetivo: 30–60 min. Pide permiso para grabar y anota fecha, quién habla y quién
pregunta.

1. «¿Puedes contarme desde el principio lo que sabes de tu familia?» — deja hablar.
2. Nombres completos, apodos, cómo se escribían, de dónde venían.
3. Por cada persona: nacimiento, matrimonio, hijos, defunción — fechas y lugares, y si lo
   recuerdas o te lo contaron.
4. Oficios, casas, migraciones, ocupaciones, historias que todos repiten.
5. «¿Qué fotos o papeles guardas? ¿Quién más los tiene?»
6. «Si tuvieras que corregir algo que yo tenga apuntado, ¿qué cambiarías?»
7. Cierra: «¿A quién más debería preguntar?»

Después: transcribe la cita que sostiene cada dato (no toda la hora) en una ficha
`@S<n>@` de tipo `entrevista` en `data/fuentes.json`, con fecha y nombre (y permiso) del
entrevistado. Una entrevista da `PROBABLE` como máximo; el registro manda.

## 4. Ficha mínima de una persona

Antes de dar de alta a alguien en el GEDCOM, ten:

- Nombre y apellidos (grafía principal + variantes anotadas).
- Sexo.
- Fecha y lugar de nacimiento (o `ABT`/`BEF`/`AFT` si es lo que hay).
- Fecha y lugar de defunción (o la nota «vivo»).
- Su familia: quién es hijo de quién, quién se casó con quién.
- **La fuente y el nivel** del vínculo. Sin esto, queda `PROVISIONAL`.

## 5. De aquí al GEDCOM sin errores

- Da de alta los datos en el script semilla `tools/semilla_<familia>.py` (plantilla:
  `tools/semilla_ejemplo.py`).
- Cada `FAMC` lleva su `_CONF` y su `SOUR`.
- Corre `python tools/verify.py data/arbol.ged`.
- Si la entrevista y el registro no coinciden: manda el registro y deja constancia del
  conflicto en la nota.
