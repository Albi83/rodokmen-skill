# Výběrové převzetí funkcí z Rodokmen Matrika

Zdroj: https://github.com/lunashirley/rodokmen-matrika (licence MIT, viz původní projekt).
Základ: Albi83/rodokmen-skill, podle předaného ZIPu verze 0.13.1.

## Přeneseno

- `tools/precteno.py` — lokální zjištění již přečtených matričních zápisů.
- `tools/naslepo.py` — anonymní dávka obrazových souborů ke kontrole jiným modelem.
- `tools/kniha.py`, `tools/sazba.py` — generování rodinné knihy ve formě HTML/PDF, s lokálními systémovými fonty jako záložní variantou.
- `tools/kniha_podklady.py`, `tools/stara_mapa.py` — volitelné mapové podklady pro knihu a historické mapy; běží jen po výslovném spuštění, vyžadují síť a ImageMagick.
- `reference/kontroly.md` a `reference/kniha.md` — návody pro nezávislou kontrolu a knihu.
- Rozšíření `tools/novy_projekt.py` — vytváření kostry `kniha/`, pokud je v šabloně.

Vzhled, datový export a vějíř původního webu se **nemění**.

## Omezení a bezpečnost

- `naslepo.py` vytváří `pracovni/.../naslepo/` a neveřejný `klic.json`. Nezávislý čtenář nesmí dostat `klic.json` ani původní metadata.
- Na rozdíl od upstream Matriky tento port zaznamenává **připravené** dávky do `data/revize_fronta.json`, nikoliv jako dokončené kontroly v `data/zkontrolovano.json`. Potvrzení dokončení revize je zvláštní následný krok.
- `naslepo.py` neřeší samo denní automatizaci ani výběr modelu; je to příprava dávky.
- Kniha může potřebovat úpravy podle konkrétních dat, instalovaný prohlížeč pro PDF a volitelná mapová data. Neobsahuje fonty převzaté z Matriky; použije lokálně dostupná písma.
- Historické mapové podklady vyžadují výslovné spuštění `tools/slusne.py tools/kniha_podklady.py` a funkční ImageMagick. Mapové služby jsou externí a nemusejí být vždy dostupné; při běžném sestavení HTML knihy se **nic nestahuje**.
- Do původního repozitáře nebyly převzaty síťové komunitní sdílení, publikovací brána ani nový web.
- Migrace dat na OneDrive **není součástí** tohoto portu.

## Ověření

`python -m pytest tests/precteno/test_precteno.py tests/nastroje/test_naslepo.py -q`

`python tests/kniha/test_kniha.py`

## Další etapa

Samostatně zvážit kontrolní pravidla z `kontrola.py`, genealogické datové rozšíření a cílenou integraci knižního generátoru do konkrétního datasetu. Nepřepisovat celou šablonu webu.

## Výsledky testů v této pracovní verzi

- `test_naslepo.py`: 2 testy prošly.
- Nový `tests/kniha/test_smoke.py`: sestavení demo HTML knihy prošlo; neověřuje PDF ani síťové mapy.
- `test_precteno.py`: cílený výběr 6 testů prošel; celou sadu se v pracovním prostředí nepodařilo dokončit.
- `test_kniha.py`: HTML bylo vygenerováno, několik porovnání původních demonstračních dat selhalo; test skončil chybějící ukázkovou fotografií. Generování PDF do reálné kroniky není ověřeno.
- Syntaktická kontrola Pythonu pro přenesené moduly prošla.

Knihu proto považujte za **experimentální**. Doporučuje se doplnit kompatibilní ukázková data a integraci otestovat na kopii skutečného projektu.
