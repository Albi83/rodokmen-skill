#!/usr/bin/env python3
"""Rodinná kniha k tisku (PDF A4, kroužková vazba) z dat rodokmenu: reference/kniha.md.

Použití (z kořene projektu):
  python3 -I tools/kniha.py init                        založí kniha/varianty.json a kniha/texty/
  python3 -I tools/kniha.py <varianta> [<varianta> …]   kniha → kniha/vystup/kniha_<varianta>.pdf (ke čtení a domácímu
                                                        tisku) a kniha_<varianta>_tiskarna.pdf (se spadávkou)
  python3 -I tools/kniha.py vse                         všechny varianty
Volby:
  --bez-pdf       jen HTML (kniha/vystup/<varianta>/kniha.html), rychlá kontrola bez prohlížeče
  --jazyk cs|sk   přebije jazyk z kniha/varianty.json

Kniha = všichni předkové osoby `ego` (Kekulého číslo) z data/osoby.py ve čtyřech částech: I. Tvoji nejbližší
(rodiče a prarodiče jako lidé, vzpomínky, vějíř), II. Rody (kapitola na každý rod z LINES: stará mapa domovské
obce, linie ke čtenáři, příběh z data/pribeh*.md s `rod:`, dům z data/domy.json, zápis z matriky), III. Kraj a doba
(mapa s reliéfem a řekami, časová osa, kontext), IV. Teď je řada na tobě (otázky a stránky na vlastní příběh).
Vzadu rodinné listy, rejstřík a prameny. Mapové podklady stáhne tools/kniha_podklady.py do kniha/podklady/.
Ručně psané texty v kniha/texty/ mají přednost. PDF tiskne Chrome, Chromium nebo Edge v několika průchodech, aby seděla čísla stran
v obsahu, v seznamu předků a v odkazech „(s. N)“.

Výchozí verzi napsal borisbosiak (fork rodokmen v2, MIT); sazba, vzhled, rodinné listy a závěrečná kapitola
jsou z Rodokmen Matrika.
"""
import datetime, glob, html, json, math, os, re, shutil, subprocess, sys
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import sazba  # noqa: E402

ROOT = os.path.dirname(TOOLS)
KN = os.path.join(ROOT, "kniha")
TEXTY = os.path.join(KN, "texty")
VYSTUP = os.path.join(KN, "vystup")
PISMA = os.path.join(KN, "pisma")

CHROME = next((c for c in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           "/Applications/Chromium.app/Contents/MacOS/Chromium",
                           "C:/Program Files/Google/Chrome/Application/chrome.exe",
                           "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
                           "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
                           "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
                           "google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
               if os.path.exists(c) or shutil.which(c)), None)
MAGICK = shutil.which("magick") or (shutil.which("convert") if os.name != "nt" else None)   # convert.exe ve Windows je jiný nástroj
E = html.escape

