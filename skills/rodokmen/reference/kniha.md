# Tištěná rodinná kniha (`tools/kniha.py`)

Kniha k tisku z dat rodokmenu: A4, kroužková vazba po delší straně, zrcadlové okraje se širším vnitřním. Je pro
příbuzné, kteří web neotevřou, a jako dárek, který zůstane v rodině. PDF tiskne Chrome, Chromium nebo Edge.

## Co v knize je

Kniha vypráví, data jsou až vzadu. Čtyři části, každou otevírá tmavě modrý předěl s vějířem, ve kterém je zlatě
vyplněné to, o čem část je (I rodiče a prarodiče, II rody se jmény v polích, III všichni známí předkové, IV jen čtenář).

1. **Obálka** (tmavě modrá; bez fotky ji zdobí zlatá kresba vějíře předků čtenáře), krémová předsádka
   s vějířem, titulní strana, tiráž s věnováním, obsah na jednu stranu.
2. **Část I. Tvoji nejbližší**: úvod (`kniha/texty/uvod.md`, jinak krátký text pro čtenáře), rodiče a dvojice prarodičů
   jako lidé: fotka (viz Fotky), vztah ke čtenáři, roky a místa, řemeslo jako věta („Byl zámečník…“),
   svatba („Vzali se v roce 1948 v Holicích.“), vzpomínky z `data/vzpominky.json`. Pak vějíř předků: celý kruh do
   6. pokolení, u malého stromu jen o jeden prázdný kruh dál, než sahají známí předkové.
3. **Část II. Rody**: předěl s větou „Neseš v sobě osm rodů. Byli mezi nimi…“ a kapitola na každý rod z `LINES`
   (bez `LINES` čtyři prarodiče), v pořadí:
   - *otvírák* na celou stranu: stará mapa domovské obce rodu (II. vojenské mapování) v horních 55 % strany, bez
     spadávky u vazby; dvouřádkový popisek (co a kde; proč je to důležité: dům z `domy.json`); rodové jméno
     („Novákovi“: tvar „-ové“ z `LINES` se mění na rodinné „-ovi“); věta o tom, čí je to rod („Tohle je rod tvého
     pradědečka Jana, tatínka tvého dědečka Františka. Nejstarší, koho po otcích známe, je…“); jeden hlas rodiny:
     vzpomínka s podpisem „Vyprávěl tvůj táta Josef, 2026“, jinak řádek zápisu z matriky;
   - *linie* od čtenáře k rodu a dál po otcích jako řada pokolení s roky (ty, táta Josef, děda František, …, Jakub);
   - *úvodní věta* (popis z `LINES`, jinak `lead` příběhu) a *příběh* (`data/pribeh*.md` s `rod:` v hlavičce, nebo
     `kniha/texty/rody/<číslo>.md`); bez příběhu jeden odstavec po mužské linii a jeden lidský detail ze `SIDE`;
   - *dům* z `data/domy.json` (lidé z rodu v `lidi`): text a majitelé jako věta, vedle nich výřez staré mapy se
     zlatým kroužkem, když má dům `lat`/`lon`; druhý rod ze stejné obce má otvírák se středem na svém domě;
   - jeden *zápis z matriky* jako doklad (výřez z `vyrezy/`, zlatá svorka u řádku, shrnutí jako čtení);
   - jak se rod dostal ke čtenáři („Jan Novák a Josefa Pokorná se vzali v roce 1919. Jejich syn František je tvůj
     dědeček.“). Žádné tabulky ani počty předků.
   Rod bez mapy, domu, zápisu, příběhu a vlastního textu nemá otvírák ani vlastní stranu: takové rody jdou za sebou.
   Příběhy bez `rod:` a vzpomínky, které nepatří žádnému rodu, jdou na konec části.
4. **Část III. Kraj a doba**: mapa na celou stranu (světlý reliéf, řeky se jmény, okolní města, obce rodu velké
   podle počtu pokolení, barvy rodů, čáry mezi obcemi ženicha a nevěsty, popisky s odkazovou čarou, kde se nevejdou),
   časová osa z `data/casova_osa.json` (v rodině / ve světě / z kroniky) a místa a řemesla z `data/kontext.json`.
