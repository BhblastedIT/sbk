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


@pytest.fixture()
def decay(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "xs_l3_decay_k2", ROOT / "tools" / "cross-source" / "xs-l3-decay.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l3_decay_k2"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "DECAY_DIR", tmp_path)
    monkeypatch.setattr(mod, "STATE_FILE", tmp_path / "decay-state.json")
    monkeypatch.setattr(mod, "COOLDOWN_FILE", tmp_path / "cooldown.json")
    monkeypatch.setattr(mod, "alerts_file_for_today", lambda: tmp_path / "alerts-20261204.json")
    return mod


def _avviso(pid, score=1.0):
    return {"person_id": pid, "name": f"Nomefinto {pid}", "tier": "inner", "score": score}


def test_il_secondo_run_del_giorno_non_cancella_gli_avvisi_del_primo(decay, tmp_path):
    decay.save_alerts([_avviso("p_1"), _avviso("p_2")])
    decay.save_alerts([_avviso("p_3")])
    giorno = json.loads((tmp_path / "alerts-20261204.json").read_text())
    assert [a["person_id"] for a in giorno] == ["p_1", "p_2", "p_3"]


def test_lo_stesso_avviso_due_volte_resta_uno_col_valore_nuovo(decay, tmp_path):
    decay.save_alerts([_avviso("p_1", 1.0)])
    decay.save_alerts([_avviso("p_1", 2.0)])
    giorno = json.loads((tmp_path / "alerts-20261204.json").read_text())
    assert giorno == [_avviso("p_1", 2.0)]


def test_gli_avvisi_del_giorno_illeggibili_si_mettono_da_parte(decay, tmp_path):
    (tmp_path / "alerts-20261204.json").write_text('[{"person_id": "p_1", "na')
    decay.save_alerts([_avviso("p_3")])
    assert json.loads((tmp_path / "alerts-20261204.json").read_text()) == [_avviso("p_3")]
    da_parte = list(tmp_path.glob("alerts-20261204.json.illeggibile-*"))
    assert len(da_parte) == 1 and da_parte[0].read_text() == '[{"person_id": "p_1", "na'
    assert sorted(p.name for p in tmp_path.glob("alerts-*.json")) == ["alerts-20261204.json"], (
        "the copy set aside is not read by whoever looks for alerts-*.json"
    )


def test_uno_stato_illeggibile_ferma_lo_stadio_invece_di_ripartire_da_zero(decay, tmp_path):
    (tmp_path / "decay-state.json").write_text('{"p_1": {"baseline": 9.5, "gap')
    with pytest.raises(decay.StatoIlleggibile):
        decay.load_state()
    (tmp_path / "cooldown.json").write_text("[1, 2]")
    with pytest.raises(decay.StatoIlleggibile):
        decay.load_cooldowns()


def test_senza_stato_si_parte_vuoti(decay):
    assert decay.load_state() == {} and decay.load_cooldowns() == {}


def test_il_main_esce_rosso_e_non_scrive_niente_se_lo_stato_non_si_legge(
    decay, tmp_path, monkeypatch
):
    (tmp_path / "decay-state.json").write_text('{"p_1": {"baseline": 9.5, "gap')
    monkeypatch.setattr(decay, "SBKData", lambda: object())

    def analisi(**_k):
        decay.load_state()

    monkeypatch.setattr(decay, "run_decay_analysis", analisi)
    monkeypatch.setattr(sys, "argv", ["xs-l3-decay.py"])
    assert decay.main() == 2
    assert (tmp_path / "decay-state.json").read_text() == '{"p_1": {"baseline": 9.5, "gap', (
        "lo stato resta com'era"
    )


def test_stato_e_raffreddamenti_si_scrivono_atomici_con_la_copia_del_prima(decay, tmp_path):
    decay.save_state({"p_1": {"baseline": 1.0}})
    decay.save_state({"p_1": {"baseline": 2.0}})
    assert json.loads((tmp_path / "decay-state.json").read_text()) == {"p_1": {"baseline": 2.0}}
    copie = list((tmp_path / ".backup").glob("decay-state.json.*"))
    assert copie and json.loads(copie[0].read_text()) == {"p_1": {"baseline": 1.0}}
    decay.save_cooldowns({"p_1": "2026-12-04"})
    decay.save_cooldowns({"p_1": "2026-12-05"})
    assert list((tmp_path / ".backup").glob("cooldown.json.*"))
