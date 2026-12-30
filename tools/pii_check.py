"""PII y secretos: escáner del árbol versionado y, con `--history`, de la historia de Git.

Uso:
    python tools/pii_check.py                     # archivos versionados (git ls-files)
    python tools/pii_check.py --history           # además, todas las líneas añadidas en el histórico
    python tools/pii_check.py --denylist .nombres # términos vetados (nombres reales), UNO POR LÍNEA
    python tools/pii_check.py --raiz OTRA         # escanear otro directorio (por defecto, la raíz del repo)

Busca: rutas con nombre de usuario (C:\\Users\\…, /home/…, /Users/…), correos personales
(excluye dominios de ejemplo y noreply), tokens conocidos (GitHub, AWS,
OpenAI/Anthropic, Slack, Google), bloques de clave privada, y los términos de la denylist.

Reglas:
  - `# pii-guard: allow` en una línea la excluye (falso positivo justificado). También sirve
    en historia si el marcador está en esa misma línea añadida.
  - NUNCA imprime el valor encontrado: solo la ubicación, la categoría y una vista
    enmascarada (`ghp_…`, `j***@***`, `C:\\Users\\j***\\`, `término #N`).
  - La denylist se lee de `--denylist ARCHIVO` o de la variable de entorno
    `PII_DENYLIST_FILE` (archivo NO versionado, para CI o uso local).
  - Salida 1 si hay hallazgos; 0 si está limpio; 2 si se pidió `--history` y la historia
    de Git no se pudo leer (no se declara «sin hallazgos» sin haberla leído).
  - Solo biblioteca estándar.

Idea adoptada de `pii_guard.py` de grod220/genealogy-harness (MIT), reescrita en pequeño.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

PERMITIDO = re.compile(r"pii-guard:\s*allow", re.IGNORECASE)

# Dominios que no son PII personal (ejemplos y noreply de Git/GitHub).
DOMINIOS_SEGUROS = (
    "example.com", "example.org", "example.net", "example.invalid",
    "users.noreply.github.com", "noreply.github.com", "localhost",
)
# Nombres de usuario de ejemplo/placeholder en rutas: no son personas.
USUARIOS_PLANTILLA = {"user", "usuario", "username", "nombre", "your-name", "tu-usuario",
                      "tu_usuario", "nobody", "public", "default"}

# Patrones. Se construyen por trozos para que este archivo no se detecte a sí mismo.
_P_RUTA = re.compile(r"(?:[A-Za-z]:[\\/]Users[\\/]|(?<![A-Za-z0-9_])/home/|(?<![A-Za-z0-9_])/Users/)"
                     r"([A-Za-z0-9._-]{2,})")
_P_CORREO = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_P_TOKENES = (
    ("token_github", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("token_github_fino", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("token_aws", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("token_openai_anthropic", re.compile(r"sk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}")),
    ("token_slack", re.compile(r"xox[abprs]-[A-Za-z0-9-]{10,}")),
    ("token_google", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("clave_privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)
TAM_MAX = 2 * 1024 * 1024


def _normalizar(texto: str) -> str:
    """minúsculas, sin acentos (NFKD) y espacios colapsados, para la denylist."""
    sin = unicodedata.normalize("NFKD", texto)
    sin = "".join(c for c in sin if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sin.casefold())


def cargar_denylist(ruta: Path | str | None) -> list[str]:
    if not ruta:
        return []
    p = Path(ruta)
    if not p.exists():
        return []
    terminos = []
    for linea in p.read_text(encoding="utf-8", errors="replace").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#"):
            terminos.append(_normalizar(linea))
    return terminos


def _es_dominio_seguro(correo: str) -> bool:
    dominio = correo.rsplit("@", 1)[-1].lower()
    return any(dominio == d or dominio.endswith("." + d) for d in DOMINIOS_SEGUROS)


def _mascara_token(valor: str) -> str:
    return valor[:4] + "…"


def _mascara_correo(valor: str) -> str:
    return valor[:1] + "***@***"


def _mascara_ruta(usuario: str) -> str:
    return "…" + usuario[:1] + "***" + "…"


def escanear_linea(linea: str, n: int, denylist: list[str], ubicacion: str) -> list[tuple[str, str, str]]:
    """[(ubicacion:línea, categoría, vista enmascarada)] de una línea. Respeta el allow."""
    if PERMITIDO.search(linea):
        return []
    salida: list[tuple[str, str, str]] = []
    donde = f"{ubicacion}:{n}"
    for m in _P_RUTA.finditer(linea):
        if m.group(1).lower().strip("<>") in USUARIOS_PLANTILLA or m.group(1).startswith("<"):
            continue
        salida.append((donde, "ruta_usuario", _mascara_ruta(m.group(1))))
    for m in _P_CORREO.finditer(linea):
        if _es_dominio_seguro(m.group(0)):
            continue
        salida.append((donde, "correo_personal", _mascara_correo(m.group(0))))
    for nombre, pat in _P_TOKENES:
        m = pat.search(linea)
        if m:
            vista = "bloque de clave privada" if nombre == "clave_privada" else _mascara_token(m.group(0))
            salida.append((donde, nombre, vista))
    if denylist:
        norm = _normalizar(linea)
        for i, term in enumerate(denylist, 1):
            if term and term in norm:
                salida.append((donde, "denylist", f"término #{i}"))
    return salida


def _archivos_versionados(raiz: Path) -> list[Path] | None:
    try:
        r = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z"],
                           capture_output=True, timeout=60)
    except Exception:  # noqa: BLE001
        return None
    if r.returncode != 0:
        return None
    return [raiz / p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]


def escanear_árbol(raiz: Path, denylist: list[str] | None = None) -> list[tuple[str, str, str]]:
    denylist = denylist or []
    rutas = _archivos_versionados(raiz)
    if rutas is None:                      # sin git: recorrido de directorios
        rutas = [p for p in raiz.rglob("*")
                 if p.is_file() and ".git" not in p.parts and "export" not in p.parts]
    hallazgos: list[tuple[str, str, str]] = []
    for p in rutas:
        try:
            datos = p.read_bytes()
        except OSError:
            continue
        if len(datos) > TAM_MAX or b"\0" in datos[:8000]:
            continue                        # demasiado grande o binario
        rel = p.relative_to(raiz).as_posix()
        for n, linea in enumerate(datos.decode("utf-8", "replace").splitlines(), 1):
            hallazgos += escanear_linea(linea, n, denylist, rel)
    return hallazgos


class HistoriaNoLeida(Exception):
    """`--history` pidió la historia de Git y no se pudo leer (sin repo, sin git, error)."""


_RE_COMMIT = re.compile(r"^commit ([0-9a-f]{7,40})")
_RE_ARCHIVO = re.compile(r"^\+\+\+ b/(.*)$")


def escanear_historia(raiz: Path, denylist: list[str] | None = None) -> list[tuple[str, str, str]]:
    """Líneas AÑADIDAS en todos los commits (`git log -p --all`). Respeta el allow.

    Lanza `HistoriaNoLeida` si no se puede leer la historia (git ausente, directorio sin
    repositorio, timeout o error de Git): «sin hallazgos» solo vale si `git log` terminó bien.
    """
    denylist = denylist or []
    try:
        r = subprocess.run(["git", "-C", str(raiz), "log", "-p", "--all", "--no-color",
                            "--unified=0", "--format=commit %H"],
                           capture_output=True, timeout=300)
    except Exception as e:  # noqa: BLE001
        raise HistoriaNoLeida(f"no se pudo ejecutar git log ({type(e).__name__})") from e
    if r.returncode != 0:
        detalle = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise HistoriaNoLeida("git log falló" + (f": {detalle[0][:120]}" if detalle else ""))
    hallazgos: list[tuple[str, str, str]] = []
    sha, archivo = "", ""
    for linea in r.stdout.decode("utf-8", "replace").splitlines():
        m = _RE_COMMIT.match(linea)
        if m:
            sha, archivo = m.group(1)[:7], ""
            continue
        m = _RE_ARCHIVO.match(linea)
        if m:
            archivo = m.group(1)
            continue
        if not linea.startswith("+") or linea.startswith("+++"):
            continue
        contenido = linea[1:]
        for donde, cat, vista in escanear_linea(contenido, 0, denylist,
                                                f"historia {sha}: {archivo}"):
            hallazgos.append((donde.replace(":0", ""), cat, vista))
    return hallazgos


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Escáner de PII y secretos (árbol e historia de Git).")
    ap.add_argument("--raiz", default=str(RAIZ))
    ap.add_argument("--history", action="store_true", help="escanea también la historia de Git")
    ap.add_argument("--denylist", default=None, help="archivo con términos vetados (uno por línea)")
    a = ap.parse_args(argv)
    raiz = Path(a.raiz)
    ruta_deny = a.denylist or os.environ.get("PII_DENYLIST_FILE") or None
    denylist = cargar_denylist(ruta_deny)

    hallazgos = escanear_árbol(raiz, denylist)
    if a.history:
        try:
            hallazgos += escanear_historia(raiz, denylist)
        except HistoriaNoLeida as e:
            print(f"✗ pii_check: no se pudo leer la historia de Git de {raiz}: {e}. "
                  "No se declara «sin hallazgos» sin haberla leído.", file=sys.stderr)
            # aun así, informa de lo encontrado en el árbol (sin imprimir valores)
            if hallazgos:
                print(f"  hallazgos en el árbol: {len(hallazgos)} (misma salida detallada "
                      "sin --history)", file=sys.stderr)
            return 2
    if hallazgos:
        print(f"✗ pii_check: {len(hallazgos)} hallazgo(s) (no se imprime ningún valor; "
              "añade `# pii-guard: allow` si es un falso positivo justificado)")
        for donde, cat, vista in hallazgos:
            print(f"  - {donde}: [{cat}] {vista}")
        return 1
    ambito = "árbol e historia" if a.history else "árbol"
    print(f"✓ pii_check: sin hallazgos en el {ambito}"
          + (f" · denylist: {len(denylist)} término(s)" if denylist else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
