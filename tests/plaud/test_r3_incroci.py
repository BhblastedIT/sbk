""


from __future__ import annotations

import datetime as dt

from tools.plaud.regole import r3_incroci as R

OWNER = R.OWNER_CANONICO


def reg(fid, quando, voci, titolo="", dur=30.0):
    st = dt.datetime.fromisoformat(quando).timestamp()
    return {
        "id": fid,
        "titolo": titolo,
        "data": quando[:10],
        "st": st,
        "dur": dur,
        "tipo": "registratore",
        "voci": [{"slot": s, "nome": n, "min": m, "emb": e} for s, n, m, e in voci],
    }


def per(righe, regola=None, fid=None):
    return [
        r
        for r in righe
        if (regola is None or r["regola"] == regola) and (fid is None or r["file_id"] == fid)
    ]


def test_tema_non_vota_per_se_stessa():
    regs = [
        reg("a", "2000-03-02T10:00", [("Speaker 1", "nomeincra cognomeincra", 10, [])]),
        reg("b", "2000-03-20T10:00", [("Speaker 1", "nomeincra cognomeincra", 10, [])]),
        reg("c", "2000-04-10T10:00", [("Speaker 1", "", 10, [])]),
        reg("d", "2000-05-10T10:00", [("Speaker 1", "nomeincrb cognomeincrb", 10, [])]),
    ]
    testi = [
        "fotovoltaico pannelli inverter batterie fotovoltaico",
        "pannelli inverter fotovoltaico preventivo",
        "inverter pannelli fotovoltaico batterie",
        "ristorante menu cucina esempio",
    ]
    righe = R.calcola(regs, testi, {})
    tema_c = per(righe, "R3-10-tema", "c")
    assert (
        tema_c and tema_c[0]["nome"] == "nomeincra cognomeincra" and tema_c[0]["tipo"] == "roster"
    )

    assert not [r for r in per(righe, "R3-10-tema", "d") if r["nome"] == "nomeincrb cognomeincrb"]


def test_rete_14_giorni_esclude_se_stessa_e_le_lontane():
    regs = [
        reg("a", "2000-03-01T10:00", [("Speaker 1", "nomeincra cognomeincra", 5, [])]),
        reg("b", "2000-03-10T10:00", [("Speaker 1", "", 5, [])]),
        reg("c", "2000-05-01T10:00", [("Speaker 1", "nomeincrb cognomeincrb", 5, [])]),
    ]
    righe = R.calcola(regs)
    nomi_b = {r["nome"] for r in per(righe, "R3-07-rete-14g", "b")}
    assert nomi_b == {"nomeincra cognomeincra"}
    assert not [
        r for r in per(righe, "R3-07-rete-14g", "a") if r["nome"] == "nomeincra cognomeincra"
    ]


def test_owner_non_entra_nei_roster():
    regs = [
        reg(
            "a",
            "2000-03-01T10:00",
            [("Speaker 1", OWNER, 5, []), ("Speaker 2", "nomeincra cognomeincra", 5, [])],
        ),
        reg("b", "2000-03-02T10:00", [("Speaker 1", "", 5, [])]),
    ]
    righe = R.calcola(regs)
    assert all(r["nome"] != OWNER for r in righe if r["tipo"] == "roster")


def test_vicinanza_gemella_spezzati_tre_ore():
    a = reg("a", "2000-03-01T10:00", [], dur=60)
    gem = reg("g", "2000-03-01T10:05", [], dur=50)
    spe = reg("s", "2000-03-01T11:10", [], dur=20)
    tre = reg("t", "2000-03-01T13:00", [], dur=20)
    lon = reg("l", "2000-03-01T19:00", [], dur=20)
    assert R.tipo_vicinanza(a, gem) == "gemella"
    assert R.tipo_vicinanza(a, spe) == "spezzati"
    assert R.tipo_vicinanza(a, tre) == "3ore"
    assert R.tipo_vicinanza(a, lon) is None


def test_stesso_giorno_regole_e_gruppo_unico():
    regs = [
        reg("a", "2000-03-01T10:00", [("Speaker 1", "nomeincra cognomeincra", 5, [])], dur=30),
        reg("b", "2000-03-01T10:40", [("Speaker 1", "", 5, [])], dur=30),
    ]
    righe = per(R.calcola(regs), fid="b")
    sg = [r for r in righe if r["gruppo"] == "stesso-giorno"]
    assert [r["regola"] for r in sg] == ["R3-06-spezzati"] and sg[0][
        "nome"
    ] == "nomeincra cognomeincra"


