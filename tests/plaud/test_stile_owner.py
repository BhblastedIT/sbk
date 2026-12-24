""

from __future__ import annotations

from tools.plaud.regole import stile_owner as S


def test_pezzi_da_150_parole_e_voci_troppo_corte():
    testo = ["parola " * 400]
    ps = S.pezzi(testo)
    assert len(ps) == 3
    assert all(len(p.split()) >= S.MIN_PEZZO for p in ps)
    assert S.pezzi(["poche parole qui"]) == []
    assert len(S.pezzi(["una " * 30])) == 1


def test_domanda_e_un_segno():
    assert "?" in S.parole(["Che cosa facciamo?"])


def test_piega_stabile_e_in_cinque():
    assert S.piega("abc") == S.piega("abc")
    assert {S.piega(str(i)) for i in range(200)} == set(range(S.PIEGHE))
