#!/usr/bin/env python3
"""Stará mapa celé obce pod výřezy domů: II. vojenské mapování (1836–1852) na straně „tehdy“ mapy obce.

Spuštění z kořene projektu (síť jde přes brzdu tools/slusne.py):
  python -I -X utf8 tools/stara_mapa.py              -> stáhne jen chybějící obce, přepíše seznam
  python -I -X utf8 tools/stara_mapa.py --znovu      -> stáhne všechny obce znovu
  python -I -X utf8 tools/stara_mapa.py <slug obce>  -> jen jedna obec (např. stare-mesto), vždy znovu

Pro každou obec, která má na webu dům s výřezem a kontrolními body (web/src/data/site.json, mapa.georef), stáhne
z CENIA jeden obrázek II. vojenského mapování (WMS gis.cenia.cz, „žádné podmínky neplatí“) přes okolí všech výřezů
a uloží:
  web/public/mapa/stara/<slug>.webp     – obrázek (obdélník v S-JTSK, sever nahoře)
  web/src/data/stara_mapa.json          – seznam pro web: slug -> obrázek, rozměry a tři rohy ve WGS84
Web obrázek umístí stejně jako výřezy: afinně podle tří rohů (src/scripts/mapa.ts). Služba má jen S-JTSK
(EPSG:5514), proto převod WGS84 <-> S-JTSK níže (Křovák, Helmert podle ČÚZK; ověřeno na adresních bodech RÚIAN,
odchylka pod 1 m). Když se domy obce změní, spusť nástroj pro tu obec znovu.
"""
import glob, json, math, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path

import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import slusne  # noqa: E402,F401 – brzda (tools/slusne.py)

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
SITE = WEB / "src" / "data" / "site.json"
VYSTUP = WEB / "public" / "mapa" / "stara"
SEZNAM = WEB / "src" / "data" / "stara_mapa.json"
WMS = ("https://gis.cenia.cz/mapcache/II_vojenske_mapovani/wms?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap"
       "&LAYERS=II_vojenske_mapovani&STYLES=&SRS=EPSG:5514&FORMAT=image/jpeg&BBOX={bbox}&WIDTH={w}&HEIGHT={h}")
M_PX = 4.0          # metrů na pixel: nejjemnější úroveň služby (1 : 14 287) má asi 4 m
OKRAJ = 0.2         # okolí navíc ke všem výřezům obce (podíl rozměru), aspoň MIN_OKRAJ metrů
MIN_OKRAJ = 1500.0
DIL = 2000          # největší strana jednoho dotazu WMS v pixelech (větší obrázek se skládá z dílů)
ROHY = ("levý horní roh", "pravý horní roh", "levý dolní roh", "pravý dolní roh")

# --- WGS84 <-> S-JTSK (EPSG:5514) -------------------------------------------------------------------------------

def _bessel(lat, lon, h=400.0):
    """WGS84 -> zeměpisné souřadnice na Besselově elipsoidu (sedmiprvková Helmertova transformace)."""
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    B, L = math.radians(lat), math.radians(lon)
    N = a / math.sqrt(1 - e2 * math.sin(B) ** 2)
    x = (N + h) * math.cos(B) * math.cos(L)
    y = (N + h) * math.cos(B) * math.sin(L)
    z = (N * (1 - e2) + h) * math.sin(B)
    dx, dy, dz, m = -570.69, -85.69, -462.84, -3.543e-6
    wx, wy, wz = (math.radians(v / 3600) for v in (4.99821, 1.58676, 5.2611))
    xn = dx + (1 + m) * (x + wz * y - wy * z)
    yn = dy + (1 + m) * (-wz * x + y + wx * z)
    zn = dz + (1 + m) * (wy * x - wx * y + z)
    a, f = 6377397.15508, 1 / 299.152812853
    e2 = f * (2 - f)
    p = math.hypot(xn, yn)
    B = math.atan2(zn, p * (1 - e2))
    for _ in range(10):
        N = a / math.sqrt(1 - e2 * math.sin(B) ** 2)
        B = math.atan2(zn, p * (1 - e2 * N / (N + p / math.cos(B) - N)))
    return B, math.atan2(yn, xn)


