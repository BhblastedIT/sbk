""






from __future__ import annotations

import json
import sys as _sys  # noqa: E402
from pathlib import Path
from pathlib import Path as _Path  # noqa: E402

import pytest

from tools.plaud.pl_name_index import (
    NameIndex,
    build_index,
    is_composite_name,
    iter_profile_names,
    load_or_build,
    norm_name,
)

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
import casi_veri  # noqa: E402


_V = casi_veri.traduttore("test_pl_name_index")
_SENZA_CASI = pytest.mark.skipif(
    not casi_veri.presenti("test_pl_name_index"),
    reason=f"real cases missing: {casi_veri.percorso('test_pl_name_index')} is not there",
)






def _profile(entity_id: str, canonical: str, aliases: list[str] | None = None, **extra):
    facts = []
    for al in aliases or []:
        facts.append({"attribute": "identity.alias", "value": al, "confidence": 0.9})
    prof = {
        "entity_id": entity_id,
        "entity_type": "person",
        "canonical_name": canonical,
        "facts": facts,
    }
    prof.update(extra)
    return prof


@pytest.fixture
def sample_profiles() -> list[dict]:
    return [
        _profile("person_p1", "Nomeuno Cognomeuno"),

        _profile("person_p2", "Nomeuno Cognomedue"),

        _profile("person_p3", "Nometre Cognometre", aliases=["Nometrino"]),

        _profile("person_p4", "Nomèquattro Cognomequattro"),

        _profile("person_dirty1", "Team (Nomeuno, Cognomeuno)"),

        _profile("person_dirty2", "&r@m"),

        _profile("person_merged", "Fantasma Uno", merged_into="person_p1"),

        _profile("person_dup_a", "Nomecinque Cognomecinque"),
        _profile("person_dup_b", "Nomecinque Cognomecinque"),
    ]







def test_norm_name_lowercase_and_accents():
    assert norm_name("Nomèquattro  Cognomequattro") == "nomequattro cognomequattro"
    assert norm_name("  NOMEUNO   COGNOMEUNO ") == "nomeuno cognomeuno"
    assert norm_name(None) == ""
    assert norm_name("") == ""







@pytest.mark.parametrize(
    "bad",
    [
        "Team (Nomeuno, Cognomeuno)",
        "Nomedue, Nomesei",
        "Nometre, Persona Sei Nomequattro",
        "Nomeuno / Nomesei",
        "Nomedue & Nomesei",
        "Nomeuno and Cognomeuno",
        "Nomeuno e Nomesei",
        "&r@m",
        "&r@m$€#!",
        "r",
        "Legal Team",
        "Gruppo Vendite",
        "",
        "   ",
        None,
    ],
)
def test_is_composite_name_discards_bad(bad):
    assert is_composite_name(bad) is True


@pytest.mark.parametrize(
    "good",
    [
        "Nomeuno Cognomeuno",
        "nometre cognometre",
        "Nomèquattro Cognomequattro",
        "Nomesette-Nomeotto Cognomesette",
        "D'Cognomeuno",
        "Qx",
    ],
)
def test_is_composite_name_keeps_good(good):
    assert is_composite_name(good) is False







def test_iter_profile_names_collects_canonical_and_aliases():
    prof = _profile("person_x", "Nometre Cognometre", aliases=["Nometrino", "N. Cognometre"])
    names = iter_profile_names(prof)
    assert "Nometre Cognometre" in names
    assert "Nometrino" in names
    assert "N. Cognometre" in names







def test_lookup_exact_full_name(sample_profiles):
    idx = build_index(sample_profiles)
    assert idx.lookup("Nomeuno Cognomeuno") == {"person_p1"}


def test_lookup_case_insensitive(sample_profiles):
    idx = build_index(sample_profiles)
    assert idx.lookup("NOMEUNO COGNOMEUNO") == {"person_p1"}
    assert idx.lookup("nomeuno   cognomeuno") == {"person_p1"}


def test_lookup_accent_insensitive(sample_profiles):
    idx = build_index(sample_profiles)

    assert idx.lookup("nomequattro cognomequattro") == {"person_p4"}


def test_lookup_alias(sample_profiles):
    idx = build_index(sample_profiles)

    assert "person_p3" in idx.lookup("Nometrino")
    assert "nometrino" in idx.alias


def test_first_name_returns_set_of_homonyms(sample_profiles):
    idx = build_index(sample_profiles)
    omonimi = idx.lookup_first("Nomeuno")
    assert omonimi == {"person_p1", "person_p2"}


