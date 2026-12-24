""


from __future__ import annotations

import itertools
from collections import defaultdict

import numpy as np
import pytest

from tools.plaud.pl_types import Lane, SpeakerResolution
from tools.plaud.regole import giudizio as G

OWNER = G.OWNER_CANONICO


@pytest.fixture(autouse=True)
def _senza_kb(monkeypatch):

    monkeypatch.setattr(G, "nome_intero", lambda n: n)


def s(
    regola,
    nome=None,
    slot=None,
    tipo=None,
    direzione="a_favore",
    gruppo="g",
    forza=0.5,
    punteggio=None,
    attributo=None,
):
    return {
        "file_id": "f",
        "slot": slot,
        "tipo": tipo or ("voce" if slot else "roster"),
        "nome": nome,
        "attributo": attributo,
        "direzione": direzione,
        "regola": regola,
        "famiglia": "x",
        "sottotipo": "x",
        "forza": forza,
        "gruppo": gruppo,
        "prova": "p",
        "punteggio": punteggio,
    }


def sig(*righe):
    d = {"roster": [], "voce": defaultdict(list), "attr": defaultdict(list)}
    for r in righe:
        if r["tipo"] == "attributo":
            d["attr"][r["slot"]].append(r)
        elif r["slot"]:
            d["voce"][r["slot"]].append(r)
        else:
            d["roster"].append(r)
    return d


def registrazione(*voci):
    return {
        "id": "f",
        "data": "2026-03-01",
        "titolo": "",
        "voci": [
            {
                "slot": sl,
                "etichetta": n,
                "classe": "nome" if n else "generico",
                "prov": G.PROV_PLAUD_O_TITOLARE if n else "-",
                "livello": "",
                "min": m,
                "nome": n,
            }
            for sl, n, m in voci
        ],
    }





def test_owner_sempre_candidato_e_esclusioni():
    r = registrazione(("Speaker 1", "", 5))
    d = sig(
        s("R3-10-tema", "mario cognomegda", gruppo="tema"),
        s("R1-cal-rifiutato", "nomegdb cognomegdb", direzione="esclude"),
        s("R3-07-rete-14g", "nomegdb cognomegdb", gruppo="rete"),
    )
    cs = G.candidati(r, "Speaker 1", d, {}, con_etichetta=False)
    assert set(cs) == {"mario cognomegda", OWNER}


def test_non_owner_e_genere():
    r = registrazione(("Speaker 1", "", 5))
    d = sig(
        s("R3-10-tema", "mario cognomegda", gruppo="tema"),
        s("R3-10-tema", "anna verdi", gruppo="tema"),
        s(
            "R2-26",
            slot="Speaker 1",
            tipo="attributo",
            direzione="esclude",
            gruppo="registro",
            attributo={"non_owner": True},
        ),
        s(
            "R2-22",
            slot="Speaker 1",
            tipo="attributo",
            direzione="esclude",
            gruppo="genere",
            attributo={"genere": "f"},
        ),
    )

    duro = G.candidati(r, "Speaker 1", d, {}, con_etichetta=False, esclusioni="duro")
    assert set(duro) == {"anna verdi"}

    cs = G.candidati(r, "Speaker 1", d, {}, con_etichetta=False)
    assert set(cs) == {"anna verdi", "mario cognomegda", OWNER}
    assert "R2:genere:esclude" in cs["mario cognomegda"]["col"]
    assert "R2:registro:esclude" in cs[OWNER]["col"]
    assert not any(c.endswith(":esclude") for c in cs["anna verdi"]["col"])


