""







from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _ca():
    spec = importlib.util.spec_from_file_location(
        "ca_l0_sync",
        Path(os.environ.get("CA_L0_SCRIPT", ROOT / "tools/calendar/ca-l0-download.py")),
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ca_l0_sync"] = mod
    spec.loader.exec_module(mod)
    return mod


class _Lista:
    def __init__(self, pagine, chiamate, errore=None):
        self.pagine, self.chiamate, self.errore = pagine, chiamate, errore

    def list(self, **params):
        self.chiamate.append(dict(params))
        if self.errore is not None:
            raise self.errore
        pagina = self.pagine[len(self.chiamate) - 1]

        class _Esegui:
            def execute(self_inner):
                return pagina

        return _Esegui()


class _Servizio:
    def __init__(self, pagine, errore=None):
        self.chiamate: list[dict] = []
        self._lista = _Lista(pagine, self.chiamate, errore)

    def events(self):
        return self._lista


def test_la_prima_volta_tutta_la_storia_a_pagine_e_il_token_in_fondo():
    ca = _ca()
    svc = _Servizio(
        [
            {"items": [{"id": "e1"}], "nextPageToken": "p2"},
            {"items": [{"id": "e2"}], "nextSyncToken": "tok-1"},
        ]
    )
    eventi, token = ca.scarica_sync(svc, "cal@x", "ditta", None)
    assert [e["id"] for e in eventi] == ["e1", "e2"] and token == "tok-1"
    assert "timeMin" not in svc.chiamate[0] and "orderBy" not in svc.chiamate[0]
    assert svc.chiamate[0]["singleEvents"] is True and svc.chiamate[1]["pageToken"] == "p2"


def test_col_token_solo_i_cambiamenti():
    ca = _ca()
    svc = _Servizio([{"items": [{"id": "e3", "status": "cancelled"}], "nextSyncToken": "tok-2"}])
    eventi, token = ca.scarica_sync(svc, "cal@x", "ditta", "tok-1")
    assert svc.chiamate[0]["syncToken"] == "tok-1" and token == "tok-2"
    assert eventi[0]["calendarId"] == "cal@x"


def test_il_token_scaduto_si_dice():
    import httplib2
    from googleapiclient.errors import HttpError

    ca = _ca()
    svc = _Servizio([], errore=HttpError(httplib2.Response({"status": 410}), b"gone"))
    with pytest.raises(ca.TokenScaduto):
        ca.scarica_sync(svc, "cal@x", "ditta", "vecchio")


def test_i_cancellati_escono_dagli_eventi_ma_restano_da_parte(tmp_path):
    ca = _ca()
    pq = tmp_path / "events.parquet"
    ca.events_to_parquet(
        [
            {"id": "a", "summary": "Riunione", "status": "confirmed"},
            {"id": "b", "summary": "Pranzo"},
        ],
        pq,
    )
    df = ca.merge_events_incremental(
        pq, [{"id": "b", "summary": "Pranzo", "status": "cancelled"}], pq
    )
    assert list(df["id"]) == ["a"]
    da_parte = pd.read_parquet(tmp_path / "cancellati.parquet")
    assert list(da_parte["id"]) == ["b"]
    ca.merge_events_incremental(pq, [{"id": "c", "status": "cancelled"}], pq)
    assert sorted(pd.read_parquet(tmp_path / "cancellati.parquet")["id"]) == ["b", "c"], (
        "si accumulano"
    )


def test_i_token_si_scrivono_e_si_rileggono(tmp_path):
    ca = _ca()
    assert ca.leggi_token(tmp_path) == {}
    ca.scrivi_token(tmp_path / "ditta", {"cal@x": "tok"})
    assert ca.leggi_token(tmp_path / "ditta") == {"cal@x": "tok"}
    assert oct((tmp_path / "ditta" / "sync-tokens.json").stat().st_mode)[-3:] == "600"


def test_un_calendario_a_zero_righe_senza_eventi_nuovi_tiene_le_colonne(tmp_path):
    ""

    ca = _ca()
    f = tmp_path / "events.parquet"
    pd.DataFrame(
        {"id": pd.Series([], dtype="str"), "summary": pd.Series([], dtype="str")}
    ).to_parquet(f)
    for _ in range(2):
        ca.merge_events_incremental(f, [], f)
    assert list(pd.read_parquet(f).columns) == ["id", "summary"]
