""














from __future__ import annotations

import importlib.util
import random
import sys
from collections import defaultdict
from pathlib import Path

import pytest
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
CS = TOOLS / "cross-source"
for _p in (str(TOOLS), str(CS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


@pytest.fixture(scope="module")
def om():
    spec = importlib.util.spec_from_file_location(
        "xs_l3_shadow_prestazioni", CS / "xs-l3-shadow-extract.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l3_shadow_prestazioni"] = mod
    spec.loader.exec_module(mod)
    return mod


def _raggruppa_come_prima(om, names: list[str], threshold: int = 85) -> dict[str, str]:
    ""
    clusters: list[list[str]] = []
    for name in sorted(names):
        matched_cluster = -1
        best_score = 0
        name_is_abbrev = om._is_abbreviated(name)
        for idx, cluster in enumerate(clusters):
            rep = cluster[0]
            if name_is_abbrev != om._is_abbreviated(rep):
                continue
            score = fuzz.token_sort_ratio(name, rep)
            if score >= threshold and score > best_score:
                best_score = score
                matched_cluster = idx
        if matched_cluster >= 0:
            clusters[matched_cluster].append(name)
        else:
            clusters.append([name])
    mapping: dict[str, str] = {}
    for cluster in clusters:
        freq: dict[str, int] = defaultdict(int)
        for n in cluster:
            freq[n] += 1
        canonical = sorted(freq.keys(), key=lambda x: (-freq[x], -len(x)))[0]
        for n in cluster:
            mapping[n] = canonical
    return mapping


def _nomi_finti(seme: int, quanti: int) -> list[str]:
    ""
    rnd = random.Random(seme)
    sillabe = [
        "ma",
        "ri",
        "lo",
        "ten",
        "sca",
        "bel",
        "dor",
        "vi",
        "no",
        "ga",
        "ru",
        "fio",
        "pe",
        "sel",
    ]

    def parola() -> str:
        return "".join(rnd.choice(sillabe) for _ in range(rnd.randint(2, 4)))

    base = [f"{parola()} {parola()}" for _ in range(quanti // 4)]
    nomi = set(base)
    for b in base:
        nome, cognome = b.split()
        nomi.add(f"{cognome} {nome}")
        i = rnd.randrange(len(cognome))
        nomi.add(f"{nome} {cognome[:i]}{rnd.choice('aeiou')}{cognome[i + 1 :]}")
        nomi.add(f"{nome} {cognome[0]}")
        nomi.add(f"{nome[0]}. {cognome}")
        nomi.add(nome)
    return sorted(nomi)


@pytest.mark.parametrize("seme", [1, 2, 3])
def test_raggruppamento_uguale_al_ciclo_di_prima(om, seme):
    nomi = _nomi_finti(seme, 800)
    assert om.fuzzy_cluster_names(nomi, threshold=85) == _raggruppa_come_prima(om, nomi, 85)


def test_pari_merito_vince_il_gruppo_nato_prima(om):


    nomi = ["abcde fghij", "abcde fghiz", "abcde fghiy"]
    assert om.fuzzy_cluster_names(nomi, threshold=95) == _raggruppa_come_prima(om, nomi, 95)
    nomi = ["aaaa bbbb", "aaaa bbbc", "aaaa bbbd", "aaaa bbbe"]
    for soglia in (80, 85, 90):
        assert om.fuzzy_cluster_names(nomi, threshold=soglia) == _raggruppa_come_prima(
            om, nomi, soglia
        )


def test_abbreviati_restano_a_parte(om):
    nomi = ["antonio m", "antonio mo", "a. rossi", "anna rossi"]
    mappa = om.fuzzy_cluster_names(nomi, threshold=85)
    assert mappa == _raggruppa_come_prima(om, nomi, 85)
    assert mappa["antonio m"] != mappa["antonio mo"] or om._is_abbreviated("antonio mo")


def _filtra_come_prima(shadows, known_names):
    known_multi = [n for n in known_names if 1 < len(n.split()) <= 3]
    tenute = []
    for s in shadows:
        cn = s["canonical_name"]
        parts = cn.split()
        if 2 <= len(parts) <= 3 and any(fuzz.token_sort_ratio(cn, k) >= 90 for k in known_multi):
            continue
        tenute.append(s)
    return tenute


@pytest.mark.parametrize("seme", [4, 5])
def test_filtro_contatti_noti_uguale(om, seme, monkeypatch):
    monkeypatch.setattr(om, "NICKNAME_ALIASES", {}, raising=False)
    nomi = _nomi_finti(seme, 600)
    rnd = random.Random(seme)
    noti = set(rnd.sample(nomi, len(nomi) // 3))
    ombre = [{"canonical_name": n} for n in nomi if n not in noti]
    tenute = om.filter_known_contacts(ombre, noti, {})
    attese = [s for s in _filtra_come_prima(ombre, noti) if len(s["canonical_name"].split()) != 1]
    attese_tutte = [
        s
        for s in _filtra_come_prima(ombre, noti)
        if not any(
            s["canonical_name"].startswith(a) and len(s["canonical_name"]) <= len(a) + 2 for a in {}
        )
    ]
    assert [s["canonical_name"] for s in tenute] == [s["canonical_name"] for s in attese_tutte]
    assert len(attese) <= len(tenute)
