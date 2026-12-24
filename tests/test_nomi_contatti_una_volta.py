""







from __future__ import annotations

import math
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tools" / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import xs_l3_common as X  # noqa: E402

pytest.importorskip("rapidfuzz")


def _di_prima(contacts: pd.DataFrame, entity_map: dict, name: str):
    ""
    if not name or not name.strip():
        return None
    name_lower = name.strip().lower()
    name_col = contacts["name"].fillna("").str.lower()
    matches = contacts[name_col == name_lower]
    if not matches.empty:
        return matches.iloc[0].get("person_id")
    for key, entry in entity_map.items():
        if key.startswith("nameonly:"):
            entry_name = entry.get("canonical_name", "").lower()
            if entry_name == name_lower:
                return entry.get("person_id")
    from rapidfuzz import fuzz

    best_score = 0
    best_pid = None
    for _, row in contacts.iterrows():
        contact_name = str(row.get("name", "")).lower()
        if not contact_name:
            continue
        score = fuzz.token_sort_ratio(name_lower, contact_name)
        if score > best_score and score >= 85:
            best_score = score
            best_pid = row.get("person_id")
    if best_pid:
        return best_pid
    if " " not in name_lower and len(name_lower) >= 3:
        first_name_matches = []
        for _, row in contacts.iterrows():
            contact_name = str(row.get("name", "")).lower()
            if not contact_name:
                continue
            parts = contact_name.split()
            if parts and parts[0] == name_lower:
                first_name_matches.append(row.get("person_id"))
        if len(first_name_matches) == 1:
            return first_name_matches[0]
    return None


def _contatti() -> pd.DataFrame:
    righe = [
        ("Alfa Bianchi", "p01"),
        ("alfa bianchi", "p02"),
        ("Beta Rossi", "p03"),
        (
            "Rossi Beta",
            "p04",
        ),
        ("Gamma Verdi Neri", "p05"),
        ("Delta", "p06"),
        ("Epsilon Uno", "p07"),
        ("Epsilon Due", "p08"),
        ("Zeta Solitario", "p09"),
        ("", "p10"),
        (None, "p11"),
        (float("nan"), "p12"),
        ("Eta Senzapersona", None),
        ("Theta Lungo Nome Composto", "p14"),
        ("Iota  Con  Spazi", "p15"),
        ("Kappa\tTab", "p16"),
        ("Lambda Mu", "p17"),
        ("Lambda Nu", "p18"),
        ("Omicron", "p19"),
        ("Omicron", "p20"),
    ]
    return pd.DataFrame(
        {
            "name": [r[0] for r in righe],
            "person_id": [r[1] for r in righe],
            "altro": list(range(len(righe))),
        }
    )


MAPPA = {
    "nameonly:sigma": {"canonical_name": "Sigma Mappa", "person_id": "m01"},
    "nameonly:sigma-2": {"canonical_name": "sigma mappa", "person_id": "m02"},
    "email:qualcuno": {"canonical_name": "Tau Email", "person_id": "m03"},
}

NOMI = [
    "",
    "   ",
    "Alfa Bianchi",
    "ALFA BIANCHI",
    " alfa bianchi ",
    "Bianchi Alfa",
    "Beta Rossi",
    "Rossi Beta",
    "Beta Ross",
    "Rosi Beta",
    "Gamma Verdi",
    "Gamma Verdi Neri",
    "Neri Verdi Gamma",
    "Delta",
    "delta",
    "Delt",
    "Epsilon",
    "Epsilon Uno",
    "Epsilon Tre",
    "Zeta",
    "zeta",
    "Zet",
    "Ze",
    "Eta",
    "Eta Senzapersona",
    "Eta Senzaperson",
    "Theta",
    "Theta Lungo Nome",
    "Iota",
    "Iota Con Spazi",
    "Kappa",
    "Kappa Tab",
    "Lambda",
    "Lambda Mu",
    "Lambda M",
    "Omicron",
    "omicro",
    "Sigma Mappa",
    "sigma mappa",
    "Sigma",
    "Tau Email",
    "nan",
    "none",
    "Nessuno Cosi",
    "Xyz",
    "a\tb",
]


def _uguali(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return type(a) is type(b) and a == b


def _dati(contatti: pd.DataFrame, mappa: dict | None = None):
    d = X.SBKData()

    d.__dict__["contacts"] = contatti
    d.__dict__["entity_map"] = MAPPA if mappa is None else mappa
    return d


@pytest.mark.parametrize("nome", NOMI)
def test_stessa_persona_di_prima(nome):
    contatti = _contatti()
    d = _dati(contatti)
    assert _uguali(d.resolve_person_by_name(nome), _di_prima(contatti, MAPPA, nome)), repr(nome)


def test_i_casi_scomodi_ci_sono_davvero():
    ""
    contatti = _contatti()
    d = _dati(contatti)
    assert d.resolve_person_by_name("ALFA BIANCHI") == "p01"
    assert d.resolve_person_by_name("Sigma Mappa") == "m01"
    assert d.resolve_person_by_name("Neri Verdi Gamma") == "p05"
    assert d.resolve_person_by_name("Zeta") == "p09"
    assert d.resolve_person_by_name("Epsilon") is None
    assert d.resolve_person_by_name("Nessuno Cosi") is None


def test_la_tabella_si_scorre_una_volta(monkeypatch):
    contatti = _contatti()
    d = _dati(contatti)
    giri = {"n": 0}
    vera = pd.DataFrame.iterrows

    def contata(self):
        giri["n"] += 1
        return vera(self)

    monkeypatch.setattr(pd.DataFrame, "iterrows", contata)
    for nome in ("Nessuno Cosi", "Xyz", "Zeta", "Epsilon", "Beta Ross", "Altro Ancora"):
        d.resolve_person_by_name(nome)
    assert giri["n"] == 1


def test_una_tabella_nuova_si_rilegge():
    ""
    d = _dati(_contatti())
    assert d.resolve_person_by_name("Zeta") == "p09"
    assert d.resolve_person_by_name("Pi Nuovo") is None
    nuova = pd.concat(
        [
            _contatti(),
            pd.DataFrame(
                {
                    "name": ["Pi Nuovo Arrivato", "Zeta Secondo"],
                    "person_id": ["p30", "p31"],
                    "altro": [98, 99],
                }
            ),
        ],
        ignore_index=True,
    )
    d.__dict__["contacts"] = nuova
    assert d.resolve_person_by_name("Pi Nuovo Arrivat") == "p30"
    assert d.resolve_person_by_name("Zeta") is None
    for nome in NOMI:
        assert _uguali(d.resolve_person_by_name(nome), _di_prima(nuova, MAPPA, nome)), repr(nome)
