""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import os
from pathlib import Path

import pytest



from sbk_config import DATA_ROOT  # noqa: E402
from tools.plaud import pl_conferme as C
from tools.plaud.regole import nomi

VERO = DATA_ROOT / "plaud" / "quadro" / "conferme-owner.jsonl"
CHI = {"via": "chat", "da": "", "testo": "prova"}


def riga(slot="Speaker 1", fid="f", **campi):
    return {"file_id": fid, "slot": slot, **CHI, **campi}


@pytest.fixture
def p(tmp_path):
    return tmp_path / "conferme-owner.jsonl"


def voce(p, slot="Speaker 1", fid="f"):
    return C.stato(p=p)["voci"].get((fid, slot))


def detto(p, *righe):
    return [C.aggiungi([riga(**r)], p=p)[0] for r in righe]





def test_caso1_l_ultima_vince(p):
    detto(
        p,
        {"nome": "Nomepca Cognomepca"},
        {"nome": "Nomepcb Cognomepcb", "non_e": "Nomepca Cognomepca"},
    )
    v = voce(p)
    assert v["nome"] == "Nomepcb Cognomepcb" and v["non_e"] == ["Nomepca Cognomepca"]


@pytest.mark.parametrize("giro", [0, 1])
def test_caso2_la_mista_si_somma_al_nome(p, giro):
    righe = [{"nome": "Nomepca Cognomepca"}, {"voce_mista": True}]
    detto(p, *(righe[::-1] if giro else righe))
    assert voce(p)["nome"] == "Nomepca Cognomepca" and voce(p)["voce_mista"] is True


def test_caso3_non_so_non_cancella(p):
    detto(p, {"nome": "Nomepca Cognomepca"}, {"non_so": True})
    assert voce(p)["nome"] == "Nomepca Cognomepca"


def test_caso4_solo_non_so_non_conferma(p):
    detto(p, {"non_so": True})
    st = C.stato(p=p)
    assert voce(p)["non_so"] is True and voce(p)["nome"] is None
    assert st["confermate"] == set()


def test_caso5_non_c_era_resta_per_la_registrazione(p):
    detto(
        p,
        {"non_e": "Nomepca Cognomepca", "non_c_era": "Nomepca Cognomepca"},
        {"nome": "Nomepcb Cognomepcb"},
    )
    assert voce(p)["nome"] == "Nomepcb Cognomepcb"
    assert set(C.stato(p=p)["assenti"]["f"]) == {"nomepca cognomepca"}





def test_non_c_era_toglie_il_nome_dalle_altre_voci_e_si_ritira(p):
    detto(p, {"nome": "Nomepca Cognomepca", "slot": "Speaker 2"})
    [r] = detto(p, {"non_e": "Nomepca Cognomepca", "non_c_era": "Nomepca Cognomepca"})
    assert voce(p, "Speaker 2")["nome"] is None
    C.ritira(r["id"], via="chat", testo="no scusa, c'era", p=p)
    st = C.stato(p=p)
    assert st["assenti"] == {} and st["voci"][("f", "Speaker 2")]["nome"] == "Nomepca Cognomepca"
    assert ("f", "Speaker 1") not in st["voci"]


def test_nome_dopo_non_c_era_e_una_contraddizione_detta(p):
    detto(p, {"non_e": "Nomepca Cognomepca", "non_c_era": "Nomepca Cognomepca"}, {"nome": "Nomepca Cognomepca", "slot": "Speaker 2"})
    st = C.stato(p=p)
    assert st["voci"][("f", "Speaker 2")]["nome"] == "Nomepca Cognomepca"
    assert len(st["contraddizioni"]) == 1 and "Speaker 2" in st["contraddizioni"][0]


def test_la_smentita_toglie_il_nome_anche_scritto_in_breve(p):
    detto(p, {"nome": "Nome Cognome"}, {"non_e": "Nome"})
    assert voce(p)["nome"] is None