5. **Část IV. Teď je řada na tobě**: kapitola pro čtenáře.
   - *Co ještě nevíme*: nejvýš tři otevřené otázky z `ISSUES` (přednost mají ty s poznámkou „Otevřené…“) a jedna věta
     o mezerách ve 4. pokolení. Záměrně krátké: dlouhý seznam neznámých čtenáře odradí.
   - *Otázky pro rodinu*, seřazené podle času: co blízcí předkové (rodiče až praprarodiče) zažili při velkých
     událostech (1914, 1918, 1929, 1939, 1945, 1948, 1968, 1989; slovensky 1939 Slovenský štát a 1944 SNP), s jejich
     věkem v tu chvíli, každý předek nejvýš jednou; svatby rodičů a prarodičů; stěhování mezi obcemi; nejčastější
     jméno a řemeslo. U žijícího předka „Zeptej se ho.“ Pod každou otázkou řádky na odpověď.
   - *Otázky k zamyšlení*: pět otázek, na které čtenář odpovídá sám sobě.
   - *Tvůj příběh*: předěl a osm otázek v pořadí života, každá na půl strany řádků.
   - *Fotografie* (čtyři rámečky) a *Ti, kdo přijdou po mně* (prázdný strom: já, děti, vnoučata).
   Otevřené otázky z `ISSUES` piš lidsky („Kdo byl tatínek Rozálie Křížové? V matrice je jen jméno její maminky.“).
6. **Rodinné listy** (vzadu, světlé): značky jistoty a číslování předků, pak všichni předkové po pokoleních. Rodiče
   až praprarodiče mají list otce a matky vedle sebe, od 5. pokolení jeden řádek na předka.
7. **Přílohy**: rejstřík jmen podle české abecedy (č po c, ch po h, ř po r, š po s, ž po z; ch má vlastní písmeno),
   prameny po archivech, zdroje obrázků a map. Na sudý počet stran doplní kniha stránku *Poznámky* s řádky, poslední
   je tmavá zadní strana se zlatým vějířem.
   Značky jistoty jsou v rodinných listech na okraji (✓ ≈ ? ◆). Zápis, který už je v kapitole rodu, se v listech
   neopakuje.

Tvary jmen: 2. pád křestních jmen a vztahů („tvého pradědečka Jana“) skládá kniha sama; místa v 6. pádě jen
z `data/mista.json` (klíč `"v": "v Holicích"`), bez něj se věta obejde bez místa. Texty s `{číslo}` v `domy.json`
a `casova_osa.json` dostanou jméno v 1. pádě: kde věta potřebuje jiný pád, napiš jméno do textu rovnou.

## Mapové podklady: `tools/kniha_podklady.py`

```
python3 -I tools/slusne.py tools/kniha_podklady.py [<varianta>]
```

Stáhne do `kniha/podklady/` (mimo git; stažené se znovu nestahuje, nové stažení = smazat soubor):
- `stara/<obec>.jpg` + `stara.json`: výřez II. vojenského mapování (CENIA, 1836–1852) kolem domovské obce každého
  rodu (nejčastější obec narození v mužské linii), ~3000 × 1950 px při 1,13 m/px. Druhý rod z téže obce dostane
  výřez se středem na svém domě. Služba sama končí asi na 4 m/px: větší rozlišení zjemní tisk, nepřidá kresbu.
- `domy/<dům>.jpg`: výřez 1600 × 900 px při 0,5 m/px kolem každého domu z `domy.json`, který má `lat`/`lon`.
- `relief.jpg` + `relief.json`: stínovaný reliéf (Mapzen/AWS Terrain Tiles) ve tvaru mapové strany.
- `osm.json`: řeky a města (© přispěvatelé OpenStreetMap, ODbL), zjednodušené. Overpass bývá přetížený: nástroj
  zkusí dva servery a bez dat pokračuje.
Bez podkladů kniha vyjde taky: otvíráky rodů bez obrázku, mapa bez reliéfu. Ukázkový projekt (`--ukazka`) má
podklady s sebou (`template/ukazka_kniha/`), síť nepotřebuje.

