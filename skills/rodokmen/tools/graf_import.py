#!/usr/bin/env python3
"""Převod rodinného stromu (GEDCOM) do společného grafu (graf.py). Do data/ nic nezapisuje, dokud to neřekne --vystup.

  graf_import.py vyrob <strom.ged> <pokyny.json> --vystup pracovni/graf_vse.json [--graf data/graf.json]
        připraví graf se všemi vybranými osobami. Existuje-li výstup (nebo --graf), ID se z něj převezmou, ručně zapsané
        údaje zůstanou a změny přibudou do historie (revize). Stejný vstup dá podruhé stejný soubor.
  graf_import.py prevzit <graf_vse.json> --davky 1,2 --vystup <graf.json>
        přidá do cílového grafu jen osoby z uvedených dávek se stejnými ID; co už v cíli je, nepřepisuje.

Co a jak převzít, říkají pokyny.json (soukromý soubor projektu, formát v reference/data.md): dvojice strom–předek, strom–SIDE,
dávky, opravy podle pramenů, osoby navíc a otevřené otázky. Nástroj sám nikoho neztotožňuje a nic nerozhoduje.
"""
import copy, datetime, html, json, os, re, sys
if __name__ == "__main__":
    if sys.argv[1:2] in ([], ["-h"], ["--help"]):
        sys.exit(__doc__.strip())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import graf  # noqa: E402

MES = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
UDALOSTI = dict(BIRT="narozeni", CHR="krest", BAPM="krest", DEAT="umrti", BURI="pohreb", OCCU="povolani", RESI="bydliste", EDUC="vzdelani",
                EMIG="vystehovani", IMMI="pristehovani", NATU="obcanstvi", NATI="narodnost", CONF="birmovani", GRAD="vzdelani", RELI="vira", TITL="titul", CREM="pohreb",
                CENS="scitani", RETI="duchod", PROB="pozustalost", WILL="pozustalost", EVEN="udalost", NOTE="poznamka")


def cti_ged(cesta):
    X, zas = {}, []
    with open(cesta, encoding="utf-8-sig", errors="replace") as f:
        for l in f:
            m = re.match(r"(\d+) (?:@([^@]+)@ )?(\w+) ?(.*)", l.rstrip("\r\n"))
            if not m:
                continue
            n = int(m[1])
            u = dict(t=m[3], v=m[4], d=[], id=m[2])
            zas = zas[:n]
            if n == 0:
                X[m[2] or m[3]] = u
            elif zas:
                if u["t"] in ("CONC", "CONT"):
                    zas[-1]["v"] += ("\n" if u["t"] == "CONT" else "") + u["v"]
                    zas.append(zas[-1])
                    continue
                zas[-1]["d"].append(u)
            zas.append(u)
    return X


def deti(u, *t):
    r = [u]
    for x in t:
        r = [d for q in r for d in q["d"] if d["t"] == x]
    return r


def prvni(u, *t):
    r = deti(u, *t)
    return r[0]["v"].strip() if r else ""


def datum(v):
    """„ABT 1 MAY 1901“ → („asi 1. 5. 1901“, „asi“). Nečitelné datum zůstane doslova a přesnost je neznámá."""
    v = (v or "").strip()
    if not v:
        return "", "neznamo"
    casti = re.findall(rf"(?:(?:(\d{{1,2}}) )?({'|'.join(MES)}) )?(\d{{3,4}})(?!\d)", v)
    if not casti:
        return v, "neznamo"
    cz = [f"{int(d)}. {MES[m]}. {y}" if d and m else f"{MES[m]}/{y}" if m else y for d, m, y in casti]
    if v.startswith(("BET", "FROM")) and len(cz) > 1:
        return f"mezi {cz[0]} a {cz[1]}", "mezi"
    for zn, slovo, p in (("ABT", "asi ", "asi"), ("EST", "asi ", "asi"), ("CAL", "asi ", "asi"), ("BEF", "před ", "pred"), ("AFT", "po ", "po")):
        if v.startswith(zn):
            return slovo + cz[0], p
    d, m, _ = casti[0]
    return cz[0], "den" if d and m else "mesic" if m else "rok"


