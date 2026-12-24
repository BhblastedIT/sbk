""










from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_TOOLS_CS = Path(__file__).resolve().parents[2] / "tools" / "cross-source"
if str(_TOOLS_CS) not in sys.path:
    sys.path.insert(0, str(_TOOLS_CS))
if str(_TOOLS_CS.parent) not in sys.path:
    sys.path.insert(0, str(_TOOLS_CS.parent))


_SPEC = importlib.util.spec_from_file_location(
    "xs_l4_reanchor_facts", _TOOLS_CS / "xs-l4-reanchor-facts.py"
)
mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = mod
_SPEC.loader.exec_module(mod)

from knowledge_schema import generate_entity_id  # noqa: E402




def _fact(fact_id, attribute, value, source_file, record_id="", **src_extra):
    src = {
        "source_type": src_extra.get("source_type", "email"),
        "source_file": source_file,
        "record_id": record_id,
        "extracted_at": src_extra.get("extracted_at", "2026-03-01T00:00:00+00:00"),
    }
    return {
        "fact_id": fact_id,
        "entity_id": src_extra.get("entity_id", "x"),
        "entity_type": "person",
        "attribute": attribute,
        "value": value,
        "confidence": src_extra.get("confidence", 0.8),
        "valid_from": None,
        "valid_to": None,
        "created_at": "2026-03-01T00:00:00+00:00",
        "expired_at": None,
        "source": src,
    }


def _build_indices(tmp_path, cm_rows=None, cal_rows=None, deep_rows=None):
    ""
    import pandas as pd

    enriched = tmp_path / "enriched"
    enriched.mkdir(parents=True, exist_ok=True)
    nlp = tmp_path / "l3" / "nlp"
    nlp.mkdir(parents=True, exist_ok=True)

    cm = pd.DataFrame(cm_rows or [], columns=["person_id", "name", "email"])
    cm.to_parquet(enriched / "contacts-merged.parquet")
    cal = pd.DataFrame(cal_rows or [], columns=["name", "email"])
    cal.to_parquet(enriched / "contacts-calendar.parquet")
    deep = pd.DataFrame(deep_rows or [], columns=["fact_id", "subject", "source_date"])
    deep_path = nlp / "deep-facts.parquet"
    deep.to_parquet(deep_path)

    return mod.build_indices(enriched, deep_path)





def test_c2_email_match(tmp_path):
    idx = _build_indices(
        tmp_path,
        cm_rows=[{"person_id": "p_aaa", "name": "Lorpa Ipsmo", "email": "lorpa@x-com.example"}],
    )
    profile = {
        "entity_id": "person_lorpa",
        "canonical_name": "Lorpa Ipsmo",
        "facts": [
            _fact("f1", "contact.email", "lorpa@x-com.example", mod.SF_CONTACTS_MERGED),
            _fact("f2", "communication.email_total", "3", mod.SF_CONTACTS_MERGED),
        ],
    }
    res = mod.reanchor_profile(profile, idx)
    assert res.changed
    for f in profile["facts"]:
        assert f["source"]["record_id"] == "p_aaa"
    assert res.stats.matched["C2"] == 2
    assert sum(res.stats.deferred.values()) == 0


def test_c2_absent_when_no_email_no_name_match(tmp_path):
    idx = _build_indices(
        tmp_path,
        cm_rows=[{"person_id": "p_aaa", "name": "Lorpa Ipsmo", "email": "lorpa@x-com.example"}],
    )
    profile = {
        "entity_id": "person_ghost",
        "canonical_name": "Ghost Unknown",
        "facts": [_fact("f1", "communication.email_total", "1", mod.SF_CONTACTS_MERGED)],
    }
    res = mod.reanchor_profile(profile, idx)
    assert not res.changed
    assert profile["facts"][0]["source"]["record_id"] == ""
    assert res.stats.residual["C2"]["absent"] == 1


def test_c2_ambiguous_a_vs_b(tmp_path):

    idx = _build_indices(
        tmp_path,
        cm_rows=[
            {"person_id": "p_aaa", "name": "Dolfa", "email": "match@x-com.example"},
            {"person_id": "p_bbb", "name": "Collide", "email": "other@x-com.example"},
        ],
    )
    profile = {
        "entity_id": "person_x",
        "canonical_name": "Collide",
        "facts": [
            _fact("f1", "contact.email", "match@x-com.example", mod.SF_CONTACTS_MERGED),
            _fact("f2", "crm.company", "Aziendauno", mod.SF_CONTACTS_MERGED),
        ],
    }
    res = mod.reanchor_profile(profile, idx)
    assert not res.changed
    assert res.stats.residual["C2"]["ambiguous-a-vs-b"] == 2





def test_c5_calendar_email(tmp_path):

    email = "persona.n1@esempio-invalid.example"
    idx = _build_indices(tmp_path, cal_rows=[{"name": "", "email": email}])
    eid = generate_entity_id("person", email)
    profile = {
        "entity_id": eid,
        "canonical_name": eid,
        "facts": [
            _fact(
                "f1", "meeting.total_events", "3", mod.SF_CONTACTS_CALENDAR, source_type="calendar"
            ),
            _fact("f2", "contact.email", email, mod.SF_CONTACTS_CALENDAR, source_type="calendar"),
        ],
    }
    res = mod.reanchor_profile(profile, idx)
    assert res.changed
    for f in profile["facts"]:
        assert f["source"]["record_id"] == email
    assert res.stats.matched["C5"] == 2


