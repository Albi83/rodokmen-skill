#!/usr/bin/env python3
"""Společný genealogický graf: jedna osoba = jedno trvalé ID (O0001), jeden svazek = jedno trvalé ID (S0001).

Není to druhá databáze. data/osoby.py zůstává zdrojem údajů o přímých předcích (P) a poznámek o příbuzných (SIDE);
data/graf.json k nim přidává ID, vazby, další osoby a alternativní údaje. Celek se skládá v paměti (sestav).

Použití (z kořene projektu):
  graf.py sync        přidělí ID novým předkům a rodinám z osoby.py (poprvé soubor založí); hotová ID nikdy nemění
  graf.py kontrola    zkontroluje graf proti osoby.py, SIDE a zápisům (volá ji i kontrola.py)
  graf.py prehled     počty osob, stav života, otevřené otázky
  graf.py osoba <ID | číslo předka | část jména>
Volba --soubor <cesta> místo data/graf.json. Formát je v reference/data.md.
"""
import copy, datetime, json, os, re, sys
if __name__ == "__main__":
    if sys.argv[1:2] in ([], ["-h"], ["--help"]):
        sys.exit(__doc__.strip())
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import soukromi  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SOUBOR = os.path.join(DATA, "graf.json")
JISTOTY = ("dolozeno", "pravdepodobne", "nejiste", "vyvraceno")
ZDROJE = ("matrika", "jiny_pramen", "strom", "cizi_strom", "rodina", "poznamka", "odhad")
JEDNOU = ("narozeni", "krest", "umrti", "pohreb", "snatek", "rozvod")   # nejvýš jeden hlavní údaj
TYPY, STAVY = ("manzelstvi", "partnerstvi"), ("soucasny", "ukonceny", "rozvod", "ovdoveni")
PRESNOST = ("den", "mesic", "rok", "asi", "pred", "po", "mezi", "neznamo")


def prazdny():
    return dict(verze=1, dalsi_osoba=1, dalsi_svazek=1, osoby={}, svazky={}, ukoly=[], revize=[])


def nacti(cesta=SOUBOR):
    if not os.path.exists(cesta):
        return None
    with open(cesta, encoding="utf-8-sig") as f:
        return json.load(f)


def uloz(g, cesta=SOUBOR):
    os.makedirs(os.path.dirname(os.path.abspath(cesta)), exist_ok=True)
    tmp = cesta + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(g, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, cesta)   # po pádu nikdy nezůstane půlka souboru


def nacti_osoby(data=DATA):
    ns = {}
    with open(os.path.join(data, "osoby.py"), encoding="utf-8-sig") as f:
        exec(f.read(), ns)
    for j, d in (("P", {}), ("SIDE", []), ("SAME", {})):
        ns.setdefault(j, d)
    return ns


# ---------- ID ----------

def nove_id(g, druh):
    """Čísla se nikdy nevracejí: smazaná nebo sloučená osoba své ID nikomu nepředá."""
    pole, znak = ("dalsi_osoba", "O") if druh == "osoba" else ("dalsi_svazek", "S")
    i = g[pole]
    g[pole] = i + 1
    return f"{znak}{i:04d}"


def kanon(k, SAME):
    videno = set()
    while k in SAME and k not in videno:
        videno.add(k)
        k = SAME[k]
    return k


def rejstrik(g):
    """Kotvy → ID: ("P", 8), ("side", k, jméno), ("uid", …), ("ged", …), ("klic", …)."""
    r = {}
    for i, o in g["osoby"].items():
        a = o.get("odkazy", {})
        for typ in ("P", "uid", "ged", "klic"):
            if a.get(typ) is not None:
                r[(typ, a[typ])] = i
        for s in a.get("side", []):
            r[("side", s[0], s[1])] = i
    return r


def zastupny(p):
    n = (p.get("n") or "").strip()
    return not n or n == "?" or n.startswith(("otec neuveden", "matka neuvedena"))


def pohlavi(k, P):
    return P[1].get("sex", "M") if k == 1 else "M" if k % 2 == 0 else "F"