def test_full_name_homonymy_is_a_set(sample_profiles):
    idx = build_index(sample_profiles)

    assert idx.lookup("Nomecinque Cognomecinque") == {"person_dup_a", "person_dup_b"}


def test_composite_and_dirty_discarded(sample_profiles):
    idx = build_index(sample_profiles)
    assert idx.lookup("Team (Nomeuno, Cognomeuno)") == set()
    assert idx.lookup("&r@m") == set()

    all_ids = idx.entity_ids()
    assert "person_dirty1" not in all_ids
    assert "person_dirty2" not in all_ids


def test_merged_profile_skipped(sample_profiles):
    idx = build_index(sample_profiles)
    assert "person_merged" not in idx.entity_ids()
    assert idx.lookup("Fantasma Uno") == set()


def test_resolve_prefers_full_then_first(sample_profiles):
    idx = build_index(sample_profiles)

    assert idx.resolve("Nomeuno Cognomeuno") == {"person_p1"}

    assert idx.resolve("Nomeuno") == {"person_p1", "person_p2"}

    assert idx.resolve("Zzz Inesistente") == set()


def test_lookup_miss_returns_empty_set(sample_profiles):
    idx = build_index(sample_profiles)
    assert idx.lookup("Nessuno Qui") == set()







def test_index_serialization_roundtrip(sample_profiles):
    idx = build_index(sample_profiles)
    blob = json.dumps(idx.to_dict())
    restored = NameIndex.from_dict(json.loads(blob))
    assert restored.lookup("Nomeuno Cognomeuno") == {"person_p1"}
    assert restored.lookup_first("Nomeuno") == {"person_p1", "person_p2"}
    assert isinstance(restored.full["nomeuno cognomeuno"], set)


def test_load_or_build_writes_and_reuses_cache(tmp_path: Path, sample_profiles):
    person_dir = tmp_path / "person"
    person_dir.mkdir()
    for prof in sample_profiles:
        (person_dir / f"{prof['entity_id']}.json").write_text(json.dumps(prof), encoding="utf-8")
    cache = tmp_path / "cache.json"

    idx = load_or_build(person_dir=person_dir, cache_path=cache)
    assert cache.exists()
    assert idx.lookup("Nomeuno Cognomeuno") == {"person_p1"}



    for f in person_dir.glob("*.json"):
        f.unlink()
    idx2 = load_or_build(person_dir=person_dir, cache_path=cache)
    assert idx2.lookup("Nomeuno Cognomeuno") == {"person_p1"}


    idx3 = load_or_build(person_dir=person_dir, cache_path=cache, force_rebuild=True)
    assert len(idx3) == 0








from sbk_config import DATA_ROOT  # noqa: E402

_REAL_DIR = DATA_ROOT / "knowledge" / "entities" / "person"

_REAL_SAMPLE = {
    _V("person_0000c001"): _V("Persona Uno"),
    _V("person_0000b001"): _V("Persona Caso Tre"),
    _V("person_0000b002"): _V("Persona Due"),
}


@pytest.mark.dato_vero
@pytest.mark.skipif(not _REAL_DIR.exists(), reason="KB store not present on this machine")
@_SENZA_CASI
def test_real_profiles_lookup():
    profiles = []
    for eid in _REAL_SAMPLE:
        path = _REAL_DIR / f"{eid}.json"
        if not path.exists():
            pytest.skip(f"profilo reale {eid} assente")
        profiles.append(json.loads(path.read_text(encoding="utf-8")))

    idx = build_index(profiles)
    for eid, name in _REAL_SAMPLE.items():
        assert eid in idx.lookup(name), f"{name} -> {eid} not resolved"

    assert _V("person_0000c001") in idx.lookup_first(_V("Persona Uno").split()[0])


@pytest.mark.dato_vero
@pytest.mark.skipif(not _REAL_DIR.exists(), reason="KB store not present on this machine")
def test_real_dir_smoke_first_200():


    files = sorted(_REAL_DIR.glob("person_*.json"))[:200]
    profs = []
    for f in files:
        try:
            profs.append(json.loads(f.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    idx = build_index(profs)

    for key in list(idx.full) + list(idx.first):
        assert not is_composite_name(key), f"dirty key in the index: {key!r}"

    assert all(isinstance(v, set) for v in idx.full.values())
