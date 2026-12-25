"""tools/naslepo.py: obrázky pro nezávislého čtenáře nesmějí prozradit jméno (reference/kontroly.md)."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[2] / "skills" / "rodokmen"
PY = [sys.executable, "-I", "-X", "utf8"]


def run(*a, cwd=None):
    return subprocess.run([*PY, *map(str, a)], capture_output=True, text=True, encoding="utf-8", cwd=cwd)


@pytest.fixture()
def projekt(tmp_path):
    d = tmp_path / "projekt"
    r = run(SKILL / "tools" / "novy_projekt.py", d, "--ukazka")
    assert r.returncode == 0, r.stderr
    return d


def naslepo(d, *a):
    return run(d / "tools" / "naslepo.py", *a, cwd=d)


def test_audit_skryje_jmena_a_neopakuje(projekt):
    k1 = projekt / "pracovni" / "kontrola_1"
    r = naslepo(projekt, k1, "--audit", "1")
    assert r.returncode == 0, r.stderr
    klic = json.loads((k1 / "klic.json").read_text(encoding="utf-8"))
    assert sorted(p.name for p in (k1 / "naslepo").iterdir()) == ["001.jpg", "seznam.md"]
    seznam = (k1 / "naslepo" / "seznam.md").read_text(encoding="utf-8")
    assert not any(k in seznam for k in klic.values())
    assert not re.search("[Nn]ov[áa]k", seznam)
    assert set(json.loads((projekt / "data" / "revize_fronta.json").read_text(encoding="utf-8"))) == set(klic.values())
    assert not (projekt / "data" / "zkontrolovano.json").exists()
    k2 = projekt / "pracovni" / "kontrola_2"
    assert naslepo(projekt, k2, "--audit", "1").returncode == 0
    assert not set(json.loads((k2 / "klic.json").read_text(encoding="utf-8")).values()) & set(klic.values())


def test_neprepise_hotovou_kontrolu_a_odmitne_neznamy_zapis(projekt):
    k = projekt / "pracovni" / "kontrola_1"
    assert naslepo(projekt, k, "--audit", "1").returncode == 0
    r = naslepo(projekt, k, "--audit", "1")
    assert r.returncode != 0 and "zvol jinou složku" in r.stderr
    r = naslepo(projekt, projekt / "web" / "public" / "k", "--audit", "1")
    assert r.returncode != 0 and not (projekt / "web" / "public" / "k").exists()
    r = naslepo(projekt, projekt / "pracovni" / "x", "neexistuje")
    assert r.returncode != 0 and "Neznámé zápisy" in r.stderr