def pary_predku(P, SAME):
    """[(rodiče, dítě)] v kanonických číslech; zástupné osoby bez jména se vynechají."""
    out = []
    for k in sorted(x for x in P if isinstance(x, int)):
        if k in SAME or zastupny(P[k]):
            continue
        r = tuple(dict.fromkeys(kanon(x, SAME) for x in (2 * k, 2 * k + 1) if kanon(x, SAME) in P and not zastupny(P[kanon(x, SAME)])))
        if r:
            out.append((r, k))
    return out


def sync(g, ns, dnes=None):
    """Doplní ID předkům a rodinám z osoby.py. Vrací seznam změn; nic nemaže a nic nepřečísluje."""
    P, SAME, zmeny = ns["P"], ns["SAME"], []
    r = rejstrik(g)
    for k in sorted(x for x in P if isinstance(x, int)):
        if k in SAME or zastupny(P[k]) or ("P", k) in r:
            continue
        i = nove_id(g, "osoba")
        g["osoby"][i] = dict(jmeno=P[k]["n"], sex=pohlavi(k, P), odkazy=dict(P=k), udaje=[])
        r[("P", k)] = i
        zmeny.append(f"{i} = předek {k} {P[k]['n']}")
    puvod = {d["o"]: s for s, z in g["svazky"].items() for d in z["deti"]}
    par = {frozenset(z["partneri"]): s for s, z in g["svazky"].items()}
    for rod, k in pary_predku(P, SAME):
        ids, d = [r[("P", x)] for x in rod], r[("P", k)]
        s = puvod.get(d)
        if s:   # rodina už je; přibyl jen druhý rodič
            for i in ids:
                if i not in g["svazky"][s]["partneri"] and len(g["svazky"][s]["partneri"]) < 2:
                    g["svazky"][s]["partneri"].append(i)
                    zmeny.append(f"{s}: doplněn rodič {i}")
            continue
        s = par.get(frozenset(ids))
        if not s:
            s = nove_id(g, "svazek")
            g["svazky"][s] = dict(partneri=ids, deti=[], odkazy={}, udaje=[])
            par[frozenset(ids)] = s
        g["svazky"][s]["deti"].append(dict(o=d))
        puvod[d] = s
        zmeny.append(f"{s}: {' + '.join(ids)} → {d}")
    return zmeny


# ---------- údaje ----------

def hlavni(z, co):
    return next((u for u in z.get("udaje", []) if u["co"] == co and u.get("hlavni")), None)


def moznosti(z, co):
    return [u for u in z.get("udaje", []) if u["co"] == co and u.get("jistota") != "vyvraceno"]


def rok_udaje(z, co):
    """Rok hlavního údaje; u nerozhodnutých jen rok, na kterém se všechny možnosti shodnou."""
    h = hlavni(z, co)
    r = {m.group() for u in ([h] if h else moznosti(z, co)) if (m := soukromi.ROK.search(u.get("datum", "")))}
    return int(r.pop()) if len(r) == 1 else None


def odhady(g, P=None):
    """Nejpozdější možný rok narození z příbuzných: {ID: rok}. Slouží jen ochraně soukromí, do dat se nezapisuje."""
    O, S, r = g["osoby"], g["svazky"], {}
    pevne = {i: stav(o, P)[1] for i, o in O.items()}
    pevne = {i: v for i, v in pevne.items() if v}
    vidi = lambda i: pevne.get(i, r.get(i))
    for _ in range(40):
        zmena = False
        for z in S.values():
            for d in z["deti"]:
                for a, b, posun in [(p, d["o"], -14) for p in z["partneri"]] + \
                        [(d["o"], p, 50 if O[p].get("sex") == "F" else 75) for p in z["partneri"]]:
                    if a not in pevne and vidi(b) and vidi(b) + posun < r.get(a, 9999):
                        r[a], zmena = vidi(b) + posun, True
        if not zmena:
            break
    return r