Žijící lidé (poznámka „Žijící…“, rok narození v posledních 100 letech bez úmrtí, nebo otevřené „1960–“) mají v knize
jen jméno; v otázkách pro rodinu jen jméno a věk při události, ne svatba ani místa. Sourozence ze `SIDE`, kteří mohou
žít, kniha vynechá. Zemřelí v posledních 30 letech jsou v knize celí (na webu jsou chránění): kniha je jen pro rodinu.
Odkaz `[[128]]` v ručně psaném textu se vysází jako „jméno (s. 57)“ se skutečnou stranou.

## Spuštění

```
python3 -I tools/kniha.py init            # kniha/varianty.json, kniha/texty/{rody,pribehy}/, kniha/obrazky/
python3 -I tools/kniha.py <varianta>      # → kniha/vystup/kniha_<varianta>.pdf a …_tiskarna.pdf (viz Tisk)
python3 -I tools/kniha.py vse             # všechny varianty
python3 -I tools/kniha.py <varianta> --bez-pdf    # jen HTML, kniha/vystup/<varianta>/kniha.html
```

Potřeba: Chrome, Chromium nebo Edge; `pdftotext` (poppler; na Windows je součástí Git for Windows) na měření stran;
ImageMagick (`magick`) na zmenšení a ořez obrázků, bez něj jdou obrázky do PDF celé. Písma Newsreader a Hanken
Grotesk (SIL OFL 1.1) jsou v `kniha/pisma/` jako statické řezy (Newsreader 300/400/500/600, kurzíva 300/400, Hanken
400/500/600, vyrobené z variabilních písem nástrojem fontTools `varLib.instancer`): variabilní písma Chrome vloží do PDF
jako Type3, se kterými tiskárny zlobí. Kontrola: `pymupdf` `page.get_fonts()` nesmí hlásit `Type3` (proto i značka ✓
a popisky mapy nejsou obtažený text). Nový projekt i aktualizace písma nakopíruje (`novy_projekt.py`). S PyMuPDF
kniha nakonec smaže bílé značky stran `QQ…QQ` z textové vrstvy PDF (bez něj zůstanou, nevadí).

**Claude Code na macOS: Chrome v sandboxu nenastartuje.** Zkontroluj knihu přes `--bez-pdf`, krok s PDF spusť mimo
sandbox. Kniha se tiskne ve 2–6 průchodech, aby seděla čísla stran v obsahu, rejstříku a odkazech.

`kniha/vystup/` je mimo git (`init` ho přidá do `kniha/.gitignore`): kniha obsahuje žijící příbuzné. **PDF nikdy
nenahrávej ani nezveřejňuj**, předej ho uživateli.

## Nastavení: `kniha/varianty.json`

```json
{
 "jazyk": "cs", "jazyk_dat": "cs", "informatori": ["Jana"], "kapitoly_vpravo": false,
 "varianty": {
  "petr": {"ego": 1, "jmeno": "Petr Novák", "genitiv": "Petra", "rod": "m", "nazev": "Odkud pocházíme",
           "podnazev": "Novákovi a Kučerovi", "autor": "", "venovani": "Petrovi k Vánocům 2026", "obalka": "",
           "kraj": "všichni na Pardubicku a Chrudimsku"}
 }
}
```

- `ego`: Kekulého číslo osoby, pro kterou je kniha; kniha má všechny její předky. Sourozencům stačí jedna varianta;
  kniha pro otce má `ego` 2 (bez matčiny strany). Popisy z `LINES`, příběhy a otázky z `ISSUES` se tisknou beze změny:
  piš v nich jména a roky, ne „dědeček Jan“, pro otce je to táta. Běh taková místa vypíše.
- `rod`: `m` nebo `z` pro tvary v závěrečné kapitole („chtěl“ / „chtěla“); bez něj podle `sex` osoby `ego`,
  jinak „chtěl(a)“.
- `jmeno`, `genitiv`: prázdné doplní kniha z dat (2. pád odhadne) a řekne o tom; tvar zkontroluj.
- `kraj`: dovětek věty na předělu Rody („…a hrnčíři, všichni na Pardubicku a Chrudimsku.“);
  `rody_uvod` ji nahradí celou.
