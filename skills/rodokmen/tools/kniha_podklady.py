#!/usr/bin/env python3
"""Mapové podklady pro tištěnou knihu (reference/kniha.md): stará mapa domovské obce každého rodu, reliéf kraje,
řeky a města. kniha.py je čte z kniha/podklady/; bez nich kniha vyjde taky, jen bez map.

Použití (z kořene projektu, přes brzdu, jde to na síť):
  python3 -I tools/slusne.py tools/kniha_podklady.py [<varianta>]

Co stáhne (stažené se podruhé nestahuje; nové stažení = smazat soubor):
  kniha/podklady/stara/<obec>.jpg + stara.json  II. vojenské mapování 1836–1852 (CENIA WMS, jako stara_mapa.py),
                                                ~3000 × 1950 px při 1,13 m/px kolem středu obce
  kniha/podklady/domy/<dům>.jpg                 výřez kolem domu z data/domy.json (lat/lon), 0,5 m/px
  kniha/podklady/relief.jpg + relief.json       stínovaný reliéf (Mapzen/AWS Terrain Tiles) ve tvaru mapové strany
  kniha/podklady/osm.json                       řeky a města (© přispěvatelé OpenStreetMap, ODbL), zjednodušené

Domovská obec rodu = nejčastější obec narození v jeho mužské linii (kniha.domovy_rodu). Dva rody ze stejné obce
dostanou různé výřezy: druhý má střed na svém domě (jinak posunutý), aby se jeden výřez v knize neopakoval.
"""
import io, json, math, os, sys, time, urllib.error, urllib.parse, urllib.request

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import slusne  # noqa: E402,F401  brzda pro urllib (tools/slusne.py)
import kniha  # noqa: E402
import stara_mapa  # noqa: E402

UA = {"User-Agent": slusne.UA}
OUT = os.path.join(kniha.KN, "podklady")
Z = 11
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter")


def stahni(url, data=None, timeout=120):
    req = urllib.request.Request(url, data=data, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read()


def vyrez(x, y, w, h, px, cil):
    """Výřez II. vojenského mapování se středem v S-JTSK (x, y): w × h px po px metrech (po dílech jako stara_mapa)."""
    from pathlib import Path
    stara_mapa.M_PX = px
    r = (x - w * px / 2, y - h * px / 2, x + w * px / 2, y + h * px / 2)
    stara_mapa.stahni(stara_mapa.magick(), r, Path(cil))


def stare_mapy(kn):
    """Otvíráky rodů: ~3000 px při 1,13 m/px (služba sama končí kolem 4 m/px, větší rozlišení jen zjemní tisk)."""
    os.makedirs(os.path.join(OUT, "stara"), exist_ok=True)
    meta_p = os.path.join(OUT, "stara.json")
    meta = kniha.jload(meta_p, {})
    for k, d in kniha.domovy_rodu(kn).items():
        cil = os.path.join(OUT, "stara", d["slug"] + ".jpg")
        if os.path.exists(cil) and meta.get(d["slug"], {}).get("w") == kniha.STARA_W:
            continue
        x, y = stara_mapa.do_jtsk(d["lat"], d["lon"])
        x, y = x + d["posun"][0], y + d["posun"][1]
        vyrez(x, y, kniha.STARA_W, kniha.STARA_H, d["px"], cil)
        meta[d["slug"]] = dict(obec=d["obec"], x=x, y=y, px=d["px"], w=kniha.STARA_W, h=kniha.STARA_H)
        json.dump(meta, open(meta_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"  stará mapa: {d['obec']} → stara/{d['slug']}.jpg")


def domy(kn):
    """Dům z data/domy.json s lat/lon: vlastní výřez 1600 × 900 px po 0,5 m, dům uprostřed."""
    os.makedirs(os.path.join(OUT, "domy"), exist_ok=True)
    for dm in kniha.jload(os.path.join(kniha.ROOT, "data", "domy.json"), {}).get("domy", []):
        if not (dm.get("lat") and dm.get("lon") and dm.get("id")):
            continue
        if not any(kn.kanon(x.get("k", 0)) in kn.mnoz for x in dm.get("lidi", [])):
            continue
        cil = os.path.join(OUT, "domy", kniha.slug(str(dm["id"])) + ".jpg")
        if os.path.exists(cil):
            continue
        x, y = stara_mapa.do_jtsk(dm["lat"], dm["lon"])
        vyrez(x, y, 1600, 900, 0.5, cil)
        print(f"  dům: {dm.get('obec')} čp. {dm.get('cp')} → domy/{os.path.basename(cil)}")


def ramec(kn):
    """Výřez mapové strany v dlaždicových souřadnicích (z=11): obce nahoře, dole místo na text, poměr strany."""
    body = kniha.body_mapy(kn)
    if len(body) < 2:
        return None
    xs = [kniha.merc(b["lon"], b["lat"], Z)[0] for b in body.values()]
    ys = [kniha.merc(b["lon"], b["lat"], Z)[1] for b in body.values()]
    cx0, cx1, cy0, cy1 = min(xs), max(xs), min(ys), max(ys)
    A = kniha.MAPA_W / kniha.MAPA_H
    lat = sum(b["lat"] for b in body.values()) / len(body)
    H = max((cy1 - cy0) / 0.56, (cx1 - cx0) / 0.80 / A,
            kniha.MAPA_MIN_KM / (40075.017 * math.cos(math.radians(lat)) / 2 ** Z))
    W = H * A
    x0 = (cx0 + cx1) / 2 - W / 2
    y0 = cy0 - 0.10 * H
    return x0, y0, x0 + W, y0 + H


def relief(kn):
    if os.path.exists(os.path.join(OUT, "relief.json")):
        return
    import numpy as np
    from PIL import Image
    r = ramec(kn)
    if not r:
        return
    x0, y0, x1, y1 = r
    if (x1 - x0) * (y1 - y0) > 600:   # obec za mořem: tisíce dlaždic a na mapě stejně nic nepoznáš
        print("  reliéf: obce jsou příliš daleko od sebe, mapa v knize bude bez něj")
        return
    tiles = {}
    for tx in range(int(x0), int(x1) + 1):
        for ty in range(int(y0), int(y1) + 1):
            raw = stahni(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{tx}/{ty}.png", timeout=60)
            tiles[(tx, ty)] = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB")).astype(np.float64)
    cols, rows = range(int(x0), int(x1) + 1), range(int(y0), int(y1) + 1)
    mos = np.vstack([np.hstack([tiles[(tx, ty)] for tx in cols]) for ty in rows])
    elev = mos[..., 0] * 256 + mos[..., 1] + mos[..., 2] / 256 - 32768
    ox, oy = (x0 - int(x0)) * 256, (y0 - int(y0)) * 256
    elev = elev[int(oy):int(oy + (y1 - y0) * 256), int(ox):int(ox + (x1 - x0) * 256)]
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * ((y0 + y1) / 2) / 2 ** Z))))
    res = 40075016.7 * math.cos(math.radians(lat)) / 2 ** Z / 256
    gy, gx = np.gradient(elev)
    slope = np.arctan(np.hypot(gx, gy) / res * 2.4)
    aspect = np.arctan2(-gx, gy)
    az, alt = math.radians(315), math.radians(42)
    hs = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect), 0, 1)
    hs = np.clip((hs - 0.35) / 0.65, 0, 1)   # světlý papír, stíny jen do teplé šedi
    papir, stin = np.array([246, 242, 233.0]), np.array([186, 175, 154.0])
    rgb = stin + (papir - stin) * hs[..., None]
    img = Image.fromarray(rgb.astype(np.uint8)).resize((int(elev.shape[1] * 1.5), int(elev.shape[0] * 1.5)),
                                                       Image.LANCZOS)
    img.save(os.path.join(OUT, "relief.jpg"), quality=82)
    json.dump({"z": Z, "x0": x0, "y0": y0, "x1": x1, "y1": y1}, open(os.path.join(OUT, "relief.json"), "w"), indent=1)
    print(f"  reliéf: {img.size[0]} × {img.size[1]} px")


