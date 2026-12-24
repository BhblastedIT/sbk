""


from __future__ import annotations

from collections import defaultdict

import pytest

from tools.plaud.pl_types import Lane
from tools.plaud.regole import giudizio as G

OWNER = G.OWNER_CANONICO


@pytest.fixture(autouse=True)
def _senza_kb(monkeypatch):
    monkeypatch.setattr(G, "nome_intero", lambda n: n)


def reg(*voci):
    return {"id": "f", "data": "2026-11-18", "titolo": "",
            "voci": [{"slot": sl, "etichetta": "", "classe": "generico", "prov": "-", "livello": "", "min": m, "nome": ""}
                     for sl, m in voci]}


def attr(slot, regola, a):
    return {"file_id": "f", "slot": slot, "tipo": "attributo", "regola": regola, "gruppo": "x", "direzione": "a_favore",
            "forza": 0.0, "punteggio": None, "attributo": a, "prova": "p"}


def voce(slot, nome, regola="R1-cal-invitato", gruppo="calendario", forza=0.9):
    return {"file_id": "f", "slot": slot, "tipo": "voce", "nome": nome, "direzione": "a_favore", "regola": regola,
            "gruppo": gruppo, "forza": forza, "punteggio": None, "prova": "p", "attributo": None}


def sig(*righe):
    d = {"roster": [], "voce": defaultdict(list), "attr": defaultdict(list)}
    for r in righe:
        (d["attr"] if r["tipo"] == "attributo" else d["voce"])[r["slot"]].append(r)
    return d


def pesi():
    cols = ["R1:calendario:a_favore"]
    return {"colonne": cols, "w": [3.0, 0.0, 0.0], "b_nessuno": -1.0, "fissi": dict(G.FISSI_PARTENZA),
            "owner": G.OWNER_PARTENZA}


def per_slot(out):
    return {o["slot"]: o for o in out}


def test_owner_va_sulla_voce_che_parla_come_lui_non_su_quella_che_parla_di_piu():
    r = reg(("Speaker 1", 40), ("Speaker 2", 10))
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": -1.0, "p": 0.02, "pezzi": 20}),
            attr("Speaker 2", "R2-40", {"stile_owner": 0.9, "p": 0.97, "pezzi": 6}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert o["Speaker 2"]["proposta"]["nome"] == OWNER
    assert o["Speaker 1"]["proposta"]["nome"] != OWNER


def test_owner_assente_quando_nessuna_voce_gli_somiglia():
    r = reg(("Speaker 1", 20), ("Speaker 2", 15))
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": -1.4, "p": 0.001, "pezzi": 20}),
            attr("Speaker 1", "R4-voce", {"owner_logodds": -3.11, "owner_coseno": 0.2}),
            attr("Speaker 2", "R2-40", {"stile_owner": -1.1, "p": 0.003, "pezzi": 15}),
            attr("Speaker 2", "R4-voce", {"owner_logodds": -3.11, "owner_coseno": 0.25}))
    out = G.giudica_registrazione(r, d, {}, pesi(), {})
    assert all(o["proposta"]["nome"] != OWNER for o in out)
    assert out[0]["owner"]["assente"] > 0.9


def test_voci_della_stessa_persona_prendono_lo_stesso_nome_anche_owner():
    r = reg(("Speaker 1", 3), ("Speaker 2", 8), ("Speaker 3", 7), ("Speaker 4", 4))
    d = sig(attr("Speaker 1", "R4-voce", {"owner_logodds": 2.25, "stessa_persona": ["Speaker 4"]}),
            attr("Speaker 4", "R4-voce", {"owner_logodds": 3.15, "stessa_persona": ["Speaker 1"]}),
            attr("Speaker 2", "R4-voce", {"owner_logodds": -3.11, "stessa_persona": ["Speaker 3"]}),
            attr("Speaker 3", "R4-voce", {"owner_logodds": -3.11, "stessa_persona": ["Speaker 2"]}),
            voce("Speaker 2", "ipsumvox loremfinto"))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert o["Speaker 1"]["proposta"]["nome"] == OWNER and o["Speaker 4"]["proposta"]["nome"] == OWNER
    assert (
        o["Speaker 2"]["proposta"]["nome"]
        == "ipsumvox loremfinto"
        == o["Speaker 3"]["proposta"]["nome"]
    )
    assert o["Speaker 1"]["gruppo"] == ["Speaker 1", "Speaker 4"]