- `obalka`: obrázek bez přípony (`kniha/obrazky/`, `dokumenty/`, `zdroje/`); prázdné = kresba vějíře.
- `informatori`: křestní jména příbuzných, jejichž údaje jsou ve faktech v závorce; v knize z nich je „(podle rodiny)“.
- `kapitoly_vpravo`: `true` = každá kapitola začne na pravé straně (přidá prázdné strany). Výchozí je bez prázdných stran.
- `jazyk` knihy `cs` nebo `sk`. Když se liší od `jazyk_dat`, fakty se překládají z `kniha/preklady_<jazyk>.json`;
  chybějící překlady vypíše běh do `kniha/vystup/chybejici_preklady_<jazyk>.json` (přelož, doplň, spusť znovu).

## Fotky

Na strany rodičů a prarodičů jde snímek z `data/dokumenty.json` (`data.md`), jehož název začíná `foto` nebo obsahuje
`portret` a `osoby` jsou právě ti dva (společná fotka), jinak právě ten jeden. Víc možností: portrét má přednost, pak
pořadí v souboru. Snímky hrobů, domů a dokladů (podle názvu a popisku) kniha přeskočí. Kdo fotku nemá, žije
nebo nemá v datech jediný rok (mohl by žít), má rámeček na vlepení. Které fotky, údaje a mapy chybí, vypíše běh hned
na začátku: projdi to s uživatelem před tiskem.

## Vlastní texty: `kniha/texty/`

- `uvod.md`: úvod místo textu z `web.json`. `{genitiv}`, `{pocet}`, `{jmeno}` se dosadí.
- `rody/<klíč LINES>.md`: text o rodu, přidá se pod rod v číslech.
- `pribehy/*.md`: další příběhy. Hlavička `title:`, `lead:`, `osoby: 8, 17` (příběh jen ve variantách, kde je
  někdo z nich), `rod: 13` (příběh patří k rodu).
- `zivotopisy*.json`: `{"<Kekulé>": "text"}`, krátký životopis na rodinném listu.

Markdown: `## mezititulek`, `> citace`, `- seznam`, `![popisek](obrázek)`, `::: Nadpis` … `:::` rámeček.
Typografie se dělá sama (`tools/sazba.py`): pevné mezery za jednopísmennými předložkami, v datech, zkratkách
(čp., fol.), jednotkách a tisících, české uvozovky, pomlčka v rozsazích let.

## Životopisy (pomocníci)

Životopis je místo, kde kniha nejsnáz přestřelí. Pomocníkům dej záznamy z `osoby.py`, ne web, a tato pravidla:

- Jen fakta z `f`, `note`, propojených zápisů (`r`) a `SIDE`. Žádná data, řemesla, příčiny smrti ani místa, která
  v datech nejsou. Obecné dějiny jen jako kontext („V té době…“).
- **Jistota patří do věty**: `doc` prostě; `prob` „Pravděpodobně…“; `prob-low` „Jen málo jisté…“ a alternativa,
  pokud ji poznámka uvádí; `fam` „Podle rodiny…“.
- Věk: zapsaný i spočítaný, když se liší; matriku tiše neopravovat.
- Bez výzkumného žargonu: žádná čísla snímků, deníku, pomocníků ani Kekulého čísla. Odkaz na předka `[[n]]`.
- Žijící bez životopisu. 60–120 slov pro rodiče až praprarodiče, 25–50 pro ostatní, minulý čas.
- Výstup `kniha/texty/zivotopisy_<část>.json`. Před sestavením přečti vzorek proti `osoby.py`: vymyšlené datum
  v tištěné knize už nikdo neopraví.

## Výzkumný žargon

Generátor z faktů a shrnutí zápisů odstraní závorky se slovy deník, snímek, pomocník, index, FS, ověřeno, teorie,
„čteno ze snímku N“, „(viz č. N)“ a odkazy na FamilySearch; jména informátorů nahradí „(podle rodiny)“. Po `--bez-pdf`
prohledej HTML na zbytky (`deník`, `snímek`, `FS`, `č. `). Projekt s vlastními zkratkami ať je opraví v datech.

## Jak se počítají strany (když něco nesedí)

Každá kapitola, rod, příběh, pokolení a osoba má neviditelnou značku `QQ<klíč>QQ` (bílá, 1 px). Po každém tisku
`pdftotext` zjistí stranu každé značky, HTML se sestaví s těmi čísly znovu a opakuje se, dokud se nic nehne.