def test_c5_residual_when_eid_not_in_calendar(tmp_path):
    idx = _build_indices(tmp_path, cal_rows=[{"name": "", "email": "someone@x-com.example"}])
    profile = {
        "entity_id": "person_notcal",
        "canonical_name": "person_notcal",
        "facts": [
            _fact(
                "f1", "meeting.total_events", "2", mod.SF_CONTACTS_CALENDAR, source_type="calendar"
            )
        ],
    }
    res = mod.reanchor_profile(profile, idx)
    assert not res.changed
    assert profile["facts"][0]["source"]["record_id"] == ""
    assert res.stats.residual["C5"]["absent"] == 1





def test_c3_value_group_observations(tmp_path):
    idx = _build_indices(
        tmp_path,
        deep_rows=[
            {"fact_id": "fb02", "subject": "Nomeuno Ipsumfinto", "source_date": "2005-01-02"},
            {"fact_id": "fa01", "subject": "nomeuno ipsumfinto", "source_date": "2005-01-01"},
            {"fact_id": "fc03", "subject": "Nomeuno Ipsumfinto", "source_date": "2005-01-03"},
        ],
    )
    profile = {
        "entity_id": "person_nomeuno",
        "canonical_name": "Nomeuno Ipsumfinto",
        "facts": [
            _fact(
                "f1",
                "identity.name",
                "Nomeuno Ipsumfinto",
                mod.SF_DEEP_FACTS,
                source_type="deep_facts",
            )
        ],
    }
    res = mod.reanchor_profile(profile, idx)
    assert res.changed
    f = profile["facts"][0]

    assert f["source"]["record_id"] == "fa01"
    obs = f["observations"]
    assert len(obs) == 3
    rids = [o["record_id"] for o in obs]
    assert rids == ["fa01", "fb02", "fc03"]

    by_rid = {o["record_id"]: o for o in obs}
    assert by_rid["fa01"]["valid_from"] == "2005-01-01"
    assert by_rid["fc03"]["valid_from"] == "2005-01-03"
    assert all(o["source_file"] == mod.SF_DEEP_FACTS for o in obs)
    assert all(o["source_type"] == "deep_facts" for o in obs)
    assert res.stats.matched["C3"] == 1


def test_c3_parent_missing(tmp_path):
    idx = _build_indices(
        tmp_path,
        deep_rows=[{"fact_id": "fx", "subject": "Someone Else", "source_date": "2005-01-01"}],
    )
    profile = {
        "entity_id": "person_orphan",
        "canonical_name": "Nobody Here",
        "facts": [
            _fact("f1", "identity.name", "Nobody Here", mod.SF_DEEP_FACTS, source_type="deep_facts")
        ],
    }
    res = mod.reanchor_profile(profile, idx)
    assert not res.changed
    assert profile["facts"][0]["source"]["record_id"] == ""
    assert "observations" not in profile["facts"][0]
    assert res.stats.residual["C3"]["parent-missing"] == 1





def test_guard_does_not_touch_anchored(tmp_path):
    idx = _build_indices(
        tmp_path,
        cm_rows=[{"person_id": "p_aaa", "name": "Lorpa Ipsmo", "email": "lorpa@x-com.example"}],
    )
    profile = {
        "entity_id": "person_lorpa",
        "canonical_name": "Lorpa Ipsmo",
        "facts": [

            _fact(
                "f1",
                "contact.email",
                "lorpa@x-com.example",
                mod.SF_CONTACTS_MERGED,
                record_id="KEEP_ME",
            ),
        ],
    }
    res = mod.reanchor_profile(profile, idx)
    assert not res.changed
    assert profile["facts"][0]["source"]["record_id"] == "KEEP_ME"
    assert sum(res.stats.deanchored.values()) == 0


def test_idempotence_second_pass_zero_delta(tmp_path):
    idx = _build_indices(
        tmp_path,
        cm_rows=[{"person_id": "p_aaa", "name": "Lorpa Ipsmo", "email": "lorpa@x-com.example"}],
    )
    profile = {
        "entity_id": "person_lorpa",
        "canonical_name": "Lorpa Ipsmo",
        "facts": [_fact("f1", "contact.email", "lorpa@x-com.example", mod.SF_CONTACTS_MERGED)],
    }
    r1 = mod.reanchor_profile(profile, idx)
    assert r1.changed
    r2 = mod.reanchor_profile(profile, idx)
    assert not r2.changed
    assert sum(r2.stats.deanchored.values()) == 0


def test_deferred_typed_and_invariant(tmp_path):
    idx = _build_indices(tmp_path)
    profile = {
        "entity_id": "person_rel",
        "canonical_name": "Rel Person",
        "facts": [
            _fact("f1", "relationship.works_with", "AZ1", mod.SF_RELATIONSHIP, source_type="email"),
            _fact(
                "f2",
                "deep.financial.salary",
                "salary: 1",
                mod.SF_DEEP_FACTS,
                source_type="deep_facts",
            ),
            _fact(
                "f3", "identity.name", "x", "sbk/network/network/foo.md", source_type="manual"
            ),
        ],
    }
    res = mod.reanchor_profile(profile, idx)
    assert not res.changed
    assert res.stats.deferred["relationship-deferred"] == 1
    assert res.stats.deferred["deep-nonidentity-deferred"] == 1
    assert res.stats.deferred["other-deferred"] == 1

    de = sum(res.stats.deanchored.values())
    ma = sum(res.stats.matched.values())
    rs = sum(sum(c.values()) for c in res.stats.residual.values())
    dd = sum(res.stats.deferred.values())
    assert de == ma + rs + dd
    assert de - (ma + rs + dd) == 0