def test_voce_di_fondo_senza_persona_e_mai_owner_si_chiede_rumore():
    ""
    r = reg(("Speaker 1", 30), ("Speaker 2", 3))
    d = sig(
        attr("Speaker 2", "R4-voce", {"fondo": 1.0, "owner_logodds": 3.15}),
        voce("Speaker 2", "persona tre"),
    )
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert o["Speaker 2"]["tipo"] == "fondo"
    assert o["Speaker 2"]["proposta"]["nome"] == G.RUMORE
    assert o["Speaker 2"]["non_persona"] == "rumore"
    assert o["Speaker 2"]["lane"] == Lane.CONFIRM.value


FORMA_RESIDUO = {"seg": 3, "parole": 4, "corti": 3, "panino": 0, "q": 0}
FORMA_PARLA = {"seg": 60, "parole": 900, "corti": 5, "panino": 2, "q": 8}


def test_residuo_corto_si_chiede_rumore_una_voce_vera_no():
    r = reg(("Speaker 1", 30), ("Speaker 2", 20), ("Speaker 3", 0.2))
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": 1.0, "p": 0.99, "pezzi": 20}),
            attr("Speaker 2", "R2-42", {"forma": FORMA_PARLA}),
            attr("Speaker 3", "R2-42", {"forma": FORMA_RESIDUO}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert (
        o["Speaker 3"]["proposta"]["nome"] == G.RUMORE
        and o["Speaker 3"]["lane"] == Lane.CONFIRM.value
    )
    assert o["Speaker 2"]["proposta"]["nome"] is None
    assert (
        G.p_residuo(FORMA_RESIDUO, 0.2, 50.2, 3)
        >= G.SOGLIA_RESIDUO
        > G.p_residuo(FORMA_PARLA, 20, 50.2, 3)
    )
    assert G.p_residuo(None, 0.2, 50.2, 3) is None


def test_mai_rumore_dove_owner_e_probabile():
    r = reg(("Speaker 1", 30), ("Speaker 2", 0.3))
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": -1.0, "p": 0.01, "pezzi": 20}),
            attr("Speaker 2", "R2-40", {"stile_owner": 1.2, "p": 0.99, "pezzi": 1}),
            attr("Speaker 2", "R4-voce", {"owner_logodds": 3.15}),
            attr("Speaker 2", "R2-42", {"forma": FORMA_RESIDUO}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert not G.non_persona(o["Speaker 2"]["proposta"]["nome"])


def test_cameriere_con_tre_tipi_di_frasi_di_servizio_non_con_due():
    r = reg(("Speaker 1", 30), ("Speaker 2", 1.0), ("Speaker 3", 1.0))
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": 1.0, "p": 0.99, "pezzi": 20}),
            attr("Speaker 2", "R2-41", {"servizio": 3, "tipi": ["conto", "dolce", "porto"]}),
            attr("Speaker 2", "R2-42", {"forma": FORMA_PARLA}),
            attr("Speaker 3", "R2-41", {"servizio": 2, "tipi": ["conto", "porto"]}),
            attr("Speaker 3", "R2-42", {"forma": FORMA_PARLA}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert (
        o["Speaker 2"]["proposta"]["nome"] == G.CAMERIERE
        and o["Speaker 2"]["lane"] == Lane.CONFIRM.value
    )
    assert (
        o["Speaker 2"]["proposta"]["spinte"][0]["prova"]
        == "dice frasi di chi serve al tavolo, come conto, dolce e porto"
    )
    assert o["Speaker 3"]["proposta"]["nome"] != G.CAMERIERE


def test_fondo_detto_da_owner_diventa_rumore_e_un_nome_gia_messo_resta():
    r = reg(("Speaker 1", 30), ("Speaker 2", 2.0), ("Speaker 3", 0.2), ("Speaker 4", 0.2))
    r["voci"][2].update(
        {
            "etichetta": "Nomegva Cognomegva",
            "classe": "nome",
            "prov": G.PROV_PLAUD_O_TITOLARE,
            "nome": "nomegva cognomegva",
        }
    )

    r["voci"][3].update(
        {"etichetta": "nomeuno", "classe": "nome", "prov": G.PROV_PLAUD_O_TITOLARE, "nome": ""}
    )
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": 1.0, "p": 0.99, "pezzi": 20}),
            attr("Speaker 3", "R2-42", {"forma": FORMA_RESIDUO}),
            attr("Speaker 4", "R2-42", {"forma": FORMA_RESIDUO}))
    conf = {
        ("f", "Speaker 2"): {
            "file_id": "f",
            "slot": "Speaker 2",
            "non_e": "Titolare Esempio",
            "fondo": True,
        }
    }
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), conf))
    assert o["Speaker 2"]["proposta"]["nome"] == G.RUMORE
    assert o["Speaker 2"]["proposta"]["spinte"][0]["prova"] == "l'hai detto tu, voce di fondo"
    assert o["Speaker 3"]["proposta"]["nome"] == "nomegva cognomegva"
    assert not G.non_persona(o["Speaker 4"]["proposta"]["nome"])
    fr = per_slot(
        G.giudica_registrazione(r, d, {}, pesi(), conf, freddo=True, nascondi={"Speaker 4"})
    )
    assert fr["Speaker 4"]["proposta"]["nome"] == G.RUMORE


