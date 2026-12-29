# Specifikace: úplný Rozrod

> Stav 29. 12. 2026: **implementováno a vizuálně schváleno** (PR #6). Kde se hotová podoba od zadání liší, platí oddíl „Skutečná implementace“.

## Skutečná implementace

- Zobrazuje se 5 generací včetně výchozí osoby; hlubší potomci se ukážou po kliknutí na osobu.
- Karta má pevnou šířku i výšku. Krátký strom se při otevření ukáže celý, sám se zmenší nejvýš na 85 %; širší se posouvá.
- Víc svazků jedné osoby je očíslovaných, stejné číslo má uzel i popisek partnera. Svazek, u kterého data neuvádějí druh, má vlastní (čerchovanou) čáru a popisek „druh svazku neuveden“.
- Osoba, která je v rozrodu podruhé (sňatek příbuzných), má na druhém místě jen odkaz.
- Příbuzné zapsané jen v poznámkách převezme graf jen tehdy, když je text jednoznačně označuje za sourozence dítěte v linii. Ostatní vypíše pod stromem jako nezařazené.
- Data: `lib/rozrod-graf.js` (osoby a svazky z dat webu a z `data/rodiny.json`), generace a popisky `lib/rozrod.js`, souřadnice `lib/rozrod-rozlozeni.js`, plátno `scripts/rozrod-platno.ts`. Testy `tests/web/rozrod.test.mjs`.

## Cíl a rozsah

Přepracovat režim **Rozrod** na stránce Strom jako úplný rozrod vybrané osoby v mužské i ženské linii. Zachovat stávající **Vývod** beze změny. Kombinovaný režim **Rodokmen** (předci i potomci s rozbalováním větví) popisuje `specifikace-rodokmenu.md`.

## Výchozí osoba a generace

- Výchozí osobou může být libovolná osoba.
- Výchozí osoba je 1. generace; zobrazit všechny známé potomky po mužské i ženské linii.
- První verze má standardně zobrazit 4–5 generací.
- Rodiče a sourozenci výchozí osoby do jejího rozrodu nepatří.
- Manželé a partneři výchozí osoby i potomků se zobrazují, i když nejsou pokrevními potomky.
- Kliknutím na osobu se tato osoba stane novou výchozí osobou; navigace odpovídá Vývodu.

## Řazení

- Sourozenci v jedné rodině zleva doprava podle data narození, od nejstaršího po nejmladšího.
- Partner/manžel bezprostředně za osobou, ke které patří.
- Více partnerů jedné osoby v chronologickém pořadí vztahů, pokud jsou data známa.
- Neznámá data se nesmějí domýšlet; použít dostupné pořadí, případně ruční pořadí, podporuje-li je datový model.
- Pořadí sourozenců musí zůstat zachováno i při více partnerech.

## Partnerské vztahy

Osoba a partnerský vztah musí být samostatné entity/uzly. Jedna osoba může mít libovolný počet historických i současných vztahů.

Rozlišovat nezávisle:
- **typ:** manželství / partnerství bez sňatku;
- **stav:** současný / ukončený; u manželství navíc rozvod, pokud je doložen.

Grafika:
- manželství: plná spojnice;
- partnerství bez sňatku: čárkovaná spojnice;
- nejistá vazba: tečkovaná spojnice a výslovné označení nejistoty.

Stav současný/ukončený/rozvedený zobrazit samostatným popiskem. Ukončení vztahu nemaže historickou vazbu ani rodičovství. Bezdětné svazky zůstávají zobrazené.

## Děti a rodičovské svazky

- Dítě se připojuje ke konkrétnímu rodičovskému/partnerskému svazku, nikoliv automaticky přímo k osobě nebo k poslednímu partnerovi.
- Jeden svazek může mít libovolný počet dětí.
- Děti řadit podle data narození.
- Bezdětný svazek zůstane zobrazen bez dětské větve.
- Neznámého druhého rodiče nedoplňovat odhadem.
- Zabránit duplicitnímu vykreslení osoby v jedné větvi.

### Povinný test: tři vztahy jedné osoby

Syntetická testovací osoba má tři vztahy v tomto pořadí:
1. První manželství: rozvedeni, bezdětné.
2. Druhé partnerství bez sňatku: ukončené; mají spolu syna Vítka.
3. Třetí partnerství bez sňatku: současné; bez společných dětí.

Očekávané zobrazení:
- všechny tři partnerky/manželky ve správném pořadí;
- první vztah jako rozvedené bezdětné manželství;
- Vítek připojen výhradně ke druhému svazku;
- třetí vztah jako současné bezdětné partnerství.

Jména a data, která nejsou v genealogických datech doložena, nevymýšlet.

## Karty osob a vizuální identita

- Použít stejnou komponentu, typografii, hierarchii údajů a styl jako ve Vývodu.
- Všechny karty mají stejnou pevnou šířku a jednotnou výšku.
- Zachovat barevné označení rodů; nezavádět barvy podle pohlaví.
- Zobrazovat stejné osobní údaje jako ve Vývodu.
- Výchozí osobu zvýraznit stejně jako ve Vývodu.
- Přímou linii od výchozí osoby k referenční osobě webu (`site.root`) zvýraznit stejně jako v Rodokmenu: béžové karty, silnější zlatohnědé spojnice (`lib/linie.js`).

## Neúplné údaje a nejistota

- Doložená osoba s chybějícím údajem zůstává standardní kartou; chybějící údaj se pouze nezobrazuje.
- Pravděpodobná/neúplně doložená osoba: šrafovaná nebo jemně odlišená karta s výslovným popiskem (např. „pravděpodobná osoba“).
- Nejistá příbuzenská vazba: tečkovaná spojnice a označení nejistoty.
- Samotná absence data není důvodem označit osobu za pravděpodobnou.

## Generace a příbuzenské popisky

Generační označení umístit úplně vlevo a zarovnat s řadou:
1. výchozí osoba;
2. děti;
3. vnoučata;
4. pravnoučata;
5. prapravnoučata.

U potomků zobrazovat vztah vůči aktuální výchozí osobě (syn/dcera, vnuk/vnučka atd.). U partnerů zobrazovat vztah k příslušné osobě (např. manželka syna / partnerka syna), pokud je jednoznačný. Nepoužívat zavádějící pokrevní označení.

## Pracovní plocha a ovládání

- Využít celou dostupnou šířku displeje.
- Zachovat pevnou šířku karet; při nedostatku místa posouvat plátno, karty nesmršťovat.
- Posouvání tažením myši; zoom kolečkem myši i tlačítky.
- Ovládání pro vystředění výchozí osoby a přizpůsobení celého stromu ploše.
- Kliknutí na osobu nastaví novou výchozí osobu; druhé kliknutí otevře detail podle chování Vývodu.
- Na mobilu zachovat posouvání a gesto přiblížení.

## Doplnění po vizuálním náhledu (28. 12. 2026)

- Rozrod zůstává čistě potomkový. Rodiče, sourozenci výchozí osoby a další vedlejší příbuzní se do něj nepřidávají.
- Přidat samostatnou navigaci k doloženému otci/matce výchozí osoby mimo genealogické plátno (např. kompaktní odkazy v hlavičce). Kliknutí nastaví rodiče jako výchozí osobu a zachová režim Rozrod. Je-li znám jen jeden rodič, nabídnout pouze jej. Zachovat také přepnutí do Vývodu se stejnou osobou a historii prohlížeče.
- Osoba bez známých potomků: zobrazit kartu a stručné sdělení „Nejsou evidováni potomci“, nikoli tvrzení, že osoba byla bezdětná. Nevytvářet prázdné generační řady; omezit zbytečnou prázdnou plochu.
- Při otevření krátkého rozrodu zobrazit celý strom, pokud se vejde v běžném měřítku. U širokého stromu zachovat dostupnost obou krajů, funkční Celý strom a Vystředit; nezmenšovat text pod čitelnou mez automaticky.
- Prověřit úplnost potomkových dat včetně bočních větví, historických sourozenců evidovaných pouze v poznámkách a osob mimo přímou linii. Pokud jsou potomky vybrané osoby, patří do jejího rozrodu; pokud nejsou, patří až do Rodokmenu. Nezaměňovat chybějící export za chybějící genealogická data. Nezakládat osoby ani vazby bez podkladů.
- Každá partnerská spojnice vede od příslušné osoby k vlastnímu partnerovi; nesmí vzniknout dojem partnerství mezi partnerkami. Popisek stavu vztahu patří k příslušné spojnici. Děti vycházejí ze správného rodičovského uzlu.

## Technické zásady

- Nejdříve prověřit skutečný datový model manželství, partnerství, rodičovství a časové platnosti.
- Nepřidávat duplicitní osoby ani neodvozovat rodičovství z pouhého pořadí karet.
- Pokud model neumí některý vztah vyjádřit, popsat omezení a navrhnout kompatibilní řešení; formát genealogických dat neměnit bez samostatného zdůvodnění.
- Oddělit genealogickou logiku od algoritmu rozložení.
- Zachovat Vývod i ostatní části webu.
- Prověřit souběh s otevřeným PR #4 (barevná identita) a nepřepsat jeho změny.

## Akceptační testy

- [x] Libovolná výchozí osoba.
- [x] Úplný rozrod po mužské i ženské linii.
- [x] Sourozenci řazeni podle narození zleva doprava.
- [x] Partneři bezprostředně za příslušnou osobou a ve správném pořadí.
- [x] Více historických i současných vztahů jedné osoby.
- [x] Typ vztahu a stav vztahu rozlišeny nezávisle.
- [x] Bezdětné svazky zůstávají zobrazené.
- [x] Vítek připojen výhradně ke druhému partnerskému svazku v povinném testu.
- [x] Neúplné údaje a nejisté vazby graficky rozlišeny.
- [x] Všechny karty mají stejnou pevnou šířku a výšku.
- [x] Generace a příbuzenské vztahy správně vztaženy k výchozí osobě.
- [x] Posouvání, zoom, vystředění a přizpůsobení plochy fungují.
- [x] Ověření 4–5 generací, dlouhých jmen a širokého větvení na Full HD, ultrawide a mobilu.
- [x] Vývod a ostatní části webu beze změny.

- [x] Z osoby bez potomků lze přejít na oba známé rodiče bez změny režimu.
- [x] Přepnutí Vývod/Rozrod zachová vybranou osobu.
- [x] Při výběru společného předka se zobrazí všechny evidované potomkové větve včetně dcer a jejich potomků.
- [x] Krátký rozrod nemá zbytečnou prázdnou plochu; široký lze prohlédnout celý.
- [x] Příbuzní mimo potomkovou linii se nezobrazují.

## Mimo rozsah

- Neměnit genealogická data jen kvůli vizualizaci.
- Neměnit stávající Vývod.
- Neimplementovat zde kombinovaný Rodokmen s rozbalováním předků a potomků; ten bude samostatným úkolem podle dokumentu `specifikace-rodokmenu.md`.

## Před sloučením

- Ověřit build a testy na pracovní kopii se skutečnými daty; soukromá genealogická data ani exporty nevkládat do GitHubu.
- Přiložit screenshoty Full HD, ultrawide a mobilu.
- Vizuálně porovnat karty a ovládání se schváleným Vývodem.
- **Neslučovat do main bez uživatelského vizuálního schválení.** (Schváleno 29. 12. 2026.)
