""






from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location(
        "gd_collisioni", ROOT / "tools" / "gdrive" / "gd-collisioni.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gd_collisioni"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_i_gruppi_sono_solo_i_percorsi_con_piu_voci_scaricate():
    gd = _mod()
    voci = [
        {"id": "a", "downloaded": True, "local_path": "/x/ficha.pdf"},
        {"id": "b", "downloaded": True, "local_path": "/x/ficha.pdf"},
        {"id": "c", "downloaded": False, "local_path": "/x/ficha.pdf"},
        {"id": "d", "downloaded": True, "local_path": "/x/altro.pdf"},
    ]
    assert {p: [v["id"] for v in vs] for p, vs in gd.gruppi(voci).items()} == {
        "/x/ficha.pdf": ["a", "b"]
    }


def test_l_account_viene_dal_campo_o_dalla_cartella(tmp_path):
    gd = _mod()
    assert gd.account_di({"account": "aziendauno", "local_path": "/z"}, tmp_path) == "aziendauno"
    assert gd.account_di(
        {"local_path": str(tmp_path / "aziendadue" / "owned" / "f.pdf")}, tmp_path
    ) == ("aziendadue")
    assert gd.account_di({"local_path": "/altrove/f.pdf"}, tmp_path) == ""


def test_tiene_chi_ha_lo_stesso_md5_e_riscarica_gli_altri():
    gd = _mod()
    gruppo = [
        {"id": "a", "size": "10"},
        {"id": "b", "size": "10"},
        {"id": "c", "size": "99"},
        {"id": "doc", "size": "5"},
    ]
    schede = {
        "a": {"md5Checksum": "m1"},
        "b": {"md5Checksum": "m1"},
        "c": {"md5Checksum": "m2"},
        "doc": {"mimeType": "application/vnd.google-apps.document"},
    }
    d = gd.decidi(gruppo, schede, "m1", 10)
    assert d == {"tiene": ["a", "b"], "rifare": ["c", "doc"], "staccare": []}, (
        "identical copies keep the path; Google documents without md5 are exported again"
    )


def test_un_id_sparito_da_drive_resta_solo_con_la_sua_dimensione():
    gd = _mod()
    gruppo = [{"id": "a", "size": "10"}, {"id": "b", "size": "7"}]
    d = gd.decidi(gruppo, {"a": None, "b": None}, "m", 10)
    assert d == {"tiene": ["a"], "rifare": [], "staccare": ["b"]}
