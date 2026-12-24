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
    spec = importlib.util.spec_from_file_location("pl_l0_download_fallite", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(mod, "INDEX_PATH", tmp_path / "_file_index.json")
    monkeypatch.setattr(mod, "VERSION_LEDGER_PATH", tmp_path / "_version_ledger.json")
    monkeypatch.setattr(mod, "COVERAGE_PATH", tmp_path / "_coverage.json")
    monkeypatch.setattr(mod, "DOPPIONI_DIR", tmp_path / "_doppioni")
    monkeypatch.setattr(mod, "get_token_direct", lambda: "Bearer finto")
    monkeypatch.setattr(mod.time, "sleep", lambda _s: None)
    mod.marche = []
    monkeypatch.setattr(mod, "mark_last_run", lambda nome: mod.marche.append(nome))
    return mod


def _plaud(dl, monkeypatch, registrazioni, fallite):
    ""
    monkeypatch.setattr(dl, "api_get_direct", FintaApi(registrazioni))
    chiamate: list[str] = []

    def trascrizione(file_id):
        chiamate.append(file_id)
        if file_id in fallite:
            return {"_error": f"{dl.FALLITA_SU_PLAUD}-7"}
        return [{"speaker": "Speaker 1", "content": f"testo di {file_id} " * 20}]

    monkeypatch.setattr(dl, "fetch_transcript_direct", trascrizione)
    return chiamate


def _ricevuta(tmp_path: Path) -> dict:
    return json.loads((tmp_path / "_coverage.json").read_text())


def test_una_fallita_alla_stessa_versione_non_si_richiede_e_resta_nella_ricevuta(
    dl, monkeypatch, tmp_path
):
    regs = [_registrazione(1), _registrazione(2)]
    chiamate = _plaud(dl, monkeypatch, regs, fallite={"r0002"})
    dl.main()
    assert chiamate.count("r0002") == 1
    chiamate = _plaud(dl, monkeypatch, regs, fallite={"r0002"})
    dl.main()
    assert chiamate == [], (
        "the second round requests nothing: r0001 is there, r0002 failed at the same version"
    )
    r = _ricevuta(tmp_path)
    assert r["fallite_su_plaud"] == 1 and r["fallite_su_plaud_richieste"] == 0
    assert r["fallite_su_plaud_elenco"][0]["id"] == "r0002"
    assert r["fallite_su_plaud_elenco"][0]["task_status"] == -7
    assert dl.marche == ["plaud", "plaud"]


def test_una_fallita_si_richiede_quando_la_versione_avanza_e_poi_ha_il_suo_file(
    dl, monkeypatch, tmp_path
):
    _plaud(dl, monkeypatch, [_registrazione(2)], fallite={"r0002"})
    dl.main()
    chiamate = _plaud(dl, monkeypatch, [_registrazione(2, versione=5)], fallite=set())
    dl.main()
    assert chiamate == ["r0002"]
    assert [dl._id_dal_txt(p) for p in tmp_path.glob("*.txt")] == ["r0002"]
    registro = json.loads((tmp_path / "_version_ledger.json").read_text())
    assert not registro["r0002"].get("fallita_su_plaud") and registro["r0002"]["version_ms"] == 5
    assert _ricevuta(tmp_path)["fallite_su_plaud"] == 0


def test_una_trascrizione_pronta_dopo_la_richiesta_si_scarica_anche_a_versione_uguale(
    dl, monkeypatch, tmp_path
):
    regs = [_registrazione(2)]
    _plaud(dl, monkeypatch, regs, fallite={"r0002"})
    dl.main()
    chiamate = _plaud(dl, monkeypatch, regs, fallite=set())

    monkeypatch.setattr(dl, "TRASCRIZIONI_PORTATE", True)
    monkeypatch.setattr(
        dl, "_chiedi_trascrizioni", lambda index, prova, solo: {"pronte": ["r0002"]}
    )
    dl.main(trascrivi=True)
    assert chiamate == ["r0002"]
    assert [dl._id_dal_txt(p) for p in tmp_path.glob("*.txt")] == ["r0002"]


def test_needs_download_fallita_invariata():
    reg = {"f1": {"version_ms": 3, "fallita_su_plaud": True, "task_status": -7}}
    assert dl_puro()._needs_download("f1", ("version_ms", 3), reg, False, set()) == (
        False,
        "fallita_invariata",
    )
    assert dl_puro()._needs_download("f1", ("version_ms", 4), reg, False, set()) == (True, "new")
    assert dl_puro()._needs_download("f1", None, reg, False, set()) == (True, "new")
    assert dl_puro()._needs_download("f1", ("version_ms", 3), reg, False, {"f1"}) == (
        True,
        "forced",
    )

    assert dl_puro()._needs_download(
        "f1", ("version_ms", 3), {"f1": {"version_ms": 3}}, False, set()
    ) == (True, "new")


def dl_puro():
    spec = importlib.util.spec_from_file_location("pl_l0_download_fallite_puro", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
