""







from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tools" / "infrastructure"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import sb_livelli as L  # noqa: E402


@pytest.mark.parametrize(
    "rel",
    [
        "events.db.backfill-20261205-033051",
        "events.db.backfill-20261205-033051-wal",
        "events.db.backfill-20261205-033051-shm",
        "events.db.backfill-20261205-033051-1",
        "events.db.prima-del-backfill-20261205-033051",
        "events.db.prima-del-backfill-20261205-033051-wal",
        ".backfill-watermarks.json.backfill-20261205-033051",
        ".backfill-watermarks.json.prima-del-backfill-20261205-033051",
        ".backfill-watermarks.json.avanti-20261205-033051",
        "events.db.bak",
        "events.db.bak.segno.json",
    ],
)
def test_le_copie_accanto_della_rete_di_events_stanno_con_le_copie_di_sicurezza(rel):
    assert L._esito_radice("rq", rel).livello == 3, rel


@pytest.mark.parametrize("rel", ["events.db", ".backfill-watermarks.json"])
def test_il_db_e_il_segno_restano_al_loro_livello(rel):
    assert L._esito_radice("rq", rel).livello == 1, rel