def stav(o, P=None, n=None, letos=None, odhad=None):
    """(stav života, rok narození, rok úmrtí). Předek se bere z osoby.py. odhad = nejpozdější možný rok narození."""
    n, k = n or soukromi.nastaveni({}), o.get("odkazy", {}).get("P")
    z = (o.get("zije") or {}).get("stav")
    if k is not None and P and k in P:
        nar, umr, mrtvy = soukromi.roky(P[k].get("y"), P[k].get("f"))
        z = z or ("zije" if soukromi.zije_podle_textu(P[k].get("note"), nar or odhad, n, letos) else None)
    else:
        nar, umr, mrtvy = rok_udaje(o, "narozeni") or rok_udaje(o, "krest"), rok_udaje(o, "umrti"), bool(moznosti(o, "umrti") or moznosti(o, "pohreb"))
    return soukromi.stav_zivota(nar or odhad, mrtvy, z, letos, n["narozeni"]), nar, umr


def uroven(i, o, P=None, n=None, letos=None, odhad=None):
    n = n or soukromi.nastaveni({})
    if o.get("zastupna"):
        return "skryt"
    st, nar, umr = stav(o, P, n, letos, odhad)
    u = soukromi.uroven(st, umr, nar or odhad, letos, n)
    k = o.get("odkazy", {}).get("P")
    return "plny" if u == "omezeny" and n["povolit"] & {i, str(k)} else u


def kekule(g, koren=1):
    """Čísla předků odvozená jen z vazeb: {číslo: ID}. Osoba ve dvou větvích má víc čísel."""
    start = next((i for i, o in g["osoby"].items() if o.get("odkazy", {}).get("P") == koren), None)
    if not start:
        return {}
    puvod = {d["o"]: s for s, z in g["svazky"].items() for d in z["deti"]}
    out, fronta = {}, [(start, 1, frozenset())]
    while fronta:
        i, k, cesta = fronta.pop()
        if i in cesta:
            raise ValueError(f"{i} je svým vlastním předkem")
        out[k] = i
        if i in puvod:
            for r in g["svazky"][puvod[i]]["partneri"]:
                fronta.append((r, 2 * k + (g["osoby"][r].get("sex") == "F"), cesta | {i}))
    return out


# ---------- kontrola ----------

