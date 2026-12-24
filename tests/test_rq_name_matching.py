""






from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd

_CS = Path(__file__).resolve().parents[1] / "tools" / "cross-source"
sys.path.insert(0, str(_CS))
sys.path.insert(0, str(_CS.parent))
_SPEC = importlib.util.spec_from_file_location("rq_name_matching", _CS / "rq_name_matching.py")
nm = importlib.util.module_from_spec(_SPEC)
sys.modules["rq_name_matching"] = nm
_SPEC.loader.exec_module(nm)


def test_rapidfuzz_is_available_and_used():
    assert nm._HAVE_RAPIDFUZZ, "rapidfuzz expected in the environment"


def test_levenshtein_ratio_matches_pure_python():
    pairs = [
        ("nomeaa", "nomebb"),
        ("nomeaz", "personaz"),
        ("", "abc"),
        ("same", "same"),
        ("nomecc", "cognomex"),
        ("nomedd", "nomeee"),
    ]
    for a, b in pairs:
        nm._HAVE_RAPIDFUZZ = True
        fast = nm._levenshtein_ratio(a, b)
        nm._HAVE_RAPIDFUZZ = False
        pure = nm._levenshtein_ratio(a, b)
        nm._HAVE_RAPIDFUZZ = True
        assert abs(fast - pure) < 1e-9, f"{a!r} vs {b!r}: {fast} != {pure}"


def _matcher() -> nm.NameMatcher:
    df = pd.DataFrame(
        {
            "person_id": ["p1", "p2", "p3", "p4"],
            "name": [
                "Personaa Cognomalfa",
                "Personac Cognombeta",
                "Personab Cognomtre",
                "Personad Cognomquattro",
            ],
        }
    )
    return nm.NameMatcher(df=df)


def test_match_exact_and_fuzzy():
    m = _matcher()
    assert m.match("Personaa Cognomalfa").method == "exact"
    assert m.match("Personaa Cognomalfa").person_id == "p1"

    r = m.match("Personaa Cognomalfo")
    assert r.method == "fuzzy"
    assert r.person_id == "p1"

    assert m.match("Zzzqwerty Xyz").method == "unresolved"


def test_rapidfuzz_and_fallback_identical_results():
    m = _matcher()
    names = [
        "Personaa Cognomalfa",
        "Personaa Cognomalfo",
        "personac cognombeta",
        "Cognomex Cognomtre",
        "Personaz Cognomquattro",
        "totally unrelated",
    ]
    for name in names:
        nm._HAVE_RAPIDFUZZ = True
        a = m.match(name)
        nm._HAVE_RAPIDFUZZ = False
        b = m.match(name)
        nm._HAVE_RAPIDFUZZ = True
        assert (a.person_id, a.method) == (b.person_id, b.method), name
