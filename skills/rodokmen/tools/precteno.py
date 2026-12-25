#!/usr/bin/env python3
"""Co z tohoto svazku už je přečtené? Offline dotaz do dat projektu, než se cokoli znovu stáhne z archivu.

Použití (z kořene projektu):
  precteno.py <svazek nebo část názvu/signatury> [snímek]
      svazek = přesné id z data/svazky.json, jinak část id, názvu (svazek) nebo popisu bez ohledu na velikost písmen
      Vypíše: hlavičku svazku, jeho zápisy z data/zaznamy.json (klíč, snímek, datum, název; výřez/zdroj/přepis),
      řádky deníku data/research_log.md (svazek nebo jeho signatura, u snímku i číslo snímku) a soubory v pracovni/.
      Kód 0 = něco nalezeno (vypsané řádky deníku projdi: řádek může snímek jen zmínit), 1 = nic, 2 = špatné použití.
      Řádky, kde snímek stojí u jiného svazku, jsou zvlášť na konci a do kódu se nepočítají.
      Snímek v názvu souboru = číslo za sn/sk, jinak první číslo za svazkem (0058_vyrez_57.jpg je snímek 58).
"""
import json, os, re, sys
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX = 10


def jload(name, default):
    p = os.path.join(ROOT, "data", name)
    try:
        return json.load(open(p, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def slovo(cislo, text):
    return re.search(rf"(?<![\w]){re.escape(cislo)}(?![\w])", text) is not None


def ma_snimek(n, text, od=0, do=None):
    """Číslo snímku jen v údaji o snímcích (sn. 12, sk. 105–107), ne kdekoli v řádku: malá čísla jsou v deníku všude.
    od, do = část řádku, ve které údaj musí stát; „zbývá“ a „asi“ se hledají i před ní."""
    do = len(text) if do is None else do
    if not n.isdigit():
        return slovo(n, text[od:do])
    for m in re.finditer(r"(?<!\w)(?:sn|sk|snímky|snímek|snímků)\.?\s", text):
        if not od <= m.start() < do:
            continue
        pred, za = text[max(0, m.start() - 15):m.start()].lower(), text[m.end():min(m.end() + 80, do)]
        if re.search(r"asi|zbýv|nečten|nepřečt|odhad|≈|~", pred) or za.lstrip()[:1] in "~≈":
            continue   # odhad nebo zbytek k hledání, ne přečtený snímek
        seg = re.sub(r"\([^)]*(\)|$)", "", za)
        seg = re.split(r"[;|]|[^\W\d_]{3,}", seg)[0]
        for a, b in re.findall(r"(\d+)(?:\s*[–-]\s*(\d+))?", seg):
            if int(a) == int(n) or (b and int(a) <= int(n) <= int(b)):
                return True
    return False


def stejny(a, b):
    a, b = (re.sub(r"(?<=\d)\s*\(.*$", "", str(x).strip()) for x in (a, b))   # „57 (str. 62)“ = snímek 57
    return a == b or (a.isdigit() and b.isdigit() and int(a) == int(b))


def signatura(s):
    return (re.search(r"sign\.\s*([^,(]+)", str(s.get("svazek", ""))) or [None, ""])[1].strip()


def snimek_souboru(zbytek):
    """Číslo snímku z cesty za označením svazku. Další čísla jsou rok, folio, strana nebo pořadí výřezu."""
    m = re.search(r"(?<![^\W_])(?:sn|sk)[ ._]?(\d+)", zbytek, re.I) or re.search(r"(\d+)", zbytek)
    return int(m[1]) if m else None


def oznaceni(i, s):
    """Jak se svazek v deníku píše: id a signatura. Signatura z pouhého čísla jen jako „sign. 12“, jinak by seděla na snímek."""
    sig = signatura(s)
    return [i] + ([f"sign. {sig}" if sig.isdigit() else sig] if sig else [])


def u_svazku(moje, text, svazky):
    """Části (od, do) řádku deníku, které patří svazku (moje = jeho označení): od něj k označení jiného svazku.
    Řádek bez jiného svazku platí celý; [] = svazek v něm není."""
    def mista(slova):
        return [m.span() for w in slova for m in re.finditer(rf"(?<!\w){re.escape(w)}(?!\w)", text, re.I)]
    vlastni = mista(moje)
    if not vlastni:
        return []
    cizi = mista({w for i, s in svazky.items() for w in oznaceni(i, s)} - set(moje))
    cizi += [m.span() for m in re.finditer(r"(?<!\w)[a-z]{2,6}_\d{3,}(?!\w)", text)]   # i svazek mimo svazky.json
    # „IX 9“ uvnitř cizí signatury „Z IX 9“ není náš svazek; cizí „IX 9“ uvnitř naší není cizí
    vlastni = [v for v in vlastni if not any(a <= v[0] and v[1] <= b and b - a > v[1] - v[0] for a, b in cizi)]
    cizi = [c for c in cizi if not any(c[0] < b and a < c[1] for a, b in vlastni)]
    if vlastni and not cizi:
        return [(0, len(text))]
    return [(a, min([c[0] for c in cizi if c[0] > a], default=len(text))) for a, _ in vlastni]


def rozdel_radky(moje, snimek, svazky):
    """Řádky deníku ke svazku (a snímku), nejnovější první: (jeho, ty, kde snímek stojí u jiného svazku)."""
    jeho, jinde = [], []
    for l, c in radky_deniku():
        casti = u_svazku(moje, l, svazky)
        if casti and (not snimek or any(ma_snimek(snimek, l, *cast) for cast in casti)):
            jeho.insert(0, radek(c))
        elif casti and ma_snimek(snimek, l):
            jinde.insert(0, radek(c))
    return jeho, jinde


def vypis_radky(radky):
    if radky:
        print("\n".join(radky[:MAX]) + (f"\n  … a {len(radky) - MAX} dalších" if len(radky) > MAX else ""))


def vypis_jinde(radky):
    if radky:
        print("  snímek stojí v řádku u jiného svazku (nepočítá se jako přečtený):")
        vypis_radky(radky)


def soubory(i, snimek):
    """Soubory v pracovni/ ke svazku (a snímku): pracovni/mza_1234/16.png i pracovni/mza_1234_16.png."""
    out = []
    for base, _, files in os.walk(os.path.join(ROOT, "pracovni")):
        for f in files:
            rel = os.path.relpath(os.path.join(base, f), ROOT).replace(os.sep, "/")
            m = re.search(re.escape(i) + r"(?!\d)(.*)", rel, re.I)
            zbytek = m and re.sub(re.escape(i) + r"(?!\d)", " ", m[1], flags=re.I)   # mza_1234/mza_1234_16.png
            if m and (not snimek or (snimek_souboru(zbytek) == int(snimek) if snimek.isdigit() else slovo(snimek, rel))):
                out.append(rel)
    return sorted(out)


def vypis_souboru(nalezene):
    for rel in nalezene[:MAX]:
        print("  soubor", rel)
    if len(nalezene) > MAX:
        print(f"  … a {len(nalezene) - MAX} dalších souborů")


def radek(c):
    return f"  # {c[1]} {c[2]}: {(c[3] + ' ' + c[4])[:120]}" + (f" → {c[6][:80]}" if c[6] else "")


def radky_deniku():
    p = os.path.join(ROOT, "data", "research_log.md")
    if not os.path.exists(p):
        return
    for l in open(p, encoding="utf-8-sig"):
        c = [x.strip() for x in l.split("|")]
        if len(c) >= 7 and re.fullmatch(r"\d+|[A-Za-z][A-Za-z0-9]*-\d+", c[1]):   # i textové ID (BA-1), jako kontrola.py
            yield l, c


def main():
    args = sys.argv[1:]
    if not 1 <= len(args) <= 2 or args[0].startswith("-"):
        print(__doc__.strip(), file=sys.stderr)
        sys.exit(2)
    hledane, snimek = args[0], (args[1].strip() if len(args) == 2 else None)
    svazky, zaz, prepisy = jload("svazky.json", {}), jload("zaznamy.json", []), jload("prepisy.json", {})
    svazky = {i: s for i, s in svazky.items() if isinstance(s, dict)}
    if hledane in svazky:
        ids = [hledane]
    else:
        h = hledane.lower()
        ids = [i for i, s in svazky.items()
               if h in i.lower() or slovo(h, str(s.get("svazek", "")).lower()) or slovo(h, str(s.get("popis", "")).lower())]
    nalezeno = False
    for i in ids:
        s = svazky[i]
        sig = signatura(s)
        print(f"svazek {i}" + (f" (sign. {sig})" if sig else "") + (f" {s.get('url')}" if s.get("url") else ""))
        nalezeno = nalezeno or not snimek   # u snímku musí něco najít i pod hlavičkou svazku
        for z in zaz:
            if z.get("svazek") != i or (snimek and not stejny(z.get("snimek", ""), snimek)):
                continue
            k = z.get("klic")
            nalezeno = True
            print(f"  {k}: snímek {z.get('snimek')}, {z.get('datum', '')}, {z.get('nazev', '')} "
                  f"[výřez {'ano' if os.path.exists(os.path.join(ROOT, 'vyrezy', f'{k}.jpg')) else 'ne'}, "
                  f"zdroj {'ano' if os.path.exists(os.path.join(ROOT, 'zdroje', f'{k}.jpg')) else 'ne'}, "
                  f"přepis {'ano' if k in prepisy else 'ne'}]")
        rows, jinde = rozdel_radky(oznaceni(i, s), snimek, svazky)
        vypis_radky(rows)
        nalezeno = nalezeno or bool(rows)
        obrazky = soubory(i, snimek)
        nalezeno = nalezeno or bool(obrazky)
        vypis_souboru(obrazky)
        vypis_jinde(jinde)
    if not ids:   # svazek ještě není v svazky.json (rejstřík, kniha jen listovaná): aspoň deník a soubory
        rows, jinde = rozdel_radky([hledane], snimek, svazky)
        print(f"svazek „{hledane}“ není v data/svazky.json" + ("; deník:" if rows else ", ani v deníku nic"))
        vypis_radky(rows)
        obrazky = soubory(hledane, snimek)
        vypis_souboru(obrazky)
        vypis_jinde(jinde)
        nalezeno = bool(rows or obrazky)
    sys.exit(0 if nalezeno else 1)


if __name__ == "__main__":
    main()
