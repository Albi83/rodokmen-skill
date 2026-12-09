#!/usr/bin/env python3
"""Dnešní letecký snímek ke každému výřezu mapy domu: posuvník „1836 / dnes“ v kartě domu na stránce obce.

Spuštění z kořene projektu (síť jde přes brzdu tools/slusne.py, ČÚZK 1 dotaz za 2 s):
  python -I -X utf8 tools/dnes_domy.py            -> stáhne jen chybějící snímky, přepíše seznam
  python -I -X utf8 tools/dnes_domy.py --znovu    -> stáhne všechny znovu (nový letecký snímek ČÚZK)
  python -I -X utf8 tools/dnes_domy.py <id domu>  -> jen jeden dům (např. stare-mesto-57), vždy znovu

Pro každý dům v data/domy.json s výřezem (mapa.obrazek) a kontrolními body (mapa.georef, rohy výřezu) stáhne
z ČÚZK (ORTOFOTO_WM, otevřená data CC BY 4.0, uvádět „ČÚZK, rok“) letecký snímek okolí, natočí a ořízne ho
na přesně stejný rámec jako výřez (ImageMagick, afinní převod ze tří rohů) a uloží:
  web/public/domy/dnes/<jméno výřezu>.jpg   – snímek ve velikosti výřezu
  data/dnes_domy.json                       – seznam pro web (export_web.py ho přidá do site.json k domům): id domu -> obrázek, jeho rozměry a poloha domu (zlomky 0–1)
Když se výřez nebo kontrolní body domu změní, spusť nástroj pro ten dům znovu.
"""
import glob, json, math, os, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path

import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import slusne  # noqa: E402,F401 – brzda (tools/slusne.py)

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
VYSTUP = WEB / "public" / "domy" / "dnes"
SEZNAM = ROOT / "data" / "dnes_domy.json"
SLUZBA = "https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO_WM/MapServer/export"
ZDROJ = f"ČÚZK, {__import__('datetime').date.today().year}"          # rok aktuálnosti snímku, jak chtějí podmínky ČÚZK
OKRAJ = 0.08                  # kolik okolí stáhnout navíc (podíl rámce)
ROHY = ("levý horní roh", "pravý horní roh", "levý dolní roh")


def merkator(lat, lon):
    r = 6378137.0
    return r * math.radians(lon), r * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def rozmery_rohu(body):
    """Šířka a výška výřezu v pixelech podle rohů (pravý horní x, levý dolní y)."""
    b = {x["co"]: x for x in body}
    return b["pravý horní roh"]["px"][0], b["levý dolní roh"]["px"][1]


def ramec(body, w, h):
    """Stahovaný výřez (bbox v EPSG:3857), jeho velikost v pixelech a tři páry bodů (stažený snímek -> výřez w×h)."""
    b = {x["co"]: x for x in body}
    tl, tr, bl = (merkator(b[k]["lat"], b[k]["lon"]) for k in ROHY)
    br = (tr[0] + bl[0] - tl[0], tr[1] + bl[1] - tl[1])
    xs, ys = [p[0] for p in (tl, tr, bl, br)], [p[1] for p in (tl, tr, bl, br)]
    mx, my = (max(xs) - min(xs)) * OKRAJ, (max(ys) - min(ys)) * OKRAJ
    box = (min(xs) - mx, min(ys) - my, max(xs) + mx, max(ys) + my)
    res = math.dist(tl, tr) / w                                  # metry (Web Mercator) na pixel výřezu
    W, H = round((box[2] - box[0]) / res), round((box[3] - box[1]) / res)
    px = lambda p: ((p[0] - box[0]) / (box[2] - box[0]) * W, (box[3] - p[1]) / (box[3] - box[1]) * H)
    return box, (W, H), [(px(tl), (0, 0)), (px(tr), (w, 0)), (px(bl), (0, h))]


def bod_domu(body):
    """Dům (dnešní adresní bod) jako zlomky šířky a výšky výřezu, nebo None, když dům bod nemá."""
    w, h = rozmery_rohu(body)
    d = next((x for x in body if x["co"].startswith("dům")), None)
    return None if d is None else [round(d["px"][0] / w, 4), round(d["px"][1] / h, 4)]


def magick():
    m = shutil.which("magick") or next(iter(sorted(glob.glob(r"C:\Program Files\ImageMagick*\magick.exe"))), None)
    if not m:
        sys.exit("Chybí ImageMagick (příkaz magick).")
    return m


def velikost(m, soubor):
    out = subprocess.run([m, "identify", "-format", "%w %h", str(soubor)], capture_output=True, text=True, check=True)
    return tuple(int(x) for x in out.stdout.split())


def stahni_a_zarovnej(m, body, obrazek, cil):
    w, h = velikost(m, obrazek)
    cw, ch = rozmery_rohu(body)                      # rohy jsou v pixelech výřezu; kdyby se obrázek zmenšil, přepočti
    sx, sy = w / cw, h / ch
    box, (W, H), pary = ramec(body, cw, ch)
    url = (f"{SLUZBA}?bbox={box[0]:.2f},{box[1]:.2f},{box[2]:.2f},{box[3]:.2f}&bboxSR=3857&imageSR=3857"
           f"&size={round(W * sx)},{round(H * sy)}&format=jpg&f=image")
    with tempfile.TemporaryDirectory() as tmp:
        surovy = Path(tmp) / "surovy.jpg"
        with urllib.request.urlopen(url, timeout=90) as r:
            data = r.read()
        if not data.startswith(b"\xff\xd8"):
            raise RuntimeError(f"ČÚZK nevrátil obrázek: {data[:200]!r}")
        surovy.write_bytes(data)
        args = " ".join(f"{a[0] * sx:.2f},{a[1] * sy:.2f} {b[0] * sx:.2f},{b[1] * sy:.2f}" for a, b in pary)
        cil.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([m, str(surovy), "-virtual-pixel", "edge", "-define", f"distort:viewport={w}x{h}+0+0",
                        "-distort", "Affine", args, "+repage", "-strip", "-interlace", "Plane", "-quality", "80", str(cil)],
                       check=True)


def main(argv):
    znovu = "--znovu" in argv
    jen = next((a for a in argv if not a.startswith("--")), None)
    domy = json.loads((ROOT / "data" / "domy.json").read_text(encoding="utf-8"))["domy"]
    m = magick()
    seznam = {"zdroj": ZDROJ, "domy": {}}
    for d in domy:
        mapa = d.get("mapa") or {}
        g = mapa.get("georef")
        if not (g and mapa.get("obrazek")):
            continue
        obrazek = WEB / "public" / mapa["obrazek"].lstrip("/")
        cil = VYSTUP / obrazek.name
        if (jen and d["id"] == jen) or (not jen and (znovu or not cil.exists())):
            stahni_a_zarovnej(m, g["body"], obrazek, cil)
            print(f"{d['id']}: {cil.relative_to(ROOT)}")
        if cil.exists():
            w, h = velikost(m, obrazek)
            seznam["domy"][d["id"]] = {"img": "/domy/dnes/" + cil.name, "w": w, "h": h, "dum": bod_domu(g["body"])}
    SEZNAM.write_text(json.dumps(seznam, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(seznam['domy'])} domů se snímkem dneška -> {SEZNAM.relative_to(ROOT)}")


if __name__ == "__main__":
    main(sys.argv[1:])
