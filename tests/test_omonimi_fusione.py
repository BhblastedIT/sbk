""



from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "cross-source"))

from entity_dedup_index import EntityDedupIndex  # noqa: E402


def _profilo(d: Path, eid: str, nome: str, fatti: list[dict], created: str) -> None:
    for f in fatti:
        f.setdefault("entity_id", eid)
        f.setdefault("confidence", 0.9)
    (d / f"{eid}.json").write_text(
        json.dumps(
            {
                "entity_id": eid,
                "entity_type": "person",
                "canonical_name": nome,
                "facts": fatti,
                "created_at": created,
            }
        )
    )


def test_indice_a_parita_di_nome_vince_la_chiave_forte(tmp_path):
    person = tmp_path / "person"
    person.mkdir()

    _profilo(
        person,
        "person_aaaa0001",
        "Nomeoma Cognomeoma",
        [{"attribute": "identity.name", "value": "Nomeoma Cognomeoma, AZ1"}],
        "2001-03-01T00:00:00+00:00",
    )
    _profilo(
        person,
        "person_zzzz0002",
        "Nomeoma Cognomeoma",
        [
            {"attribute": "identity.name", "value": "Nomeoma Cognomeoma"},
            {"attribute": "contact.email", "value": "nomeoma.cognomeoma@example.com"},
        ],
        "2001-02-01T00:00:00+00:00",
    )
    idx = EntityDedupIndex(entities_dir=person)
    hit = idx.find_existing_entity("Nomeoma Cognomeoma")
    assert hit and hit[0] == "person_zzzz0002", hit


def test_indice_senza_chiavi_vince_il_piu_ricco_poi_il_piu_vecchio(tmp_path):
    person = tmp_path / "person"
    person.mkdir()
    _profilo(
        person,
        "person_a",
        "Nomeomf Cognomeomf",
        [{"attribute": "identity.name", "value": "x"}],
        "2001-01-01T00:00:00+00:00",
    )
    _profilo(
        person,
        "person_b",
        "Nomeomf Cognomeomf",
        [
            {"attribute": "identity.name", "value": "x"},
            {"attribute": "relationship.offer", "value": "y"},
        ],
        "2001-03-01T00:00:00+00:00",
    )
    idx = EntityDedupIndex(entities_dir=person)
    assert idx.find_existing_entity("Nomeomf Cognomeomf")[0] == "person_b"


@pytest.fixture()
def l403(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "l4_03", ROOT / "tools" / "cross-source" / "l4-03-exact-dedup.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    person = tmp_path / "entities" / "person"
    person.mkdir(parents=True)
    (tmp_path / "facts" / "person").mkdir(parents=True)
    monkeypatch.setattr(mod, "PERSON_DIR", person)
    monkeypatch.setattr(mod, "FACTS_PERSON_DIR", tmp_path / "facts" / "person")
    monkeypatch.setattr(mod, "ARCHIVE_DIR", tmp_path / "archive" / "deduped")
    return mod, person


def test_l403_canonico_e_chi_ha_la_chiave_coerente(l403):
    mod, person = l403

    _profilo(
        person,
        "person_guscio01",
        "Nomeomd Cognomeomd",
        [{"attribute": f"relationship.x{i}", "value": f"v{i}"} for i in range(6)],
        "2001-03-01T00:00:00+00:00",
    )
    _profilo(
        person,
        "person_vero0002",
        "Nomeomd Cognomeomd",
        [
            {"attribute": "contact.email", "value": "nomeomd.cognomeomd@aziendauno-it.example"},
            {"attribute": "identity.classe", "value": "PERSONA"},
        ],
        "2001-02-01T00:00:00+00:00",
    )
    groups, _, pop = mod.scan_exact_duplicates()
    assert pop == 2 and list(groups) == ["nomeomd cognomeomd"]
    assert mod.scegli_canonico(groups["nomeomd cognomeomd"])["entity_id"] == "person_vero0002"


def test_l403_chiavi_disgiunte_non_si_fonde(l403):
    mod, person = l403
    _profilo(
        person,
        "person_x1",
        "Nomeomb Cognomeomb",
        [{"attribute": "contact.email", "value": "nomeomb.cognomeomb@a-it.example"}],
        "2001-01-01T00:00:00+00:00",
    )
    _profilo(
        person,
        "person_x2",
        "Nomeomb Cognomeomb",
        [{"attribute": "contact.email", "value": "nomeomb.cognomeomb@b-it.example"}],
        "2001-01-01T00:00:00+00:00",
    )
    groups, _, _ = mod.scan_exact_duplicates()
    esito = mod.merge_group("nomeomb cognomeomb", groups["nomeomb cognomeomb"], dry_run=True)
    assert esito and esito.get("saltato") == "chiavi_disgiunte"


def test_l403_email_di_altri_non_e_una_chiave(l403):
    mod, person = l403
    _profilo(
        person,
        "person_y1",
        "Nomeome Cognomeome",
        [{"attribute": "contact.email", "value": "persona.n1@esempio-invalid.example"}],
        "2001-01-01T00:00:00+00:00",
    )
    _profilo(
        person,
        "person_y2",
        "Nomeome Cognomeome",
        [{"attribute": "contact.email", "value": "nomeome.cognomeome@x-it.example"}],
        "2001-01-01T00:00:00+00:00",
    )
    groups, _, _ = mod.scan_exact_duplicates()
    e = {x["entity_id"]: x for x in groups["nomeome cognomeome"]}
    assert (
        e["person_y1"]["chiavi"] == set()
        and "persona.n1@esempio-invalid.example" in e["person_y1"]["chiavi_tutte"]
    )
    assert mod.scegli_canonico(groups["nomeome cognomeome"])["entity_id"] == "person_y2"


def test_l403_marcatori_non_migrano_e_il_nome_non_cambia(l403):
    mod, person = l403
    _profilo(
        person,
        "person_v",
        "Nomeomc Cognomeomc",
        [{"attribute": "contact.email", "value": "nomeomc.cognomeomc@x-it.example"}],
        "2001-01-01T00:00:00+00:00",
    )
    _profilo(
        person,
        "person_g",
        "NOMEOMC  COGNOMEOMC",
        [
            {"attribute": "identity.classe", "value": "MENZIONE"},
            {"attribute": "relationship.offer", "value": "z"},
        ],
        "2001-03-01T00:00:00+00:00",
    )
    groups, _, _ = mod.scan_exact_duplicates()
    r = mod.merge_group("nomeomc cognomeomc", groups["nomeomc cognomeomc"], dry_run=False)
    assert r["canonical_id"] == "person_v" and r["merged_ids"] == ["person_g"]
    vivo = json.loads((person / "person_v.json").read_text())
    assert vivo["canonical_name"] == "Nomeomc Cognomeomc"
    attrs = [f["attribute"] for f in vivo["facts"]]
    assert "identity.classe" not in attrs and "relationship.offer" in attrs
    assert not (person / "person_g.json").exists()
    assert (mod.ARCHIVE_DIR / "person_g.json").exists()