def test_esclusioni_dure_solo_calendario_rifiutato():
    r = registrazione(("Speaker 1", "", 5))
    d = sig(
        s("R1-cal-invitato", "mario cognomegda", gruppo="calendario"),
        s("R1-cal-invitato", "nomegdb cognomegdb", gruppo="calendario"),
        s(
            "R1-cal-rifiutato",
            "nomegdb cognomegdb",
            direzione="esclude",
            gruppo="calendario-rifiuto",
        ),
        s(
            "R2-20",
            "mario",
            slot="Speaker 1",
            direzione="esclude",
            gruppo="chi_dice_il_nome",
            forza=0.75,
        ),
    )
    cs = G.candidati(r, "Speaker 1", d, {}, con_etichetta=False)
    assert "nomegdb cognomegdb" not in cs
    assert cs["mario cognomegda"]["col"]["R2:chi_dice_il_nome:esclude"][1] == pytest.approx(0.75)
    nessuna = G.candidati(r, "Speaker 1", d, {}, con_etichetta=False, esclusioni="nessuna")
    assert {"nomegdb cognomegdb", "mario cognomegda"} <= set(nessuna)


def test_pesi_iniziali_negativi_per_esclude_e_contro():
    w = G.pesi_iniziali(["R2:x:esclude", "R1:y:contro", "R3:z:a_favore"], {})
    assert w[0] < 0 and w[2] < 0 and w[4] > 0


def test_taratura_platt():
    rng = np.random.default_rng(1)
    xs = list(rng.uniform(0.6, 0.99, 400))
    ys = [
        int(rng.random() < 0.3) for _ in xs
    ]
    t = G.platt(xs, ys)
    assert G.tara(0.9, "altri", {"altri": t}) < 0.5
    assert G.tara(0.9, "owner", {"altri": t}) == pytest.approx(0.9)
    assert G.platt([0.5] * 3, [1, 0, 1])["a"] == 1.0


def test_corsia_nome_nuovo_non_conta_l_etichetta():
    assert G.corsia(0.97, ["plaud", "testo"]) == Lane.AUTO.value
    assert G.corsia(0.97, ["plaud", "testo"], nome_nuovo=True) == Lane.CONFIRM.value
    assert G.corsia(0.97, ["calendario", "testo"], nome_nuovo=True) == Lane.AUTO.value


def test_nome_di_battesimo_si_attacca_ai_nomi_interi_e_divide_la_forza():
    r = registrazione(("Speaker 1", "", 5))
    d = sig(
        s("R1-cal-invitato", "mario cognomegda", gruppo="calendario"),
        s("R1-cal-invitato", "mario verdi", gruppo="calendario"),
        s("R2-01", "mario", slot="Speaker 1", gruppo="vocativo", forza=0.6),
        s("R2-01", "caio", slot="Speaker 1", gruppo="vocativo", forza=0.6),
    )
    cs = G.candidati(r, "Speaker 1", d, {}, con_etichetta=False)
    assert "caio" not in cs
    pres, val, _ = cs["mario cognomegda"]["col"]["R2:vocativo:a_favore"]
    assert pres == pytest.approx(0.5) and val == pytest.approx(0.3)


def test_un_gruppo_conta_una_regola_sola_la_piu_forte():
    r = registrazione(("Speaker 1", "", 5))
    d = sig(
        s("R3-06-spezzati", "mario cognomegda", gruppo="stesso-giorno", forza=0.33),
        s("R3-15-gemella", "mario cognomegda", gruppo="stesso-giorno", forza=0.27),
    )
    cs = G.candidati(r, "Speaker 1", d, {}, con_etichetta=False)
    cols = [c for c in cs["mario cognomegda"]["col"] if c.startswith("R3:stesso-giorno")]
    assert cols == ["R3:stesso-giorno:a_favore"]
    assert cs["mario cognomegda"]["col"][cols[0]][2]["regola"] == "R3-06-spezzati"


def test_freddo_toglie_la_copresenza():
    r = registrazione(("Speaker 1", "", 5))
    d = sig(s("R3-01-coppia", "mario cognomegda", slot="Speaker 1", gruppo="copresenza"))
    assert "mario cognomegda" in G.candidati(r, "Speaker 1", d, {}, con_etichetta=False)
    assert "mario cognomegda" not in G.candidati(
        r, "Speaker 1", d, {}, con_etichetta=False, freddo=True
    )


