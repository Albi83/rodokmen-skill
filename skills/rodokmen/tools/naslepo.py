#!/usr/bin/env python3
"""Připraví zápisy ke čtení naslepo pro nezávislou kontrolu (postup a zadání: reference/kontroly.md).
Bez sítě. Do data/ zapisuje revize_fronta.json (připravené dávky). Úspěšně dokončené kontroly patří samostatně do zkontrolovano.json.

Použití:
  naslepo.py <složka> --od <commit>      zápisy přidané od daného uložení (malá kontrola)
  naslepo.py <složka> --audit <počet>    výběr zápisů přímých předků (velký audit); co už bylo
                                         v dřívější kontrole nebo čekající frontě, se vynechá (--znovu = nevynechávat)
  naslepo.py <složka> <klíč> [<klíč>…]   jen vyjmenované zápisy

Vytvoří:  <složka>/naslepo/001.jpg …     obrázky bez jmen
          <složka>/naslepo/seznam.md     číslo, druh zápisu a místo na obrázku (zlomky 0–1)
          <složka>/klic.json             číslo → klíč zápisu; kontrolor otevře AŽ po odevzdání čtení
Pořadí auditu: nejdřív zápisy s nejistým čtením „(?)“, pak od nejmladších předků (chyba dole znehodnotí celou větev).
"""
import glob, json, os, shutil, struct, subprocess, sys, tempfile

for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRUH = {"N": "narození/křest", "O": "sňatek", "Z": "úmrtí", "G": "pozemková kniha", "I": "index / rejstřík", "S": "sčítání lidu", "J": "jiný pramen"}