ST_ZNAK = {"doc": "✓", "prob": "≈", "plow": "?", "fam": "◆", "mh": "?", "unk": "·"}
def znacka(s):
    """Značka jistoty: ✓ a ◆ jako malé SVG (písma knihy je nemají; náhradní písmo by v PDF bylo Type3)."""
    if s == "doc":
        return ('<svg class="zn-svg" viewBox="0 0 10 10"><path d="M1.6 5.3 4.1 7.7 8.6 2.4" fill="none" '
                'stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    if s == "fam":
        return '<svg class="zn-svg" viewBox="0 0 10 10"><path d="M5 1.6 8.4 5 5 8.4 1.6 5Z" fill="currentColor"/></svg>'
    return ST_ZNAK.get(s, "·")


def svg_text(attrs, cls, text, r=.3):
    """Popisek mapy se světlým okrajem z vyplněných kopií (obtažený text by Chrome vložil jako Type3)."""
    d = [(r, 0), (-r, 0), (0, r), (0, -r), (r * .7, r * .7), (-r * .7, r * .7), (r * .7, -r * .7), (-r * .7, -r * .7)]
    return ("".join(f'<text {attrs} dx="{dx:.2f}" dy="{dy:.2f}" class="{cls} halo">{text}</text>' for dx, dy in d)
            + f'<text {attrs} class="{cls}">{text}</text>')


BARVY = ["#16233F", "#C29A45", "#8E2C2C", "#2E7A78", "#6C79B0", "#6B8E3A", "#B4653A", "#7B4F8E"]   # rody: navzájem rozlišitelné

# ───────────────────────── texty rozhraní (cs / sk) ─────────────────────────
T = {
 "cs": dict(
  druh={"N": "Křest", "O": "Sňatek", "Z": "Úmrtí", "I": "Rejstřík", "S": "Sčítání", "J": "Jiný záznam", "D": "Dokument",
        "G": "Pozemková kniha"},
  zaznam="Záznam",
  st={"doc": "doloženo", "prob": "pravděpodobně", "plow": "málo jisté", "fam": "podle rodiny",
      "mh": "z cizího rodokmenu", "unk": "neznámé"},
  legenda={"doc": "přečteno přímo v zápisu v matrice nebo v úředním dokladu.",
           "prob": "všechno sedí (jméno, místo, věk, rodiče, kmotři), jen přímý doklad spojení chybí.",
           "plow": "jedna z možností; uvádíme ji, aby bylo vidět, kam stopa vede.",
           "fam": "podle rodinných dokladů a vzpomínek."},
  symboly="* narození · × sňatek · † úmrtí · čp. číslo popisné domu",
  k_vejir="Vějíř předků", k_mapa="Kde žili", k_rody="Rody", k_pribehy="Příběhy",
  k_predkove="Rodinné listy", k_konec="Teď je řada na tobě", k_prilohy="Přílohy", obsah="Obsah",
  p_zoznam="Seznam předků", p_pramene="Prameny", p_obrazky="Zdroje obrázků",
  obalka_pre="Předkové {genitiv}",
  tiraz=("Sestaveno {datum} z farních matrik, sčítání lidu, pozemkových knih a rodinných dokladů a vzpomínek. "
         "Kniha obsahuje údaje o žijících příbuzných, je jen pro rodinu."),
  zadna="Kniha je jen pro rodinu.", obalka_bez="Rodinná kniha",
  uvod_jistota=("Ne všechno je stejně jisté. Matriky neznaly rodná čísla, lidé měli stejná jména a farář se ve věku "
                "často spletl o celé roky. Proto má každý předek značku, jak moc mu můžeme věřit:"),
  uvod_cisla=("Každý předek má v knize své číslo. Otec osoby s číslem <i>n</i> má číslo 2<i>n</i>, matka 2<i>n</i>+1: "
              "{jmeno} má jedničku, rodiče dvojku a trojku, prarodiče čísla 4 až 7. Jméno předka najdete "
              "v rejstříku na konci knihy, i se stranou, kde o něm píšeme."),
  vejir_pop="Zatím neznámé předky ukazují prázdná pole. Barva pole říká, jak jistý je předek.",
  vzpominky="Co se v rodině vypráví",
  predkove_lead=("Všichni předkové, které známe, pokolení po pokolení. Nejbližší rodiny mají celý list s údaji "
                 "ze zápisů, ti nejvzdálenější jeden řádek: jméno, roky, obec a řemeslo."),
  p_rejstrik="Rejstřík jmen",
  gen={1: "Rodiče", 2: "Prarodiče", 3: "Praprarodiče", 4: "Prapraprarodiče"}, gen_n="{g}. pokolení",
  gen_pod="{n} {slovo}, narozeni zhruba {a}–{b}",
  rodice="Rodiče: {x}", nezn_o="otec neznámý", nezn_m="matka neznámá",
  dvakrat="v rodokmenu dvakrát", zije="žije", side="Sourozenci a blízcí",
  snimek="snímek", zapisy="Zápisy:", tab=("č.", "jméno", "roky", "s."),
  pocet_z=("zápis", "zápisy", "zápisů"),
  pramene_text="Matriky a soupisy, ze kterých pocházejí zápisy v této knize.",
  obrazky_text="Výřezy zápisů: snímky matrik z digitálních archivů. Polohy obcí: OpenStreetMap.",
  obr="obr.", s="s.", podle_rodiny="(podle rodiny)",
  vztah=dict(o="otec", m="matka", o2="dědeček", m2="babička", pre="pra", o_n="předek v {g}. pokolení",
             m_n="předkyně v {g}. pokolení"),
  # závěrečná kapitola
  konec_lead=("Kniha končí u tebe. Ještě to ale není všechno: pár věcí zatím nevíme, na mnohé se dá zeptat "
              "těch, kdo pamatují, a tvůj vlastní příběh do knihy patří stejně jako příběhy předků."),
  k_nevime="Co ještě nevíme", nevime_lead="Víš něco? Zapiš to sem, ať se to neztratí.",
  nevime_gen="Z {k} prapraprarodičů ({g}. pokolení) zatím známe {z}.",
  nevime_gen0="Z {k} prapraprarodičů ({g}. pokolení) zatím neznáme nikoho.",
  k_otazky="Otázky pro rodinu", otazky_lead=("Seřazené podle času. Zeptej se, dokud je koho, a odpovědi si zapiš "
                                             "pod otázku, i když jsou krátké."),
  k_hloubka="Otázky k zamyšlení", hloubka_lead="Na tyhle odpovídáš sám sobě. Klidně až za pár let.",
  k_pribeh="Tvůj příběh", pribeh_lead=("Napiš, co chceš, aby o tobě jednou věděli ti, kdo přijdou po tobě. "
                                       "Stačí pár vět ke každé otázce."),
  k_fotky="Fotografie", fotky_lead="Místo pro fotky, které do knihy patří.", fotka="sem patří fotka",
  predel_podpis="jméno a datum, kdy začínáš psát",
  k_potomci="Ti, kdo přijdou po mně", potomci_lead="Doplň jména, data a místa.",
  potomci=("já", "děti", "vnoučata"),
  roky_slova=("rok", "roky", "let"),
 ),
 "sk": dict(
  druh={"N": "Krst", "O": "Sobáš", "Z": "Úmrtie", "I": "Register", "S": "Sčítanie", "J": "Iný záznam", "D": "Dokument",
        "G": "Pozemková kniha"},
  zaznam="Záznam",
  st={"doc": "doložené", "prob": "pravdepodobne", "plow": "málo isté", "fam": "podľa rodiny",
      "mh": "z cudzieho rodokmeňa", "unk": "neznáme"},
  legenda={"doc": "prečítané priamo v zápise v matrike alebo v úradnom doklade.",
           "prob": "všetko sedí (meno, miesto, vek, rodičia, krstní), len priamy doklad spojenia chýba.",
           "plow": "jedna z možností; uvádzame ju, aby bolo vidno, kam stopa vedie.",
           "fam": "podľa rodinných dokladov a spomienok."},
  symboly="* narodenie · × sobáš · † úmrtie · č. d. číslo domu",
  k_vejir="Vejár predkov", k_mapa="Kde žili", k_rody="Rody", k_pribehy="Príbehy",
  k_predkove="Rodinné listy", k_konec="Teraz je rad na tebe", k_prilohy="Prílohy", obsah="Obsah",
  p_zoznam="Zoznam predkov", p_pramene="Pramene", p_obrazky="Zdroje obrázkov",
  obalka_pre="Predkovia {genitiv}",
  tiraz=("Zostavené {datum} z farských matrík, sčítaní ľudu, pozemkových kníh a rodinných dokladov a spomienok. "
         "Kniha obsahuje údaje o žijúcich príbuzných, je len pre rodinu."),
  zadna="Kniha je len pre rodinu.", obalka_bez="Rodinná kniha",
  uvod_jistota=("Nie všetko je rovnako isté. Matriky nepoznali rodné čísla, ľudia mali rovnaké mená a farár sa pri "
                "veku často pomýlil o celé roky. Preto má každý predok značku, ako veľmi mu môžeme veriť:"),
  uvod_cisla=("Každý predok má v knihe svoje číslo. Otec osoby s číslom <i>n</i> má číslo 2<i>n</i>, matka "
              "2<i>n</i>+1: {jmeno} má jednotku, rodičia dvojku a trojku, starí rodičia čísla 4 až 7. Meno predka "
              "nájdete v registri na konci knihy, aj so stranou, kde o ňom píšeme."),
  vejir_pop="Zatiaľ neznámych predkov ukazujú prázdne polia. Farba poľa hovorí, aký istý je predok.",
  vzpominky="Čo sa v rodine rozpráva",
  predkove_lead=("Všetci predkovia, ktorých poznáme, pokolenie po pokolení. Najbližšie rodiny majú celý list s údajmi "
                 "zo zápisov, tí najvzdialenejší jeden riadok: meno, roky, obec a remeslo."),
  p_rejstrik="Register mien",
  gen={1: "Rodičia", 2: "Starí rodičia", 3: "Prastarí rodičia", 4: "Praprastarí rodičia"}, gen_n="{g}. pokolenie",
  gen_pod="{n} {slovo}, narodení zhruba {a}–{b}",
  rodice="Rodičia: {x}", nezn_o="otec neznámy", nezn_m="matka neznáma",
  dvakrat="v rodokmeni dvakrát", zije="žije", side="Súrodenci a blízki",
  snimek="snímka", zapisy="Zápisy:", tab=("č.", "meno", "roky", "s."),
  pocet_z=("zápis", "zápisy", "zápisov"),
  pramene_text="Matriky a súpisy, z ktorých pochádzajú zápisy v tejto knihe.",
  obrazky_text="Výrezy zápisov: snímky matrík z digitálnych archívov. Polohy obcí: OpenStreetMap.",
  obr="obr.", s="s.", podle_rodiny="(podľa rodiny)",
  vztah=dict(o="otec", m="matka", o2="starý otec", m2="stará matka", pre="pra", o_n="predok v {g}. pokolení",
             m_n="predkyňa v {g}. pokolení"),
  konec_lead=("Kniha končí pri tebe. To však ešte nie je všetko: pár vecí zatiaľ nevieme, na mnohé sa dá opýtať "
              "tých, čo si pamätajú, a tvoj vlastný príbeh do knihy patrí rovnako ako príbehy predkov."),
  k_nevime="Čo ešte nevieme", nevime_lead="Vieš niečo? Zapíš to sem, nech sa to nestratí.",
  nevime_gen="Z {k} praprastarých rodičov ({g}. pokolenie) zatiaľ poznáme {z}.",
  nevime_gen0="Z {k} praprastarých rodičov ({g}. pokolenie) zatiaľ nepoznáme nikoho.",
  k_otazky="Otázky pre rodinu", otazky_lead=("Zoradené podľa času. Pýtaj sa, kým je koho, a odpovede si zapíš pod "
                                             "otázku, aj keď sú krátke."),
  k_hloubka="Otázky na zamyslenie", hloubka_lead="Na tieto odpovedáš sám sebe. Pokojne až o pár rokov.",
  k_pribeh="Tvoj príbeh", pribeh_lead=("Napíš, čo chceš, aby o tebe raz vedeli tí, čo prídu po tebe. Stačí pár "
                                       "viet ku každej otázke."),
  k_fotky="Fotografie", fotky_lead="Miesto na fotky, ktoré do knihy patria.", fotka="sem patrí fotka",
  predel_podpis="meno a dátum, keď začínaš písať",
  k_potomci="Tí, čo prídu po mne", potomci_lead="Doplň mená, dátumy a miesta.",
  potomci=("ja", "deti", "vnúčatá"),
  roky_slova=("rok", "roky", "rokov"),
 ),
}

# Texty nové stavby knihy (části, rody, mapa, doba).
T["cs"].update(
  cast={1: "Část první", 2: "Část druhá", 3: "Část třetí", 4: "Část čtvrtá"},
  casti={1: "Tvoji nejbližší", 2: "Rody", 3: "Kraj a doba", 4: "Teď je řada na tobě"},
  cast_k={1: "Část první · Tvoji nejbližší", 3: "Část třetí · Kraj a doba"},
  cast_lead={1: "Tady kniha začíná: u lidí, které znáš jménem, a u těch, na které si ještě někdo z rodiny pamatuje.",
             3: "Kopce, řeky a cesty, po kterých chodili na trh, a doba, která jim vstupovala do života."},
  uvod_kniha=("Tahle kniha vypráví o lidech, ze kterých pocházíš. Začíná u tvých rodičů a prarodičů, pokračuje rody, "
              "které se v tobě sešly, a krajem, kde žily, a končí u tebe: poslední stránky patří tvému vlastnímu příběhu."),
  k_rodice="Rodiče a prarodiče", rodice_koho="Rodiče {koho}", vzali_se="Vzali se v roce {rok}",
  fotka_par="Místo pro společnou fotku", a=" a ",
  remesla_mn={"kovář": "kováři", "sedlák": "sedláci", "rolník": "rolníci", "soukeník": "soukeníci", "tkadlec": "tkalci",
              "mlynář": "mlynáři", "truhlář": "truhláři", "hrnčíř": "hrnčíři", "železničář": "železničáři",
              "zedník": "zedníci", "tesař": "tesaři", "bednář": "bednáři", "švec": "ševci", "kolář": "koláři",
              "chalupník": "chalupníci", "domkář": "domkáři", "sládek": "sládci", "řezník": "řezníci",
              "hostinský": "hostinští", "zámečník": "zámečníci", "krejčí": "krejčí", "myslivec": "myslivci"},
  cislovky={1: "jeden", 2: "dva", 3: "tři", 4: "čtyři", 5: "pět", 6: "šest", 7: "sedm", 8: "osm", 9: "devět", 10: "deset"},
  rody_veta="Neseš v sobě {n} {rodu}.", rody_slova=("rod", "rody", "rodů"), rody_remesla="Byli mezi nimi {r}.",
  stara_popis="{obec} na mapě II. vojenského mapování, 1836–1852",
  rod_poradi="Rod {c}", poradi={1: "první", 2: "druhý", 3: "třetí", 4: "čtvrtý", 5: "pátý", 6: "šestý", 7: "sedmý",
                                8: "osmý", 9: "devátý", 10: "desátý", 11: "jedenáctý", 12: "dvanáctý"},
  rod_ctx="Tohle je rod {koho}.", rodic_gen=("tatínka", "maminky"),
  nejstarsi="Nejstarší, koho po otcích známe, je {kdo}, narozený {kolem} {rok}.",
  kolem="kolem roku", roku="v roce", kolem_kr="kolem", z_matriky="Z matriky: {druh}, {datum}", ty="ty",
  jeho_zena="Jeho ženou se v roce {rok} stala {kdo}.", jeji_muz="Jejím mužem se v roce {rok} stal {kdo}.",
  dum_prizenil="V roce {rok} se do domu přiženil {kdo}", dum_po="V roce {rok} ho {jak} převzal {kdo}",
  dum_koupil="V roce {rok} ho koupil {kdo}", dum_jinak="V roce {rok} ho převzal {kdo} ({jak})",
  dum_popis="{obec} čp. {cp} na mapě II. vojenského mapování. Zlatý kroužek ukazuje dům.", dum_h="Dům",
  vzali_se_par="{a} a {b} se vzali v roce {rok}.", jejich_dite="Jejich {dite} {jm} je {vztah}.",
  jejich_ty="Jejich {dite} jsi ty.", syn="syn", dcera="dcera", dum_rok="v roce {rok} {kdo}", dum_po_nem="po něm",
  k_kontext="Místa a řemesla", k_poznamky="Poznámky", kdo_na_fotce="Kdo je na fotce, kdy a kde",
  jeho_otec="Jeho otec {kdo}", jeji_otec="Její otec {kdo}", byl="byl", byla="byla", take="také",
  remesla_sl={"kovář": "kovali", "sedlák": "orali", "rolník": "orali", "chalupník": "orali", "soukeník": "tkali sukno",
              "tkadlec": "tkali plátno", "mlynář": "mleli obilí", "železničář": "jezdili s lokomotivou",
              "truhlář": "truhlařili", "hrnčíř": "točili hrnce", "zedník": "stavěli domy", "tesař": "tesali krovy",
              "bednář": "dělali sudy", "švec": "šili boty", "krejčí": "šili šaty", "kolář": "dělali kola",
              "řezník": "poráželi dobytek", "hostinský": "čepovali pivo", "sládek": "vařili pivo", "myslivec": "hlídali les"},
  mapa_veta="Na trzích a poutích se rody potkávaly, až se nakonec všechny sešly v tobě.",
  mapa_klic=("Čím větší kroužek, tím víc pokolení v obci žilo. Tenké čáry spojují obce, odkud pocházeli ženich "
             "a nevěsta."),
  mapa_zdroj="Reliéf: Mapzen/AWS Terrain Tiles · řeky a města: © přispěvatelé OpenStreetMap (ODbL)",
  mapa_zdroj_bez="Polohy obcí: OpenStreetMap",
  k_doba="Doby a události", doba_lead="Co se dělo v rodině a co ve světě kolem ní.",
  osa_typ={"rodina": "V rodině", "dejiny": "Ve světě", "kus": "Z kroniky"}, k_mista="Místa", k_remesla="Řemesla",
  mapy_text=("Staré mapy: II. vojenské mapování (1836–1852), CENIA, gis.cenia.cz. Reliéf: Mapzen/AWS Terrain Tiles. "
             "Řeky a města: © přispěvatelé OpenStreetMap (ODbL)."),
)
T["sk"].update(
  cast={1: "Prvá časť", 2: "Druhá časť", 3: "Tretia časť", 4: "Štvrtá časť"},
  casti={1: "Tvoji najbližší", 2: "Rody", 3: "Kraj a doba", 4: "Teraz je rad na tebe"},
  cast_k={1: "Prvá časť · Tvoji najbližší", 3: "Tretia časť · Kraj a doba"},
  cast_lead={1: "Tu sa kniha začína: pri ľuďoch, ktorých poznáš po mene, a pri tých, na ktorých si ešte niekto z rodiny pamätá.",
             3: "Kopce, rieky a cesty, po ktorých chodili na trh, a doba, ktorá im vstupovala do života."},
  uvod_kniha=("Táto kniha rozpráva o ľuďoch, z ktorých pochádzaš. Začína pri tvojich rodičoch a starých rodičoch, "
              "pokračuje rodmi, ktoré sa v tebe stretli, a krajom, kde žili, a končí pri tebe: posledné strany patria "
              "tvojmu vlastnému príbehu."),
  k_rodice="Rodičia a starí rodičia", rodice_koho="Rodičia {koho}", vzali_se="Zobrali sa v roku {rok}",
  fotka_par="Miesto na spoločnú fotku", a=" a ",
  remesla_mn={"kovář": "kováči", "sedlák": "sedliaci", "rolník": "roľníci", "soukeník": "súkenníci", "tkadlec": "tkáči",
              "mlynář": "mlynári", "truhlář": "stolári", "hrnčíř": "hrnčiari", "železničář": "železničiari"},
  cislovky={1: "jeden", 2: "dva", 3: "tri", 4: "štyri", 5: "päť", 6: "šesť", 7: "sedem", 8: "osem", 9: "deväť", 10: "desať"},
  rody_veta="Nesieš v sebe {n} {rodu}.", rody_slova=("rod", "rody", "rodov"), rody_remesla="Boli medzi nimi {r}.",
  stara_popis="{obec} na mape II. vojenského mapovania, 1836–1852",
  rod_poradi="Rod {c}", poradi={1: "prvý", 2: "druhý", 3: "tretí", 4: "štvrtý", 5: "piaty", 6: "šiesty", 7: "siedmy",
                                8: "ôsmy", 9: "deviaty", 10: "desiaty", 11: "jedenásty", 12: "dvanásty"},
  rod_ctx="Toto je rod {koho}.", rodic_gen=("otca", "mamy"),
  nejstarsi="Najstarší, koho po otcoch poznáme, je {kdo}, narodený {kolem} {rok}.",
  kolem="okolo roku", roku="v roku", kolem_kr="okolo", z_matriky="Z matriky: {druh}, {datum}", ty="ty",
  jeho_zena="Jeho ženou sa v roku {rok} stala {kdo}.", jeji_muz="Jej mužom sa v roku {rok} stal {kdo}.",
  dum_prizenil="V roku {rok} sa do domu priženil {kdo}", dum_po="V roku {rok} ho {jak} prevzal {kdo}",
  dum_koupil="V roku {rok} ho kúpil {kdo}", dum_jinak="V roku {rok} ho prevzal {kdo} ({jak})",
  dum_popis="{obec} č. d. {cp} na mape II. vojenského mapovania. Zlatý krúžok ukazuje dom.", dum_h="Dom",
  vzali_se_par="{a} a {b} sa zobrali v roku {rok}.", jejich_dite="Ich {dite} {jm} je {vztah}.",
  jejich_ty="Ich {dite} si ty.", syn="syn", dcera="dcéra", dum_rok="v roku {rok} {kdo}", dum_po_nem="po ňom",
  k_kontext="Miesta a remeslá", k_poznamky="Poznámky", kdo_na_fotce="Kto je na fotke, kedy a kde",
  jeho_otec="Jeho otec {kdo}", jeji_otec="Jej otec {kdo}", byl="bol", byla="bola", take="tiež",
  remesla_sl={"kovář": "kovali", "sedlák": "orali", "rolník": "orali", "soukeník": "tkali súkno", "tkadlec": "tkali plátno",
              "mlynář": "mleli obilie", "železničář": "jazdili s lokomotívou", "truhlář": "stolárčili", "hrnčíř": "točili hrnce"},
  mapa_veta="Na trhoch a púťach sa rody stretávali, až sa napokon všetky stretli v tebe.",
  mapa_klic="Čím väčší krúžok, tým viac pokolení v obci žilo. Tenké čiary spájajú obce, odkiaľ pochádzali ženích a nevesta.",
  mapa_zdroj="Reliéf: Mapzen/AWS Terrain Tiles · rieky a mestá: © prispievatelia OpenStreetMap (ODbL)",
  mapa_zdroj_bez="Polohy obcí: OpenStreetMap",
  k_doba="Doby a udalosti", doba_lead="Čo sa dialo v rodine a čo vo svete okolo nej.",
  osa_typ={"rodina": "V rodine", "dejiny": "Vo svete", "kus": "Z kroniky"}, k_mista="Miesta", k_remesla="Remeslá",
  mapy_text=("Staré mapy: II. vojenské mapovanie (1836–1852), CENIA, gis.cenia.cz. Reliéf: Mapzen/AWS Terrain Tiles. "
             "Rieky a mestá: © prispievatelia OpenStreetMap (ODbL)."),
)


# Události pro otázky „co jsi tehdy zažil“: (rok, kdy, co se stalo). Jen to, co si pamatují rodiny v Česku a na Slovensku.
UDALOSTI = {
 "cs": [(1914, "V létě 1914", "začala první světová válka",
         "Musel {on|ona} nebo někdo z {jeho|jejích} blízkých narukovat? Zůstaly po nich dopisy nebo fotky?"),
        (1918, "V říjnu 1918", "vzniklo Československo",
         "Jak se v obci, kde tehdy {žil|žila}, slavil konec války a nová republika?"),
        (1929, "Na přelomu let 1929 a 1930", "začala velká hospodářská krize",
         "Jak rodina vyšla, když nebyla práce ani peníze?"),
        (1939, "V březnu 1939", "začala německá okupace",
         "Jak se válka dotkla rodiny? Musel někdo na nucené práce nebo se skrývat?"),
        (1945, "V květnu 1945", "skončila druhá světová válka",
         "Jak vypadal konec války tam, kde tehdy {byl|byla}?"),
        (1948, "V únoru 1948", "převzali moc komunisté",
         "Změnilo se potom v rodině něco: hospodářství, živnost, práce, škola?"),
        (1968, "V srpnu 1968", "přijela vojska Varšavské smlouvy",
         "Kde {byl|byla} 21. srpna a co si z toho dne {pamatoval|pamatovala}?"),
        (1989, "V listopadu 1989", "padl komunistický režim",
         "Kde {byl|byla} v listopadu 1989 a jak ty dny {prožíval|prožívala}?")],
 "sk": [(1914, "V lete 1914", "začala prvá svetová vojna",
         "Musel{|a} {on|ona} alebo niekto z {jeho|jej} blízkych narukovať? Zostali po nich listy alebo fotky?"),
        (1918, "V októbri 1918", "vzniklo Československo",
         "Ako sa v obci, kde vtedy žil{|a}, oslavoval koniec vojny a nová republika?"),
        (1929, "Na prelome rokov 1929 a 1930", "prišla veľká hospodárska kríza",
         "Ako rodina vyžila, keď nebola práca ani peniaze?"),
        (1939, "V marci 1939", "vznikol Slovenský štát",
         "Ako sa vojna dotkla rodiny? Musel niekto narukovať alebo sa skrývať?"),
        (1944, "V auguste 1944", "vypuklo Slovenské národné povstanie",
         "Bol niekto z rodiny v povstaní alebo mu pomáhal?"),
        (1948, "Vo februári 1948", "prevzali moc komunisti",
         "Zmenilo sa potom v rodine niečo: hospodárstvo, živnosť, práca, škola?"),
        (1968, "V auguste 1968", "prišli vojská Varšavskej zmluvy",
         "Kde bol{|a} 21. augusta a čo si z toho dňa pamätal{|a}?"),
        (1989, "V novembri 1989", "padol komunistický režim",
         "Kde bol{|a} v novembri 1989 a ako tie dni prežíval{|a}?")],
}


def rodove(t, muz):
    """{on|ona} ve větě o předkovi: první tvar pro muže, druhý pro ženu."""
    return re.sub(r"\{([^{}|]*)\|([^{}|]*)\}", lambda m: m.group(1) if muz else m.group(2), t)


# Detekce jazyka dat (překlad faktů jen tehdy, když se jazyk knihy liší od jazyka dat).
DETEKUJ = {
 "cs": re.compile(r"[ěřůĚŘŮ]|\b(narozen|pokřt|křest|sňat|zemřel|podle|jen|také|bydliště|dcera|nebo|čteno|snímk|"
                  r"rodiče|kmotř|zápis o|pohřb|svatb)", re.I),
 "sk": re.compile(r"[äôĺľŕÄÔĹĽŔ]|\b(narodil|pokrsten|krst|sobáš|zomrel|podľa|len|tiež|bydlisko|dcéra|alebo|čítané|"
                  r"snímk|rodičia|krstn|zápis o|pochov)", re.I),
}
DROBNE = {"cs": {"Index FS": "Index FamilySearch", "index FS": "index FamilySearch"},
          "sk": {"před": "pred", "tištěný": "tlačený", "formulář": "formulár", "ř.-k.": "r.-k.",
                 "Index FS": "Index FamilySearch", "index FS": "index FamilySearch"}}
CHYBAJUCE = {}


# ───────────────────────── konfigurace a data ─────────────────────────
def jload(p, default):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def nacti_konfig():
    p = os.path.join(KN, "varianty.json")
    if not os.path.exists(p):
        sys.exit("Chybí kniha/varianty.json, založ ho: python3 -I tools/kniha.py init")
    k = json.load(open(p, encoding="utf-8"))
    k.setdefault("jazyk", "cs")
    k.setdefault("jazyk_dat", "cs")
    k.setdefault("informatori", [])
    return k


def cti_md(path):
    """Markdown s hlavičkou: buď `---` / klíč: hodnota / `---` (jako data/pribeh.md), nebo klíč: hodnota / `---`."""
    raw = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    meta, telo = {}, raw
    if raw.startswith("---\n") and "\n---\n" in raw[4:]:
        hlav, telo = raw[4:].split("\n---\n", 1)
    elif "\n---\n" in raw and all(":" in l for l in raw.split("\n---\n", 1)[0].splitlines() if l.strip()):
        hlav, telo = raw.split("\n---\n", 1)
    else:
        hlav = ""
    for l in hlav.splitlines():
        if ":" in l:
            a, b = l.split(":", 1)
            meta[a.strip()] = b.strip()
    return meta, telo.strip()


def nacti(konf):
    ns = {}
    exec(open(os.path.join(ROOT, "data", "osoby.py"), encoding="utf-8").read(), ns)
    j = lambda n, dflt: jload(os.path.join(ROOT, "data", n), dflt)
    d = dict(P=ns["P"], SIDE=ns.get("SIDE", []), LINES=ns.get("LINES", {}), SAME=ns.get("SAME", {}),
             ISSUES=ns.get("ISSUES", []), Z={z["klic"]: z for z in j("zaznamy.json", [])}, SVAZKY=j("svazky.json", {}),
             PRIBUZNI={x["id"]: x["n"] for x in [*ns.get("ZIJICI", []), *ns.get("PARTNERI", [])] if x.get("id")},
             ZVYR=j("zvyrazneni.json", {}), DOK=j("dokumenty.json", []), MISTA=j("mista.json", {}),
             VZP=j("vzpominky.json", {}).get("vzpominky", []))
    d["BIO"] = {}
    if os.path.isdir(TEXTY):
        for f in sorted(os.listdir(TEXTY)):
            if f.startswith("zivotopisy") and f.endswith(".json"):
                d["BIO"].update({int(k): v for k, v in jload(os.path.join(TEXTY, f), {}).items() if not k.startswith("_")})
    d["PRIBEHY"] = []   # (soubor, meta, text): data/pribeh*.md (web) a kniha/texty/pribehy/*.md
    for adr in (os.path.join(ROOT, "data"), os.path.join(TEXTY, "pribehy")):
        if os.path.isdir(adr):
            for f in sorted(os.listdir(adr)):
                if f.endswith(".md") and (adr != os.path.join(ROOT, "data") or f.startswith("pribeh")):
                    meta, telo = cti_md(os.path.join(adr, f))
                    if telo:
                        d["PRIBEHY"].append((f, meta, telo))
    d["WEB"] = j("web.json", {})
    d["KONF"] = konf
    return d


def v_strome(n, koren):
    while n > koren:
        n //= 2
    return n == koren


def gen(n):
    return n.bit_length() - 1


def stav(p):
    s = p.get("st", "unk")
    if s == "prob" and re.search(r"PROB-LOW|prob-low|SPORNÉ|jen možné|len možné|málo jist|málo ist",
                                 p.get("note", "")[:400] + " " + " ".join(p.get("f", []))):
        return "plow"
    return s if s in ST_ZNAK else "unk"


def zije(p):
    """Žijící: poznámka „Žijící/Žijúci“, nebo bez úmrtí a narozen v posledních 100 letech (jako export_web.py)."""
    if re.search(r"Žij[íú]c", p.get("note", "") + " " + p.get("y", "")):
        return True
    y = p.get("y", "")
    if "†" in y:   # „† 1940“: známe jen úmrtí
        return False
    rozmezi = y.strip().startswith("*")   # „* 1950–1955“ = narození mezi roky, ne úmrtí
    otevreny = re.search(r"\d{4}\s*[–-]\s*$", y)   # „1960–“: konec neznámý, může žít
    if not otevreny and (not rozmezi and ("–" in y or "-" in y.strip("* ")) or any(str(f).lstrip().startswith("†") for f in p.get("f", []))):
        return False
    m = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", y)
    return bool(m) and int(m.group(1)) > datetime.date.today().year - 100


def side_zije(x, P):
    """Příbuzný ze SIDE, který může žít. Rozhoduje jméno („Hana (* 1952)“); z popisu jen „žije“ a „* rok“, protože ostatní
    roky a „zemřel“ v něm bývají o rodičích či manželovi. Bez roku podle předka, u kterého je zapsaný (dítě bývá až
    o 45 let mladší)."""
    n, t, letos = str(x.get("n", "")), str(x.get("t", "")), datetime.date.today().year
    if re.search(r"(?i)\bžij", n + " " + t):
        return True
    ys = re.findall(r"\b(1[5-9]\d\d|20\d\d)\b", n)
    if ys:
        return int(ys[0]) > letos - 100 and len(ys) == 1 and "†" not in n
    ys = re.findall(r"\*\s*[\d.\s]*?(1[5-9]\d\d|20\d\d)", t)
    if ys:
        return int(ys[0]) > letos - 100
    k = x.get("k", 0)
    predek = P.get(k, {})
    nar = rok_nar(predek) or (rok_umr(predek) or letos) - 60
    return nar > letos - 145 if re.search(r"\d{4}", predek.get("y", "")) else gen(k) < 5


def rok_nar(p):
    y = p.get("y", "")
    m = re.match(r"\s*\*?\s*(?:asi\s+|kolem\s+|okolo\s+)?(1[5-9]\d\d|20\d\d)", y)
    return int(m.group(1)) if m else None


def rok_umr(p):
    y = p.get("y", "")
    if "–" not in y:
        return None
    ys = re.findall(r"(1[5-9]\d\d|20\d\d)", y.split("–", 1)[1])
    return int(ys[-1]) if ys else None


def misto_nar(p):
    """Obec narození z faktu „* 14. 2. 1890 Holice čp. 112“ (bez čísla domu a dovětků)."""
    for f in p.get("f", []):
        m = re.match(r"^\*\s*(?:asi\s+)?(?:[\d.\s]*\d{4})\s+(.+)$", f)
        if m:
            m2 = re.split(r"\s+(?:čp\.|č\.|č\. d\.)|,|\(|;", m.group(1))[0].strip()
            return m2 if m2 and not re.search(r"\d", m2) else None
    return None


def povolani(p):
    """Povolání z faktu bez data a symbolu („kovář v Holicích“ → „kovář“)."""
    for f in p.get("f", []):
        f = f.strip()
        if f and f[0].islower() and not re.search(r"\d|[*×†]", f) and len(f) < 60:
            return re.split(r"\s+(?:v|ve|z|ze|na|u|a|,)\s+|,", f)[0].strip()
    return None


# ───────────────────────── jazyk a čištění žargonu ─────────────────────────
class Jazyk:
    def __init__(self, jazyk, jazyk_dat, informatori):
        if jazyk not in T:
            sys.exit(f"Neznámý jazyk knihy: {jazyk} (umím: {', '.join(T)})")
        self.j, self.jd, self.t = jazyk, jazyk_dat, T[jazyk]
        self.preklady = jload(os.path.join(KN, f"preklady_{jazyk}.json"), {}) if jazyk != jazyk_dat else {}
        self.detekuj = DETEKUJ.get(jazyk_dat)
        jm = "|".join(re.escape(x[:-1] if len(x) > 3 and x[-1] in "aeiouyáéíóúýě" else x) for x in informatori)
        # Výzkumný žargon z faktů a shrnutí zápisů pryč: deník, snímky, pomocníci, teorie, FS index, odkazy na č. osob.
        self.cisti_re = [
            (re.compile(r"\s*\((?:[^()]*?(?:deník|denník|snímk|update|pomocník|helper|N\d{2,}|FS |index|teori|teóri|"
                        r"ověřen|overen|ledger|log \d)[^()]*)\)", re.I), ""),
            (re.compile(r",?\s*(?:čteno|čítané|ověřeno|overené) ze? snímk[yu](?:\s*\d+)?\b"), ""),
            (re.compile(r"\s*(?:Deník|Denník|Log) \d+[^.;]*[.;]?"), ""),
            (re.compile(r"\s*(?:Pomocník|Helper) [^.]*?(?:přečetl|prečítal|četl|čítal|čte|read)[^.]*\."), ""),
            (re.compile(r"\s*\((?:viz |pozri |=\s*)?č\. \d+[^()]*\)"), ""),
            (re.compile(r"\s*(?:Čteno|Čítané|Ověřeno|Overené) ze? snímk[yu](?:\s*\d+)?\.?"), ""),
            (re.compile(r"\s*\((?:[^()]*\([^()]*\))*[^()]*(?:FS |FamilySearch|film)[^()]*(?:\([^()]*\)[^()]*)*\)"), ""),
            (re.compile(r"\s*\((?:Ukázka|ukázka)[^()]*\)"), ""),
        ]
        if jm:
            self.cisti_re[:0] = [
                (re.compile(rf"\s*\((?:{jm})[^()]*\d{{4}}[^()]*\)"), " " + self.t["podle_rodiny"]),
                (re.compile(rf"\s*\((?:podle|podľa|od) (?:{jm})\w*[^()]*\)"), " " + self.t["podle_rodiny"]),
            ]

    def drobne(self, t):
        for a, b in DROBNE.get(self.j, {}).items():
            t = t.replace(a, b)
        return t

    def preloz(self, text):
        if not text or self.j == self.jd or not (self.detekuj and self.detekuj.search(text)):
            return text
        t = self.preklady.get(text)
        if t:
            return t
        CHYBAJUCE.setdefault(self.j, {})[text] = ""
        return text

    def cisti(self, t):
        for r, z in self.cisti_re:
            t = r.sub(z, t)
        return self.drobne(re.sub(r"\s{2,}", " ", t).strip())


# ───────────────────────── model knihy ─────────────────────────
class Kniha:
    def __init__(self, vid, d, jazyk):
        self.vid, self.d, self.L = vid, d, jazyk
        self.t = jazyk.t
        self.v = dict(d["KONF"]["varianty"][vid])
        self.ego = self.v["ego"]
        P, alias = d["P"], d["SAME"]
        self.osoby = sorted(n for n in P if n != self.ego and v_strome(n, self.ego) and n not in alias)
        for a, c in alias.items():   # předek dvakrát: alias ve stromu, kanonické číslo mimo → přidej kanonické
            if v_strome(a, self.ego) and c not in self.osoby and c in P and v_strome(c, self.ego):
                self.osoby.append(c)
        self.osoby.sort()
        if not self.osoby:
            sys.exit(f"{vid}: osoba č. {self.ego} nemá v data/osoby.py žádné předky")
        self.mnoz = set(self.osoby)
        self.dvakrat = {c for a, c in alias.items() if v_strome(a, self.ego)}
        self.g0 = gen(self.ego)
        self.strany = {}
        self.obrazky = []
        self.pouzite_dok = set()
        self.pouzite_vzp = set()
        pohl = (self.v.get("rod") or P.get(self.ego, {}).get("sex") or ("M" if self.ego > 1 and self.ego % 2 == 0
                else "F" if self.ego > 1 else "")).upper()[:1]
        self.ctenar = {"M": "m", "F": "z", "Z": "z", "Ž": "z"}.get(pohl, "")
        self.chybi = [k for k in ("jmeno", "genitiv", "podnazev", "venovani") if not self.v.get(k)]
        jm = self.v.get("jmeno") or bez_otazniku(P.get(self.ego, {}).get("n", "")).replace("?", "")
        self.v["jmeno"] = jm
        if not self.v.get("genitiv") and jm:
            zena = self.ctenar == "z" or not self.ctenar and krestni(jm)[-1:] in "aeiyá"
            self.v["genitiv"] = genitiv(krestni(jm), zena)

    def p(self, n):
        return self.d["P"].get(self.d["SAME"].get(n, n))

    def kanon(self, n):
        return self.d["SAME"].get(n, n)

    def rel_gen(self, n):
        return gen(n) - self.g0

    def vztah(self, n):
        g, muz, v = self.rel_gen(n), n % 2 == 0, self.t["vztah"]
        if g == 1:
            return v["o"] if muz else v["m"]
        if g <= 5:
            return v["pre"] * (g - 2) + (v["o2"] if muz else v["m2"])
        return (v["o_n"] if muz else v["m_n"]).format(g=g)

    def cislo(self, n):
        g = self.rel_gen(n)
        return (1 << g) + (n - (self.ego << g))

    def meno(self, n):
        return self.d["P"][n]["n"]

    def roky(self, n):
        p = self.d["P"][n]
        return "" if zije(p) and n != self.ego else self.L.drobne(p.get("y", ""))

    def fmt(self, text):
        hod = dict(self.v, pocet=len(self.osoby))
        return re.sub(r"\{(\w+)\}", lambda m: str(hod.get(m.group(1), m.group(0))), text)

    def ctenar_tvar(self, m, z):
        """Tvar podle čtenáře: „chtěl“ / „chtěla“ / „chtěl(a)“."""
        return m if self.ctenar == "m" else z if self.ctenar == "z" else f"{m}({z[len(m):]})" if z.startswith(m) else f"{m}/{z}"


def ty(t, kn):
    """Ve větách pro čtenáře nahradí {l|la} tvarem podle čtenáře (chtěl{|a} → chtěl / chtěla / chtěl(a))."""
    return re.sub(r"\{([^{}|]*)\|([^{}|]*)\}", lambda m: (m.group(1) if kn.ctenar == "m" else m.group(2) if kn.ctenar == "z"
                                                          else f"{m.group(1)}({m.group(2)})" if m.group(1) == "" else
                                                          f"{m.group(1)}/{m.group(2)}"), t)


# ───────────────────────── text ─────────────────────────
def typo(t):
    return sazba.typo(t)


def inline(t, kn):
    t = re.sub(r"\[([^\]]+)\]\((?:/[^)]*|https?://[^)]*)\)", r"\1", t)   # odkazy z webu → text
    t = re.sub(r"\\\*( ?)", lambda m: "\ue000" + (sazba.NBSP if m.group(1) else ""), t)   # „\* 1986“ z webu: hvězdička, ne kurzíva
    t = E(sazba.typo(t), quote=False)
    t = re.sub(r"\[\[(\d+)(?:\|([^\]]+))?\]\]", lambda m: odkaz(kn, int(m.group(1)), m.group(2)), t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?![\s*])(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    return t.replace("\ue000", "*")


def odkaz(kn, n, text=None):
    n = kn.kanon(n)
    if n not in kn.d["P"]:
        return text or "?"
    t = text or E(kn.meno(n))
    if n in kn.mnoz:
        return (f'{t}<span class="sref" data-o="o{n}">{sazba.NBSP}({kn.t["s"]}{sazba.NBSP}'
                f'{kn.strany.get("o%d" % n, "000")})</span>')
    return t


def md(text, kn, prvni=True):
    """Jednoduchý markdown: ## nadpis, ### mezititulek, > citace, - seznam, ![popis](obrázek), ::: rámeček."""
    out, odst, seznam = [], [], []
    stav_ = {"prvni": prvni}

    def flush():
        if odst:
            cls = ' class="prvni"' if stav_["prvni"] else ""
            out.append(f"<p{cls}>" + inline(" ".join(odst), kn) + "</p>")
            odst.clear()
            stav_["prvni"] = False
        if seznam:
            out.append("<ul>" + "".join(f"<li>{inline(x, kn)}</li>" for x in seznam) + "</ul>")
            seznam.clear()

    box = None
    for line in text.split("\n"):
        s = line.rstrip()
        if s.startswith(":::"):
            flush()
            if box is None:
                box = s[3:].strip() or "ramik"
                out.append(f'<aside class="box">')
                if len(box.split(None, 1)) > 1:
                    out.append(f'<div class="box-stitek">{inline(box.split(None, 1)[1], kn)}</div>')
            else:
                out.append("</aside>")
                box = None
            continue
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", s)
        if m:
            flush()
            out.append(obrazek(kn, m.group(2), m.group(1)))
            continue
        if not s:
            flush()
        elif s.startswith("### "):
            flush(); out.append(f"<h4>{inline(s[4:], kn)}</h4>"); stav_["prvni"] = True
        elif s.startswith("## "):
            flush(); out.append(f"<h3>{inline(s[3:], kn)}</h3>"); stav_["prvni"] = True
        elif re.match(r"^[-•] ", s):
            if odst:
                flush()
            seznam.append(s[2:])
        elif s.startswith("> "):
            flush(); out.append(f'<blockquote>{inline(s[2:], kn)}</blockquote>')
        else:
            if seznam:
                flush()
            odst.append(s)
    flush()
    return "\n".join(out)


def cisla(s):
    return [int(x) for x in re.findall(r"\d+", s or "")]


ABECEDA = ["a", "b", "c", "č", "d", "e", "f", "g", "h", "ch", "i", "j", "k", "l", "m", "n", "o", "p", "q", "r", "ř",
           "s", "š", "t", "u", "v", "w", "x", "y", "z", "ž"]


def _jednotky(t):
    t, out, i = t.lower(), [], 0
    while i < len(t):
        if t[i:i + 2] == "ch":
            out.append("ch")
            i += 2
        else:
            out.append(t[i])
            i += 1
    return out


def _zaklad(c):
    """Písmeno abecedy: č ř š ž a ch jsou samostatná písmena, ostatní diakritika (á, ě, ů…) jen druhotně."""
    if c in ("č", "ř", "š", "ž", "ch"):
        return c
    import unicodedata
    return "".join(x for x in unicodedata.normalize("NFD", c) if not unicodedata.combining(x)) or c


def sazba_klic(t):
    """Řazení podle české abecedy: c < č < d, h < ch < i, r < ř < s, s < š < t, z < ž; á, é, í… jen druhotně."""
    prim = tuple(ABECEDA.index(_zaklad(c)) if _zaklad(c) in ABECEDA else (-1 if not c.isalnum() else 100 + ord(c))
                 for c in _jednotky(t))
    return prim, t.lower()


def pismeno_abecedy(t):
    j = _jednotky(t.replace("?", "").strip())
    if not j:
        return "?"
    z = _zaklad(j[0])
    return "Ch" if z == "ch" else z.upper()


def sklon(n, slova):
    """Česky 2–4 roky, 5–21 let, 22–24 roky…; slovensky má tvar pro 22–24 stejně (roky)."""
    return slova[0] if n == 1 else slova[1] if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else slova[2]


# ───────────────────────── obrázky ─────────────────────────
def zdroj_obrazku(meno):
    for adr in (os.path.join("kniha", "obrazky"), "dokumenty", "zdroje", "vyrezy", os.path.join("web", "public", "img")):
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            p = os.path.join(ROOT, adr, meno + ext)
            if os.path.exists(p):
                return p
    p = os.path.join(ROOT, meno)
    return p if os.path.exists(p) else None


# Stará mapa: medián smaže tečky, které má služba ČÚZK/CENIA v obraze, sytá žlutá ustoupí krémové jako u reliéfu.
TON_MAPY = ["-statistic", "Median", "5x5", "-modulate", "104,50", "(", "+clone", "-fill", "#F4ECDA", "-colorize", "100",
            ")", "-compose", "multiply", "-composite"]


def priprav(kn, zdroj, cil, crop=None, sirka=2200, uprava=()):
    """Zmenší (a ořízne) obrázek do výstupní složky. crop = (x0, y0, x1, y1) ve zlomcích, uprava = volby ImageMagick."""
    if uprava:   # jiný soubor než z verze bez úpravy
        cil = os.path.splitext(cil)[0] + "_t" + os.path.splitext(cil)[1]
    if crop:   # změněný výřez = jiný soubor, jinak by zůstal starý obrázek s novou polohou značky
        cil = "_".join([os.path.splitext(cil)[0], *(f"{v * 1000:.0f}" for v in crop)]) + os.path.splitext(cil)[1]
    ciel = os.path.join(VYSTUP, kn.vid, "img", cil)
    if os.path.exists(ciel) and os.path.getmtime(ciel) > os.path.getmtime(zdroj):
        return "img/" + cil
    os.makedirs(os.path.dirname(ciel), exist_ok=True)
    if not MAGICK:
        shutil.copyfile(zdroj, ciel)
        return "img/" + cil
    args = [MAGICK, zdroj, "-auto-orient"]
    if crop:
        jen_magick = os.path.basename(MAGICK).lower().startswith("magick")
        ident = [MAGICK, "identify"] if jen_magick else [shutil.which("identify") or "identify"]
        out = subprocess.run(ident + ["-format", "%w %h", zdroj + "[0]"], capture_output=True, text=True).stdout.split()
        if len(out) < 2:
            crop = None
        else:
            w, h = int(out[0]), int(out[1])
    if crop:
        x0, y0, x1, y1 = crop
        args += ["-crop", f"{int((x1-x0)*w)}x{int((y1-y0)*h)}+{int(x0*w)}+{int(y0*h)}", "+repage"]
    args += [*uprava, "-resize", f"{sirka}x{sirka}>", "-quality", "84", "-strip", ciel]
    subprocess.run(args, check=True)
    return "img/" + cil


def obrazek(kn, meno, popis="", trida="foto"):
    src = zdroj_obrazku(meno)
    if not src:
        print("  POZOR: chybí obrázek:", meno)
        return ""
    dok = next((x for x in kn.d["DOK"] if x.get("img") == meno), None)
    plny = dok.get("popis") or popis if dok else popis
    kratky = popis or re.split(r" – výřez| – výrez| – (?:Zdroj|zdroj)|\. Zdroj:|\. Současn|\. Súčasn|\. Historick"
                               r"|\. Rodinný doklad", plny)[0]
    if (meno, plny) not in kn.obrazky:
        kn.obrazky.append((meno, plny))
    rel = priprav(kn, src, re.sub(r"[^\w.-]", "_", meno) + ".jpg")
    return (f'<figure class="{trida}"><img src="{rel}" alt=""><figcaption>{inline(kratky, kn)}'
            f'<span class="obr-c"> [{kn.t["obr"]}{sazba.NBSP}{kn.obrazky.index((meno, plny)) + 1}]</span></figcaption></figure>')


# ───────────────────────── strany ─────────────────────────
def kotva(k):
    # Neviditelná značka: pdftotext ji najde a podle ní se dopočítají čísla stran. Nesmí být v overflow:hidden
    # a musí zůstat i ve finálním PDF, jinak se sazba posune.
    return f'<span class="kotva">QQ{k}QQ</span>'


def obalka(kn):
    v = kn.v
    src = zdroj_obrazku(v["obalka"]) if v.get("obalka") else None
    foto = ""
    if src:
        rel = priprav(kn, src, "obalka.jpg", sirka=2400)
        kn.obrazky.append((v["obalka"], next((x.get("popis", "") for x in kn.d["DOK"] if x.get("img") == v["obalka"]),
                                              v["obalka"])))
        foto = f'<div class="ob-foto"><img src="{rel}" alt=""></div>'
    if not foto:
        foto = f'<div class="ob-kresba">{vejir_kresba(kn)}</div>'
    nazvy = [nazev_rodu(kn, k) for k in rody(kn)]
    rody_t = f'<div class="ob-rody">{" · ".join(E(r) for r in nazvy[:8])}</div>' if nazvy else ""
    return f'''<section class="obalka">{rody_t}{foto}
  <div class="ob-titul"><h1>{E(v.get("nazev", ""))}</h1><p class="ob-pod">{E(v.get("podnazev", ""))}</p></div>
  <div class="ob-pata">{E(kn.t["obalka_pre"].format(genitiv=v["genitiv"]) if v.get("genitiv") else kn.t["obalka_bez"])}</div>
</section>
<section class="strana predsadka"><div class="orez"><div class="ps-vejir">{vejir_kresba(kn)}</div></div></section>'''


def titulni(kn):
    v, t = kn.v, kn.t
    ven = f'<p class="ti-venovani">{inline(v["venovani"], kn)}</p>' if v.get("venovani") else ""
    dnes = datetime.date.today()
    datum = v.get("datum") or (f"v {['lednu','únoru','březnu','dubnu','květnu','červnu','červenci','srpnu','září','říjnu','listopadu','prosinci'][dnes.month-1]} {dnes.year}"
                               if kn.L.j == "cs" else f"v {['januári','februári','marci','apríli','máji','júni','júli','auguste','septembri','októbri','novembri','decembri'][dnes.month-1]} {dnes.year}")
    tiraz = v.get("tiraz") or t["tiraz"].format(datum=datum)
    autor = f'<p class="ti-autor">{E(v["autor"])}</p>' if v.get("autor") else ""
    return f'''<section class="strana titulni">
  <div class="ti-linka"></div><h1>{E(v.get("nazev", ""))}</h1><p class="ti-pod">{E(v.get("podnazev", ""))}</p>{autor}
  <div class="ti-znak">{vejir_kresba(kn, 5)}</div>
</section>
<section class="strana tiraz">{ven}<p class="ti-tiraz">{inline(tiraz, kn)}</p></section>'''


def obsah(kn, kapitoly):
    radky = []
    for k, nazev, u, c in kapitoly:
        if u == "c":
            radky.append(f'<li class="uc"><span class="toc-c">{c}</span><span class="toc-t">{E(nazev)}</span>'
                         f'<span class="toc-bod"></span><span class="cs" data-o="{k}">{kn.strany.get(k, "000")}</span></li>')
        else:
            cis = f'<span class="toc-c">{c}</span>' if c else '<span class="toc-c"></span>'
            radky.append(f'<li class="u{u}">{cis}<span class="toc-t">{E(nazev)}</span><span class="toc-bod"></span>'
                         f'<span class="cs" data-o="{k}">{kn.strany.get(k, "000")}</span></li>')
    return f'<section class="strana obsah"><h2 class="obsah-h">{E(kn.t["obsah"])}</h2><ul class="toc">{"".join(radky)}</ul></section>'


# ───────────────────────── česká jména a vztahy ke čtenáři ─────────────────────────
def bez_otazniku(jm):
    """„Marie Bílá (?)“ → „Marie Bílá“; samotné „(?)“ nech, ať je co vypsat."""
    return re.sub(r"\s+", " ", re.sub(r"\([^)]*\)|\?", "", jm or "")).strip() or (jm or "?")


def krestni(jm):
    return ((jm or "").replace("?", "").split() or [""])[0]


def genitiv(j, zena):
    """2. pád křestního jména (Jan → Jana, Karel → Karla, Jiří → Jiřího, Josefa → Josefy, Marie → Marie)."""
    if not j:
        return j
    if zena:
        if j[-2:] in ("ňa", "ďa", "ťa"):   # Soňa → Soni
            return j[:-2] + {"ň": "ni", "ď": "di", "ť": "ti"}[j[-2]]
        if j.endswith("a") and j[-2:-1] in tuple("šžčřj"):   # Máša → Máši
            return j[:-1] + "i"
        return j[:-1] + "y" if j.endswith("a") and not j.endswith("ia") else j
    if j.endswith("í"):
        return j + "ho"
    if j[-3:] in ("něk", "děk", "těk"):   # Zdeněk → Zdeňka, Luděk → Luďka
        return j[:-3] + {"n": "ň", "d": "ď", "t": "ť"}[j[-3]] + "ka"
    if j in ("Karel", "Pavel", "Havel") or j.endswith("ek") and len(j) > 3 and j[-3] not in "aeiouyáéíóúůý":   # ne Marcel
        return j[:-2] + j[-1] + "a"
    if j[-1] in "šžčřjcť":
        return j + "e"
    if j.endswith("a"):
        return j[:-1] + "y"
    return j if j[-1] in "oiyeéýů" else j + "a"


def muz_osoba(kn, n):
    s = (kn.p(n) or {}).get("sex", "")
    return s.upper().startswith("M") if s else n % 2 == 0


def vztah_tvuj(kn, n, pad=1):
    """„tvůj pradědeček“ (pad 1) / „tvého pradědečka“ (pad 2); čtenář sám → „ty“."""
    g, muz, sk = kn.rel_gen(n), muz_osoba(kn, n), kn.L.j == "sk"
    if g <= 0:
        return "ty" if pad == 1 else ("teba" if sk else "tebe")
    if sk:
        pos = ("tvoj", "tvojho") if muz else ("tvoja", "tvojej")
        if g == 1:
            zak = ("otec", "otca") if muz else ("mama", "mamy")
        else:
            zak = (("pra" * (g - 2)) + "starý otec", ("pra" * (g - 2)) + "starého otca") if muz else \
                  (("pra" * (g - 2)) + "stará mama", ("pra" * (g - 2)) + "starej mamy")
    else:
        pos = ("tvůj", "tvého") if muz else ("tvoje", "tvé")
        if g == 1:
            zak = ("táta", "táty") if muz else ("máma", "mámy")
        elif g <= 6:
            zak = (("pra" * (g - 2)) + "dědeček", ("pra" * (g - 2)) + "dědečka") if muz else \
                  (("pra" * (g - 2)) + "babička", ("pra" * (g - 2)) + "babičky")
        else:
            zak = (f"předek v {g}. pokolení", f"předka v {g}. pokolení") if muz else \
                  (f"předkyně v {g}. pokolení", f"předkyně v {g}. pokolení")
    return f"{pos[pad - 1]} {zak[pad - 1]}"


def vztah_kratky(kn, n):
    """Do proužku linie: táta, děda, praděda… (od 5. pokolení jen jméno)."""
    g, muz = kn.rel_gen(n), muz_osoba(kn, n)
    if kn.L.j == "sk":
        tab = {1: ("otec", "mama"), 2: ("dedo", "babka"), 3: ("pradedo", "prababka"), 4: ("prapradedo", "praprababka")}
    else:
        tab = {1: ("táta", "máma"), 2: ("děda", "babička"), 3: ("praděda", "prababička"), 4: ("prapraděda", "praprababička")}
    return tab[g][0 if muz else 1] if g in tab else ""


def jmena_v_textu(kn, text):
    """{8} v textech z domy.json a casova_osa.json → jméno předka."""
    return re.sub(r"\{(\d+)\}", lambda m: kn.meno(kn.kanon(int(m.group(1)))) if kn.kanon(int(m.group(1))) in kn.d["P"]
                  else m.group(0), text or "")


def v_obci(kn, obec):
    """„v Holicích“ jen z mista.json (klíč "v"); bez něj None a věta se obejde bez místa."""
    m = kn.d["MISTA"].get(obec)
    return m.get("v") if isinstance(m, dict) and m.get("v") else None


def svatba(kn, n):
    """(rok, obec) sňatku z faktu „× 20. 6. 1919 Holice, Josefa Pokorná“."""
    for f in kn.d["P"][n].get("f", []):
        m = re.match(r"^×\s*(?:asi\s+)?((?:\d{1,2}\.\s*){0,2}(1[5-9]\d\d|20\d\d))\s*([^,;(]*)", f)
        if m:
            obec = m.group(3).strip()
            return int(m.group(2)), obec if obec and not re.search(r"\d", obec) else None
    return None, None


def zivot_radek(kn, n):
    """„* 3. 5. 1921 Holice čp. 112 · † 1990 Pardubice“ z faktů (žijící: nic)."""
    p = kn.d["P"][n]
    if zije(p):
        return ""
    cast = [kn.L.cisti(kn.L.preloz(f)) for f in p.get("f", []) if f.strip()[:1] in "*†"]
    if not cast and kn.roky(n):
        cast = [kn.roky(n)]
    return " · ".join(typo(c) for c in cast if c)


def zivot_vety(kn, n):
    """Věty z faktů: „Byl kovář v Holicích.“ Žijící: nic."""
    p = kn.d["P"][n]
    if zije(p):
        return []
    muz = muz_osoba(kn, n)
    sk = kn.L.j == "sk"
    vety = []
    for f in p.get("f", []):
        f = kn.L.cisti(kn.L.preloz(f.strip()))
        if not f or f[0] in "*×†" or re.match(r"^(provd|rod\.|roz\.)", f):
            continue
        f = f.rstrip(".")
        if re.match(r"(?!\w*(?:tel|král|manžel|sokol)\b)\w+la?\b", f):   # „padl 1945 u Ostravy“ už sloveso má
            vety.append(f[0].upper() + f[1:] + ".")
        elif f[0].islower() and not re.match(r"[^,.:]{3,40}:\s", f):   # „vojenská služba: útvar 2100“ není řemeslo
            byl = ("Bol" if muz else "Bola") if sk else ("Byl" if muz else "Byla")
            vety.append(f"{byl} {f}.")
        else:
            vety.append(f[0].upper() + f[1:] + ".")
    bio = kn.d["BIO"].get(n)
    return ([bio] if bio else []) + vety


def kdo_vypravi(kn, v):
    """„Vyprávěl tvůj táta Josef, 2026“ podle vypravi (číslo předka nebo křestní jméno) a kdy."""
    kdo = v.get("vypravi")
    n = None
    if isinstance(kdo, str) and kdo.strip() in kn.d["PRIBUZNI"]:   # id ze ZIJICI/PARTNERI není křestní jméno předka
        kdo = {"jmeno": kn.d["PRIBUZNI"][kdo.strip()]}
    if isinstance(kdo, int):
        n = kn.kanon(kdo) if kn.kanon(kdo) in kn.d["P"] else None
    elif isinstance(kdo, str) and kdo.strip():
        n = next((x for x in sorted(kn.d["P"]) if x <= (kn.ego << 3) and zije(kn.d["P"][x])
                  and krestni(kn.d["P"][x]["n"]).lower() == kdo.strip().lower()), None)
    rok = (re.findall(r"(19\d\d|20\d\d)", str(v.get("kdy", ""))) or [""])[0]
    sk = kn.L.j == "sk"
    if n is not None and (n == kn.ego or v_strome(n, kn.ego)):
        muz = muz_osoba(kn, n)
        sloveso = ("Rozprával" if muz else "Rozprávala") if sk else ("Vyprávěl" if muz else "Vyprávěla")
        kdo_t = f"{vztah_tvuj(kn, n)} {krestni(kn.meno(n))}" if n != kn.ego else kn.meno(n)
        return f"{sloveso} {kdo_t}" + (f", {rok}" if rok else "")
    if isinstance(kdo, dict):
        return kdo["jmeno"] + (f", {rok}" if rok else "")
    if isinstance(kdo, str) and kdo.strip():
        return kdo.strip().capitalize() + (f", {rok}" if rok else "")
    return rok


def vzpominka(kn, v, trida=""):
    podpis = kdo_vypravi(kn, v)
    podpis = f'<span class="vz-kdo">{E(podpis)}</span>' if podpis else ""
    txt = inline(re.sub(r"\{(\d+)@?\}", r"[[\1]]", v.get("text", "")), kn)   # {244} = odkaz na osobu jako na webu
    txt = f"„{txt}“" if v.get("doslova") else txt
    return f'<blockquote class="vzpominka {trida}"><p>{txt}</p>{podpis}</blockquote>'


def ram_foto(kn, popis, trida="", radky=2):
    """Rámeček na fotku a pár řádků „kdo je na fotce, kdy a kde“: v knize bez fotek nesmí převážit."""
    return (f'<div class="foto-blok {trida}"><div class="ram-foto"><span>{E(popis)}</span></div>'
            f'<div class="fb-r"><div class="mini">{E(kn.t["kdo_na_fotce"])}</div>{linky(radky)}</div></div>')


NENI_PODOBA = re.compile(r"(hrob(u|y|ka|ky)?|hrbitov\w*|nahrob\w*|pomni[kc]\w*|parte|umrtni\w*|oznameni|dopisy?|pohled(nice)?|list|"
                         r"listin[ay]|doklady?|prukaz\w*|vysvedceni|dum|domu|domy|domek|chalup[ay]|statek|statku|napis|mapa|kostel)$")


def neni_podoba(img, popis):
    """Hrob, dům nebo doklad: podle celých slov v názvu souboru a prvního slova popisku („Dům čp. 5“, ne „Jan před domem“)."""
    import unicodedata
    slova = lambda t: re.findall(r"[a-z]+", "".join(c for c in unicodedata.normalize("NFD", t.casefold()) if not unicodedata.combining(c)))
    return any(NENI_PODOBA.match(w) for w in slova(img) + slova(popis)[:1])


def zemrel(p):
    """Fotka jen u toho, kdo prokazatelně nežije: osoba bez jediného data by jinak platila za zemřelou."""
    rok = rok_nar(p)
    return not zije(p) and bool(rok_umr(p) or any("†" in f for f in p.get("f", [])) or rok and rok < datetime.date.today().year - 100)


def podoby(kn, osoby):
    """Fotky z dokumenty.json, na kterých jsou právě tihle lidé: „foto…“ nebo „…portret…“ v názvu, portrét první.
    Snímky hrobů, domů a dokladů nejsou podoba. Žijící
    a lidé bez jediného data mají v knize jen jméno."""
    if any(x not in kn.mnoz or not zemrel(kn.d["P"][x]) for x in osoby):
        return []
    out = []
    for x in kn.d["DOK"]:
        jm = os.path.basename(str(x.get("img", ""))).casefold()
        je_portret = re.search(r"portr[eé]t", jm)
        if ((je_portret or jm.startswith("foto")) and not neni_podoba(jm, str(x.get("popis") or ""))
                and {kn.kanon(o) for o in x.get("osoby") or []} == set(osoby) and zdroj_obrazku(x["img"])):
            out.append((not je_portret, len(out), x))
    return [x for _, _, x in sorted(out, key=lambda y: y[:2])]


def fotka_osob(kn, dok, trida):
    fig = obrazek(kn, dok["img"], trida=trida)
    return fig if fig else ""


def fotky_paru(kn, par, jm):
    """Společná fotka, jinak portrét každého zvlášť (kdo ho nemá, má rámeček), bez fotek jeden rámeček pro oba."""
    spolu = podoby(kn, par) if len(par) == 2 else []
    if spolu:
        return fotka_osob(kn, spolu[0], "par-foto")
    zvlast = [podoby(kn, [x]) for x in par]
    if not any(zvlast):
        return ram_foto(kn, kn.t["fotka_par"].format(kdo=jm), "vedle", 5)
    return ('<div class="par-dva par-fotky">' + "".join(
        fotka_osob(kn, z[0], "par-portret") if z else ram_foto(kn, kn.t["fotka"], "na-portret", 1) for z in zvlast) + "</div>")


# ───────────────────────── podklady (mapy) ─────────────────────────
PODKLADY = os.path.join(KN, "podklady")
STARA_PX, STARA_W, STARA_H = 1.13, 3000, 1950   # výřez staré mapy pro otvírák: 3,4 × 2,2 km
MAPA_W, MAPA_H = 192.0, 297.0      # mapová strana v mm: spadávka nahoře, dole a na vnější straně, 18 mm od vazby
OD_VAZBY = 18.0


def merc(lon, lat, z):
    n = 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def zmerc(x, y, z):
    n = 2 ** z
    return x / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))


