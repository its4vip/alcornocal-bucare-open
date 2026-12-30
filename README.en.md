# Alcornocal Bucare Project

*[Leer en español](README.md).*

An **open, replicable method** for researching a family's history the way you would run a
software project: **GEDCOM 7 as the single source of truth**, Git version control,
**graded evidence on every parent-child link**, and an automated integrity gate that keeps
leads from sneaking into the tree as if they were proof.

**Current version: [v0.7.0](CHANGELOG.md) — 2026-12-27** (plus `[Unreleased]` changes in progress).

This repository is not a family tree: the **Robledal–Ibarra** family in it is **fictional**.
It is the template and the test bench so you can build your own without publishing real data.

## The idea in one rule

No parent-child link exists without two things: a **confidence level** and a **source**.

```
1 FAMC @F2@
2 _CONF PROVEN
2 SOUR @S2@
```

| Level | Meaning | What supports it |
|---|---|---|
| `PROVEN` | proven | a primary record (civil, parish, will, file) or a documented report citing it with book/folio |
| `PROBABLE` | likely | a compiled genealogy or report without a record citation; an interview for exact dates |
| `PROVISIONAL` | lead | only someone else's tree, an index, or undated oral tradition |
| `REFUTED` | refuted | the link is kept, with its reason (`2 NOTE`) |

Standard GEDCOM has no such grading: the `_CONF` tag and `2 SOUR` under `FAMC` are this
method's extension, and `tools/verify.py` is what enforces it.

## Layout

```
AGENTS.md                  binding rules for AI agents working in the repo
01-PLAN-DESARROLLO.md      phases, principles, data model, risks            (Spanish)
02-ENTREVISTA-Y-ACOPIO.md  turning paper, photos and voice into a GEDCOM     (Spanish)
docs/                      evidence rules, workflow, resources, replication guide
data/                      example tree (arbol.ged), source catalogue (fuentes.json)
tools/                     gedcom.py, verify.py, cobertura.py, cobertura_negativa.py, exportar_publico.py, exportar_gedcom.py, puerta_fase.py, reporte.py, semilla_ejemplo.py, tests
investigacion/             research queue, logbook, source directories
acopio/                    originals: not versioned
export/                    generated public copy: not versioned
```

## Quick start

Only requirement: **Python 3.11+** (standard library, no dependencies) and Git.

```bash
git clone <url of your copy>
cd alcornocal-bucare-open
python tools/verify.py data/arbol.ged     # ✓ arbol.ged: sin problemas
python tools/cobertura.py                 # generations table for the example
python tools/test_tools.py                # 207 tests, OK
python tools/canario.py                   # leak canary: no fake secret leaves to export/
python tools/pii_check.py --history       # PII and secrets: tree and Git history
python tools/homonimos.py                 # validate data/homonimos.json (namesake ledger)
python tools/sitio.py                     # static query site (public, no living) → sitio/index.html (single file)
python tools/sitio.py --privado           # ... local mode: with RESN, private flags and transcriptions
python tools/sitio.py --edicion web       # ... hosted edition: sitio/web/ + assets (CSS, JS, D3)
python tools/render_visor.py              # attachment viewer (example S1) → sitio/visor.html
python tools/transcribir_anexos.py --fuente S2 --pdf acopio/anexo.pdf   # PDF → transcription
python tools/exportar_publico.py          # public copy without living people → export/
python tools/exportar_gedcom.py            # GEDCOM of the root person's family component
python tools/puerta_fase.py --todas       # phase gate (docs/FLUJO-DE-TRABAJO.md)
python tools/cobertura_negativa.py        # validate negative-search coverage ledger
python tools/reporte.py estado --formato todos  # readable reports → informes/
python tools/reporte.py persona @I4@ --formato todos  # person dossier
python tools/reporte.py rama --formato todos --pdf    # direct-line report (+ PDF if Edge/Chrome)
```

The example tree carries all five confidence levels: three `PROVEN` links backed by birth or
baptism records, one `PROVISIONAL` link resting on a third-party tree (tagged with an
optional `2 _BASIS`), one `DISPUTED` link with two documented conflicting versions, and one
`REFUTED` link kept (with its reason) after a parish record showed different parents.

## Where to go next

- **Applying it to your family**: read `docs/REGLAS-EVIDENCIA.md`, `docs/FLUJO-DE-TRABAJO.md`
  and `docs/RECURSOS.md` (Spanish for now; issues/PRs with translations are welcome).
- **Sharing or publishing**: read `docs/PRIVACIDAD.md` (Spanish).
- **Using AI agents**: start with `AGENTS.md`.
- **Contributing**: see `CONTRIBUTING.md`; roadmap and release process live in the
  [wiki](https://github.com/its4vip/alcornocal-bucare-open/wiki).

## Privacy and rights

- Living people carry `1 RESN privacy` in the GEDCOM (the integrity gate requires it for
  anyone without a death date born in the last 110 years); `python tools/exportar_publico.py` builds the public copy
  without them (see `docs/PRIVACIDAD.md`). Originals live in `acopio/`, outside Git.
- Someone else's copyrighted document does not go into the repository: cite its reference.
- **`RESN` root (as in the example):** if `data/raiz.txt` points to a `RESN privacy`
  person, the public site has **no focus** (`meta.raiz` empty) and `reporte.py rama
  --publico` exits **2**; that is the safe behaviour (the root is never leaked).
- The example family is invented. Any resemblance to real people is coincidental.

## Contributors

- **Maintainer**: Neil Acquatella ([@its4vip](https://github.com/its4vip)) — creator of the
  method and the tools.
- Want to be listed here? See [`CONTRIBUTING.md`](CONTRIBUTING.md): fixes to the rules, new
  tests for the integrity gate, translations or optional tooling are welcome.

## License

Code (`tools/`) under MIT; documentation and method under CC BY 4.0. See [`NOTICE`](NOTICE).