def test_conferma_non_e_toglie_il_nome():
    r = registrazione(("Speaker 1", "", 5))
    d = sig(s("R3-10-tema", "mario cognomegda", gruppo="tema"))
    cs = G.candidati(
        r, "Speaker 1", d, {}, con_etichetta=False, conferma={"non_e": "Mario Cognomegda"}
    )
    assert "mario cognomegda" not in cs





def test_ungherese_uguale_alla_forza_bruta():
    rng = np.random.default_rng(7)
    for n, m in [(2, 3), (3, 3), (3, 5), (4, 6)]:
        C = rng.random((n, m))
        scelta = G.ungherese(C)
        best = min(
            itertools.permutations(range(m), n), key=lambda p: sum(C[i, p[i]] for i in range(n))
        )
        assert sum(C[i, scelta[i]] for i in range(n)) == pytest.approx(
            sum(C[i, best[i]] for i in range(n))
        )


def test_assegnazione_unicita_morbida():
    voci = [{"min": 10.0}, {"min": 10.0}, {"min": 0.5}]
    probs = [
        (["mario cognomegda", OWNER], np.array([0.6, 0.3]), 0.1),
        (["mario cognomegda", OWNER], np.array([0.7, 0.2]), 0.1),
        (["mario cognomegda"], np.array([0.9]), 0.1),
    ]
    out = G.assegna(voci, probs, {})

    assert sorted(out[:2]) == sorted(["mario cognomegda", OWNER])
    assert out[1] == "mario cognomegda" and out[2] == "mario cognomegda"


def test_assegnazione_rispetta_la_conferma_di_owner():
    voci = [{"min": 10.0}, {"min": 10.0}]
    probs = [
        (["mario cognomegda"], np.array([0.9]), 0.1),
        (["mario cognomegda"], np.array([0.5]), 0.5),
    ]
    out = G.assegna(voci, probs, {1: "mario cognomegda"})
    assert out[1] == "mario cognomegda" and out[0] != "mario cognomegda"





def test_impara_premia_il_gruppo_che_indovina():
    rng = np.random.default_rng(3)
    cols = ["R3:buono:a_favore", "R3:rumore:a_favore"]
    esempi = []
    for _ in range(200):
        n = 4
        X = np.zeros((n, 2 * len(cols) + 1))
        vero = int(rng.integers(n))
        X[vero, 0] = 1.0
        X[vero, 1] = 0.5
        k = int(rng.integers(n))
        X[k, 2] = 1.0
        X[k, 3] = 0.5
        esempi.append((X, np.zeros((n, len(G.FISSI_PARTENZA))), vero, 1.0))
    w, b = G.impara(esempi, cols, {}, dict(G.FISSI_PARTENZA))
    assert w[0] > 1.0
    assert abs(w[2]) < w[0] / 2


def test_probabilita_sommano_a_uno_con_nessuno():
    X = np.array([[1.0, 0.5, 0.0], [0.0, 0.0, 1.0]])
    F = np.zeros((2, len(G.FISSI_PARTENZA)))
    p, pn = G.probabilita(X, F, np.array([1.0, 1.0, 0.5]), 0.0, dict(G.FISSI_PARTENZA))
    assert p.sum() + pn == pytest.approx(1.0)





def test_corsia_auto_solo_con_due_famiglie():
    assert G.corsia(0.97, ["testo"]) == Lane.CONFIRM.value
    assert G.corsia(0.97, ["testo", "calendario"]) == Lane.AUTO.value
    assert G.corsia(0.94, ["testo", "calendario"]) == Lane.CONFIRM.value
    assert G.corsia(0.3, []) == Lane.CONTEXT.value
    assert G.corsia(0.1, [], confermato=True) == Lane.AUTO.value


