""






from __future__ import annotations

import json

import google_ritentativi as GR
import httplib2
import pytest
from googleapiclient.errors import HttpError


def _errore(stato: int, motivo: str = "", testo: str = "") -> HttpError:
    corpo = {
        "error": {"code": stato, "message": testo or "messaggio con persona.uno@esempio.invalid"}
    }
    if motivo:
        corpo["error"]["errors"] = [{"reason": motivo, "message": "x"}]
    return HttpError(httplib2.Response({"status": stato}), json.dumps(corpo).encode())


def _chiamata(*esiti):
    coda = list(esiti)
    chiamate = []

    def fn():
        chiamate.append(1)
        x = coda.pop(0)
        if isinstance(x, BaseException):
            raise x
        return x

    return fn, chiamate


def test_il_modulo_e_quello_della_copia():
    print(GR.__file__)
    assert GR.__file__.endswith("tools/google_ritentativi.py")


def test_le_attese_sono_quelle_di_drive():
    assert GR.ATTESE_S == (5, 15, 45, 90, 180)


def test_un_403_di_ritmo_si_riprova_e_poi_passa():
    fn, chiamate = _chiamata(
        _errore(403, "userRateLimitExceeded"), _errore(403, "rateLimitExceeded"), "ok"
    )
    attese = []
    assert GR.con_tentativi(fn, dormi=attese.append, sobbalzo=lambda: 0.5) == "ok"
    assert len(chiamate) == 3
    assert attese == [5.5, 15.5]


def test_un_403_di_permesso_passa_subito():
    fn, chiamate = _chiamata(_errore(403, "insufficientPermissions"), "mai")
    with pytest.raises(HttpError):
        GR.con_tentativi(fn, dormi=lambda s: None)
    assert len(chiamate) == 1


def test_un_403_col_motivo_vuoto_non_e_ritmo():
    e = _errore(403)
    assert GR.motivo(e) == "" and not GR.di_ritmo(e) and not GR.da_ripetere(e)
    assert GR.non_entra(e)


def test_429_e_503_si_ripetono_fino_all_ultima_attesa():
    e = _errore(503)
    fn, chiamate = _chiamata(*([_errore(429)] + [e] * 5))
    attese = []
    with pytest.raises(HttpError) as preso:
        GR.con_tentativi(fn, dormi=attese.append, sobbalzo=lambda: 0.0)
    assert preso.value is e
    assert len(chiamate) == 6 and attese == [5, 15, 45, 90, 180]


def test_il_sobbalzo_resta_sotto_il_secondo():
    fn, _ = _chiamata(_errore(500), "ok")
    attese = []
    GR.con_tentativi(fn, dormi=attese.append)
    assert 5 <= attese[0] <= 6


def test_la_parola_dell_errore_non_porta_il_testo():
    e = _errore(403, "userRateLimitExceeded")
    assert GR.parola_errore(e) == "http_403_userRateLimitExceeded"
    assert GR.parola_errore(_errore(500)) == "http_500"
    assert "@" not in GR.parola_errore(e)
    assert GR.parola_errore(ValueError("persona.uno@esempio.invalid")) == "ValueError"


def test_l_avviso_del_tentativo_non_porta_il_testo():
    fn, _ = _chiamata(_errore(403, "userRateLimitExceeded"), "ok")
    righe = []
    GR.con_tentativi(fn, dormi=lambda s: None, avvisa=righe.append)
    assert len(righe) == 1 and "userRateLimitExceeded" in righe[0] and "@" not in righe[0]


def test_il_motivo_dai_dettagli_del_cliente():
    class Finto(Exception):
        error_details = [{"reason": "userRateLimitExceeded"}]
        resp = type("R", (), {"status": 403})()

    assert GR.di_ritmo(Finto())


def test_un_errore_che_non_e_di_google_passa_subito():
    fn, chiamate = _chiamata(KeyError("x"), "mai")
    with pytest.raises(KeyError):
        GR.con_tentativi(fn, dormi=lambda s: None)
    assert len(chiamate) == 1
