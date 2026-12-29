"""Testy společného grafu (graf.py, graf_import.py), ochrany soukromí (soukromi.py) a jejich napojení na export a kontrolu.

Všechny osoby jsou vymyšlené. Spuštění: python -I -X utf8 tests/graf/test_graf.py
"""
import copy, json, os, re, shutil, subprocess, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(REPO, "skills", "rodokmen", "tools")
sys.path.insert(0, TOOLS)
sys.dont_write_bytecode = True
import graf, graf_import as gi, soukromi  # noqa: E402

LETOS = 2026
VYSLEDKY = []
for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8", errors="replace")


def ok(nazev, podminka, info=""):
    VYSLEDKY.append(bool(podminka))
    print(("OK    " if podminka else "CHYBA ") + nazev + ("" if podminka else f"\n      {str(info)[:1500]}"))


OSOBY = '''P = {
    1: dict(n="Petr Vzor", y="* 2001", st="fam", sex="M", f=[], note="Žijící – údaje jen základní."),
    2: dict(n="Karel Vzor", y="* 1940", st="fam", f=["* 1. 2. 1940 Lhota", "tajné povolání"], note="Žijící. Dlouhý životopis Karla."),
    3: dict(n="Jana Malá", y="1972 – 2015", st="fam", f=["* 3. 4. 1972 Lhota", "† 5. 6. 2015 Lhota, těžká nemoc"], note="Soukromá poznámka."),
    4: dict(n="Josef Vzor", y="1900 – 1960", st="doc", r=["krest_josef"], f=["* 7. 8. 1900 Lhota čp. 5", "× 9. 1. 1925 Lhota, Marie Dubová", "† 1. 1. 1960 Lhota"]),
    5: dict(n="Marie Dubová", y="1905 – 1970", st="doc", f=["* 11. 1. 1905 Lhota", "† 3. 3. 1970 Lhota"], note="Kmotrou byla dcera žijícího Jana."),
    8: dict(n="Václav Vzor", y="* 1870", st="prob", f=["* 1870 Lhota"], note="Žijící otec Jakub Vzor ho dal vyučit 1890."),
    9: dict(n="matka neuvedena", y="", st="unk", f=[]),
}
SAME = {}
LINES = {8: ("Vzor", "rod")}
SIDE = [
    dict(k=4, n="Adam Vzor (1902)", t="Bratr Josefa, * 10. 10. 1902 Lhota čp. 5, pokřtěn 11. 10. 1902.", r=["krest_adam"]),
    dict(k=2, n="Hana Vzorová (* 1944)", t="Sestra Karla, bydlí v Dolanech.", r=["list_hana"]),
    dict(k=8, n="Jakub Starý (1840–1899)", t="Strýc. O rodině psala Hana Vzorová v roce 1999.", r=[]),
]
'''
ZAZNAMY = [dict(klic="krest_josef", druh="N", datum="7. 8. 1900", nazev="Křest Josefa", shrnuti="Josef Vzor."),
           dict(klic="krest_adam", druh="N", datum="10. 10. 1902", nazev="Křest Adama", shrnuti="Adam Vzor."),
           dict(klic="list_hana", druh="J", datum="1944", nazev="Rodný list", shrnuti="Hana Vzorová, * 1944.")]