def presnost(t):
    t = (t or "").strip()
    for s, p in (("asi", "asi"), ("kolem", "asi"), ("před", "pred"), ("po ", "po"), ("mezi", "mezi")):
        if t.startswith(s):
            return p
    return "den" if re.fullmatch(r"\d{1,2}\. \d{1,2}\. \d{4}", t) else "mesic" if re.fullmatch(r"\d{1,2}/\d{4}", t) else \
        "rok" if re.fullmatch(r"\d{4}", t) else "neznamo"


def cisty(t):
    t = html.unescape(re.sub(r"</p>|<br ?/?>", "\n", t.replace("@@", "@")))
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"<[^>]+>|\xa0", " ", t)).strip()


def uvadi(text, datum):
    """Je datum v textu celé? „1. 1. 1901“ není totéž co „11. 1. 1901“."""
    return bool(re.search(r"(?<!\d)" + re.escape(datum) + r"(?!\d)", text))


def pridej(z, u):
    """Přidá údaj; stejný údaj (co, datum, text) jen dostane další zdroj."""
    u.setdefault("presnost", presnost(u.get("datum")))
    stejny = lambda a: (a["co"], a.get("datum", ""), a.get("text", "")) == (u["co"], u.get("datum", ""), u.get("text", ""))
    for a in z["udaje"]:
        if stejny(a) and (not a.get("misto") or not u.get("misto") or a["misto"] == u["misto"] or u.get("datum")):
            if u.get("misto") and a.get("misto") and a["misto"] != u["misto"]:
                if graf.JISTOTY.index(u["jistota"]) >= graf.JISTOTY.index(a["jistota"]):
                    u["zdroje"] = [dict(q, misto=u["misto"]) for q in u["zdroje"]]
                else:
                    a["zdroje"] = [dict(q, misto=a["misto"]) for q in a["zdroje"]]
                    a["misto"] = u["misto"]
            elif u.get("misto"):
                a["misto"] = u["misto"]
            a["zdroje"] += [q for q in u["zdroje"] if q not in a["zdroje"]]
            a["jistota"] = min(a["jistota"], u["jistota"], key=graf.JISTOTY.index)
            return a
    z["udaje"].append(u)
    return u


def citace(u, zdroje):
    """Citace zdrojů u záznamu stromu: [{„nazev“, „misto“}]. Bez nich by se ztratilo, odkud údaj ve stromu je."""
    out = []
    for q in deti(u, "SOUR"):
        c = dict(nazev=zdroje.get(q["v"].strip("@ "), "" if q["v"].startswith("@") else cisty(q["v"])), kde=cisty(prvni(q, "PAGE")))
        c = {k: v for k, v in c.items() if v}
        if c and c not in out:
            out.append(c)
    return out


def ze_stromu(u, tagy, zdroj, zdroje=None):
    out = []
    for d in u["d"]:
        if d["t"] not in tagy:
            continue
        co = tagy[d["t"]]
        if co == "udalost":
            typ = prvni(d, "TYPE")
            if typ.startswith("MYHERITAGE:"):   # druh svazku se zpracuje jinde
                continue
            co = dict(Marriage="snatek", Divorce="rozvod").get(typ, co)
        dat, pr = datum(prvni(d, "DATE"))
        cit = citace(d, zdroje or {})
        x = dict(co=co, datum=dat, presnost=pr, jistota="pravdepodobne", zdroje=[dict(zdroj, **(dict(citace=cit) if cit else {}))], imp=True)
        misto, pric = re.sub(r"\s+", " ", prvni(d, "PLAC")), prvni(d, "CAUS")
        text = cisty(d["v"]) if co not in graf.JEDNOU else ""
        typ = prvni(d, "TYPE")
        if typ and co not in graf.JEDNOU:
            text = f"{typ}: {text}" if text else typ
        if misto:
            x["misto"] = misto
        if pric:
            x["pricina"] = pric
        if text:
            x["text"] = text
        pozn = [cisty(q["v"]) for q in deti(d, "NOTE")]
        adresa, vek = re.sub(r"\s+", " ", prvni(d, "ADDR")), prvni(d, "AGE")
        pozn += ([f"adresa: {adresa}"] if adresa else []) + ([f"věk {vek}"] if vek else [])
        if any(pozn):
            x["poznamka"] = "\n".join(q for q in pozn if q)
        if co in ("bydliste", "udalost", "poznamka") and not (dat or misto or text):
            continue
        out.append(x)
    return out


