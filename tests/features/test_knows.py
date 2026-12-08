""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_XS = Path(__file__).resolve().parent.parent.parent / "tools" / "cross-source"
if str(_XS.parent) not in sys.path:
    sys.path.insert(0, str(_XS.parent))


def _load():
    for name, fn in [("sbk_config", "../sbk_config.py")]:
        pass
    spec = importlib.util.spec_from_file_location("xs_l2_knows", _XS / "xs-l2-knows.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_knows"] = m
    spec.loader.exec_module(m)
    return m


kn = _load()


def _ep(d: Path, eid: str, participants: list[dict], occ="2026-03-01", etype="meeting"):
    (d / f"{eid}.json").write_text(
        json.dumps(
            {
                "episode_id": eid,
                "episode_type": etype,
                "occurred_at": occ,
                "participants": participants,
                "subjects": ["Deal X"],
            }
        )
    )


def test_knows_only_resolved_participants(tmp_path):
    y = tmp_path / "2026"
    y.mkdir()
    _ep(
        y,
        "ep_1",
        [
            {"person_id": "person_A", "name": "A", "attendance": "spoke", "resolved": True},
            {"person_id": "person_B", "name": "B", "attendance": "attended", "resolved": True},
            {
                "person_id": None,
                "name": "Sconosciuto",
                "attendance": "spoke",
                "resolved": False,
            },
        ],
    )
    _ep(
        y,
        "ep_2",
        [
            {"person_id": "person_A", "name": "A", "attendance": "spoke", "resolved": True},
        ],
    )
    df = kn.build_knows(tmp_path)
    assert len(df) == 3

    assert (df["person_id"] == "person_A").sum() == 2

    assert set(df[df["episode_id"] == "ep_1"]["access_type"]) == {"spoke", "attended"}


def test_knows_dedups_person_episode(tmp_path):
    y = tmp_path / "2026"
    y.mkdir()

    _ep(
        y,
        "ep_1",
        [
            {"person_id": "person_A", "name": "A", "attendance": "spoke", "resolved": True},
            {"person_id": "person_A", "name": "A2", "attendance": "spoke", "resolved": True},
        ],
    )
    df = kn.build_knows(tmp_path)
    assert len(df) == 1
