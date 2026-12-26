"""Genera el visor de anexos: imagen de la página + transcripción al lado.

Uso:
    python tools/render_visor.py                       # → sitio/visor.html (y sitio/visor/paginas/)
    python tools/render_visor.py --pdf acopio/anexo.pdf   # rasteriza las páginas citadas (si hay PyMuPDF)

Qué hace:
  - Lee `data/transcripciones/S*.md` (formato de `tools/transcribir_anexos.py`) y
    `data/fuentes.json`.
  - Escribe `sitio/visor.html` **autónomo**: datos embebidos, imágenes por ruta relativa
    (`visor/paginas/<S>-<p>.jpg|png`), sin `fetch()`, sin recursos remotos ni JS externo.
  - Imágenes: si se pasa --pdf y PyMuPDF está, rasteriza a JPEG; si no, usa las que ya haya
    en `paginas/`; si no hay imagen, genera un **placeholder PNG** (solo stdlib) marcado
    como imagen de ejemplo.
  - Interfaz: lista con chip de calidad (Buena/Aceptable/Regular/Mala), rejilla imagen |
    texto, navegación ←/→, ampliar/ajustar, aviso en manuscritos; se apila por debajo de
    760 px.

Calidades: se leen de la cabecera de la transcripción (`- Calidad de lectura: …`); si
falta, del diccionario CALIDADES de este script. Edítalo al añadir anexos.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from transcribir_anexos import leer_transcripcion  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
CALIDADES = {"S1": "Buena"}          # ejemplo; el resto, Mala/Regular/… según se declare
CALIDADES_VALIDAS = ("Buena", "Aceptable", "Regular", "Mala")
ANCHO_JPEG = 1300
CALIDAD_JPEG = 78


# ----------------------------------------------------------------------------- PNG mínimo
def png_placeholder(destino: Path, ancho: int = 900, alto: int = 1200,
                    titulo: str = "imagen de ejemplo") -> Path:
    """PNG de «papel con renglones» (solo stdlib: struct + zlib). Marca el hueco de una
    página sin escaneo real; el visor lo señala como placeholder."""
    papel = (244, 240, 230)
    tinta = (198, 190, 174)
    cabecera = (176, 168, 152)
    margen = 70
    # bandas de «texto» deterministas a partir del título
    semilla = sum(ord(c) for c in titulo) or 7
    bandas = []
    y = 220
    k = 0
    while y < alto - 110:
        if k % 7 != 6:                       # una línea en blanco cada 7 renglones
            ancho_linea = margen + 120 + ((semilla * (k + 3)) * 37) % (ancho - 2 * margen - 120)
            bandas.append((y, min(ancho_linea, ancho - margen)))
        y += 30
        k += 1
    filas = bytearray()
    for yy in range(alto):
        fila = bytearray([0])                # filtro 0 (None)
        en_banda = next(((a, b) for a, b in bandas if a <= yy < a + 7), None)
        es_cab = yy in (120, 121) or 170 <= yy < 178
        for xx in range(ancho):
            if es_cab and margen <= xx < ancho - margen:
                color = cabecera
            elif en_banda and margen <= xx < en_banda[1]:
                color = tinta
            elif xx < 6 or xx >= ancho - 6 or yy < 6 or yy >= alto - 6:
                color = (220, 214, 202)       # borde de hoja
            else:
                color = papel
            fila += bytes(color)
        filas += fila

    def bloque(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + bloque(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0))
           + bloque(b"IDAT", zlib.compress(bytes(filas), 9))
           + bloque(b"IEND", b""))
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(png)
    return destino


# ----------------------------------------------------------------------------- visor
def _rasterizar(pdf: Path, anexos: list[dict], paginas_dir: Path) -> list[str]:
    """Rasteriza a JPEG las páginas citadas con PyMuPDF. Devuelve avisos (o [])."""
    try:
        import pymupdf
    except Exception:  # noqa: BLE001
        return ["--pdf ignorado: PyMuPDF no está instalado (se usan las imágenes existentes)"]
    doc = pymupdf.open(str(pdf))
    for a in anexos:
        for p in a["nums"]:
            destino = paginas_dir / f"{a['id']}-{p}.jpg"
            if destino.exists() or not (1 <= p <= len(doc)):
                continue
            pag = doc[p - 1]
            zoom = ANCHO_JPEG / pag.rect.width
            pix = pag.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
            pix.save(str(destino), jpg_quality=CALIDAD_JPEG)
    return []


def generar_visor(base: Path, salida_html: Path | None = None, paginas_dir: Path | None = None,
                  transcripciones: Path | None = None, pdf: Path | None = None) -> dict:
    """Escribe sitio/visor.html y devuelve {'html', 'anexos', 'imagenes', 'placeholders'}."""
    sitio = base / "sitio"
    salida_html = salida_html or (sitio / "visor.html")
    paginas_dir = paginas_dir or (sitio / "visor" / "paginas")
    transcripciones = transcripciones or (base / "data" / "transcripciones")
    paginas_dir.mkdir(parents=True, exist_ok=True)

    rutas = sorted(transcripciones.glob("S*.md"))
    anexos: list[dict] = []
    for ruta in rutas:
        d = leer_transcripcion(ruta)
        sid = ruta.stem
        meta = d["meta"]
        nums = sorted(d["paginas"])
        calidad = meta.get("Calidad de lectura") or meta.get("Calidad") or CALIDADES.get(sid, "")
        if calidad not in CALIDADES_VALIDAS:
            calidad = ""
        tipo = meta.get("Tipo", "")
        if not tipo:
            m = re.search(r"tipo\s+`([^`]+)`", meta.get("Fuente", ""))
            tipo = m.group(1) if m else ""
        anexos.append({
            "id": sid, "titulo": d["titulo"], "tipo": tipo,
            "archivo": meta.get("Archivo", ""), "paginas": meta.get("Páginas del PDF", ""),
            "calidad": calidad, "nums": nums,
            "textos": {str(p): d["paginas"][p] for p in nums},
        })

    avisos = _rasterizar(pdf, anexos, paginas_dir) if pdf else []
    n_img = n_ph = 0
    for a in anexos:
        a["imgs"], a["placeholders"] = {}, []
        for p in a["nums"]:
            rel = None
            for ext in ("jpg", "jpeg", "png"):
                cand = paginas_dir / f"{a['id']}-{p}.{ext}"
                if cand.exists():
                    rel = cand.relative_to(salida_html.parent).as_posix()
                    break
            if rel is None:
                cand = paginas_dir / f"{a['id']}-{p}.png"
                png_placeholder(cand, titulo=f"{a['id']} pág {p}")
                rel = cand.relative_to(salida_html.parent).as_posix()
                a["placeholders"].append(str(p))
                n_ph += 1
            else:
                n_img += 1
            a["imgs"][str(p)] = rel

    datos = {"anexos": anexos}
    salida_html.parent.mkdir(parents=True, exist_ok=True)
    salida_html.write_text(plantilla(datos), encoding="utf-8", newline="\n")
    return {"html": salida_html, "anexos": len(anexos), "imagenes": n_img,
            "placeholders": n_ph, "avisos": avisos}


def plantilla(datos: dict) -> str:
    js = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    return """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Visor de anexos</title>
