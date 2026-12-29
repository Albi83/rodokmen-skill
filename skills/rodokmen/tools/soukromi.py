#!/usr/bin/env python3
"""Ochrana soukromí na jednom místě: kdo žije, kdo zemřel nedávno a co o něm smí na veřejný web.

Pravidla používá graf.py, export_web.py, kontrola.py a ged_export.py. Skrývá se už při výrobě dat (site.json, texty,
obrázky), ne až při vykreslení stránky. V soukromé databázi smí být kdokoli, i když nevíme, zda žije.

Stav života:  zije     – výslovně potvrzeno
              zemrel   – úmrtí je zapsané (i bez data), nebo od narození uplynulo víc než NAROZENI_LET let
              neznamo  – nic z toho nevíme; na webu se chrání stejně jako žijící
Úroveň:       skryt    – žije nebo neznámo: předek jen jméno a rok narození, ostatní vůbec ne („Žijící osoba“)
              omezeny  – zemřel před méně než UMRTI_LET lety: jen jméno a roky
              plny     – bez omezení
Nastavení ve web.json (nepovinné): "soukromi": {"narozeni_let": 110, "umrti_let": 30, "povolit": [8, "O0012"]}
– povolit = osoby (číslo v osoby.py nebo ID v graf.json), u kterých rodina se zveřejněním souhlasila; žijící osoby
  kromě přímých předků zůstávají skryté i tak.
– "nahradit": {"Petra a Evy": "obou dětí"} = přesný text → náhrada jen ve veřejných datech; na místa, která stroj nepozná
  (samotná křestní jména žijících).
– "vynechat": ["denik.md", "dotazy.md"] = pracovní texty, které se na veřejný web nedají vůbec.
"""
import datetime, re, unicodedata

NAROZENI_LET = 110
UMRTI_LET = 30
LHUTY_MATRIK = {"N": 100, "O": 75, "Z": 75}   # zápisy mladší než lhůta archivu
ZIJICI = "Žijící osoba"
POZNAMKA = "Žijící – údaje jen základní."
ROK = re.compile(r"\b(1[4-9]\d\d|20\d\d)\b")


def nastaveni(cfg):
    s = (cfg or {}).get("soukromi") or {}
    return dict(narozeni=int(s.get("narozeni_let", NAROZENI_LET)), umrti=int(s.get("umrti_let", UMRTI_LET)),
                povolit=set(map(str, s.get("povolit", []))), nahradit=dict(s.get("nahradit") or {}), vynechat=set(s.get("vynechat") or []))


def roky(y="", f=()):
    """(rok narození, rok úmrtí, zemřel?) z pole y („1850 – 1910“, „* 1931“, „† 1930“) a faktů „* …“, „† …“."""
    y = (y or "").strip()
    nar = umr = None
    zemrel = False
    for x in f or ():
        if not isinstance(x, str):
            continue
        r = ROK.findall(re.sub(r"\(.*?\)", "", x))
        if x.startswith("*") and r and nar is None:
            nar = int(r[0])
        if x.startswith("†"):
            zemrel, umr = True, umr or (int(r[0]) if r else None)
    if "†" in y:
        hlava, _, konec = y.partition("†")
    elif y.startswith("*"):   # „* 1950–1955“ je rozmezí narození, ne úmrtí
        hlava, konec = y, ""
    else:
        hlava, _, konec = re.sub(r"\s-\s|(?<=\d)-(?=\d)", "–", y).partition("–")
    h, k = ROK.findall(hlava), ROK.findall(konec)
    if h and nar is None:
        nar = int(h[0])
    if "†" in y or k and not re.search(r"\bpo\b", konec):
        zemrel, umr = True, umr or (int(k[-1]) if k else None)
    return nar, umr, zemrel


def stav_zivota(nar=None, zemrel=False, zije=None, letos=None, limit=NAROZENI_LET):
    letos = letos or datetime.date.today().year
    if zije in (True, "zije"):
        return "zije"
    if zemrel or zije in (False, "zemrel"):
        return "zemrel"
    return "zemrel" if nar is not None and letos - nar > limit else "neznamo"


def uroven(stav, umr=None, nar=None, letos=None, n=None):
    n, letos = n or nastaveni({}), letos or datetime.date.today().year
    if stav != "zemrel":
        return "skryt"
    if umr is not None:
        return "omezeny" if letos - umr < n["umrti"] else "plny"
    return "omezeny" if nar is None or letos - nar <= n["narozeni"] else "plny"   # zemřel, ale nevíme kdy