def data(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8-sig") as f:
        return json.load(f)


def zkontrolovano():
    """klíč zápisu → složka první kontroly, do které byl vybrán"""
    out = {}
    # starší kontroly mají záznam jen ve své složce
    for p in sorted(glob.glob(os.path.join(ROOT, "pracovni", "kontrola_*", "klic.json"))):
        with open(p, encoding="utf-8") as f:
            for k in json.load(f).values():
                out.setdefault(k, os.path.basename(os.path.dirname(p)))
    if os.path.exists(os.path.join(ROOT, "data", "zkontrolovano.json")):
        out.update(data("zkontrolovano.json"))
    return out


def predci():
    """klíč zápisu → nejnižší Kekulého číslo předka, kterého dokládá"""
    ns = {}
    with open(os.path.join(ROOT, "data", "osoby.py"), encoding="utf-8-sig") as f:
        exec(compile(f.read(), "osoby.py", "exec"), ns)
    out = {}
    for cislo, o in ns["P"].items():
        for k in o.get("r", []):
            out[k] = min(cislo, out.get(k, cislo))
    return out


def rozmer(path):
    """šířka a výška JPEG z hlavičky"""
    with open(path, "rb") as f:
        f.read(2)
        while True:
            b = f.read(1)
            while b and b != b"\xff":
                b = f.read(1)
            while b == b"\xff":
                b = f.read(1)
            if not b:
                return None
            if 0xC0 <= b[0] <= 0xCF and b[0] not in (0xC4, 0xC8, 0xCC):
                f.read(3)
                h, w = struct.unpack(">HH", f.read(4))
                return w, h
            f.seek(struct.unpack(">H", f.read(2))[0] - 2, 1)


def obrazek(klic):
    """plné rozlišení, když má stejný výřez jako obrázek pro web (jinak by neseděl rámeček)"""
    v = os.path.join(ROOT, "vyrezy", klic + ".jpg")
    z = os.path.join(ROOT, "zdroje", klic + ".jpg")
    if not os.path.exists(v):
        return z if os.path.exists(z) else None
    if os.path.exists(z):
        a, b = rozmer(v), rozmer(z)
        if a and b and abs(a[0] / a[1] - b[0] / b[1]) < 0.02 * a[0] / a[1]:
            return z
    return v


def main():
    args = sys.argv[1:]
    if args[:1] in (["-h"], ["--help"]):
        print(__doc__.strip())
        return
    if len(args) < 2 or args[0].startswith("-"):
        sys.exit(__doc__.strip())
    slozka = os.path.abspath(args[0])
    pracovni = os.path.realpath(os.path.join(ROOT, "pracovni"))
    cil = os.path.realpath(slozka)
    try:
        uvnitr_pracovni = os.path.normcase(os.path.commonpath((pracovni, cil))) == os.path.normcase(pracovni)
    except ValueError:  # například jiný disk ve Windows
        uvnitr_pracovni = False
    if not uvnitr_pracovni or os.path.normcase(cil) == os.path.normcase(pracovni):
        sys.exit("Pracovní výstup musí být v samostatné podsložce pracovni/ – mimo ni nic nezapisuji.")
    if os.path.isdir(slozka) and os.listdir(slozka):
        sys.exit(f"{slozka} není prázdná (třeba dřívější kontrola) – zvol jinou složku.")
    zaznamy = {z["klic"]: z for z in data("zaznamy.json")}
    prepisy = data("prepisy.json")
    if args[1] == "--od" and len(args) == 3:
        r = subprocess.run(["git", "-C", ROOT, "show", args[2] + ":data/zaznamy.json"], capture_output=True)
        if r.returncode:
            sys.exit("Uložení (commit) nenalezeno: " + args[2])
        stare = {z["klic"] for z in json.loads(r.stdout.decode("utf-8"))}
        klice = [k for k in zaznamy if k not in stare]
    elif args[1] == "--audit" and len(args) >= 3 and args[2].isdigit():
        hotove = set() if "--znovu" in args else set(zkontrolovano())
        fronta_p = os.path.join(ROOT, "data", "revize_fronta.json")
        if "--znovu" not in args and os.path.isfile(fronta_p):
            with open(fronta_p, encoding="utf-8") as f:
                hotove.update(json.load(f))
        cisla = predci()
        klice = sorted((k for k in cisla if k in zaznamy and k not in hotove and obrazek(k)),
                       key=lambda k: ("(?)" not in prepisy.get(k, {}).get("orig", ""), cisla[k], k))
        print(f"zbývá zkontrolovat {len(klice)} zápisů přímých předků s obrázkem, vybírám {min(len(klice), int(args[2]))}")
        klice = klice[:int(args[2])]
    else:
        klice = args[1:]
        nezname = [k for k in klice if k not in zaznamy]
        if nezname:
            sys.exit("Neznámé zápisy: " + ", ".join(nezname))
    if not klice:
        sys.exit("Není co kontrolovat.")
    boxy = data("zvyrazneni.json")
    hotovo = zkontrolovano()   # před vytvořením nové složky

    # Poškozenou nebo nečitelnou frontu nikdy nenahrazuj prázdnou: mohla by
    # obsahovat jediný záznam o dávkách, které ještě čekají na dokončení.
    fronta_path = os.path.join(ROOT, "data", "revize_fronta.json")
    if os.path.exists(fronta_path):
        try:
            with open(fronta_path, encoding="utf-8") as f:
                fronta = json.load(f)
        except (OSError, ValueError) as e:
            sys.exit(f"Nelze bezpečně načíst data/revize_fronta.json ({e}); nic jsem nezměnil.")
        if not isinstance(fronta, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in fronta.items()):
            sys.exit("data/revize_fronta.json nemá očekávaný formát; nic jsem nezměnil.")
    else:
        fronta = {}

    os.makedirs(os.path.join(slozka, "naslepo"), exist_ok=True)
    klic, radky = {}, ["| č. | druh | místo na obrázku (x0,y0,x1,y1) |", "|---|---|---|"]
    for k in klice:
        src = obrazek(k)
        if not src:
            print("bez obrázku, vynechávám:", k)
            continue
        c = f"{len(klic) + 1:03d}"
        shutil.copyfile(src, os.path.join(slozka, "naslepo", c + ".jpg"))
        klic[c] = k
        misto = "; ".join(",".join(map(str, b)) for b in boxy.get(k, {}).get("boxes", [])) or "rámeček chybí – celý obrázek"
        druh = zaznamy[k].get("druh", "")
        radky.append(f"| {c} | {DRUH.get(druh, druh or '?')} | {misto} |")
    with open(os.path.join(slozka, "naslepo", "seznam.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(radky) + "\n")
    with open(os.path.join(slozka, "klic.json"), "w", encoding="utf-8") as f:
        json.dump(klic, f, ensure_ascii=False, indent=1)
    # Příprava ke kontrole není úspěšně dokončená revize. Zápisy zůstanou v
    # frontě dokud kontrolor neuloží nezávislý přepis a porovnání.
    for k in klic.values():
        fronta.setdefault(k, os.path.relpath(slozka, ROOT))
    # Atomický zápis: při pádu zůstane původní fronta celá, nikoli napůl JSON.
    fd, docasny = tempfile.mkstemp(prefix=".revize_fronta-", suffix=".tmp", dir=os.path.dirname(fronta_path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(fronta, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(docasny, fronta_path)
    except BaseException:
        try:
            os.unlink(docasny)
        except OSError:
            pass
        raise
    print(f"připraveno {len(klic)} zápisů v {slozka}")


if __name__ == "__main__":
    main()
