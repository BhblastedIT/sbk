""






from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CS = ROOT / "tools" / "cross-source"


def _carica(nome: str, percorso: Path):
    if str(percorso.parent) not in sys.path:
        sys.path.insert(0, str(percorso.parent))
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod





def test_blocklist_si_legge_dalla_radice_dei_dati(tmp_path, monkeypatch):
    casa = tmp_path / "casa"
    casa.mkdir()
    radice = tmp_path / "radice"
    (radice / "rq").mkdir(parents=True)
    (radice / "rq" / "non-person-blocklist.json").write_text(
        '{"email_prefixes": ["avvisi@"], "email_suffixes": [], "name_blocklist": [], "domain_blocklist": []}',
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.setenv("SBK_DATA_ROOT", str(radice))
    mod = _carica("rq_scoring_blocklist_ritorno", CS / "rq_scoring_blocklist.py")
    assert mod.load_blocklist()["email_prefixes"] == ["avvisi@"]


def test_blocklist_senza_variabile_resta_nella_casa(tmp_path, monkeypatch):
    casa = tmp_path / "casa"
    (casa / ".sbk-data" / "rq").mkdir(parents=True)
    (casa / ".sbk-data" / "rq" / "non-person-blocklist.json").write_text(
        '{"email_prefixes": ["casa@"], "email_suffixes": [], "name_blocklist": [], "domain_blocklist": []}',
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.delenv("SBK_DATA_ROOT", raising=False)
    mod = _carica("rq_scoring_blocklist_ritorno_casa", CS / "rq_scoring_blocklist.py")
    assert mod.load_blocklist()["email_prefixes"] == ["casa@"], (
        "without the variable the place is the usual one"
    )





def test_audit_entita_senza_tabella_esce_1_con_il_messaggio(tmp_path, monkeypatch, capsys):
    mod = _carica("xs_audit_entities_ritorno", CS / "xs-audit-entities.py")
    monkeypatch.setattr(mod, "ENTITIES_PATH", tmp_path / "nlp" / "entities.parquet")
    monkeypatch.setattr(sys, "argv", ["xs-audit-entities.py"])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert e.value.code == 1
    assert "entities.parquet" in capsys.readouterr().err


def test_audit_entita_risponde_a_help(tmp_path, monkeypatch, capsys):
    mod = _carica("xs_audit_entities_ritorno_aiuto", CS / "xs-audit-entities.py")
    monkeypatch.setattr(mod, "ENTITIES_PATH", tmp_path / "manca.parquet")
    monkeypatch.setattr(sys, "argv", ["xs-audit-entities.py", "--help"])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert e.value.code == 0
    assert "usage" in capsys.readouterr().out





def test_episodi_calendario_senza_cartella_persone(tmp_path, monkeypatch):
    mod = _carica("xs_l2_calendar_episodes_ritorno", CS / "xs-l2-calendar-episodes.py")
    monkeypatch.setattr(mod, "PERSON_DIR", tmp_path / "knowledge" / "entities" / "person")
    assert mod.build_email_index() == ({}, {})


def test_partecipanti_email_senza_persone_ne_episodi(tmp_path, monkeypatch):
    mod = _carica("xs_l2_email_participants_ritorno", CS / "xs-l2-email-participants.py")
    monkeypatch.setattr(mod, "PERSON_DIR", tmp_path / "knowledge" / "entities" / "person")
    monkeypatch.setattr(mod, "EPISODES_DIR", tmp_path / "knowledge" / "episodes")
    monkeypatch.setattr(mod, "EMAILS_DIR", tmp_path / "emails")
    res = mod.enrich(dry_run=True)
    assert res["eps_touched"] == 0
    assert res["files_written"] == 0





def _knows_query(tmp_path, monkeypatch, nome):
    mod = _carica(nome, CS / "xs-l3-knows-query.py")
    monkeypatch.setattr(mod, "EPISODES_DIR", tmp_path / "knowledge" / "episodes")
    monkeypatch.setattr(
        mod, "SUBJECT_INDEX", tmp_path / "knowledge" / "epistemic" / "subject_index.parquet"
    )
    mod._episode_index.cache_clear()
    return mod


def test_indice_subject_al_primo_avvio_nasce_vuoto(tmp_path, monkeypatch):
    import pyarrow.parquet as pq

    mod = _knows_query(tmp_path, monkeypatch, "xs_l3_knows_query_ritorno")
    assert mod.build_subject_index() == 0
    t = pq.read_table(mod.SUBJECT_INDEX)
    assert t.num_rows == 0
    assert t.column_names == ["subject_lower", "episode_ids"]


def test_indice_subject_con_righe_non_si_sovrascrive_col_vuoto(tmp_path, monkeypatch):
    import pyarrow as pa
    import pyarrow.parquet as pq

    mod = _knows_query(tmp_path, monkeypatch, "xs_l3_knows_query_ritorno_guardia")
    mod.SUBJECT_INDEX.parent.mkdir(parents=True)
    pq.write_table(
        pa.Table.from_pylist([{"subject_lower": "riunione finta", "episode_ids": ["ep_1"]}]),
        mod.SUBJECT_INDEX,
    )
    with pytest.raises(RuntimeError):
        mod.build_subject_index()
    assert pq.read_table(mod.SUBJECT_INDEX).num_rows == 1, "the good index stays"





@pytest.mark.parametrize("script", ["xs-manual-knowledge-ingest.py", "xs-util-cleanup-nameless.py"])
def test_script_partono_da_riga_di_comando(script, tmp_path):
    import os
    import subprocess

    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["SBK_DATA_ROOT"] = str(tmp_path)
    r = subprocess.run(
        [sys.executable, str(CS / script), "--help"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr[-500:]
    assert "usage" in r.stdout




PL = ROOT / "tools" / "plaud"


def _radice_e_casa(tmp_path, monkeypatch):
    casa = tmp_path / "casa"
    casa.mkdir()
    radice = tmp_path / "radice"
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.setenv("SBK_DATA_ROOT", str(radice))
    return radice, casa


@pytest.mark.parametrize(
    ("file", "costanti"),
    [
        ("pl_auth_refresh.py", {"WT_OUT": ("secrets", "plaud-wt.json")}),
        (
            "pl_fetch_embeddings.py",
            {"RAW_DIR": ("plaud", "raw"), "OUT_DIR": ("plaud", "embeddings")},
        ),
        ("pl_view_align.py", {"EMB_DIR": ("plaud", "embeddings")}),
        (
            "pl_voice_cluster.py",
            {
                "RAW_DIR": ("plaud", "raw"),
                "EMB_PATH": ("plaud", "embeddings", "speaker-embeddings.json"),
                "OUT_PATH": ("plaud", "embeddings", "voice-clusters.json"),
            },
        ),
        ("pl_write_history.py", {"HISTORY_PATH": ("plaud", "write_history.jsonl")}),
    ],
)
def test_plaud_percorsi_dalla_radice_dei_dati(file, costanti, tmp_path, monkeypatch):
    radice, _casa = _radice_e_casa(tmp_path, monkeypatch)
    mod = _carica(f"ritorno_{file[:-3]}", PL / file)
    for nome, parti in costanti.items():
        assert getattr(mod, nome) == radice.joinpath(*parti), nome


def test_plaud_senza_variabile_restano_nella_casa(tmp_path, monkeypatch):
    casa = tmp_path / "casa"
    casa.mkdir()
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.delenv("SBK_DATA_ROOT", raising=False)
    mod = _carica("ritorno_pl_auth_refresh_casa", PL / "pl_auth_refresh.py")
    atteso = casa / ".sbk-data" / "secrets" / "plaud-wt.json"
    assert atteso == mod.WT_OUT


def test_registro_voci_ripiego_dalla_radice_dei_dati(tmp_path, monkeypatch):
    radice, _casa = _radice_e_casa(tmp_path, monkeypatch)
    monkeypatch.setitem(
        sys.modules, "sbk_config", None
    )
    mod = _carica("ritorno_pl_voice_registry", PL / "pl_voice_registry.py")
    atteso = radice / "plaud" / "raw"
    assert atteso == mod._RAW_DIR


def test_storico_scritture_da_riga_di_comando(tmp_path, monkeypatch):
    import json
    import os
    import subprocess

    radice, casa = _radice_e_casa(tmp_path, monkeypatch)
    (radice / "plaud").mkdir(parents=True)
    voce = {
        "ts": "2026-01-01T00:00:00Z",
        "kind": "enroll",
        "file_id": "fintofile0001",
        "enrolled": ["Voce finta"],
    }
    (radice / "plaud" / "write_history.jsonl").write_text(json.dumps(voce) + "\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update({"HOME": str(casa), "SBK_DATA_ROOT": str(radice)})
    mostra = subprocess.run(
        [sys.executable, str(PL / "pl_write_history.py"), "show"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert mostra.returncode == 0
    assert "fintofile000" in mostra.stdout
    aiuto = subprocess.run(
        [sys.executable, str(PL / "pl_write_history.py"), "--help"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert aiuto.returncode == 0
    assert "usage" in aiuto.stdout





def test_trascrizioni_whatsapp_senza_cartella(tmp_path, monkeypatch):
    mod = _carica("ritorno_wa_inject", ROOT / "tools" / "whatsapp" / "wa-l1-inject-transcripts.py")
    monkeypatch.setattr(mod, "TRANSCRIPTIONS_DIR", tmp_path / "whatsapp" / "transcriptions")
    monkeypatch.setattr(sys, "argv", ["wa-l1-inject-transcripts.py", "--dry-run"])
    assert mod.main() is None
    assert not (tmp_path / "whatsapp").exists(), "writes nothing"
