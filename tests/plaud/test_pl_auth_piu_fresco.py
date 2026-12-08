""

import base64
import json

from tools.plaud.pl_auth_refresh import _piu_fresco


def _b64(d):
    return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")


def _tok(exp):
    return _b64({"alg": "HS256", "typ": "JWT"}) + "." + _b64({"exp": exp}) + ".firma"


def test_vince_quello_che_scade_piu_tardi():
    salvato, store = _tok(1_000), _tok(2_000)
    assert _piu_fresco(salvato, store) == store
    assert _piu_fresco(store, salvato) == store


def test_il_guasto_salvato_scaduto_e_store_valido():
    salvato_scaduto, store_valido = _tok(1_700_000_000), _tok(1_800_000_000)
    assert _piu_fresco(salvato_scaduto, store_valido) == store_valido


def test_se_manca_uno_vale_l_altro():
    t = _tok(5)
    assert _piu_fresco(None, t) == t
    assert _piu_fresco(t, None) == t
    assert _piu_fresco(None, None) is None


def test_un_token_illeggibile_perde_e_a_pari_vince_il_salvato():
    buono = _tok(10)
    assert _piu_fresco("non-un-jwt", buono) == buono
    assert _piu_fresco(buono, "non-un-jwt") == buono
    pari_salvato, pari_store = _tok(7), _b64({"alg": "HS256"}) + "." + _b64({"exp": 7}) + ".altra"
    assert _piu_fresco(pari_salvato, pari_store) == pari_salvato
