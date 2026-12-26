# Contribuir

Gracias por mejorar el método. Este repositorio es una **plantilla y un método**: no guarda
datos de personas reales.

## Qué es bienvenido

- Correcciones a las reglas, herramientas y documentación.
- Pruebas nuevas para `tools/verify.py` (casos límite: fechas, ciclos, taxonomía…).
- Traducciones del README y de `docs/` a otros idiomas.
- Herramientas opcionales: exportación pública redactada, visor de transcripciones,
  importadores desde otros formatos.
- Ejemplos adicionales con **familias ficticias**.

## Qué no aceptamos

- Datos reales de personas (vivas ni fallecidas) ni documentos con datos personales.
- Documentos o imágenes con copyright de terceros; cítalos por referencia.
- Árboles ajenos presentados como prueba.

## Cómo

1. Git: `main` queda siempre verde. Rama `mejora/<nombre-corto>` para cada cambio.
2. Corre las comprobaciones:
   ```bash
   python tools/verify.py data/arbol.ged
   python tools/test_tools.py
   python tools/canario.py
   python tools/pii_check.py --history
   ```
3. **PII y secretos** (`tools/pii_check.py`): antes de abrir un PR, el escáner pasa sobre los
   archivos versionados y, con `--history`, sobre todo lo añadido en la historia de Git
   (rutas con tu usuario, correos personales, tokens, claves privadas). Si un hallazgo es
   un falso positivo justificado, añade `# pii-guard: allow` **en esa línea** y explica por
   qué en el PR. Para vetar nombres reales concretos, usa una denylist local no versionada:
   `python tools/pii_check.py --denylist .nombres` (o la variable `PII_DENYLIST_FILE`).
   Nunca subas la denylist al repositorio.
4. Si cambias el formato del ejemplo, regenéralo con `python tools/semilla_ejemplo.py`
   (no edites `data/arbol.ged` a mano).
5. Añade una línea a `CHANGELOG.md` bajo `## [Unreleased]`.
6. Abre un pull request que explique **qué regla del método** mejora y cómo.

## Estilo

- Español claro y directo; los términos GEDCOM (`FAMC`, `_CONF`, `PROVEN`) no se traducen.
- Documentación: frases cortas, tablas para reglas, nada de relleno.
- Código: solo biblioteca estándar de Python (3.11+); sin dependencias para el núcleo.