def u_predka(x, fakta, dolozeny):
    """Jistota údaje ze stromu u předka, nebo None, když totéž už říká osoby.py. fakta = texty osoby.py k téže události."""
    f, d = " ".join(fakta), x.get("datum", "")
    prvni_slovo = re.split(r"[^a-z]+", graf.soukromi.norm(x.get("misto", "")).strip())[0]
    nove_misto = bool(prvni_slovo) and prvni_slovo[:5] not in graf.soukromi.norm(f)
    if not d or uvadi(f, d):
        return "pravdepodobne" if nove_misto or not f else None
    presne = re.search(r"(?:\b(po|před|asi|kolem|mezi)\s+)?\d{1,2}\. ?\d{1,2}\. ?\d{4}", f)
    if not presne:
        return "pravdepodobne"
    if x["presnost"] != "den" and any(uvadi(f, r) for r in graf.soukromi.ROK.findall(d)):
        return "pravdepodobne" if nove_misto else None   # osoby.py má totéž přesněji
    return "vyvraceno" if dolozeny and not presne.group(1) else "nejiste"


def jmeno_ged(u):
    return re.sub(r"\s+", " ", prvni(u, "NAME").replace("/", "")).strip()


def vyrob(X, pok, ns, g, dnes=None):
    dnes = dnes or datetime.date.today().isoformat()
    stary = copy.deepcopy(g)
    prvni_beh = not any(o["odkazy"].get("P") is None for o in g["osoby"].values())
    graf.sync(g, ns)
    O, S, r = g["osoby"], g["svazky"], graf.rejstrik(g)
    uid = lambda i: prvni(X[i], "_UID")
    zdroje = {i: prvni(u, "TITL") for i, u in X.items() if u["t"] == "SOUR"}
    podle_uid = {uid(i): i for i, u in X.items() if u["t"] == "INDI" and uid(i)}
    puvodni_uid = pok.get("uid", {})

    def sk(i):
        """Číslo osoby z pokynů v tomto souboru: nový export stromu může lidi přečíslovat, _UID zůstává."""
        c = puvodni_uid.get(i)
        i2 = podle_uid.get(c, i) if c else i
        if i2 not in X or X[i2]["t"] != "INDI" or c and uid(i2) and uid(i2) != c:
            raise SystemExit(f"CHYBA: osoba {i} z pokynů ve stromu není (změněné _UID nebo smazaná osoba)")
        return i2
    G = {}   # INDI → ID
    ref = {}

    # 1. osoby: ID podle UID, čísla ve stromu, zápisu SIDE nebo klíče z pokynů
    for pi, k in pok.get("predci", {}).items():
        i, ID = sk(pi), r[("P", k)]
        G[i] = ref["ged:" + pi] = ID
        O[ID]["odkazy"].update(ged=i, **({"uid": uid(i)} if uid(i) else {}))
    navic = pok.get("osoby_navic", {})
    side = {sk(i): s for i, s in pok.get("side", {}).items()}
    for pi, davka in pok.get("vybrat", {}).items():
        i = sk(pi)
        u = X[i]
        ID = r.get(("uid", uid(i))) if uid(i) else None
        stejne_cislo = r.get(("ged", i))
        if stejne_cislo and O[stejne_cislo]["odkazy"].get("uid") in (None, uid(i) or None):
            ID = ID or stejne_cislo
        ID = ID or (r.get(("side", *side[i])) if i in side else None) or graf.nove_id(g, "osoba")
        o = O.setdefault(ID, dict(jmeno="", odkazy={}, udaje=[]))
        o["jmeno"] = jmeno_ged(u)
        o["sex"] = prvni(u, "SEX") if prvni(u, "SEX") in ("M", "F") else ""
        o["davka"] = davka
        o["odkazy"].update(ged=i, **({"uid": uid(i)} if uid(i) else {}), **({"side": [side[i]]} if i in side else {}))
        G[i] = ref["ged:" + pi] = ID
    for kl, d in navic.items():
        ID = r.get(("klic", kl)) or (r.get(("side", *d["side"])) if d.get("side") else None) or graf.nove_id(g, "osoba")
        o = O.setdefault(ID, dict(jmeno="", odkazy={}, udaje=[]))
        o.update({p: d[p] for p in ("jmeno", "sex", "davka", "zastupna", "text", "zije", "jistota") if p in d})
        o["odkazy"].update(klic=kl, **({"side": [d["side"]]} if d.get("side") else {}))
        ref["klic:" + kl] = ID
    for ID, o in O.items():
        if o["odkazy"].get("P") is not None:
            ref[f"P:{o['odkazy']['P']}"] = ID

    # 2. údaje z importu vždy znovu od začátku; ručně zapsané (bez „imp“) zůstávají
    for z in list(O.values()) + list(S.values()):
        z["udaje"] = [u for u in z["udaje"] if not u.get("imp")]
    rucni_hlavni = {(ID, u["co"]) for ID, z in list(O.items()) + list(S.items()) for u in z["udaje"] if u.get("hlavni")}
    for i, ID in G.items():
        u, o = X[i], O[ID]
        predek = o["odkazy"].get("P") is not None
        zdroj = dict(druh="strom", ged=i)
        if "Smart Match" in json.dumps(u, ensure_ascii=False):
            zdroj["smart_match"] = True
        cit = citace(u, zdroje)
        o.pop("zdroje_stromu", None)
        if cit:
            o["zdroje_stromu"] = cit
        for x in ze_stromu(u, UDALOSTI, zdroj, zdroje):
            if predek and x["co"] in graf.JEDNOU:   # u předka platí osoby.py; strom jen když říká něco jiného nebo navíc
                p = ns["P"][o["odkazy"]["P"]]
                # křest se neporovnává s datem narození ani pohřeb s datem úmrtí
                zn = dict(narozeni=r"^\*.*?(?=pokřt|$)", krest=r"\b(?:pokřt|křest|křtěn).*", umrti=r"^†.*?(?=pohř|$)", pohreb=r"\bpohř.*", snatek="^×.*").get(x["co"], "(?!)")
                fakta = [m.group() for q in p.get("f", []) if isinstance(q, str) and (m := re.search(zn, q))]
                x["jistota"] = u_predka(x, fakta, p.get("st") == "doc")
                if not x["jistota"]:
                    continue
            pridej(o, x)
        po = [prvni(n, "_MARNM") for n in deti(u, "NAME") if prvni(n, "_MARNM")]
        if po and not predek:
            pridej(o, dict(co="jmeno_po_snatku", text=po[0], presnost="neznamo", jistota="pravdepodobne", zdroje=[zdroj], imp=True))
    for kl, d in navic.items():
        for x in d.get("udaje", []):
            pridej(O[ref["klic:" + kl]], dict(copy.deepcopy(x), imp=True))

    # 3. svazky ze stromu
    rf = {z["odkazy"]["fam"]: s for s, z in S.items() if z.get("odkazy", {}).get("fam")}
    rk = {z["odkazy"]["klic"]: s for s, z in S.items() if z.get("odkazy", {}).get("klic")}
    par = {frozenset(z["partneri"]): s for s, z in S.items()}
    puvod = {d["o"]: s for s, z in S.items() for d in z["deti"]}

    def svazek(klic, hodnota, partneri, deti=()):
        s = (rf if klic == "fam" else rk).get(hodnota)
        if s and set(S[s]["partneri"]).isdisjoint(partneri):   # strom přečíslovaný: pod tímto číslem je teď jiná rodina
            s = None
        s = s or (par.get(frozenset(partneri)) if len(partneri) == 2 else None)
        # jeden rodič stačí jen tehdy, když sedí i dítě – jinak by se spojily dvě různé rodiny téhož člověka
        s = s or next((puvod[i] for i in deti if i in puvod and set(partneri) <= set(S[puvod[i]]["partneri"])), None)
        if not s:
            s = graf.nove_id(g, "svazek")
            S[s] = dict(partneri=partneri, deti=[], odkazy={}, udaje=[])
        z = S[s]
        z["odkazy"][klic] = hodnota
        if "partneri" not in z.get("rucne", []):
            z["partneri"] += [p for p in partneri if p not in z["partneri"]]
        par[frozenset(z["partneri"])] = s
        return s

    def dite(s, i, jistota=None):
        if "deti" in S[s].get("rucne", []) or puvod.get(i) and "deti" in S[puvod[i]].get("rucne", []):
            return   # vazbu na rodiče někdo opravil ručně
        if puvod.get(i) not in (None, s):
            raise SystemExit(f"CHYBA: {i} {O[i]['jmeno']} už má jiné rodiče ({puvod[i]}, teď {s})")
        puvod[i] = s
        d = next((d for d in S[s]["deti"] if d["o"] == i), None)
        if not d:
            S[s]["deti"].append(d := dict(o=i))
        if jistota:
            d["jistota"] = jistota

    vynechat = {frozenset(ref[x] for x in d) for d in pok.get("vynechat_svazky", [])}
    predek_id = {ID for ID, o in O.items() if o["odkazy"].get("P") is not None}
    problemy = []
    for f, u in X.items():
        if u["t"] != "FAM":
            continue
        p = [G[x] for x in (q["v"].strip("@ ") for q in deti(u, "HUSB") + deti(u, "WIFE")) if x in G]
        d = [G[x] for x in (q["v"].strip("@ ") for q in deti(u, "CHIL")) if x in G]
        jine = [i for i in d if i in predek_id and i in puvod and not set(p) <= set(S[puvod[i]]["partneri"])]
        if jine and frozenset(p) not in vynechat:   # rodiče předka určuje osoby.py; ve stromu má jiné (nebo jen jednoho z nich)
            problemy.append(f"strom má u předka {', '.join(O[i]['jmeno'] for i in jine)} jiné rodiče ({' + '.join(O[i]['jmeno'] for i in p)}) – platí osoby.py")
            d = [i for i in d if i not in jine]
        if frozenset(p) in vynechat or not p or len(p) == 1 and not d or set(p + d) <= predek_id and par.get(frozenset(p)) is None:
            continue
        s = svazek("fam", f, p, d)
        for i in d:
            dite(s, i)
        z = S[s]
        zdroj = dict(druh="strom", ged=f)
        for x in ze_stromu(u, dict(MARR="snatek", DIV="rozvod", ENGA="zasnuby", EVEN="udalost", NOTE="poznamka"), zdroj, zdroje):
            if x["co"] == "snatek" and set(p) <= predek_id:   # sňatek předků platí z osoby.py; strom jen když říká něco jiného
                PP = [ns["P"][O[i]["odkazy"]["P"]] for i in p]
                fakta = [q for a, b in ((PP[0], PP[-1]), (PP[-1], PP[0])) for q in a.get("f", []) if isinstance(q, str) and q.startswith("×")
                         and graf.soukromi.norm(b["n"].split()[-1])[:4] in graf.soukromi.norm(q)]
                if fakta:
                    x["jistota"] = u_predka(x, fakta, all(q.get("st") == "doc" for q in PP))
                    if not x["jistota"]:
                        continue
                    z["nerozhodnuto"] = ["snatek"]   # hlavní údaj je v osoby.py, tady jen další možnost
            pridej(z, x)
        if deti(u, "MARR") or deti(u, "DIV"):
            z["typ"] = "manzelstvi"
        elif any("PARTNERS" in prvni(e, "TYPE") for e in deti(u, "EVEN")):
            z["typ"] = "partnerstvi"
        if deti(u, "DIV"):
            z["stav"] = "rozvod"

    for t in problemy:
        print("POZOR:", t)

    # 4. svazky navíc a opravy podle pramenů
    for kl, d in pok.get("svazky_navic", {}).items():
        s = svazek("klic", kl, [ref[x] for x in d["partneri"]])
        ref["svazek:" + kl] = s
        for x in d.get("deti", []):
            dite(s, ref[x])
        S[s].update({p: d[p] for p in ("typ", "stav", "poradi", "bezdetny") if p in d})
        for x in d.get("udaje", []):
            pridej(S[s], dict(copy.deepcopy(x), imp=True))
    def kde(x):   # „ged:I1“, „klic:…“, „P:8“, „svazek:…“ nebo svazek dvou osob „par:ged:I1+P:43“
        if x.startswith("par:"):
            return par[frozenset(ref[y] for y in x[4:].split("+"))]
        return ref[x]
    hist = []
    for q in pok.get("opravy", []):
        ID = kde(q["kde"])
        z = O.get(ID) or S[ID]
        if q.get("nastav"):
            for p, v in q["nastav"].items():
                if z.get(p) != v:
                    if p == "jmeno":
                        z.setdefault("dalsi_jmena", [])
                        if z["jmeno"] not in z["dalsi_jmena"]:
                            z["dalsi_jmena"].append(z["jmeno"])
                    hist.append(dict(kde=ID, co=p, z=z.get(p), na=v, duvod=q["duvod"]))
                    z[p] = v
        if q.get("dite"):
            dite(ID, ref[q["dite"]], q.get("jistota"))
        for x in q.get("vyvratit", []):
            for u in z["udaje"]:
                if u["co"] == x["co"] and u.get("datum") == x["datum"]:
                    u["jistota"] = "vyvraceno"
        for x in q.get("pridat", []):
            u = pridej(z, dict(copy.deepcopy(x), imp=True))
            if x.get("hlavni"):
                stare = [v.get("datum") for v in z["udaje"] if v["co"] == x["co"] and v is not u and v.get("jistota") == "vyvraceno"]
                for v in z["udaje"]:
                    if v["co"] == x["co"]:
                        v.pop("hlavni", None)
                u["hlavni"] = True
                if stare:
                    hist.append(dict(kde=ID, co=x["co"], z=stare[0], na=x.get("datum"), duvod=q["duvod"]))
        if q.get("bez_hlavniho"):
            z.setdefault("nerozhodnuto", [])
            z["nerozhodnuto"] = sorted(set(z["nerozhodnuto"]) | set(q["bez_hlavniho"]))

    for druh in ("osoby", "svazky"):   # pole vyjmenovaná v „rucne“ někdo opravil přímo v grafu – import je nemění
        for ID, z in stary[druh].items():
            for p in z.get("rucne", []):
                if p in z:
                    g[druh][ID][p] = copy.deepcopy(z[p])
                else:
                    g[druh][ID].pop(p, None)

    # 5. hlavní údaj: jediná možnost, jinak nejlépe doložená; shodná jistota = nerozhodnuto
    for ID, z in list(O.items()) + list(S.items()):
        for co in graf.JEDNOU:
            if ID in predek_id or co in z.get("nerozhodnuto", []) or graf.hlavni(z, co):
                continue
            m = graf.moznosti(z, co)
            nej = [u for u in m if u["jistota"] == min((v["jistota"] for v in m), key=graf.JISTOTY.index)] if m else []
            if len(nej) == 1:
                nej[0]["hlavni"] = True
        for (cil, co) in rucni_hlavni:   # ručně zvolený hlavní údaj má přednost před importem
            if cil == ID:
                for u in z["udaje"]:
                    if u["co"] == co and u.get("imp"):
                        u.pop("hlavni", None)

    # 6. otevřené otázky; ručně uzavřená zůstane uzavřená
    st = {u["id"]: u for u in g["ukoly"]}
    for q in pok.get("ukoly", []):
        n = dict(q, kde=[kde(x) for x in q["kde"]])
        if q["id"] in st:
            n["stav"] = st[q["id"]].get("stav", "otevreno")
            st[q["id"]].update(n)
        else:
            g["ukoly"].append(dict(n, stav="otevreno"))

    # 7. historie: opravy z pokynů a rozdíl proti předchozímu grafu
    if not prvni_beh:
        for druh in ("osoby", "svazky"):
            for ID, z in g[druh].items():
                s = stary[druh].get(ID)
                if s is None:
                    hist.append(dict(kde=ID, co="zalozeno", z=None, na=z.get("jmeno") or " + ".join(z["partneri"]), duvod="nový import"))
                    continue
                for p in ("jmeno", "sex", "typ", "stav", "zije"):
                    if s.get(p) != z.get(p):
                        hist.append(dict(kde=ID, co=p, z=s.get(p), na=z.get(p), duvod="nový import"))
                for co in graf.JEDNOU:
                    a, b = graf.hlavni(s, co), graf.hlavni(z, co)
                    if (a or {}).get("datum") != (b or {}).get("datum"):
                        hist.append(dict(kde=ID, co=co, z=(a or {}).get("datum"), na=(b or {}).get("datum"), duvod="nový import"))
    podpis = lambda h: json.dumps([h["kde"], h["co"], h["na"]], ensure_ascii=False)
    posledni = {(h["kde"], h["co"]): podpis(h) for h in g["revize"]}
    for h in hist:
        if posledni.get((h["kde"], h["co"])) != podpis(h):
            g["revize"].append(dict(datum=dnes, **h))
            posledni[(h["kde"], h["co"])] = podpis(h)
    return g


