""








from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest

CODICE = Path(__file__).resolve().parents[1] / "tools" / "secondbrain"
ORA = "2026-03-10T12:00:00+01:00"
SID = "aaaaaaaa-1111-2222-3333-444444444444"
SID2 = "bbbbbbbb-1111-2222-3333-444444444444"


def _carica(nome: str, file: str):
    spec = importlib.util.spec_from_file_location(nome, CODICE / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def N(tmp_path, monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Rome")
    time.tzset()
    for k, v in {
        "SB_PROGETTI_DIR": tmp_path / "dato",
        "SB_PROGETTI_ORA": ORA,
        "SB_PROGETTI_SENZA_MODULI": "1",
        "SB_PAGINE_BASE": tmp_path / "pagine",
        "SB_ATTIVITA_DIR": tmp_path / "attivita",
    }.items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.delenv("SB_LINGUA", raising=False)
    monkeypatch.delenv("SB_KB_ENTITA", raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)

    monkeypatch.setenv("SB_PROGETTI_FIRMA_SESSIONE", "1")
    monkeypatch.delenv("SB_APP_RUN_UNICO", raising=False)
    (tmp_path / "pagine").mkdir()
    (tmp_path / "pagine" / "registro.jsonl").write_text("", encoding="utf-8")
    if str(CODICE) not in sys.path:
        sys.path.insert(0, str(CODICE))
    m = _carica("sb_progetti_legami_prova_nucleo", "sb_progetti.py")
    m.L = _carica("sb_progetti_legami_prova", "sb_progetti_legami.py")
    m.T = tmp_path
    yield m
    time.tzset()


def _cmd(N, capsys, *argv, rc=0):
    r = N.L.main(list(argv), N)
    out = capsys.readouterr().out
    assert r == rc, out
    return json.loads(out)


def _nasce(N, nome, padre=None, codice=None, riservato=False):
    pid = N.cmd_nasce(nome, padre, [], N.DA_PERSONA)["id"]
    righe = []
    if codice:
        righe.append(N.evento("dice", pid, {"codice": {"valore": codice}}, "motore dei progetti"))
    if riservato:
        righe.append(N.evento("dice", pid, {"riservato": {"valore": True}}, N.DA_PERSONA))
    if righe:
        N._scrivi(righe)
    return pid


def _P(N):
    ev = N.eventi()
    return N.L.proietta_tutto(N.proiezione(ev), ev, N)





def test_lavoro_lega_forte_col_perche_e_anche_debole(N, capsys):
    a = _nasce(N, "Alfa", codice="ABC-1")
    b = _nasce(N, "Beta", codice="XYZ-2")
    r = _cmd(N, capsys, "lavoro", a, "--perche", "rifaccio la scheda", "--anche", b)
    assert r["cambiato"] is True
    forze = {x["id"]: x["forza"] for x in r["legati"]}
    assert forze == {a: "forte", b: "debole"}
    P = _P(N)
    k = f"sessione:{SID}"
    assert k in P[a]["forti"] and k in P[a]["chiavi"]
    assert k in P[b]["chiavi"] and k not in P[b]["forti"]
    assert P[a]["perche_chiavi"][k]["perche"] == "rifaccio la scheda"

    assert P[a]["chi_chiavi"][k] == "agente sessione aaaaaaaa"
    assert N.scritto_da_agente(P[a]["chi_chiavi"][k])


    assert N.progetto_della_sessione(SID) == a

    r2 = _cmd(N, capsys, "lavoro", a, "--perche", "rifaccio la scheda", "--anche", b)
    assert r2["cambiato"] is False


def test_lavoro_da_un_progetto_solo_da_il_progetto_della_sessione(N, capsys):
    a = _nasce(N, "Alfa", codice="ABC-1")
    _cmd(N, capsys, "lavoro", a, "--perche", "lavoro qui")
    assert N.progetto_della_sessione(SID) == a
    s = _cmd(N, capsys, "sessione", "--senza-calcolo")
    assert s["scritto"]["progetto"]["id"] == a
    assert s["scritto"]["progetto"]["codice"] == "ABC-1"
    assert s["scritto"]["progetto"]["perche"] == "lavoro qui"
    assert s["proposta"] is None


def test_lavoro_con_forte_altrove_diventa_debole_e_lo_dice(N, capsys):
    a = _nasce(N, "Alfa")
    b = _nasce(N, "Beta")
    _cmd(N, capsys, "lavoro", a, "--perche", "prima qui")
    r = _cmd(N, capsys, "lavoro", b, "--perche", "poi qui")
    voce = next(x for x in r["legati"] if x["id"] == b)
    assert voce["forza"] == "debole"
    assert voce["forte_altrove"] == [{"id": a, "nome": "Alfa"}]
    assert "debole" in voce["nota"]
    P = _P(N)
    k = f"sessione:{SID}"

    assert k in P[a]["forti"] and k not in P[b]["forti"] and k in P[b]["chiavi"]


def test_lavoro_rispetta_il_no_della_persona(N, capsys):
    a = _nasce(N, "Alfa")
    N.cmd_lega(a, f"sessione:{SID}", False, True, N.DA_PERSONA)
    r = _cmd(N, capsys, "lavoro", a, "--perche", "x")
    assert r["cambiato"] is False
    assert r["rifiutati"][0]["codice_errore"] == "negata_dalla_persona"


def test_lavoro_senza_sessione_rifiuta(N, capsys, monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    a = _nasce(N, "Alfa")
    r = _cmd(N, capsys, "lavoro", a, rc=1)
    assert r["codice"] == "senza_sessione"


def test_sessione_un_riservato_non_dice_nome_ne_id(N, capsys):
    r = _nasce(N, "Segreto", riservato=True)
    _cmd(N, capsys, "lavoro", r, "--sid", SID2, "--da", "agente prova")
    s = _cmd(N, capsys, "sessione", "--sid", SID2, "--senza-calcolo")
    assert s["scritto"]["legami"] == [
        {"id": None, "codice": None, "nome": "un progetto riservato", "forza": "forte"}
    ]
    assert "Segreto" not in json.dumps(s, ensure_ascii=False)


def test_sessione_lo_scritto_vince_e_il_calcolato_e_proposta(N, capsys, monkeypatch):
    a = _nasce(N, "Alfa")
    b = _nasce(N, "Beta")

    def leggi_finto():
        return (
            {},
            {},
            {"progetti": {b: {"sessioni": [{"sessione": SID2, "forte": True}]}}},
            None,
            {},
        )

    monkeypatch.setattr(N, "leggi", leggi_finto)
    s = N.L.cmd_sessione(SID2, SP=N)
    assert s["scritto"]["progetto"] is None
    assert s["proposta"]["id"] == b
    _cmd(N, capsys, "lavoro", a, "--sid", SID2)
    s = N.L.cmd_sessione(SID2, SP=N)
    assert s["scritto"]["progetto"]["id"] == a

    assert [x["id"] for x in s["calcolato"]] == [b]
    assert s["proposta"] is None





def test_collega_senza_fonte_rifiutato(N, capsys):
    a = _nasce(N, "Alfa")
    b = _nasce(N, "Beta")
    r = _cmd(N, capsys, "collega", a, f"progetto:{b}", "dipende_da", rc=1)
    assert r["codice"] == "senza_fonte"
    assert not [e for e in N.eventi() if e["tipo"] == "collega"]


def test_collega_tipi_e_versi_controllati(N, capsys):
    a = _nasce(N, "Alfa")
    b = _nasce(N, "Beta")
    assert (
        _cmd(N, capsys, "collega", a, f"progetto:{b}", "riguarda", "--fonte", "f", rc=1)["codice"]
        == "legame_non_valido"
    )
    assert (
        _cmd(N, capsys, "collega", a, "entita:Persona X", "riguarda", "--fonte", "f", rc=1)[
            "codice"
        ]
        == "verso_non_valido"
    )
    assert (
        _cmd(N, capsys, "collega", a, f"progetto:{a}", "affine", "--fonte", "f", rc=1)["codice"]
        == "legame_non_valido"
    )
    assert (
        _cmd(N, capsys, "collega", a, "azienda:x", "cliente", "--fonte", "f", rc=1)["codice"]
        == "verso_non_valido"
    )


def test_collega_debole_da_sessione_forte_dalla_persona(N, capsys):
    a = _nasce(N, "Alfa", codice="DEM-1")
    b = _nasce(N, "Beta", codice="DEM-2")
    r = _cmd(
        N, capsys, "collega", a, f"progetto:{b}", "alimenta", "--fonte", "nota.md:12", "--forte"
    )
    assert r["forza"] == "debole" and "forte_negato" in r
    r = _cmd(
        N,
        capsys,
        "collega",
        a,
        "entita:person_0000abcd",
        "controparte",
        "--fonte",
        "f",
        "--nome",
        "Persona Esempio",
        "--tipo",
        "person",
        "--chiave",
        "esempio.com",
        "--da",
        N.DA_PERSONA,
    )
    assert r["forza"] == "forte"
    P = _P(N)
    legami = {(x["verso"], x["legame"]): x for x in P[a]["collegati"]}
    assert legami[(f"progetto:{b}", "alimenta")]["forza"] == "debole"
    anc = legami[("entita:person_0000abcd", "controparte")]["ancora"]
    assert anc == {"nome": "Persona Esempio", "tipo": "person", "chiavi": ["esempio.com"]}


def test_scollega_della_persona_resta_no_e_ritira_annulla(N, capsys):
    a = _nasce(N, "Alfa")
    b = _nasce(N, "Beta")
    r = _cmd(N, capsys, "collega", a, f"progetto:{b}", "affine", "--fonte", "f")
    assert r["annulla"][:5] == ["scollega", a, f"progetto:{b}", "affine", "--ritira"]

    _cmd(N, capsys, *r["annulla"])
    P = _P(N)
    assert P[a]["collegati"] == [] and P[a]["collegati_negati"] == []
    _cmd(N, capsys, "collega", a, f"progetto:{b}", "affine", "--fonte", "f")
    _cmd(N, capsys, "scollega", a, f"progetto:{b}", "affine", "--da", N.DA_PERSONA)
    r = _cmd(N, capsys, "collega", a, f"progetto:{b}", "affine", "--fonte", "f", rc=1)
    assert r["codice"] == "negata_dalla_persona"

    r = _cmd(
        N, capsys, "collega", a, f"progetto:{b}", "affine", "--fonte", "f", "--da", N.DA_PERSONA
    )
    assert r["forza"] == "forte"


def test_collegati_vista_nei_due_versi_e_mai_un_riservato(N, capsys):
    a = _nasce(N, "Alfa", codice="ABC-1")
    b = _nasce(N, "Beta", codice="ABC-2")
    r = _nasce(N, "Segreto", codice="PER-1", riservato=True)
    figlio_r = _nasce(N, "Dentro il segreto", padre=r)
    _cmd(N, capsys, "collega", a, f"progetto:{b}", "dipende_da", "--fonte", "f")
    _cmd(N, capsys, "collega", a, f"progetto:{r}", "affine", "--fonte", "f")
    _cmd(N, capsys, "collega", figlio_r, f"progetto:{a}", "alimenta", "--fonte", "f")
    P = _P(N)
    va = N.L.collegati_vista(P[a], {"P": P}, SP=N)
    assert [(x["verso"], x["legame"], x["altro"]["id"]) for x in va] == [
        ("uscita", "dipende_da", b)
    ]
    assert va[0]["parola"] == "dipende da"
    vb = N.L.collegati_vista(P[b], {"P": P}, SP=N)
    assert [(x["verso"], x["parola"], x["altro"]["codice"]) for x in vb] == [
        ("entrata", "blocca", "ABC-1")
    ]
    testo = json.dumps(va + vb, ensure_ascii=False)
    assert "Segreto" not in testo and r not in testo and figlio_r not in testo

    assert N.L.collegati_vista(P[r], {"P": P}, SP=N) == []
    assert N.L.collegati_vista(P[r], {"P": P, "solo_owner": True}, SP=N)

    ve = N.L.collegati_vista(P[b], {"P": P, "lingua": "en"}, SP=N)
    assert ve[0]["parola"] == "blocks"
    assert N.L.collegati_vista({"id": a}, None, SP=N)[0]["altro"]["id"] == b


def test_collegati_vista_entita_da_ritrovare(N, capsys, monkeypatch, tmp_path):
    a = _nasce(N, "Alfa")
    kb = tmp_path / "kb"
    (kb / "person").mkdir(parents=True)
    (kb / "person" / "person_00000001.json").write_text(
        json.dumps(
            {
                "entity_id": "person_00000001",
                "entity_type": "person",
                "canonical_name": "Esempio Uno",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("SB_KB_ENTITA", str(kb))
    _cmd(N, capsys, "collega", a, "entita:person_00000001", "riguarda", "--fonte", "f")
    _cmd(
        N,
        capsys,
        "collega",
        a,
        "entita:person_f1n70000",
        "riguarda",
        "--fonte",
        "f",
        "--nome",
        "Due",
    )
    P = _P(N)
    v = {x["altro"]["id"]: x["altro"] for x in N.L.collegati_vista(P[a], {"P": P}, SP=N)}
    assert v["person_00000001"]["nome"] == "Esempio Uno"
    assert v["person_00000001"]["da_ritrovare"] is False
    assert v["person_f1n70000"]["da_ritrovare"] is True





def test_passo_aggiorna_adesso_e_la_tappa(N, capsys):
    a = _nasce(N, "Alfa")
    N.cmd_leggi(
        a,
        "tappe",
        json.dumps([{"nome": "Prima tappa", "peso": "piccola", "stato": "da fare"}]),
        ["f"],
        ORA,
        "agente",
    )
    N.cmd_leggi(
        a, "adesso", json.dumps([{"cosa": "rispondere", "chi": "te"}]), ["f"], ORA, "agente"
    )
    r = _cmd(
        N,
        capsys,
        "passo",
        a,
        "chiusa la prima tappa",
        "--adesso",
        "la seconda",
        "--chi",
        "la sessione",
        "--tappa",
        "prima  TAPPA",
        "--fatta",
        "--fonte",
        "commit abc",
    )
    assert r["tappa_trovata"] is True
    P = _P(N)
    adesso = P[a]["L"]["adesso"]["valore"]
    assert adesso[0] == {"cosa": "la seconda", "chi": "la sessione"}
    assert {"cosa": "rispondere", "chi": "te"} in adesso
    t = P[a]["L"]["tappe"]["valore"][0]
    assert t["stato"] == "fatta" and t["prova"] == "commit abc"
    ps = N.L.passi(P[a], SP=N)
    assert ps[0]["testo"] == "chiusa la prima tappa"
    assert ps[0]["chi_scrive"] == "sessione"

    assert N.stato_s(P[a]) == "aperto"


def test_passo_vuoto_o_fatta_senza_tappa_rifiutati(N, capsys):
    a = _nasce(N, "Alfa")
    assert _cmd(N, capsys, "passo", a, "  ", rc=1)["codice"] == "passo_vuoto"
    assert _cmd(N, capsys, "passo", a, "x", "--fatta", rc=1)["codice"] == "tappa_mancante"





def test_mini_solo_testo_con_progetto_sotto_e_riferimento(N, capsys):
    a = _nasce(N, "Radice & co", codice="DEM-7")
    b = _nasce(N, "Figlio", padre=a, codice="DEM-7.1")
    c = _nasce(N, "Nipote", padre=b, codice="DEM-7.1.2")
    m = _cmd(N, capsys, "mini", c)
    assert m["data_progetto"] == "DEM-7.1.2"
    assert (
        m["testo"]
        == "Progetto Radice & co · Sotto progetto Figlio › Nipote · Riferimento DEM-7.1.2"
    )
    assert "href" not in m["html"] and "/" not in m["html"].replace("</", "")
    assert "&amp;" in m["html"]
    for x in (a, b, c):
        assert x not in json.dumps(m)
    e = _cmd(N, capsys, "mini", a, "--lingua", "en")
    assert e["testo"] == "Project Radice & co · Reference DEM-7"


def test_mini_di_un_progetto_appena_nato_ha_gia_il_codice(N, capsys):
    ""


    a = _nasce(N, "Alfa")
    m = _cmd(N, capsys, "mini", a)
    assert m["data_progetto"] == "PRJ-1"
    assert m["testo"] == "Progetto Alfa · Riferimento PRJ-1"


def test_mini_riservato_nessuna_riga_a_vista(N, capsys):
    r = _nasce(N, "Segreto", codice="PER-1", riservato=True)
    f = _nasce(N, "Dentro", padre=r, codice="PER-1.1")
    for x in (r, f):
        m = _cmd(N, capsys, "mini", x)
        assert m["data_progetto"] == "riservato" and m["testo"] == ""
        assert "Segreto" not in m["html"] and "PER" not in m["html"]
    m = _cmd(N, capsys, "mini", f, "--solo-owner")
    assert m["testo"] == "Progetto Segreto · Sotto progetto Dentro · Riferimento PER-1.1"


def test_proietta_si_puo_rifare(N, capsys):
    a = _nasce(N, "Alfa")
    b = _nasce(N, "Beta")
    _cmd(N, capsys, "collega", a, f"progetto:{b}", "affine", "--fonte", "f")
    ev = N.eventi()
    P = N.proiezione(ev)
    N.L.proietta_tutto(P, ev, N)
    N.L.proietta_tutto(P, ev, N)
    assert len(P[a]["collegati"]) == 1


def test_riga_per_riga_uguale_al_giro_intero(N, capsys):
    ""
    a = _nasce(N, "Alfa")
    b = _nasce(N, "Beta")
    _cmd(N, capsys, "collega", a, f"progetto:{b}", "affine", "--fonte", "f")
    _cmd(N, capsys, "collega", a, "entita:person_00000009", "riguarda", "--fonte", "f")
    _cmd(N, capsys, "scollega", a, "entita:person_00000009", "riguarda", "--da", N.DA_PERSONA)
    _cmd(N, capsys, "passo", a, "uno", "--adesso", "due", "--chi", "x")
    ev = N.eventi()
    P1 = {pid: {"id": pid, "L": {}} for pid in (a, b)}
    for e in ev:
        if e.get("tipo") in N.L.TIPI_RIGHE and e.get("id") in P1:
            N.L.proietta(P1[e["id"]], e, P1, N)
    P2 = _P(N)
    for k in ("collegati", "collegati_negati", "passi"):
        assert P1[a][k] == P2[a][k]
    assert P2[a]["collegati_negati"] == [["entita:person_00000009", "riguarda"]]


def test_una_lettura_dopo_il_passo_vince(N, capsys):
    a = _nasce(N, "Alfa")
    _cmd(N, capsys, "passo", a, "uno", "--adesso", "dal passo", "--chi", "x")
    N.cmd_leggi(
        a, "adesso", json.dumps([{"cosa": "dalla lettura", "chi": "x"}]), ["f"], ORA, "agente"
    )
    assert _P(N)[a]["L"]["adesso"]["valore"] == [{"cosa": "dalla lettura", "chi": "x"}]


def test_lega_col_perche(N, capsys):
    a = _nasce(N, "Alfa")
    r = _cmd(N, capsys, "lega", a, f"sessione:{SID2}", "--perche", "scrivo la pagina", "--debole")
    assert r["cambiato"] is True
    P = _P(N)
    assert P[a]["perche_chiavi"][f"sessione:{SID2}"]["perche"] == "scrivo la pagina"
    assert f"sessione:{SID2}" not in P[a]["forti"]

    r = _cmd(N, capsys, "lega", a, "cartella:/tmp/alfa")
    assert r["cambiato"] is True and "cartella:/tmp/alfa" in _P(N)[a]["forti"]

    assert N.evento.__name__ == "evento"


def test_un_gesto_ripetuto_non_si_riscrive(N, capsys):
    a = _nasce(N, "Alfa")
    _cmd(N, capsys, "passo", a, "uno", "--gesto", "g1", "--via", "app")
    r = _cmd(N, capsys, "passo", a, "uno", "--gesto", "g1", "--via", "app")
    assert r["gia_fatto"] is True and r["cambiato"] is False
    assert len([e for e in N.eventi() if e["tipo"] == "passo"]) == 1

    assert N.eventi()[-1]["da"] == N.DA_PERSONA


def test_il_nucleo_legge_le_righe_del_modulo(N, capsys):
    ""

    if not hasattr(N, "_modulo_legami"):
        pytest.skip("il nucleo di questo ramo non ha ancora l'aggancio al modulo dei legami")
    a = _nasce(N, "Alfa")
    b = _nasce(N, "Beta")
    r = N.main(["collega", a, f"progetto:{b}", "alimenta", "--fonte", "f"])
    assert r == 0, capsys.readouterr().out
    capsys.readouterr()
    assert N.main(["passo", a, "uno"]) == 0
    capsys.readouterr()
    P = N.proiezione(N.eventi())
    assert [(x["verso"], x["legame"]) for x in P[a]["collegati"]] == [(f"progetto:{b}", "alimenta")]
    assert P[a]["passi"][0]["testo"] == "uno"
    assert N.collegati_vista(P[b], {"P": P})[0]["parola"] == "è alimentato da"





def _n_righe(N) -> int:
    f = N.T / "dato" / "eventi.jsonl"
    return len(f.read_text(encoding="utf-8").splitlines()) if f.exists() else 0


def test_g2_r8_la_sessione_trasversale_tiene_il_progetto_forte(N, capsys, monkeypatch):
    ""


    a = _nasce(N, "Alfa", codice="ABC-1")
    b = _nasce(N, "Beta", codice="XYZ-2")
    c = _nasce(N, "Gamma", codice="DEM-3")
    _cmd(N, capsys, "lavoro", a, "--perche", "rifaccio la scheda", "--anche", b)
    assert N.progetto_della_sessione(SID) == a
    s = _cmd(N, capsys, "sessione", "--senza-calcolo")
    assert s["scritto"]["progetto"]["id"] == a and s["scritto"]["progetto"]["codice"] == "ABC-1"
    assert {x["id"]: x["forza"] for x in s["scritto"]["legami"]} == {a: "forte", b: "debole"}

    r = _cmd(N, capsys, "lavoro", c, "--perche", "passo di qui")
    assert next(x for x in r["legati"] if x["id"] == c)["forza"] == "debole"
    assert N.progetto_della_sessione(SID) == a

    att = _carica("sb_attivita_prova_g2_r8", "sb_attivita.py")
    monkeypatch.setattr(att, "_motore_progetti", lambda: N)
    assert att._progetto_ereditato() == a

    N._scrivi([N.evento("lega", c, {"chiavi": [f"sessione:{SID}"], "forti": [f"sessione:{SID}"]})])
    assert N.progetto_della_sessione(SID) is None

    r1 = _nasce(N, "Segreto", codice="PER-1", riservato=True)
    _cmd(N, capsys, "lavoro", a, "--perche", "x", "--anche", r1, "--sid", SID2)
    assert N.progetto_della_sessione(SID2) is None


def test_g2_r7_un_agente_non_abbassa_ne_toglie_un_forte_della_persona(N, capsys):
    ""

    a = _nasce(N, "Alfa", codice="ABC-1")
    b = _nasce(N, "Beta", codice="XYZ-2")
    r = _cmd(
        N, capsys, "collega", a, f"progetto:{b}", "dipende_da", "--fonte", "detto", "--via", "app"
    )
    assert r["forza"] == "forte"
    n = _n_righe(N)
    for argv in (
        ("collega", a, f"progetto:{b}", "dipende_da", "--fonte", "altra fonte"),
        ("collega", a, f"progetto:{b}", "dipende_da", "--fonte", "detto"),
        ("scollega", a, f"progetto:{b}", "dipende_da"),
        ("scollega", a, f"progetto:{b}", "dipende_da", "--ritira"),
    ):
        e = _cmd(N, capsys, *argv, rc=1)
        assert e["codice"] == "forte_della_persona", argv
        assert "solo la persona" in e["errore"], argv
    assert _n_righe(N) == n
    x = _P(N)[a]["collegati"][0]
    assert (x["forza"], x["fonte"], x["da"]) == ("forte", "detto", N.DA_PERSONA)

    _cmd(
        N,
        capsys,
        "collega",
        a,
        f"progetto:{b}",
        "affine",
        "--fonte",
        "f",
        "--debole",
        "--via",
        "app",
    )
    assert _cmd(N, capsys, "scollega", a, f"progetto:{b}", "affine")["cambiato"] is True

    r = _cmd(
        N,
        capsys,
        "collega",
        a,
        f"progetto:{b}",
        "dipende_da",
        "--fonte",
        "x",
        "--debole",
        "--via",
        "app",
    )
    assert r["forza"] == "debole" and r["prima"]["forza"] == "forte"
    _cmd(N, capsys, "collega", a, f"progetto:{b}", "dipende_da", "--fonte", "x", "--via", "app")
    assert _cmd(N, capsys, "scollega", a, f"progetto:{b}", "dipende_da", "--via", "app")["cambiato"]


def test_g2_mini_di_un_progetto_senza_codice_non_ha_righe_a_vista(N, capsys):
    ""


    N._scrivi([N.evento("nasce", "senzacod01", {"nome": "Alfa"}, N.DA_PERSONA)])
    m = _cmd(N, capsys, "mini", "senzacod01")
    assert m["data_progetto"] == "da-abbinare" and m["testo"] == ""
    assert m["html"] == '<p class="scheda-progetto" data-progetto="da-abbinare" hidden></p>'
    assert "Alfa" not in m["html"] and "codici --assegna" in m["avviso"]




AGENTE = "abbinatore dei temi (prova)"
GIRO = "giro-prova-0001"


def _forme(N):
    return {pid: N.L._forma(p) for pid, p in _P(N).items()}


def _byte(N):
    return (N.T / "dato" / "eventi.jsonl").read_bytes()


def test_t1_lega_porta_fonte_e_giro_e_la_proiezione_li_tiene(N, capsys):
    a = _nasce(N, "Alfa", codice="ABC-1")
    r = _cmd(N, capsys, "lega", a, "tema:tm_0001", "--debole", "--perche", "parla della scheda",
             "--fonte", "conversazione c:plaud:x min 12-25", "--giro", GIRO, "--da", AGENTE)
    assert r["cambiato"] is True
    riga = [json.loads(x) for x in _byte(N).decode().splitlines()][-1]
    assert riga["tipo"] == "lega" and riga["giro"] == GIRO
    assert riga["campi"]["fonte"] == "conversazione c:plaud:x min 12-25"
    assert riga["campi"]["perche"] == "parla della scheda"
    P = _P(N)
    v = P[a]["perche_chiavi"]["tema:tm_0001"]
    assert v["fonte"] == "conversazione c:plaud:x min 12-25" and v["giro"] == GIRO
    assert "tema:tm_0001" in P[a]["chiavi"] and "tema:tm_0001" not in P[a]["forti"]

    prima = _byte(N)
    e = _cmd(N, capsys, "lega", a, "tema:tm_0002", "--debole", "--giro", "ha spazi", rc=1)
    assert e["codice"] == "giro_non_valido" and _byte(N) == prima


def test_t2_ritira_giro_rimette_la_proiezione_di_prima_del_giro(N, capsys, monkeypatch):
    ""

    a = _nasce(N, "Alfa", codice="ABC-1")
    b = _nasce(N, "Beta", codice="XYZ-2")
    N.cmd_lega(a, "pagina:PAGALFA00001", True, False, AGENTE)
    N.cmd_lega(b, "tema:tm_vecchio", True, False, AGENTE)
    N.cmd_leggi(a, "adesso", json.dumps("il passo uno"), ["prima"], ORA, AGENTE)
    forme_prima = _forme(N)
    perche_prima = {pid: p["perche_chiavi"] for pid, p in _P(N).items()}
    monkeypatch.setenv(N.VARIABILE_GIRO, GIRO)
    N.L.cmd_lega_perche(a, "tema:tm_0001", debole=True, perche="uno", fonte="f1", da=AGENTE, SP=N)
    N.L.cmd_lega_perche(b, "tema:tm_0001", debole=True, perche="due", fonte="f1", da=AGENTE, SP=N)
    N.cmd_lega(a, "pagina:PAGALFA00001", False, False, AGENTE)
    N.cmd_lega(b, "tema:tm_vecchio", False, True, AGENTE)
    N.cmd_leggi(a, "adesso", json.dumps("il passo due"), ["giro"], ORA, AGENTE)
    N.cmd_leggi(b, "rischi", json.dumps(["nuovo"]), ["giro"], ORA, AGENTE)
    monkeypatch.delenv(N.VARIABILE_GIRO)
    assert _forme(N) != forme_prima

    prima = _byte(N)
    r = _cmd(N, capsys, "ritira-giro", GIRO, "--a-secco")
    assert r["a_secco"] is True and r["cambiato"] is False and _byte(N) == prima
    r = _cmd(N, capsys, "ritira-giro", GIRO)
    assert r["cambiato"] is True and r["lotti"] == 6
    assert _forme(N) == forme_prima, "dopo il ritiro la proiezione e' quella di prima del giro"
    assert {pid: p["perche_chiavi"] for pid, p in _P(N).items()} == perche_prima
    righe = [json.loads(x) for x in _byte(N).decode().splitlines()]
    nuove = [x for x in righe if x.get("ritira_giro") == GIRO]
    assert len({x["lotto"] for x in nuove}) == 1, "tutto il ritiro in un lotto solo"
    assert all(x["da"] == N.L.DA_RITIRO and "giro" not in x for x in nuove)
    del_giro = {x["lotto"] for x in righe if x.get("giro") == GIRO}
    assert del_giro <= N.lotti_annullati(N.eventi()), (
        "i lotti del giro non contano piu' come movimento"
    )

    prima = _byte(N)
    r = _cmd(N, capsys, "ritira-giro", GIRO)
    assert r["cambiato"] is False and r["gia_ritirato"] is True and _byte(N) == prima


def test_t3_ritira_giro_tiene_il_no_e_il_si_della_persona_venuti_dopo(N, capsys, monkeypatch):
    a = _nasce(N, "Alfa", codice="ABC-1")
    b = _nasce(N, "Beta", codice="XYZ-2")
    monkeypatch.setenv(N.VARIABILE_GIRO, GIRO)
    N.L.cmd_lega_perche(a, "tema:tm_0001", debole=True, perche="uno", da=AGENTE, SP=N)
    N.L.cmd_lega_perche(b, "tema:tm_0002", debole=True, perche="due", da=AGENTE, SP=N)
    monkeypatch.delenv(N.VARIABILE_GIRO)

    N.cmd_lega(a, "tema:tm_0001", False, True, N.DA_PERSONA)
    N.cmd_lega(b, "tema:tm_0002", False, False, N.DA_PERSONA)
    _cmd(N, capsys, "ritira-giro", GIRO)
    P = _P(N)
    assert N._com_era(P[a], "tema:tm_0001") == "negata-persona"
    assert N._com_era(P[b], "tema:tm_0002") == "forte"

    with pytest.raises(N.Errore) as e:
        N.cmd_lega(a, "tema:tm_0001", True, False, AGENTE)
    assert e.value.codice == "negata_dalla_persona"


def test_t4_ritira_giro_rifiuta_un_giro_che_non_c_e_o_che_non_sa_rimettere(N, capsys, monkeypatch):
    a = _nasce(N, "Alfa", codice="ABC-1")
    prima = _byte(N)
    assert (
        _cmd(N, capsys, "ritira-giro", "giro-che-non-esiste", rc=1)["codice"] == "giro_sconosciuto"
    )
    monkeypatch.setenv(N.VARIABILE_GIRO, GIRO)

    N.cmd_dice(
        a, "dove_si_arriva", json.dumps("qui"), "«qui» la persona, 09/03/2026", None, N.DA_PERSONA
    )
    monkeypatch.delenv(N.VARIABILE_GIRO)
    dopo = _byte(N)
    assert dopo != prima
    e = _cmd(N, capsys, "ritira-giro", GIRO, rc=1)
    assert e["codice"] == "giro_non_ritirabile" and e["tipi"] == ["dice"] and _byte(N) == dopo
