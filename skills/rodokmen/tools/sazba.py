"""Česká (a slovenská) typografie pro tištěnou knihu (tools/kniha.py) a jiné výstupy určené ke čtení.

typo(text)    -> pevné mezery (jednopísmenné předložky, data, zkratky, jednotky, tisíce, iniciály, symboly * × †),
                 české uvozovky, pomlčka v rozsahu let a čísel, výpustka
inline(text)  -> HTML jednoho odstavce (*kurzíva*, **tučně**) po typografii

Pomlčku uprostřed věty nechává jako „ – “ s pevnou mezerou před ní. S carky=True ji nahradí čárkou (styl, kde se
pomlčky ve větách nepíšou) a nahrazení zapíše do VAROVANI.
"""
import html
import re

NBSP = "\u00a0"
VAROVANI = []

_PREDLOZKY = re.compile(r"(?<![\w.,\-])([ksvzouaiKSVZOUAI]) ")
_DATUM = re.compile(r"\b(\d{1,2})\. ?(\d{1,2})\. ?(\d{4})\b")
_DEN_MESIC = re.compile(r"\b(\d{1,2})\. (ledna|února|března|dubna|května|června|července|srpna|září|října|listopadu"
                        r"|prosince|januára|februára|marca|apríla|mája|júna|júla|augusta|septembra|októbra|novembra"
                        r"|decembra)\b")
_ZKRATKY = re.compile(r"\b(čp|č|sn|fol|str|s|sign|inv|k\. č|kn|sv|odd|r|tzv|súp)\. (?=[\dIVXLC])")
_JEDNOTKY = re.compile(r"(\d) (m|km|ha|%|let|roků|lety|rokov|měsíců|mesiacov|dní|kg|sáhů|jiter|m n\. m\.)(?![\wá-ž])")
_TISICE = re.compile(r"(?<![\d.])(\d{1,3}) (\d{3})(?![\d.])")
_INICIALY = re.compile(r"\b([A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ])\. (?=[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ])")
_ROKY = re.compile(r"\b(1[2-9]\d\d|20\d\d)-(1[2-9]\d\d|20\d\d|\d\d)\b")
_SYMBOLY = re.compile(r"(^|[\s(])([*×†⚭]) ")
_POMLCKA = re.compile(r"\s+[–—]\s+|\s+--?\s+")
_ROZSAH_L = re.compile(r"(\d|\?|\d\))$")
_ROZSAH_P = re.compile(r"^(\d|\?|asi|před|pred|po|kolem|okolo|ca|†|\*)")


def _pomlcky(t, carky):
    t = t.replace("—", "–")
    out, pos = [], 0
    for m in _POMLCKA.finditer(t):
        vlevo, vpravo = t[:m.start()].rstrip(), t[m.end():].lstrip()
        out.append(t[pos:m.start()])
        if _ROZSAH_L.search(vlevo) and _ROZSAH_P.match(vpravo):
            out.append(NBSP + "– ")
        elif carky:
            VAROVANI.append("pomlčka ve větě nahrazena čárkou: …" + t[max(0, m.start() - 30):m.end() + 30] + "…")
            out.append(", ")
        else:
            out.append(NBSP + "– ")
        pos = m.end()
    out.append(t[pos:])
    return "".join(out).replace(", ,", ",")


def _uvozovky(t):
    t = t.replace("“", '"').replace("”", '"') if "„" not in t else t.replace("”", "“")
    out, otevreno = [], False
    for i, ch in enumerate(t):
        if ch == '"':
            pred = t[i - 1] if i else " "
            otevreno = (pred.isspace() or pred in "([{–") if not otevreno else False
            out.append("„" if otevreno else "“")
        else:
            out.append(ch)
    return "".join(out)


def typo(t, carky=False):
    if not t:
        return t
    t = t.replace("...", "…")
    t = _uvozovky(t)
    t = _ROKY.sub(lambda m: m.group(1) + "–" + m.group(2), t)
    t = _pomlcky(t, carky)
    t = _DATUM.sub(lambda m: f"{m.group(1)}.{NBSP}{m.group(2)}.{NBSP}{m.group(3)}", t)
    t = _DEN_MESIC.sub(lambda m: f"{m.group(1)}.{NBSP}{m.group(2)}", t)
    t = _ZKRATKY.sub(lambda m: m.group(1) + "." + NBSP, t)
    t = _JEDNOTKY.sub(lambda m: m.group(1) + NBSP + m.group(2), t)
    t = _TISICE.sub(lambda m: m.group(1) + NBSP + m.group(2), t)
    t = _INICIALY.sub(lambda m: m.group(1) + "." + NBSP, t)
    t = _SYMBOLY.sub(lambda m: m.group(1) + m.group(2) + NBSP, t)
    for _ in range(2):   # „a v lese“: dvě jednopísmenná slova za sebou
        t = _PREDLOZKY.sub(lambda m: m.group(1) + NBSP, t)
    return t


def inline(t, carky=False):
    t = html.escape(typo(t, carky), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?![\s*])(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    return t