def zkontroluj(g, ns, zapisy=None, letos=None):
    """(chyby, upozornění, informace)"""
    P, SAME, SIDE = ns["P"], ns["SAME"], ns["SIDE"]
    letos = letos or datetime.date.today().year
    err, warn, info = [], [], []
    O, S = g.get("osoby", {}), g.get("svazky", {})
    jm = lambda i: f"{i} {O.get(i, {}).get('jmeno', '?')}"
    for pole, d, znak in (("dalsi_osoba", O, "O"), ("dalsi_svazek", S, "S")):
        for i in d:
            if not re.fullmatch(znak + r"\d{4,}", i):
                err.append(f"graf: neplatné ID {i!r}")
            elif int(i[1:]) >= g.get(pole, 0):
                err.append(f"graf: {i} není menší než {pole} – hrozí opakované přidělení ID")
    side = {(x.get("k"), x.get("n")) for x in SIDE}
    kotvy = {}
    for i, o in O.items():
        a = o.get("odkazy", {})
        for klic in [(t, a[t]) for t in ("P", "uid", "ged", "klic") if a.get(t) is not None] + [("side", *s) for s in a.get("side", [])]:
            if klic in kotvy:
                err.append(f"graf: {jm(i)} a {jm(kotvy[klic])} odkazují na totéž ({klic[0]} {klic[1]}) – jedna osoba smí mít jen jedno ID")
            kotvy[klic] = i
        k = a.get("P")
        if k is not None:
            if k not in P:
                err.append(f"graf: {jm(i)} odkazuje na číslo {k}, které v osoby.py není")
            elif k in SAME:
                err.append(f"graf: {jm(i)} odkazuje na číslo {k}, to je ale jen druhé číslo osoby {SAME[k]} (SAME)")
            elif not zastupny(P[k]) and soukromi.kmen(P[k]["n"]) != soukromi.kmen(o.get("jmeno")):
                err.append(f"graf: {jm(i)} je číslo {k}, tam je teď {P[k]['n']} – změnilo se číslování, nebo jméno? Oprav odkaz (jmeno, odkazy.P)")
            if any(u.get("hlavni") for u in o.get("udaje", [])):
                err.append(f"graf: {jm(i)} je přímý předek – hlavní údaj patří do osoby.py, tady smí být jen další možnosti")
        elif not o.get("jmeno") and not o.get("zastupna"):
            err.append(f"graf: {i} nemá jméno")
        for s in a.get("side", []):
            if tuple(s) not in side:
                err.append(f"graf: {jm(i)} odkazuje na zápis SIDE „{s[1]}“ u {s[0]}, který neexistuje (změnil se jeho text n?)")
        if (o.get("zije") or {}).get("stav") not in (None, "zije", "zemrel", "neznamo"):
            err.append(f"graf: {jm(i)} má neznámý stav života {o['zije']}")
        if (o.get("zije") or {}).get("stav") == "zije" and moznosti(o, "umrti"):
            err.append(f"graf: {jm(i)} má potvrzeno, že žije, a zároveň údaj o úmrtí")
    ukoly = {u["id"] for u in g.get("ukoly", [])}
    if len(ukoly) != len(g.get("ukoly", [])):
        err.append("graf: dva úkoly mají stejné id")
    for i, z in list(O.items()) + list(S.items()):
        # předek i sňatek dvou předků mají hlavní údaj v osoby.py, graf k nim vede jen další možnosti
        v_osoby = z.get("odkazy", {}).get("P") is not None or z.get("partneri") and all(O.get(p, {}).get("odkazy", {}).get("P") is not None for p in z["partneri"])
        for co in JEDNOU:
            h = [u for u in z.get("udaje", []) if u["co"] == co and u.get("hlavni")]
            m = {u.get("datum", "") for u in moznosti(z, co)} - {""}
            if len(h) > 1:
                err.append(f"graf: {i} má dva hlavní údaje „{co}“")
            if len(m) > 1 and not h and not v_osoby and not any(i in u.get("kde", []) and u.get("stav") == "otevreno" for u in g.get("ukoly", [])):
                warn.append(f"graf: {i} má víc možností „{co}“ ({', '.join(sorted(m))}), žádná není hlavní a chybí k tomu úkol")
        for u in z.get("udaje", []):
            if u.get("jistota") not in JISTOTY:
                err.append(f"graf: {i} {u['co']}: neznámá jistota {u.get('jistota')!r}")
            if u.get("presnost") not in PRESNOST:
                err.append(f"graf: {i} {u['co']}: neznámá přesnost {u.get('presnost')!r}")
            if u.get("hlavni") and u.get("jistota") == "vyvraceno":
                err.append(f"graf: {i} {u['co']}: vyvrácený údaj nesmí být hlavní")
            if not u.get("zdroje"):
                err.append(f"graf: {i} {u['co']}: údaj bez zdroje")
            for q in u.get("zdroje", []):
                if q.get("druh") not in ZDROJE:
                    err.append(f"graf: {i} {u['co']}: neznámý druh zdroje {q.get('druh')!r}")
                if zapisy is not None and q.get("zapis") and q["zapis"] not in zapisy:
                    err.append(f"graf: {i} {u['co']}: zápis „{q['zapis']}“ neexistuje")
            if u.get("jistota") == "dolozeno" and not any(q.get("zapis") or q.get("druh") in ("jiny_pramen", "rodina") or q.get("popis") and q.get("druh") == "matrika" for q in u.get("zdroje", [])):
                err.append(f"graf: {i} {u['co']}: „dolozeno“ bez zápisu nebo pramene")
    puvod = {}
    for s, z in S.items():
        cast = z.get("partneri", []) + [d.get("o") for d in z.get("deti", [])]
        for i in cast:
            if i not in O:
                err.append(f"graf: {s} odkazuje na neexistující osobu {i}")
        if not 1 <= len(z.get("partneri", [])) <= 2 or len(set(cast)) != len(cast):
            err.append(f"graf: {s} má neplatné partnery nebo stejnou osobu dvakrát")
        if z.get("typ") not in (None, *TYPY) or z.get("stav") not in (None, *STAVY) or z.get("stav") == "rozvod" and z.get("typ") != "manzelstvi":
            err.append(f"graf: {s} má neplatný druh nebo stav svazku")
        if z.get("bezdetny") and z.get("deti"):
            err.append(f"graf: {s} je bezdětný, ale má děti")
        for d in z.get("deti", []):
            if d.get("o") in puvod:
                err.append(f"graf: {jm(d['o'])} má dvoje rodiče ({puvod[d['o']]} a {s})")
            puvod[d.get("o")] = s
    if err:
        return err, warn, info
    od = odhady(g, P)
    roky = {i: stav(o, P, letos=letos)[1:] for i, o in O.items()}
    for s, z in S.items():
        sn = rok_udaje(z, "snatek")
        for i in z["partneri"]:
            nar, umr = roky[i]
            if sn and (nar and not 14 <= sn - nar <= 90 or umr and sn > umr):
                warn.append(f"graf: {s} – sňatek {sn} nesedí k životu osoby {jm(i)}")
            for d in z["deti"]:
                dn = roky[d["o"]][0]
                if dn and (nar and not 13 <= dn - nar <= (55 if O[i].get("sex") == "F" else 80) or umr and dn > umr + 1):
                    warn.append(f"graf: {jm(d['o'])} (* {dn}) nesedí jako dítě osoby {jm(i)} ({nar or '?'}–{umr or '?'})")
    try:
        cisla = kekule(g)
    except ValueError as e:
        return [f"graf: {e}"], warn, info
    r = rejstrik(g)
    skut = {k for k in P if isinstance(k, int) and not zastupny(P[kanon(k, SAME)] if kanon(k, SAME) in P else P[k])}
    chybi = [k for k in sorted(skut) if ("P", kanon(k, SAME)) not in r]
    if chybi:
        warn.append(f"graf: {len(chybi)} předků z osoby.py ještě nemá ID ({', '.join(map(str, chybi[:6]))}…) – spusť tools/graf.py sync")
    for k in sorted(skut - set(chybi)):
        ma = r[("P", kanon(k, SAME))]
        if cisla.get(k) != ma and not any(k >> n in chybi for n in range(k.bit_length())):
            err.append(f"graf: podle vazeb je číslo {k} {jm(cisla[k]) if k in cisla else 'nikdo'}, podle osoby.py {jm(ma)}")
    navic = sorted(set(cisla) - skut)
    if navic:
        info.append(f"graf: z vazeb vycházejí i čísla {', '.join(map(str, navic[:10]))}, která osoby.py nemá (předek ve víc větvích)")
    st = [stav(o, P, letos=letos, odhad=od.get(i))[0] for i, o in O.items() if not o.get("zastupna")]
    info.append(f"graf: {len(st)} osob, {sum(bool(o.get('zastupna')) for o in O.values())} zástupných karet, {len(S)} svazků; "
                f"žije {st.count('zije')}, zemřelo {st.count('zemrel')}, nevíme {st.count('neznamo')} (na veřejný web nejdou); "
                f"otevřených otázek {sum(u.get('stav') == 'otevreno' for u in g.get('ukoly', []))}")
    return err, warn, info


