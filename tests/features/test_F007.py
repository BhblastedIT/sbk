""









from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest



_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))




@pytest.fixture()
def guard_env(tmp_path, monkeypatch):
    ""
    checkpoint_dir = tmp_path / "l1-checkpoints"
    checkpoint_dir.mkdir()
    enriched_dir = tmp_path / "enriched"
    enriched_dir.mkdir()
    nlp_dir = tmp_path / "l3" / "nlp"
    nlp_dir.mkdir(parents=True)
    l3_dir = tmp_path / "l3"

    monkeypatch.setattr("sbk_config.L1_CHECKPOINT_DIR", checkpoint_dir)
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    monkeypatch.setattr("sbk_config.ENRICHED_DIR", enriched_dir)
    monkeypatch.setattr("sbk_config.NLP_DIR", nlp_dir)
    monkeypatch.setattr("sbk_config.L3_DIR", l3_dir)
    monkeypatch.setattr("sbk_config.ENTITIES_FILE", nlp_dir / "entities.parquet")
    monkeypatch.setattr(
        "sbk_config.RELATIONSHIP_FACTS_FILE", nlp_dir / "relationship-facts.parquet"
    )

    return {
        "tmp_path": tmp_path,
        "checkpoint_dir": checkpoint_dir,
        "enriched_dir": enriched_dir,
        "nlp_dir": nlp_dir,
        "l3_dir": l3_dir,
    }


























class TestRF01PeopleUniverseGuard:
    def test_people_universe_skip_unchanged(self, guard_env):
        ""
        from sbk_config import check_inputs_changed, save_input_checkpoint


        contacts = guard_env["enriched_dir"] / "contacts-merged.parquet"
        contacts.write_bytes(b"fake parquet data")
        entity_map = guard_env["enriched_dir"] / "entity-map.json"
        entity_map.write_text("{}")
        entities = guard_env["nlp_dir"] / "entities.parquet"
        entities.write_bytes(b"fake entities")

        inputs = [contacts, entity_map, entities]
        save_input_checkpoint("people-universe", inputs)


        assert not check_inputs_changed("people-universe", inputs)

    def test_people_universe_run_on_change(self, guard_env):
        ""
        import time

        from sbk_config import check_inputs_changed, save_input_checkpoint

        contacts = guard_env["enriched_dir"] / "contacts-merged.parquet"
        contacts.write_bytes(b"v1")
        entity_map = guard_env["enriched_dir"] / "entity-map.json"
        entity_map.write_text("{}")
        entities = guard_env["nlp_dir"] / "entities.parquet"
        entities.write_bytes(b"v1")

        inputs = [contacts, entity_map, entities]
        save_input_checkpoint("people-universe", inputs)


        time.sleep(0.05)
        contacts.write_bytes(b"v2 changed content")

        assert check_inputs_changed("people-universe", inputs)

    def test_people_universe_force_flag(self, guard_env):
        ""
        script = _TOOLS_DIR / "cross-source" / "xs-l2-people-universe.py"
        source = script.read_text()
        tree = ast.parse(source)


        found_force = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and node.value == "--force":
                found_force = True
                break
        assert found_force, "xs-l2-people-universe.py must have --force argument"







class TestRF02AnnotateGuard:
    def test_annotate_skip_unchanged(self, guard_env):
        ""
        from sbk_config import check_inputs_changed, save_input_checkpoint

        facts = guard_env["nlp_dir"] / "relationship-facts.parquet"
        facts.write_bytes(b"facts data")

        inputs = [facts]
        save_input_checkpoint("annotate", inputs)

        assert not check_inputs_changed("annotate", inputs)

    def test_annotate_run_on_change(self, guard_env):
        ""
        import time

        from sbk_config import check_inputs_changed, save_input_checkpoint

        facts = guard_env["nlp_dir"] / "relationship-facts.parquet"
        facts.write_bytes(b"v1")

        inputs = [facts]
        save_input_checkpoint("annotate", inputs)

        time.sleep(0.05)
        facts.write_bytes(b"v2 new facts")

        assert check_inputs_changed("annotate", inputs)