def podklad(jmeno):
    p = os.path.join(PODKLADY, jmeno)
    return p if os.path.exists(p) else None


def slug(t):
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def obce_osoby(kn, n):
    blob = " ".join(kn.d["P"][n].get("f", []))
    return [m for m, v in kn.d["MISTA"].items() if not m.startswith("_") and isinstance(v, dict) and v.get("re")
            and re.search(v["re"], blob)]


def km(a, b):
    return math.hypot((a[0] - b[0]) * 111.32 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 110.57)


def rody(kn):
    """Rody = LINES z data/osoby.py, které leží ve stromu této knihy. Bez LINES: prarodiče (rel. 2. pokolení)."""
    L = kn.d["LINES"]
    if L:
        return [k for k in sorted(L) if kn.kanon(k) in kn.mnoz]
    return [n for n in kn.osoby if kn.rel_gen(n) == 2]


def muzska_linie(kn, n):
    lin = [kn.kanon(n)]
    while True:
        o = kn.kanon(lin[-1] * 2)
        if o not in kn.mnoz or o in lin:
            return lin
        lin.append(o)


def nazev_rodu(kn, k):
    """„Novákovi“: tvar „-ové“ z LINES se v češtině mění na rodinné „-ovi“ (Pokorní a Hrubí zůstávají)."""
    if k in kn.d["LINES"]:
        nz = kn.d["LINES"][k][0]
    else:
        nz = bez_otazniku(kn.meno(muzska_linie(kn, k)[-1])).split()[-1]
    return re.sub(r"ové\b", "ovi", nz) if kn.L.j == "cs" else nz


def domov_rodu(kn, k):
    """Nejčastější obec narození v mužské linii rodu (při shodě ta bližší čtenáři)."""
    poc = {}
    for i, n in enumerate(muzska_linie(kn, kn.kanon(k))):
        m = misto_nar(kn.d["P"][n])
        if m and m in kn.d["MISTA"] and "lat" in kn.d["MISTA"][m]:
            c = poc.setdefault(m, [0, -i])
            c[0] += 1
    return max(poc, key=lambda m: tuple(poc[m])) if poc else None


def domovy_rodu(kn):
    """{rod: obec, slug, lat, lon, px, posun}: výřez staré mapy pro každý rod; stejná obec podruhé blíž a jinde."""
    out, uz = {}, {}
    for k in rody(kn):
        m = domov_rodu(kn, k)
        if not m:
            continue
        i = uz.get(m, 0)
        uz[m] = i + 1
        M = kn.d["MISTA"][m]
        lat, lon, posun = M["lat"], M["lon"], [(0, 0), (700, -450), (-700, 450)][min(i, 2)]
        if i:
            h = kn.kanon(k)
            dm = dum_rodu(kn, k, {x for x in kn.osoby if x == h or v_strome(x, h)})
            if dm and dm.get("obec") == m and dm.get("lat") and dm.get("lon"):
                lat, lon, posun = dm["lat"], dm["lon"], (0, 0)
        out[k] = dict(obec=m, slug=slug(m) + (f"-{i + 1}" if i else ""), lat=lat, lon=lon, px=STARA_PX, posun=posun)
    return out


def body_mapy(kn):
    """Obce na mapě: {obec: lat, lon, gen (počet pokolení), rody, lide}."""
    M, body = kn.d["MISTA"], {}
    hlavy = {kn.kanon(k): k for k in rody(kn)}
    for n in kn.osoby:
        if stav(kn.d["P"][n]) == "unk":
            continue
        rod = next((hlavy[h] for h in hlavy if n == h or v_strome(n, h)), None)
        for m in obce_osoby(kn, n):
            if m not in M or "lat" not in M[m]:
                continue
            b = body.setdefault(m, dict(lat=M[m]["lat"], lon=M[m]["lon"], gen=set(), rody=[], lide=0))
            b["gen"].add(kn.rel_gen(n))
            b["lide"] += 1
            if rod is not None and rod not in b["rody"]:
                b["rody"].append(rod)
    return body


# ───────────────────────── předěly částí ─────────────────────────
RIMSKE = ["", "I", "II", "III", "IV"]