STROM = """0 HEAD
1 CHAR UTF-8
0 @I1@ INDI
1 _UID U-JOSEF
1 NAME Josef /Vzor/
1 SEX M
1 BIRT
2 DATE 8 AUG 1900
1 FAMC @F1@
1 FAMS @F2@
0 @I2@ INDI
1 _UID U-MARIE
1 NAME Marie /Dubová/
1 SEX F
1 BIRT
2 DATE 1 JAN 1905
1 FAMS @F2@
0 @I3@ INDI
1 _UID U-ADAM
1 NAME Adam /Wzor/
1 SEX M
1 BIRT
2 DATE 11 OCT 1902
2 PLAC Lhota 5
1 DEAT
2 DATE ABT NOV 1955
2 PLAC Dolany
1 BURI
2 DATE 20 NOV 1955
2 PLAC Dolany
1 OCCU kovář
1 FAMC @F1@
1 FAMS @F3@
0 @I4@ INDI
1 _UID U-EVA
1 NAME Eva /Novotná/
2 _MARNM Vzorová
1 SEX F
1 DEAT
1 FAMS @F3@
0 @I5@ INDI
1 _UID U-IVA
1 NAME Iva /Vzorová/
1 SEX F
1 BIRT
2 DATE 1950
1 FAMC @F3@
0 @I6@ INDI
1 _UID U-HANA
1 NAME Hana /Vzorová/
1 SEX F
1 BIRT
2 DATE 4 MAY 1944
1 FAMC @F4@
0 @I7@ INDI
1 _UID U-KAREL
1 NAME Karel /Vzor/
1 SEX M
1 FAMC @F2@
1 FAMS @F4@
0 @I8@ INDI
1 _UID U-VACLAV
1 NAME Václav /Vzor/
1 SEX M
1 FAMS @F1@
0 @F1@ FAM
1 HUSB @I8@
1 CHIL @I1@
1 CHIL @I3@
0 @F2@ FAM
1 HUSB @I1@
1 WIFE @I2@
1 CHIL @I7@
1 CHIL @I6@
1 MARR
2 DATE 10 JAN 1925
0 @F3@ FAM
1 HUSB @I3@
1 WIFE @I4@
1 CHIL @I5@
1 MARR
2 DATE BET 1930 AND 1932
1 DIV
0 TRLR
"""
q = lambda druh, zapis=None: {k: v for k, v in dict(druh=druh, zapis=zapis).items() if v}
POKYNY = dict(
    uid=dict(I1="U-JOSEF", I2="U-MARIE", I3="U-ADAM", I4="U-EVA", I5="U-IVA", I6="U-HANA", I7="U-KAREL", I8="U-VACLAV"),
    predci=dict(I1=4, I2=5, I7=2, I8=8), vybrat=dict(I3=1, I6=1, I4=3, I5=4),
    side=dict(I3=[4, "Adam Vzor (1902)"], I6=[2, "Hana Vzorová (* 1944)"]),
    osoby_navic={"karta": dict(jmeno="(jméno zatím nezapsáno)", sex="M", davka=2, zastupna=True)},
    svazky_navic={"hana-vztah": dict(partneri=["ged:I6", "klic:karta"], typ="partnerstvi", stav="soucasny")},
    opravy=[dict(kde="ged:I3", duvod="platí křest", nastav=dict(jmeno="Adam Vzor"), vyvratit=[dict(co="narozeni", datum="11. 10. 1902")],
                 pridat=[dict(co="narozeni", datum="10. 10. 1902", jistota="dolozeno", misto="Lhota čp. 5", hlavni=True, zdroje=[q("matrika", "krest_adam")])])],
    ukoly=[dict(id="R1", kde=["ged:I3"], otazka="Kdy přesně zemřel Adam?")])

