""







from __future__ import annotations

import importlib.util
import json
import os
import re
from pathlib import Path

import pytest

SCRIPT = Path(
    os.environ.get(
        "PL_L0_SCRIPT", Path(__file__).resolve().parents[2] / "tools/plaud/pl-l0-download.py"
    )
)


def _registrazione(i: int, versione: int = 1) -> dict:
    return {
        "id": f"r{i:04d}",
        "filename": f"Registrazione {i}",
        "duration": 60_000,
        "start_time": 1_792_065_600_000,
        "is_trans": True,
        "scene": 1,
        "version_ms": versione,
        "edit_time": versione,
        "version": versione,
    }


class FintaApi:
    ""

    def __init__(self, registrazioni):
        self.registrazioni = registrazioni

    def __call__(self, path, timeout=30):
        assert path.startswith("/file-app/v4/recordings/all?"), path
        pagina = int(re.search(r"page_size=(\d+)", path).group(1))
        trovato = re.search(r"cursor=(\d+)", path)
        da = int(trovato.group(1)) if trovato else 0
        voci = [
            {
                "file_id": f"of_{r['id']}",
                "name": r["filename"],
                "duration_ms": r["duration"],
                "created_at_show_ms": r["start_time"],
                "version_ms": r["version_ms"],
                "file_transcription_status": 1 if r.get("is_trans") else None,
            }
            for r in self.registrazioni[da : da + pagina]
        ]
        dopo = da + pagina
        prossimo = str(dopo) if dopo < len(self.registrazioni) else None
        return {"status": 0, "data": {"items": voci, "next_cursor": prossimo}}


@pytest.fixture
def dl(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("pl_l0_download_f2", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(mod, "INDEX_PATH", tmp_path / "_file_index.json")
    monkeypatch.setattr(mod, "VERSION_LEDGER_PATH", tmp_path / "_version_ledger.json")
    monkeypatch.setattr(mod, "COVERAGE_PATH", tmp_path / "_coverage.json")
    monkeypatch.setattr(mod, "DOPPIONI_DIR", tmp_path / "_doppioni")
    monkeypatch.setattr(mod, "get_token_direct", lambda: "Bearer finto")
    monkeypatch.setattr(mod.time, "sleep", lambda _s: None)
    monkeypatch.setattr(mod, "mark_last_run", lambda nome: None)
    mod.giorno = {"oggi": "2026-12-04"}
    monkeypatch.setattr(mod, "_oggi", lambda: mod.giorno["oggi"], raising=False)
    return mod


def _plaud(dl, monkeypatch, registrazioni, fallite):
    monkeypatch.setattr(dl, "api_get_direct", FintaApi(registrazioni))
    chiamate: list[str] = []

    def trascrizione(file_id):
        chiamate.append(file_id)
        if file_id in fallite:
            return {"_error": f"{dl.FALLITA_SU_PLAUD}-7"}
        return [{"speaker": "Speaker 1", "content": f"testo di {file_id} " * 20}]

    monkeypatch.setattr(dl, "fetch_transcript_direct", trascrizione)
    return chiamate


def test_una_fallita_guarita_a_versione_uguale_arriva_al_primo_giro_del_giorno_dopo(
    dl, monkeypatch, tmp_path
):
    regs = [_registrazione(2)]
    _plaud(dl, monkeypatch, regs, fallite={"r0002"})
    dl.main()
    chiamate = _plaud(dl, monkeypatch, regs, fallite=set())
    dl.main()
    assert chiamate == [], "the same day it is not requested again: it was already requested today"
    dl.giorno["oggi"] = "2026-12-05"
    dl.main()
    assert chiamate == ["r0002"], (
        "the first round of the next day requests it even at the same version"
    )
    assert [dl._id_dal_txt(p) for p in tmp_path.glob("*.txt")] == ["r0002"]
    registro = json.loads((tmp_path / "_version_ledger.json").read_text())
    assert not registro["r0002"].get("fallita_su_plaud")


def test_una_fallita_ancora_fallita_si_richiede_una_volta_al_giorno(dl, monkeypatch, tmp_path):
    regs = [_registrazione(2)]
    chiamate = _plaud(dl, monkeypatch, regs, fallite={"r0002"})
    for giorno in ("2026-12-04", "2026-12-04", "2026-12-05", "2026-12-05", "2026-12-06"):
        dl.giorno["oggi"] = giorno
        dl.main()
    assert chiamate == ["r0002"] * 3, "one request per day, not one per round"
    registro = json.loads((tmp_path / "_version_ledger.json").read_text())
    assert registro["r0002"]["richiesta_il"] == "2026-12-06"
    ricevuta = json.loads((tmp_path / "_coverage.json").read_text())
    assert ricevuta["fallite_su_plaud"] == 1 and ricevuta["fallite_su_plaud_richieste"] == 1


def test_un_record_di_prima_senza_giorno_si_richiede_al_primo_giro(dl, monkeypatch, tmp_path):
    ""
    (tmp_path / "_version_ledger.json").write_text(
        json.dumps(
            {
                "r0002": {
                    "version_ms": 1,
                    "edit_time": 1,
                    "fallita_su_plaud": True,
                    "task_status": -7,
                }
            }
        )
    )
    chiamate = _plaud(dl, monkeypatch, [_registrazione(2)], fallite={"r0002"})
    dl.main()
    dl.main()
    assert chiamate == ["r0002"]


def test_needs_download_col_giorno():
    spec = importlib.util.spec_from_file_location("pl_l0_download_f2_puro", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    reg = {"f1": {"version_ms": 3, "fallita_su_plaud": True, "richiesta_il": "2026-12-04"}}
    assert mod._needs_download("f1", ("version_ms", 3), reg, False, set(), oggi="2026-12-04") == (
        False,
        "fallita_invariata",
    )
    assert mod._needs_download("f1", ("version_ms", 3), reg, False, set(), oggi="2026-12-05") == (
        True,
        "fallita_del_giorno",
    )
    assert mod._needs_download("f1", ("version_ms", 4), reg, False, set(), oggi="2026-12-04") == (
        True,
        "new",
    )