def test_classi_r3_contano_come_una_famiglia():
    assert G.classe("R3:tema:a_favore") == G.classe("R3:rete:a_favore") == "incroci"
    assert G.classe("R2:vocativo:a_favore") == "testo"
    assert G.classe("R1:calendario:a_favore") != G.classe("R1:wa-chiamata:a_favore")


def _pesi(cols, w_pres):
    w = []
    for c in cols:
        w += [w_pres.get(c, 0.0), 0.0]
    w.append(0.0)
    return {"colonne": cols, "w": w, "b_nessuno": -2.0, "fissi": dict(G.FISSI_PARTENZA)}


def test_giudica_registrazione_auto_con_due_famiglie_forti():
    r = registrazione(("Speaker 1", "", 10), ("Speaker 2", "", 10))
    cols = ["R1:calendario:a_favore", "R2:vocativo:a_favore", "R3:tema:a_favore"]
    pesi = _pesi(
        cols, {"R1:calendario:a_favore": 3.0, "R2:vocativo:a_favore": 3.0, "R3:tema:a_favore": 1.0}
    )
    d = sig(
        s("R1-cal-a-due", "mario cognomegda", slot="Speaker 2", gruppo="calendario"),
        s("R2-01", "mario", slot="Speaker 2", gruppo="vocativo"),
        s("R3-10-tema", "mario cognomegda", gruppo="tema"),
    )
    out = G.giudica_registrazione(r, d, {}, pesi, {})
    v2 = next(p for p in out if p["slot"] == "Speaker 2")
    assert v2["proposta"]["nome"] == "mario cognomegda"
    assert v2["proposta"]["fiducia"] >= 0.95
    assert set(v2["proposta"]["famiglie_forti"]) >= {"calendario", "testo"}
    assert v2["lane"] == Lane.AUTO.value
    v1 = next(p for p in out if p["slot"] == "Speaker 1")
    assert v1["proposta"]["nome"] != "mario cognomegda"


def test_giudica_con_conferma_di_owner():
    r = registrazione(("Speaker 1", "", 10))
    pesi = _pesi(["R3:tema:a_favore"], {"R3:tema:a_favore": 1.0})
    out = G.giudica_registrazione(
        r, sig(), {}, pesi, {("f", "Speaker 1"): {"nome": "Nomegdb Cognomegdb"}}
    )
    assert out[0]["proposta"]["nome"] == "nomegdb cognomegdb"
    assert out[0]["confermato_da_owner"] and out[0]["lane"] == Lane.AUTO.value





def _proposta(
    lane,
    nome="mario cognomegda",
    fiducia=0.97,
    classe="generico",
    etichetta="",
    concorda=None,
    prov="-",
):
    return {
        "file_id": "f",
        "slot": "Speaker 2",
        "etichetta": etichetta,
        "classe": classe,
        "provenienza": prov,
        "minuti": 5,
        "proposta": {
            "nome": nome,
            "fiducia": fiducia,
            "nessuno": 0.01,
            "spinte": [
                {
                    "regola": "R2-01",
                    "gruppo": "R2:vocativo:a_favore",
                    "contributo": 2.0,
                    "prova": "Mario, senti",
                }
            ],
            "contro": [
                {
                    "regola": "R3-V2-fuori-finestra",
                    "gruppo": "R3:finestra:contro",
                    "contributo": -0.5,
                    "prova": "x",
                }
            ],
            "secondo": {"nome": "nomegdb cognomegdb", "fiducia": 0.02},
            "distacco": 0.95,
            "famiglie_forti": ["testo", "calendario"],
            "candidati": 3,
            "cambiata_dall_assegnazione": False,
        },
        "lane": lane,
        "confermato_da_owner": False,
        "concorda_con_etichetta": concorda,
    }


def test_risoluzione_auto_ha_il_nome_da_scrivere():
    res = G.a_risoluzione(_proposta(Lane.AUTO.value))
    assert isinstance(res, SpeakerResolution)
    assert res.proposed_name == "mario cognomegda" and res.corroborated and res.lane is Lane.AUTO
    assert res.best.name == "mario cognomegda"
    assert any(e.direction.value == "contradict" for e in res.best.evidence)
    assert res.plaud_label is None and not res.plaud_disagree