- **Značky musí zůstat i ve finálním PDF**, jinak se sazba posune o stranu.
- Značka uvnitř `overflow: hidden` je pro `pdftotext` neviditelná.
- Značka nesmí ležet na textu: smazala by ho s sebou (běh pak hlásí „se značkami stran zmizel i kus textu“).
- „POZOR: čísla stran ve finálním PDF nesedí“: spusť znovu.
- Těsné řádkování nadpisů s velkými písmeny s diakritikou (Č, Š) umí na konci strany nechat háček na předchozí
  straně. Řádkování nadpisů proto nesnižuj pod ~1,2.

## Vzhled

Styl je uvnitř `kniha.py` (proměnná `CSS`), úpravy pro jeden projekt patří do `kniha/styl.css` (připojí se za něj).
Staré mapy kniha tónuje do krémové a čistí od teček ze služby (`TON_MAPY`; bez ImageMagick zůstanou v původních barvách).
V zápatí je číslo strany a název části nebo rodu (`pata`). Barvy: tmavě modrá `#16233F`, zlatá `#B0893C` jako jemný
akcent (drobné zlaté písmo `#8C6A2A`), bílý papír; každý rod má svou barvu (číslo kapitoly, iniciála, bod v linii, mapa).
Písma: Newsreader (text, nadpisy, display váha 300), Hanken Grotesk (popisky, štítky). Sazba: text 11/15,5 pt na 115 mm, úvodní věty 13/18 pt, zrcadlové okraje 25 vnitřní / 20 vnější / 22 nahoře /
30 dole mm, na celostránkových stranách do 15 mm od vazby nic důležitého. Žádný řádek nesmí být širší než strana:
Chrome by jinak zmenšil celé PDF (kontrola: velikost písma textu v PDF má být 11 pt).

## Tisk

Vzniknou dvě PDF se stejnými stranami (sudý počet, první je obálka, poslední zadní strana):

- `kniha_<varianta>.pdf`: přesně A4, ke čtení a na domácí tiskárnu.
- `kniha_<varianta>_tiskarna.pdf`: **do tiskárny**. Barva a mapy v něm přesahují ořez o 3 mm (spadávka, strana
  216 × 303 mm); z prvního by po oříznutí zůstal na tmavých stranách bílý proužek. Barvy jsou v RGB, chce-li tiskárna
  CMYK, zeptej se, jestli si je převede sama.

Co v tiskárně zadat: A4 na výšku, kroužková vazba po delší straně, oboustranně, barevně, papír aspoň 120 g (kancelářský
80 g je na tmavé strany slabý), vpředu průhledná fólie, vzadu karton. Příklad: Expresta (expresta.cz, Kovová
kroužková vazba) tiskne od jednoho kusu, chce spadávku aspoň 2,5 mm a podklady před tiskem zkontroluje (ověřeno
23. 12. 2026). Jiná tiskárna poslouží stejně.

Do tiskárny PDF nahrává uživatel sám, ty ne. Připomeň mu, že jsou v něm žijící příbuzní a že si tiskárna může podklady
nechat uložené v zákaznickém účtu. Před objednáním ať PDF prolistuje celé: prázdná strana uprostřed kapitoly nebo
rozdělený rodinný list znamená upravit text nebo `kniha/styl.css`.

## Kontrola před předáním

1. `python3 -I tools/kontrola.py` bez chyb a `CITLIVÉ` vyřešené (`reference/soukromi.md`).
2. HTML z `--bez-pdf` prohledané na žargon; životopisy porovnané s `osoby.py`.
3. PDF prolistované: obsah a rejstřík mají čísla stran (ne `000`), žádné osiřelé nadpisy, žijící jen jménem.
4. Otázky pro rodinu dávají smysl (věky, jména); co nesedí, oprav v datech, ne v PDF.

Výchozí verzi nástroje napsal borisbosiak ve forku [rodokmen v2](https://github.com/borisbosiak/rodokmen-skill)
(MIT); vzhled, sazba, rodinné listy a kapitola pro čtenáře jsou z Rodokmen Matrika.