# ---------- data pro web ----------

def _fakt(znak, u):
    return " ".join(x for x in (znak, u.get("datum", ""), u.get("misto", "")) if x)


def pro_web(g, ns, cfg=None, verejne=True, letos=None):
    """Další osoby a svazky pro web (site.json → rodiny). Pro veřejný web se žijící a neznámí nahradí už tady."""
    P, SIDE, n = ns["P"], ns["SIDE"], soukromi.nastaveni(cfg)
    text = {(x["k"], x["n"]): x.get("t", "") for x in SIDE}
    osoby, klic, ur, od = {}, {}, {}, odhady(g, P)
    for i, o in g["osoby"].items():
        k = o.get("odkazy", {}).get("P")
        klic[i] = k if k is not None else i.lower()
        ur[i] = uroven(i, o, P, n, letos, od.get(i)) if verejne else "plny"
        if k is not None:
            continue
        if ur[i] == "skryt":
            osoby[klic[i]] = dict(n=soukromi.ZIJICI, y="", sex="", st="fam", zije=True)
            continue
        st, nar, umr = stav(o, P, n, letos, od.get(i))
        nh, uh = hlavni(o, "narozeni"), hlavni(o, "umrti")
        y = f"{nar} – {umr}" if nar and umr else f"* {nar}" if nar else f"† {umr}" if umr else ""
        z = dict(n=o["jmeno"], y=y, sex=o.get("sex", ""), zije=st != "zemrel", st="doc" if nh and nh["jistota"] == "dolozeno" else "prob" if o.get("jistota") == "nejiste" else "fam")
        b = o["odkazy"].get("side")
        if b:
            z["bok"] = dict(k=b[0][0], n=b[0][1])
        if ur[i] == "plny":
            z["f"] = [x for x in ((_fakt("*", nh) if nh else f"* {nar}" if nar else ""), _fakt("†", uh) if uh else "") if x]
            z["t"] = " ".join(text.get(tuple(x), "") for x in b) if b else o.get("text") or "Podle rodinného stromu."
        osoby[klic[i]] = z
    svazky = []
    for s, z in g["svazky"].items():
        if all(isinstance(klic[i], int) for i in z["partneri"]) and all(isinstance(klic[d["o"]], int) for d in z["deti"]) and not z.get("typ"):
            continue
        q = dict(id=s, partneri=[klic[i] for i in z["partneri"]],
                 deti=[dict(o=klic[d["o"]], nejiste=True) if d.get("jistota") == "nejiste" else klic[d["o"]] for d in z["deti"]])
        if all(ur[i] == "plny" for i in z["partneri"]):
            for p in ("typ", "stav", "poradi", "bezdetny"):
                if z.get(p) is not None:
                    q[p] = z[p]
            for p, co in (("od", "snatek"), ("do", "rozvod")):
                h = hlavni(z, co)
                if h and h.get("datum"):
                    q[p] = h["datum"]
        svazky.append(q)
    return dict(osoby=osoby, svazky=svazky)