def test_rumore_e_cameriere_non_sono_nomi(p):
    detto(p, {"nome": "Nomepca Cognomepca"}, {"non_persona": "rumore"})
    v = voce(p)
    assert v["nome"] is None and v["non_persona"] == "rumore" and v["fondo"] is True
    assert C.leggi(p)[-1]["fondo"] is True
    detto(p, {"non_persona": "cameriere"})
    assert voce(p)["non_persona"] == "cameriere" and voce(p)["fondo"] is False
    detto(p, {"nome": "Nomepcb Cognomepcb"})
    assert voce(p)["nome"] == "Nomepcb Cognomepcb" and voce(p)["non_persona"] is None


def test_un_nome_che_e_rumore_nelle_righe_vecchie_non_diventa_un_nome(p):
    p.write_text(json.dumps({"file_id": "f", "slot": "Speaker 1", "nome": "un cameriere"}) + "\n")
    assert voce(p)["nome"] is None and voce(p)["non_persona"] == "cameriere"


def test_righe_vecchie_nota_mista_nome_vero_e_sospesa(p):
    vecchie = [
        {"file_id": "f", "slot": "Speaker 1", "nome": "A B", "nota": "voce mista: con Alex"},
        {"file_id": "f", "slot": "Speaker 2", "nome_vero": "C D"},
        {"file_id": "f", "slot": "Speaker 3", "nome": "E F", "non_so": True, "sospesa": "perché"},
    ]
    p.write_text("".join(json.dumps(r) + "\n" for r in vecchie))
    assert voce(p)["voce_mista"] and voce(p)["nome"] == "A B"
    assert voce(p, "Speaker 2")["nome"] == "C D"
    assert voce(p, "Speaker 3")["nome"] is None and voce(p, "Speaker 3")["sospesa"] == "perché"


def test_id_delle_righe_vecchie_e_l_impronta_del_testo(p):
    testo = json.dumps({"file_id": "f", "slot": "Speaker 1", "nome": "A B"})
    p.write_text(testo + "\n")
    assert C.leggi(p)[0]["id"] == "v-" + hashlib.sha256(testo.encode()).hexdigest()[:12]
    C.ritira(C.leggi(p)[0]["id"], via="chat", testo="non era lui", p=p)
    assert C.stato(p=p)["voci"] == {}
    assert p.read_text().splitlines()[0] == testo





def test_dopo_ritira_lo_stato_non_ha_piu_quel_nome(p):
    a, b = detto(p, {"nome": "Nomepca Cognomepca"}, {"nome": "Nomepcb Cognomepcb"})
    r = C.ritira(b["id"], via="app", testo="Annulla", p=p)
    assert voce(p)["nome"] == "Nomepca Cognomepca"
    C.ritira(a["id"], via="app", testo="Annulla", p=p)
    st = C.stato(p=p)
    assert st["voci"] == {} and st["confermate"] == set() and st["ritirate"] == 2
    C.ritira(r["id"], via="app", testo="Rimetti", p=p)
    assert voce(p)["nome"] == "Nomepcb Cognomepcb"
    assert len(p.read_text().splitlines()) == 5


def test_ritira_rifiuta_una_riga_che_non_c_e_o_gia_ritirata(p):
    [a] = detto(p, {"nome": "Nomepca Cognomepca"})
    with pytest.raises(C.RigaNonValida):
        C.ritira("c-inventato", via="chat", testo="x", p=p)
    C.ritira(a["id"], via="chat", testo="x", p=p)
    with pytest.raises(C.RigaNonValida):
        C.ritira(a["id"], via="chat", testo="x", p=p)


def test_la_riga_che_ritira_non_rompe_i_lettori_di_oggi(p, monkeypatch):
    ""
    [a] = detto(p, {"voce_mista": True})
    C.ritira(a["id"], via="chat", testo="x", p=p)
    for r in C.leggi(p):
        assert r["file_id"] == "f" and r["slot"] == "Speaker 1" and "non_e" in r





def test_la_riga_nuova_porta_id_via_da_quando_con_l_ora_e_testo(p):
    [r] = C.aggiungi([riga(nome="Nomepca Cognomepca", via="app", da="d-1", testo=" Sì ")], p=p)
    assert r["id"].startswith("c-") and r["via"] == "app" and r["da"] == "d-1"
    assert "T" in r["quando"] and r["testo"] == "Sì" and "«Sì»" in r["fonte"]
    assert json.loads(p.read_text()) == r
    assert C.stato(p=p)["risposte"] == {"d-1": [r["id"]]}


