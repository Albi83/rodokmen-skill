#!/usr/bin/env python3
"""Mapa mezer: kolik předků známe v každé generaci po čtvrtinách stromu (otec otce, matka otce, otec matky,
matka matky), hranice výzkumu (známý předek bez rodičů) a díry (chybí rodič známé osoby).

Použití (z kořene projektu): python3 -I tools/mezery.py [--do <generace>]
Řádek „g8 11/32“ znamená: v 8. generaci (pradědečkové prababiček…) známe 11 z 32 předků té čtvrtiny.
Osoby se stavem „unk“ (otec neuveden apod.) se nepočítají.
"""
import os, sys
if sys.argv[1:2] in (["-h"], ["--help"]):
    sys.exit(__doc__.strip())
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ns = {}
exec(open(os.path.join(ROOT, "data", "osoby.py"), encoding="utf-8-sig").read(), ns)
P = {k: v for k, v in ns.get("P", {}).items() if isinstance(k, int)}
SAME = {k: v for k, v in (ns.get("SAME") or {}).items() if isinstance(k, int)}   # sňatek příbuzných: dvě místa, jedna osoba
DO = int(sys.argv[sys.argv.index("--do") + 1]) if "--do" in sys.argv else max((k.bit_length() for k in P), default=4)

ROLE = {4: "otec otce", 5: "matka otce", 6: "otec matky", 7: "matka matky"}


def ctvrt(k):
    while k > 7:
        k //= 2
    return k


def znamy(k):
    return k in P and P[k].get("st") != "unk"


def nazev(q):
    jmeno = (P.get(q) or {}).get("n", "")
    return f"{jmeno.split()[-1] if jmeno else '?'} ({ROLE[q]})"


print("gen   " + "  ".join(f"{nazev(q)[:22]:>22}" for q in ROLE))
for g in range(3, DO + 1):
    lo, hi = 2 ** (g - 1), 2 ** g
    bunky = []
    for q in ROLE:
        ks = [k for k in range(lo, hi) if ctvrt(k) == q]
        bunky.append(f"{sum(map(znamy, ks))}/{len(ks)}")
    print(f"g{g:<4} " + "  ".join(f"{b:>22}" for b in bunky))

print("\nHranice (známý předek, žádný rodič známý):")
for q in ROLE:
    radky = [k for k in sorted(P) if k >= 8 and k not in SAME and ctvrt(k) == q and znamy(k)
             and not (znamy(2 * k) or znamy(2 * k + 1))]
    print(f"\n== {nazev(q)}: {len(radky)}")
    for k in radky:
        print(f"  g{k.bit_length():<3}{k:>6}  {P[k].get('n', '')[:38]:<38} {str(P[k].get('y', ''))[:16]:<16} {P[k].get('st')}")

print("\nDíry (známá osoba, chybí jen jeden rodič):")
for k in sorted(P):
    if k >= 4 and k not in SAME and znamy(k) and znamy(2 * k) != znamy(2 * k + 1):
        chybi = 2 * k if not znamy(2 * k) else 2 * k + 1
        print(f"  {nazev(ctvrt(k))[:24]:<24} chybí {chybi:>5} ({'otec' if chybi % 2 == 0 else 'matka'} osoby {k} {P[k].get('n', '')[:30]})")
