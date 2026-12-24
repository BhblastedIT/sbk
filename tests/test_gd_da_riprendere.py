""







from __future__ import annotations

import json
import logging

import da_riprendere as DR
import httplib2
import pytest
from conftest import TOOLS_DIR, load_module
from googleapiclient.errors import HttpError


def _ritmo() -> HttpError:
    corpo = {
        "error": {"code": 403, "errors": [{"reason": "userRateLimitExceeded"}], "message": "x"}
    }
    return HttpError(httplib2.Response({"status": 403}), json.dumps(corpo).encode())


def _permesso() -> HttpError:
    corpo = {
        "error": {"code": 403, "errors": [{"reason": "insufficientPermissions"}], "message": "x"}
    }
    return HttpError(httplib2.Response({"status": 403}), json.dumps(corpo).encode())


class _Esegui:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class _Drive:
    ""

    def __init__(self, errore=None, volte=10**6):
        self.errore = errore
        self.volte = volte
        self.letture: list[str] = []

    def drives(self):
        d = self

        class _D:
            def list(self, **kw):
                return _Esegui(
                    lambda: {
                        "drives": [
                            {"id": "d-buona", "name": "Buona"},
                            {"id": "d-rotta", "name": "Rotta"},
                        ]
                    }
                )

            def get(self, **kw):
                return _Esegui(lambda: {"name": "x"})

        return _D()

    def files(self):
        d = self

        class _F:
            def list(self, **kw):
                def fn():
                    drive = kw.get("driveId", "")
                    d.letture.append(drive)
                    if drive == "d-rotta" and d.errore is not None and d.volte > 0:
                        d.volte -= 1
                        raise d.errore
                    return {"files": []}

                return _Esegui(fn)

        return _F()


@pytest.fixture
def gd(tmp_path, monkeypatch):
    monkeypatch.setenv(DR.VARIABILE, str(tmp_path / "da-riprendere"))
    monkeypatch.delenv("SBK_CONTO_LAVORO", raising=False)
    mod = load_module(
        f"gd_l0_download_dr_{id(tmp_path)}", TOOLS_DIR / "gdrive" / "gd-l0-download.py"
    )
    print(mod.__file__)
    monkeypatch.setattr(mod, "DATA_DIR", tmp_path / "gdrive")
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    marche: list[str] = []
    monkeypatch.setattr(mod, "mark_last_run", marche.append)
    mod._marche = marche
    return mod


def _azzera(gd):
    ""
    for s in (gd._DRIVE_FATTE, gd._DRIVE_RIMASTE, gd._DRIVE_DA_RIPRENDERE, gd._DRIVE_LETTE):
        s.clear()
    gd._DRIVE_FALLITE.clear()
    gd._ELENCHI_LETTI[0] = 0


def test_il_modulo_e_quello_della_copia(gd):
    assert gd.__file__.endswith("tools/gdrive/gd-l0-download.py")
    assert gd.DR.__file__.endswith("tools/da_riprendere.py")


def test_un_403_di_ritmo_si_ripete_e_poi_passa(gd):
    drive = _Drive(_ritmo(), volte=2)
    gd.run_shared_drives(drive, 14, False, "prova")
    assert drive.letture.count("d-rotta") == 3
    assert not gd._DRIVE_RIMASTE
    assert gd.chiudi_il_giro([], dry_run=False) == 0
    assert DR.leggi("gdrive") == []


def test_una_cartella_rimasta_non_fa_uscire_1_e_va_da_riprendere(gd, caplog):
    ""
    drive = _Drive(_ritmo())
    gd.run_shared_drives(drive, 14, False, "prova")
    with caplog.at_level(logging.INFO):
        uscita = gd.chiudi_il_giro([], dry_run=False)
    assert uscita == 0
    assert gd._marche == ["gdrive"], "the mark is written: the window starts from now, no gap"
    voci = DR.leggi("gdrive", passo="gdrive")
    assert [(v.tipo, v.chiave, v.errore) for v in voci] == [
        ("cartella_condivisa", "d-rotta", "http_403_userRateLimitExceeded")
    ]
    assert voci[0].contesto == {"account": "prova"}
    assert any(
        "Da riprendere per il ritmo di Google: 1 cartella condivisa" in r.message
        for r in caplog.records
    )

    assert any(
        "Cannot access Rotta: http_403_userRateLimitExceeded" in r.message for r in caplog.records
    )


def test_un_errore_che_non_e_di_ritmo_ha_la_sua_riga(gd, caplog):
    gd.run_shared_drives(_Drive(_permesso()), 14, False, "prova")
    with caplog.at_level(logging.INFO):
        assert gd.chiudi_il_giro([], dry_run=False) == 0
    assert any(
        "Da riprendere dopo un errore di Google: 1 cartella condivisa" in r.message
        for r in caplog.records
    )


def test_al_giro_dopo_la_rimasta_si_legge_per_prima_e_si_chiude(gd):
    gd.run_shared_drives(_Drive(_ritmo()), 14, False, "prova")
    assert gd.chiudi_il_giro([], dry_run=False) == 0
    _azzera(gd)

    gd._DRIVE_DA_RIPRENDERE.update(v.chiave for v in DR.leggi("gdrive", passo="gdrive"))
    drive = _Drive(None)
    gd.run_shared_drives(drive, 14, False, "prova")
    assert drive.letture[0] == "d-rotta", "the folder left over is read first"
    assert gd.chiudi_il_giro([], dry_run=False) == 0
    assert DR.leggi("gdrive") == []
    dati = json.loads(DR.percorso("gdrive").read_text())
    assert [r["chiave"] for r in dati["ripresi"]] == ["d-rotta"]


def test_letta_da_un_altro_account_non_resta(gd):
    gd.run_shared_drives(_Drive(_ritmo()), 14, False, "primo")
    gd.run_shared_drives(_Drive(None), 14, False, "secondo")
    assert gd.chiudi_il_giro([], dry_run=False) == 0
    assert DR.leggi("gdrive") == []


def test_un_account_che_non_entra_resta_un_guasto(gd):
    gd.run_shared_drives(_Drive(_ritmo()), 14, False, "prova")
    assert gd.chiudi_il_giro(["altro"], dry_run=False) == 1
    assert gd._marche == []
    assert len(DR.leggi("gdrive")) == 1, "the folder left over is remembered anyway"


def test_niente_letto_e_cartelle_rimaste_e_un_guasto(gd):
    gd._DRIVE_RIMASTE["d-x"] = ("prova", "http_500", False)
    assert gd.chiudi_il_giro([], dry_run=False) == 1
    assert gd._marche == []


def test_a_secco_non_scrive_niente(gd):
    gd.run_shared_drives(_Drive(_ritmo()), 14, True, "prova")
    assert gd.chiudi_il_giro([], dry_run=True) == 0
    assert gd._marche == []
    assert not DR.percorso("gdrive").exists()


def test_il_conto_del_lavoro_dice_le_rimaste(gd, tmp_path, monkeypatch):
    conto = tmp_path / "lavoro" / "gdrive.json"
    monkeypatch.setenv("SBK_CONTO_LAVORO", str(conto))
    gd.run_shared_drives(_Drive(_ritmo()), 14, False, "prova")
    gd.chiudi_il_giro([], dry_run=False)
    dati = json.loads(conto.read_text())
    assert dati["unita"] == "file" and dati["da_riprendere"] == 1 and dati["fatti"] == 0