def test_non_e_owner_detto_da_owner_vale_sul_gruppo():
    r = reg(("Speaker 1", 10), ("Speaker 2", 10))
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": 1.0, "p": 0.99, "pezzi": 10}))
    conf = {("f", "Speaker 1"): {"file_id": "f", "slot": "Speaker 1", "non_e": "Titolare Esempio"}}
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), conf))
    assert o["Speaker 1"]["proposta"]["nome"] != OWNER


def test_owner_in_auto_solo_con_stile_e_voce_e_mai_su_voce_mista():
    assert G.corsia_owner(0.99, {"stile_p": 0.97, "owner_logodds": 3.15}, False)[0] == Lane.AUTO.value
    assert (
        G.corsia_owner(0.99, {"stile_p": 0.97}, False)[0] == Lane.CONFIRM.value
    )
    assert G.corsia_owner(0.99, {"stile_p": 0.97, "owner_logodds": 3.15}, True)[0] == Lane.CONFIRM.value
    assert G.corsia_owner(0.4, {}, False)[0] == Lane.CONTEXT.value


def test_voce_conosciuta_che_non_somiglia_toglie_il_nome():
    r = reg(("Speaker 1", 20), ("Speaker 2", 20))
    d = sig(voce("Speaker 2", "ipsumvox loremfinto"),
            attr("Speaker 2", "R4-voce", {"voci_note": {"ipsumvox loremfinto": 0.1}}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert (
        o["Speaker 2"]["proposta"]["nome"] != "ipsumvox loremfinto"
        or o["Speaker 2"]["lane"] == Lane.CONTEXT.value
    )


def test_senza_modello_di_owner_resta_il_giudizio_vecchio():
    r = reg(("Speaker 1", 20))
    p = pesi()
    p.pop("owner")
    out = G.giudica_registrazione(r, sig(), {}, p, {})
    assert "owner" not in out[0]


def test_voce_gemella_di_una_confermata_prende_quel_nome_da_chiedere():
    r = reg(("Speaker 1", 20), ("Speaker 2", 5))
    d = sig(attr("Speaker 2", "R4-voce", {"stessa_persona": ["Speaker 1"]}))
    conf = {("f", "Speaker 1"): {"file_id": "f", "slot": "Speaker 1", "nome": "Sempronio"}}
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), conf))
    assert o["Speaker 2"]["proposta"]["nome"] == "sempronio"
    assert o["Speaker 2"]["lane"] == Lane.CONFIRM.value