def test_copresenza_voce_per_voce_senza_voto_per_se():
    regs = [
        reg(
            "a",
            "2000-03-01T10:00",
            [
                ("Speaker 1", "nomeincra cognomeincra", 5, []),
                ("Speaker 2", "nomeincrb cognomeincrb", 5, []),
            ],
        ),
        reg(
            "b",
            "2000-03-15T10:00",
            [
                ("Speaker 1", "nomeincra cognomeincra", 5, []),
                ("Speaker 2", "nomeincrb cognomeincrb", 5, []),
            ],
        ),
        reg(
            "c",
            "2000-04-01T10:00",
            [("Speaker 1", "nomeincra cognomeincra", 5, []), ("Speaker 2", "", 5, [])],
        ),
    ]
    cop = per(R.calcola(regs), fid="c")
    cop = [r for r in cop if r["gruppo"] == "copresenza"]
    voce2 = [r for r in cop if r["slot"] == "Speaker 2"]
    assert voce2 and voce2[0]["nome"] == "nomeincrb cognomeincrb" and voce2[0]["tipo"] == "voce"

    assert all(r["nome"] != "nomeincra cognomeincra" for r in cop)


def test_finestra_di_attivita_contro():
    regs = [
        reg("a", "2000-01-05T10:00", [("Speaker 1", "nomeincra cognomeincra", 5, [])]),
        reg("b", "2000-01-06T10:00", [("Speaker 1", "", 5, [])]),
        reg("c", "2000-09-01T10:00", [("Speaker 1", "", 5, [])]),
    ]
    ix = R.Indici(regs)
    righe = R.segnali_finestra(
        regs, ix, {1: {"nomeincra cognomeincra"}, 2: {"nomeincra cognomeincra"}}
    )
    assert [r["file_id"] for r in righe] == ["c"]
    assert righe[0]["direzione"] == "contro"


def test_stessa_voce_senza_nome():
    regs = [
        reg("a", "2000-03-01T10:00", [("Speaker 1", "nomeincra cognomeincra", 5, ["k1"])]),
        reg("b", "2000-03-02T10:00", [("Speaker 2", "", 5, ["k1"])]),
    ]
    sv = per(R.calcola(regs), "R3-12-stessa-voce")
    assert len(sv) == 2
    assert all(r["nome"] is None and r["tipo"] == "attributo" for r in sv)
    b = next(r for r in sv if r["file_id"] == "b")
    assert b["attributo"]["stessa_voce_di"] == [{"file_id": "a", "slot": "Speaker 1"}]


def test_citta_rara_e_abituale():
    regs = [
        reg("a", "2000-03-01T10:00", [("Speaker 1", "nomeincra cognomeincra", 5, [])]),
        reg("b", "2000-03-20T10:00", [("Speaker 1", "", 5, [])]),
    ]
    rara = R.calcola(regs, None, {"2000-03-01": "cittauno", "2000-03-20": "cittauno"})
    assert per(rara, "R3-18-citta-rara", "b")[0]["nome"] == "nomeincra cognomeincra"
    giorni = {f"2000-02-{d:02d}": "città beta" for d in range(1, 20)} | {
        "2000-03-01": "città beta",
        "2000-03-20": "città beta",
    }
    assert not per(R.calcola(regs, None, giorni), "R3-18-citta-rara")


def test_titolo_quasi_uguale_senza_nomi():
    regs = [
        reg(
            "a",
            "2000-03-01T10:00",
            [("Speaker 1", "nomeincra cognomeincra", 5, [])],
            titolo="03-01 Budget fotovoltaico Cognomeincra",
        ),
        reg(
            "b", "2000-03-08T10:00", [("Speaker 1", "", 5, [])], titolo="03-08 Budget fotovoltaico"
        ),
    ]
    t = per(R.calcola(regs), "R3-03-titolo-quasi-uguale", "b")
    assert t and t[0]["nome"] == "nomeincra cognomeincra"


def test_citta_da_indirizzo():
    assert R.citta("Via Esempiovia 1, 00000 Cittauno XX, Italia") == "cittauno"
    assert R.luogo_fisico("Via Esempiovia 1, Cittauno")
    assert not R.luogo_fisico("https://meet.google.com/abc")


def test_formato_unico():
    regs = [
        reg("a", "2000-03-01T10:00", [("Speaker 1", "nomeincra cognomeincra", 5, [])]),
        reg("b", "2000-03-02T10:00", [("Speaker 1", "", 5, [])]),
    ]
    chiavi = {
        "file_id",
        "slot",
        "tipo",
        "nome",
        "solo_nome",
        "attributo",
        "direzione",
        "regola",
        "famiglia",
        "sottotipo",
        "forza",
        "gruppo",
        "prova",
    }
    for r in R.calcola(regs):
        assert chiavi <= set(r)
        assert r["direzione"] in ("a_favore", "contro", "esclude")
        assert len(r["prova"]) <= 200
