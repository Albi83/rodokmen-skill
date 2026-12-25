"""Testy tištěné knihy: tools/sazba.py (typografie) a tools/kniha.py nad ukázkovou rodinou (jen HTML, bez prohlížeče).

Z kořene repozitáře:
  python3 -I tests/kniha/test_kniha.py
  (Windows: python -I -X utf8 tests/kniha/test_kniha.py)
Založí dočasný projekt s ukázkovými daty (novy_projekt.py --ukazka), knihu sestaví s --bez-pdf a kontroluje HTML.
"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKILL = os.path.join(REPO, "skills", "rodokmen")
NBSP = "\u00a0"
vysledky = []


def ok(nazev, podminka, detail=""):
    vysledky.append(bool(podminka))
    print(("OK   " if podminka else "CHYBA"), nazev, "" if podminka else detail)


spec = importlib.util.spec_from_file_location("sazba", os.path.join(SKILL, "tools", "sazba.py"))
sazba = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sazba)

ok("předložka v", sazba.typo("bydlel v Holicích") == f"bydlel v{NBSP}Holicích")
ok("dvě předložky za sebou", sazba.typo("a v lese") == f"a{NBSP}v{NBSP}lese")
ok("datum", sazba.typo("14. 2. 1890") == f"14.{NBSP}2.{NBSP}1890")
ok("čp.", sazba.typo("čp. 112") == f"čp.{NBSP}112")
ok("rozsah let", sazba.typo("1850-1910") == "1850–1910")
ok("rozsah let s pomlčkou", sazba.typo("1850 - 1910") == f"1850{NBSP}– 1910")
ok("pomlčka ve větě zůstane", sazba.typo("kovář - a mlynář") == f"kovář{NBSP}– a{NBSP}mlynář")
ok("pomlčka ve větě na čárku", sazba.typo("kovář - a mlynář", carky=True) == f"kovář, a{NBSP}mlynář")
ok("uvozovky", sazba.typo('řekl "dost"') == "řekl „dost“")
ok("symbol narození", sazba.typo("* 1890 Holice") == f"*{NBSP}1890 Holice")
ok("inline kurzíva, ne hvězdička narození", sazba.inline("*Liber natorum*, * 1890") == f"<em>Liber natorum</em>, *{NBSP}1890")

spec = importlib.util.spec_from_file_location("kniha", os.path.join(SKILL, "tools", "kniha.py"))
kniha_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kniha_mod)
slova = ("rok", "roky", "let")
ok("skloňování let", [kniha_mod.sklon(n, slova) for n in (1, 3, 5, 12, 21, 22, 34, 112)] ==
   ["rok", "roky", "let", "let", "let", "roky", "roky", "let"])
jmena = ["Řehoř", "Rada", "Šimek", "Sedlák", "Chalupa", "Hora", "Cibulka", "Čech", "Žák", "Zeman", "Ábel"]
ok("české řazení (č, ch, ř, š, ž)", sorted(jmena, key=kniha_mod.sazba_klic) ==
   ["Ábel", "Cibulka", "Čech", "Hora", "Chalupa", "Rada", "Řehoř", "Sedlák", "Šimek", "Zeman", "Žák"])
ok("písmeno rejstříku Ch", kniha_mod.pismeno_abecedy("Chalupa") == "Ch" and kniha_mod.pismeno_abecedy("Ábel") == "A")
K_ = kniha_mod


class Kn:   # malá náhrada za Kniha: jen to, co čtou testované funkce
    def __init__(self, dok, zijici=()):
        self.d = {"P": {n: {"n": f"Osoba {n}", "y": "* 1990" if n in zijici else "1890–1950", "f": []} for n in (4, 5, 6, 7)}, "DOK": dok}
        self.mnoz = set(self.d["P"])

    def kanon(self, n):
        return n


# PDF pro tiskárnu: vznikne, jen když strany sedí s knihou; prohlížeč nahrazuje zápis HTML do souboru
zaloha = K_.chrome_pdf, K_.text_pdf, K_.odstran_kotvy
with tempfile.TemporaryDirectory() as td:
    hp, out, tisk = (os.path.join(td, f) for f in ("kniha.html", "kniha_x.pdf", "kniha_x_tiskarna.pdf"))
    open(hp, "w", encoding="utf-8").write("<style>/*styl.css*/</style><body>")
    videno = []

    def falesny_chrome(h, p):
        videno.append(open(h, encoding="utf-8").read())
        shutil.copyfile(h, p)

    K_.chrome_pdf, K_.odstran_kotvy = falesny_chrome, lambda *a: None
    try:
        import pymupdf
        skutecne = pymupdf.open()
        for _ in range(2):
            skutecne.new_page(width=216 / 25.4 * 72, height=303 / 25.4 * 72)
        skutecne.save(os.path.join(td, "s.pdf"))
        K_.chrome_pdf = lambda h, p: (videno.append(open(h, encoding="utf-8").read()), shutil.copyfile(os.path.join(td, "s.pdf"), p))
    except ImportError:
        pymupdf = None
    knizka = type("X", (), {"strany": {"c-1": 1}})()
    K_.text_pdf = lambda p: "QQc-1QQ\f\f"
    if pymupdf:
        K_.pro_tiskarnu(knizka, hp, out)
        r = pymupdf.open(tisk)[1].trimbox
        ok("PDF pro tiskárnu má ořez na A4", [round(x * 25.4 / 72) for x in (r.x0, r.y0, r.width, r.height)] == [3, 3, 210, 297], r)
        ok("spadávka se připojí až za vlastní styl", "size: 216mm 303mm" in videno[-1].split("/*styl.css*/")[1])
    K_.text_pdf = lambda p: "\fQQc-1QQ\f"
    K_.pro_tiskarnu(knizka, hp, out)
    ok("posunuté strany: PDF pro tiskárnu nevznikne", not os.path.exists(tisk) and len(videno) >= 1)
K_.chrome_pdf, K_.text_pdf, K_.odstran_kotvy = zaloha

puvodni, K_.zdroj_obrazku = K_.zdroj_obrazku, lambda m: None if "chybi" in m else m
DOK = [{"img": "foto_hrob_novakovi", "osoby": [4, 5]}, {"img": "foto_oslava", "osoby": [4, 5, 6]}, {"img": "foto_svatba", "osoby": [5, 4]},
       {"img": "foto_v_dilne", "osoby": [4]}, {"img": "Portrét_dedy", "osoby": [4]}, {"img": "krestni_list", "osoby": [4]},
       {"img": "foto_chybi", "osoby": [6]}, {"img": "foto_x", "popis": "Dům čp. 5", "osoby": [6]}]
img = lambda kn, os_: [x["img"] for x in K_.podoby(kn, os_)]
ok("společná fotka: právě ti dva, bez hrobu", img(Kn(DOK), [4, 5]) == ["foto_svatba"], img(Kn(DOK), [4, 5]))
ok("portrét má přednost, doklad není podoba", img(Kn(DOK), [4]) == ["Portrét_dedy", "foto_v_dilne"], img(Kn(DOK), [4]))
jina = [{"img": "foto_marie_domeckova", "popis": "Marie před domem. Rodinný doklad, archiv rodiny", "osoby": [4]},
        {"img": "foto_hřbitov", "osoby": [4]}, {"img": "foto_domu", "osoby": [4]}, {"img": "foto_y", "popis": "Hrob dědy", "osoby": [4]}, {}]
ok("příjmení a slovo v popisku fotku nevyřadí, hřbitov a dům ano", img(Kn(jina), [4]) == ["foto_marie_domeckova"], img(Kn(jina), [4]))
bez_dat = Kn(DOK)
bez_dat.d["P"][4]["y"] = ""
ok("osoba bez jediného data může žít: bez fotky", img(bez_dat, [4]) == [])
ok("hvězdička z markdownu bez lomítka", K_.inline(r"Jan (\* 1986), *kurzíva*, \*1990", None) == f"Jan (*{NBSP}1986), <em>kurzíva</em>, *1990",
   K_.inline(r"Jan (\* 1986), *kurzíva*, \*1990", None))
pribuzni = lambda t: [m.group(1) for m in K_.PRIBUZNI.finditer(t)]
ok("příbuzenská slova", len(pribuzni("Dědeček Jan, pradědečka, babička, děda, tátou, maminky, starý otec, prastarej mamy, mamince, maminčin, mamičce, mamku")) == 12,
   pribuzni("Dědeček Jan, pradědečka, babička, děda, tátou, maminky, starý otec, prastarej mamy, mamince, maminčin, mamičce, mamku"))
ok("jiná slova nejsou příbuzní", pribuzni("dědina, dědic, porodní bába, máme, mám, otec Jana, dedina, starý mlýn, matrika, tatarka") == [])
ok("jméno jen „?“", K_.krestni("?") == "")
ok("chybějící soubor a snímek domu se nepoužijí", img(Kn(DOK), [6]) == [])
ok("žijící bez fotky", img(Kn(DOK, zijici=(5,)), [4, 5]) == [] and img(Kn(DOK, zijici=(4,)), [4]) == [])
K_.zdroj_obrazku = puvodni
ok("iniciála jen u prvního odstavce", K_.iniciala("<h3>A</h3><p>Jan</p><p>Eva</p>") == '<h3>A</h3><p class="prvni inic">Jan</p><p>Eva</p>')
ok("otevřený rozsah = žije", kniha_mod.zije({"y": "1960–"}) and not kniha_mod.zije({"y": "1890–1944"}))

tmp = tempfile.mkdtemp(prefix="kniha_test_")
try:
    proj = os.path.join(tmp, "projekt")
    r = subprocess.run([sys.executable, "-I", os.path.join(SKILL, "tools", "novy_projekt.py"), proj, "--ukazka"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok("ukázkový projekt založen", r.returncode == 0, r.stdout[-400:] + r.stderr[-400:])
    ok("písma knihy v projektu", os.path.exists(os.path.join(proj, "kniha", "pisma", "Newsreader-Regular.ttf")))
    ok("kniha.py a sazba.py v tools/", all(os.path.exists(os.path.join(proj, "tools", f)) for f in ("kniha.py", "sazba.py")))
    kniha = [sys.executable, "-I", "-X", "utf8", os.path.join(proj, "tools", "kniha.py")]
    r = subprocess.run(kniha + ["init"], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=proj)
    ok("init", r.returncode == 0 and os.path.exists(os.path.join(proj, "kniha", "varianty.json")), r.stderr[-400:])
    p = os.path.join(proj, "kniha", "varianty.json")
    konf = json.load(open(p, encoding="utf-8"))
    konf["varianty"]["hlavni"].update(jmeno="Petr Novák", genitiv="Petra", rod="m", podnazev="Novákovi a Kučerovi")
    konf["varianty"]["sk"] = dict(konf["varianty"]["hlavni"], jazyk="sk")
    json.dump(konf, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run(kniha + ["hlavni", "--bez-pdf"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=proj)
    ok("sestavení HTML", r.returncode == 0, r.stdout[-600:] + r.stderr[-600:])
    h = open(os.path.join(proj, "kniha", "vystup", "hlavni", "kniha.html"), encoding="utf-8").read()
    for k in ("c-1", "k-nejblizsi", "k-vejir", "c-2", "r8", "r15", "c-3", "k-mapa", "k-doba", "c-4", "k-konec",
              "k-predkove", "k-prilohy"):
        ok(f"kapitola {k}", f"QQ{k}QQ" in h)
    ok("pořadí: části I–IV, pak rodinné listy a přílohy",
       h.index("QQc-1QQ") < h.index("QQc-2QQ") < h.index("QQc-3QQ") < h.index("QQc-4QQ") < h.index("QQk-predkoveQQ")
       < h.index("QQk-prilohyQQ"))
    rod8 = h[h.index("QQr8QQ"):h.index("QQr9QQ")]
    ok("příběh s rod: 8 je v kapitole Nováků", re.search(r"Kovář\sJakub\sa\sdům", rod8))
    ok("kontext rodu: vztah ke čtenáři", re.search(r"Tohle\sje\srod\stvého\spradědečka\sJana,\statínka\stvého\sdědečka\sFrantiška", rod8))
    ok("hlas rodiny na otvíráku", "Vyprávěl tvůj táta Josef" in rod8)
    ok("stará mapa a dům se zlatým kroužkem", 'class="otv-img"' in rod8 and 'class="kruh' in rod8)
    ok("rodinné jméno Novákovi, bez Po meči a V číslech", "Novákovi" in h and "Po meči" not in h and "V číslech" not in h)
    ok("každý rod má vlastní výřez staré mapy", len(set(re.findall(r"img/stara_([\w-]+)\.jpg", h))) == 8)
    ok("mapa s reliéfem a větou o rodech", '<image href="img/relief.jpg"' in h and re.search(r"Na\strzích\sa\spoutích", h))
    ok("časová osa", h.count('class="osa-u') >= 5)
    nejbl = h[h.index("QQk-nejblizsiQQ"):h.index("QQk-vejirQQ")]
    ok("žijící rodiče v části I jen jménem", "Josef Novák" in nejbl and "1952" not in nejbl and "1955" not in nejbl)
    ok("statická písma z kniha/pisma (ne variabilní: Type3 v PDF)", "Newsreader-Regular.ttf" in h and "font-variation-settings" not in h)
    ok("zápis z kapitoly rodu se v rodinných listech neopakuje", len(re.findall(r"img/z_ukazka_krest_jan_novak_1890[\w-]*\.jpg", h)) == 1)
    ok("prameny po archivech", h.count('class="pr-arch"') >= 1 and h.count("SOA Zámrsk") == 1)
    ok("číslo předka není pod značkou strany", ".rl-hl .kotva { right: 0;" in h)
    ok("společná fotka prarodičů místo rámečku", 'class="par-foto"' in nejbl and "foto_ukazka_svatba" in nejbl
       and nejbl.count('class="ram-foto"') == 3, nejbl.count('class="ram-foto"'))
    vejir = h[h.index('<svg class="vejir"'):]
    vejir = vejir[:vejir.index("</svg>")]
    velikosti = [float(x) / 0.3528 for x in re.findall(r'<text transform[^>]*style="font-size:([\d.]+)px"', vejir)]
    ok("vějíř: jména předků aspoň 5,5 b.", len(velikosti) > 80 and min(velikosti) >= 5.5, velikosti and min(velikosti))
    ok("zápatí s názvem rodu", re.search(r'@page pata\d+ \{ @bottom-right \{ content: "Novákovi"', h) and "page:pata" in rod8)
    ok("dlouhé rody mají otvírák", "rod-kratky" not in h[h.index("<body>"):])
    ok("obálka bez fotky má kresbu vějíře", 'class="ob-kresba"' in h)
    nevime = h[h.index("QQx-nevimeQQ"):h.index("QQx-otazkyQQ")]
    ok("co ještě nevíme: nejvýš tři otázky", 1 <= nevime.count('class="otazka') <= 3, nevime.count('class="otazka'))
    otazky = h[h.index("QQx-otazkyQQ"):h.index("QQx-hloubkaQQ")]
    n_ot = otazky.count('class="otazka cislovana"')
    ok("otázky pro rodinu: 3 až 9", 3 <= n_ot <= 9, n_ot)
    ok("otázka s věkem předka", re.search(r"tehdy měla?\s\d+\s(let|roky)", otazky))
    roky = [int(x) for x in re.findall(r"V\s\w+\s(19\d\d)", otazky)]
    ok("rok v otázkách roste", len(roky) >= 2 and roky == sorted(roky), roky)
    ok("tvar podle čtenáře (rod m)", "chtěl být" in h and "chtěl(a)" not in h)
    ok("tvůj příběh: osm stran s řádky", h[h.index("QQx-pribehQQ"):].count('class="psani') == 8)
    ok("žijící bez faktů", "1980 Pardubice" not in h)
    ns = {}
    exec(open(os.path.join(proj, "data", "osoby.py"), encoding="utf-8").read(), ns)
    zijici = [x["n"] for x in ns["P"].values() if kniha_mod.zije(x)]
    vety = re.findall(r"[^.?]*se\svzali[^.?]*", otazky)
    ok("svatby jen zemřelých", zijici and not any(z in v for z in zijici for v in vety), vety)
    ok("bez žargonu (Ukázka) z faktů", "(Ukázka" not in h[h.index("QQk-predkoveQQ"):h.index("QQk-konecQQ")])
    ok("rejstřík jmen", "QQk-seznamQQ" in h and 'class="rj"' in h)
    ok("pevná mezera v textu", NBSP in h)
    r = subprocess.run(kniha + ["sk", "--bez-pdf"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=proj)
    hs = open(os.path.join(proj, "kniha", "vystup", "sk", "kniha.html"), encoding="utf-8").read()
    ok("slovenská varianta", r.returncode == 0 and "Teraz je rad na tebe" in hs and "Otázky pre rodinu" in hs, r.stderr[-400:])

    # malý strom bez nastavení, příběhů a map
    maly = os.path.join(tmp, "maly")
    subprocess.run([sys.executable, "-I", os.path.join(SKILL, "tools", "novy_projekt.py"), maly], capture_output=True)
    lide = {1: ("Petra Malá", "* 1990"), 2: ("Jan Malý", "* 1960"), 3: ("Eva Tichá", "* 1962"), 4: ("Josef Malý", "1930–1999"),
            5: ("Marie Dlouhá", "1933–2005"), 6: ("Karel Tichý", "1935–2001"), 7: ("Anna Krátká", "1938–2010")}
    osoby = {n: dict(n=j, y=y, st="fam", f=["vojenská služba: útvar 21"] if n == 4 else [], r=[], note="", sex="FM"[n % 2 == 0])
             for n, (j, y) in lide.items()}
    open(os.path.join(maly, "data", "osoby.py"), "w", encoding="utf-8").write(
        f"P = {osoby!r}\nSAME = {{}}\nLINES = {{}}\nSIDE = []\nISSUES = []\n")
    kniha = [sys.executable, "-I", "-X", "utf8", os.path.join(maly, "tools", "kniha.py")]
    subprocess.run(kniha + ["init"], capture_output=True, cwd=maly)
    r = subprocess.run(kniha + ["vse", "--bez-pdf"], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=maly)
    hm = open(os.path.join(maly, "kniha", "vystup", "hlavni", "kniha.html"), encoding="utf-8").read()
    hm = hm[hm.index("<body>"):]
    ok("malý strom: krátké rody za sebou v jedné sekci",
       hm.count('class="rod-kratky"') == 4 and hm.count("rody-kratke") == 1 and 'class="strana otv' not in hm)
    ok("bez nastavení: 2. pád z dat na obálce", "Předkové Petry" in hm)
    ok("bez nastavení: běh řekne, co chybí", all(x in r.stdout for x in ("jmeno:", "genitiv:", "Marie Dlouhá", "kniha_podklady.py")), r.stdout)
    ok("popis s dvojtečkou není řemeslo", "Vojenská služba: útvar" in hm.replace(NBSP, " ") and "Byl vojenská" not in hm.replace(NBSP, " "))
    vejir = hm[hm.index('<svg class="vejir"'):]
    # předek dvakrát (alias mimo P), fotka bez popisku, otec bez fotky a bez poznámky
    osoby[2].update(y="1960–2015")
    del osoby[6]
    open(os.path.join(maly, "data", "osoby.py"), "w", encoding="utf-8").write(
        f"P = {osoby!r}\nSAME = {{6: 4}}\nLINES = {{}}\nSIDE = []\nISSUES = []\n")
    shutil.copyfile(os.path.join(SKILL, "template", "ukazka_vyrezy", "foto_ukazka_svatba.jpg"), os.path.join(maly, "vyrezy", "foto_a.jpg"))
    json.dump([{"img": "foto_a", "popis": None, "osoby": [4, 5]}], open(os.path.join(maly, "data", "dokumenty.json"), "w", encoding="utf-8"))
    r = subprocess.run(kniha + ["vse", "--bez-pdf"], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=maly)
    ok("alias ve vějíři a fotka bez popisku", r.returncode == 0, r.stderr[-300:])
    ok("zemřelý rodič bez fotky je ve výpisu", "Jan Malý" in r.stdout, r.stdout)
    # kniha pro otce: texty psané z pohledu osoby č. 1
    osoby[8] = dict(osoby[4], n="Josef Malý starší", y="1900–1970")
    osoby[10] = dict(osoby[4], n="Karel Dlouhý", y="1902–1980")
    open(os.path.join(maly, "data", "osoby.py"), "w", encoding="utf-8").write(
        f"P = {osoby!r}\nSAME = {{}}\nLINES = {{8: ('Malí', 'Dědeček Josef byl kovář.'), 10: ('Dlouzí', 'V matrice „dědeček dítěte“.')}}\nSIDE = []\nISSUES = []\n")
    vp = os.path.join(maly, "kniha", "varianty.json")
    konf = json.load(open(vp, encoding="utf-8"))
    konf["varianty"]["otec"] = {"ego": 2}
    json.dump(konf, open(vp, "w", encoding="utf-8"))
    for f, tx in (("kniha/texty/zivotopisy_a.json", '{"4": "Děda Josef byl kovář."}'),
                  ("data/pribeh_a.md", "---\ntitle: Dílna\nlead: Jak babička přišla\n---\nText.\n"),
                  ("data/pribeh_mamin.md", "---\ntitle: Mlýn\nrod: 7\n---\nDědeček mlel.\n")):
        open(os.path.join(maly, f), "w", encoding="utf-8").write(tx)
    r = subprocess.run(kniha + ["vse", "--bez-pdf"], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=maly)
    prvni, otec = r.stdout.split("\notec: ", 1)
    ho = open(os.path.join(maly, "kniha", "vystup", "otec", "kniha.html"), encoding="utf-8").read()
    ok("kniha pro otce: společná fotka jeho rodičů místo dvou rámečků", ho.count('<div class="rodice-spolu"') == 1 and "foto_a" in ho
       and '<div class="rodice">' not in ho and "Marie Dlouhá" not in otec.split("dokumenty.json")[-1].split("\n")[0])
    ok("příběh máminy rodiny není v knize pro otce", "Mlýn" not in ho and "Dílna" in ho and "pribeh_mamin" not in otec
       and "Mlýn" in open(os.path.join(maly, "kniha", "vystup", "hlavni", "kniha.html"), encoding="utf-8").read())
    ok("kniha pro otce hlásí „dědečka“ v LINES, citaci ne", "LINES 8 („Dědeček“)" in otec and "LINES 10" not in otec
       and "životopis 4 („Děda“)" in otec and "pribeh_a.md („babička“)" in otec and "z pohledu" not in prvni, r.stdout + r.stderr[-300:])
    ok("malý strom: vějíř jen o kruh dál", vejir[:vejir.index("</svg>")].count("<path") == 2 + 4 + 8)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{sum(vysledky)}/{len(vysledky)} prošlo")
sys.exit(0 if all(vysledky) else 1)
