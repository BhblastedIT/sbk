""










from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest
import requests

_RADICE = Path(__file__).resolve().parents[1]
SCRIPT = _RADICE / "tools" / "attio" / "at-l0-download.py"
_SPEC = importlib.util.spec_from_file_location("at_l0_download_recenti", SCRIPT)
at = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(at)
sys.path.insert(0, str(_RADICE / "tools"))
import sbk_config  # noqa: E402


@pytest.fixture(autouse=True)
def spazio(tmp_path, monkeypatch):
    d = tmp_path / "attio"
    d.mkdir()
    monkeypatch.setattr(at, "ATTIO_DIR", d)
    monkeypatch.setattr(at.time, "sleep", lambda s: None)
    monkeypatch.setattr(sbk_config, "LAST_RUNS_FILE", tmp_path / "last-runs.json")
    return d


def _quando(giorni_fa: float) -> str:
    return (datetime.now(UTC) - timedelta(days=giorni_fa)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _singola(n_seg: int) -> dict:
    segs = [
        {
            "speaker": {"name": "Persona Uno"},
            "speech": f"parola {i}",
            "start_time": float(i),
            "end_time": i + 0.5,
        }
        for i in range(n_seg)
    ]
    return {
        "status": "completed",
        "transcript": {"segments": segs} if n_seg else None,
        "web_url": "x",
    }


class Attio(at.AttioClient):
    ""

    def __init__(
        self, meeting: dict[str, float | None], reg: dict[str, list[str]], singole: dict[str, dict]
    ):
        super().__init__("finta")
        self.meeting, self.reg, self.singole = meeting, reg, singole
        self.chiamate: list[str] = []

    def _get(self, path, params=None):
        self.chiamate.append(path)
        if path == "/meetings":
            return {
                "data": [self._riunione(m, g) for m, g in self.meeting.items()],
                "pagination": {},
            }
        m = re.fullmatch(r"/meetings/([^/]+)/call_recordings", path)
        if m:
            return {
                "data": [
                    {"id": {"call_recording_id": r}, "status": "completed"}
                    for r in self.reg.get(m.group(1), [])
                ],
                "pagination": {},
            }
        m = re.fullmatch(r"/meetings/([^/]+)/call_recordings/([^/]+)", path)
        if m:
            if m.group(2) not in self.singole:
                risposta = requests.Response()
                risposta.status_code = 404
                raise requests.HTTPError(response=risposta)
            return {"data": copy.deepcopy(self.singole[m.group(2)])}
        raise AssertionError(f"strada inattesa: {path}")

    @staticmethod
    def _riunione(mid: str, giorni_fa: float | None) -> dict:
        r = {"id": {"meeting_id": mid}, "title": f"Riunione {mid}"}
        if giorni_fa is not None:
            r["start"] = {"datetime": _quando(giorni_fa + 0.05)}
            r["end"] = {"datetime": _quando(giorni_fa)}
        return r

    def scansionati(self) -> set[str]:
        return {
            m.group(1)
            for c in self.chiamate
            if (m := re.fullmatch(r"/meetings/([^/]+)/call_recordings", c))
        }


def _inventario(d: Path) -> dict[str, dict]:
    p = d / "call-recordings.parquet"
    return (
        {r["recording_id"]: r for r in pd.read_parquet(p).to_dict("records")} if p.exists() else {}
    )


def _args(**k) -> argparse.Namespace:
    base = {"force": False, "retry_stubs": True, "workers": 1}
    base.update(k)
    return argparse.Namespace(**base)





def test_la_scansione_dei_recenti_guarda_solo_recenti_senza_data_e_testi_mancanti(spazio):
    cliente = Attio(
        {"vecchio": 30, "recente": 2, "futuro": -3, "senza-data": None, "vecchio-vuoto": 40},
        {"vecchio": ["r-v"], "recente": ["r-r"], "vecchio-vuoto": ["r-vv"]},
        {"r-v": _singola(3), "r-r": _singola(2)},
    )

    at.export_transcripts(
        cliente, cliente.list_meetings(), retry_stubs=True, workers=1, intera=True
    )
    assert cliente.scansionati() == {"vecchio", "recente", "futuro", "senza-data", "vecchio-vuoto"}
    cliente.chiamate.clear()

    cop = at.export_transcripts(
        cliente, cliente.list_meetings(), retry_stubs=True, workers=1, intera=False
    )
    assert cliente.scansionati() == {"recente", "futuro", "senza-data", "vecchio-vuoto"}
    assert cop["scansione"] == "recenti" and cop["scansione_completa"] is False
    assert cop["meetings"] == 4 and cop["meetings_in_attio"] == 5


def test_la_scansione_dei_recenti_non_segna_sparite_le_registrazioni_dei_meeting_non_guardati(
    spazio,
):
    cliente = Attio({"vecchio": 30, "recente": 1}, {"vecchio": ["r-v"], "recente": ["r-r"]},
                    {"r-v": _singola(3), "r-r": _singola(1)})
    at.export_transcripts(cliente, cliente.list_meetings(), workers=1, intera=True)
    assert bool(_inventario(spazio)["r-v"]["in_attio"])

    at.export_transcripts(cliente, cliente.list_meetings(), workers=1, intera=False)
    inv = _inventario(spazio)
    assert bool(inv["r-v"]["in_attio"]) and not inv["r-v"]["non_piu_su_attio_dal"]
    assert inv["r-v"]["transcript_status"] == "complete" and inv["r-v"]["n_segments"] == 3
    assert json.loads((spazio / "_coverage.json").read_text())["scansione_completa"] is False


def test_una_registrazione_sparita_si_segna_solo_alla_scansione_intera(spazio):
    cliente = Attio({"vecchio": 30}, {"vecchio": ["r-v"]}, {"r-v": _singola(3)})
    at.export_transcripts(cliente, cliente.list_meetings(), workers=1, intera=True)
    cliente.reg["vecchio"] = []
    at.export_transcripts(cliente, cliente.list_meetings(), workers=1, intera=False)
    assert bool(_inventario(spazio)["r-v"]["in_attio"])
    at.export_transcripts(cliente, cliente.list_meetings(), workers=1, intera=True)
    assert not bool(_inventario(spazio)["r-v"]["in_attio"])


def test_il_testo_mancante_si_riprova_anche_su_un_meeting_vecchio(spazio):
    cliente = Attio({"vecchio": 30}, {"vecchio": ["r-v"]}, {})
    at.export_transcripts(
        cliente, cliente.list_meetings(), retry_stubs=True, workers=1, intera=True
    )
    assert _inventario(spazio)["r-v"]["transcript_status"] == "transcript_404"
    cliente.singole["r-v"] = _singola(4)
    at.export_transcripts(
        cliente, cliente.list_meetings(), retry_stubs=True, workers=1, intera=False
    )
    r = _inventario(spazio)["r-v"]
    assert r["transcript_status"] == "complete" and r["n_segments"] == 4


def test_meeting_senza_data_leggibile_e_date_solo_giorno():
    adesso = datetime.now(UTC)
    assert at._data_meeting({"id": {}}) is None
    assert at._data_meeting({"end": {"datetime": "non è una data"}}) is None
    assert at._data_meeting({"start": {"date": "2026-01-02"}}) == datetime(2026, 1, 2, tzinfo=UTC)
    assert at._data_meeting({"end_at": "2026-01-03T10:00:00Z"}) == datetime(
        2026, 1, 3, 10, tzinfo=UTC
    )
    scelti = at.meeting_da_scansionare(
        [
            {"id": {"meeting_id": "a"}, "end": {"datetime": "boh"}},
            {"id": {"meeting_id": "b"}, "end_at": "2020-01-01"},
        ],
        [],
        adesso,
    )
    assert [at._extract_meeting_id(m) for m in scelti] == ["a"]


def test_le_sparite_e_le_complete_non_tengono_un_meeting_vecchio_nella_scansione_dei_recenti():
    righe = [
        {"meeting_id": "m1", "transcript_status": "complete", "n_segments": 3, "in_attio": True},
        {
            "meeting_id": "m2",
            "transcript_status": "recording_gone",
            "n_segments": 0,
            "in_attio": True,
        },
        {
            "meeting_id": "m3",
            "transcript_status": "empty_in_attio",
            "n_segments": 0,
            "in_attio": False,
        },
        {
            "meeting_id": "m4",
            "transcript_status": "error: ConnectionError",
            "n_segments": 0,
            "in_attio": True,
        },
        {
            "meeting_id": "m5",
            "transcript_status": "transcript_404",
            "n_segments": 0,
            "in_attio": True,
        },
    ]
    assert at.meeting_con_testo_mancante(righe) == {"m4", "m5"}





def test_la_scansione_intera_tocca_la_prima_del_giorno_e_con_force():
    assert at.scansione_intera_dovuta() is True
    sbk_config.mark_last_run(at.MARCA_REGISTRAZIONI_TUTTE)
    assert at.scansione_intera_dovuta() is False
    assert at.scansione_intera_dovuta(forza=True) is True
    ieri = (datetime.now() - timedelta(days=1)).isoformat()
    sbk_config.LAST_RUNS_FILE.write_text(json.dumps({at.MARCA_REGISTRAZIONI_TUTTE: ieri}))
    assert at.scansione_intera_dovuta() is True


def test_la_marca_si_scrive_solo_dopo_una_scansione_intera_e_completa(spazio):
    cliente = Attio({"vecchio": 30, "recente": 1}, {"vecchio": ["r-v"], "recente": ["r-r"]},
                    {"r-v": _singola(3), "r-r": _singola(1)})
    at._scansione_registrazioni(cliente, cliente.list_meetings(), _args())
    assert sbk_config.get_last_run(at.MARCA_REGISTRAZIONI_TUTTE) is not None
    assert cliente.scansionati() == {"vecchio", "recente"}
    cliente.chiamate.clear()

    prima = sbk_config.get_last_run(at.MARCA_REGISTRAZIONI_TUTTE)
    at._scansione_registrazioni(cliente, cliente.list_meetings(), _args())
    assert cliente.scansionati() == {"recente"}
    assert sbk_config.get_last_run(at.MARCA_REGISTRAZIONI_TUTTE) == prima


def test_una_scansione_intera_con_errori_non_scrive_la_marca(spazio, monkeypatch):
    cliente = Attio({"vecchio": 30}, {"vecchio": ["r-v"]}, {"r-v": _singola(3)})
    vero_get = cliente._get

    def rotto(path, params=None):
        if path.endswith("/call_recordings"):
            raise requests.ConnectionError("finto")
        return vero_get(path, params)

    monkeypatch.setattr(cliente, "_get", rotto)
    with pytest.raises(RuntimeError, match="non scansionati"):
        at._scansione_registrazioni(cliente, cliente.list_meetings(), _args())
    assert sbk_config.get_last_run(at.MARCA_REGISTRAZIONI_TUTTE) is None