def main():
    a = sys.argv[1:]
    cesta = SOUBOR
    if "--soubor" in a:
        j = a.index("--soubor")
        cesta = a[j + 1]
        del a[j:j + 2]
    ns = nacti_osoby()
    g = nacti(cesta)
    if a[0] == "sync":
        g = g or prazdny()
        zm = sync(g, ns)
        if zm:
            uloz(g, cesta)
        print("\n".join(zm[:20]) + (f"\n… a dalších {len(zm) - 20}" if len(zm) > 20 else "") if zm else "Beze změny.")
        return
    if g is None:
        sys.exit(f"{cesta} neexistuje – založí ho graf.py sync.")
    if a[0] in ("kontrola", "prehled"):
        z = os.path.join(DATA, "zaznamy.json")
        zap = {x["klic"] for x in json.load(open(z, encoding="utf-8-sig"))} if os.path.exists(z) else set()
        err, warn, info = zkontroluj(g, ns, zap)
        for p, x in (("CHYBA", err), ("upozornění", warn), ("informace", info)):
            for t in x:
                print(f"{p}: {t}")
        if a[0] == "prehled":
            for u in g["ukoly"]:
                if u.get("stav") == "otevreno":
                    print(f"  {u['id']} {', '.join(u.get('kde', []))}: {u['otazka']}")
        sys.exit(1 if err else 0)
    if a[0] == "osoba" and len(a) > 1:
        q = " ".join(a[1:])
        for i, o in g["osoby"].items():
            if q == i or q.isdigit() and o["odkazy"].get("P") == int(q) or not q.isdigit() and soukromi.norm(q) in soukromi.norm(o.get("jmeno")):
                print(i, json.dumps(copy.deepcopy(o), ensure_ascii=False, indent=1))
                for s, z in g["svazky"].items():
                    if i in z["partneri"] or i in [d["o"] for d in z["deti"]]:
                        print(" ", s, " + ".join(g["osoby"][x]["jmeno"] for x in z["partneri"]), "→", ", ".join(g["osoby"][d["o"]]["jmeno"] for d in z["deti"]))
        return
    sys.exit(__doc__.strip())


if __name__ == "__main__":
    main()