def prevzit(vse, davky, cil):
    """Přidá do cíle osoby z dávek (stejná ID). Svazek, jehož partner ještě čeká, se převezme jen kvůli dítěti („ceka_na“)."""
    c = copy.deepcopy(cil)
    kotva = lambda o: {(t, o["odkazy"][t]) for t in ("P", "uid", "klic") if o["odkazy"].get(t) is not None}
    for i, o in vse["osoby"].items():
        if i in c["osoby"]:
            a, b = kotva(o), kotva(c["osoby"][i])
            if a and b and not a & b:
                raise SystemExit(f"CHYBA: {i} je v cíli někdo jiný ({c['osoby'][i]['jmeno']} × {o['jmeno']}) – ID se nesmí míchat")
        elif o["odkazy"].get("P") is not None or o.get("davka") in davky:
            c["osoby"][i] = copy.deepcopy(o)
    for s, z in vse["svazky"].items():
        p, d = [i for i in z["partneri"] if i in c["osoby"]], [x for x in z["deti"] if x["o"] in c["osoby"]]
        chybi = [i for i in z["partneri"] if i not in c["osoby"]]
        if not p or chybi and not d or len(p) == 1 and not d and len(z["partneri"]) == 1:
            continue
        cz = c["svazky"].get(s)
        if cz is None:
            cz = c["svazky"][s] = dict(copy.deepcopy(z), partneri=[], deti=[])
        cz["partneri"] += [i for i in p if i not in cz["partneri"]]
        cz["deti"] += [copy.deepcopy(x) for x in d if x["o"] not in [y["o"] for y in cz["deti"]]]
        for u in z["udaje"]:
            if u not in cz["udaje"]:
                cz["udaje"].append(copy.deepcopy(u))
        cz.pop("ceka_na", None)
        if chybi:
            cz["ceka_na"] = chybi
    ma = set(c["osoby"]) | set(c["svazky"])
    znam = {u["id"] for u in c["ukoly"]}
    c["ukoly"] += [copy.deepcopy(u) for u in vse["ukoly"] if u["id"] not in znam and set(u["kde"]) <= ma]
    c["revize"] += [h for h in vse["revize"] if h["kde"] in ma and h not in c["revize"]]
    c["dalsi_osoba"], c["dalsi_svazek"] = (max(c[p], vse[p]) for p in ("dalsi_osoba", "dalsi_svazek"))
    return c


def main():
    a = sys.argv[1:]
    v = {}
    for p in ("--vystup", "--graf", "--davky", "--koren"):
        if p in a:
            j = a.index(p)
            v[p] = a[j + 1]
            del a[j:j + 2]
    if "--vystup" not in v:
        sys.exit("Chybí --vystup <soubor>.")
    zaklad = graf.nacti(v["--vystup"]) or (graf.nacti(v["--graf"]) if "--graf" in v else None) or graf.prazdny()
    if a[0] == "vyrob":
        ns = graf.nacti_osoby(os.path.join(v["--koren"], "data") if "--koren" in v else graf.DATA)
        with open(a[2], encoding="utf-8-sig") as f:
            g = vyrob(cti_ged(a[1]), json.load(f), ns, zaklad)
    elif a[0] == "prevzit":
        g = prevzit(graf.nacti(a[1]), {int(x) for x in v["--davky"].split(",")}, zaklad)
    else:
        sys.exit(__doc__.strip())
    graf.uloz(g, v["--vystup"])
    print(f"{v['--vystup']}: {len(g['osoby'])} osob, {len(g['svazky'])} svazků, {len(g['ukoly'])} otázek, {len(g['revize'])} změn v historii")


if __name__ == "__main__":
    main()