def osm(kn):
    p = os.path.join(OUT, "osm.json")
    if os.path.exists(p) or not os.path.exists(os.path.join(OUT, "relief.json")):
        return
    r = json.load(open(os.path.join(OUT, "relief.json")))
    lon0, lat1 = kniha.zmerc(r["x0"], r["y0"], r["z"])
    lon1, lat0 = kniha.zmerc(r["x1"], r["y1"], r["z"])
    q = (f'[out:json][timeout:90];(way["waterway"="river"]({lat0},{lon0},{lat1},{lon1});'
         f'node["place"~"^(town|city)$"]({lat0},{lon0},{lat1},{lon1}););out geom;')
    d = None
    for url in OVERPASS:   # hlavní server bývá přetížený (502/504): jeden pokus na každém
        try:
            d = json.loads(stahni(url, urllib.parse.urlencode({"data": q}).encode()))
            break
        except (urllib.error.URLError, ValueError, OSError) as e:
            print(f"  Overpass {url}: {getattr(e, 'code', '') or type(e).__name__}")
            time.sleep(5)
    if d is None:
        print("  Řeky a města se nepodařilo stáhnout; mapa bude bez nich. Zkus to později znovu.")
        return
    reky, mesta = [], []
    for el in d.get("elements", []):
        if el["type"] == "way" and el.get("geometry"):
            pts, last = [], None
            for g in el["geometry"]:   # zjednodušení: bod nejdřív po ~120 m
                if last is None or kniha.km((g["lon"], g["lat"]), last) > 0.12:
                    pts.append([round(g["lon"], 5), round(g["lat"], 5)])
                    last = (g["lon"], g["lat"])
            reky.append({"jmeno": el.get("tags", {}).get("name", ""), "body": pts})
        elif el["type"] == "node":
            mesta.append({"jmeno": el["tags"].get("name", ""), "druh": el["tags"]["place"],
                          "lat": round(el["lat"], 5), "lon": round(el["lon"], 5)})
    json.dump({"reky": reky, "mesta": mesta, "zdroj": "© OpenStreetMap contributors, ODbL"},
              open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"  OSM: {len(reky)} úseků řek, {len(mesta)} měst")


def main():
    konf = kniha.nacti_konfig()
    vid = sys.argv[1] if len(sys.argv) > 1 else next(iter(konf["varianty"]))
    d = kniha.nacti(konf)
    kn = kniha.Kniha(vid, d, kniha.Jazyk(konf.get("jazyk", "cs"), konf["jazyk_dat"], konf["informatori"]))
    os.makedirs(OUT, exist_ok=True)
    stare_mapy(kn)
    domy(kn)
    relief(kn)
    osm(kn)
    print(f"Hotovo: {OUT}")


if __name__ == "__main__":
    main()
