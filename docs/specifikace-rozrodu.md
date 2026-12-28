# Specifikace: úplný Rozrod

> Implementační zadání schválené v projektu Rodokmen. Tato specifikace popisuje cílové chování; sama o sobě neznamená, že je funkce již implementována.

## Cíl a rozsah

Přepracovat režim **Rozrod** na stránce Strom jako úplný rozrod vybrané osoby v mužské i ženské linii. Zachovat stávající **Vývod** beze změny. Kombinovaný režim **Rodokmen** (předci i potomci s rozbalováním větví, inspirovaný MyHeritage) je samostatná navazující etapa.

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

- [ ] Libovolná výchozí osoba.
- [ ] Úplný rozrod po mužské i ženské linii.
- [ ] Sourozenci řazeni podle narození zleva doprava.
- [ ] Partneři bezprostředně za příslušnou osobou a ve správném pořadí.
- [ ] Více historických i současných vztahů jedné osoby.
- [ ] Typ vztahu a stav vztahu rozlišeny nezávisle.
- [ ] Bezdětné svazky zůstávají zobrazené.
- [ ] Vítek připojen výhradně ke druhému partnerskému svazku v povinném testu.
- [ ] Neúplné údaje a nejisté vazby graficky rozlišeny.
- [ ] Všechny karty mají stejnou pevnou šířku a výšku.
- [ ] Generace a příbuzenské vztahy správně vztaženy k výchozí osobě.
- [ ] Posouvání, zoom, vystředění a přizpůsobení plochy fungují.
- [ ] Ověření 4–5 generací, dlouhých jmen a širokého větvení na Full HD, ultrawide a mobilu.
- [ ] Vývod a ostatní části webu beze změny.

- [ ] Z osoby bez potomků lze přejít na oba známé rodiče bez změny režimu.
- [ ] Přepnutí Vývod/Rozrod zachová vybranou osobu.
- [ ] Při výběru společného předka se zobrazí všechny evidované potomkové větve včetně dcer a jejich potomků.
- [ ] Krátký rozrod nemá zbytečnou prázdnou plochu; široký lze prohlédnout celý.
- [ ] Příbuzní mimo potomkovou linii se nezobrazují.

## Mimo rozsah

- Neměnit genealogická data jen kvůli vizualizaci.
- Neměnit stávající Vývod.
- Neimplementovat zde kombinovaný Rodokmen s rozbalováním předků a potomků; ten bude samostatným úkolem podle dokumentu `specifikace-rodokmenu.md`.

## Před sloučením

- Ověřit build a testy na pracovní kopii se skutečnými daty; soukromá genealogická data ani exporty nevkládat do GitHubu.
- Přiložit screenshoty Full HD, ultrawide a mobilu.
- Vizuálně porovnat karty a ovládání se schváleným Vývodem.
- **Neslučovat do main bez uživatelského vizuálního schválení.**
