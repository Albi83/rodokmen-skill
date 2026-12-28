# Rodokmen – návrh třetího režimu Stromu

## Rozdělení
Vývod = předci; Rozrod = potomci a jejich partnerské svazky; Rodokmen = interaktivní rodinné okolí. Tato etapa následuje až po schválení Rozrodu. Nejde o požadavek implementovat třetí režim v PR #6.

## Chování
- Třetí přepínač na stránce Strom vedle Vývodu a Rozrodu.
- Libovolná výchozí osoba. Přepnutí režimu zachovává výběr.
- Předci nahoře, potomci dole, sourozenci a partneři vedle sebe; sourozenci podle narození a partneři chronologicky jako v Rozrodu.
- Výchozí pohled: nejbližší rodinné okolí, nikoli celý propojený graf. Přesný počáteční rozsah ověřit v prototypu.
- Samostatné malé značky u karet pro otevření známých skrytých předků, sourozenců nebo potomků. Otevření větve předků partnera může sbalit dosud otevřenou konkurenční větev, ale zachová společnou rodinu, výchozí osobu a orientaci na plátně.
- Výběr staršího předka zpřístupní jeho další potomkové větve (tety, strýce, bratrance, sestřenice a vzdálenější příbuzné). Zobrazovat pouze podložené vazby.
- Značka rozbalení není totéž co kliknutí na kartu: karta mění výchozí osobu, druhé kliknutí otevírá detail podle dosavadního chování.
- Plátno přes dostupnou šířku, posun tažením myši, zoom, vystředění, celý strom, mobilní gesta. Nezaměňovat tažení plátna s přesouváním osob.
- Stejná komponenta karet, pevná šířka, rodové barvy, typografie a význam spojnic jako ve Vývodu/Rozrodu. Žádné nové barvy podle pohlaví.
- Společný datový základ; oddělené algoritmy výběru a rozložení pro jednotlivé režimy. Ošetřit cykly, opakované předky a kolize karet. Nezavádět nový paralelní zdroj genealogických dat.

## Akceptace prototypu
- Přepnutí mezi větví předků jednoho a druhého partnera při zachování společných dětí.
- Výběr prarodiče a rozbalení jeho dalších potomků, včetně ženských větví.
- Rozbalení historických bočních větví, pokud jsou evidovány; jasně odlišit chybějící data od skrytých větví.
- Více partnerských vztahů, bezdětné svazky, nejisté vazby a správné rodičovství.
- Plynulý pohyb po plátně a čitelnost na Full HD, ultrawide a mobilu.
- Nejprve samostatný návrh/prototyp a vizuální schválení, následně samostatný draft PR. Bez soukromých dat a screenshotů žijících osob na veřejném GitHubu.
