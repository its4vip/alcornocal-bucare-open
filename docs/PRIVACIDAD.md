# Privacidad: marcar, excluir y revisar

El repositorio de trabajo y el repositorio público no son lo mismo. Esta página explica
cómo se marca a una persona privada, cómo se genera la versión pública y qué **no**
garantiza la herramienta.

## 1. Marcar: `1 RESN privacy`

GEDCOM 7 tiene una etiqueta estándar para esto: `RESN` (*restriction*). Una persona viva (o
que no debe publicarse) lleva:

```
0 @I1@ INDI
1 NAME Lucía /Robledal Ibarra/
1 SEX F
1 RESN privacy
1 BIRT
2 DATE 1979-05-14
```

- Valores reconocidos: `privacy`, `confidential`, `private` (cualquiera de ellos la excluye).
- **Regla de la puerta de integridad** (`tools/verify.py`): toda persona **sin fecha de
  defunción nacida en los últimos 110 años** debe llevar `1 RESN privacy`. Si no la lleva,
  `verify.py` falla y te dice qué ID arreglar. Un antepasado antiguo sin fecha de defunción
  (o sin fechas) no la necesita; si sabes que sigue vivo, márcalo a mano.
- También puedes marcar `RESN` a una persona fallecida si publicas algo que la afecte
  (menores, datos sensibles, petición familiar).

## 2. Excluir: la exportación pública

```bash
python tools/exportar_publico.py                        # → export/
python tools/exportar_publico.py --salida otra_ruta     # carpeta distinta
python tools/verify.py export/arbol.ged --fuentes export/fuentes.json
```

`export/` queda fuera de Git (`.gitignore`); es un derivado regenerable. Qué hace:

| Elemento | Efecto |
|---|---|
| personas con `RESN` | se eliminan del GEDCOM (y de `INFORME.md` se listan sus IDs, solo localmente) |
| `HUSB`/`WIFE`/`CHIL` que las citan | se eliminan de la familia |
| `FAMS`/`FAMC` de personas públicas hacia familias eliminadas | se eliminan con su `_CONF`/`SOUR`/`NOTE` |
| familias que quedan sin ningún miembro | se eliminan; una familia con solo un cónyuge o solo hijos **se conserva** (conserva el vínculo) |
| `1 NOTE privado: …` en personas | se omite esa nota (marcador `privado:`, sin distinguir mayúsculas) |
| `fuentes.json` | solo las fuentes citadas por lo que queda; se vacían `imagen` y `transcripcion` (rutas locales) y las notas que empiecen por `privado:` |
| salida | `export/arbol.ged`, `export/fuentes.json`, `export/INFORME.md`, `export/informe.json` |

Al terminar, el propio script pasa `verify.py` sobre `export/arbol.ged`; si la exportación no
es válida, sale con código 1. La CI hace lo mismo en cada push.

## 3. Revisar antes de publicar

La exportación quita a los marcados, **no anonimiza**. Antes de compartir `export/` o de
hacer público el repositorio:

- [ ] ¿Queda alguien vivo sin marcar? (la puerta lo caza si no tiene fecha de defunción,
      pero alguien fallecido recientemente puede estar equivocado)
- [ ] ¿Las fechas y lugares de los fallecidos señalan a personas vivas? (una viuda, hijos
      menores, una casa actual)
- [ ] ¿Hay notas, citas o `INFORME.md` con nombres, teléfonos o direcciones? (`grep` rápido)
- [ ] ¿Alguna fuente tiene copyright ajeno? Cita la referencia, no copies el documento.
- [ ] ¿Subiste algo de `acopio/`? No debe estar en Git nunca.

Un truco útil para revisar: `git grep -n -i -E "<nombre1>|<nombre2>|vivo|viva" export/`.

## 4. Qué no se publica nunca

- La carpeta `acopio/` (originales, grabaciones, escaneos, índices del archivo familiar).
- Capturas o HTML del visor de trabajo: llevan vivos, pistas y notas dentro.
- Documentos con copyright de terceros (informes genealógicos, libros, artículos).
- La exportación pública se genera cuando se va a publicar; si cambia el árbol, se regenera.

## 5. Repositorio privado vs. público

- Todo el trabajo real, con vivos incluidos, vive en un repositorio **privado**.
- El repositorio público (esta plantilla) no lleva datos reales: árbol ficticio de ejemplo.
- Si publicas tu propio árbol, publica solo `export/` revisado, o un repositorio distinto
  con la exportación; nunca el repo de trabajo.
