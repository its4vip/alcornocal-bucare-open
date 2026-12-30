# Plan de desarrollo

## Objetivo

Un archivo familiar **verificable**: cada vínculo con su nivel de evidencia y su fuente;
un historial Git que muestra cómo se llegó a cada conclusión; y herramientas que impiden
que un dato sin respaldo entre en el árbol. El producto final (sitio navegable) es
secundario al dato.

## Principios

1. **Texto antes que binario**: GEDCOM + JSON + Markdown, legibles y con diff.
2. **Una sola fuente de verdad**: `data/arbol.ged`; lo demás se genera.
3. **Nada se borra**: se refuta y se anota.
4. **Evidencia graduada**: `PROVEN`, `PROBABLE`, `PROVISIONAL`, `DISPUTED` y `REFUTED` en cada vínculo.
5. **La puerta manda**: un cambio que rompe la integridad no se commitea.
6. **Privacidad por diseño**: vivos fuera; originales fuera de Git; no publicar sin redactar.
7. **Pistas ≠ pruebas**: árboles ajenos, índices y directorios no sostienen PROVEN.
8. **Cualquier investigador es reemplazable**: bitácora y preguntas permiten a otra persona
   (o a un agente) continuar donde lo dejaste.

## Modelo de datos

### GEDCOM (extensiones del método)

```
0 @I3@ INDI
1 NAME Carmen /Ibarra Sanabria/
1 SEX F
1 BIRT
2 DATE 1950-08-30
1 FAMC @F3@
2 _CONF PROVEN
2 SOUR @S3@
2 SOUR @S6@
1 FAMS @F1@
1 SOUR @S7@
1 NOTE ...
```

- `1 FAMC @Fx@` → `2 _CONF` (obligatorio: `PROVEN`, `PROBABLE`, `PROVISIONAL`, `DISPUTED`,
  `REFUTED`) + `2 SOUR @Sx@` (uno o más salvo `REFUTED`) + `2 NOTE` (motivo si `REFUTED`; en
  `DISPUTED`, las dos versiones en conflicto) + `2 _BASIS` opcional (origen de la evidencia:
  `original_record`, `parish_transcription`, `secondary_compilation`, `indirect_records`,
  `family_memory`, `obituary`, `dna`, `estimated`, `provisional_reading`).
- Fechas: ISO `1953-04-12` o `ABT 1953`, `BEF 1900`, `AFT 1880`.
- Nombres: `Nombre /Apellidos/`.

### `data/fuentes.json`

```json
{
  "tipos": ["registro_civil", "registro_parroquial", "testamento", "archivo_personal",
            "entrevista", "informe_genealogico", "compilacion_familiar", "libro", "prensa",
            "arbol_ajeno"],
  "fuentes": {
    "@S1@": {"tipo": "...", "titulo": "...", "archivo": "...", "paginas": "",
             "url": "", "imagen": "", "consultado": "AAAA-MM-DD",
             "cita": "texto literal", "nota": "", "transcripcion": "data/transcripciones/S1.md"}
  }
}
```

Los IDs de fuente no se renumeran; una fuente nueva es una ficha nueva.

### Otros

- `data/grupos.json`: grupos curados (linaje, migraciones, profesiones…).
- `data/raiz.txt`: ID de la persona raíz (usado por `cobertura.py`).
- `data/cobertura_busquedas.json`: cobertura negativa (`tools/cobertura_negativa.py`; ver
  `docs/FLUJO-DE-TRABAJO.md`); esquema por entrada: `id` (C01…), `fecha` ISO, `personas`,
  `objetivo`, `archivo`, `consultas`, `resultado`, `control`, `estado`, `nota` opcional.
- `data/transcripciones/S<n>.md`: una página = un bloque `## Página N · método`.

## Herramientas (fase 0 y 1, incluidas)

