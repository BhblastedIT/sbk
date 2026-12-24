""






from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def app(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "sb_app_memo", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_memo"] = mod
    spec.loader.exec_module(mod)
    memo = tmp_path / "voice-memos"
    (memo / "transcripts").mkdir(parents=True)
    monkeypatch.setattr(mod.sbk_config, "VOICE_MEMOS_DIR", memo)
    monkeypatch.setattr(mod.sbk_config, "VOICE_MEMOS_TRANSCRIPTS_DIR", memo / "transcripts")
    system = tmp_path / "system"
    system.mkdir()
    monkeypatch.setattr(mod, "SYSTEM", system)
    monkeypatch.setattr(mod, "FONTI_RUNS", system / "secondbrain-app-fonti.jsonl")
    monkeypatch.setattr(mod, "_lock_fonte_app", lambda sid: system / f"{sid}.lock")
    monkeypatch.setattr(mod, "_cartella_scarico", lambda sid, adesso: tmp_path / "scarichi" / sid)
    import sbk_resources

    monkeypatch.setattr(sbk_resources, "pressure", lambda: SimpleNamespace(seg_ratio=0.3))
    return mod


def _memo(app, *nomi, trascritti=()):
    cartella = app.sbk_config.VOICE_MEMOS_DIR
    for n in nomi:
        (cartella / f"{n}.m4a").write_bytes(b"audio")
    for n in trascritti:
        (cartella / "transcripts" / f"{n}.json").write_text("{}", encoding="utf-8")


def test_conta_solo_i_memo_senza_trascrizione(app):
    _memo(
        app,
        "Audio Clip (2026-01-21 14_43_19)",
        "Nota per Nomeuno",
        trascritti=("audio-clip-2026-01-21-14-43-19",),
    )
    assert app._memo_da_trascrivere() == 1


def test_senza_memo_nuovi_non_parte(app, monkeypatch):
    monkeypatch.setattr(app.subprocess, "Popen", lambda *a, **k: pytest.fail("non doveva partire"))
    assert app.cmd_trascrivi_memo() == {"ok": False, "errore": "Non ci sono memo da trascrivere."}


def test_con_il_mac_sotto_pressione_non_parte(app, monkeypatch):
    import sbk_resources

    _memo(app, "Nota per Nomeuno")
    monkeypatch.setattr(sbk_resources, "pressure", lambda: SimpleNamespace(seg_ratio=0.9))
    monkeypatch.setattr(app.subprocess, "Popen", lambda *a, **k: pytest.fail("non doveva partire"))
    out = app.cmd_trascrivi_memo()
    assert out["ok"] is False and "memoria libera" in out["errore"]


def test_parte_staccata_con_il_custode_e_si_scrive_nel_registro(app, monkeypatch):
    _memo(app, "Nota per Nomeuno", "Idea per il blog")
    lanciati = []

    def finto_popen(argv, **kw):
        lanciati.append((argv, kw))
        return SimpleNamespace(pid=4242)

    monkeypatch.setattr(app.subprocess, "Popen", finto_popen)
    out = app.cmd_trascrivi_memo()
    assert out["ok"] is True and out["nome"] == "Memo vocali, la trascrizione"
    argv, kw = lanciati[0]
    assert argv[1] == str(app.SB_RUN)
    assert argv[-1] == "tools/voice-memos/vm-l0-transcribe.py"
    assert kw["start_new_session"] is True
    voce = json.loads(app.FONTI_RUNS.read_text(encoding="utf-8").splitlines()[-1])
    assert voce["sorgente"] == "voicememos" and voce["etichetta"] == "trascrizione-memo"


def test_finita_si_chiama_trascrizione_e_dice_trascritti(app, monkeypatch):
    log = app.SYSTEM / "t.log"
    log.write_text("", encoding="utf-8")
    voce = {
        "run_id": "20261023-150000-trascrizione-memo",
        "sorgente": "voicememos",
        "etichetta": "trascrizione-memo",
        "log": str(log),
        "cartella": str(app.SYSTEM),
        "inizio": "2026-10-23T15:00:00",
        "fine": "2026-10-23T15:04:00",
        "rc": 0,
    }
    app.FONTI_RUNS.write_text(json.dumps(voce) + "\n", encoding="utf-8")
    monkeypatch.setattr(app, "_vivo_scarico", lambda d: False)
    d = app._scarichi_soli()[-1]
    assert d["nome"] == "Memo vocali, la trascrizione"
    assert d["esito"] == "ok" and d["frase"] == "trascritti"