def zije_podle_textu(t, nar, n, letos=None):
    """„Žijící“ v poznámce. U člověka narozeného dávno je to údaj z matriky („dcera žijícího Jana“), ne dnešní stav."""
    letos = letos or datetime.date.today().year
    return True if re.search(r"Žij[íú]c", t or "") and not (nar and letos - nar > n["narozeni"]) else None


def predek(k, p, n, letos=None, odhad=None):
    """Úroveň ochrany přímého předka z osoby.py. odhad = nejpozdější možný rok narození podle dětí."""
    nar, umr, zemrel = roky(p.get("y"), p.get("f"))
    zije = zije_podle_textu(p.get("note"), nar or odhad, n, letos)
    st = stav_zivota(nar if nar is not None else odhad, zemrel, zije, letos, n["narozeni"])
    u = uroven(st, umr, nar if nar is not None else odhad, letos, n)
    return "plny" if u == "omezeny" and str(k) in n["povolit"] else u


VLASTNI_UMRTI = re.compile(r"^\s*(?:\*|[Nn]arozen\w*)((?:(?!otec|matk|manžel|syn |dcer)[^;])*?)(?:†|zemřel\w*)\s*(?:asi |kolem |před |leden |v )?[\d.\s]*?(1[4-9]\d\d|20\d\d)")


def bocni(x, n, rok_predka=None, letos=None):
    """Úroveň ochrany zápisu ze SIDE. Rozhoduje jméno („Jana Nová (* 1952)“); z popisu jen začátek o osobě samé, protože další
    roky a „zemřel“ v něm bývají o rodičích či manželovi. Bez roku podle předka, u kterého je zapsaný (až o 45 let mladší)."""
    jm, t = str(x.get("n", "")), str(x.get("t", ""))
    r = [int(v) for v in ROK.findall(jm)]
    m = VLASTNI_UMRTI.search(t)
    umr = r[-1] if len(r) > 1 or r and "†" in jm else int(m.group(2)) if m else None
    nar = r[0] if r and not (len(r) == 1 and "†" in jm) else None
    if nar is None and umr is None:
        v = re.match(r"[^.;]{0,40}\*\s*[\d.\s]*?(1[4-9]\d\d|20\d\d)", t)
        nar = int(v.group(1)) if v else rok_predka + 45 if rok_predka else None
    zije = None if umr is not None or "†" in jm else zije_podle_textu(jm + " " + t, nar, n, letos)
    st = stav_zivota(nar, umr is not None or "†" in jm, zije, letos, n["narozeni"])
    return uroven(st, umr, nar, letos, n)


# ---------- čištění veřejných dat ----------

def norm(t):
    return unicodedata.normalize("NFD", str(t or "")).encode("ascii", "ignore").decode().lower()


def kmen(jmeno):
    """(kmen křestního, kmen příjmení) – stejný pro všechny pády; None, když jméno není úplné."""
    w = re.findall(r"[a-z]+", norm(re.sub(r"\(.*?\)|\d.*", "", re.split(r"[,×†*]", str(jmeno or ""))[0])))
    if len(w) < 2:
        return None

    def zkrat(s):
        s = re.sub(r"(ova|eho|emu|ych|ym|ou|y|a|e|i|u)$", "", s) or s
        if len(s) >= 5 and re.search(r"e[lkcn]$", s):   # Karel – Karla, Čížek – Čížka
            return s[:-2] + "*" + s[-1]                  # hvězdička = e, které v jiném pádu vypadne
        return s[:-1] if len(s) >= 6 else s             # František – Františku
    return zkrat(w[0]), zkrat(w[-1])