def test_ipotesi_dai_soli_incroci_non_si_mostra():
    ""
    r = reg(("Speaker 1", 20), ("Speaker 2", 20))
    d = sig(voce("Speaker 2", "persona quattro", regola="R3-10-tema", gruppo="tema", forza=0.3))
    p = pesi()
    p["colonne"] = ["R1:calendario:a_favore", "R3:tema:a_favore"]
    p["w"] = [3.0, 0.0, 1.0, 0.0, 0.0]
    o = per_slot(G.giudica_registrazione(r, d, {}, p, {}))
    assert o["Speaker 2"]["proposta"]["nome"] is None
    assert o["Speaker 2"]["ipotesi_tolta"] == "persona quattro"
    assert o["Speaker 2"]["lane"] == Lane.CONTEXT.value


def test_ipotesi_col_calendario_resta():
    r = reg(("Speaker 1", 20), ("Speaker 2", 20))
    d = sig(voce("Speaker 2", "ipsumvox loremfinto", forza=0.2))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert o["Speaker 2"]["ipotesi_tolta"] is None


def test_ipotesi_tolta_non_lascia_i_suoi_perche():
    r = reg(("Speaker 1", 20), ("Speaker 2", 20))
    d = sig(voce("Speaker 2", "persona quattro", regola="R3-10-tema", gruppo="tema", forza=0.3))
    p = pesi()
    p["colonne"] = ["R1:calendario:a_favore", "R3:tema:a_favore"]
    p["w"] = [3.0, 0.0, 1.0, 0.0, 0.0]
    o = per_slot(G.giudica_registrazione(r, d, {}, p, {}))
    assert o["Speaker 2"]["proposta"]["spinte"] == []


def test_domanda_dai_soli_incroci_non_si_fa():
    ""
    r = reg(("Speaker 1", 20), ("Speaker 2", 20))
    d = sig(voce("Speaker 2", "persona quattro", regola="R3-10-tema", gruppo="tema", forza=0.9))
    p = pesi()
    p["colonne"] = ["R1:calendario:a_favore", "R3:tema:a_favore"]
    p["w"] = [3.0, 0.0, 6.0, 6.0, 0.0]
    o = per_slot(G.giudica_registrazione(r, d, {}, p, {}))
    assert o["Speaker 2"]["proposta"]["nome"] is None
    assert o["Speaker 2"]["ipotesi_tolta"] == "persona quattro"


def _lib(primo, c1, c2):
    return {"primo": primo, "c1": c1, "c2": c2, "secondo": "altro nome", "registrazioni": 3}