@pytest.mark.parametrize(
    "campi",
    [
        {},
        {"nome": "  "},
        {"nome": "rumore"},
        {"nome": "un cameriere"},
        {"nome": "Nomepca", "non_persona": "rumore"},
        {"nome": "Nomepca", "non_e": "nomepca"},
        {"nome": "Nomepca", "non_so": True},
        {"non_persona": "tavolo"},
        {"fondo": True, "non_persona": "cameriere"},
        {"nome": "Nomepca", "via": "telefono"},
        {"nome": "Nomepca", "testo": ""},
        {"nome": "Nomepca", "quando": "2026-11-22"},
        {"nome": "Nomepca", "slot": ""},
        {"nome": "Nomepca", "nomme": "x"},
    ],
)
def test_una_riga_sbagliata_non_scrive_niente(p, campi):
    with pytest.raises(C.RigaNonValida):
        C.aggiungi([riga(nome="Giusto Primo"), riga(**campi)], p=p)
    assert not p.exists()


def test_file_senza_a_capo_finale_non_attacca_le_righe(p):
    p.write_text(json.dumps({"file_id": "f", "slot": "Speaker 9", "nome": "A B"}))
    detto(p, {"nome": "Nomepca Cognomepca"})
    assert len(C.leggi(p)) == 2 and C.stato(p=p)["rotte"] == 0


def test_un_a_capo_strano_nel_testo_incollato_non_spezza_la_riga(p):
    testo = "uno\u2028due\u0085tre\u2029quattro"
    detto(p, {"nome": "Nomepca Cognomepca", "testo": testo})
    assert C.stato(p=p)["rotte"] == 0 and voce(p)["nome"] == "Nomepca Cognomepca"
    assert C.leggi(p)[0]["testo"] == testo
    assert len(p.read_text().splitlines()) == 1
    C.aggiungi_libera(testo, via="app", p=p)
    assert [x["testo"] for x in C.libere(p)] == [testo]


def test_un_carattere_rotto_e_rifiutato_con_una_frase(p):
    with pytest.raises(C.RigaNonValida):
        detto(p, {"nome": "Nomepca Cognomepca", "testo": "s\udcec"})
    assert not p.exists()


def test_righe_rotte_contate_e_saltate(p):
    p.write_text('{"file_id": "f", "slot": \n{"nome": "senza voce"}\n')
    detto(p, {"nome": "Nomepca Cognomepca"})
    assert C.stato(p=p)["rotte"] == 2 and voce(p)["nome"] == "Nomepca Cognomepca"


def _scrivi_200(percorso, chi):
    for i in range(200):
        C.aggiungi([riga(slot=f"{chi} {i}", nome="Nome Lungo " * 40)], p=Path(percorso))


def test_due_processi_da_200_righe_ne_lasciano_400_intere(p):
    ctx = multiprocessing.get_context("spawn")
    pp = [ctx.Process(target=_scrivi_200, args=(str(p), f"Speaker {k}")) for k in "AB"]
    for x in pp:
        x.start()
    for x in pp:
        x.join(120)
    assert [x.exitcode for x in pp] == [0, 0]
    st = C.stato(p=p)
    assert len(p.read_text().splitlines()) == 400 and st["rotte"] == 0
    assert len({r["id"] for r in C.leggi(p)}) == 400 and len(st["voci"]) == 400


def test_il_file_scambiato_mentre_si_aspetta_il_lucchetto(p, monkeypatch):
    ""
    p.write_text(json.dumps({"file_id": "f", "slot": "Speaker 9", "nome": "A B"}) + "\n")
    vero, fatto = C.fcntl.flock, []

    def scambia(fd, op):
        if not fatto:
            fatto.append(1)
            nuovo = p.with_suffix(".nuovo")
            nuovo.write_text(p.read_text())
            os.replace(nuovo, p)
        return vero(fd, op)

    monkeypatch.setattr(C.fcntl, "flock", scambia)
    detto(p, {"nome": "Nomepca Cognomepca"})
    assert len(C.leggi(p)) == 2





