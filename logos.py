#!/usr/bin/env python3
"""
Logos de los canales de ATV+ en blanco monocromático con fondo transparente.
Lee logos.csv (num, nombre, url, modo) y deja logos/<num>.png
(los que manda la app desde «Agregar/Editar canal» van con num = «u-<12 hex>», el sha1 del logo que guardaste;
las imágenes subidas desde la app quedan en subidos/) (alto 128 px, ancho proporcional, máximo 384).

modo:
  auto      decide solo (ver abajo)
  silueta   todo lo que no es fondo queda blanco
  calado    la placa de color de fondo se vuelve transparente y lo que va encima queda blanco
  claro     solo las partes claras quedan blancas (logos con letras blancas sobre fondo de color)
  oscuro    solo las partes oscuras quedan blancas (letras negras sobre fondo claro)
"""
import csv, io, json, os, sys, time, urllib.error, urllib.request
from PIL import Image, ImageFilter
import numpy as np

OUT = "logos"
H, WMAX = 128, 384
# Wikimedia pide un User-Agent con contacto y no más de una petición a la vez, sin prisa
UA = {"User-Agent": "atv-epg-logos/1.0 (https://github.com/18deken/atv-epg) python-urllib"}
_last = {}

def fetch(url):
    host = url.split("/")[2]
    for intento in range(8):
        wait = 2.5 if ("wikimedia" in host or "imgur" in host) else 0.5
        dt = time.time() - _last.get(host, 0)
        if dt < wait: time.sleep(wait - dt)
        _last[host] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or intento == 7: raise
            ra = e.headers.get("Retry-After")
            time.sleep(min(90, float(ra) if ra and ra.isdigit() else 15 * (intento + 1)))

def to_rgba(data):
    im = Image.open(io.BytesIO(data))
    im.load()
    return im.convert("RGBA")

def lum(rgb): return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114

def border_color(a):
    b = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    return np.median(b[:, :3], axis=0), np.median(b[:, 3])

def mask_from_background(a):
    """Imagen sin transparencia: el fondo es el color de los bordes; lo que se aleja de él es el logo."""
    bg, _ = border_color(a)
    d = np.sqrt(((a[..., :3].astype(float) - bg) ** 2).sum(-1))
    return np.clip((d - 18) / 50, 0, 1)

def decide(a, alpha):
    """auto: silueta, salvo que haya una placa sólida de un color que cubra casi todo con detalles encima (calado)."""
    on = alpha > 0.5
    if on.sum() < 50: return "silueta"
    rgb = a[..., :3][on].astype(float)
    L = lum(rgb)
    # ¿hay contraste dentro del logo?
    if L.std() < 28: return "silueta"
    ys, xs = np.where(on)
    fill = on[ys.min():ys.max() + 1, xs.min():xs.max() + 1].mean()
    # color dominante
    q = (rgb // 32).astype(int); keys = q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2]
    vals, cnt = np.unique(keys, return_counts=True)
    share = cnt.max() / len(keys)
    if fill > 0.72 and share > 0.5: return "calado"
    return "silueta"

def process(a, modo):
    a = np.asarray(a).copy()
    alpha = a[..., 3].astype(float) / 255
    if alpha.min() > 0.98:                      # no trae transparencia: quitar el fondo
        alpha = mask_from_background(a)
    if modo == "auto": modo = decide(a, alpha)
    rgb = a[..., :3].astype(float)
    if modo == "silueta":
        out = alpha
    elif modo == "calado":
        on = alpha > 0.5
        q = (rgb[on] // 32).astype(int); keys = q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2]
        vals, cnt = np.unique(keys, return_counts=True)
        dom = rgb[on][keys == vals[cnt.argmax()]].mean(0)
        d = np.sqrt(((rgb - dom) ** 2).sum(-1))
        out = alpha * np.clip((d - 30) / 45, 0, 1)
    elif modo == "claro":
        out = alpha * np.clip((lum(rgb) - 140) / 70, 0, 1)
    elif modo == "oscuro":
        out = alpha * np.clip((150 - lum(rgb)) / 70, 0, 1)
    else:
        raise ValueError(modo)
    return out, modo

def save(alpha, path):
    m = Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8), "L")
    box = m.point(lambda v: 255 if v > 12 else 0).getbbox()
    if not box: raise ValueError("vacío")
    m = m.crop(box)
    w, h = m.size
    k = min(H / h, WMAX / w)
    m = m.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
    im = Image.new("RGBA", m.size, (255, 255, 255, 0)); im.putalpha(m)
    white = Image.new("RGBA", m.size, (255, 255, 255, 255)); white.putalpha(m)
    white.save(path, optimize=False)

def main():
    os.makedirs(OUT, exist_ok=True)
    hechos = json.load(open(f"{OUT}/hechos.json")) if os.path.exists(f"{OUT}/hechos.json") else {}
    ok, bad, rep = 0, [], []
    for row in csv.DictReader(open("logos.csv", encoding="utf-8")):
        n, url, modo = row["num"], row["url"].strip(), (row.get("modo") or "auto").strip()
        firma = url + "|" + modo
        if hechos.get(n, {}).get("firma") == firma and os.path.exists(f"{OUT}/{n}.png"):
            ok += 1; rep.append(f"{n}\t{row['nombre']}\t{hechos[n]['usado']}"); continue
        try:
            a = to_rgba(fetch(url))
            alpha, used = process(a, modo)
            save(alpha, f"{OUT}/{n}.png"); ok += 1
            rep.append(f"{n}\t{row['nombre']}\t{used}")
            hechos[n] = {"firma": firma, "usado": used}
        except Exception as e:
            bad.append(f"{n}\t{row['nombre']}\t{e}")
    json.dump(hechos, open(f"{OUT}/hechos.json", "w"), indent=0, sort_keys=True)
    open(f"{OUT}/reporte.txt", "w", encoding="utf-8").write("\n".join(rep) + "\n\nFALLARON:\n" + "\n".join(bad) + "\n")
    print(f"{ok} logos listos, {len(bad)} fallaron"); print("\n".join(bad))

if __name__ == "__main__":
    main()