def do_jtsk(lat, lon):
    """WGS84 (stupně) -> S-JTSK jako EPSG:5514 (x na východ, y na sever, obojí záporné)."""
    B, L = _bessel(lat, lon)
    e, n, ro0 = 0.081696831215303, 0.97992470462083, 12310230.12797036
    sinUQ, cosUQ, sinVQ, cosVQ = 0.863499969506341, 0.504348889819882, 0.420215144586493, 0.907424504992097
    alfa, k = 1.000597498371542, 1.003419163966575
    t = (1 - e * math.sin(B)) / (1 + e * math.sin(B))
    t = (1 + math.sin(B)) ** 2 / (1 - math.sin(B) ** 2) * math.exp(e * math.log(t))
    t = k * k * math.exp(alfa * math.log(t))
    sinU = (t - 1) / (t + 1)
    cosU = math.sqrt(1 - sinU ** 2)
    V = alfa * L
    cosDV = cosVQ * math.cos(V) + sinVQ * math.sin(V)
    sinDV = sinVQ * math.cos(V) - cosVQ * math.sin(V)
    sinS = sinUQ * sinU + cosUQ * cosU * cosDV
    cosS = math.sqrt(1 - sinS ** 2)
    sinD = sinDV * cosU / cosS
    eps = n * math.atan(sinD / math.sqrt(1 - sinD ** 2))
    ro = ro0 * math.exp(-n * math.log((1 + sinS) / cosS))
    return -ro * math.sin(eps), -ro * math.cos(eps)


def z_jtsk(x, y):
    """EPSG:5514 -> WGS84 (lat, lon) obrácením do_jtsk Newtonovou metodou (na milimetry)."""
    lat, lon = 49.8, 15.5
    for _ in range(20):
        fx, fy = do_jtsk(lat, lon)
        d = 1e-5
        ax, ay = do_jtsk(lat + d, lon)
        bx, by = do_jtsk(lat, lon + d)
        j = [[(ax - fx) / d, (bx - fx) / d], [(ay - fy) / d, (by - fy) / d]]
        det = j[0][0] * j[1][1] - j[0][1] * j[1][0]
        rx, ry = x - fx, y - fy
        lat += (j[1][1] * rx - j[0][1] * ry) / det
        lon += (-j[1][0] * rx + j[0][0] * ry) / det
        if abs(rx) + abs(ry) < 0.001:
            break
    return lat, lon

# --- obce a rámec ------------------------------------------------------------------------------------------------

def obce(site):
    """slug obce -> rohy všech výřezů jejích domů (WGS84)."""
    out = {}
    for d in site["houses"]["domy"]:
        m = d.get("mapa") or {}
        if not (m.get("obrazek") and m.get("georef") and d.get("place")):
            continue
        body = {b["co"]: b for b in m["georef"]["body"]}
        tl, tr, bl = body[ROHY[0]], body[ROHY[1]], body[ROHY[2]]
        br = (tr["lat"] + bl["lat"] - tl["lat"], tr["lon"] + bl["lon"] - tl["lon"])
        out.setdefault(d["place"], []).extend([(tl["lat"], tl["lon"]), (tr["lat"], tr["lon"]), (bl["lat"], bl["lon"]), br])
    return out


def ramec(rohy):
    """Obdélník v S-JTSK přes všechny výřezy s okolím, zarovnaný na celé pixely M_PX: (xmin, ymin, xmax, ymax)."""
    xy = [do_jtsk(lat, lon) for lat, lon in rohy]
    xs, ys = [p[0] for p in xy], [p[1] for p in xy]
    ox = max(MIN_OKRAJ, OKRAJ * (max(xs) - min(xs)))
    oy = max(MIN_OKRAJ, OKRAJ * (max(ys) - min(ys)))
    zaokr = lambda v, nahoru: (math.ceil if nahoru else math.floor)(v / M_PX) * M_PX
    return zaokr(min(xs) - ox, False), zaokr(min(ys) - oy, False), zaokr(max(xs) + ox, True), zaokr(max(ys) + oy, True)