def redaktor(skryti, verejni, letos=None, narozeni=NAROZENI_LET):
    """(funkce, sporná jména). Funkce v textu nahradí jména skrytých osob. Nechá jména, která má i někdo veřejný (sporná),
    a místa, kde jsou kolem jen staré letopočty – to je dávný jmenovec; vypíše je funkce.ponechano ke kontrole."""
    hranice = (letos or datetime.date.today().year) - narozeni
    ver = {kmen(j) for j in verejni}
    cile = {k for k in map(kmen, skryti) if k} - ver
    sporne = sorted({j for j in skryti if kmen(j) and kmen(j) in ver})
    tvar = lambda s, k: re.compile(re.escape(s).replace(r"\*", "e?") + "[a-z]{0,%d}" % k)
    cile = [(tvar(a, 4), tvar(b, 6)) for a, b in cile]
    slovo = re.compile(r"[^\W\d_]+")

    def uprav(text, rok=None):
        """rok = doba, ke které text patří (narození osoby), když v něm samém letopočet není."""
        if not cile or not isinstance(text, str):
            return text
        ws = [(m.start(), m.end(), norm(m.group())) for m in slovo.finditer(text)]
        out, konec, i = [], 0, 0
        while i < len(ws) - 1:
            for j in (i + 1, i + 2):
                if j < len(ws) and ws[j][0] - ws[i][1] <= 14 and text[ws[i][0]].isupper() and text[ws[j][0]].isupper() \
                        and not re.search(r"[.;,:|\n]|(?<!\w)[a-zá-ž]", text[ws[i][1]:ws[j][0]]) \
                        and any(a.fullmatch(ws[i][2]) and b.fullmatch(ws[j][2]) for a, b in cile):
                    kolem = [int(x) for x in ROK.findall(text[max(0, ws[i][0] - 200):ws[j][1] + 200])] or [rok] * bool(rok)
                    if kolem and max(kolem) < hranice:
                        uprav.ponechano.append(text[ws[i][0]:ws[j][1]])
                        continue
                    out += [text[konec:ws[i][0]], "(žijící osoba)"]
                    konec, i = ws[j][1], j
                    break
            i += 1
        return "".join(out) + text[konec:]
    uprav.ponechano = []
    return uprav, sporne


NAR_MLADY = re.compile(r"(?:(?<!\*)\*(?!\*)|\bnar\.|[Nn]arozen\w*)\s*(?:v roce |asi |kolem )?(?:\d{1,2}\.\s*){0,2}(19\d\d|20\d\d)")


DATUM = re.compile(r"(?:(\d{1,2})\.\s*(\d{1,2})\.\s*)?((?:19|20)\d\d)$")
SKRYTE_NAROZENI = "narození neuvedeno"


def hlidac_narozeni(osoby, letos=None, n=None):
    """Funkce, která v textu skryje narození každého, kdo může žít. osoby = [(jméno, narození „1. 2. 1920“ nebo „1920“, úroveň)].
    Datum zůstane jen u člověka, o kterém víme, že zemřel: shoduje se celé datum, nebo rok a křestní jméno těsně před ním.
    Omezeným osobám zbude rok. Kdo v datech není, může žít – datum se vynechá."""
    n, letos = n or nastaveni({}), letos or datetime.date.today().year
    dny, leta = {}, {}
    for jm, nar, u in osoby:
        m = DATUM.search(str(nar or "").strip())
        if m:
            if m[1]:
                dny.setdefault((int(m[1]), int(m[2]), m[3]), []).append(u)
            w = re.findall(r"[a-z]+", norm(jm))
            if w:
                leta.setdefault(m[3], []).append((w[0][:max(3, len(w[0]) - 2)], u))

    def uprav(text):
        if not isinstance(text, str):
            return text

        def nahrada(m):
            if letos - int(m.group(1)) > n["narozeni"] or re.match(r"\s*(?:[^.;|]{0,60}†|[–-])", text[m.end():m.end() + 70]):
                return m.group()
            d = DATUM.search(m.group())
            if d[1]:
                u = dny.get((int(d[1]), int(d[2]), d[3]), [])
            else:
                pred = re.findall(r"[a-z]+", norm(text[max(0, m.start() - 60):m.start()]))
                u = [x for k, x in leta.get(d[3], []) if any(w.startswith(k) for w in pred)]
            if not u or "skryt" in u:
                uprav.skryto.append(text[max(0, m.start() - 45):m.end()].replace("\n", " "))
                return SKRYTE_NAROZENI if text[:m.start()].endswith("(") else f"({SKRYTE_NAROZENI})"
            return m.group()[:d.start()] + d[3] if "omezeny" in u and d[1] else m.group()
        return NAR_MLADY.sub(nahrada, text)
    uprav.skryto = []
    return uprav


def podezrele(text, letos=None, n=None):
    """Místa, kde text uvádí narození člověka, který může žít, a není tam úmrtí. Jen upozornění pro ruční kontrolu."""
    n, letos = n or nastaveni({}), letos or datetime.date.today().year
    return [text[max(0, m.start() - 45):m.end() + 25].replace("\n", " ") for m in NAR_MLADY.finditer(text)
            if letos - int(m.group(1)) <= n["narozeni"] and not re.match(r"\s*(?:[^.;|]{0,60}†|[–-])", text[m.end():m.end() + 70])]