def test_risoluzione_da_chiedere_non_scrive():
    res = G.a_risoluzione(_proposta(Lane.CONFIRM.value, fiducia=0.7))
    assert res.proposed_name is None and not res.corroborated


def test_risoluzione_dissente_dal_nome_plaud():
    res = G.a_risoluzione(
        _proposta(
            Lane.CONFIRM.value,
            fiducia=0.7,
            classe="nome",
            etichetta="Nomegdb Cognomegdb",
            concorda=False,
            prov=G.PROV_PLAUD_O_TITOLARE,
        )
    )
    assert res.plaud_label == "Nomegdb Cognomegdb" and res.plaud_disagree
    assert res.provenance.value == "PLAUD_NATIVE"


def test_risoluzioni_per_file():
    doc = {"voci": [_proposta(Lane.AUTO.value)]}
    out = G.risoluzioni("f", doc)
    assert list(out) == ["Speaker 2"]
    from tools.plaud.pl_write_policy import WriteAction, decide_write

    assert decide_write(out["Speaker 2"]).action is WriteAction.WRITE_CERTAIN





def test_la_provenienza_incerta_e_quella_del_quadro():
    from tools.plaud import pl_quadro

    assert G.PROV_INCERTA == pl_quadro.PROV_INCERTA


def _con_provenienza(r: dict, prov: str) -> dict:
    for v in r["voci"]:
        v["prov"] = prov
    return r


def test_proposte_tutte_tiene_le_voci_nostre_non_sicure():
    ""

    pesi = _pesi(["R3:tema:a_favore"], {"R3:tema:a_favore": 1.0})
    for prov in ("noi_incerta", "noi", G.PROV_PLAUD_O_TITOLARE):
        r = _con_provenienza(registrazione(("Speaker 1", "Nomegdb Cognomegdb", 10)), prov)
        out = G.proposte_tutte([r], {}, {}, pesi, {})
        assert [(p["slot"], p["provenienza"]) for p in out] == [("Speaker 1", prov)]

    r = _con_provenienza(registrazione(("Speaker 1", "Nomegdb Cognomegdb", 10)), "altro")
    assert G.proposte_tutte([r], {}, {}, pesi, {}) == []


def test_la_voce_nostra_non_sicura_non_e_argento_ed_e_della_macchina():
    ""

    voci = [("Speaker 1", "Nomegdb Cognomegdb", 10)]
    assert G.argento([_con_provenienza(registrazione(*voci), "noi_incerta")]) == []
    assert G.argento([_con_provenienza(registrazione(*voci), "noi")]) == []
    assert G.argento([registrazione(*voci)]) == [(0, 0)]
    res = G.a_risoluzione(
        _proposta(
            Lane.CONFIRM.value, classe="nome", etichetta="Nomegdb Cognomegdb", prov="noi_incerta"
        )
    )
    assert res.provenance.value == "MACHINE_WRITTEN"
    noi = G.a_risoluzione(
        _proposta(Lane.CONFIRM.value, classe="nome", etichetta="Nomegdb Cognomegdb", prov="noi")
    )
    assert res.to_dict() == noi.to_dict()


def test_stessa_voce_porta_solo_il_nome_confermato_da_owner():
    r = registrazione(("Speaker 1", "", 5))
    att = s(
        "R3-12-stessa-voce",
        slot="Speaker 1",
        tipo="attributo",
        gruppo="stessa-voce",
        attributo={"stessa_voce_di": [{"file_id": "g", "slot": "Speaker 2"}]},
    )
    d = sig(att)
    senza = G.candidati(r, "Speaker 1", d, {}, con_etichetta=False)
    assert set(senza) == {OWNER}
    con = G.candidati(
        r,
        "Speaker 1",
        d,
        {},
        con_etichetta=False,
        conferme={("g", "Speaker 2"): {"nome": "Nomegdb Cognomegdb"}},
    )
    assert con["nomegdb cognomegdb"]["fissi"] == {"stessa_voce_confermata": 1.0}





