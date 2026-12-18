#!/usr/bin/env python3
"""
Parte las guías XMLTV de epgshare01 en un archivo chiquito por canal para ATV+.
  site/c/<h>.json  -> {"p": [[inicio_ms, fin_ms, "título", "descripción"], ...]}   (h = sha1(id)[:16])
  site/index.json  -> [{"id": "...", "n": "nombre", "f": "archivo", "h": "..."}]
Solo guarda de hace 1 h a dentro de 30 h (la tarea corre una vez al día).
"""
import gzip, hashlib, json, os, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

BASE = "https://epgshare01.online/epgshare01/epg_ripper_{}.xml.gz"
FILES = os.environ.get("EPG_FILES", "MX1 US2 US_LOCALS1 US_SPORTS1 CA2 AR1 CL1 CO1 CR1 DO1 EC1 PA1 PE1 SV1 UY1").split()
OUT = "site"

def ts(s):
    s = (s or "").strip()
    if len(s) < 14: return 0
    dt = datetime.strptime(s[:14], "%Y%m%d%H%M%S")
    off = s[14:].strip()
    if off and off[0] in "+-" and len(off) >= 5:
        d = timedelta(hours=int(off[1:3]), minutes=int(off[3:5]))
        dt = dt - d if off[0] == "+" else dt + d
    return int(dt.replace(tzinfo=timezone.utc).timestamp() * 1000)

def h(cid): return hashlib.sha1(cid.encode("utf-8")).hexdigest()[:16]

def main():
    now = int(time.time() * 1000)
    lo, hi = now - 3600_000, now + 30 * 3600_000
    os.makedirs(OUT + "/c", exist_ok=True)
    index = {}
    progs = {}
    for f in FILES:
        url = BASE.format(f)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "atv-epg (github actions)"})
            with urllib.request.urlopen(req, timeout=300) as r, gzip.GzipFile(fileobj=r) as z:
                n_ch = n_p = 0
                for ev, el in ET.iterparse(z, events=("end",)):
                    if el.tag == "channel":
                        cid = el.get("id")
                        if cid and cid not in index:
                            dn = el.findtext("display-name") or cid
                            index[cid] = {"id": cid, "n": dn.strip(), "f": f, "h": h(cid)}
                            n_ch += 1
                        el.clear()
                    elif el.tag == "programme":
                        cid = el.get("channel"); a = ts(el.get("start")); b = ts(el.get("stop")) or a + 3600_000
                        if cid and a and b >= lo and a <= hi:
                            t = (el.findtext("title") or "").strip()
                            d = (el.findtext("desc") or "").strip()[:220]
                            progs.setdefault(cid, []).append([a, b, t, d]); n_p += 1
                        el.clear()
                print(f"{f}: {n_ch} canales, {n_p} programas", flush=True)
        except Exception as e:
            print(f"{f}: ERROR {e}", file=sys.stderr, flush=True)
    for cid, l in progs.items():
        l.sort(key=lambda p: p[0])
        with open(f"{OUT}/c/{h(cid)}.json", "w", encoding="utf-8") as o:
            json.dump({"p": l}, o, ensure_ascii=False, separators=(",", ":"))
    with open(f"{OUT}/index.json", "w", encoding="utf-8") as o:
        json.dump(sorted(index.values(), key=lambda x: x["n"].lower()), o, ensure_ascii=False, separators=(",", ":"))
    with open(f"{OUT}/index.html", "w") as o:
        o.write(f"<!doctype html><meta charset=utf-8><title>atv-epg</title><p>Guías para ATV+: {len(index)} canales, {len(progs)} con programación. Actualizado {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Datos de epgshare01.online.</p>")
    print(f"listo: {len(index)} canales en el índice, {len(progs)} archivos")
    if not progs: sys.exit(1)

if __name__ == "__main__":
    main()