def projdi(x, fn, klic=None, vynech=("slug", "key", "id", "img", "url", "path", "father", "mother", "child", "spouse")):
    """Použije fn na všechny texty ve vnořených datech; klíče s adresami a odkazy nechá být."""
    if klic in vynech:
        return x
    if isinstance(x, str):
        return fn(x)
    if isinstance(x, list):
        return [projdi(v, fn, klic, vynech) for v in x]
    if isinstance(x, dict):
        return {k: projdi(v, fn, k, vynech) for k, v in x.items()}
    return x


def ocisti_site(site, urovne, side_urovne, letos=None):
    """Upraví data webu pro zveřejnění. urovne = {slug: úroveň}, side_urovne = {(k, jméno): úroveň}.
    Vrací klíče obrázků, které na web nesmějí."""
    letos = letos or datetime.date.today().year
    people = site["people"]
    chran = {s for s, u in urovne.items() if u != "plny"}
    skryt = {s for s, u in urovne.items() if u == "skryt"}
    zakazane = set()
    cituje = {}   # zápis → úrovně osob, které ho citují
    for s, p in people.items():
        for r in p["records"]:
            cituje.setdefault(r, []).append(urovne.get(s, "plny"))
        for b in p["side"]:
            for r in b["records"]:
                cituje.setdefault(r, []).append(side_urovne.get((p["k"], b["name"]), "plny"))
    for r in site["records"]:
        u = cituje.get(r["key"], [])
        rok = ROK.findall(str(r.get("date", "")))
        mlady = r["kind"] in LHUTY_MATRIK and (not rok or letos - int(rok[-1]) < LHUTY_MATRIK[r["kind"]])
        if mlady and ("skryt" in u or "omezeny" in u) or r["kind"] == "J" and "skryt" in u and (not rok or letos - int(rok[-1]) < 100):
            zakazane.add(r["key"])
    site["records"] = [dict(r, people=[s for s in r.get("people", []) if s not in skryt]) for r in site["records"]
                       if r["key"] not in zakazane]
    for s, p in people.items():
        bocni_ = []
        for b in p["side"]:
            u = side_urovne.get((p["k"], b["name"]), "plny")
            if u == "plny":
                bocni_.append(dict(b, records=[r for r in b["records"] if r not in zakazane]))
            elif u == "omezeny":
                bocni_.append(dict(b, text="", records=[]))
        p["side"] = bocni_
        p["records"] = [r for r in p["records"] if r not in zakazane]
        if s not in chran:
            continue
        nar, umr, _ = roky(p.get("y"), p.get("facts"))
        zakazane |= {d["img"] for d in p.get("docs", [])}
        p.update(facts=[], note="", records=[], docs=[])
        if s in skryt:
            p.update(living=True, note=POZNAMKA, y=f"* {nar}" if nar else "", years=f"* {nar}" if nar else "")
        else:
            p["facts"] = ([f"* {nar}"] if nar else []) + ([f"† {umr}"] if umr else ["†"])
        if "core" in p:
            p["core"] = dict(birth=[x for x in p["facts"] if x[0] == "*"], marriage=[], death=[x for x in p["facts"] if x[0] == "†"])
    for f in site["families"].values():
        if f.get("father") in chran or f.get("mother") in chran:
            f["marriage"] = []
        f["records"] = [r for r in f.get("records", []) if r not in zakazane]
        f["side"] = [b for c in dict.fromkeys(f.get("children", [])) for b in people[c]["side"]]
    site["events"] = [e for e in site["events"] if e["p"] not in chran]
    for m in site["places"]:
        m["lines"] = [dict(x, people=[s for s in x["people"] if s not in chran]) for x in m["lines"]]
        m["lines"] = [x for x in m["lines"] if x["people"] or m.get("hypothesis")]
    prazdna = {m["slug"] for m in site["places"] if not m["lines"]}
    site["places"] = [m for m in site["places"] if m["slug"] not in prazdna]
    for h in (site.get("houses") or {}).get("domy", []):
        h["lidi"] = [x for x in h["lidi"] if x.get("slug") not in chran]
    for d in site["docs"]:
        if any(s in chran for s in d.get("people", [])):
            zakazane.add(d["img"])
    site["docs"] = [d for d in site["docs"] if d["img"] not in zakazane]
    for p in people.values():
        p["docs"] = [d for d in p["docs"] if d["img"] not in zakazane]
    for h in site.get("hypotheses", []):
        h["records"] = [r for r in h.get("records", []) if r not in zakazane]
    return zakazane