tmp = tempfile.mkdtemp(prefix="graf_test_")
try:
    proj = os.path.join(tmp, "projekt")
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(TOOLS, "novy_projekt.py"), proj], capture_output=True, text=True, encoding="utf-8")
    data = os.path.join(proj, "data")

    def zapis(jmeno, x):
        with open(os.path.join(data, jmeno), "w", encoding="utf-8", newline="\n") as f:
            f.write(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False))
    zapis("osoby.py", OSOBY)
    zapis("zaznamy.json", ZAZNAMY)
    zapis("research_log.md", "# Deník\n\nHaně Vzorové jsme psali 2025. Hana Vzorová (1702) je jiná.\n" + "x" * 250 + "\n\nHana Vzorová, čtvrtlánice 1702, † 1750.\n" + "x" * 250 + "\nIva * 1. 1. 1950.\n")
    zapis("web.json", dict(nazev="Zkouška", prihlaseni=dict(odpoved="zkouska", otazka="?"), zijici_lokalne=True))
    zapis("dokumenty.json", [dict(img="foto_karel", popis="Karel", osoby=[2]), dict(img="foto_josef", popis="Josef", osoby=[4])])
    os.makedirs(os.path.join(proj, "vyrezy"), exist_ok=True)
    for f in ("foto_karel", "foto_josef", "krest_adam", "list_hana"):
        with open(os.path.join(proj, "vyrezy", f + ".jpg"), "wb") as h:
            h.write(b"\xff\xd8\xff\xd9")
    ged = os.path.join(tmp, "strom.ged")
    with open(ged, "w", encoding="utf-8") as f:
        f.write(STROM)
    ns = graf.nacti_osoby(data)
    zap = {z["klic"] for z in ZAZNAMY}
    X = gi.cti_ged(ged)

    # --- trvalá ID ---
    g0 = graf.prazdny()
    graf.sync(g0, ns)
    ok("sync: každý předek jednou, zástupná matka bez ID", len(g0["osoby"]) == 6 and len(g0["svazky"]) == 3, g0)
    otisk = json.dumps(g0)
    ok("sync podruhé nic nezmění", graf.sync(g0, ns) == [] and json.dumps(g0) == otisk)
    ns2 = copy.deepcopy(ns)
    ns2["P"][16] = dict(n="Jakub Vzor", y="1840 – 1900", st="doc", f=[])
    g1 = copy.deepcopy(g0)
    graf.sync(g1, ns2)
    ok("nový předek dostane nové ID, stará zůstanou", all(g1["osoby"][i] == o for i, o in g0["osoby"].items()) and g1["dalsi_osoba"] == g0["dalsi_osoba"] + 1)
    ok("Kekulého čísla vycházejí z vazeb", {k: g1["osoby"][i]["odkazy"]["P"] for k, i in graf.kekule(g1).items()} == {k: k for k in (1, 2, 3, 4, 5, 8, 16)})
    g1["osoby"].pop(graf.rejstrik(g1)[("P", 16)])
    ok("číslo smazané osoby se znovu nepřidělí", graf.nove_id(g1, "osoba") not in g0["osoby"] and graf.nove_id(g1, "osoba") == "O0009", g1["dalsi_osoba"])

    # --- import ---
    pok = copy.deepcopy(POKYNY)
    g = gi.vyrob(X, pok, ns, graf.prazdny(), "2026-01-01")
    R = graf.rejstrik(g)
    adam = g["osoby"][R[("uid", "U-ADAM")]]
    co = {}
    for u in adam["udaje"]:
        co.setdefault(u["co"], []).append(u)
    ok("import: všechny události zůstaly", set(co) == {"narozeni", "umrti", "pohreb", "povolani"}, co)
    ok("import: přesnost data", (co["umrti"][0]["datum"], co["umrti"][0]["presnost"], co["umrti"][0]["misto"]) == ("asi 11/1955", "asi", "Dolany"), co["umrti"])
    ok("oprava: platí křest, starý údaj zůstává jako vyvrácený", graf.hlavni(adam, "narozeni")["datum"] == "10. 10. 1902" and
       [u["jistota"] for u in co["narozeni"]] == ["vyvraceno", "dolozeno"], co["narozeni"])
    ok("oprava jména: tvar ze stromu zůstal", adam["jmeno"] == "Adam Vzor" and adam["dalsi_jmena"] == ["Adam Wzor"])
    ok("historie obsahuje opravu data i důvod", any(h["co"] == "narozeni" and h["z"] == "11. 10. 1902" and h["duvod"] == "platí křest" for h in g["revize"]), g["revize"])
    ok("úmrtí bez data a vdané jméno se neztratí", {u["co"] for u in g["osoby"][R[("uid", "U-EVA")]]["udaje"]} == {"umrti", "jmeno_po_snatku"})
    sv = next(s for s in g["svazky"].values() if len(s["partneri"]) == 2 and R[("uid", "U-EVA")] in s["partneri"])
    ok("svazek: druh, stav a rozmezí sňatku", (sv["typ"], sv["stav"], graf.hlavni(sv, "snatek")["datum"]) == ("manzelstvi", "rozvod", "mezi 1930 a 1932"), sv)
    pp = next(s for s in g["svazky"].values() if set(s["partneri"]) == {R[("P", 4)], R[("P", 5)]})
    ok("sňatek předků platí z osoby.py, jiný den ze stromu jen jako vyvrácený", not graf.hlavni(pp, "snatek") and pp["udaje"][0]["jistota"] == "vyvraceno", pp)
    marie = g["osoby"][R[("P", 5)]]["udaje"]
    ok("předek: „1. 1. 1905“ ze stromu se nezamění s „11. 1. 1905“ z osoby.py", [(u["datum"], u["jistota"]) for u in marie if u["co"] == "narozeni"] == [("1. 1. 1905", "vyvraceno")], marie)
    ok("předek: hlavní údaj se nekopíruje", all(not u.get("hlavni") for o in g["osoby"].values() if "P" in o["odkazy"] for u in o["udaje"]))
    e, w, i = graf.zkontroluj(g, ns, zap, LETOS)
    ok("kontrola: bez chyb a upozornění", not e and not w, e + w)
    text = json.dumps(g, ensure_ascii=False)
    ok("import podruhé dá totéž", json.dumps(gi.vyrob(X, copy.deepcopy(POKYNY), ns, json.loads(text), "2026-02-02"), ensure_ascii=False) == text)
    # --- u předka se ze stromu nesmí nic ztratit ---
    pridano = "1 DEAT\n2 DATE ABT 1961\n2 SOUR @S1@\n3 PAGE list 5\n1 OCCU kovář\n2 DATE ABT 1930\n2 PLAC Dolany\n1 OCCU rolník\n1 CENS dům 5\n2 DATE 2 JAN 1921\n2 AGE 20\n1 NOTE Poznámka ze stromu\n1 CHR\n2 DATE 9 AUG 1900\n"
    s2 = STROM.replace("1 FAMC @F1@\n1 FAMS @F2@\n0 @I2@", pridano + "1 FAMC @F1@\n1 FAMS @F2@\n0 @I2@", 1).replace("0 TRLR", "0 @S1@ SOUR\n1 TITL Stará kniha\n0 TRLR")
    s2 = s2.replace("1 MARR\n2 DATE BET 1930 AND 1932", "1 EVEN\n2 TYPE Marriage\n2 DATE 1931")
    ged2 = os.path.join(tmp, "strom2.ged")
    with open(ged2, "w", encoding="utf-8") as f:
        f.write(s2)
    gp = gi.vyrob(gi.cti_ged(ged2), copy.deepcopy(POKYNY), ns, graf.prazdny(), "2026-01-01")
    jo = [(u["co"], u.get("datum"), u.get("text", ""), u["jistota"]) for u in gp["osoby"][graf.rejstrik(gp)[("P", 4)]]["udaje"]]
    ok("předek: povolání, sčítání a poznámka ze stromu zůstaly", {("povolani", "asi 1930", "kovář", "pravdepodobne"), ("povolani", "", "rolník", "pravdepodobne"),
       ("scitani", "2. 1. 1921", "dům 5", "pravdepodobne"), ("krest", "9. 8. 1900", "", "pravdepodobne"), ("poznamka", "", "Poznámka ze stromu", "pravdepodobne")} <= set(jo), jo)
    um = next(u for u in gp["osoby"][graf.rejstrik(gp)[("P", 4)]]["udaje"] if u["co"] == "umrti")
    ok("předek: odporující přibližné úmrtí zůstalo jako vyvrácené i s citací zdroje", (um["datum"], um["jistota"], um["zdroje"][0]["citace"]) == ("asi 1961", "vyvraceno", [dict(nazev="Stará kniha", kde="list 5")]), um)
    ok("předek: „po 3. 3. 1861“ a „asi 1866“ jsou dvě možnosti, stejný údaj se neopakuje", [gi.u_predka(dict(datum=d, presnost=p, misto=m), f, True) for d, p, m, f in (
        ("asi 1866", "asi", "", ["† po 3. 3. 1861"]), ("1861", "rok", "", ["† 3. 3. 1861 Lhota"]), ("3. 3. 1861", "den", "Lhota 5", ["† 3. 3. 1861 Lhota"]),
        ("3. 3. 1861", "den", "Dolany", ["† 3. 3. 1861 Lhota"]), ("", "neznamo", "", []))] == ["nejiste", None, None, "pravdepodobne", "pravdepodobne"])
    ok("sňatek zapsaný jako obecná událost zůstal sňatkem", any(u["co"] == "snatek" and u.get("datum") == "1931" for z in gp["svazky"].values() for u in z["udaje"]))

    # --- stabilita po opravách a po novém exportu stromu ---
    prec = {f"I{k}": f"I{k + 70}" for k in range(1, 9)} | {f"F{k}": f"F{5 - k}" for k in range(1, 5)}
    X2 = STROM
    for a in prec:
        X2 = X2.replace(f"@{a}@", f"@#{a}@")
    for a, b in prec.items():
        X2 = X2.replace(f"@#{a}@", f"@{b}@")
    with open(ged, "w", encoding="utf-8") as f:
        f.write(X2)
    g2 = json.loads(text)
    iva = R[("uid", "U-IVA")]
    g2["osoby"][iva].update(jmeno="Ivana Vzorová", rucne=["jmeno"])
    g2["osoby"][iva]["udaje"].append(dict(co="narozeni", datum="6. 7. 1950", presnost="den", jistota="dolozeno", hlavni=True, zdroje=[dict(druh="rodina")]))
    g2["ukoly"][0]["stav"] = "vyreseno"
    g3 = gi.vyrob(gi.cti_ged(ged), copy.deepcopy(POKYNY), ns, g2, "2026-03-03")
    ok("přečíslovaný strom: každý má původní ID podle UID", {o["odkazy"].get("uid"): k for k, o in g3["osoby"].items()} == {o["odkazy"].get("uid"): k for k, o in g["osoby"].items()} and len(g3["svazky"]) == len(g["svazky"]))
    ok("přečíslovaný strom: vazby beze změny", {k: (z["partneri"], z["deti"]) for k, z in g3["svazky"].items()} == {k: (z["partneri"], z["deti"]) for k, z in g["svazky"].items()})
    ok("ruční oprava přežije nový import", g3["osoby"][iva]["jmeno"] == "Ivana Vzorová" and graf.hlavni(g3["osoby"][iva], "narozeni")["datum"] == "6. 7. 1950", g3["osoby"][iva])
    ok("vyřešená otázka zůstane vyřešená", g3["ukoly"][0]["stav"] == "vyreseno")
    ok("po ručních opravách graf prochází kontrolou", not graf.zkontroluj(g3, ns, zap, LETOS)[0], graf.zkontroluj(g3, ns, zap, LETOS)[0])

    # --- dávky ---
    c1 = gi.prevzit(g, {1}, graf.prazdny())
    ok("dávka 1: jen její osoby a předci, kontrola projde", sum("davka" in o for o in c1["osoby"].values()) == 2 and not graf.zkontroluj(c1, ns, zap, LETOS)[0], graf.zkontroluj(c1, ns, zap, LETOS)[0])
    postupne = c1
    for d in (2, 3, 4):
        postupne = gi.prevzit(g, {d}, postupne)
    ok("dávky po jedné = všechno najednou", set(postupne["osoby"]) == set(g["osoby"]) and {k: (set(z["partneri"]), {x["o"] for x in z["deti"]}) for k, z in postupne["svazky"].items()} ==
       {k: (set(z["partneri"]), {x["o"] for x in z["deti"]}) for k, z in g["svazky"].items()} and not any("ceka_na" in z for z in postupne["svazky"].values()))
    ok("dávka podruhé nic nezmění", gi.prevzit(g, {1}, c1) == c1)

    # --- kontrola najde chyby ---
    def rozbij(nazev, uprav, hledam, ns_=ns):
        x = json.loads(text)
        uprav(x)
        e = graf.zkontroluj(x, ns_, zap, LETOS)[0]
        ok("kontrola najde: " + nazev, any(hledam in t for t in e), e)
    a_, h_ = R[("uid", "U-ADAM")], R[("uid", "U-HANA")]
    rozbij("dvě ID pro jednu osobu", lambda x: x["osoby"][h_]["odkazy"].update(uid="U-ADAM"), "jen jedno ID")
    rozbij("neexistující zápis", lambda x: next(u for u in x["osoby"][a_]["udaje"] if u.get("hlavni") and u["co"] == "narozeni")["zdroje"][0].update(zapis="neni"), "neexistuje")
    rozbij("údaj bez zdroje", lambda x: x["osoby"][a_]["udaje"][0].update(zdroje=[]), "bez zdroje")
    rozbij("změněný text v SIDE", lambda x: x["osoby"][a_]["odkazy"].update(side=[[4, "Adam"]]), "neexistuje")
    rozbij("dvoje rodiče", lambda x: sv and x["svazky"][next(k for k, z in g["svazky"].items() if z is sv)]["deti"].append(dict(o=h_)), "dvoje rodiče")
    rozbij("dva hlavní údaje", lambda x: [u.update(hlavni=True, jistota="nejiste") for u in x["osoby"][a_]["udaje"] if u["co"] == "narozeni"], "dva hlavní")
    rozbij("žije a zároveň zemřel", lambda x: x["osoby"][a_].update(zije=dict(stav="zije")), "údaj o úmrtí")
    rozbij("ID nad počítadlem", lambda x: x.update(dalsi_osoba=3), "opakované přidělení")
    ns3 = copy.deepcopy(ns)
    ns3["P"][4], ns3["P"][5] = ns3["P"][5], ns3["P"][4]
    rozbij("přečíslovaní předci", lambda x: None, "změnilo se číslování", ns3)

    # --- soukromí ---
    n = soukromi.nastaveni({})
    ok("stav života má tři hodnoty", [soukromi.stav_zivota(1990, letos=LETOS), soukromi.stav_zivota(None, letos=LETOS), soukromi.stav_zivota(1910, letos=LETOS),
       soukromi.stav_zivota(1990, zije=True, letos=LETOS)] == ["neznamo", "neznamo", "zemrel", "zije"])
    ok("hranice lhůt", [soukromi.uroven("zemrel", 1996, letos=LETOS), soukromi.uroven("zemrel", 1997, letos=LETOS), soukromi.uroven("neznamo", letos=LETOS), soukromi.uroven("zemrel", letos=LETOS)] == ["plny", "omezeny", "skryt", "omezeny"])
    ok("„dcera žijícího Jana“ z roku 1890 není žijící", soukromi.predek(8, ns["P"][8], n, LETOS) == "plny")
    up, sporne = soukromi.redaktor(["Karel Čížek", "František Janota", "Jan Horna"], ["Jan Horna (1850)"], LETOS)
    ok("jména v různých pádech, spojky a dávní jmenovci", (up("Karla Čížka 1990"), up("synové František a Jan 1990"), up("Karel Čížek 1702"), up("Karel Čížek", 1700), up("s Karlem Čížkem"), up("Jan Horna 1990"), sporne, soukromi.redaktor(["Marek Malý"], [], LETOS)[0]("Marie Malá a Marka Malého 1990")) ==
       ("(žijící osoba) 1990", "synové František a Jan 1990", "Karel Čížek 1702", "Karel Čížek", "s (žijící osoba)", "Jan Horna 1990", ["Jan Horna"], "Marie Malá a (žijící osoba) 1990"),
       [up("Karla Čížka 1990"), up("synové František a Jan 1990"), up("s Karlem Čížkem"), sporne])
    hl = soukromi.hlidac_narozeni([("Adam Vzor", "3. 3. 1930", "plny"), ("Emil Vzor", "4. 4. 1940", "omezeny"), ("Hana Vzorová", "5. 5. 1944", "skryt"), ("Emil Vzor", "1950", "plny"),
                                   ("Hana Malá", "3. 3. 1930", "plny"), ("Iva Malá", "6. 6. 1951", "plny"), ("Ota Malý", "6. 6. 1951", "skryt")], LETOS)
    vs = ["Adam * 3. 3. 1930", "Emil * 4. 4. 1940", "Hana (* 5. 5. 1944)", "syn Petr, narozen 7. 7. 1985", "Emila (* 1950)", "Petra (* 1950)", "Iva * 6. 6. 1951", "Jan * 1. 1. 1890", "Eva * 1960, † 1961"]
    ok("narození v textu: zůstane jen doloženě zemřelým", [hl(x) for x in vs] == ["Adam * 3. 3. 1930", "Emil * 1940", "Hana (narození neuvedeno)", "syn Petr, (narození neuvedeno)", "Emila (* 1950)",
       "Petra (narození neuvedeno)", "Iva (narození neuvedeno)", "Jan * 1. 1. 1890", "Eva * 1960, † 1961"], [hl(x) for x in vs])
    ok("roky z různých zápisů", [soukromi.roky(y) for y in ("* 1950–1955", "† 1930", "1850 - 1910", "1840 – po 1870")] ==
       [(1950, None, False), (None, 1930, True), (1850, 1910, True), (1840, None, False)], [soukromi.roky(y) for y in ("* 1950–1955", "† 1930", "1850 - 1910", "1840 – po 1870")])

    # --- export webu ---
    export = os.path.join(proj, "tools", "export_web.py")

    def web(*args):
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", export, *args], capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            return None, r.stdout + r.stderr, ""
        w = os.path.join(proj, "web")
        gen = "\n".join(open(os.path.join(w, "src", "generated", f), encoding="utf-8").read() for f in sorted(os.listdir(os.path.join(w, "src", "generated"))))
        return json.load(open(os.path.join(w, "src", "data", "site.json"), encoding="utf-8")), r.stdout, gen
    bez, vypis, _ = web()
    ok("export bez graf.json projde a nic nepřidá", bez is not None and not bez.get("rodiny"), vypis)
    graf.uloz(g, os.path.join(data, "graf.json"))
    mist, vypis, gm = web()
    ok("místní web: předci, rodiny i statistiky beze změny", mist is not None and all(mist[k] == bez[k] for k in bez if k != "rodiny"), vypis)
    ok("místní web: další osoby se jmény", mist is not None and len(mist["rodiny"]["osoby"]) == 5 and "Hana Vzorová" in json.dumps(mist["rodiny"], ensure_ascii=False))
    ver, vypis, gv = web("--nasazeni")
    ok("veřejný export projde", ver is not None, vypis)
    if ver:
        t = json.dumps(ver, ensure_ascii=False)
        ok("veřejná data: nikde jméno žijící ani neznámé osoby", "Hana Vzorov" not in t and "Iva Vzorov" not in t and "(žijící osoba)" in t, re.findall(r".{60}(?:Hana|Iva) Vzorov.{30}", t))
        ok("veřejná data: životopis, povolání, příčina úmrtí a UID chybí", not any(x in t + gv for x in ("životopis Karla", "tajné povolání", "těžká nemoc", "Soukromá poznámka", "U-HANA", "Dolanech")))
        ok("veřejná data: Karel jen jméno a rok, Jana jen roky", (lambda p: p["Karel Vzor"]["facts"] == [] and p["Karel Vzor"]["y"] == "* 1940" and p["Jana Malá"]["facts"] == ["* 1972", "† 2015"])({p["name"]: p for p in ver["people"].values()}))
        ok("veřejná data: počet karet zůstává, žijící jsou bez jména", len(ver["rodiny"]["osoby"]) == 5 and sum(o["n"] == soukromi.ZIJICI for o in ver["rodiny"]["osoby"].values()) == 3, ver["rodiny"])
        ok("veřejná data: dávno zemřelí beze změny", next(p for p in ver["people"].values() if p["name"] == "Josef Vzor") == next(p for p in bez["people"].values() if p["name"] == "Josef Vzor"))
        img = set(os.listdir(os.path.join(proj, "web", "public", "img")))
        ok("obrázek žijící osoby z public/ zmizel, ostatní zůstaly", "foto_karel.jpg" not in img and "list_hana.jpg" not in img and {"foto_josef.jpg", "krest_adam.jpg"} <= img, img)
        ok("deník: jméno i v jiném pádu nahrazeno, jmenovkyně z roku 1702 zůstala", "Haně Vzorové" not in gv and "Hana Vzorová, čtvrtlánice" in gv, gv[-900:])
        ok("narození možného žijícího v textu se samo skryje", "narození neuvedeno" in gv and "1950" not in gv and "vynecháno" in vypis, vypis + gv[-900:])
        ok("statistika předků stejná ve veřejné i místní verzi", ver["stats"] == bez["stats"])
    nast = dict(nazev="Zkouška", prihlaseni=dict(odpoved="zkouska", otazka="?"), zijici_lokalne=True, soukromi=dict(vynechat=["denik.md"], nahradit={"Zkouška": "Rodina"}))
    zapis_json = lambda d: open(os.path.join(data, "web.json"), "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False))
    zapis_json(nast)
    ver3, vypis, _ = web("--nasazeni")
    ok("veřejná data: vynechaný deník je prázdný, náhrada provedená, nastavení ochrany v datech není", ver3 is not None and ver3["config"]["nazev"] == "Rodina"
       and "soukromi" not in ver3["config"] and not open(os.path.join(proj, "web", "src", "generated", "denik.md"), encoding="utf-8").read(), vypis)
    m3, vypis, _ = web()
    ok("místní web: deník i název zůstaly", m3 is not None and m3["config"]["nazev"] == "Zkouška" and open(os.path.join(proj, "web", "src", "generated", "denik.md"), encoding="utf-8").read(), vypis)
    zapis_json({k: v for k, v in nast.items() if k != "soukromi"})
    os.remove(os.path.join(data, "graf.json"))
    ver2, vypis, _ = web("--nasazeni")
    ok("bez grafu se žijící ze SIDE skryjí také", ver2 is not None and "Hana Vzorov" not in json.dumps(ver2, ensure_ascii=False), vypis)

    # --- kontrola.py ---
    kontrola = lambda: subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(proj, "tools", "kontrola.py")], capture_output=True, text=True, encoding="utf-8")
    k0 = kontrola()
    ok("kontrola.py bez graf.json o grafu mlčí", "graf:" not in k0.stdout and k0.returncode == 0, k0.stdout + k0.stderr)
    graf.uloz(g, os.path.join(data, "graf.json"))
    k1 = kontrola()
    ok("kontrola.py graf přečte, neznámý stav není chyba", k1.returncode == 0 and "nevíme" in k1.stdout, k1.stdout + k1.stderr)
    def gedcom():
        subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(proj, "tools", "ged_export.py"), "--bez-obrazku", "--prepsat"], capture_output=True)
        with open(os.path.join(proj, "pracovni", "rodokmen.ged"), encoding="utf-8-sig") as h:
            return h.read()
    t1 = gedcom()
    nedavny = json.loads(text)
    for u in nedavny["osoby"][a_]["udaje"]:
        if u["co"] in ("umrti", "pohreb"):
            u["datum"] = "2020"
    graf.uloz(nedavny, os.path.join(data, "graf.json"))
    ok("GEDCOM: o příbuzném z poznámek rozhoduje stav života z grafu", "Adam Vzor" in t1 and "Hana Vzorov" not in t1 and "Adam Vzor" not in gedcom(), t1[-1500:])
    spatny = json.loads(text)
    spatny["osoby"][a_]["udaje"][0]["zdroje"] = []
    graf.uloz(spatny, os.path.join(data, "graf.json"))
    k2 = kontrola()
    ok("kontrola.py skončí chybou, když je graf špatně", k2.returncode == 1 and "bez zdroje" in k2.stdout, k2.stdout + k2.stderr)
    p = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(proj, "tools", "graf.py"), "osoba", "Adam"], capture_output=True, text=True, encoding="utf-8")
    ok("graf.py osoba najde člověka podle jména", p.returncode == 0 and "Adam Vzor" in p.stdout, p.stdout + p.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(VYSLEDKY)} z {len(VYSLEDKY)} v pořádku")
if __name__ == "__main__":
    sys.exit(0 if all(VYSLEDKY) else 1)


def test_vse():
    assert all(VYSLEDKY)
