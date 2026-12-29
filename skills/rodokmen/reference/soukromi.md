# Soukromí, etika a cizí služby

## Žijící lidé
- Na webu jen jméno a rok narození (`note="Žijící – údaje jen základní."`). Žádné adresy, telefony, rodná čísla,
  zdravotní údaje, rozvody, nemanželské děti u žijících či nedávno zemřelých bez souhlasu rodiny.
- **Veřejný web (`--nasazeni`) si chrání data sám** už při výrobě (`tools/soukromi.py`, stejné lhůty má i export do GEDCOM):
  kdo žije nebo to nevíme (bez úmrtí a do 110 let od narození) – předek jen jméno a rok, ostatní vůbec nebo „Žijící osoba“;
  zemřelý před méně než 30 lety jen jméno a roky; jejich fotky a mladé zápisy se nezveřejní a celá jména skrytých lidí se v textech
  nahradí. Neznámý stav není důvod člověka do soukromých dat nezapsat. Výjimku se souhlasem rodiny zapiš do `web.json`
  → `soukromi.povolit` (číslo předka nebo ID z `graf.json`; jen zemřelí).
- Narození ve volném textu („syn Petr, * 1985“) zůstane jen u člověka, který podle dat zemřel; ostatní se samo vynechá.
  Samotná křestní jména žijících stroj nepozná: projdi texty a zapiš náhrady do `web.json` → `soukromi.nahradit`
  (`{"Petra a Evy": "obou dětí"}`). Deník a dotazy jdou na veřejném webu vynechat: `soukromi.vynechat` (`["denik.md", "dotazy.md"]`).
  Místní web se tím nemění. Hlášky `POZOR soukromí` z exportu projdi před nasazením s uživatelem.
- Citlivé věci z nedávné minulosti (sebevraždy, věznění, nemoci) – zeptej se uživatele, jestli a jak je zmínit.
- Matriční údaje starší než lhůty jsou veřejné, ale ohleduplnost platí i pro ně (zbytečně nezesměšňovat).

## Před zveřejněním webu projdi s uživatelem
`python3 -I tools/kontrola.py` hlásí `CITLIVÉ` u textů z posledních ~100 let (sebevražda, nemoc, rozvod, dluhy, nemanželské
dítě…), které jdou na web – v poznámkách osob, ve „Co hledáme“ (`ISSUES`), u bočních příbuzných, v zajímavostech a v příběhu.
Co uživatel na webu schválí, zapiš úryvkem do `web.json` → `citlive_schvaleno` (`web.md`).
Údaje z rodinného stromu (GEDCOM) a od rodiny bývají právě takové – pro výzkum ano, na web jen se souhlasem.
1. Seznam žijících osob na webu a co o nich web říká.
2. Rodinné fotky a dokumenty – souhlasí ti, kdo jsou na nich (nebo jejich rodina)?
3. Přihlašovací otázka a odpověď (`web.json`) – nastavená a dost těžká?
4. Kontakt na webu – chce tam uživatel svůj e-mail?
Teprve pak zveřejni (`npm run nasadit-cloudflare`, kdo má web na Netlify `npm run nasadit` – viz `web.md`).

## Placené a cizí služby (MyHeritage, Ancestry, Geni, FamilySearch)
- Přihlášení, platby a předplatné řeší **jen uživatel**. Zkušební verze se po skončení automaticky platí – připomeň,
  kdy končí a kde ji zrušit.
- **Žádné hromadné procházení ani stahování.** Skutečná zkušenost: automatické stažení ~180 záznamů z MyHeritage vedlo
  k zablokování účtu „kvůli možnému zneužití“ – uprostřed placené zkušební doby. Čti jen jednotlivé záznamy,
  které jsou potřeba, tempem člověka; raději požádej uživatele o export (GEDCOM) nebo o konkrétní stránky.
- Údaje odtud jsou stav `mh` a vždy se ověřují v matrikách.

## Archivní portály
Jsou zdarma a veřejné, ale servery mají omezené síly: stahuj jen snímky, které opravdu čteš, žádné celé svazky naráz,
paralelně maximálně pár požadavků. Citace vždy až na úroveň snímku (aby to šlo zkontrolovat).

## Data v gitu a sdílení
Projekt obsahuje osobní údaje rodiny. Když ho uživatel chce mít na GitHubu, pak **jen jako soukromé (private) repo**.
