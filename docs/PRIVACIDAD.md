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
  defunción que no se pueda situar hace más de 110 años** debe llevar `1 RESN privacy`. Si
  no la lleva, `verify.py` falla y te dice qué ID arreglar. La cota es **fail-closed**: se
  usa su fecha de nacimiento y, si falta, la de su descendiente con fecha menos 12 años por
  generación (nadie es padre/madre antes de los 12); si no hay ningún dato, **se presume
  viva** y se exige `RESN`. O sea: un antepasado antiguo datado no la necesita; uno sin
  datos, sí, hasta que le documentes una fecha.
  - **Fechas con intervalo (fail-closed):** si la fecha no permite afirmar que el nacimiento
    fue hace más de 110 años, se presume viva. `BEF 1950` usa 1950 (lo más tarde que pudo
    ser); `BET 1890 AND 1920` y `FROM 1890 TO 1910` usan su **extremo reciente** (1920 y
    1910); `AFT 1900` y `FROM 1890` (sin extremo tardío) cuentan como **fecha desconocida**
    —`None`— y se presume viva, salvo que un descendiente datado dé una cota segura.
    `ABT 1900` usa el año escrito.
  - **`1 DEAT` o `1 DEAT Y` sin `2 DATE`** significan «fallecida, fecha desconocida»: la
    privacidad se decide con la otra cota documentada (nacimiento o descendientes datados).
    Si esa cota es reciente (dentro de 110 años) o no hay cota, se trata como privada y se
    exige `1 RESN privacy`; una persona nacida hace más de 110 años con `1 DEAT` sin fecha
    no la necesita. La exportación pública sigue este mismo criterio.
- **Canario de fuga** (`python tools/canario.py`): construye en un directorio temporal un
  árbol con secretos ficticios (una persona viva `RESN`, notas `privado:` en persona, familia y evento, una fuente que
  solo ella cita, un correo y una dirección), exporta, genera los informes públicos y
  comprueba que **ninguno** aparece en `export/` ni en ellos. Además exige que aparezca el
  token de control: si no apareciera, la búsqueda estaría mal, no el archivo (regla 5).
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
| `NOTE privado: …` (o `_NOTE`) en cualquier nivel de una persona o de una familia, con sus `CONT`/`CONC` | se omite la nota completa (marcador `privado:`, sin distinguir mayúsculas) |
| `fuentes.json` | solo las fuentes citadas por lo que queda; se vacían `imagen` y `transcripcion` (rutas locales) y las notas que empiecen por `privado:` |
| salida | `export/arbol.ged`, `export/fuentes.json`, `export/INFORME.md`, `export/informe.json` |

Al terminar, el propio script pasa `verify.py` sobre `export/arbol.ged`; si la exportación no
es válida, sale con código 1. La CI hace lo mismo en cada push.

### Raíz `RESN` en el ejemplo (sitio público y `rama --publico`)

La raíz del ejemplo (`data/raiz.txt` → `@I1@`) está marcada `1 RESN privacy` a propósito.
Consecuencias en modo público, que son la opción segura:

- El sitio público queda **sin foco**: `meta.raiz` va vacío, la ficha inicial no se abre por
  la raíz privada y no se nombra ni su id ni su nombre en el HTML.
- `python tools/reporte.py rama --publico` sale con código **2** y no genera el informe
  público de la línea directa (igual que `persona --publico` con una persona `RESN`).
- `estado --publico` no nombra la raíz si es `RESN`.

No es una fuga: es lo que debe pasar. Si quieres que la plantilla pública tenga foco, cambia
la raíz a una persona pública **en `tools/semilla_ejemplo.py`** y regenera; nunca quites el
`RESN` de una persona del ejemplo para desbloquear un informe.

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

## 3b. Antes del push: PII y secretos (`tools/pii_check.py`)

```bash
python tools/pii_check.py                  # archivos versionados
python tools/pii_check.py --history        # además, todo lo añadido en la historia de Git
python tools/pii_check.py --denylist .nombres   # nombres reales a vetar (archivo no versionado)
```

- Busca **rutas con nombre de usuario** (`C:\Users\…`, `/home/…`, `/Users/…`), **correos
  personales** (excluye dominios de ejemplo y `noreply`), **tokens** conocidos (GitHub,
  AWS, OpenAI/Anthropic, Slack, Google) y **bloques de clave privada**.
- **Nunca imprime el valor** encontrado: solo ubicación, categoría y una vista enmascarada
  (`ghp_…`, `j***@***`, `…n***…`, `término #N`).
- `# pii-guard: allow` en una línea la excluye (falso positivo justificado). La denylist
  (`--denylist` o `PII_DENYLIST_FILE`) se queda fuera de Git siempre.
- En CI (`.github/workflows/verify.yml`) corre con `--history` y `fetch-depth: 0`.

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