| Script | Qué hace | Salida |
|---|---|---|
| `tools/gedcom.py` | lee GEDCOM 7 y las extensiones `_CONF`/`NOTE` bajo `FAMC` | objetos Python |
| `tools/verify.py` | puerta de integridad: `0 HEAD`/`0 TRLR`, IDs duplicadas, referencias colgantes y reciprocidad FAMC↔CHIL/FAMS↔cónyuge, `_CONF`/`_BASIS` y fuentes, PROVEN sin fuente propia, REFUTED/DISPUTED con motivo, `SOUR` vital declarada, privacidad fail-closed (`RESN`), ciclos, edades y fechas imposibles (con avisos), cobertura negativa y homónimos junto al GEDCOM | exit 0/1 |
| `tools/cobertura.py` | tabla por generación: posibles (2^n) / encontrados / con registro, desde la raíz | tabla |
| `tools/semilla_ejemplo.py` | genera el árbol de ejemplo y su catálogo de fuentes | `data/*` |
| `tools/test_tools.py` | 201 pruebas (parser, puerta, ejemplo, sitio, sitio gráfico, ingesta y CI) | informe unittest |
| `tools/exportar_publico.py` · `exportar_gedcom.py` | copia pública redactada / copia fiel del componente familiar de la raíz → `export/` | GEDCOM + fuentes |
| `tools/sitio.py` · `sitio_assets/` | sitio de consulta estático (archivo o web) con diez vistas y sitio gráfico | `sitio/` |
| `tools/reporte.py` · `puerta_fase.py` · `cobertura.py` | informes legibles, puerta de fase y cobertura por generación (informes con `--publico`) | `informes/` |
| `tools/canario.py` · `pii_check.py` | canario de fuga y escáner de PII/secretos (árbol e historia) | exit 0/1/2 |

## Fases

| Fase | Qué | Estado aquí |
|---|---|---|
| 0 | Repo, reglas (`AGENTS.md`), parser GEDCOM, puerta de integridad, cobertura, CI | **hecha** |
| 1 | Árbol de ejemplo con los cinco niveles; semilla reproducible; pruebas | **hecha** |
| 2 | Ingesta de un informe genealógico: PDF → texto → script semilla → verificación | documentada en `docs/REPLICAR.md` |
| 3 | Transcripción de anexos (capa de texto + OCR solo de impresos) y visor imagen+texto | **hecha** (v0.3.0: `transcribir_anexos.py`, `render_visor.py`) |
| 4 | Interfaz de consulta: árbol, tiempo, lugares, grupos, búsqueda, ficha con fuentes | **hecha** (v0.4.0 y v0.7.0: sitio con diez vistas y sitio gráfico) |
| 5 | Exportación pública redactada (sin vivos, sin notas privadas) | **hecha** (`exportar_publico.py`; GEDCOM de la raíz con `exportar_gedcom.py`) |
| 6 | Segunda lectura y auditoría de manuscritos; marcar `[?]` | proceso |
| 7 | Publicación del sitio con datos solo si están verificados y redactados | **hecha** (v0.7.0: `.github/workflows/pages.yml` + Cloudflare Pages, `docs/DESPLIEGUE.md`) |

> Nota: esta tabla resume el estado actual; las fases 3–5 y 7 se incorporaron después de la
> v0.1.0 (visor, sitio, exportación pública y publicación). Lo que sigue pendiente del
> roadmap está en la wiki (`Roadmap`) y en el `CHANGELOG`.

## Riesgos y cómo se mitigan

| Riesgo | Mitigación |
|---|---|
| Colgar un PROVEN de un árbol ajeno | la puerta lo rechaza (`NO_SOSTIENEN_PROVEN`) |
| Perder una pista al descartar un vínculo | `REFUTED` + `2 NOTE`; nada se borra |
| Datos de vivos en el repo público | repo privado + `acopio/` fuera de Git + exportación redactada |
| Documento con copyright ajeno versionado | regla 9 de `AGENTS.md`; solo se cita |
| Dos sesiones chocan (IDs repetidos) | una rama por pregunta, worktrees, `verify.py` en la fusión |
| Búsqueda mal planteada que «prueba» ausencia | regla 5: busca un control que debe dar resultado |
| Lectura errónea de un manuscrito | doble lectura, marca `[?]`, no se rellena |

## Decisiones tomadas

- GEDCOM 7 UTF-8 como formato único; etiquetas propias con prefijo `_` (`_CONF`) para no
  romper la compatibilidad con programas estándar.
- Nivel de confianza por **vínculo**, no por persona.
- Semilla por script (`semilla_*.py`), no edición manual masiva.
- Núcleo en Python sin dependencias externas; las ayudas (PDF, OCR) son opcionales.
- Licencia: MIT para código, CC BY 4.0 para método y documentación.
- Plantilla pública con familia ficticia; los datos reales nunca viven aquí.