class TestRF03FollowupGuard:
    def test_followup_skip_unchanged(self, guard_env):
        ""
        from sbk_config import check_inputs_changed, save_input_checkpoint

        actions = guard_env["nlp_dir"] / "action-items.parquet"
        actions.write_bytes(b"actions")
        facts = guard_env["nlp_dir"] / "relationship-facts.parquet"
        facts.write_bytes(b"facts")

        inputs = [actions, facts]
        save_input_checkpoint("followup", inputs)

        assert not check_inputs_changed("followup", inputs)

    def test_followup_run_on_change(self, guard_env):
        ""
        import time

        from sbk_config import check_inputs_changed, save_input_checkpoint

        actions = guard_env["nlp_dir"] / "action-items.parquet"
        actions.write_bytes(b"v1")
        facts = guard_env["nlp_dir"] / "relationship-facts.parquet"
        facts.write_bytes(b"v1")

        inputs = [actions, facts]
        save_input_checkpoint("followup", inputs)

        time.sleep(0.05)
        actions.write_bytes(b"v2")

        assert check_inputs_changed("followup", inputs)







def _make_transcript(meeting_id: str, utterances: list[dict]) -> dict:
    ""
    return {
        "meeting_id": meeting_id,
        "title": f"Meeting {meeting_id}",
        "date": "2026-01-01",
        "source": "test",
        "utterances": utterances,
    }


def _transcript_fingerprint(transcript: dict) -> str:
    ""
    import hashlib

    text = " ".join(u.get("content", "") for u in transcript.get("utterances", []))
    sample = text[:4000]
    return hashlib.sha256(sample.encode("utf-8")).hexdigest()[:16]


class TestRF05NERFingerprint:
    def test_ner_new_doc_processed(self, tmp_path):
        ""
        processed_ids = set()
        content_hashes: dict[str, str] = {}

        t = _make_transcript("m-001", [{"content": "Hello world from the meeting"}])
        fp = _transcript_fingerprint(t)

        should_process = t["meeting_id"] not in processed_ids or fp != content_hashes.get(
            t["meeting_id"]
        )
        assert should_process

    def test_ner_modified_doc_reprocessed(self, tmp_path):
        ""
        t_v1 = _make_transcript("m-002", [{"content": "Version one of the transcript"}])
        fp_v1 = _transcript_fingerprint(t_v1)

        processed_ids = {"m-002"}
        content_hashes = {"m-002": fp_v1}


        t_v2 = _make_transcript("m-002", [{"content": "Completely rewritten transcript v2"}])
        fp_v2 = _transcript_fingerprint(t_v2)

        should_process = t_v2["meeting_id"] not in processed_ids or fp_v2 != content_hashes.get(
            t_v2["meeting_id"]
        )
        assert should_process

    def test_ner_unchanged_doc_skipped(self, tmp_path):
        ""
        t = _make_transcript("m-003", [{"content": "Stable transcript content"}])
        fp = _transcript_fingerprint(t)

        processed_ids = {"m-003"}
        content_hashes = {"m-003": fp}

        should_process = t["meeting_id"] not in processed_ids or fp != content_hashes.get(
            t["meeting_id"]
        )
        assert not should_process

    def test_ner_reprocess_replaces_old(self, tmp_path):
        ""
        import pandas as pd

        old_entities = [
            {
                "entity_text": "Nomefsa",
                "entity_type": "person",
                "meeting_id": "m-004",
                "date": "d1",
            },
            {
                "entity_text": "Nomefsb",
                "entity_type": "person",
                "meeting_id": "m-004",
                "date": "d1",
            },
        ]
        new_entities = [
            {
                "entity_text": "Nomefsa",
                "entity_type": "person",
                "meeting_id": "m-004",
                "date": "d2",
            },
            {
                "entity_text": "Nomefsc",
                "entity_type": "person",
                "meeting_id": "m-004",
                "date": "d2",
            },
        ]

        all_entities = old_entities + new_entities
        df = pd.DataFrame(all_entities)
        df = df.drop_duplicates(subset=["entity_text", "entity_type", "meeting_id"], keep="last")


        nomefsa = df[df["entity_text"] == "Nomefsa"]
        assert len(nomefsa) == 1
        assert nomefsa.iloc[0]["date"] == "d2"


        assert len(df[df["entity_text"] == "Nomefsc"]) == 1


        assert len(df[df["entity_text"] == "Nomefsb"]) == 1