def test_la_risposta_a_parole_si_tiene_fuori_dal_registro(p):
    r = C.aggiungi_libera("prima con Tizio, poi Caio", via="app", da="d-1", file_id="f", p=p)
    assert not p.exists() and C.percorso_libere(p).exists()
    assert [x["testo"] for x in C.libere(p)] == ["prima con Tizio, poi Caio"]
    C.aggiungi([riga(nome="Tizio Primo", via="interpretata", da=r["id"])], p=p)
    assert C.libere(p) == []


def test_la_risposta_a_parole_si_ritira(p):
    r = C.aggiungi_libera("c'era anche Nomedue", via="app", da="d-1", p=p)
    C.ritira(r["id"], via="app", testo="Annulla", p=p)
    assert C.libere(p) == [] and not p.exists()
    assert len(C.percorso_libere(p).read_text().splitlines()) == 2
    with pytest.raises(C.RigaNonValida):
        C.ritira(r["id"], via="app", testo="Annulla", p=p)





def test_norm_uguale_a_quella_dei_nomi():
    for s in ("Persona.Titolare", "  È  Già_qui ", None, "Persona D'Amico"):
        assert C.norm(s) == nomi.norm(s)


@pytest.mark.dato_vero
@pytest.mark.skipif(not VERO.exists(), reason="without the real register")
def test_dati_veri_stesse_voci_con_nome_del_lettore_di_giudizio():
    impronta = hashlib.sha1(VERO.read_bytes()).hexdigest()
    from tools.plaud.regole import giudizio as G

    righe = C.leggi(VERO)
    mie = {k: C.norm(v["nome"]) for k, v in C.stato(righe)["voci"].items() if v["nome"]}
    if any(r["id"][:2] != "v-" for r in righe):
        pytest.skip("there are new rows: from here on the two readers differ on purpose")
    G_VERO = G.QUADRO
    G.QUADRO = VERO.parent
    try:
        sue = {k: C.norm(c["nome"]) for k, c in G.carica_conferme().items() if c.get("nome")}
    finally:
        G.QUADRO = G_VERO
    assert mie == sue
    assert hashlib.sha1(VERO.read_bytes()).hexdigest() == impronta





def test_per_voce_i_sette_casi_della_tabella(p):
    ""

    detto(p, {"nome": "Nomepca Cognomepca", "fid": "c2"}, {"voce_mista": True, "fid": "c2"})
    detto(p, {"non_so": True, "fid": "c4"})
    [r] = detto(p, {"nome": "Nomepca Cognomepca", "fid": "c6"})
    C.ritira(r["id"], via="chat", testo="ritiro", p=p)
    detto(p, {"non_persona": "cameriere", "fid": "c7"})
    detto(
        p,
        {"non_c_era": "Nomepca Cognomepca", "fid": "c5"},
        {"nome": "Nomepcb Cognomepcb", "fid": "c5", "slot": "Speaker 2"},
    )
    v = C.per_voce(p=p)
    assert (
        v[("c2", "Speaker 1")]["nome"] == "Nomepca Cognomepca"
        and v[("c2", "Speaker 1")]["voce_mista"] is True
    )
    assert ("c4", "Speaker 1") not in v and ("c6", "Speaker 1") not in v
    assert (
        v[("c7", "Speaker 1")]["nome"] is None
        and v[("c7", "Speaker 1")]["non_persona"] == "cameriere"
    )
    assert {s for (f, s) in v if f == "c5"} == {"Speaker 1", "Speaker 2"}
    assert all(
        x["non_c_era_tutti"] == ["nomepca cognomepca"] for (f, _), x in v.items() if f == "c5"
    )
    assert C.con_risposta(p=p) == {"c2", "c5", "c7"}


def test_per_voce_non_e_ultimo_e_tutti(p):
    detto(p, {"non_e": "Nomepca Cognomepca"}, {"non_e": "Anna Verdi"})
    x = C.per_voce(p=p)[("f", "Speaker 1")]
    assert x["non_e"] == "Anna Verdi" and x["non_e_tutti"] == ["Nomepca Cognomepca", "Anna Verdi"]