<style>
  :root{
    --bg:#f7f6f3; --panel:#ffffff; --ink:#1d1d1b; --muted:#6b6a66; --line:#e3e1db;
    --accent:#004C97; --ok:#1f7a3d; --warn:#a8620a; --bad:#a3261b;
    --mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
    --sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  }
  *{box-sizing:border-box}
  html,body{height:100%;margin:0}
  body{font-family:var(--sans);color:var(--ink);background:var(--bg);display:flex;overflow:hidden}
  aside{width:270px;flex:0 0 270px;border-right:1px solid var(--line);background:var(--panel);
        display:flex;flex-direction:column;min-height:0}
  aside h1{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);
           margin:14px 14px 8px;font-weight:600}
  #lista{overflow:auto;flex:1;padding:0 8px 12px}
  .item{display:flex;gap:8px;align-items:baseline;padding:7px 8px;border-radius:6px;cursor:pointer;
        font-size:13px;line-height:1.25}
  .item:hover{background:#f0efeb}
  .item.sel{background:#e8eef7;color:var(--accent);font-weight:600}
  .item .num{font-family:var(--mono);font-size:11px;color:var(--muted);min-width:26px}
  .chip{font-size:10px;padding:1px 6px;border-radius:99px;border:1px solid currentColor;white-space:nowrap}
  .c-Buena,.c-Aceptable{color:var(--ok)} .c-Regular{color:var(--warn)} .c-Mala{color:var(--bad)}
  main{flex:1;display:flex;flex-direction:column;min-width:0;min-height:0}
  header{border-bottom:1px solid var(--line);background:var(--panel);padding:10px 16px;display:flex;
         gap:14px;align-items:center;flex-wrap:wrap}
  header .t{font-weight:600;font-size:15px}
  header .m{font-size:12px;color:var(--muted)}
  .nav{margin-left:auto;display:flex;align-items:center;gap:6px}
  button{font:inherit;font-size:13px;padding:5px 10px;border:1px solid var(--line);background:#fff;
         border-radius:6px;cursor:pointer;color:var(--ink)}
  button:hover{border-color:#c9c6be}
  button:disabled{opacity:.4;cursor:default}
  .pag{font-family:var(--mono);font-size:12px;color:var(--muted);min-width:110px;text-align:center}
  .cuerpo{flex:1;display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);min-height:0}
  .imagen{overflow:auto;background:#e9e7e1;padding:14px;display:flex;flex-direction:column;
          align-items:center;gap:8px}
  .imagen img{max-width:100%;height:auto;box-shadow:0 2px 10px rgba(0,0,0,.18);background:#fff}
  .imagen.zoom img{max-width:none;width:auto}
  .ph{font-size:11px;color:var(--warn);border:1px dashed var(--warn);padding:2px 8px;border-radius:99px}
  .texto{overflow:auto;padding:16px 20px;border-left:1px solid var(--line);background:var(--panel)}
  .texto .metodo{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);
                 margin-bottom:10px}
  .texto pre{white-space:pre-wrap;word-wrap:break-word;font-family:var(--sans);font-size:14px;
             line-height:1.55;margin:0}
  .aviso{margin-top:14px;padding:10px 12px;border-left:3px solid var(--bad);background:#fbf1ef;
         font-size:12.5px;color:#5a1b14;border-radius:0 6px 6px 0}
  .vacio{color:var(--muted);font-size:13px}
  @media (max-width:980px){
    aside{width:200px;flex:0 0 200px}
    .item{font-size:12px}
  }
  @media (max-width:760px){
    aside{display:none}
    .cuerpo{grid-template-columns:1fr;grid-template-rows:1fr 1fr}
    .texto{border-left:0;border-top:1px solid var(--line)}
  }
</style>
</head>
<body>
<aside>
  <h1>Anexos</h1>
  <div id="lista"></div>
</aside>
<main>
  <header>
    <div>
      <div class="t" id="titulo"></div>
      <div class="m" id="meta"></div>
    </div>
    <div class="nav">
      <button id="zoom" title="Ampliar / ajustar">Ampliar</button>
      <button id="prev" title="Página anterior (←)">←</button>
      <span class="pag" id="pag"></span>
      <button id="next" title="Página siguiente (→)">→</button>
    </div>
  </header>
  <div class="cuerpo">
    <div class="imagen" id="imagen"><span class="vacio">Selecciona un anexo</span></div>
    <div class="texto">
      <div class="metodo" id="metodo"></div>
      <pre id="texto"></pre>
      <div class="aviso" id="aviso" hidden></div>
    </div>
  </div>
</main>
<script>
const DATOS = __DATOS__;
let anexo = null, idx = 0;
const $ = id => document.getElementById(id);

DATOS.anexos.forEach((a, i) => {
  const d = document.createElement("div");
  d.className = "item";
  d.dataset.i = i;
  d.innerHTML = `<span class="num">${a.id}</span><span style="flex:1"></span><span class="chip c-${a.calidad}">${a.calidad || "—"}</span>`;
  d.querySelector("span:nth-child(2)").textContent = a.titulo.replace(/^S\\d+ — /, "");
  d.onclick = () => abrir(i);
  $("lista").appendChild(d);
});

function abrir(i){
  anexo = DATOS.anexos[i]; idx = 0;
  document.querySelectorAll(".item").forEach(e => e.classList.toggle("sel", +e.dataset.i === i));
  $("titulo").textContent = anexo.titulo;
  $("meta").textContent = [anexo.archivo, anexo.paginas ? "págs. " + anexo.paginas : "", anexo.tipo].filter(Boolean).join(" · ");
  pintar();
}

function pintar(){
  if (!anexo) return;
  const p = anexo.nums[idx], ps = String(p), t = anexo.textos[ps] || {metodo:"", texto:""};
  $("pag").textContent = `pág. ${p} · ${idx + 1}/${anexo.nums.length}`;
  const cont = $("imagen");
  cont.innerHTML = "";
  const img = document.createElement("img");
  img.src = anexo.imgs[ps] || "";
  img.alt = "Página " + p;
  cont.appendChild(img);
  if ((anexo.placeholders || []).includes(ps)) {
    const ph = document.createElement("span");
    ph.className = "ph";
    ph.textContent = "imagen de ejemplo (placeholder): falta el escaneo real";
    cont.appendChild(ph);
  }
  $("metodo").textContent = t.metodo || "";
  $("texto").textContent = t.texto || "(sin texto reconocido)";
  const manuscrito = /manuscrito/i.test(t.metodo || "") || anexo.calidad === "Mala";
  const aviso = $("aviso");
  aviso.hidden = !manuscrito;
  if (manuscrito) aviso.textContent = "Manuscrito: requiere lectura humana. Lo dudoso se marca [?]; la fuente es la imagen.";
  $("prev").disabled = idx === 0;
  $("next").disabled = idx === anexo.nums.length - 1;
  cont.classList.remove("zoom");
  $("zoom").textContent = "Ampliar";
}

$("prev").onclick = () => { if (anexo && idx > 0){ idx--; pintar(); } };
$("next").onclick = () => { if (anexo && idx < anexo.nums.length - 1){ idx++; pintar(); } };
$("zoom").onclick = () => {
  const c = $("imagen").classList.toggle("zoom");
  $("zoom").textContent = c ? "Ajustar" : "Ampliar";
};
document.addEventListener("keydown", e => {
  if (e.key === "ArrowLeft") $("prev").click();
  if (e.key === "ArrowRight") $("next").click();
});
abrir(0);
</script>
</body>
</html>
""".replace("__DATOS__", js)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Visor autónomo de anexos (imagen + transcripción).")
    ap.add_argument("--base", default=str(RAIZ))
    ap.add_argument("--salida", default=None, help="HTML de salida (por defecto sitio/visor.html)")
    ap.add_argument("--paginas", default=None, help="carpeta de imágenes (por defecto sitio/visor/paginas)")
    ap.add_argument("--transcripciones", default=None)
    ap.add_argument("--pdf", default=None, help="PDF original para rasterizar páginas citadas (PyMuPDF)")
    a = ap.parse_args(argv)
    base = Path(a.base)
    res = generar_visor(base, Path(a.salida) if a.salida else None,
                        Path(a.paginas) if a.paginas else None,
                        Path(a.transcripciones) if a.transcripciones else None,
                        Path(a.pdf) if a.pdf else None)
    for av in res["avisos"]:
        print(f"· aviso: {av}", file=sys.stderr)
    if not res["anexos"]:
        print("Sin transcripciones en data/transcripciones (usa tools/transcribir_anexos.py).",
              file=sys.stderr)
        return 1
    print(f"{res['anexos']} anexo(s) · {res['imagenes']} imagen(es) reales · "
          f"{res['placeholders']} placeholder(s) · {res['html']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