def test_libreria_delle_voci_si_chiede_se_vicina_e_staccata():
    r = reg(("Speaker 1", 30), ("Speaker 2", 10), ("Speaker 3", 10), ("Speaker 4", 10))
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": 1.0, "p": 0.99, "pezzi": 20}),
            attr("Speaker 2", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.82, 0.50)}),
            attr("Speaker 3", "R4-voce", {"libreria": _lib("nomegvb cognomegvb", 0.82, 0.70)}),
            attr("Speaker 4", "R4-voce", {"libreria": _lib("nomegvc cognomegvc", 0.65, 0.30)}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    p2 = o["Speaker 2"]
    assert p2["proposta"]["nome"] == "nomegva cognomegva" and p2["lane"] == Lane.CONFIRM.value
    assert (
        p2["da_libreria"] == "nomegva cognomegva"
        and "Nomegva Cognomegva" in p2["proposta"]["spinte"][0]["prova"]
    )
    assert (
        o["Speaker 3"]["proposta"]["nome"] != "nomegvb cognomegvb"
    )
    assert o["Speaker 4"]["proposta"]["nome"] != "nomegvc cognomegvc"


def test_libreria_mai_due_volte_lo_stesso_nome_ne_su_owner_ne_sul_fondo():
    r = reg(("Speaker 1", 30), ("Speaker 2", 10), ("Speaker 3", 10), ("Speaker 4", 10))
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": 1.0, "p": 0.99, "pezzi": 20}),
            attr("Speaker 1", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.9, 0.4)}),
            attr("Speaker 2", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.85, 0.4)}),
            attr("Speaker 3", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.80, 0.4)}),
            attr("Speaker 4", "R4-voce", {"fondo": 0.95, "libreria": _lib("nomegvc cognomegvc", 0.9, 0.4)}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert o["Speaker 1"]["proposta"]["nome"] == G.OWNER_CANONICO
    nomi = [o[s]["proposta"]["nome"] for s in ("Speaker 2", "Speaker 3")]
    assert nomi.count("nomegva cognomegva") == 1
    assert o["Speaker 4"]["proposta"]["nome"] != "nomegvc cognomegvc"


def test_nel_gruppo_owner_resta_solo_sulle_voci_che_hanno_la_sua_voce():
    r = reg(("Speaker 1", 10), ("Speaker 2", 6), ("Speaker 3", 6))
    d = sig(attr("Speaker 1", "R4-voce", {"owner_logodds": 3.15, "stessa_persona": ["Speaker 2", "Speaker 3"]}),
            attr("Speaker 2", "R4-voce", {"owner_logodds": -0.81, "stessa_persona": ["Speaker 1", "Speaker 3"]}),
            attr("Speaker 3", "R4-voce", {"owner_logodds": 2.25, "stessa_persona": ["Speaker 1", "Speaker 2"]}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))
    assert o["Speaker 1"]["proposta"]["nome"] == OWNER and o["Speaker 3"]["proposta"]["nome"] == OWNER
    assert o["Speaker 2"]["proposta"]["nome"] != OWNER


def test_libreria_non_propone_chi_owner_ha_escluso():
    r = reg(("Speaker 1", 30), ("Speaker 2", 10), ("Speaker 3", 10))
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": 1.0, "p": 0.99, "pezzi": 20}),
            attr("Speaker 2", "R4-voce", {"libreria": _lib("persona due", 0.85, 0.4)}),
            attr("Speaker 3", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.85, 0.4)}))
    conf = {("f", "Speaker 2"): {"file_id": "f", "slot": "Speaker 2", "non_e": "Persona Due"},
            ("f", "Speaker 9"): {"file_id": "f", "slot": "Speaker 9", "non_c_era": "Nomegva Cognomegva"}}
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), conf))
    assert o["Speaker 2"]["proposta"]["nome"] != "persona due"
    assert o["Speaker 3"]["proposta"]["nome"] != "nomegva cognomegva"





def pesi_incroci():
    p = pesi()
    p["colonne"] = ["R1:calendario:a_favore", "R3:tema:a_favore"]
    p["w"] = [3.0, 0.0, 6.0, 6.0, 0.0]
    return p


def con_owner(*voci):
    ""
    return reg(*voci, ("Speaker 9", 30))


def e_owner():
    return attr("Speaker 9", "R2-40", {"stile_owner": 1.4, "p": 0.99, "pezzi": 20})


def incroci(slot, nome):
    return voce(slot, nome, regola="R3-10-tema", gruppo="tema", forza=0.9)


def test_incroci_e_libreria_concordi_danno_il_nome_da_chiedere():
    ""
    r = con_owner(("Speaker 1", 20), ("Speaker 2", 20))
    d = sig(e_owner(), incroci("Speaker 2", "nomegva cognomegva"),
            attr("Speaker 2", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.85, 0.40)}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi_incroci(), {}))["Speaker 2"]
    assert o["proposta"]["nome"] == "nomegva cognomegva" == o["da_libreria"] == o["ipotesi_tolta"]
    assert o["lane"] == Lane.CONFIRM.value
    assert o["proposta"]["famiglie_forti"] == ["voce"]


def test_lo_stesso_nome_a_vista_su_un_altra_voce_resta_fuori_dalla_libreria():
    r = con_owner(("Speaker 1", 20), ("Speaker 2", 20))
    d = sig(e_owner(), voce("Speaker 1", "nomegva cognomegva"),
            attr("Speaker 2", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.85, 0.40)}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi_incroci(), {}))
    assert o["Speaker 1"]["proposta"]["nome"] == "nomegva cognomegva"
    assert o["Speaker 2"]["proposta"]["nome"] is None and o["Speaker 2"]["da_libreria"] is None


