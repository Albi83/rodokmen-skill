# Specifikace: Rodokmen, třetí režim Stromu

> Stav 29. 12. 2026: **implementováno a vizuálně schváleno**. Dokument popisuje hotovou podobu.

## Rozdělení

Vývod = předci; Rozrod = potomci a jejich partnerské svazky; Rodokmen = rodinné okolí vybrané osoby s rozbalováním větví.
Přepnutí režimu zachovává vybranou osobu. Všechny tři režimy čtou stejný graf osob a svazků; výběr a rozložení má každý vlastní.

## Výběr osob

- Výchozí osobou může být kdokoli. Po otevření jsou vidět partneři, děti, rodiče, sourozenci a prarodiče.
- Malé značky na kartách otevírají další známé příbuzné: ▲ rodiče, ◀▶ sourozence, ▼ partnery a děti. Číslo říká, kolik lidí je skryto. Otevřená větev má značku „−“ a sbalí se i se vším, co z ní vedlo.
- **Rozbalení nikdy nemění výchozí osobu.** Tu mění kliknutí na kartu; druhé kliknutí otevře stránku osoby.
- Počet otevřených větví není omezený, předci obou partnerů mohou být otevření zároveň.
- „Sbalit vše“ vrátí základní okolí téže osoby.
- Každý člověk je nakreslený jednou, blíž k výchozí osobě. Na dalším místě (sňatek příbuzných) je jen odkaz.
- Chybějící rodič je prázdné místo, ne vymyšlená osoba.

## Rozmístění

- Generace jsou vodorovné řady: předci nahoře, potomci dole. Karty mají jednotnou velikost jako ve Vývodu.
- Rodičovský pár je vždy hned vedle sebe a nic se mezi něj nevkládá.
- Sourozenci jdou zleva od nejstaršího; kdo nemá známé narození, je za nimi. Starší sourozenci rodiče stojí před párem, mladší za ním.
- Více svazků jedné osoby jde v pořadí, jak šly po sobě: u rodičů dřívější partner vlevo, pozdější vpravo. Vedle osoby může stát jen jeden partner, k dalším vede oblouk nad kartami.
- Děti visí pod svým svazkem.
- Rodinné bloky se posouvají jako celky tak, aby byly spojnice co nejkratší. Vodorovné spojnice různých svazků neleží na sobě; křížit se mohou.

## Zvýraznění

- Výchozí osoba: vínový rámeček.
- Všichni známí přímí předci po otci i po matce: béžové pozadí, spojnice k nim zlatohnědé a silnější.
- Přímí potomci na cestě od výchozí osoby k referenční osobě webu (`site.root`): stejné béžové pozadí a zlatohnědé spojnice. Referenční osoba se výběrem ve stromu nemění.
  Partner na linii zůstává neutrální, svazek se zvýrazní jen od osoby na linii k uzlu.
- Ostatní příbuzní: neutrální pozadí.
- Po změně výchozí osoby se zvýraznění přepočítá. Proužky rodů, šrafování pravděpodobných osob a čárkování vazeb zůstávají.

## Ovládání

- Posun tažením, přiblížení kolečkem, prsty a tlačítky, „Vystředit“, „Celý výřez“, „Sbalit vše“.
- Rozbalení a sbalení nemění měřítko a karta, u které se klikalo, zůstane na místě. Totéž platí pro tlačítko Zpět.
- Adresa `#rodokmen/<osoba>/<otevřené větve>` jde poslat dál.

## Kód a testy

`lib/rodokmen.js` (výběr), `lib/rodokmen-rozlozeni.js` (souřadnice), `scripts/rodokmen-platno.ts` (vykreslení), `styles/rodokmen.css`.
Testy na vymyšlených osobách: `node --test tests/web/rodokmen.test.mjs`.

## Náměty pro další verzi

- Otevření dalších svazků partnera výchozí osoby (jeho jiní partneři a děti). Dnes na ně Rodokmen neupozorní.
- Společný kód plátna Rozrodu a Rodokmenu; zatím jsou to dvě kopie posunu a přiblížení.