def vejir_predel(kn, cast):
    """Vějíř na předělu je data: zlatě vyplněná pole patří této části (I rodiče a prarodiče, II rody, III všichni
    známí předkové, IV jen čtenář uprostřed)."""
    W, cx, cy, r0 = 1000, 500, 478, 64
    dr = [0, 74, 74, 104, 50, 42, 36, 30]
    hlavy = {kn.kanon(k): k for k in rody(kn)}
    o = [f'<svg viewBox="0 0 {W} {cy}" xmlns="http://www.w3.org/2000/svg" class="pv">']
    r, popisky = r0, []
    for g in range(1, 8):
        r1 = r + dr[g]
        cnt = 1 << g
        for i in range(cnt):
            n = (kn.ego << g) + i
            p = kn.p(n)
            znamy = p is not None and stav(p) != "unk"
            a0, a1 = math.pi * (1 - i / cnt), math.pi * (1 - (i + 1) / cnt)
            pt = lambda rr, a: (cx + rr * math.cos(a), cy - rr * math.sin(a))
            (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pt(r, a0), pt(r1, a0), pt(r1, a1), pt(r, a1)
            vypln, op = "none", 0
            if cast == 1 and g <= 2 and znamy:
                vypln, op = "#B0893C", .9
            elif cast == 2 and kn.kanon(n) in hlavy:
                vypln, op = "#B0893C", .9
            elif cast == 3 and znamy:
                vypln, op = "#B0893C", .10 + .03 * (7 - g)
            o.append(f'<path d="M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f} A{r1},{r1} 0 0 1 {x2:.1f},{y2:.1f} L{x3:.1f},{y3:.1f} '
                     f'A{r},{r} 0 0 0 {x0:.1f},{y0:.1f} Z" fill="{vypln}" fill-opacity="{op:.2f}" stroke="#B0893C" '
                     f'stroke-opacity=".55" stroke-width=".8"/>')
            am, rm = (a0 + a1) / 2, (r + r1) / 2
            x, y = pt(rm, am)
            text = ""
            if cast == 1 and g <= 2 and znamy:
                text, rot = krestni(p["n"]), (0 if g == 1 else 90 - math.degrees(am))
            elif cast == 2 and kn.kanon(n) in hlavy:
                text, rot = nazev_rodu(kn, hlavy[kn.kanon(n)]), -math.degrees(am) + (180 if am > math.pi / 2 else 0)
            if text:
                # paprskovitý název se musí vejít mezi oblouky
                vel = {1: 19, 2: 15}.get(g, 13)
                vel = min(vel, (dr[g] - 8) / len(text) / (.5 if g <= 2 else .74)) if cast == 2 else vel
                popisky.append(f'<text transform="translate({x:.1f},{y:.1f}) rotate({rot:.1f})" class="pv-t g{g}" '
                               f'style="font-size:{vel:.1f}px">{E(text)}</text>')
        r = r1
    stred = "#B0893C" if cast == 4 else "none"
    o.append(f'<path d="M{cx - r0},{cy} A{r0},{r0} 0 0 1 {cx + r0},{cy} Z" fill="{stred}" stroke="#B0893C" stroke-width="1"/>')
    if cast == 4:
        o.append(f'<text x="{cx}" y="{cy - 24}" class="pv-t ty">{E("ty")}</text>')
    o += popisky
    o.append("</svg>")
    return "".join(o)


def predel(kn, cast, nazev, lead):
    t = kn.t
    st = kn.strany.get("c-%d" % cast, 1)
    vpravo = not str(st).isdigit() or int(st) % 2 == 1
    return (f'<section class="strana predel-c {"vpravo" if vpravo else "vlevo"}">{kotva("c-%d" % cast)}<div class="orez">'
            f'<div class="pc-in"><div class="kick">{E(t["cast"][cast])}</div><div class="pc-num">{RIMSKE[cast]}</div>'
            f'<h1>{E(nazev)}</h1><p class="pc-lead">{inline(ty(lead, kn), kn)}</p></div>'
            f'<div class="pc-vejir">{vejir_predel(kn, cast)}</div></div></section>')


def rody_veta(kn):
    """„Neseš v sobě osm rodů. Kovali, orali, tkali sukno… všichni na Pardubicku a Chrudimsku.“ (varianta "kraj")"""
    t, kr = kn.t, rody(kn)
    sl = []
    for k in kr:
        for n in muzska_linie(kn, kn.kanon(k)):
            x = povolani(kn.d["P"][n])
            v = t["remesla_sl"].get(x) if x else None
            if v:
                if v not in sl:
                    sl.append(v)
                break
    veta = t["rody_veta"].format(n=t["cislovky"].get(len(kr), str(len(kr))), rodu=sklon(len(kr), t["rody_slova"]))
    if len(sl) >= 2:
        cin = ", ".join(sl[:-1]) + t["a"] + sl[-1]
        veta += " " + cin[0].upper() + cin[1:] + (", " + kn.v["kraj"] if kn.v.get("kraj") else "") + "."
    elif kn.v.get("kraj"):
        veta += " " + kn.v["kraj"].capitalize() + "."
    return kn.v.get("rody_uvod") or veta


# ───────────────────────── část I: tvoji nejbližší ─────────────────────────
def pata(kn, nazev):
    """Živé zápatí: pojmenovaná strana s názvem části nebo rodu vedle čísla strany (CSS skládá css_pat)."""
    i = kn.paty.setdefault(nazev, len(kn.paty) + 1)
    return f' style="page:pata{i}"'


def css_pat(kn):
    out = []
    for nazev, i in kn.paty.items():
        c = 'content: "' + re.sub(r'([\\"])', r"\\\1", typo(nazev)).replace("<", "") + '"'
        out.append(f"@page pata{i} {{ @bottom-right {{ {c}; }} }}\n"
                   f"@page pata{i}:left {{ @bottom-right {{ content: none; }} @bottom-left {{ {c}; }} }}")
    return "\n".join(out)


def otvirak(kn, k, kicker, nazev, lead=""):
    l = f'<p class="ot-lead">{inline(lead, kn)}</p>' if lead else ""
    kk = f'<div class="kick">{E(kicker)}</div>' if kicker else ""
    return f'<header class="otvirak">{kotva(k)}{kk}<h2>{E(nazev)}</h2>{l}</header>'


def portret(kn, n, kicker=None, vzp=()):
    p = kn.d["P"][n]
    kick = kicker if kicker is not None else vztah_tvuj(kn, n).capitalize()
    radek = zivot_radek(kn, n)
    vety = zivot_vety(kn, n)
    h = [f'<div class="portret">{kotva("o%d" % n) if n in kn.mnoz else ""}<div class="kick">{E(kick)}</div>'
         f'<div class="po-jm">{E(p["n"])}</div>']
    if radek:
        h.append(f'<div class="po-zivot">{E(radek)}</div>')
    if vety:
        h.append(f'<p class="po-text">{inline(" ".join(vety), kn)}</p>')
    for v in vzp:
        h.append(vzpominka(kn, v, "mala"))
    h.append("</div>")
    return "".join(h)


def vyska_fotky(texty, misto, nejvic):
    """Nejvyšší fotka (mm), se kterou se text delšího ze sloupců ještě vejde na stranu (asi 42 znaků na 5,3mm řádek)."""
    return min(nejvic, max(60, misto - max(len(re.sub("<[^>]+>", "", x)) / 42 * 5.3 + x.count("<blockquote") * 10 for x in texty)))


def kapitola_nejblizsi(kn):
    t, P = kn.t, kn.d["P"]
    p = os.path.join(TEXTY, "uvod.md")
    uvod_t = md(kn.fmt(cti_md(p)[1]), kn) if os.path.exists(p) else f'<p class="prvni">{inline(ty(t["uvod_kniha"], kn), kn)}</p>'
    out = [f'<section class="kapitola nejblizsi"{pata(kn, t["casti"][1])}>{otvirak(kn, "k-nejblizsi", t["cast_k"][1], t["k_rodice"])}'
           f'<div class="mira uvod-t">{uvod_t}</div>']
    rodice = [kn.kanon(kn.ego * 2 + i) for i in (0, 1)]
    karty = []
    spolu = podoby(kn, rodice)   # společná má přednost jako u prarodičů
    s_fotkou = "na-portret" if any(podoby(kn, [n]) for n in rodice) else ""   # rámeček vedle fotky stejně vysoký
    for n in rodice:
        if n not in kn.mnoz:
            continue
        foto = podoby(kn, [n])
        obr = "" if spolu else fotka_osob(kn, foto[0], "par-portret") if foto else ram_foto(kn, t["fotka"], s_fotkou)
        karty.append(f'<div class="rodic">{obr}{portret(kn, n, vzp=kn.vzp_i.get(n, []))}</div>')
    if spolu:
        out.append(f'<div class="rodice-spolu" style="--foto:{vyska_fotky(karty, 140, 95):.0f}mm">{fotka_osob(kn, spolu[0], "par-foto")}'
                   f'<div class="par-dva">{"".join(karty)}</div></div>')
    elif karty:
        out.append(f'<div class="rodice">{"".join(karty)}</div>')
    for dite in rodice:
        o, m = kn.kanon(2 * dite), kn.kanon(2 * dite + 1)
        par = [x for x in (o, m) if x in kn.mnoz]
        if not par:
            continue
        jm = t["a"].join(krestni(P[x]["n"]) for x in par)
        kick = t["rodice_koho"].format(koho=f"{vztah_tvuj(kn, dite, 2)} {genitiv(krestni(P[dite]['n']), not muz_osoba(kn, dite))}")
        rok, obec = svatba(kn, o) if o in kn.mnoz else (None, None)
        sv = ""
        if rok and len(par) == 2 and not zije(P[o]) and not zije(P[m]):
            kde = v_obci(kn, obec) if obec else None
            sv = f'<p class="par-svatba">{E(t["vzali_se"].format(rok=rok) + (" " + kde if kde else "") + ".")}</p>'
        texty = [portret(kn, x, vzp=kn.vzp_i.get(x, [])) for x in par]
        out.append(f'<div class="par nova-strana" style="--foto:{vyska_fotky(texty, 172, 118):.0f}mm"><div class="kick">{E(kick)}</div><h3 class="par-h">{E(jm)}</h3>{sv}'
                   f'{fotky_paru(kn, par, jm)}'
                   f'<div class="par-dva">{"".join(texty)}</div></div>')
    out.append(f'<div class="vejir-blok nova-strana">{kotva("k-vejir")}<div class="kick">{E(t["cast_k"][1])}</div>'
               f'<h2 class="h2-maly">{E(t["k_vejir"])}</h2>{vejir(kn)}</div>')
    out.append("</section>")
    return "\n".join(out)


def vejir(kn, max_g=6):
    """Celý kruh přes šířku strany (mm): otcova strana vlevo, matčina vpravo; jména v 5. a 6. pokolení asi 6 b."""
    PT = 0.3528
    R = [9, 23, 35, 46, 57, 69.5, 82]
    znama = max([kn.rel_gen(n) for n in kn.osoby if stav(kn.d["P"][n]) != "unk"] or [1])
    max_g = min(max_g, max(3, znama + 1))   # malý strom: nejvýš jeden prázdný kruh navíc, zato větší písmo
    zv = R[6] / R[max_g]
    R = [r_ * zv for r_ in R]
    PIS = {g: b * min(zv, 1.4) for g, b in {1: 8.5, 2: 9, 3: 8.5, 4: 7.5, 5: 6.6, 6: 6.2}.items()}
    fill = {"doc": "#D9E0EA", "prob": "#F1E8D4", "plow": "#F6F2EA", "fam": "#EBDDDD", "unk": "#FFFFFF", "mh": "#F6F2EA"}
    out = ['<svg class="vejir" viewBox="-82.5 -82.5 165 165" xmlns="http://www.w3.org/2000/svg">',
           f'<circle r="{R[0]}" fill="#16233F"/>']
    jm = kn.v.get("jmeno") or (kn.meno(kn.ego) if kn.ego in kn.d["P"] else "")
    out.append(f'<text class="v0" style="font-size:{min(9 * min(zv, 1.4) * PT, (2 * R[0] - 2) / max(1, len(krestni(jm))) / .52):.2f}px">{E(krestni(jm))}</text>')
    pts = lambda rr, a: (rr * math.cos(a), -rr * math.sin(a))
    for g in range(1, max_g + 1):
        r, r1, cnt = R[g - 1], R[g], 1 << g
        for i in range(cnt):
            n = (kn.ego << g) + i
            a0, a1 = math.pi * (1.5 - 2 * i / cnt), math.pi * (1.5 - 2 * (i + 1) / cnt)
            p = kn.p(n)
            (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pts(r, a0), pts(r1, a0), pts(r1, a1), pts(r, a1)
            out.append(f'<path d="M{x0:.2f},{y0:.2f} L{x1:.2f},{y1:.2f} A{r1},{r1} 0 0 1 {x2:.2f},{y2:.2f} '
                       f'L{x3:.2f},{y3:.2f} A{r},{r} 0 0 0 {x0:.2f},{y0:.2f} Z" fill="{fill[stav(p)] if p else "#FFFFFF"}" '
                       f'stroke="#9AA3B0" stroke-width=".12"/>')
            if not p:
                continue
            am, rm = (a0 + a1) / 2, (r + r1) / 2
            x, y = pts(rm, am)
            casti = bez_otazniku(p["n"]).split()
            radky = [casti[0], " ".join(casti[1:])]
            if 2 <= g <= 4 and not zije(p) and kn.roky(kn.kanon(n)):
                radky.append(kn.roky(kn.kanon(n)))
            st = math.degrees(am) % 360
            if g == 1:
                rot, mist = 0, r1 - r - 2.4
            elif g <= 4:   # podél oblouku, v dolní půlce otočené, ať se čte zleva doprava
                rot, mist = (90 - st if st < 180 else 270 - st), (a0 - a1) * rm - 2
            else:          # paprskovitě
                rot, mist = (-st if st < 90 or st > 270 else 180 - st), r1 - r - 1
            fs = min(PIS[g] * PT, mist / max(1, max(len(x_) for x_ in radky[:2])) / 0.5)
            krok = fs * 1.12
            t = "".join(f'<tspan x="0" y="{(j - (len(radky) - 1) / 2) * krok:.2f}"'
                        + (f' style="font-size:{fs * .82:.2f}px;fill:#555B66"' if j == 2 else "") + f'>{E(x_)}</tspan>'
                        for j, x_ in enumerate(radky) if x_)
            out.append(f'<text transform="translate({x:.2f},{y:.2f}) rotate({rot:.1f})" style="font-size:{fs:.2f}px" class="vt">{t}</text>')
    out.append("</svg>")
    leg = "".join(f'<span class="vl"><span class="vl-b" style="background:{fill[k]}"></span>{E(kn.t["st"][k])}</span>'
                  for k in ("doc", "prob", "plow", "fam"))
    return (f'<figure class="vejir-f siroky">{"".join(out)}<figcaption class="vejir-pop">{leg}<br>'
            f'{E(kn.t["vejir_pop"])}</figcaption></figure>')


def vejir_kresba(kn, max_g=7):
    """Obálka bez fotky: vějíř předků čtenáře jako tenká zlatá kresba. Známý předek = vyplněné pole."""
    W, H = 760, 400
    cx, cy, r0 = W / 2, 392, 40
    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">']
    r = r0
    for g in range(1, max_g + 1):
        r1 = r + (48 if g < 4 else 42 if g < 6 else 36)
        cnt = 1 << g
        for i in range(cnt):
            n = (kn.ego << g) + i
            a0, a1 = math.pi * (1 - i / cnt), math.pi * (1 - (i + 1) / cnt)
            pts = lambda rr, a: (cx + rr * math.cos(a), cy - rr * math.sin(a))
            (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pts(r, a0), pts(r1, a0), pts(r1, a1), pts(r, a1)
            znamy = kn.p(n) is not None and stav(kn.p(n)) != "unk"
            o.append(f'<path d="M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f} A{r1},{r1} 0 0 1 {x2:.1f},{y2:.1f} '
                     f'L{x3:.1f},{y3:.1f} A{r},{r} 0 0 0 {x0:.1f},{y0:.1f} Z" fill="{"#B0893C" if znamy else "none"}" '
                     f'fill-opacity="{0.10 + 0.05 * (max_g - g) / max_g:.2f}" stroke="#B0893C" stroke-width=".55" stroke-opacity=".75"/>')
        r = r1
    o.append(f'<path d="M{cx-r0},{cy} A{r0},{r0} 0 0 1 {cx+r0},{cy} Z" fill="#B0893C" fill-opacity=".85"/></svg>')
    return "".join(o)


# ───────────────────────── část II: rody ─────────────────────────
def rozdel_vzpominky(kn):
    """Vzpomínka patří rodu, ve kterém je její nejvzdálenější osoba (3. pokolení a dál); jinak do části I."""
    hlavy = {kn.kanon(k): k for k in rody(kn)}
    kn.vzp_rod, kn.vzp_i, kn.vzp_zbyle, mimo = {}, {}, [], []
    for v in kn.d["VZP"]:
        osoby = [kn.kanon(o) for o in v.get("osoby", []) if isinstance(o, int) and kn.kanon(o) in kn.mnoz]
        if not osoby and v.get("osoby"):   # jiná větev, nebo jen příbuzní ze ZIJICI/PARTNERI
            mimo.append(str(v.get("id", "?")))
            continue
        hl = max(osoby, key=kn.rel_gen) if osoby else None
        rod = next((hlavy[h] for h in hlavy if hl is not None and (hl == h or v_strome(hl, h))), None)
        if rod is not None:
            kn.vzp_rod.setdefault(rod, []).append(v)
        elif hl is not None and 1 <= kn.rel_gen(hl) <= 2:   # část I ukazuje jen rodiče a prarodiče
            kn.vzp_i.setdefault(hl, []).append(v)
        else:
            kn.vzp_zbyle.append(v)
    if mimo and not getattr(kn, "mimo_hlaseno", False):
        kn.mimo_hlaseno = True
        print(f"  vzpomínky mimo knihu (žádný předek z téhle knihy v `osoby`): {', '.join(mimo)}")


def stara_mapa_rodu(kn, k):
    d = domovy_rodu(kn).get(k)
    if not d:
        return None
    src = podklad(os.path.join("stara", d["slug"] + ".jpg"))
    meta = jload(os.path.join(PODKLADY, "stara.json"), {}).get(d["slug"])
    if not src:
        return None
    return dict(d, src=src, meta=meta)


def dum_rodu(kn, k, clenove):
    for dm in jload(os.path.join(ROOT, "data", "domy.json"), {}).get("domy", []):
        if any(kn.kanon(x.get("k", 0)) in clenove for x in dm.get("lidi", [])):
            return dm
    return None


def poloha_v_mape(mapa, lat, lon):
    """Zlomky (fx, fy) bodu ve výřezu staré mapy, nebo None (bez metadat nebo mimo)."""
    m = mapa.get("meta") if mapa else None
    if not m or lat is None or lon is None:
        return None
    try:
        import stara_mapa
    except ImportError:
        return None
    x, y = stara_mapa.do_jtsk(lat, lon)
    fx = 0.5 + (x - m["x"]) / (m["w"] * m["px"])
    fy = 0.5 - (y - m["y"]) / (m["h"] * m["px"])
    return (fx, fy) if 0.03 < fx < 0.97 and 0.03 < fy < 0.97 else None


def otvirak_rodu(kn, k, i, nazev, mapa, dum, hlas):
    t = kn.t
    kk = kn.kanon(k)
    strana = kn.strany.get("r%d" % k, 1)
    vpravo = not str(strana).isdigit() or int(strana) % 2 == 1
    barva = kn.barva_rodu.get(k, "#16233F")
    img, pop = "", ""
    if mapa:
        rel = priprav(kn, mapa["src"], "stara_" + mapa["slug"] + ".jpg", sirka=3000, uprava=TON_MAPY)
        kruh = ""
        if dum:
            pol = poloha_v_mape(mapa, dum.get("lat"), dum.get("lon"))
            if pol:   # pole obrázku 192 × 163 mm, obrázek 2000 × 1300 (cover): přepočet na procenta pole
                bw, bh = 210 - OD_VAZBY, 163.0
                iw = bh * (mapa["meta"]["w"] / mapa["meta"]["h"])
                x = (bw - iw) / 2 + pol[0] * iw
                y = pol[1] * bh
                if 10 < x < bw - 10 and 10 < y < bh - 10:
                    kruh = f'<div class="kruh" style="left:{x / bw * 100:.2f}%;top:{y / bh * 100:.2f}%"></div>'
        img = f'<div class="otv-img" style="background-image:url(\'{rel}\')">{kruh}</div>'
        co = t["stara_popis"].format(obec=mapa["obec"])
        proc = ""
        if dum and dum.get("stav_text"):
            proc = dum["stav_text"].split(":")[0] + (f", {typo(dum['doba'])}" if dum.get("doba") else "")
        pop = (f'<div class="otv-pop"><span class="pop-co">{E(typo(co))}</span>'
               + (f'<span class="pop-proc">{E(typo(proc))}</span>' if proc else "") + "</div>")
    kontext = kontext_rodu(kn, k)
    return (f'<section class="strana otv {"vpravo" if vpravo else "vlevo"}{"" if img else " bez-img"}">{kotva("r%d" % k)}'
            f'<div class="orez">{img}{pop}<div class="otv-txt"><div class="kick">'
            f'{E(t["rod_poradi"].format(c=t["poradi"].get(i, str(i))))}</div><h2><span>{E(nazev)}</span>'
            f'<span class="otv-cislo" style="color:{barva}">{i:02d}</span></h2>'
            f'<p class="otv-ctx">{E(typo(kontext))}</p>{hlas}</div></div></section>')


def kontext_rodu(kn, k):
    """„Tohle je rod tvého pradědečka Jana, tatínka tvého dědečka Františka. Nejstarší, koho po otcích známe, …“"""
    t, P = kn.t, kn.d["P"]
    h = kn.kanon(k)
    zena_h = not muz_osoba(kn, h)
    veta = t["rod_ctx"].format(koho=f"{vztah_tvuj(kn, h, 2)} {genitiv(krestni(P[h]['n']), zena_h)}")
    dite = h // 2
    if dite != kn.ego and (dite in kn.mnoz or dite == kn.ego):
        rodic = t["rodic_gen"][0 if not zena_h else 1]
        veta = veta[:-1] + f", {rodic} {vztah_tvuj(kn, dite, 2)} {genitiv(krestni(P[dite]['n']), not muz_osoba(kn, dite))}."
    lin = muzska_linie(kn, h)
    if len(lin) >= 3:
        nej = lin[-1]
        pn = P[nej]
        rok = rok_nar(pn)
        if rok:
            kolem = bool(re.search(r"asi|kolem|okolo|~|\?", pn.get("y", "") + " " + " ".join(pn.get("f", [])[:1])))
            pv = povolani(pn)
            kdo = (pv + " " if pv else "") + pn["n"]
            veta += " " + t["nejstarsi"].format(kdo=kdo, rok=rok, kolem=t["kolem"] if kolem else t["roku"])
    return veta


HLAS_MAX = 320   # znaků: delší vzpomínka by se na pevnou stranu otvíráku nevešla a zmizela by celá


def hlas_rodu(kn, k, vz, clenove, pouzite):
    """Jeden hlas rodiny na otvíráku: vzpomínka, jinak řádek zápisu z matriky."""
    t = kn.t
    if vz:
        return vzpominka(kn, vz[0], "hlas")
    for n in sorted(clenove, key=kn.rel_gen):
        if zije(kn.d["P"][n]):
            continue
        for r in zaznamy_osoby(kn, n):
            z = kn.d["Z"][r]
            if z.get("shrnuti") and r not in pouzite:
                druh = t["druh"].get(z.get("druh"), t["zaznam"])
                return (f'<blockquote class="vzpominka hlas zapis"><p>„{inline(kn.L.cisti(kn.L.preloz(z["shrnuti"])), kn)}“</p>'
                        f'<span class="vz-kdo">{E(t["z_matriky"].format(druh=druh.lower(), datum=typo(str(z.get("datum", "")))))}</span></blockquote>')
    return ""


def prouzek(kn, h):
    """ty → táta Josef → děda František → praděda Jan → Václav 1858 → … → Jakub, kolem 1665"""
    cesta = []
    n = h
    while n >= kn.ego:
        cesta.append(n)
        if n == kn.ego:
            break
        n //= 2
    cesta.reverse()
    lin = muzska_linie(kn, h)[1:]
    pol = []
    for n in cesta + lin:
        if n == kn.ego:
            pol.append(f'<span class="pr-o pr-ty"><em></em><b>{E(kn.t["ty"])}</b></span>')
            continue
        p = kn.d["P"][n]
        vz = vztah_kratky(kn, n) if n in cesta else ""
        jm = krestni(p["n"])
        rok = "" if zije(p) else (str(rok_nar(p)) if rok_nar(p) else "")
        kol = kn.t["kolem_kr"] + " " if rok and re.search(r"asi|kolem|okolo", p.get("y", "")) else ""
        pol.append(f'<span class="pr-o{" pr-h" if n == h else ""}"><em>{E(vz)}</em><b>{E(jm)}</b>'
                   + (f'<i>{E(kol + rok)}</i>' if rok else "") + "</span>")
    if len(pol) > 11:
        pol = pol[:6] + ['<span class="pr-o pr-tri"><em></em><b>…</b></span>'] + pol[-3:]
    return f'<div class="linie-pr siroky{" husta" if len(pol) > 9 else ""}">' + "".join(pol) + "</div>"


def mini_portrety(kn, h, lin):
    """Rod bez příběhu: jeden odstavec po mužské linii (kdo, roky, řemeslo) a jeden lidský detail ze SIDE."""
    t, P = kn.t, kn.d["P"]
    vety, minule, detail = [], None, False
    for i, n in enumerate(lin[:4]):
        p = P[n]
        if zije(p) or stav(p) == "unk":
            continue
        muz = muz_osoba(kn, n)
        roky = typo(kn.roky(n))
        kdo = p["n"] + (f" ({roky})" if roky else "")
        if i:
            kdo = t["jeho_otec" if muz_osoba(kn, lin[i - 1]) else "jeji_otec"].format(kdo=kdo)
        plne = next((kn.L.cisti(f.strip()).rstrip(".") for f in p.get("f", []) if f.strip()[:1].islower()
                     and not re.match(r"^(provd|rod\.|roz\.)", f.strip())), None)
        pv = povolani(p)
        byl = t["byl"] if muz else t["byla"]
        if plne:
            vety.append(f"{kdo} {byl} {t['take'] + ' ' + pv if pv and pv == minule else plne}.")
        elif i:
            vety.append(f"{kdo}.")
        minule = pv
        if not detail:
            sd = [x for x in kn.d["SIDE"] if x.get("k") == n and not side_zije(x, P) and x.get("t")]
            veta = (f'{x_["n"]}: {kn.L.cisti(x_["t"]).rstrip(".")}.' if (x_ := next(iter(sd), None))
                    else kn.d["BIO"].get(n) or "")   # hned za větou o předkovi a se jménem, ať nepadne na jiného
            if veta:
                vety.append(veta)
                detail = True
    return f'<p class="prvni">{inline(" ".join(vety), kn)}</p>' if vety else ""


def dum_blok(kn, dum, mapa):
    t = kn.t
    vety = []
    if dum.get("kontext"):
        vety.append(jmena_v_textu(kn, dum["kontext"]).strip())
    maj = (dum.get("majitele") or {}).get("rada", [])
    cast, rada, minule = [], [], (None, None)
    for x in maj:
        jak = (x.get("jak") or "").strip()
        kdo, rok = x.get("kdo", ""), x.get("rok", "")
        druh = "p" if re.search(r"přižen", jak) else "o" if re.search(r"po (otci|matce|rodičích)|zděd", jak) else                "k" if re.search(r"koup", jak) else "j"
        prij = kdo.split()[1] if len(kdo.split()) > 1 else ""
        if druh == "o" and minule[0] == "o" and prij and prij == minule[1]:
            rada.append(t["dum_rok"].format(rok=rok, kdo=kdo.replace(" " + prij, "")))
            continue
        if rada:
            cast[-1] += ", " + t["dum_po_nem"] + " " + (t["a"].join([", ".join(rada[:-1]), rada[-1]]) if len(rada) > 1 else rada[0])
            rada = []
        s_ = t["dum_prizenil" if druh == "p" else "dum_po" if druh == "o" else "dum_koupil" if druh == "k" else "dum_jinak"]
        s_ = s_.format(rok=rok, kdo=kdo, jak=jak)
        if re.search(r"á$", bez_otazniku(kdo)):   # Anna Zelená → koupila, převzala
            s_ = re.sub(r"\b(koupil|kúpil|převzal|prevzal)\b", r"\1a", s_)
        cast.append(s_ if not cast else s_[0].lower() + s_[1:])
        minule = (druh, prij)
    if rada:
        cast[-1] += ", " + t["dum_po_nem"] + " " + (t["a"].join([", ".join(rada[:-1]), rada[-1]]) if len(rada) > 1 else rada[0])
    if cast:
        vety.append(", ".join(cast) + ".")
    fig = ""
    vlastni = podklad(os.path.join("domy", slug(str(dum.get("id", ""))) + ".jpg")) if dum.get("id") else None
    pol = poloha_v_mape(mapa, dum.get("lat"), dum.get("lon")) if mapa else None
    if vlastni:
        rel = priprav(kn, vlastni, f"dum_{slug(str(dum['id']))}.jpg", sirka=2400, uprava=TON_MAPY)
        fig = (f'<figure class="dum-f"><div class="dum-img"><img src="{rel}" alt="">'
               f'<div class="kruh" style="left:50%;top:50%"></div></div>'
               f'<figcaption><span class="pop-co">{E(typo(t["dum_popis"].format(obec=dum.get("obec", ""), cp=dum.get("cp", ""))))}</span>'
               f'</figcaption></figure>')
    elif pol and MAGICK:
        meta = mapa["meta"]
        sw, sh = 0.34, 0.26
        x0 = min(max(pol[0] - sw / 2, 0), 1 - sw)
        y0 = min(max(pol[1] - sh / 2, 0), 1 - sh)
        rel = priprav(kn, mapa["src"], f"dum_{slug(dum.get('id', 'dum'))}.jpg", crop=(x0, y0, x0 + sw, y0 + sh), sirka=1800, uprava=TON_MAPY)
        kx, ky = (pol[0] - x0) / sw * 100, (pol[1] - y0) / sh * 100
        fig = (f'<figure class="dum-f"><div class="dum-img"><img src="{rel}" alt="">'
               f'<div class="kruh" style="left:{kx:.2f}%;top:{ky:.2f}%"></div></div>'
               f'<figcaption><span class="pop-co">{E(typo(t["dum_popis"].format(obec=dum.get("obec", ""), cp=dum.get("cp", ""))))}</span>'
               f'</figcaption></figure>')
    nad = (dum.get("stav_text") or t["dum_h"]).split(":")[0]
    if fig:   # obrázek vlevo, text vpravo: dům se vejde na stránku s příběhem
        return (f'<div class="dum s-obr siroky">{fig}<div class="dum-t"><h3>{E(nad)}</h3>'
                f'<p class="prvni">{inline(" ".join(vety), kn)}</p></div></div>')
    return (f'<div class="dum"><h3>{E(nad)}</h3><p class="prvni">{inline(" ".join(vety), kn)}</p></div>') if vety else ""


def zapis_blok(kn, r):
    """Výřez zápisu jako doklad: téměř ve skutečné velikosti, zlatá svorka u řádku, shrnutí jako čtení."""
    t = kn.t
    z = kn.d["Z"][r]
    src = os.path.join(ROOT, "vyrezy", r + ".jpg")
    boxes = kn.d["ZVYR"].get(r, {}).get("boxes") or []
    crop, sv0, sv1 = None, 0.2, 0.8
    if boxes:
        y0 = max(0, min(b[1] for b in boxes) - 0.12)
        y1 = min(1, max(b[3] for b in boxes) + 0.12)
        crop = (0, y0, 1, y1)
        sv0 = (min(b[1] for b in boxes) - y0) / (y1 - y0)
        sv1 = (max(b[3] for b in boxes) - y0) / (y1 - y0)
    rel = priprav(kn, src, "z_" + r + ".jpg", crop=crop if MAGICK else None, sirka=1800)
    sv = kn.d["SVAZKY"].get(z.get("svazek"), {})
    pram = kn.L.drobne(" · ".join(x for x in (sv.get("archiv"), sv.get("svazek")) if x))
    druh = t["druh"].get(z.get("druh"), t["zaznam"])
    sn = f', {t["snimek"]} {z["snimek"]}' if z.get("snimek") not in (None, "", 0) else ""
    return (f'<figure class="doklad siroky"><div class="dk-img"><img src="{rel}" alt="">'
            f'<div class="svorka" style="top:{sv0 * 100:.1f}%;height:{(sv1 - sv0) * 100:.1f}%"></div></div>'
            f'<figcaption><span class="pop-co">{E(druh)}, {E(typo(str(z.get("datum", ""))))}</span>'
            f'<span class="dk-cteni">„{inline(kn.L.cisti(kn.L.preloz(z.get("shrnuti", ""))), kn)}“</span>'
            f'<span class="z-pramen">{E(pram)}{E(sn)}</span></figcaption></figure>')


def jak_k_tobe(kn, h, text=""):
    t, P = kn.t, kn.d["P"]
    if h % 2 == 0:
        o, m = h, kn.kanon(h + 1)
    else:
        o, m = kn.kanon(h - 1), h
    dite = h // 2
    if dite < kn.ego:
        return ""
    vety = []
    if o in kn.mnoz and m in kn.mnoz and not zije(P[o]) and not zije(P[m]):
        rok, _ = svatba(kn, o)
        if rok and str(rok) not in text:   # svatbu už vypráví příběh: nepsat ji podruhé
            vety.append(t["vzali_se_par"].format(a=P[o]["n"], b=P[m]["n"], rok=rok))
    dd = t["syn"] if muz_osoba(kn, dite) else t["dcera"]
    vety.append(t["jejich_ty"].format(dite=dd) if dite == kn.ego else
                t["jejich_dite"].format(dite=dd, jm=krestni(P[dite]["n"]), vztah=vztah_tvuj(kn, dite)))
    return f'<p class="k-tobe">{inline(" ".join(vety), kn)}</p>'


def iniciala(telo):
    """První odstavec příběhu začíná iniciálou v barvě rodu."""
    return re.sub(r'<p( class="prvni")?>(?=\w)', '<p class="prvni inic">', telo, count=1)


def rod_kapitola(kn, k, i, pouzite_z):
    """(HTML, kratky). Rod bez mapy, domu, zápisu a příběhu by měl otvírák a jednu větu na dvou skoro prázdných
    stranách: takové rody jdou za sebou na společné strany (sestav je balí do jedné sekce)."""
    t, P = kn.t, kn.d["P"]
    h = kn.kanon(k)
    lin = muzska_linie(kn, h)
    clenove = {x for x in kn.osoby if x == h or v_strome(x, h)}
    nazev = nazev_rodu(kn, k)
    pribeh = next(((f, m, tx) for f, m, tx in kn.d["PRIBEHY"] if str(k) in re.findall(r"\d+", m.get("rod", ""))), None)
    if pribeh:
        kn.pouzite_pribehy.add(pribeh[0])
    vz = kn.vzp_rod.get(k, [])
    mapa = stara_mapa_rodu(kn, k)
    dum = dum_rodu(kn, k, clenove)
    zap = next((r for n in lin if not zije(P[n]) for r in zaznamy_osoby(kn, n)
                if r not in pouzite_z and os.path.exists(os.path.join(ROOT, "vyrezy", r + ".jpg"))), None)
    if zap:
        pouzite_z.add(zap)
    kratka = next((v for v in vz if len(v.get("text", "")) <= HLAS_MAX), None)
    hlas = hlas_rodu(kn, k, [kratka] if kratka else [], [n for n in lin], pouzite_z)
    vlastni = os.path.join(TEXTY, "rody", f"{k}.md")
    kratky = not (mapa or dum or zap or pribeh or os.path.exists(vlastni) or len(vz) > 1)
    barva = kn.barva_rodu.get(k, "#16233F")
    h_ = [otvirak_rodu(kn, k, i, nazev, mapa, dum if dum and dum.get("obec") == (mapa or {}).get("obec") else None, hlas)]
    lead = kn.d["LINES"][k][1] if k in kn.d["LINES"] and len(kn.d["LINES"][k]) > 1 else ""
    if not lead and pribeh and pribeh[1].get("lead"):
        lead = kn.L.cisti(pribeh[1]["lead"])
    telo = [prouzek(kn, h)]
    if lead:
        telo.append(f'<p class="lede">{inline(typo(lead), kn)}</p>')
    if os.path.exists(vlastni):
        telo.append(iniciala(md(kn.fmt(cti_md(vlastni)[1]), kn)))
    elif pribeh:
        telo.append(iniciala(md(kn.fmt(pribeh[2]), kn)))
    else:
        telo.append(mini_portrety(kn, h, lin))
    telo += [vzpominka(kn, v) for v in vz if v is not kratka]
    if dum:
        telo.append(dum_blok(kn, dum, mapa if mapa and dum.get("obec") == mapa["obec"] else None))
    if zap:
        telo.append(zapis_blok(kn, zap))
    telo.append(jak_k_tobe(kn, h, "".join(telo)))
    if kratky:
        return (f'<article class="rod-kratky" style="--rod:{barva}">{kotva("r%d" % k)}<div class="kick">'
                f'{E(t["rod_poradi"].format(c=t["poradi"].get(i, str(i))))}</div><h2 class="h2-maly"><span>{E(nazev)}</span>'
                f'<span class="otv-cislo">{i:02d}</span></h2><p class="otv-ctx">{E(typo(kontext_rodu(kn, k)))}</p>'
                f'{"".join(telo[:1])}<div class="mira">{"".join(telo[1:-1])}{hlas}{telo[-1]}</div></article>'), True
    h_.append(f'<section class="kapitola rod-telo"{pata(kn, nazev)}><div class="mira" style="--rod:{barva}">{"".join(telo)}</div></section>')
    return "\n".join(h_), False


def patri_do_knihy(kn, meta):
    """Příběh jen o lidech nebo rodu mimo strom téhle knihy (máminy předky v knize pro tátu) do ní nepatří."""
    ost = cisla(meta.get("osoby")) or [k for k in cisla(meta.get("rod")) if kn.kanon(k) in kn.d["P"]]
    return not ost or any(kn.kanon(o) in kn.mnoz for o in ost)


def dalsi_pribehy(kn):
    out, kap = [], []
    for f, meta, telo in kn.d["PRIBEHY"]:
        if f in kn.pouzite_pribehy or not patri_do_knihy(kn, meta):
            continue
        k = "p-" + re.sub(r"[^\w-]", "", f[:-3])
        nazev = meta.get("title") or meta.get("nazev") or f[:-3]
        kap.append((k, nazev))
        lead = meta.get("lead")
        lead = f'<p class="lede">{inline(kn.L.cisti(lead), kn)}</p>' if lead else ""
        out.append(f'<article class="pribeh">{kotva(k)}<div class="kick">{E(kn.t["k_pribehy"])}</div>'
                   f'<h2>{inline(nazev, kn)}</h2>{lead}{md(kn.fmt(telo), kn)}</article>')
    if kn.vzp_zbyle:
        kap.append(("p-vzpominky", kn.t["vzpominky"]))
        out.append(f'<article class="pribeh">{kotva("p-vzpominky")}<h2>{E(kn.t["vzpominky"])}</h2>'
                   + "".join(vzpominka(kn, v) for v in kn.vzp_zbyle) + "</article>")
    if not out:
        return None, []
    return f'<section class="kapitola pribehy"{pata(kn, kn.t["casti"][2])}><div class="mira">{"".join(out)}</div></section>', kap


# ───────────────────────── část III: kraj a doba ─────────────────────────
MAPA_MIN_KM = 25   # výška mapy v terénu: sousední (nebo jediné společné) vsi by jinak daly nulové či nesmyslné měřítko


def mapa_strana(kn):
    t = kn.t
    body = body_mapy(kn)
    if len(body) < 2:
        return ""
    strana = kn.strany.get("k-mapa", 1)
    vpravo = not str(strana).isdigit() or int(strana) % 2 == 1
    rel = jload(os.path.join(PODKLADY, "relief.json"), None)
    osm = jload(os.path.join(PODKLADY, "osm.json"), {"reky": [], "mesta": []})
    W, H = MAPA_W, MAPA_H
    if rel and podklad("relief.jpg"):
        z = rel["z"]
        fx0, fy0, fx1, fy1 = rel["x0"], rel["y0"], rel["x1"], rel["y1"]
        s = max(W / (fx1 - fx0), H / (fy1 - fy0))
        ox = (W - (fx1 - fx0) * s) / 2
        P_ = lambda lon, lat: ((merc(lon, lat, z)[0] - fx0) * s + ox, (merc(lon, lat, z)[1] - fy0) * s)
        src = priprav(kn, podklad("relief.jpg"), "relief.jpg", sirka=2600)
        podkl = (f'<image href="{src}" x="{ox:.2f}" y="0" width="{(fx1 - fx0) * s:.2f}" height="{(fy1 - fy0) * s:.2f}" '
                 f'preserveAspectRatio="none"/>')
    else:   # bez podkladů: obce na čistém papíře
        z = 11
        xs = [merc(b["lon"], b["lat"], z)[0] for b in body.values()]
        ys = [merc(b["lon"], b["lat"], z)[1] for b in body.values()]
        km_dlazdice = 40075.017 * math.cos(math.radians(zmerc(xs[0], ys[0], z)[1])) / 2 ** z
        Hm = max((max(ys) - min(ys)) / 0.56, (max(xs) - min(xs)) / 0.8 / (W / H), MAPA_MIN_KM / km_dlazdice)
        fx0, fy0 = (min(xs) + max(xs)) / 2 - Hm * W / H / 2, min(ys) - 0.1 * Hm
        s = H / Hm
        P_ = lambda lon, lat: ((merc(lon, lat, z)[0] - fx0) * s, (merc(lon, lat, z)[1] - fy0) * s)
        podkl = f'<rect width="{W}" height="{H}" fill="#F7F5F0"/>'
    vaz = (0, 15.0 - OD_VAZBY + 3) if vpravo else (W - (15.0 - OD_VAZBY + 3), W)
    vnitrni = 6.0 if vpravo else W - 6.0          # popisky nejméně 15 mm od vazby (18 mm bílého okraje + 6 mm)
    dolni = H * 0.66                               # spodní třetina patří textu
    o = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" class="mapa-svg">', podkl]
    obs = []   # obsazené obdélníky (x0, y0, x1, y1)

    def volno(b):
        x0, y0, x1, y1 = b
        if y1 > dolni or y0 < 8 or x0 < 4 or x1 > W - 4:
            return False
        if vpravo and x0 < vnitrni or not vpravo and x1 > vnitrni:
            return False
        return not any(not (x1 < q[0] or x0 > q[2] or y1 < q[1] or y0 > q[3]) for q in obs)
    # řeky
    jm_reky = {}
    for rk in osm.get("reky", []):
        pts = [P_(lon, lat) for lon, lat in rk["body"]]
        if len(pts) < 2:
            continue
        o.append('<polyline points="' + " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
                 + '" fill="none" stroke="#8FB0C4" stroke-width=".45" stroke-linecap="round" stroke-linejoin="round"/>')
        if rk.get("jmeno"):
            delka = sum(math.hypot(pts[j + 1][0] - pts[j][0], pts[j + 1][1] - pts[j][1]) for j in range(len(pts) - 1))
            jm_reky.setdefault(rk["jmeno"], []).append((delka, pts))
    # sňatky mezi obcemi
    car = set()
    for n in kn.osoby:
        if n % 2 or kn.kanon(n + 1) not in kn.mnoz:
            continue
        a, b = misto_nar(kn.d["P"][n]), misto_nar(kn.d["P"][kn.kanon(n + 1)])
        if a in body and b in body and a != b:
            car.add(tuple(sorted((a, b))))
    for a, b in sorted(car):
        (x0, y0), (x1, y1) = P_(body[a]["lon"], body[a]["lat"]), P_(body[b]["lon"], body[b]["lat"])
        o.append(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="#8C6A2A" stroke-opacity=".45" '
                 f'stroke-width=".25"/>')
    # obce: velikost podle počtu pokolení, barva podle rodu
    poradi = sorted(body, key=lambda m: (-len(body[m]["gen"]), -body[m]["lide"]))
    hlavni = {d["obec"] for d in domovy_rodu(kn).values()} or {poradi[0]}
    rr = {m: min(1.0 + 0.34 * len(body[m]["gen"]), 2.7) for m in body}
    xy = {m: list(P_(body[m]["lon"], body[m]["lat"])) for m in body}
    for _ in range(40):   # kroužky blízkých obcí (Dolní a Horní Roveň) od sebe, posun nejvýš o pár desetin mm
        for a in body:
            for b in body:
                if a < b:
                    dx, dy = xy[b][0] - xy[a][0], xy[b][1] - xy[a][1]
                    dd, mez = math.hypot(dx, dy) or .01, rr[a] + rr[b] + .5
                    if dd < mez:
                        k_ = (mez - dd) / dd / 2
                        xy[a][0] -= dx * k_; xy[a][1] -= dy * k_; xy[b][0] += dx * k_; xy[b][1] += dy * k_
    for m in body:
        x, y = xy[m]
        obs.append((x - rr[m], y - rr[m], x + rr[m], y + rr[m]))
    for m in sorted(body, key=lambda m: rr[m]):
        x, y = xy[m]
        r = rr[m]
        vs = body[m]["rody"] or [None]
        for j, v in enumerate(vs):
            col = kn.barva_rodu.get(v, "#16233F")
            if len(vs) == 1:
                o.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{col}" stroke="#fff" stroke-width=".4"/>')
            else:
                a0, a1 = 2 * math.pi * j / len(vs), 2 * math.pi * (j + 1) / len(vs)
                o.append(f'<path d="M{x:.2f},{y:.2f} L{x + r * math.sin(a0):.2f},{y - r * math.cos(a0):.2f} A{r:.2f},{r:.2f} 0 '
                         f'{1 if a1 - a0 > math.pi else 0} 1 {x + r * math.sin(a1):.2f},{y - r * math.cos(a1):.2f} Z" '
                         f'fill="{col}" stroke="#fff" stroke-width=".3"/>')
        o.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r + .2:.2f}" fill="none" stroke="#fff" stroke-width=".35"/>')
    # popisky obcí: ručně podle kandidátů, kde to nejde, s odkazovou čarou
    pt8, pt95 = 8 * 0.3528, 9.5 * 0.3528
    for m in poradi:
        x, y = xy[m]
        r = rr[m]
        fs = pt95 if m in hlavni else pt8
        w, hh = len(m) * fs * (0.56 if m in hlavni else 0.52), fs * 0.78
        kand = [(r + 1.1, hh / 2 - .2), (-r - 1.1 - w, hh / 2 - .2), (-w / 2, -r - 1.2), (-w / 2, r + 1.2 + hh),
                (r + .9, -r - .2), (r + .9, r + hh), (-r - .9 - w, -r - .2), (-r - .9 - w, r + hh)]
        hotovo = False
        for dx, dy in kand:
            b = (x + dx, y + dy - hh, x + dx + w, y + dy + .4)
            if volno(b):
                hotovo = True
                break
        cara = ""
        if not hotovo:
            for d in (7, 10, 13, 16):
                for ang in (20, -20, 160, 200, 60, -60, 120, 240, 0, 180):
                    a = math.radians(ang)
                    ex, ey = x + d * math.cos(a), y - d * math.sin(a)
                    dx = 0.6 if math.cos(a) >= 0 else -w - 0.6
                    b = (ex + dx, ey + hh / 2 - hh, ex + dx + w, ey + hh / 2 + .4)
                    if volno(b):
                        cara = (f'<line x1="{x + (r + .3) * math.cos(a):.2f}" y1="{y - (r + .3) * math.sin(a):.2f}" '
                                f'x2="{ex:.2f}" y2="{ey:.2f}" stroke="#4A4F57" stroke-width=".18"/>')
                        dx, dy = ex + dx - x, ey + hh / 2 - y
                        hotovo = True
                        break
                if hotovo:
                    break
        if not hotovo:
            continue
        obs.append(b)
        o.append(cara + svg_text(f'x="{x + dx:.2f}" y="{y + dy:.2f}"', "m-obec" + (" hl" if m in hlavni else ""), E(m)))
    # řeky: jméno podél nejdelšího úseku
    kand_r = [(jm, d, pts) for jm, us in jm_reky.items() for d, pts in us]
    poradi_r = sorted(jm_reky, key=lambda jm: -sum(d for d, _ in jm_reky[jm]))[:8]
    for jm in poradi_r:
        fs = 7 * 0.3528
        w = len(jm) * fs * 0.5 * 1.1
        hotovo = False
        for _, _, pts in sorted((x for x in kand_r if x[0] == jm), key=lambda x: -x[1]):
            if hotovo:
                break
            stred = len(pts) // 2
            for j in sorted(range(2, len(pts) - 2), key=lambda j: abs(j - stred)):
                (xa, ya), (xb, yb) = pts[max(j - 2, 0)], pts[min(j + 2, len(pts) - 1)]
                ang = math.degrees(math.atan2(yb - ya, xb - xa))
                if ang > 90:
                    ang -= 180
                elif ang < -90:
                    ang += 180
                if abs(ang) > 60:
                    continue
                x, y = pts[j]
                b = (x - w / 2 - .5, y - fs * 1.6, x + w / 2 + .5, y + .2)
                if volno(b):
                    obs.append(b)
                    o.append(svg_text(f'transform="translate({x:.2f},{y - .7:.2f}) rotate({ang:.1f})"', "m-reka", E(jm), .25))
                    hotovo = True
                    break
    # okolní města pro orientaci
    for mst in sorted(osm.get("mesta", []), key=lambda q: q["druh"] != "city"):
        if mst["jmeno"] in body:
            continue
        x, y = P_(mst["lon"], mst["lat"])
        fs = (7.5 if mst["druh"] == "city" else 6.8) * 0.3528
        w = len(mst["jmeno"]) * fs * 0.5
        b = (x + 1.2, y - fs * .8, x + 1.4 + w, y + .5)
        if volno(b) and volno((x - .8, y - .8, x + .8, y + .8)):
            obs.append(b)
            o.append(f'<rect x="{x - .7:.2f}" y="{y - .7:.2f}" width="1.4" height="1.4" fill="none" stroke="#6E737A" stroke-width=".25"/>'
                     + svg_text(f'x="{x + 1.4:.2f}" y="{y + fs * .32:.2f}"', "m-mesto" + (" velke" if mst["druh"] == "city" else ""), E(mst["jmeno"]), .25))
    # měřítko
    lat_c = zmerc(fx0, fy0 + dolni / s, z)[1]
    mm_km = s / (40075.017 * math.cos(math.radians(lat_c)) / 2 ** z)
    delka = next((d for d in (50, 20, 10, 5, 2) if d * mm_km <= W * 0.3), 1)
    km10 = delka * mm_km
    mx = W - 12 - km10 if vpravo else 12
    o.append(f'<line x1="{mx:.2f}" y1="{dolni - 4:.2f}" x2="{mx + km10:.2f}" y2="{dolni - 4:.2f}" stroke="#3A3E44" stroke-width=".35"/>'
             f'<text x="{mx:.2f}" y="{dolni - 5.4:.2f}" class="m-mer">{delka} km</text></svg>')
    leg = "".join(f'<li><span class="bod" style="background:{kn.barva_rodu[k]}"></span>{E(nazev_rodu(kn, k))}</li>'
                  for k in rody(kn) if k in kn.barva_rodu)
    zdroj = t["mapa_zdroj"] if rel else t["mapa_zdroj_bez"]
    return (f'<section class="strana mapa-str {"vpravo" if vpravo else "vlevo"}">{kotva("k-mapa")}<div class="orez">'
            f'<div class="mapa-ram">{"".join(o)}<div class="mapa-mlha"></div></div>'
            f'<div class="mapa-txt"><div class="kick">{E(t["cast_k"][3])}</div><h2>{E(t["k_mapa"])}</h2>'
            f'<p class="mapa-veta">{E(typo(t["mapa_veta"]))}</p><ul class="mapa-leg">{leg}</ul>'
            f'<p class="mapa-klic">{E(typo(t["mapa_klic"]))}</p><p class="zdroj">{E(zdroj)}</p></div></div></section>')


def kapitola_doba(kn):
    t = kn.t
    osa = jload(os.path.join(ROOT, "data", "casova_osa.json"), {})
    ud = sorted((u for u in osa.get("udalosti", []) if u.get("d")), key=lambda u: str(u["d"]))
    kontext = jload(os.path.join(ROOT, "data", "kontext.json"), {})
    if not ud and not kontext.get("mista") and not kontext.get("povolani"):
        return ""
    out = [f'<section class="kapitola doba"{pata(kn, t["casti"][3])}>{otvirak(kn, "k-doba", t["cast_k"][3], osa.get("nadpis") or t["k_doba"], t["doba_lead"])}']
    if ud:
        rad = []
        for u in ud:
            rok = str(u["d"])[:4]
            typ = u.get("typ", "dejiny")
            cit = f'<p class="osa-cit">„{inline(u["citat"], kn)}“</p>' if u.get("citat") else ""
            zdr = f'<span class="zdroj">{E(u["zdroj"])}</span>' if u.get("zdroj") else ""
            rad.append(f'<div class="osa-u {E(typ)}"><div class="osa-rok">{E(rok)}</div><div class="osa-t">'
                       f'<div class="kick">{E(t["osa_typ"].get(typ, ""))}</div><h4>{inline(u.get("nadpis", ""), kn)}</h4>'
                       f'<p>{inline(jmena_v_textu(kn, u.get("text", "")), kn)}</p>{cit}{zdr}</div></div>')
        out.append(f'<div class="osa">{"".join(rad)}</div>')
    obce = set(body_mapy(kn))
    mista = [(m, x) for m, x in kontext.get("mista", {}).items() if m in obce and x.get("text")]
    rem_v_knize = {povolani(kn.d["P"][n]) for n in kn.osoby} - {None}
    rem = [(x.get("nazev", k), x) for k, x in kontext.get("povolani", {}).items()
           if x.get("text") and any(re.search(x.get("vzor", "^$"), r) for r in rem_v_knize)]
    if mista or rem:
        bl = []
        if mista:
            bl.append(f'<h3>{E(t["k_mista"])}</h3>' + "".join(
                f'<p class="kx"><b>{E(m)}.</b> {inline(x["text"], kn)}</p>' for m, x in mista))
        if rem:
            bl.append(f'<h3>{E(t["k_remesla"])}</h3>' + "".join(
                f'<p class="kx"><b>{E(n.capitalize())}.</b> {inline(x["text"], kn)}</p>' for n, x in rem))
        out.append(f'<div class="kontext"><div class="kick">{E(t["cast_k"][3])}</div><h2 class="h2-maly">{E(t["k_kontext"])}</h2>'
                   f'<div class="kx-sloupce">{"".join(bl)}</div></div>')
    out.append("</section>")
    return "\n".join(out)


# ── předkové: rodinné listy ──
def fakty(kn, n):
    p = kn.d["P"][n]
    fs = [kn.L.cisti(kn.L.preloz(f)) for f in p.get("f", [])]
    return "".join(f'<li>{inline(f, kn)}</li>' for f in fs if f)


def zaznamy_osoby(kn, n):
    return [r for r in kn.d["P"][n].get("r", []) if r in kn.d["Z"]]


def zaznam_fig(kn, r, maly=False):
    z = kn.d["Z"][r]
    src = os.path.join(ROOT, "vyrezy", r + ".jpg")
    img = ""
    if os.path.exists(src):
        boxes = kn.d["ZVYR"].get(r, {}).get("boxes") or []
        crop = None
        if boxes:   # ořez na zvýrazněný zápis (± 5 % výšky)
            y0 = max(0, min(b[1] for b in boxes) - 0.05)
            y1 = min(1, max(b[3] for b in boxes) + 0.05)
            if y1 - y0 < 0.95:
                crop = (0, y0, 1, y1)
        rel = priprav(kn, src, "z_" + r + ".jpg", crop=crop if MAGICK else None, sirka=1600)
        img = f'<img src="{rel}" alt="">'
    sv = kn.d["SVAZKY"].get(z.get("svazek"), {})
    pram = kn.L.drobne(" · ".join(x for x in (sv.get("archiv"), sv.get("svazek")) if x))
    druh = kn.t["druh"].get(z.get("druh"), kn.t["zaznam"])
    sn = f', {kn.t["snimek"]} {z["snimek"]}' if z.get("snimek") not in (None, "", 0) else ""
    return (f'<figure class="zaznam{" maly" if maly else ""}">{img}<figcaption><span class="z-druh">{E(druh)}'
            f'{sazba.NBSP}·{sazba.NBSP}{E(typo(str(z.get("datum", ""))))}</span> '
            f'{inline(kn.L.cisti(kn.L.preloz(z.get("shrnuti", ""))), kn)}'
            f'<span class="z-pramen">{E(pram)}{E(sn)}</span></figcaption></figure>')


def osoba_sloupec(kn, n, rodic, kompakt=False):
    """Jedna polovina rodinného listu. n = None → neznámý rodič."""
    t = kn.t
    if n is None:
        return f'<div class="rl-os rl-nezn"><div class="rl-jm">{E(t["nezn_o"] if rodic == "o" else t["nezn_m"])}</div></div>'
    p = kn.d["P"][n]
    s = stav(p)
    dv = f'<span class="rl-dv">{E(t["dvakrat"])}</span>' if n in kn.dvakrat else ""
    hl = (f'<div class="rl-hl">{kotva("o%d" % n)}<span class="rl-c">{kn.cislo(n)}</span>'
          f'<span class="zn {s}" title="{E(t["st"][s])}">{znacka(s)}</span>{dv}</div>'
          f'<div class="rl-jm">{E(p["n"])}</div>')
    if zije(p):
        return f'<div class="rl-os">{hl}<div class="rl-roky">{E(t["zije"])}</div></div>'
    roky = f'<div class="rl-roky">{E(typo(kn.roky(n)))}</div>' if kn.roky(n) else ""
    bio = kn.d["BIO"].get(n)
    bio = f'<p class="rl-bio">{inline(bio, kn)}</p>' if bio else ""
    if kompakt:
        fs = [kn.L.cisti(kn.L.preloz(f)) for f in p.get("f", [])]
        fk = f'<p class="rl-inline">{" · ".join(inline(f, kn) for f in fs if f)}</p>' if fs else ""
    else:
        fk = fakty(kn, n)
        fk = f'<ul class="rl-fakty">{fk}</ul>' if fk else ""
    side = ""
    if not kompakt:
        sd = [x for x in kn.d["SIDE"] if x.get("k") == n and not side_zije(x, kn.d["P"])]
        if sd:
            side = (f'<div class="rl-side"><span class="mini">{E(t["side"])}</span> '
                    + "; ".join(inline(kn.L.cisti(kn.L.preloz(x["n"])), kn) for x in sd[:5]) + "</div>")
    return f'<div class="rl-os">{hl}{roky}{bio}{fk}{side}</div>'


def rodinny_list(kn, dite, g, pouzite):
    t = kn.t
    o, m = kn.kanon(2 * dite), kn.kanon(2 * dite + 1)
    o = o if o in kn.mnoz else None
    m = m if m in kn.mnoz else None
    if o is None and m is None:
        return ""
    kompakt = g >= 4
    hlav = f'<div class="rl-dite">{t["rodice"].format(x=odkaz(kn, dite))}</div>' if dite != kn.ego else ""
    h = [f'<article class="rl{" rl-kompakt" if kompakt else ""}">{hlav}<div class="rl-par">',
         osoba_sloupec(kn, o, "o", kompakt), osoba_sloupec(kn, m, "m", kompakt), "</div>"]
    figs = []
    for n in (o, m):
        if n is None or zije(kn.d["P"][n]):
            continue
        nove = [r for r in zaznamy_osoby(kn, n) if r not in pouzite]
        for r in nove:
            pouzite[r] = n
        s_obr = [r for r in nove if os.path.exists(os.path.join(ROOT, "vyrezy", r + ".jpg"))]
        figs += s_obr[:1]
    if kompakt:
        figs = figs[:1]
    if figs:
        h.append('<div class="rl-zaznamy' + (" dva" if len(figs) > 1 else "") + '">'
                 + "".join(zaznam_fig(kn, r, maly=len(figs) > 1) for r in figs) + "</div>")
    h.append("</article>")
    return "\n".join(h)


def radek_predka(kn, n):
    p, t = kn.d["P"][n], kn.t
    s = stav(p)
    det = [typo(kn.roky(n))] if kn.roky(n) else []
    ob = obce_osoby(kn, n)
    if ob:
        det.append(ob[0])
    pv = povolani(p)
    if pv:
        det.append(pv)
    return (f'<div class="lr">{kotva("o%d" % n)}<span class="lr-c">{kn.cislo(n)}</span>'
            f'<span class="zn {s}">{znacka(s)}</span><span class="lr-jm">{E(p["n"])}</span>'
            f'<span class="lr-d">{E(" · ".join(det))}</span></div>')


def kapitola_predkove(kn, c):
    t = kn.t
    leg = "".join(f'<li><span class="zn {k}">{znacka(k)}</span> <b>{E(t["st"][k])}</b>: {E(t["legenda"][k])}</li>'
                  for k in ("doc", "prob", "plow", "fam"))
    cisla_t = t["uvod_cisla"].format(jmeno=E(kn.v.get("jmeno") or t["vztah"]["o"]))
    out = [f'<section class="kapitola predkove"{pata(kn, t["k_predkove"])}>{otvirak(kn, "k-predkove", "", t["k_predkove"], t["predkove_lead"])}'
           f'<div class="rl-uvod"><p>{inline(t["uvod_jistota"], kn)}</p><ul class="legenda zn-leg">{leg}</ul>'
           f'<p class="symboly">{E(t["symboly"])}</p><p>{cisla_t}</p></div>']
    kap, pouzite = [], {r: None for r in getattr(kn, "pouzite_z", ())}
    maxg = max(kn.rel_gen(n) for n in kn.osoby)
    for g in range(1, maxg + 1):
        lide = [n for n in kn.osoby if kn.rel_gen(n) == g]
        if not lide:
            continue
        nz = t["gen"].get(g, t["gen_n"].format(g=g))
        k = f"g{g}"
        kap.append((k, nz))
        roky = [rok_nar(kn.d["P"][n]) for n in lide if rok_nar(kn.d["P"][n])]
        pod = (f'<p class="gen-pod">{E(t["gen_pod"].format(n=len(lide), slovo=sklon(len(lide), PREDCI[kn.L.j]), a=min(roky), b=max(roky)).replace(f"{min(roky)}–{min(roky)}", str(min(roky))))}</p>'
               if roky and g >= 3 else "")
        if g >= 5:   # nejvzdálenější pokolení: jeden řádek na předka, bez nového listu pro každé pokolení
            out.append(f'<div class="pokoleni radky">{kotva(k)}'
                       f'<h3 class="gen mensi">{E(nz)}</h3>{pod}<div class="lr-sloupce">'
                       + "".join(radek_predka(kn, n) for n in sorted(lide, key=kn.cislo)) + "</div></div>")
            continue
        out.append(f'<div class="pokoleni">{kotva(k)}<h3 class="gen">{E(nz)}</h3>{pod}')
        deti = sorted({n // 2 for n in lide} | ({kn.ego} if g == 1 else set()))
        deti = [d_ for d_ in deti if d_ == kn.ego or d_ in kn.mnoz or kn.kanon(d_) in kn.mnoz]
        listy = [x for x in (rodinny_list(kn, d_, g, pouzite) for d_ in deti) if x]
        out.append(f'<div class="listy{" kompakt" if g >= 4 else ""}">' + "\n".join(listy) + "</div></div>")
    out.append("</section>")
    return "\n".join(out), kap


PREDCI = {"cs": ("předek", "předci", "předků"), "sk": ("predok", "predkovia", "predkov")}
MESICE_UDALOSTI = {1914: 8, 1918: 10, 1929: 10, 1939: 3, 1944: 8, 1945: 5, 1948: 2, 1968: 8, 1989: 11}


def vek_pri(p, rok):
    """(věk, přesně) při události z UDALOSTI, nebo None. Bez celého data narození je věk jen „asi“."""
    nar = rok_nar(p)
    if not nar:
        return None
    m = next((m for f in p.get("f", []) if (m := re.match(rf"\*\s*\d{{1,2}}\.\s*(\d{{1,2}})\.\s*{nar}\b", f))), None)
    mesic = MESICE_UDALOSTI.get(rok)
    if not m or not mesic or int(m[1]) == mesic:
        return rok - nar, False
    return rok - nar - (int(m[1]) > mesic), True


# ── závěr: teď je řada na tobě ──
def otazky_rodina(kn):
    """Otázky pro rodinu podle předků čtenáře, seřazené podle roku. Každá je (rok, text)."""
    t, P = kn.t, kn.d["P"]
    cs = kn.L.j == "cs"
    q = []
    blizci = [n for n in kn.osoby if 1 <= kn.rel_gen(n) <= 3 and stav(P[n]) != "unk"]
    # 1) velké události v životě blízkých předků (nejvýš 5, jedna na událost, každý předek nejvýš dvakrát)
    pouzity = set()
    for rok, kdy, co, otazka in UDALOSTI[kn.L.j]:
        kand = []
        for n in blizci:
            p = P[n]
            nar = rok_nar(p)
            if not nar or nar < 1855 or n in pouzity:
                continue
            umr = rok_umr(p)
            vek, presne = vek_pri(p, rok)
            # v roce úmrtí se neví, jestli se události dožil; bez známého úmrtí jen do 50 let
            if vek < 8 or vek > (85 if umr or zije(p) else 50) or (umr and umr <= rok):
                continue
            kand.append((kn.rel_gen(n), 0 if 14 <= vek <= 45 else 1, abs(vek - 25), n, vek, presne))
        if not kand:
            continue
        *_, n, vek, presne = min(kand)
        pouzity.add(n)
        muz = n % 2 == 0
        jm = P[n]["n"]
        rs = sklon(vek, t["roky_slova"])
        vek = vek if presne else f"asi {vek}"
        if cs:
            veta = f"{kdy} {co}. {kn.vztah(n).capitalize()} {jm} tehdy {'měl' if muz else 'měla'} {vek} {rs}."
            dodatek = f" Zeptej se {'ho' if muz else 'jí'}." if zije(P[n]) else ""
        else:
            veta = f"{kdy} {co}. {kn.vztah(n).capitalize()} {jm} mal{'' if muz else 'a'} vtedy {vek} {rs}."
            dodatek = f" Opýtaj sa {'ho' if muz else 'jej'}." if zije(P[n]) else ""
        q.append((rok, veta + " " + rodove(otazka, muz) + dodatek))
        if len(q) >= 5:
            break
    # 2) svatby rodičů a prarodičů
    for dite in sorted({n // 2 for n in kn.osoby if 1 <= kn.rel_gen(n) <= 2}):
        o, m = kn.kanon(2 * dite), kn.kanon(2 * dite + 1)
        if o not in kn.mnoz or m not in kn.mnoz or zije(P[o]) or zije(P[m]):
            continue
        sv = next((f for f in P[o].get("f", []) if f.startswith("×")), None)
        if not sv:
            continue
        kdy_kde = re.sub(r"^×\s*", "", sv).split(",")[0].strip()
        rok = (re.findall(r"(1[5-9]\d\d|20\d\d)", kdy_kde) or [None])[0]
        jo, jm = P[o]["n"], P[m]["n"]
        if cs:
            txt = f"{jo} a {jm} se vzali ({kdy_kde}). Jak se seznámili a jak vypadala jejich svatba?"
        else:
            txt = f"{jo} a {jm} sa zobrali ({kdy_kde}). Ako sa spoznali a ako vyzerala ich svadba?"
        q.append((int(rok) if rok else 9990, txt))
        if sum(1 for x in q if "svatb" in x[1] or "svadb" in x[1]) >= 2:
            break
    # 3) stěhování v posledních pokoleních (nejvýš 2)
    st = 0
    for n in sorted(x for x in kn.osoby if 1 <= kn.rel_gen(x) <= 4 and x % 2 == 0):
        dite = n // 2
        if dite not in kn.mnoz or zije(P[n]) or zije(P[dite]):
            continue
        a, b = misto_nar(P[n]), misto_nar(P[dite])
        if a and b and a != b and rok_nar(P[dite]):
            muz_d = dite % 2 == 0
            if cs:
                txt = (f"{P[n]['n']} se narodil v obci {a}, {'jeho syn' if muz_d else 'jeho dcera'} "
                       f"{P[dite]['n'].split()[0]} už v obci {b}. Víte, proč se rodina stěhovala?")
            else:
                txt = (f"{P[n]['n']} sa narodil v obci {a}, {'jeho syn' if muz_d else 'jeho dcéra'} "
                       f"{P[dite]['n'].split()[0]} už v obci {b}. Viete, prečo sa rodina sťahovala?")
            q.append((rok_nar(P[dite]), txt))
            st += 1
            if st >= 2:
                break
    q.sort(key=lambda x: x[0])
    # 4) jména a řemesla (bez roku, na konec)
    jmena = {}
    for n in kn.osoby:
        if stav(P[n]) == "unk":
            continue
        j = P[n]["n"].split()[0].strip("?")
        jmena[j] = jmena.get(j, 0) + 1
    if jmena:
        j, c = max(jmena.items(), key=lambda x: (x[1], x[0]))
        if c >= 3:
            q.append((9998, f"Jméno {j} {'nesou' if c < 5 else 'nese'} v rodokmenu {c} {sklon(c, PREDCI['cs'])}. Víte, po kom dostali jména rodiče, prarodiče a ty?"
                      if cs else f"Meno {j} {'nesú' if c < 5 else 'nesie'} v rodokmeni {c} {sklon(c, PREDCI['sk'])}. Viete, po kom dostali mená rodičia, starí rodičia a ty?"))
    rem = {}
    for n in kn.osoby:
        x = None if zije(P[n]) else povolani(P[n])
        if x:
            rem[x] = rem.get(x, 0) + 1
    if rem:
        x, c = max(rem.items(), key=lambda y: (y[1], y[0]))
        if c >= 3:
            q.append((9999, f"Řemeslo „{x}“ {'mají' if c < 5 else 'má'} v rodokmenu {c} {sklon(c, PREDCI['cs'])}. Zůstalo v rodině něco po jejich práci: nářadí, "
                            f"zvyk, přezdívka nebo dům?" if cs else
                            f"Remeslo „{x}“ {'majú' if c < 5 else 'má'} v rodokmeni {c} {sklon(c, PREDCI['sk'])}. Zostalo v rodine niečo po ich práci: náradie, "
                            f"zvyk, prezývka alebo dom?"))
    return [txt for _, txt in q][:9]


HLOUBKA = {
 "cs": ["Která vlastnost nebo zvyk se podle tebe v rodině předává z generace na generaci?",
        "Kdybys {mohl|mohla} jednomu z předků v této knize položit jedinou otázku, komu a jakou?",
        "Které místo z této knihy {bys chtěl|bys chtěla} jednou navštívit a proč?",
        "Je v rodině věc, fotka nebo recept, který přežil několik generací? Čí byl?",
        "Co {bys chtěl|bys chtěla}, aby o tobě jednou věděli tvoji pravnuci?"],
 "sk": ["Ktorá vlastnosť alebo zvyk sa podľa teba v rodine odovzdáva z generácie na generáciu?",
        "Keby si {mohol|mohla} jednému z predkov v tejto knihe položiť jedinú otázku, komu a akú?",
        "Ktoré miesto z tejto knihy by si raz {chcel|chcela} navštíviť a prečo?",
        "Je v rodine vec, fotka alebo recept, ktorý prežil niekoľko generácií? Čí bol?",
        "Čo by si {chcel|chcela}, aby o tebe raz vedeli tvoji pravnuci?"],
}


def pribeh_otazky(kn):
    P, cs = kn.d["P"], kn.L.j == "cs"
    rem = {}
    for n in kn.osoby:
        x = None if zije(P[n]) else povolani(P[n])
        if x:
            rem[x] = rem.get(x, 0) + 1
    top_r = [x for x, _ in sorted(rem.items(), key=lambda y: -y[1])[:3]]
    obce = {}
    for n in kn.osoby:
        for m in obce_osoby(kn, n):
            obce[m] = obce.get(m, 0) + 1
    top_o = [m for m, _ in sorted(obce.items(), key=lambda y: -y[1])[:3]]
    a = " a " if cs else " a "
    spoj = lambda xs: (", ".join(xs[:-1]) + a + xs[-1]) if len(xs) > 1 else (xs[0] if xs else "")
    if cs:
        return [
            ("Kde jsem se {narodil|narodila}", "Kdy a kde ses {narodil|narodila}? Co ti o tom dni vyprávěli?"),
            ("Dětství", "Jak vypadal dům nebo byt, kde jsi {vyrůstal|vyrůstala}? Kdo v něm žil a co jste spolu dělali?"),
            ("Škola a kamarádi", "Na kterou školu a na koho ze třídy dodnes vzpomínáš?"),
            ("Práce", (f"Nejčastější řemesla tvých předků: {', '.join(top_r)}. " if top_r else "")
             + "Čím {jsi chtěl|jsi chtěla} být jako dítě a čím ses {stal|stala}?"),
            ("Láska a rodina", "Jak ses {seznámil|seznámila} s tím, koho máš rád? Kdo k tvé rodině patří?"),
            ("Domovy", (f"Předkové žili hlavně v obcích {spoj(top_o)}. " if top_o else "")
             + "Kde všude jsi {žil|žila} ty a které místo je pro tebe domov?"),
            ("Těžké chvíle", "Co bylo v tvém životě nejtěžší a co ti pomohlo?"),
            ("Co chci předat dál", "Co {bys chtěl|bys chtěla} předat dětem a vnoučatům: radu, zvyk, příběh?"),
        ]
    return [
        ("Kde som sa {narodil|narodila}", "Kedy a kde si sa {narodil|narodila}? Čo ti o tom dni rozprávali?"),
        ("Detstvo", "Ako vyzeral dom alebo byt, kde si {vyrastal|vyrastala}? Kto v ňom žil a čo ste spolu robili?"),
        ("Škola a kamaráti", "Na ktorú školu a na koho z triedy dodnes spomínaš?"),
        ("Práca", (f"Najčastejšie remeslá tvojich predkov: {', '.join(top_r)}. " if top_r else "")
         + "Čím si {chcel|chcela} byť ako dieťa a čím si sa {stal|stala}?"),
        ("Láska a rodina", "Ako si sa {zoznámil|zoznámila} s tým, koho máš rád? Kto patrí k tvojej rodine?"),
        ("Domovy", (f"Predkovia žili hlavne v obciach {spoj(top_o)}. " if top_o else "")
         + "Kde všade si {žil|žila} ty a ktoré miesto je pre teba domov?"),
        ("Ťažké chvíle", "Čo bolo v tvojom živote najťažšie a čo ti pomohlo?"),
        ("Čo chcem odovzdať ďalej", "Čo by si {chcel|chcela} odovzdať deťom a vnúčatám: radu, zvyk, príbeh?"),
    ]


def nevime(kn):
    """Krátce: nejvýš tři otevřené otázky z ISSUES a jedna věta o mezerách v pokolení. Žádný dlouhý seznam."""
    t = kn.t
    pol = []
    otevrene = [x for x in kn.d["ISSUES"] if isinstance(x, (list, tuple)) and x and
                len(x) >= 2 and re.match(r"\s*(Otevřen|Otvoren)", str(x[1]))]
    for x in otevrene[:3]:
        pol.append(kn.L.cisti(kn.L.preloz(str(x[0]))))
    g = 4
    znami = sum(1 for n in kn.osoby if kn.rel_gen(n) == g and stav(kn.d["P"][n]) != "unk")
    veta = t["nevime_gen" if znami else "nevime_gen0"].format(k=1 << g, g=g, z=znami) if znami < (1 << g) else ""
    return pol, veta


def linky(n, trida=""):
    return f'<div class="linky {trida}">' + '<div class="lin"></div>' * n + "</div>"


def kapitola_konec(kn, c):
    t = kn.t
    out = [f'<section class="kapitola konec"{pata(kn, t["casti"][4])}><span class="kotva" style="right:0;top:0">QQk-konecQQ</span>']
    kap = []
    pol, veta = nevime(kn)
    if pol or veta:
        kap.append(("x-nevime", t["k_nevime"]))
        out.append(f'<div class="konec-blok">{kotva("x-nevime")}<h3>{E(t["k_nevime"])}</h3>'
                   f'<p class="konec-lead">{E(t["nevime_lead"])}</p>')
        if veta:
            out.append(f'<p class="konec-veta">{inline(veta, kn)}</p>')
        for x in pol:
            out.append(f'<div class="otazka"><p class="ot-t">{inline(x, kn)}</p>{linky(5 if len(pol) > 2 else 6)}</div>')
        out.append("</div>")
    oq = otazky_rodina(kn)
    if oq:
        kap.append(("x-otazky", t["k_otazky"]))
        out.append(f'<div class="konec-blok{" nova-strana" if pol or not veta else " navazuje"}">{kotva("x-otazky")}<h3>{E(t["k_otazky"])}</h3>'
                   f'<p class="konec-lead">{E(t["otazky_lead"])}</p>')
        for i, x in enumerate(oq, 1):
            out.append(f'<div class="otazka cislovana"><span class="ot-c">{i}</span><p class="ot-t">{inline(x, kn)}</p>'
                       f'{linky(3)}</div>')
        out.append("</div>")
    kap.append(("x-hloubka", t["k_hloubka"]))
    out.append(f'<div class="konec-blok nova-strana">{kotva("x-hloubka")}<h3>{E(t["k_hloubka"])}</h3>'
               f'<p class="konec-lead">{E(t["hloubka_lead"])}</p>')
    for x in HLOUBKA[kn.L.j]:
        out.append(f'<div class="otazka"><p class="ot-t">{inline(ty(x, kn), kn)}</p>{linky(3)}</div>')
    out.append("</div>")
    kap.append(("x-pribeh", t["k_pribeh"]))
    out.append(f'<div class="konec-blok nova-strana predel">{kotva("x-pribeh")}<div class="predel-linka"></div>'
               f'<h3 class="velky">{E(t["k_pribeh"])}</h3><p class="predel-lead">{E(t["pribeh_lead"])}</p>'
               f'{linky(1, "predel-jmeno")}<div class="mini">{E(t["predel_podpis"])}</div></div>')
    for i, (nadpis, otazka) in enumerate(pribeh_otazky(kn)):
        out.append(f'<div class="psani{" nova-strana" if i % 2 == 0 else ""}"><div class="ps-h">{E(ty(nadpis, kn))}</div>'
                   f'<p class="ps-q">{inline(ty(otazka, kn), kn)}</p>{linky(11)}</div>')
    kap.append(("x-fotky", t["k_fotky"]))
    ramy = "".join(f'<div class="ram-b"><div class="ram"><span>{E(t["fotka"])}</span></div>{linky(1, "ram-pop")}</div>'
                   for _ in range(4))
    out.append(f'<div class="konec-blok nova-strana">{kotva("x-fotky")}<h3>{E(t["k_fotky"])}</h3>'
               f'<p class="konec-lead">{E(t["fotky_lead"])}</p><div class="ramy">{ramy}</div></div>')
    kap.append(("x-potomci", t["k_potomci"]))
    ja, deti, vnoucata = t["potomci"]
    box = lambda c, popis: f'<div class="pt {c}"><span class="pt-l">{E(popis)}</span></div>'
    strom = (f'<div class="potomci"><div class="pt-rada">{box("pt-ja", ja)}</div>'
             f'<div class="pt-rada">{"".join(box("pt-d", deti) for _ in range(3))}</div>'
             f'<div class="pt-rada">{"".join(box("pt-v", vnoucata) for _ in range(6))}</div></div>')
    out.append(f'<div class="konec-blok nova-strana">{kotva("x-potomci")}<h3>{E(t["k_potomci"])}</h3>'
               f'<p class="konec-lead">{E(t["potomci_lead"])}</p>{strom}{linky(8)}</div>')
    out.append("</section>")
    return "\n".join(out), kap


# ── přílohy ──
def kapitola_prilohy(kn):
    P, t, K = kn.d["P"], kn.t, kn.d["KONF"]
    def klic(n):
        cast = bez_otazniku(P[n]["n"]).split()
        return (sazba_klic(cast[-1] if cast else ""), sazba_klic(" ".join(cast[:-1])), kn.cislo(n))
    polozky, pis = [], None
    for n in sorted(kn.osoby, key=klic):
        if stav(P[n]) == "unk":
            continue
        cast = bez_otazniku(P[n]["n"]).split()
        prij, jm = (cast[-1], " ".join(cast[:-1])) if len(cast) > 1 else (P[n]["n"], "")
        p1 = pismeno_abecedy(prij)
        if p1 != pis:
            polozky.append(f'<div class="rj-pismeno">{E(p1)}</div>')
            pis = p1
        roky = typo(kn.roky(n))
        polozky.append(f'<div class="rj"><span class="rj-jm"><b>{E(prij)}</b> {E(jm)}</span>'
                       f'<span class="rj-r">{E(roky)}</span><span class="toc-bod"></span>'
                       f'<span class="cs" data-o="o{n}">{kn.strany.get("o%d" % n, "000")}</span></div>')
    seznam = (f'<div class="priloha">{kotva("k-seznam")}<h3>{E(t["p_rejstrik"])}</h3>'
              f'<div class="rejstrik">{"".join(polozky)}</div></div>')
    sv = {}
    for n in kn.osoby:
        if zije(P[n]):
            continue
        for r in zaznamy_osoby(kn, n):
            k = kn.d["Z"][r].get("svazek")
            sv[k] = sv.get(k, 0) + 1
    po_arch = {}
    for k, c in sorted(sv.items(), key=lambda x: -x[1]):
        s = kn.d["SVAZKY"].get(k, {})
        po_arch.setdefault(kn.L.drobne(s.get("archiv") or str(k)), []).append((kn.L.drobne(s.get("svazek") or str(k)), c))
    pr = []
    for a, svazky in po_arch.items():
        pr.append(f'<li class="pr-arch">{E(a)}<ul>' + "".join(
            f'<li>{E(x)}<span class="li-r"> · {c} {sklon(c, t["pocet_z"])}</span></li>' for x, c in svazky) + "</ul></li>")
    pramene = (f'<div class="priloha{" navazuje" if len(polozky) < 60 else ""}">{kotva("k-pramene")}<h3>{E(t["p_pramene"])}</h3>'
               f'<p>{E(K.get("pramene_text") or t["pramene_text"])}</p><ul class="pramene po-arch">{"".join(pr)}</ul></div>')
    obr = "".join(f'<li><b>[{t["obr"]}{sazba.NBSP}{i}]</b> {inline(kn.L.preloz(p), kn)}</li>'
                  for i, (m, p) in enumerate(kn.obrazky, 1))
    zdroje = (f'<div class="priloha navazuje">{kotva("k-obrazky")}<h4>{E(t["p_obrazky"])}</h4><ul class="pramene">{obr}'
              f'<li>{E(K.get("obrazky_text") or t["obrazky_text"])}</li>'
              + (f'<li>{E(t["mapy_text"])}</li>' if os.path.isdir(PODKLADY) else "") + '</ul></div>')
    return (f'<section class="kapitola prilohy"{pata(kn, t["k_prilohy"])}>{otvirak(kn, "k-prilohy", "", t["k_prilohy"])}{seznam}{pramene}{zdroje}</section>',
            [("k-seznam", t["p_rejstrik"]), ("k-pramene", t["p_pramene"])])


def zadni(kn):
    """Zadní strana: tmavá jako obálka, malý zlatý vějíř a jedna věta."""
    return (f'<section class="strana zadni"><div class="za-in"><div class="za-vejir">{vejir_kresba(kn)}</div>'
            f'<div class="za-linka"></div><p>{E(kn.v.get("zadni") or kn.t["zadna"])}</p></div></section>')


def poznamky(kn):
    return f'<section class="kapitola poznamky"><h3>{E(kn.t["k_poznamky"])}</h3>{linky(25)}</section>'


PISMA_REZY = [("KText", "Newsreader-Light.ttf", 300, "normal"), ("KText", "Newsreader-Regular.ttf", 400, "normal"),
              ("KText", "Newsreader-Medium.ttf", 500, "normal"), ("KText", "Newsreader-SemiBold.ttf", 600, "normal"),
              ("KText", "Newsreader-LightItalic.ttf", 300, "italic"), ("KText", "Newsreader-Italic.ttf", 400, "italic"),
              ("KSans", "HankenGrotesk-Regular.ttf", 400, "normal"), ("KSans", "HankenGrotesk-Medium.ttf", 500, "normal"),
              ("KSans", "HankenGrotesk-SemiBold.ttf", 600, "normal")]


def css_pisma(adr_html):
    """@font-face ze statických řezů v kniha/pisma/ (SIL OFL 1.1). Statické řezy, protože variabilní písma Chrome
    vloží do PDF jako Type3 (tiskárny je nemají rády). Starý projekt jen s *-VF.ttf dostane variabilní písma."""
    def url(f):
        return os.path.relpath(os.path.join(PISMA, f), adr_html).replace(os.sep, "/")
    out = [f'@font-face {{ font-family: {r}; src: url("{url(f)}") format("truetype"); font-weight: {w}; font-style: {st}; }}'
           for r, f, w, st in PISMA_REZY if os.path.exists(os.path.join(PISMA, f))]
    if not out:
        for rod, soubor, styl in (("KText", "Newsreader-VF.ttf", "normal"), ("KText", "Newsreader-Italic-VF.ttf", "italic"),
                                  ("KSans", "HankenGrotesk-VF.ttf", "normal")):
            if os.path.exists(os.path.join(PISMA, soubor)):
                out.append(f'@font-face {{ font-family: {rod}; src: url("{url(soubor)}") format("truetype"); '
                           f'font-weight: 200 800; font-style: {styl}; }}')
    return "\n".join(out)


CSS = r"""/* Rodinná kniha (tools/kniha.py): A4, kroužková vazba po delší straně. Zrcadlové okraje 25 vnitřní / 20 vnější /
   22 nahoře / 30 dole mm, text 11/15,5 pt na 115 mm, škála 8 / 9 / 11 / 13 / 30 / 40 / 64 pt. Písma Newsreader a
   Hanken Grotesk (SIL OFL 1.1, kniha/pisma/). Celostránkové strany (předěly, otvíráky rodů, mapa) mají okraj 0;
   do 15 mm od vazby na nich nic důležitého není. */
@page { size: 210mm 297mm; margin: 22mm 20mm 30mm 25mm;
  @bottom-right { content: none; font: 400 8pt KSans, "Segoe UI", Arial, sans-serif; color: #5E6369; white-space: nowrap; }
  @bottom-left { content: none; font: 400 8pt KSans, "Segoe UI", Arial, sans-serif; color: #5E6369; white-space: nowrap; }
  @bottom-right-corner { content: counter(page); text-align: left; padding-left: 3mm;
    font: 600 9pt KSans, "Segoe UI", Arial, sans-serif; color: #16233F; } }
@page :left { margin: 22mm 25mm 30mm 20mm; @bottom-right-corner { content: none; }
  @bottom-left-corner { content: counter(page); text-align: right; padding-right: 3mm;
    font: 600 9pt KSans, "Segoe UI", Arial, sans-serif; color: #16233F; } }
@page hola { @bottom-left-corner { content: none; } @bottom-right-corner { content: none; } }
@page plna { margin: 0; @bottom-left-corner { content: none; } @bottom-right-corner { content: none; } }

:root { --ink: #17191C; --acc: #16233F; --zlato: #B0893C; --zlato-t: #8C6A2A; --krev: #6E2B2B; --mut: #5E6369;
  --zdroj: #6E737A; --hair: #D5D9DE; --tint: #F1F3F6; --lh: 15.5pt; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font: 400 11pt/var(--lh) KText, "Iowan Old Style", Georgia, "Times New Roman", serif; color: var(--ink);
  text-align: left; hyphens: auto; -webkit-hyphens: auto; hyphenate-limit-chars: 7 3 4; orphans: 2; widows: 2;
  font-kerning: normal; font-variant-numeric: oldstyle-nums proportional-nums; font-optical-sizing: auto; }
h1, h2, h3, h4 { font-weight: 400; hyphens: none; break-after: avoid; margin: 0; }
p { margin: 0; text-indent: 1.1em; }
p.prvni, h2 + p, h3 + p, h4 + p, blockquote + p, aside + p, figure + p, .ot-lead + p, ul + p, .lede + p, .linie-pr + p,
.kick + p { text-indent: 0; }
strong { font-weight: 600; } em { font-style: italic; }
ul { margin: 2mm 0 3mm; padding-left: 4.5mm; } li { margin-bottom: .8mm; }
.kotva { position: absolute; font-size: 1px; line-height: 1px; color: #fff; white-space: nowrap; }
.kapitola, .strana { break-before: page; position: relative; }
.prazdna { page: hola; height: 1mm; }
.nova-strana { break-before: page; }
/* háček velkého písmene nad řádkem by bez odsazení zůstal na konci předchozí strany */
.nova-strana, .pokoleni, .priloha, .poznamky { padding-top: 1.5mm; }
.ot-lead, .pc-lead, .uvod-t p, .lede, .otv-ctx, .predel-lead, .konec-lead, .rl-jm, .rl-fakty, .rl-inline { hyphens: manual; }
.mira p, .mira h3, .mira h4, .rj-pismeno { position: relative; top: 1.5pt; }
.kick, .mini { font: 600 7.5pt/1.6 KSans, "Segoe UI", Arial, sans-serif; letter-spacing: .16em; text-transform: uppercase;
  color: var(--zlato-t); }
.mini { color: var(--mut); }
.zdroj { display: block; text-indent: 0; font: 400 8pt/1.4 KSans, sans-serif; color: var(--zdroj); }
figure { margin: 5mm 0 6mm; break-inside: avoid; position: relative; }
figure img { display: block; max-width: 100%; margin: 0; }
figcaption { font: 400 8.5pt/1.4 KSans, "Segoe UI", Arial, sans-serif; color: var(--zdroj); margin-top: 1.8mm; hyphens: manual; }
.pop-co { display: block; font: 400 8.5pt/1.4 KSans, sans-serif; color: var(--zdroj); }
.pop-proc { display: block; font: italic 400 9pt/1.35 KText, serif; color: #3A3E44; margin-top: .6mm; }
.obr-c { color: #6E737A; }
blockquote { margin: 4mm 0; padding-left: 5mm; border-left: .8pt solid var(--zlato); font-style: italic; }
blockquote p { text-indent: 0; }
.box { background: var(--tint); padding: 3.5mm 4.5mm; margin: 4mm 0; break-inside: avoid; font-size: 10pt; line-height: 14pt; }
.box p { text-indent: 0; }
.box-stitek { font: 600 7.5pt/1 KSans, sans-serif; letter-spacing: .16em; text-transform: uppercase; color: var(--acc); margin-bottom: 2mm; }
.sref { color: var(--mut); font-size: .86em; white-space: nowrap; }
.mira { width: 115mm; margin: 0 auto; }
.mira > .siroky, .mira .siroky { margin-left: -25mm; margin-right: -25mm; width: 165mm; max-width: none; }
.orez { position: absolute; inset: 0; overflow: hidden; }
/* o desetinu nižší než papír: zaokrouhlení by jinak pustilo proužek pozadí na další stranu */
.obalka, .predsadka, .predel-c, .otv, .mapa-str, .zadni { height: 296.9mm !important; }

/* stav předka */
.stitek { display: inline-block; font: 600 6.2pt/1 KSans, "Segoe UI", Arial, sans-serif; letter-spacing: .12em;
  text-transform: uppercase; padding: 1.1mm 1.6mm .9mm; border-radius: .6mm; vertical-align: .3mm; white-space: nowrap; }
.stitek.doc { background: #DDE3EC; color: var(--acc); } .stitek.prob { background: #F2EAD8; color: #7A5C22; }
.stitek.plow { background: #EFEFEF; color: #6B6B6B; } .stitek.fam { background: #EEE1E1; color: var(--krev); }
.stitek.unk, .stitek.mh { background: #EFEFEF; color: #6B6B6B; }
.zn { display: inline-block; width: 3.6mm; text-align: center; font: 600 7.5pt/1 KSans, sans-serif; }
.zn.doc { color: var(--acc); } .zn.prob { color: var(--zlato-t); } .zn.plow, .zn.unk, .zn.mh { color: #767676; } .zn.fam { color: var(--krev); }

/* obálka */
.obalka { page: plna; width: 210mm; height: 297mm; background: var(--acc); color: #fff; position: relative; overflow: hidden; }
.ob-rody { position: absolute; left: 24mm; right: 24mm; top: 24mm; font: 500 7.5pt/1.7 KSans, sans-serif;
  letter-spacing: .22em; text-transform: uppercase; color: #C9D1DE; }
.ob-foto { position: absolute; left: 24mm; right: 24mm; top: 42mm; height: 120mm; }
.ob-foto img { width: 100%; height: 100%; object-fit: cover; }
.ob-kresba { position: absolute; left: 14mm; right: 14mm; top: 58mm; }
.ob-kresba svg { width: 100%; }
.ob-titul { position: absolute; left: 24mm; right: 24mm; bottom: 60mm; }
.ob-titul h1 { font: 300 48pt/1.02 KText, serif; letter-spacing: -.01em; color: #fff; }
.ob-pod { text-indent: 0; margin-top: 5mm; font: italic 300 15pt/1.3 KText, serif; color: #D9DFE8; }
.ob-pata { position: absolute; left: 24mm; right: 24mm; bottom: 22mm; padding-top: 4mm; border-top: .4pt solid var(--zlato);
  font: 500 7.5pt/1 KSans, sans-serif; letter-spacing: .22em; text-transform: uppercase; color: #E7D5AE; }

/* předsádka, titul, tiráž, obsah */
.predsadka { page: plna; width: 210mm; height: 297mm; background: #F6F2EA; }
.ps-vejir { position: absolute; left: -105mm; bottom: -6mm; width: 420mm; opacity: .55; }
.ps-vejir svg { display: block; width: 100%; }
.titulni { page: hola; padding-top: 70mm; height: 240mm; }
.ti-znak { position: absolute; left: -8.8mm; bottom: 0; width: 60mm; }
.ti-znak svg { display: block; width: 100%; }
.ti-linka, .za-linka { width: 22mm; border-top: .8pt solid var(--zlato); margin-bottom: 10mm; }
.titulni h1 { font: 300 40pt/1.05 KText, serif; color: var(--acc); }
.ti-pod { text-indent: 0; margin-top: 5mm; font: italic 300 15pt/1.35 KText, serif; color: var(--mut); }
.ti-autor { text-indent: 0; margin-top: 16mm; font: 500 7.5pt/1 KSans, sans-serif; letter-spacing: .18em; text-transform: uppercase; }
.tiraz { page: hola; height: 240mm; }
.ti-venovani { text-indent: 0; padding-top: 40mm; font: italic 300 15pt/1.45 KText, serif; color: var(--ink); max-width: 105mm; }
.ti-tiraz { position: absolute; left: 0; bottom: 0; text-indent: 0; font: 400 7.5pt/1.5 KSans, sans-serif; color: var(--zdroj); max-width: 105mm; }
.obsah { page: hola; padding-top: 14mm; }
.obsah-h { font: 300 40pt/1 KText, serif; color: var(--acc); margin-bottom: 12mm; }
.toc { list-style: none; padding: 0; margin: 0; max-width: 140mm; }
.toc li { display: flex; align-items: baseline; margin: 0; }
.toc li.uc { font: 400 13pt/1.3 KText, serif; color: var(--acc); margin-top: 6mm; }
.toc li.uc .toc-c { font: 400 13pt/1 KText, serif; color: var(--zlato-t); font-variant-numeric: lining-nums; }
.toc li.u2 { font: 400 10.5pt/1.55 KText, serif; color: #3A3E44; }
.toc li.u1 { font: 400 11pt/1.4 KText, serif; color: var(--ink); margin-top: 2.2mm; }
.toc li.u1:first-of-type, .toc li.uc + li.u1 { margin-top: 6mm; }
.toc-c { width: 12mm; flex: none; font: 500 8pt/1 KSans, sans-serif; color: var(--zlato-t); letter-spacing: .06em; }
.toc-bod { flex: 1; border-bottom: .4pt dotted #B7BDC5; margin: 0 2.5mm; transform: translateY(-1.1mm); }
.cs { font: 400 9pt/1 KSans, sans-serif; color: var(--mut); font-variant-numeric: lining-nums tabular-nums; }

/* předěly částí */
.predel-c { page: plna; width: 210mm; height: 297mm; background: var(--acc); color: #fff; }
.pc-in { position: absolute; left: 30mm; right: 28mm; top: 64mm; }
.predel-c .kick { color: #E7D5AE; }
.pc-num { font: 300 64pt/1 KText, serif; color: var(--zlato); margin: 7mm 0 4mm -1mm;
  font-variant-numeric: lining-nums; }
.predel-c h1 { font: 300 40pt/1.06 KText, serif; color: #fff; margin-bottom: 7mm; }
.pc-lead { text-indent: 0; font: italic 400 13pt/19pt KText, serif; color: #DCE3EC; max-width: 120mm; }
.pc-vejir { position: absolute; bottom: 0; }
.predel-c.vpravo .pc-vejir { left: 15mm; right: -25mm; } .predel-c.vlevo .pc-vejir { left: -25mm; right: 15mm; }
.pc-vejir svg { display: block; width: 100%; }
.pv-t { font: 600 13px KSans, sans-serif; letter-spacing: .08em; text-transform: uppercase; fill: var(--acc);
  text-anchor: middle; dominant-baseline: middle; }
.pv-t.g1 { font: 500 19px KText, serif; letter-spacing: 0; text-transform: none; }
.pv-t.g2 { font: 500 15px KText, serif; letter-spacing: 0; text-transform: none; }
.pv-t.ty { font: italic 400 24px KText, serif; letter-spacing: 0; text-transform: none; }

/* otvírák kapitoly v toku */
.otvirak { position: relative; padding-top: 14mm; margin-bottom: 10mm; break-inside: avoid; break-after: avoid; }
.otvirak h2, h2 { font: 300 40pt/1.06 KText, serif; color: var(--ink);
  letter-spacing: -.005em; margin: 3mm 0 0; }
.h2-maly { font-size: 30pt; line-height: 1.2; }
.ot-lead { text-indent: 0; font: italic 400 13pt/18pt KText, serif; color: #33373C; max-width: 120mm; margin-top: 6mm; }
h3 { font: 500 13pt/18pt KText, serif; color: var(--acc); margin: 8mm 0 2.5mm; }
h4 { font: 600 11pt/15pt KText, serif; margin: 5mm 0 1.5mm; }

/* část I */
.uvod-t { margin: 0 0 10mm; }
.uvod-t p { font: italic 400 13pt/18pt KText, serif; color: #2B2F34; text-indent: 0; }
.rodice { display: grid; grid-template-columns: 1fr 1fr; gap: 0 10mm; }
.rodice-spolu { break-inside: avoid; } .rodice-spolu .rodic { display: block; }
.rodic { display: grid; grid-row: span 2; grid-template-rows: subgrid; align-content: start; }
.ram-foto { height: 62mm; border: .5pt solid #D6CFC0; background: #FAF7F0; display: flex; align-items: center;
  justify-content: center; margin-bottom: 4mm; }
.ram-foto span { font: 600 6.8pt/1 KSans, sans-serif; letter-spacing: .16em; text-transform: uppercase; color: #857A62; }
.foto-blok { margin-bottom: 4mm; }
.foto-blok .lin { height: 7.6mm; }
.foto-blok.vedle { display: grid; grid-template-columns: 96mm 1fr; gap: 8mm; margin: 6mm 0 8mm; }
.foto-blok.vedle .ram-foto { height: 72mm; margin: 0; }
.fb-r .mini { margin-top: 1mm; }
.par-foto { margin: 6mm 0 8mm; }
.par-foto img { width: auto; max-width: 100%; max-height: var(--foto, 118mm); flex: none; }
.par-foto { display: flex; flex-wrap: wrap; align-items: flex-end; column-gap: 7mm; }   /* fotka na výšku: popisek vedle */
.par-foto figcaption { flex: 1 1 42mm; }
.par-portret { margin: 0 0 4mm; }
.par-portret img { width: 100%; height: min(90mm, var(--foto, 90mm)); object-fit: cover; object-position: center 30%; }
.par-fotky { margin: 6mm 0 4mm; } .na-portret .ram-foto { height: min(90mm, var(--foto, 90mm)); margin-bottom: 2mm; }
.portret { position: relative; break-inside: avoid; }
.po-jm { font: 400 15pt/19pt KText, serif; color: var(--ink); margin-top: 1mm; }
.po-zivot { font: 400 9pt/1.45 KSans, sans-serif; color: var(--zdroj); margin: 1mm 0 2.5mm; font-variant-numeric: lining-nums; }
.po-text { text-indent: 0; font-size: 10.5pt; line-height: 15pt; }
.par-h { font: 300 30pt/1.2 KText, serif; color: var(--ink); margin: 2mm 0 2mm; }
.par-svatba { text-indent: 0; font: italic 400 11pt/15pt KText, serif; color: var(--mut); }
.par-dva { display: grid; grid-template-columns: 1fr 1fr; gap: 10mm; }
.vzpominka { margin: 5mm 0; padding: 0 0 0 5mm; border-left: 1.2pt solid var(--zlato); break-inside: avoid; }
.vzpominka p { font: italic 300 13pt/18pt KText, serif; color: #23272C; }
.vzpominka.mala p { font-size: 11pt; line-height: 15.5pt; }
.vz-kdo { display: block; margin-top: 2mm; font: 600 7.5pt/1.4 KSans, sans-serif; letter-spacing: .14em; text-transform: uppercase;
  color: var(--zlato-t); font-style: normal; }
.vejir-blok { position: relative; }
.vejir-f { margin-top: 12mm; }
.vejir { width: 100%; }
.vejir text { font-family: KText, Georgia, serif; text-anchor: middle; dominant-baseline: middle; fill: #1E232A; }
.vejir .v0 { fill: #fff; }
.vejir-pop { text-align: center; margin-top: 6mm; }
.vl { display: inline-block; margin: 0 2.5mm; } .vl-b { display: inline-block; width: 3mm; height: 3mm; border: .4pt solid #9AA3B0; margin-right: 1.4mm; vertical-align: -.4mm; }

/* část II: otvírák rodu (celá strana) */
.otv { page: plna; width: 210mm; height: 297mm; }
.otv-img { position: absolute; top: 0; height: 163mm; background-size: cover; background-position: center; }
.otv.vpravo .otv-img { left: 18mm; right: 0; } .otv.vlevo .otv-img { left: 0; right: 18mm; }
.kruh { position: absolute; width: 7mm; height: 7mm; margin: -3.5mm 0 0 -3.5mm; border: 1.6pt solid #A87A1E;
  border-radius: 50%; box-shadow: 0 0 0 1pt rgba(255,255,255,.9), inset 0 0 0 1pt rgba(255,255,255,.9); }
.otv-pop { position: absolute; top: 166mm; }
.otv-txt { position: absolute; top: 184mm; }
.otv.vpravo .otv-pop, .otv.vpravo .otv-txt { left: 30mm; right: 24mm; }
.otv.vlevo .otv-pop, .otv.vlevo .otv-txt { left: 24mm; right: 30mm; }
.otv.bez-img .otv-txt { top: 96mm; }
.otv h2 { display: flex; align-items: baseline; margin: 2mm 0 0; font-size: 40pt; line-height: 1; }
.otv-cislo { margin-left: auto; font: 300 64pt/1 KText, serif; font-variant-numeric: lining-nums; }
.otv-ctx { text-indent: 0; font: 400 13pt/18pt KText, serif; color: var(--acc); margin: 5mm 0 6mm; max-width: 140mm; }
.vzpominka.hlas { max-width: 140mm; margin: 0; }
.vzpominka.hlas p { font-size: 12pt; line-height: 17pt; }

/* část II: tělo rodu */
.rod-telo h3 { margin-top: 7mm; }
.linie-pr { display: flex; font: 400 9pt/1.35 KSans, sans-serif; color: var(--mut); padding: 0; margin-bottom: 10mm; }
.pr-o { flex: 1 1 0; min-width: 0; position: relative; }
.pr-o em { display: block; height: 4.4mm; font: 400 8pt/1.2 KSans, sans-serif; white-space: nowrap; }
.pr-o b { display: block; padding-top: 4.4mm; font-weight: 600; color: var(--acc); white-space: nowrap; }
.pr-o i { display: block; font: 400 8pt/1.3 KSans, sans-serif; font-variant-numeric: lining-nums; white-space: nowrap; }
.pr-o::before { content: ""; position: absolute; left: 0; right: 0; top: 6mm; border-top: .6pt solid var(--zlato); }
.pr-o:last-child::before { right: auto; width: 1mm; }
.pr-o::after { content: ""; position: absolute; left: 0; top: 5.1mm; width: 1.9mm; height: 1.9mm; border-radius: 50%;
  background: #fff; border: .7pt solid var(--zlato); }
.pr-ty::after { background: var(--zlato); } .pr-h::after { background: var(--rod, var(--acc)); border-color: var(--rod, var(--acc)); }
.pr-tri::after { display: none; } .pr-tri::before { border-top-style: dotted; }
.pr-ty b { font: italic 400 11pt/1.1 KText, serif; margin-left: .3mm; }
.linie-pr.husta .pr-o b { font-size: 8.2pt; padding-right: 1mm; overflow: hidden; text-overflow: ellipsis; } .linie-pr.husta .pr-o em, .linie-pr.husta .pr-o i { font-size: 7.5pt; }
.lede { text-indent: 0; font: italic 400 13pt/18pt KText, serif; color: #2B2F34; margin: 0 0 6mm; }
.inic::first-letter { -webkit-initial-letter: 3; initial-letter: 3; font: 300 11pt KText, serif; color: var(--rod, var(--acc)); margin-right: 2mm; }
.rod-kratky { position: relative; break-inside: avoid; }
.rod-kratky + .rod-kratky { margin-top: 16mm; }
.rod-kratky h2 { display: flex; align-items: baseline; margin: 1mm 0 0; }
.rod-kratky .otv-cislo { font-size: 40pt; color: var(--rod); }
.rod-kratky .otv-ctx { font-size: 12pt; line-height: 17pt; margin: 2mm 0 6mm; }
.rod-kratky .linie-pr { margin: 0 0 6mm; width: 165mm; }
.rod-kratky .k-tobe { margin-top: 5mm; }
.mp { position: relative; margin: 0 0 6mm; break-inside: avoid; }
.mp-jm { font: 400 13pt/18pt KText, serif; color: var(--ink); margin: .5mm 0 1.5mm; }
.mp-r { font: 400 8pt KSans, sans-serif; color: var(--zdroj); margin-left: 1.5mm; font-variant-numeric: lining-nums; }
.dum { margin: 8mm 0 2mm; }
.dum-f { margin: 5mm 0 4mm; }
.dum.s-obr { display: grid; grid-template-columns: 74mm 1fr; gap: 7mm; align-items: start; break-inside: avoid; margin-top: 7mm; }
.dum.s-obr .dum-f { margin: 0; }
.dum.s-obr h3 { margin-top: 0; }
.dum.s-obr p { font-size: 10.5pt; line-height: 15pt; }
.doklad .dk-img img { max-height: 44mm; object-fit: cover; object-position: center; }
.dum-img { position: relative; }
.dum-img img { width: 100%; }
.doklad { margin: 9mm 0 6mm; }
.dk-img { position: relative; }
.dk-img img { width: 100%; }
.svorka { position: absolute; left: -5mm; width: 2.6mm; border: 1pt solid var(--zlato); border-right: none; }
.dk-cteni { display: block; font: italic 400 11pt/15.5pt KText, serif; color: var(--ink); margin: 2.5mm 0 1.2mm; max-width: 115mm; }
.z-pramen { display: block; color: var(--zdroj); font-size: 8pt; margin-top: .8mm; }
.k-tobe { break-before: avoid; text-indent: 0; margin-top: 9mm; padding-top: 4mm; font: italic 400 11pt/15.5pt KText, serif; color: var(--acc);
  position: relative; break-inside: avoid; }
.k-tobe::before { content: ""; position: absolute; top: 0; left: 0; width: 18mm; border-top: .8pt solid var(--zlato); }
.pribeh { position: relative; margin-bottom: 8mm; }
.pribeh + .pribeh { break-before: page; }

/* část III: mapa */
.mapa-str { page: plna; width: 210mm; height: 297mm; }
.mapa-ram { position: absolute; top: 0; bottom: 0; width: 192mm; }
.mapa-str.vpravo .mapa-ram { left: 18mm; } .mapa-str.vlevo .mapa-ram { left: 0; }
.mapa-svg { display: block; width: 192mm; height: 297mm; }
.mapa-mlha { position: absolute; left: 0; right: 0; bottom: 0; height: 36%;
  background: linear-gradient(to bottom, rgba(255,255,255,0), rgba(255,255,255,.9) 30%, #fff 62%); }
.mapa-txt { position: absolute; bottom: 30mm; }
.mapa-str.vpravo .mapa-txt { left: 30mm; right: 24mm; } .mapa-str.vlevo .mapa-txt { left: 24mm; right: 30mm; }
.mapa-veta { text-indent: 0; font: italic 400 13pt/18pt KText, serif; color: #2B2F34; margin: 4mm 0 5mm; max-width: 125mm; }
.mapa-leg { list-style: none; padding: 0; columns: 4; column-gap: 4mm; margin: 0 0 3mm; font: 400 8pt/1.7 KSans, sans-serif; }
.mapa-leg li { margin: 0; white-space: nowrap; }
.mapa-leg .bod { display: inline-block; width: 2.6mm; height: 2.6mm; border-radius: 50%; margin-right: 1.6mm; vertical-align: -.2mm; }
.mapa-klic { text-indent: 0; font: 400 7.5pt/1.45 KSans, sans-serif; color: var(--zdroj); max-width: 130mm; margin-bottom: 1.5mm; }
.mapa-svg text { font-family: KSans, sans-serif; }
.m-obec { font: 500 2.82px KSans, sans-serif; fill: #1E232A; }
.m-obec.hl { font-weight: 600; font-size: 3.35px; }
.m-reka { font: italic 400 2.47px KText, serif; fill: #5F8299; letter-spacing: .08em; text-anchor: middle; }
.m-mesto { font: italic 400 2.4px KText, serif; fill: #5E6369; }
.m-mesto.velke { font-size: 2.65px; fill: #3A3E44; }
.mapa-svg .halo { fill: #F7F4EC; }
.zn-svg { width: 2.6mm; height: 2.6mm; vertical-align: -.35mm; }
.m-mer { font: 500 2.3px KSans, sans-serif; fill: #3A3E44; }

/* část III: doba */
.osa { width: 140mm; margin: 2mm auto 0; }
.osa-u { display: grid; grid-template-columns: 24mm 1fr; break-inside: avoid; }
.osa-rok { font: 300 20pt/1 KText, serif; color: var(--zlato-t); font-variant-numeric: lining-nums;
  padding-top: 1mm; }
.osa-t { position: relative; border-left: .5pt solid #DCCFAE; padding: 0 0 7mm 7mm; }
.osa-t::before { content: ""; position: absolute; left: -1.4mm; top: 2mm; width: 2.8mm; height: 2.8mm; border-radius: 50%;
  background: #fff; border: .6pt solid #9AA0A7; }
.osa-u:last-child .osa-t { padding-bottom: 0; }
.osa-u.rodina .osa-t::before { background: var(--acc); border-color: var(--acc); }
.osa-u.kus .osa-t::before { background: var(--zlato); border-color: var(--zlato); }
.osa-u.dejiny .kick { color: var(--zdroj); }
.osa-u.rodina h4 { color: var(--acc); }
.osa-t h4 { font: 500 12pt/16pt KText, serif; margin: .5mm 0 1mm; }
.osa-t p { text-indent: 0; font-size: 10.5pt; line-height: 15pt; }
.osa-cit { font-style: italic; margin-top: 1.5mm; }
.osa-t .zdroj { margin-top: 1.2mm; }
.kontext { break-before: page; }
.kx-sloupce { columns: 2; column-gap: 10mm; margin-top: 8mm; }
.kx-sloupce h3 { margin-top: 0; break-after: avoid; }
.kx-sloupce h3 + .kx { break-before: avoid; }
.kx { text-indent: 0; margin-bottom: 3mm; font-size: 10.5pt; line-height: 15pt; break-inside: avoid; }
.kx b { font-weight: 600; }

/* rodinné listy */
.rl-uvod { width: 115mm; margin: 0 auto 8mm; font-size: 10pt; line-height: 14.5pt; }
.rl-uvod p { text-indent: 0; margin-bottom: 2.5mm; }
.legenda { list-style: none; padding: 0; margin: 3mm 0 4mm; }
.legenda li { margin-bottom: 2.2mm; padding-left: 30mm; text-indent: -30mm; }
.legenda .stitek { width: 27mm; text-align: center; text-indent: 0; margin-right: 3mm; }
.symboly { text-indent: 0; font: 400 9pt/1.5 KSans, sans-serif; color: var(--mut); margin: 0 0 3mm; }
.pokoleni { position: relative; }
.pokoleni + .pokoleni { margin-top: 10mm; }
h3.gen { font: 300 30pt/1.2 KText, serif; color: var(--ink); margin: 0 0 2mm; }
.gen-pod { text-indent: 0; font: 400 9pt/1.4 KSans, sans-serif; color: var(--mut); margin-bottom: 4mm; break-after: avoid; }
.rl { position: relative; padding: 3.4mm 0 4mm; border-top: .4pt solid var(--hair); break-inside: avoid; }
.rl-dite { font: 600 8pt/1.7 KSans, sans-serif; letter-spacing: .12em; text-transform: uppercase; color: var(--zlato-t); margin-bottom: 2.6mm; }
.rl-dite .sref { letter-spacing: 0; text-transform: none; }
.rl-par { display: grid; grid-template-columns: 1fr 1fr; gap: 8mm; }
.rl-hl { display: flex; align-items: center; gap: 1.5mm; margin-bottom: 1.4mm; position: relative; }
/* značka strany vpravo, jinak by s ní zmizelo i číslo předka (odstran_kotvy) */
.rl-hl .kotva { right: 0; top: 0; }
.legenda.zn-leg li { padding-left: 5mm; text-indent: -5mm; }
.zn-leg .zn { text-indent: 0; text-align: left; width: 3.9mm; }
.rl-c { font: 600 9.5pt/1 KSans, sans-serif; color: var(--acc); font-variant-numeric: lining-nums tabular-nums; min-width: 6mm; }
.rl-dv { font: italic 400 9pt/1 KText, serif; color: var(--krev); }
.rl-jm { font: 400 13pt/16.4pt KText, serif; color: var(--ink); }
.rl-roky { font: 400 9pt/1.4 KSans, sans-serif; color: var(--mut); margin: .6mm 0 1.8mm; font-variant-numeric: lining-nums; }
.rl-bio { text-indent: 0; font-size: 9.8pt; line-height: 13.8pt; margin-bottom: 1.8mm; }
.rl-fakty { list-style: none; padding: 0; margin: 0; font-size: 9.6pt; line-height: 13.2pt; color: #2B2F34; }
.rl-fakty li { margin: 0 0 .7mm; padding-left: 3.4mm; text-indent: -3.4mm; }
.rl-side { font: 400 8.8pt/1.4 KSans, sans-serif; color: var(--mut); margin-top: 2mm; }
.rl-nezn .rl-jm { font-style: italic; color: #767C84; font-size: 11pt; padding-top: 5.6mm; }
.rl-zaznamy { margin-top: 3.5mm; display: grid; grid-template-columns: 1fr; gap: 5mm; }
.rl-zaznamy.dva { grid-template-columns: 1fr 1fr; }
.zaznam { margin: 0; background: var(--tint); padding: 2.4mm; }
.zaznam img { width: 100%; max-height: 64mm; object-fit: contain; background: #fff; }
.zaznam.maly img { max-height: 44mm; }
.z-druh { font-weight: 600; color: var(--acc); }
.listy.kompakt .rl { padding: 2.6mm 0 3mm; }
.listy.kompakt .rl-jm { font-size: 11pt; line-height: 14pt; }
.listy.kompakt .rl-fakty { font-size: 9.2pt; line-height: 12.6pt; }
.listy.kompakt .zaznam img { max-height: 36mm; }
h3.gen.mensi { font-size: 18pt; margin: 0 0 1.5mm; }
.lr-sloupce { columns: 2; column-gap: 8mm; margin-top: 2mm; }
.lr { position: relative; break-inside: avoid; display: grid; grid-template-columns: 10mm 4mm 1fr; padding: .9mm 0 1mm;
  border-bottom: .3pt solid #E7EAEE; }
.lr-c { font: 500 8.6pt/1.45 KSans, sans-serif; color: #5E6369; font-variant-numeric: lining-nums tabular-nums; }
.lr-jm { font-size: 9.6pt; line-height: 12.6pt; }
.lr-d { grid-column: 3; font: 400 8.8pt/1.35 KSans, sans-serif; color: var(--mut); font-variant-numeric: lining-nums; }
.rl-inline { text-indent: 0; font-size: 9.4pt; line-height: 13pt; color: #2B2F34; }

/* část IV: teď je řada na tobě */
.konec-blok { position: relative; }
.konec-blok.navazuje { margin-top: 12mm; }
.konec-blok h3 { font: 300 30pt/1.2 KText, serif; color: var(--ink); margin: 0 0 2.5mm; }
.konec-lead { text-indent: 0; font: italic 400 11pt/15.5pt KText, serif; color: var(--mut); margin-bottom: 7mm; max-width: 120mm; }
.konec-veta { text-indent: 0; font: 400 9pt/1.4 KSans, sans-serif; color: var(--mut); margin: 0 0 6mm; }
.otazka { position: relative; break-inside: avoid; margin: 0 0 6mm; }
.konec-blok h3, .konec-lead { break-after: avoid; }
.otazka.cislovana { display: grid; grid-template-columns: 9mm 1fr; }
.otazka.cislovana .linky { grid-column: 2; }
.ot-c { font: 300 16pt/1 KText, serif; color: var(--zlato); font-variant-numeric: lining-nums; padding-top: .4mm; }
.ot-t { text-indent: 0; font-size: 11pt; line-height: 15.5pt; margin-bottom: 1mm; }
.linky { margin-top: 1mm; }
.lin { height: 8.4mm; border-bottom: .45pt solid #C6CBD1; }
.psani { position: relative; break-inside: avoid; margin: 0 0 10mm; }
.psani:not(.nova-strana) { margin-top: 4mm; }
.ps-h { font: 300 22pt/1.3 KText, serif; color: var(--acc); margin-bottom: 1.6mm; }
.ps-q { text-indent: 0; font: italic 400 11pt/15.5pt KText, serif; color: var(--mut); margin-bottom: 2.5mm; }
.ramy { display: grid; grid-template-columns: 1fr 1fr; column-gap: 9mm; row-gap: 0; }
.ram { height: 78mm; border: .5pt solid #D6CFC0; background: #FAF7F0; display: flex; align-items: center; justify-content: center; }
.ram span { font: 600 6.8pt/1 KSans, sans-serif; letter-spacing: .16em; text-transform: uppercase; color: #857A62; }
.ram-pop { margin: 1mm 0 6mm; }
.ram-b { break-inside: avoid; }
.potomci { margin-top: 6mm; }
.pt-rada { display: flex; justify-content: center; gap: 5mm; margin-bottom: 9mm; }
.pt { border: .5pt solid #B7BDC5; height: 24mm; position: relative; }
.pt-ja { width: 66mm; border-color: var(--acc); } .pt-d { width: 52mm; } .pt-v { width: 25mm; height: 30mm; }
.pt-l { position: absolute; left: 2mm; top: 1.6mm; font: 500 7pt/1 KSans, sans-serif; letter-spacing: .14em; text-transform: uppercase; color: #767C84; }
.predel { padding-top: 70mm; }
.predel-linka { width: 22mm; border-top: .8pt solid var(--zlato); margin-bottom: 9mm; }
.konec-blok.predel h3.velky { padding-top: 0; font-size: 40pt; line-height: 1.05; margin-bottom: 6mm; color: var(--acc); }
.predel-lead { text-indent: 0; font: italic 300 13pt/19pt KText, serif; color: #33373C; max-width: 120mm; margin-bottom: 60mm; }
.predel-jmeno { width: 100mm; }
.predel .mini { margin-top: 1.6mm; }

/* rejstřík a přílohy */
.rejstrik { columns: 2; column-gap: 10mm; }
.rj-pismeno { font: 300 14pt/1.3 KText, serif; color: var(--zlato-t); margin: 2mm 0 .6mm; break-after: avoid; }
.rj-pismeno:first-child { margin-top: 0; }
.rj { display: flex; align-items: baseline; font: 400 9pt/1.3 KSans, sans-serif; break-inside: avoid; }
.rj-jm { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 56mm; }
.rj-jm b { font-weight: 600; }
.rj-r { color: #5E6369; margin-left: 1.5mm; font-size: 8.4pt; white-space: nowrap; }
.rj .toc-bod { transform: translateY(-.8mm); margin: 0 1mm; }
.priloha { position: relative; margin-bottom: 8mm; }
.priloha + .priloha { break-before: page; }
.priloha + .priloha.navazuje { break-before: auto; margin-top: 8mm; }
.priloha h3 { margin-top: 0; font: 300 30pt/1.2 KText, serif; color: var(--ink); }
.pramene { font: 400 9pt/1.45 KSans, sans-serif; padding-left: 4mm; }
.pramene li { margin-bottom: 1.4mm; }
.po-arch { list-style: none; padding: 0; }
.pr-arch { font-weight: 600; color: var(--acc); margin-top: 3mm; }
.pr-arch ul { columns: 2; column-gap: 10mm; list-style: none; padding: 0; margin: 1mm 0 0; font-weight: 400; color: var(--ink); }
.pr-arch .li-r { color: var(--zdroj); }
.zadni { page: plna; width: 210mm; height: 297mm; background: var(--acc); }
.za-in { position: absolute; left: 50mm; right: 50mm; bottom: 46mm; text-align: center; }
.za-vejir svg { width: 100%; }
.zadni .za-linka { margin: 10mm auto 6mm; }
.zadni p { text-indent: 0; font: 500 7.5pt/1.6 KSans, sans-serif; letter-spacing: .18em; text-transform: uppercase; color: #E7D5AE; }
.poznamky h3 { font: 300 30pt/1.2 KText, serif; color: var(--ink); margin: 0 0 4mm; }
"""

SPAD = 3   # spadávka v mm pro tiskárnu
# Stejná sazba na papíru o spadávku větším: okraje stránek narostou o SPAD, celostránkové strany dostanou SPAD jako
# průhledný rámeček (pozadí jde pod ním až na kraj) a obrázky, které sahají k ořezu, se od vazby o kousek zvětší.
CSS_TISKARNA = f"""
@page {{ size: {210 + 2 * SPAD}mm {297 + 2 * SPAD}mm; margin: {22 + SPAD}mm {20 + SPAD}mm {30 + SPAD}mm {25 + SPAD}mm;
  @bottom-right {{ padding-bottom: {SPAD}mm; }} @bottom-left {{ padding-bottom: {SPAD}mm; }}
  @bottom-right-corner {{ padding-bottom: {SPAD}mm; }} @bottom-left-corner {{ padding-bottom: {SPAD}mm; }} }}
@page :left {{ margin: {22 + SPAD}mm {25 + SPAD}mm {30 + SPAD}mm {20 + SPAD}mm; }}
@page plna {{ margin: 0; }}
.obalka, .predsadka, .predel-c, .otv, .mapa-str, .zadni {{ width: {210 + 2 * SPAD}mm !important;
  height: {296.9 + 2 * SPAD}mm !important; border: {SPAD}mm solid transparent; overflow: visible; }}
.orez {{ overflow: clip; overflow-clip-margin: {SPAD}mm; }}
.pc-vejir {{ bottom: -{SPAD}mm; }}
.otv-img {{ transform: scale({(163 + SPAD) / 163 + .0005:.4f}); }}
.otv.vpravo .otv-img {{ transform-origin: left bottom; }} .otv.vlevo .otv-img {{ transform-origin: right bottom; }}
.mapa-ram {{ transform: scale({(297 + 2 * SPAD) / 297 + .0005:.4f}); }}
.mapa-str.vpravo .mapa-ram {{ transform-origin: left center; }} .mapa-str.vlevo .mapa-ram {{ transform-origin: right center; }}
"""

KAPITOLY_VPRAVO = ("c-1", "c-2", "c-3", "c-4", "k-predkove", "k-prilohy")


def sestav(kn, recto=(), adr_html=VYSTUP):
    kn.obrazky, kn.pouzite_dok, kn.pouzite_vzp, kn.pouzite_pribehy = [], set(), set(), set()
    kn.paty = {}
    t = kn.t
    kr = rody(kn)
    kn.barva_rodu = {k: BARVY[i % len(BARVY)] for i, k in enumerate(kr)}
    rozdel_vzpominky(kn)
    tel = [("c-1", predel(kn, 1, t["casti"][1], t["cast_lead"][1]) + kapitola_nejblizsi(kn),
            [("c-1", t["casti"][1], "c", "I"), ("k-nejblizsi", t["k_rodice"], 2, ""), ("k-vejir", t["k_vejir"], 2, "")])]
    if kr:
        rody_h, rody_k, pz = [predel(kn, 2, t["casti"][2], rody_veta(kn))], [("c-2", t["casti"][2], "c", "II")], set()
        kn.pouzite_z = pz
        kratke = []
        for i, k in enumerate(kr, 1):
            h, kratky = rod_kapitola(kn, k, i, pz)
            if kratky:
                kratke.append(h)
            if kratke and (not kratky or i == len(kr)):
                rody_h.append(f'<section class="kapitola rody-kratke"{pata(kn, t["casti"][2])}>{"".join(kratke)}</section>')
                kratke = []
            if not kratky:
                rody_h.append(h)
            rody_k.append(("r%d" % k, nazev_rodu(kn, k), 2, f"{i:02d}"))
        ph, pk = dalsi_pribehy(kn)
        if ph:
            rody_h.append(ph)
            rody_k += [(k, x, 2, "") for k, x in pk]
        tel.append(("c-2", "\n".join(rody_h), rody_k))
    mp, kd = mapa_strana(kn), kapitola_doba(kn)
    if mp or kd:
        osa = jload(os.path.join(ROOT, "data", "casova_osa.json"), {})
        tel.append(("c-3", predel(kn, 3, t["casti"][3], t["cast_lead"][3]) + mp + kd,
                    [("c-3", t["casti"][3], "c", "III")] + ([("k-mapa", t["k_mapa"], 2, "")] if mp else [])
                    + ([("k-doba", osa.get("nadpis") or t["k_doba"], 2, "")] if kd else [])))
    zh, zk = kapitola_konec(kn, 0)
    tel.append(("c-4", predel(kn, 4, t["casti"][4], t["konec_lead"]) + zh,
                [("c-4", t["casti"][4], "c", "IV")] + [(k, x, 2, "") for k, x in zk if k in ("x-otazky", "x-pribeh")]))
    ah, _ = kapitola_predkove(kn, 0)
    tel.append(("k-predkove", ah, [("k-predkove", t["k_predkove"], 1, "")]))
    pp, ppk = kapitola_prilohy(kn)
    tel.append(("k-prilohy", pp, [(k, x, 1, "") for k, x in ppk]))
    kap = [x for _, _, ks in tel for x in ks]
    body = [obalka(kn), titulni(kn), obsah(kn, kap)]
    for k, h, _ in tel:
        if k in recto:
            body.append('<section class="strana prazdna"></section>')
        body.append(h)
    css = css_pisma(adr_html) + "\n" + CSS + "\n" + css_pat(kn)
    vlastni = os.path.join(KN, "styl.css")
    if os.path.exists(vlastni):
        css += "\n" + open(vlastni, encoding="utf-8").read()
    return (f'<!DOCTYPE html><html lang="{kn.L.j}"><head><meta charset="utf-8"><title>{E(kn.v.get("nazev", ""))}</title>'
            f'<style>{css}</style></head><body>' + "\n".join(body) + "</body></html>")


def chrome_pdf(html_path, pdf_path):
    prof = os.path.join(VYSTUP, ".chrome")
    import pathlib
    # Na Windows má Chrome slovníky dělení slov jen v běžném profilu; bez nich by se v knize nerozdělilo ani slovo.
    # Ve vlastním profilu si sám založí prázdnou složku, proto rozhoduje soubor, ne složka.
    slovniky = next((c for c in (os.path.join(os.environ.get("LOCALAPPDATA", ""), p, "User Data", "hyphen-data")
                                 for p in ("Google/Chrome", "Microsoft/Edge")) if glob.glob(os.path.join(glob.escape(c), "*", "*.hyb"))), None)
    if os.name == "nt" and slovniky and not glob.glob(os.path.join(glob.escape(prof), "hyphen-data", "*", "*.hyb")):
        try:
            shutil.copytree(slovniky, os.path.join(prof, "hyphen-data"), dirs_exist_ok=True)
        except (OSError, shutil.Error):
            pass
    url = pathlib.Path(os.path.abspath(html_path)).as_uri()
    try:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={prof}",
                        "--run-all-compositor-stages-before-draw", "--virtual-time-budget=20000",
                        f"--print-to-pdf={pdf_path}", url], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        pass
    if not os.path.exists(pdf_path):
        sys.exit("Prohlížeč PDF nevytvořil. V Claude Code na macOS spusť tento krok mimo sandbox "
                 "(Chrome v sandboxu nenastartuje); jinak zkontroluj, že Chrome nebo Edge jde spustit.")


def odstran_kotvy(pdf, strany):
    """Bílé značky QQ…QQ z textové vrstvy pryč (PyMuPDF, jinak zůstanou; nic se neposune)."""
    try:
        import pymupdf
    except ImportError:
        print("  (značky QQ…QQ zůstaly v textové vrstvě PDF: chybí PyMuPDF)")
        return
    d = pymupdf.open(pdf)
    bez = lambda p: sorted(re.sub(r"\s|QQ[\w-]+?QQ", "", p.get_text()))
    ztraty = []
    for i, p in enumerate(d, 1):
        pred = bez(p)
        rects = [r for k in set(re.findall(r"QQ([\w-]+?)QQ", p.get_text())) for r in p.search_for(f"QQ{k}QQ")]
        for r in rects:
            p.add_redact_annot(r)
        if rects:
            p.apply_redactions(images=getattr(pymupdf, "PDF_REDACT_IMAGE_NONE", 0),
                               graphics=getattr(pymupdf, "PDF_REDACT_LINE_ART_NONE", 0))
            if bez(p) != pred:
                ztraty.append(i)
    if ztraty:
        print("  POZOR: se značkami stran zmizel i kus textu, strany " + ", ".join(map(str, ztraty)))
    d.save(pdf + ".tmp", garbage=3, deflate=True)
    d.close()
    os.replace(pdf + ".tmp", pdf)


def pro_tiskarnu(kn, hp, out):
    """Druhé PDF se spadávkou. Když by v něm strany vyšly jinak než v knize, raději nevznikne."""
    cil, hp2 = out[:-4] + "_tiskarna.pdf", hp[:-5] + "_tiskarna.html"
    if os.path.exists(cil):
        os.remove(cil)
    open(hp2, "w", encoding="utf-8").write(open(hp, encoding="utf-8").read().replace("</style>", CSS_TISKARNA + "</style>", 1))
    chrome_pdf(hp2, cil)
    os.remove(hp2)
    txt = text_pdf(cil)
    if mapa_stran(txt) != kn.strany or pocet_stran(txt) % 2:
        os.remove(cil)
        print("  POZOR: PDF pro tiskárnu nevzniklo, se spadávkou se strany posunuly (nejspíš kniha/styl.css mění okraje).")
        return
    odstran_kotvy(cil, kn.strany)
    try:
        import pymupdf
        d = pymupdf.open(cil)
        mm = 72 / 25.4
        for p in d:
            w, h = p.mediabox.width, p.mediabox.height
            p.set_trimbox(pymupdf.Rect(SPAD * mm, SPAD * mm, w - SPAD * mm, h - SPAD * mm))
        d.saveIncr()
        d.close()
    except ImportError:
        pass   # bez údaje o ořezu ho tiskárna vystředí sama
    print(f"  → {cil} (A4 se spadávkou {SPAD} mm, pro tiskárnu)")


def text_pdf(pdf):
    return subprocess.run(["pdftotext", "-enc", "UTF-8", pdf, "-"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def mapa_stran(txt):
    strany = {}
    for i, s in enumerate(txt.split("\f"), 1):
        for k in re.findall(r"QQ([\w-]+?)QQ", s):
            strany.setdefault(k, i)
    return strany


def pocet_stran(txt):
    return txt.count("\f")


PRIBUZNI = re.compile(r"(?i)\b((?:pra)*(?:dědeč\w+|děd(?:a|y|u|ou|ovi|o|em)?|babič\w+|ded(?:o|a|ovi|om|k\w+)?|"
                      r"star(?:ý|ého|ému|ým) ot\w+|star(?:á|ej|ú|ou) mam\w*)|tát(?:a|y|u|ou|ovi|o)|tatín\w+|"
                      r"mám(?:a|y|u|ou|ě|o)|mam(?:a|y|u|e|ou|in\w+|ič\w+|k(?:a|y|u|o|ou)))\b")


def cizi_pohled(kn):
    """Texty, které se tisknou beze změny a mluví o „dědečkovi“: v knize pro rodiče by to byl čtenářův táta. Citace vynechá."""
    if kn.ego == 1:
        return []
    kr = rody(kn)
    texty = [(f"LINES {k}", kn.d["LINES"][k][1]) for k in kr if len(kn.d["LINES"].get(k, ())) > 1]
    texty += [(f, " ".join([str(m.get("title", "")), str(m.get("lead", "")), tx])) for f, m, tx in kn.d["PRIBEHY"]
              if any(k in kr for k in cisla(m.get("rod"))) or patri_do_knihy(kn, m)]
    for soubor in ["uvod.md"] + [f"rody/{k}.md" for k in kr]:
        if os.path.exists(os.path.join(TEXTY, soubor)):
            texty.append((f"kniha/texty/{soubor}", cti_md(os.path.join(TEXTY, soubor))[1]))
    texty += [(f"životopis {n}", tx) for n, tx in sorted(kn.d["BIO"].items()) if n in kn.mnoz]
    texty += [(f"SIDE {x['n']}", x.get("t")) for x in kn.d["SIDE"]
              if x.get("n") and kn.kanon(x.get("k", 0)) in kn.mnoz and not side_zije(x, kn.d["P"])]
    texty += [("ISSUES", x) for x in nevime(kn)[0]]
    out = []
    for kde, t in texty:
        m = PRIBUZNI.search(re.sub(r"(?m)„[^“]*“|^>.*$", "", str(t or "")))
        if m:
            out.append(f"{kde} („{m.group(1)}“)")
    return out


def co_chybi(kn):
    """Co v knize zůstane prázdné nebo doplněné odhadem: vypsat, než ji někdo vytiskne."""
    P, out = kn.d["P"], []
    popis = {"jmeno": f"jmeno: jméno čtenáře, teď „{kn.v['jmeno']}“ z dat" if kn.v["jmeno"] else "jmeno: jméno čtenáře",
             "genitiv": (f"genitiv: na obálce bude „{kn.t['obalka_pre'].format(genitiv=kn.v['genitiv'])}“, zkontroluj tvar"
                         if kn.v.get("genitiv") else "genitiv: 2. pád jména na obálku („Petra“)"),
             "podnazev": "podnazev: řádek pod názvem (třeba „Novákovi a Kučerovi“)",
             "venovani": "venovani: věnování na čtvrté straně"}
    if kn.chybi:
        out.append(f"kniha/varianty.json, varianta {kn.vid}: " + "; ".join(popis[k] for k in kn.chybi))
    r1 = [kn.kanon(kn.ego * 2 + i) for i in (0, 1)]
    bez = []
    for sk in [r1] + [[kn.kanon(2 * x), kn.kanon(2 * x + 1)] for x in r1]:
        sk = [x for x in sk if x in kn.mnoz and zemrel(P[x])]
        if sk and not podoby(kn, sk):
            bez += [P[x]["n"] for x in sk if not podoby(kn, [x])]
    if bez:
        out.append("data/dokumenty.json, fotka (img „foto_…“ nebo „…portret…“, osoby jen on, nebo oba z páru): " + ", ".join(bez)
                   + "; jinak zůstane rámeček na vlepení")
    pohled = cizi_pohled(kn)
    if pohled:
        out.append(f"příbuzenská slova z pohledu osoby č. 1, čtenář je tu č. {kn.ego}: " + ", ".join(pohled[:12])
                   + (f" a {len(pohled) - 12} dalších" if len(pohled) > 12 else "") + "; piš tam jména a roky")
    if not os.path.isdir(os.path.join(PODKLADY, "stara")):
        out.append("staré mapy a reliéf: python3 -I tools/slusne.py tools/kniha_podklady.py")
    if out:
        print("  Než knihu vytiskneš, můžeš doplnit:")
        for x in out:
            print("   -", x)


def vyrob(vid, d, jazyk, pdf=True):
    kn = Kniha(vid, d, jazyk)
    adr = os.path.join(VYSTUP, vid)
    os.makedirs(adr, exist_ok=True)
    hp = os.path.join(adr, "kniha.html")
    print(f"{vid}: {len(kn.osoby)} předků")
    co_chybi(kn)
    vpravo = kn.d["KONF"].get("kapitoly_vpravo", False)
    recto = set()
    tmp = os.path.join(adr, "_pruchod.pdf")
    txt = ""
    for pruchod in range(1, 8):
        open(hp, "w", encoding="utf-8").write(sestav(kn, recto, adr))
        if not pdf:
            print(f"  → {hp}")
            return kn
        if os.path.exists(tmp):
            os.remove(tmp)
        chrome_pdf(hp, tmp)
        txt = text_pdf(tmp)
        strany = mapa_stran(txt)
        nove = set(recto)
        if vpravo:   # jedna změna na průchod: prázdná strana před první kapitolou, která začíná vlevo
            sude = [k for k in KAPITOLY_VPRAVO if k in strany and strany[k] % 2 == 0]
            if sude:
                k = sude[0]
                nove.symmetric_difference_update({k})
        zmena = strany != kn.strany or nove != recto
        print(f"  průchod {pruchod}: {pocet_stran(txt)} stran, {len(strany)} kotev")
        kn.strany, recto = strany, nove
        if not zmena:
            break
    fin = sestav(kn, recto, adr)
    out = os.path.join(VYSTUP, f"kniha_{vid}.pdf")
    vypln = (pocet_stran(txt) + 1) % 2   # +1 = zadní strana
    for _ in range(3):
        open(hp, "w", encoding="utf-8").write(fin.replace(
            "</body>", poznamky(kn) * vypln + zadni(kn) + "</body>"))
        if os.path.exists(out):
            os.remove(out)
        chrome_pdf(hp, out)
        txt = text_pdf(out)
        if pocet_stran(txt) % 2 == 0:
            break
        vypln += 1
    if mapa_stran(txt) != kn.strany:
        print("  POZOR: čísla stran ve finálním PDF nesedí, spusť znovu")
    odstran_kotvy(out, kn.strany)
    os.remove(tmp)
    print(f"  → {out} ({pocet_stran(txt)} stran)")
    pro_tiskarnu(kn, hp, out)
    return kn


INIT_VARIANTY = {
    "_pozn": "Varianty knihy (reference/kniha.md). ego = Kekulého číslo osoby, pro kterou je kniha: obsahuje všechny "
             "její předky. jmeno/genitiv: na obálce a v textu („Předkové Petra“). rod: m/z, tvary v závěrečné kapitole "
             "(jinak podle pohlaví osoby ego). obalka = obrázek bez přípony (kniha/obrazky/, dokumenty/, zdroje/). "
             "informatori = křestní jména příbuzných, jejichž údaje jsou ve faktech v závorce; v knize z nich bude "
             "„(podle rodiny)“. kapitoly_vpravo: true = každá kapitola začne na pravé straně (přidá prázdné strany).",
    "jazyk": "cs", "jazyk_dat": "cs", "informatori": [], "kapitoly_vpravo": False,
    "varianty": {"hlavni": {"ego": 1, "jmeno": "", "genitiv": "", "rod": "", "nazev": "Odkud pocházíme",
                            "podnazev": "", "autor": "", "venovani": "", "obalka": ""}},
}


def init():
    os.makedirs(os.path.join(TEXTY, "rody"), exist_ok=True)
    os.makedirs(os.path.join(TEXTY, "pribehy"), exist_ok=True)
    os.makedirs(os.path.join(KN, "obrazky"), exist_ok=True)
    p = os.path.join(KN, "varianty.json")
    if os.path.exists(p):
        print("kniha/varianty.json už existuje, nechávám ho být.")
    else:
        json.dump(INIT_VARIANTY, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("Založeno: kniha/varianty.json (doplň jmeno, genitiv, podnazev, venovani), kniha/texty/rody/, kniha/texty/pribehy/")
    gi = os.path.join(KN, ".gitignore")
    if not os.path.exists(gi):
        open(gi, "w", encoding="utf-8").write("vystup/\npodklady/\n")
    if not os.path.isdir(PISMA):
        print("POZOR: chybí kniha/pisma/ (Newsreader, Hanken Grotesk). Aktualizuj projekt ze skillu "
              "(novy_projekt.py), jinak kniha použije systémová písma.")
    print("Výstupy (kniha/vystup/) jsou mimo git: obsahují údaje o žijících.")


def main():
    if sys.argv[1:2] in (["-h"], ["--help"], []):
        sys.exit(__doc__.strip())
    if sys.argv[1] == "init":
        return init()
    argv = sys.argv[1:]
    jaz = None
    if "--jazyk" in argv:
        i = argv.index("--jazyk")
        jaz = argv[i + 1]
        del argv[i:i + 2]
    args = [a for a in argv if not a.startswith("--")]
    konf = nacti_konfig()
    pdf = "--bez-pdf" not in argv
    if pdf:
        chybi = [n for n, ok in (("Google Chrome, Chromium nebo Edge", CHROME), ("pdftotext", shutil.which("pdftotext")))
                 if not ok]
        if chybi:
            sys.exit("Chybí: " + ", ".join(chybi) + " (pdftotext: poppler, na Windows je v Git for Windows). "
                     "Bez nich jde jen --bez-pdf.")
        if not MAGICK:
            print("POZOR: chybí ImageMagick (magick), obrázky půjdou do PDF bez zmenšení a ořezu.")
    if args == ["vse"]:
        args = list(konf["varianty"])
    d = nacti(konf)
    for vid in args:
        if vid not in konf["varianty"]:
            sys.exit(f"Neznámá varianta: {vid} (možnosti: {', '.join(konf['varianty'])})")
        v = konf["varianty"][vid]
        jazyk = Jazyk(jaz or v.get("jazyk") or konf["jazyk"], konf["jazyk_dat"], konf["informatori"])
        vyrob(vid, d, jazyk, pdf=pdf)
    for j, ch in CHYBAJUCE.items():
        p = os.path.join(VYSTUP, f"chybejici_preklady_{j}.json")
        json.dump(ch, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"POZOR: {len(ch)} textů bez překladu do „{j}“ → {p} (přelož a doplň do kniha/preklady_{j}.json)")


if __name__ == "__main__":
    main()