def test_due_conferme_con_lo_stesso_nome_restano_tutte_e_due():
    voci = [{"min": 10.0}, {"min": 10.0}, {"min": 10.0}]
    probs = [
        (["mario cognomegda"], np.array([0.9]), 0.1),
        (["mario cognomegda"], np.array([0.9]), 0.1),
        (["mario cognomegda", OWNER], np.array([0.6, 0.3]), 0.1),
    ]
    out = G.assegna(voci, probs, {0: "mario cognomegda", 1: "mario cognomegda"})
    assert out[0] == "mario cognomegda" and out[1] == "mario cognomegda"
    assert out[2] != "mario cognomegda"


def test_non_c_era_vale_per_tutte_le_voci_della_registrazione():
    r = registrazione(("Speaker 1", "", 5), ("Speaker 2", "", 5))
    d = sig(s("R3-10-tema", "nomedue cognomedue", gruppo="tema"))
    conferme = {
        ("f", "Speaker 1"): {"non_e": "Nomedue Cognomedue", "non_c_era": "Nomedue Cognomedue"}
    }
    cs = G.candidati(r, "Speaker 2", d, {}, con_etichetta=False, conferma=None, conferme=conferme)
    assert "nomedue cognomedue" not in cs


def test_non_e_su_un_nome_di_battesimo_toglie_i_nomi_interi():
    r = registrazione(("Speaker 1", "", 5))
    d = sig(s("R3-10-tema", "nomeuno de cognomeuno", gruppo="tema"))
    cs = G.candidati(r, "Speaker 1", d, {}, con_etichetta=False, conferma={"non_e": "Nomeuno"})
    assert "nomeuno de cognomeuno" not in cs


def test_si_su_un_nome_di_battesimo_fissa_il_nome_intero():
    r = registrazione(("Speaker 1", "", 10))
    pesi = _pesi(["R3:tema:a_favore"], {"R3:tema:a_favore": 1.0})
    d = sig(s("R3-10-tema", "nomeuno de cognomeuno", gruppo="tema"))
    out = G.giudica_registrazione(r, d, {}, pesi, {("f", "Speaker 1"): {"nome": "Nomeuno"}})
    assert out[0]["proposta"]["nome"] == "nomeuno de cognomeuno"


def test_nome_vero_dei_lotti_vecchi_e_non_so(tmp_path, monkeypatch):
    p = tmp_path / "conferme-owner.jsonl"
    p.write_text(
        '{"file_id": "f", "slot": "Speaker 1", "non_e": "Mario Cognomegda", "nome_vero": "Nomegdb Cognomegdb"}\n'
        '{"file_id": "f", "slot": "Speaker 2", "non_so": true}\n'
    )
    monkeypatch.setattr(G, "QUADRO", tmp_path)
    c = G.carica_conferme()
    assert c[("f", "Speaker 1")]["nome"] == "Nomegdb Cognomegdb"
    assert ("f", "Speaker 2") not in c


def test_voce_mista_non_va_mai_da_sola():
    assert (
        G._corsia_voce(
            0.99, ["calendario", "testo"], False, True, "mario cognomegda", {"voce_mista": True}
        )
        == Lane.CONFIRM.value
    )
    assert (
        G._corsia_voce(0.99, ["calendario", "testo"], False, True, None, None) == Lane.CONTEXT.value
    )


def test_le_proposte_portano_i_primi_tre():
    r = registrazione(("Speaker 1", "", 10))
    pesi = _pesi(["R3:tema:a_favore"], {"R3:tema:a_favore": 1.0})
    d = sig(
        s("R3-10-tema", "mario cognomegda", gruppo="tema"),
        s("R3-10-tema", "nomegdb cognomegdb", gruppo="tema"),
    )
    out = G.giudica_registrazione(r, d, {}, pesi, {})
    primi = out[0]["proposta"]["primi"]
    assert 1 <= len(primi) <= 3 and all("nome" in x and "grezza" in x for x in primi)


