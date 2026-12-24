""






from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def _carica(nome: str, variabile: str, percorso: str):
    spec = importlib.util.spec_from_file_location(nome, os.environ.get(variabile, ROOT / percorso))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


def _evento(
    eid, titolo, *, calendario="persona.n4@esempio.example", invitati="nomemail@esempio.example.net"
):
    return {
        "id": eid,
        "summary": titolo,
        "start_datetime": "2026-10-01T10:00:00+02:00",
        "organizer_email": "titolare@gruppo-alfa.example",
        "attendees": invitati,
        "calendar_name": "Owner",
        "calendar_id": calendario,
    }


def _cartella(radice: Path, nome: str, righe: list[dict]) -> tuple[str, Path]:
    (radice / nome).mkdir(parents=True)
    pd.DataFrame(righe).to_parquet(radice / nome / "events.parquet")
    return nome, radice / nome / "events.parquet"


def test_vince_la_copia_di_oggi_e_ogni_evento_conta_una_volta(tmp_path, monkeypatch):
    ca = _carica("ca_l1_doppioni", "CA_L1_SCRIPT", "tools/calendar/ca-l1-extract.py")
    (tmp_path / "emails").mkdir()
    (tmp_path / "emails" / "accounts.json").write_text(
        json.dumps({"calendariofx": {}, "aziendauno": {}})
    )
    monkeypatch.setattr(ca, "EMAILS_DIR", tmp_path / "emails")
    cal = tmp_path / "calendars"
    file = [
        _cartella(cal, "calendariofx", [_evento("e1", "titolo vecchio", calendario=None)]),
        _cartella(cal, "aziendauno", [_evento("e1", "titolo di oggi")]),
        _cartella(
            cal,
            "nomecal-gmail",
            [
                _evento("e1", "copia ferma", calendario=None),
                _evento("e2", "solo qui", calendario=None),
            ],
        ),
    ]
    eventi = ca.eventi_senza_doppioni(file)
    righe = {
        r["id"]: (account, r["summary"]) for account, df in eventi for r in df.to_dict("records")
    }
    assert righe == {"e1": ("aziendauno", "titolo di oggi"), "e2": ("nomecal-gmail", "solo qui")}
    assert [a for a, _ in eventi] == ["aziendauno", "nomecal-gmail"], (
        "the order of the folders stays"
    )
    assert all("_ordine" not in df.columns for _, df in eventi)


def test_un_evento_senza_id_resta(tmp_path, monkeypatch):
    ca = _carica("ca_l1_senza_id", "CA_L1_SCRIPT", "tools/calendar/ca-l1-extract.py")
    monkeypatch.setattr(ca, "EMAILS_DIR", tmp_path)
    file = [_cartella(tmp_path, "vecchia", [{"summary": "senza id", "attendees": ""}])]
    assert [len(df) for _, df in ca.eventi_senza_doppioni(file)] == [1]


def test_nessun_tuo_indirizzo_e_un_tuo_contatto():
    ca = _carica("ca_l1_indirizzi", "CA_L1_SCRIPT", "tools/calendar/ca-l1-extract.py")
    for tuo in (
        "titolare@gruppo-eta.example",
        "titolare@impresa-uno.example",
        "titolare@impresa-due.example",
        "titolare@gruppo-alfa.example",
    ):
        assert ca.should_exclude(tuo), tuo
    assert not ca.should_exclude("nomemail@esempio.example.net")


def test_senza_cambiamenti_il_file_del_calendario_non_si_riscrive(tmp_path):
    ca = _carica("ca_l0_non_riscrive", "CA_L0_SCRIPT", "tools/calendar/ca-l0-download.py")
    percorso = tmp_path / "events.parquet"
    pd.DataFrame([_evento("e1", "riunione")]).to_parquet(percorso)
    os.utime(percorso, (1_000_000_000, 1_000_000_000))
    df = ca.merge_events_incremental(percorso, [], percorso)
    assert len(df) == 1
    assert percorso.stat().st_mtime == 1_000_000_000, "nothing new, the file stays as it was"