def test_lo_stesso_nome_a_vista_resta_fuori_anche_se_tolto_su_una_voce_prima():
    ""
    r = con_owner(("Speaker 1", 0.8), ("Speaker 2", 20))
    d = sig(e_owner(), incroci("Speaker 1", "nomegva cognomegva"), voce("Speaker 2", "nomegva cognomegva"),
            attr("Speaker 1", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.85, 0.40)}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi_incroci(), {}))
    assert o["Speaker 2"]["proposta"]["nome"] == "nomegva cognomegva"
    assert o["Speaker 1"]["ipotesi_tolta"] == "nomegva cognomegva"
    assert o["Speaker 1"]["proposta"]["nome"] is None


def test_lo_stesso_nome_tolto_su_due_voci_va_a_una_sola():
    r = con_owner(("Speaker 1", 0.8), ("Speaker 2", 20))
    d = sig(e_owner(), incroci("Speaker 1", "nomegva cognomegva"), incroci("Speaker 2", "nomegva cognomegva"),
            attr("Speaker 1", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.85, 0.40)}),
            attr("Speaker 2", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.85, 0.40)}))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi_incroci(), {}))
    due = [o["Speaker 1"], o["Speaker 2"]]
    assert {x["ipotesi_tolta"] for x in due} == {"nomegva cognomegva"}
    assert sorted(str(x["proposta"]["nome"]) for x in due) == ["None", "nomegva cognomegva"]


def test_nome_confermato_da_owner_resta_fuori_dalla_libreria():
    r = con_owner(("Speaker 1", 20), ("Speaker 2", 20))
    d = sig(e_owner(), incroci("Speaker 2", "nomegva cognomegva"),
            attr("Speaker 2", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.85, 0.40)}))
    conf = {("f", "Speaker 1"): {"file_id": "f", "slot": "Speaker 1", "nome": "Nomegva Cognomegva"}}
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi_incroci(), conf))
    assert (
        o["Speaker 1"]["confermato_da_owner"]
        and o["Speaker 2"]["proposta"]["nome"] != "nomegva cognomegva"
    )


def test_nome_confermato_o_gemello_su_una_voce_dopo_resta_fuori_dalla_libreria():
    ""
    r = con_owner(("Speaker 1", 20), ("Speaker 2", 20), ("Speaker 3", 5))
    d = sig(e_owner(), attr("Speaker 1", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.85, 0.40)}),
            attr("Speaker 3", "R4-voce", {"stessa_persona": ["Speaker 2"]}))
    conf = {("f", "Speaker 2"): {"file_id": "f", "slot": "Speaker 2", "nome": "Nomegva Cognomegva"}}
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi_incroci(), conf))
    assert (
        o["Speaker 2"]["confermato_da_owner"]
        and o["Speaker 3"]["proposta"]["nome"] == "nomegva cognomegva"
    )
    assert o["Speaker 1"]["proposta"]["nome"] is None and o["Speaker 1"]["da_libreria"] is None


def test_nome_tolto_corsia_contesto():
    r = reg(("Speaker 1", 20), ("Speaker 2", 20))
    d = sig(incroci("Speaker 2", "persona quattro"))
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi_incroci(), {}))["Speaker 2"]
    assert o["ipotesi_tolta"] == "persona quattro" and o["proposta"]["fiducia_grezza"] > 0.5
    assert o["proposta"]["nome"] is None and o["lane"] == Lane.CONTEXT.value


def test_solo_incroci():
    assert G.solo_incroci([]) and G.solo_incroci(["incroci"])
    assert not G.solo_incroci(["incroci", "calendario"]) and not G.solo_incroci(["plaud"])