def test_nome_di_battesimo_non_si_attacca_al_rumore_di_r3():
    ""
    r = registrazione(("Speaker 1", "", 5))
    d = sig(
        s("R3-10-tema", "nometre cognometre", gruppo="tema"),
        s("R3-07-rete-14g", "nometre cognometre", gruppo="rete"),
        s("R2-01", "nometre", slot="Speaker 1", gruppo="vocativo", forza=0.6),
    )
    cs = G.candidati(r, "Speaker 1", d, {"nometre": "nometre cognometre"}, con_etichetta=False)
    assert "R2:vocativo:a_favore" not in cs.get("nometre cognometre", {"col": {}})["col"]


def test_stesso_primo_e_ultimo_nome():
    assert G.stesso("nomequattro cognomequattro", "nomequattro secondonome cognomequattro")
    assert G.stesso("nomequattro secondonome cognomequattro", "nomequattro cognomequattro")
    assert G.stesso("mario cognomegda", "mario cognomegda") and G.stesso(
        "mario", "mario cognomegda"
    )
    assert not G.stesso("nomedue cognomesei", "nomedue cognomedue")
    assert not G.stesso("nomequattro cognomequattro", "nomecinque cognomequattro") and not G.stesso(
        "mario", "nomegdb"
    )
    assert not G.stesso(None, "mario cognomegda") and not G.stesso("mario cognomegda", "")

    assert not G.stesso("nomeuno de cognomeuno", "nomeuno de cognomeotto")


def test_la_riga_del_vero_preferisce_il_nome_identico():
    nomi = [
        "nomequattro cognomequattro",
        "nomequattro secondonome cognomequattro",
        "nomegdb cognomegdb",
    ]
    assert G.riga_del_vero(nomi, "nomequattro secondonome cognomequattro") == 1
    assert (
        G.riga_del_vero(
            ["nomequattro cognomequattro", "nomegdb cognomegdb"],
            "nomequattro secondonome cognomequattro",
        )
        == 0
    )
    assert G.riga_del_vero(nomi, "mario cognomegda") == -1 and G.riga_del_vero(nomi, None) == -1


def test_chi_impara_prende_il_nome_identico_e_non_quello_piu_corto(monkeypatch):
    ""
    col = {"R1:calendario:a_favore": (1.0, 0.9, {"regola": "R1", "prova": "p"})}
    cs = {
        n: {"col": dict(col), "fissi": {}}
        for n in ("nomequattro cognomequattro", "nomequattro secondonome cognomequattro")
    }
    monkeypatch.setattr(G, "candidati", lambda *a, **k: cs)
    r = {
        "id": "f",
        "voci": [{"slot": "Speaker 1", "nome": "nomequattro secondonome cognomequattro"}],
    }
    es, _, cols = G.esempi_da([r], [(0, 0)], {}, {})
    assert G.matrice(cs, cols)[0][es[0][2]] == "nomequattro secondonome cognomequattro"


def test_il_nome_di_battesimo_del_titolare_va_al_titolare():

    assert G.risolvi_nome(G._NOME_OWNER_BATTESIMO, set(), {}) == [OWNER]
    assert G.risolvi_nome(G._NOME_OWNER_BATTESIMO.upper(), set(), {}) == [OWNER]
    assert G.risolvi_nome("marco", {"marco rossi"}, {}) == ["marco rossi"]


def test_la_riga_del_titolare_legge_le_voci_finte():

    import json
    from pathlib import Path

    f = Path(__file__).resolve().parents[1] / "fixtures" / "privato" / "sb_plaud.json"
    voci = json.loads(f.read_text(encoding="utf-8"))
    assert voci["OWNER"].split()[0] == G._NOME_OWNER_BATTESIMO