def rohy_wgs(r):
    """Levý horní, pravý horní a levý dolní roh obrázku ve WGS84 (pro afinní umístění na webu)."""
    xmin, ymin, xmax, ymax = r
    return {k: [round(v, 7) for v in z_jtsk(x, y)] for k, (x, y) in
            {"tl": (xmin, ymax), "tr": (xmax, ymax), "bl": (xmin, ymin)}.items()}

# --- stažení -----------------------------------------------------------------------------------------------------

def magick():
    m = shutil.which("magick") or next(iter(sorted(glob.glob(r"C:\Program Files\ImageMagick*\magick.exe"))), None)
    if not m:
        sys.exit("Chybí ImageMagick (příkaz magick).")
    return m


def stahni(m, r, cil):
    xmin, ymin, xmax, ymax = r
    W, H = round((xmax - xmin) / M_PX), round((ymax - ymin) / M_PX)
    with tempfile.TemporaryDirectory() as tmp:
        radky = []
        for i, y0 in enumerate(range(0, H, DIL)):
            dily = []
            for j, x0 in enumerate(range(0, W, DIL)):
                w, h = min(DIL, W - x0), min(DIL, H - y0)
                bbox = f"{xmin + x0 * M_PX},{ymax - (y0 + h) * M_PX},{xmin + (x0 + w) * M_PX},{ymax - y0 * M_PX}"
                req = urllib.request.Request(WMS.format(bbox=bbox, w=w, h=h), headers={"User-Agent": slusne.UA})
                data = urllib.request.urlopen(req, timeout=120).read()
                if not data.startswith(b"\xff\xd8"):
                    sys.exit(f"CENIA nevrátila obrázek: {data[:200]!r}")
                p = Path(tmp) / f"d{i}_{j}.jpg"
                p.write_bytes(data)
                dily.append(str(p))
            radek = Path(tmp) / f"r{i}.png"
            subprocess.run([m, *dily, "+append", str(radek)], check=True)
            radky.append(str(radek))
        cil.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([m, *radky, "-append", "-strip", "-quality", "58", str(cil)], check=True)
    return W, H


def main(argv):
    znovu = "--znovu" in argv
    jen = [a for a in argv if not a.startswith("--")]
    site = json.loads(SITE.read_text(encoding="utf-8"))
    seznam = json.loads(SEZNAM.read_text(encoding="utf-8")) if SEZNAM.exists() else {}
    vsechny = obce(site)
    if jen and jen[0] not in vsechny:
        sys.exit(f"Obec {jen[0]} nemá dům s výřezem a kontrolními body. Obce: {', '.join(vsechny)}")
    m = magick()
    nove = {"zdroj": "II. vojenské mapování (1836–1852)", "obce": {}}
    for slug, rohy in vsechny.items():
        r = ramec(rohy)
        cil = VYSTUP / f"{slug}.webp"
        stary = seznam.get("obce", {}).get(slug)
        if stary and cil.exists() and stary.get("jtsk") == list(r) and not znovu and (not jen or slug not in jen):
            nove["obce"][slug] = stary
            continue
        if jen and slug not in jen:
            if stary:
                nove["obce"][slug] = stary
            continue
        W, H = stahni(m, r, cil)
        nove["obce"][slug] = {"img": f"/mapa/stara/{slug}.webp", "w": W, "h": H, **rohy_wgs(r), "jtsk": list(r)}
        print(f"{slug}: {W} × {H} px, {cil.stat().st_size // 1024} kB")
    SEZNAM.write_text(json.dumps(nove, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Seznam: {SEZNAM.relative_to(ROOT)} ({len(nove['obce'])} obcí)")


if __name__ == "__main__":
    main(sys.argv[1:])