def test_frasi_a_vista_col_nome_e_senza_punteggi():
    assert G.a_vista("nomeuno de cognomeuno") == "Nomeuno De Cognomeuno"
    assert G.a_vista("loremx d'ipsumy") == "Loremx D'Ipsumy" and G.a_vista(None) == ""
    assert (
        G.frase_libreria("nomegva cognomegva", 3)
        == "la voce è quella di Nomegva Cognomegva in altre 3 registrazioni"
    )
    for n in (1, 0, None):
        assert (
            G.frase_libreria("nomegva cognomegva", n)
            == "la voce è quella di Nomegva Cognomegva in un'altra registrazione"
        )
    assert G.frase_cameriere(["altro", "conto"]) == "dice frasi di chi serve al tavolo, come conto"
    assert (
        G.frase_cameriere([]) == "dice frasi di chi serve al tavolo" == G.frase_cameriere(["altro"])
    )


def test_nelle_frasi_nessun_due_punti_ne_parentesi():
    r = reg(
        ("Speaker 1", 30),
        ("Speaker 2", 10),
        ("Speaker 3", 2),
        ("Speaker 4", 1),
        ("Speaker 5", 0.2),
        ("Speaker 6", 3),
    )
    d = sig(attr("Speaker 1", "R2-40", {"stile_owner": 1.0, "p": 0.99, "pezzi": 20}),
            attr("Speaker 2", "R4-voce", {"libreria": _lib("nomegva cognomegva", 0.82, 0.50)}),
            attr("Speaker 3", "R4-voce", {"fondo": 1.0}),
            attr("Speaker 4", "R2-41", {"servizio": 3, "tipi": ["conto", "dolce", "porto"]}),
            attr("Speaker 5", "R2-42", {"forma": FORMA_RESIDUO}),
            attr("Speaker 6", "R4-voce", {"fondo": 0.75}))
    conf = {("f", "Speaker 3"): {"file_id": "f", "slot": "Speaker 3", "fondo": True}}
    o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), conf))
    frasi = {s: o[s]["proposta"]["spinte"][0]["prova"] for s in list(o) if s != "Speaker 1"}
    assert frasi == {
        "Speaker 2": "la voce è quella di Nomegva Cognomegva in altre 3 registrazioni",
        "Speaker 3": "l'hai detto tu, voce di fondo",
        "Speaker 4": "dice frasi di chi serve al tavolo, come conto, dolce e porto",
        "Speaker 5": "pezzi corti di altre voci, come quelli che chiudevi con «R»",
        "Speaker 6": "voce lontana per il 75% del tempo",
    }
    assert not any(":" in f or "(" in f for f in frasi.values())


def test_voce_lontana_la_frase_segue_la_quota():
    for fondo, frase in (
        (1.0, "per tutto il tempo"),
        (0.88, "per l'88% del tempo"),
        (0.9, "per il 90% del tempo"),
    ):
        r = reg(("Speaker 1", 30), ("Speaker 2", 3))
        d = sig(e_owner() | {"slot": "Speaker 1"}, attr("Speaker 2", "R4-voce", {"fondo": fondo}))
        o = per_slot(G.giudica_registrazione(r, d, {}, pesi(), {}))["Speaker 2"]
        assert o["proposta"]["nome"] == G.RUMORE
        assert o["proposta"]["spinte"][0]["prova"] == f"voce lontana {frase}"
    assert [G.percento(n) for n in (8, 11, 79, 80, 89, 90)] == ["all'8%", "all'11%", "al 79%", "all'80%", "all'89%", "al 90%"]


def test_la_vista_dice_su_quante_registrazioni_c_e_l_audio(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(G, "VISTA", tmp_path / "modello-vista.json")
    monkeypatch.setattr(G, "VISTA_REGISTRAZIONI", 1)
    regs, voci = [], []
    for k, audio in (("a", True), ("b", True), ("c", False)):
        r = reg(("Speaker 1", 30), ("Speaker 2", 10)) | {"id": k}
        mis = {
            "owner_coseno": 0.2,
            "fondo": 0.0,
        }
        d = (
            sig(attr("Speaker 1", "R4-voce", mis), attr("Speaker 2", "R4-voce", mis))
            if audio
            else sig()
        )
        regs.append(r)
        voci += G.giudica_registrazione(r, d, {}, pesi(), {})
    v = json.loads(G.scrivi_vista(voci, regs).read_text())
    assert v["con_audio"] == 2
    assert len(v["registrazioni"]) == 1
