""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "tools" / "cross-source" / "xs-l2-plaud-incontri.py"
_spec = importlib.util.spec_from_file_location("xs_l2_plaud_incontri", _P)
M = importlib.util.module_from_spec(_spec)
sys.modules["xs_l2_plaud_incontri"] = M
_spec.loader.exec_module(M)

_RISOLVI_VERO = M.risolvi


def test_nomi_sicuri_etichetta_solo_se_scritta_da_noi_o_solida():
    ""
    voci = [
        {"voce": "Speaker 1", "etichetta": "Persona Uno", "livello": "solo nome"},

        {
            "voce": "Speaker 2",
            "etichetta": "Persona Cinque",
            "livello": "sospetto",
            "provenienza": "noi",
        },
        {"voce": "Speaker 3", "etichetta": "Pinomea Zarbelli", "livello": "solido"},
        {"voce": "Speaker 4", "etichetta": "Arvina Zelotti", "livello": "confermato"},
        {
            "voce": "Speaker 5",
            "etichetta": "Alex Esempio",
            "livello": "una prova",
            "provenienza": "noi",
        },
        {"voce": "Speaker 6", "etichetta": "Speaker 6", "livello": "senza nome"},
    ]
    owner = {"Speaker 4": {"nome": None, "non_e": ["Arvina Zelotti"]}}
    out = M.nomi_sicuri(voci, owner, {}, {"Speaker 2": "verifica", "Speaker 5": "a mano"})
    assert "Speaker 1" not in out
    assert out["Speaker 2"] == [("Persona Cinque", "plaud")]
    assert out["Speaker 3"] == [("Pinomea Zarbelli", "plaud")]
    assert "Speaker 4" not in out
    assert "Speaker 5" not in out
    assert "Speaker 6" not in out


def test_nomi_sicuri_owner_e_verifica_prima_e_misto_fuori():
    voci = [
        {"voce": "Speaker 1", "etichetta": "Persona Quattro", "livello": "solido"},
        {"voce": "Speaker 2", "etichetta": "Pinomea Zarbelli", "livello": "solido"},
    ]
    owner = {"Speaker 2": {"voce_mista": True}}
    out = M.nomi_sicuri(voci, owner, {"Speaker 1": "Nomeuno De Cognomeuno"}, {})
    assert out == {"Speaker 1": [("Nomeuno De Cognomeuno", "verifica")]}


def test_risolvi_alias_poi_scheda_unica_poi_dominante():
    per_nome = {
        "morvio zandrelli": [("person_a", 10)],
        "persona tre": [("person_big", 664), ("person_small", 32)],
        "persona due": [("person_x", 590), ("person_y", 374)],
    }
    assert M.risolvi("Morvio Zandrelli", per_nome) == "person_a"
    assert M.risolvi("persona tre", per_nome) == "person_big"
    assert M.risolvi("Persona Due", per_nome) is None
    assert M.risolvi("Tizio", per_nome, alias=lambda n: {"entity_id": "person_g"}) == "person_g"
    assert (
        M.risolvi("Persona Due", per_nome, alias_canonici={"persona due": "person_y"}) == "person_y"
    )
    assert M.risolvi("Sconosciuto", per_nome) is None


def test_valore_incontro_stabile_senza_presenti():
    v = M.valore_incontro(
        "2026-11-26", "11-26 Riunione: Pititoloa pititolob", "Ufficio, si parla del bilancio."
    )
    assert (
        v
        == "26/11/2026, incontro registrato con Plaud «Riunione: Pititoloa pititolob». Ufficio, si parla del bilancio."
    )
    assert M.valore_incontro("2026-11-26", "", "") == "26/11/2026, incontro registrato con Plaud"


def test_rettifica_abbassa_e_rialza_con_la_fonte_di_oggi():
    ""
    mio = {"attribute": "relationship.meeting", "confidence": 0.85,
           "source": {"source_file": "plaud/quadro/voci (plaud)", "record_id": "f1"}}
    assert M.da_rettificare(mio, {("f1", "person_a"): "owner"}, "person_a") == 0.95
    assert M.da_rettificare(mio, {}, "person_a") == M.FORZA_RITIRATA
    gia = {**mio, "confidence": 0.95}
    assert (
        M.da_rettificare(gia, {("f1", "person_a"): "plaud"}, "person_a") is None
    )
    assert M.da_rettificare(mio, {("f1", "person_a"): "plaud"}, "person_a") is None
    altrui = {
        "attribute": "relationship.meeting",
        "confidence": 0.9,
        "source": {"source_file": "l3/nlp/deep-facts.parquet"},
    }
    assert M.da_rettificare(altrui, {}, "person_a") is None


def test_risolvi_le_risposte_di_owner_vengono_prima():
    ""
    per_nome = {"alex demo": [("person_kb", 100)]}
    assert M.risolvi("Alex Demo", per_nome, identita={"alex demo": "person_owner"}) == "person_owner"
    assert M.risolvi("Alex Demo", per_nome, identita={}) == "person_kb"




FID = "fid00000000000000000000000000001"
REC = "Chiamata di prova senza data nel nome"
TEMA = "In ufficio, si parla del bilancio."


@pytest.fixture
def giro(tmp_path, monkeypatch):
    ""

    from tools.plaud import pl_conferme, pl_verifica

    quadro = tmp_path / "plaud" / "quadro"
    quadro.mkdir(parents=True)
    lettura = tmp_path / "lettura.json"
    lettura.write_text(json.dumps({"dove_e_cosa": TEMA}))
    (quadro / "quadro.json").write_text(
        json.dumps({"registrazioni": [{"id": FID, "data": "2026-07-24", "titolo": "Chiamata"}]})
    )
    (quadro / "letture-cieche.json").write_text(json.dumps({FID: {"sorgente": str(lettura)}}))
    ep_dir = tmp_path / "knowledge" / "episodes"
    monkeypatch.setattr(M, "QUADRO", quadro)
    monkeypatch.setattr(M, "NEL_KB", quadro / "nel-kb.json")
    monkeypatch.setattr(M, "EPISODES_DIR", ep_dir)
    monkeypatch.setattr(pl_conferme, "stato", lambda: {"voci": {}})
    monkeypatch.setattr(pl_verifica, "nomi_verificati", dict)
    monkeypatch.setattr(M, "scritte_da_noi", dict)
    monkeypatch.setattr(M, "indice_persone", lambda: ({}, {}))
    monkeypatch.setattr(M, "file_grezzi", lambda: {FID: REC})
    monkeypatch.setattr(M, "alias_per_nome", dict)
    monkeypatch.setattr(M, "identita_di_owner", dict)
    monkeypatch.setattr(M, "risolvi", lambda *a, **k: None)
    monkeypatch.setattr(M, "rettifica", lambda coppie, apply: Counter())
    monkeypatch.setattr(
        M, "_write_profiles", lambda: pytest.fail("senza nomi sicuri non si scrive lo store")
    )
    return ep_dir


def _da_l2_episodi(ep_dir: Path, cartella: str, data) -> Path:
    ""
    eid = M.episode_id_for("plaud", REC)
    p = ep_dir / cartella / f"{eid}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(
            {"episode_id": eid, "episode_type": "call", "source_type": "plaud", "record_id": REC,
             "source_file": "deep-facts.parquet", "title": REC, "occurred_at": data,
             "participants": [], "subjects": ["tema dai fatti"], "referenced_entity_ids": [],
             "n_facts": 24}
        )
    )
    return p


def _tutti(ep_dir: Path) -> list[tuple[str, dict]]:
    return [(p.parent.name, json.loads(p.read_text())) for p in sorted(ep_dir.glob("*/ep_*.json"))]


def test_l_episodio_in_unknown_passa_nel_suo_anno_invece_di_raddoppiare(giro):
    ""


    _da_l2_episodi(giro, "unknown", None)
    c = M.run(True)
    tutti = _tutti(giro)
    assert [cartella for cartella, _ in tutti] == ["2026"]
    d = tutti[0][1]
    assert d["n_facts"] == 24 and d["occurred_at"] == "2026-07-24"
    assert d["subjects"] == ["tema dai fatti", TEMA]
    assert c["episodi_spostati"] == 1 and c.get("episodi_solo_tema", 0) == 0

    prima = {p: p.read_bytes() for p in giro.rglob("*.json")}
    c2 = M.run(True)
    assert c2.get("episodi_spostati", 0) == 0 and c2.get("episodi_aggiornati", 0) == 0
    assert {p: p.read_bytes() for p in giro.rglob("*.json")} == prima


def test_l_episodio_dai_fatti_nel_suo_anno_prende_il_tema_senza_altri_nomi(giro):
    ""

    _da_l2_episodi(giro, "2026", "2026-07-24")
    c = M.run(True)
    tutti = _tutti(giro)
    assert [cartella for cartella, _ in tutti] == ["2026"]
    assert TEMA in tutti[0][1]["subjects"] and tutti[0][1]["n_facts"] == 24
    assert c["episodi_aggiornati"] == 1


def test_il_tema_si_legge_da_letture_cieche_senza_aprire_il_lotto(giro, tmp_path):
    ""

    quadro = tmp_path / "plaud" / "quadro"
    (tmp_path / "lettura.json").write_text(json.dumps({"dove_e_cosa": "frase vecchia del file"}))
    sparita = str(tmp_path / "lotto-sparito" / "lettura.json")
    (quadro / "letture-cieche.json").write_text(
        json.dumps({FID: {"sorgente": sparita, "dove_e_cosa": TEMA}})
    )
    M.run(True)
    assert TEMA in _tutti(giro)[0][1]["subjects"]


def test_dove_e_cosa_unita_ripiega_sul_file_della_lettura(tmp_path):
    ""
    f = tmp_path / "l.json"
    f.write_text(json.dumps({"dove_e_cosa": " " + TEMA + " "}))
    assert M.dove_e_cosa_unita({"sorgente": str(f)}) == TEMA
    assert (
        M.dove_e_cosa_unita({"sorgente": str(f), "dove_e_cosa": "Altrove, altro"})
        == "Altrove, altro"
    )
    assert M.dove_e_cosa_unita({"sorgente": str(tmp_path / "manca.json")}) == ""
    assert M.dove_e_cosa_unita({}) == ""


def test_a_secco_lo_spostamento_si_conta_e_non_si_scrive(giro):
    p = _da_l2_episodi(giro, "unknown", None)
    prima = p.read_bytes()
    c = M.run(False)
    assert c["episodi_spostati"] == 1
    assert [cartella for cartella, _ in _tutti(giro)] == ["unknown"] and p.read_bytes() == prima





def test_l_episodio_unito_prende_il_titolo_del_quadro(giro):
    ""

    _da_l2_episodi(giro, "2026", "2026-07-24")
    M.run(True)
    d = _tutti(giro)[0][1]
    assert d["title"] == "Chiamata"
    assert d["n_facts"] == 24 and TEMA in d["subjects"]


def test_un_doppione_gia_presente_lo_toglie_anche_questo_stadio(giro):
    ""


    _da_l2_episodi(giro, "2026", "2026-07-24")
    vecchia = _da_l2_episodi(giro, "unknown", None)
    secco = M.run(False)
    assert vecchia.exists()
    c = M.run(True)
    assert [cartella for cartella, _ in _tutti(giro)] == ["2026"]
    assert secco.get("doppioni_tolti") == 1 and c.get("doppioni_tolti") == 1


def _l2_episodi():
    spec = importlib.util.spec_from_file_location(
        "xs_l2_episodes_prova_quadro",
        Path(__file__).resolve().parents[1] / "tools" / "cross-source" / "xs-l2-episodes.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_l2_episodi_non_toglie_il_quadro_e_lo_stadio_non_riscrive(giro, monkeypatch):
    ""


    _da_l2_episodi(giro, "2026", "2026-07-24")
    c1 = M.run(True)
    assert c1["episodi_aggiornati"] == 1
    E = _l2_episodi()
    monkeypatch.setattr(E, "EPISODES_DIR", giro)
    monkeypatch.setattr(E, "_pretendi_una_rete", lambda: None)
    ep = E.make_episode(
        "plaud", REC, source_file="deep-facts.parquet", occurred_at="2026-07-24", title=REC
    )
    ep.n_facts = 24
    ep.subjects = ["tema dai fatti"]
    E.write_all({ep.episode_id: ep}, {}, apply=True)
    d = _tutti(giro)[0][1]
    assert TEMA in d["subjects"] and d["title"] == "Chiamata" and d["n_facts"] == 24
    prima = {p: p.read_bytes() for p in giro.rglob("*.json")}
    c2 = M.run(True)
    assert c2.get("episodi_aggiornati", 0) == 0
    assert {p: p.read_bytes() for p in giro.rglob("*.json")} == prima





def _riga(etichetta, minuti, da, classe="nome"):
    return {"etichetta": etichetta, "classe": classe, "minuti": minuti, "righe": 3, "da": da}


def test_nomi_sicuri_persona_di_riga_solo_da_corsia_sicura_e_da_mezzo_minuto():
    voci = [{"voce": "Speaker 1", "etichetta": "Persona Uno", "livello": "solido", "righe_nomi": [
        _riga("Persona Uno", 8.0, "plaud"),
        _riga("Persona Due", 2.0, "verifica"),
        _riga("Persona Tre", 0.3, "verifica"),
        _riga("Persona Quattro", 3.0, "plaud"),
        _riga("Persona Sei", 1.0, "owner"),
        _riga("Speaker 1", 4.0, "plaud", "generico"),
    ]}]
    owner = {"Speaker 1": {"non_e": ["Persona Sei"]}}
    assert M.nomi_sicuri(voci, owner, {}, {}) == {
        "Speaker 1": [("Persona Uno", "plaud"), ("Persona Due", "plaud")]
    }

    voci[0]["livello"] = "solo nome"
    assert M.nomi_sicuri(voci, {}, {}, {}) == {"Speaker 1": [("Persona Due", "plaud"), ("Persona Sei", "plaud")]}



    voci[0]["livello"] = "solido"
    assert M.nomi_sicuri(voci, {"Speaker 1": {"voce_mista": True}}, {}, {}) == {}
    assert M.nomi_sicuri(voci, {"Speaker 1": {"fondo": True}}, {}, {}) == {}


def test_scritte_da_noi_salta_le_scritture_per_riga_e_le_ops_a_lista(tmp_path, monkeypatch):
    righe = [
        {"ts": "2026-09-30T10:00:00", "kind": "segment_relabel", "file_id": "f", "raw_changed": True, "by": "x"},
        {"ts": "2026-11-20T10:00:00", "file_id": "f", "ops": {"Speaker 2": {"old": "Speaker 2", "new": "A B", "perche": "owner"}}},
        {"ts": "2026-11-21T10:00:00", "file_id": "f", "ops": [{"slot": "Speaker 1", "new": "X Y"}]},
        {"ts": "2026-12-15T10:00:00", "kind": "segment_relabel", "versione": 2, "file_id": "f",
         "righe_per_slot": {"Speaker 1": {"nome": "C D", "perche": "verifica", "righe": [
             {"start_time": 0, "end_time": 900, "segment_uid": None, "prima": "Speaker 1", "dopo": "C D"}]}}},
    ]
    (tmp_path / "write_history.jsonl").write_text("\n".join(json.dumps(x) for x in righe) + "\n")
    monkeypatch.setattr(M, "PLAUD", tmp_path)
    assert M.scritte_da_noi() == {"f": {"Speaker 2": "owner"}}


def test_scritte_da_noi_salta_errori_cadute_e_ritorni(tmp_path, monkeypatch):
    ""

    def rin(ts, slot, perche="verifica"):
        return {"ts": ts, "kind": "rename", "file_id": "f", "esito": "in_corso",
                "ops": {slot: {"old": slot, "new": "A B", "perche": perche}}}

    def esito(ts, voce_ts, e):
        return {"ts": ts, "kind": "esito", "file_id": "f", "voce_ts": voce_ts, "esito": e}

    righe = [
        rin("t1", "Speaker 1"), esito("e1", "t1", "fatto"),
        rin("t2", "Speaker 2"), esito("e2", "t2", "errore"),
        rin("t3", "Speaker 3"),
        rin("t4", "Speaker 4"), esito("e4", "t4", "fatto"),
        {"ts": "r4", "kind": "ritorno", "file_id": "f", "voce_ts": "t4", "esito": "in_corso"}, esito("e5", "r4", "fatto"),
    ]
    (tmp_path / "write_history.jsonl").write_text("\n".join(json.dumps(x) for x in righe) + "\n")
    monkeypatch.setattr(M, "PLAUD", tmp_path)
    assert M.scritte_da_noi() == {"f": {"Speaker 1": "verifica"}}


def test_persona_di_riga_dalla_via_di_chi_domina_e_del_titolare():
    ""

    voci = [{"voce": "Speaker 1", "etichetta": "Speaker 1", "livello": "senza nome", "righe_nomi": [
        _riga("Speaker 1", 5.0, "plaud", "generico"),
        _riga("Persona Due", 3.0, "dominante_verificato"),
        _riga("titolare esempio", 2.0, "impronta_titolare", "owner"),
        _riga("Persona Quattro", 2.0, "impronta_titolare"),
    ]}]
    assert M.nomi_sicuri(voci, {}, {}, {}) == {
        "Speaker 1": [("Persona Due", "plaud"), ("titolare esempio", "plaud")]
    }
    assert M.da_riga_sicura({"da": "dominante_verificato", "classe": "nome"})
    assert not M.da_riga_sicura({"da": "impronta_titolare", "classe": "nome"})
    assert not M.da_riga_sicura({"da": "noi", "classe": "nome"})


def test_due_persone_di_riga_un_solo_incontro_quello_della_verifica(giro, monkeypatch):
    ""
    voce = {"voce": "Speaker 1", "etichetta": "Persona Quattro", "livello": "solo nome", "classe": "nome",
            "minuti": 11.0, "righe_nomi": [_riga("Persona Quattro", 8.0, "plaud"), _riga("Persona Due", 3.0, "verifica")]}
    q = {"registrazioni": [{"id": FID, "data": "2026-07-24", "titolo": "Chiamata", "voci": [voce]}]}
    (giro.parent.parent / "plaud" / "quadro" / "quadro.json").write_text(json.dumps(q))
    schede = {"persona due": "person_due", "persona quattro": "person_quattro"}
    monkeypatch.setattr(M, "risolvi", lambda nome, *a, **k: schede.get(M.norm(nome)))
    scritti = []
    monkeypatch.setattr(
        M, "_write_profiles", lambda: lambda fatti, dry_run: scritti.extend(fatti) or {}
    )
    c = M.run(True)
    assert [f.entity_id for f in scritti] == ["person_due"]
    assert c["fatti"] == 1 and c["fatti_da_plaud"] == 1




_META = {"st": 0, "duration_sec": 600, "date": "2026-03-01", "filename": "x", "scene": 1}


def _seg(slot, label, a, b):
    return {
        "original_speaker": slot,
        "speaker": label,
        "start_time": a,
        "end_time": b,
        "content": "ok",
    }


def _quadro(tmp_path, monkeypatch, storia, segs):
    ""
    from tools.plaud import pl_quadro as Q

    p = tmp_path / "write_history.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in storia) + "\n")
    monkeypatch.setattr(Q, "WRITE_HISTORY", p)
    ctx = {"eventi": [], "pool": frozenset(), "kb_full": {}, "fatti": {}, "nostre": Q.scritture_nostre(),
           "conferme": {}, "dettaglio": lambda fid: {}, "righe_nostre": Q.scritture_nostre_per_riga(),
           "righe_incerte": Q.scritture_incerte_per_riga()}
    return Q.analizza("F", _META, segs, ctx)["voci"]


def _per_riga(ts, slot, righe, perche="dominante_verificato"):
    return {"ts": ts, "kind": "segment_relabel", "versione": 2, "file_id": "F", "esito": "in_corso",
            "righe_per_slot": {slot: {"nome": "x", "perche": perche, "regola": "R4-righe", "righe": righe}},
            "fonti": ["raw"], "copia_grezzo": "/g", "copia_rifinito": None}


def _esito(voce_ts, e, ts):
    return {"ts": ts, "kind": "esito", "file_id": "F", "voce_ts": voce_ts, "esito": e}


def test_l_etichetta_entra_per_la_corsia_solo_se_e_il_nome_che_ha_scritto(tmp_path, monkeypatch):
    ""


    rinomina = {"ts": "2026-12-01T10:00:00", "kind": "rename", "file_id": "F",
                "ops": {"Speaker 1": {"old": "Speaker 1", "new": "Persona Uno", "perche": "lettore"}}}
    w = _per_riga("2026-12-15T10:00:00", "Speaker 1", [{"start_time": 0, "end_time": 60000, "segment_uid": None,
                                                        "prima": "Persona Uno", "dopo": "titolare esempio"}],
                  perche="impronta_titolare")
    segs = [_seg("Speaker 1", "titolare esempio", 0, 60000), _seg("Speaker 1", "Persona Uno", 60000, 180000),
            _seg("Speaker 1", "Persona Tre", 180000, 330000)]
    voci = _quadro(tmp_path, monkeypatch, [rinomina, w, _esito(w["ts"], "fatto", "e")], segs)
    out = M.nomi_sicuri(voci, {}, {}, {"Speaker 1": "lettore"})
    assert out == {"Speaker 1": [("Persona Uno", "plaud"), ("titolare esempio", "plaud")]}

    segs[2] = _seg("Speaker 1", "Persona Tre", 180000, 190000)
    voci = _quadro(tmp_path, monkeypatch, [rinomina, w, _esito(w["ts"], "fatto", "e")], segs)
    assert M.nomi_sicuri(voci, {}, {}, {"Speaker 1": "lettore"})["Speaker 1"][0] == (
        "Persona Uno",
        "plaud",
    )
    assert M.etichetta_della_rinomina({"provenienza": "noi"})
    assert not M.etichetta_della_rinomina(
        {"provenienza": "Owner"}
    ) and not M.etichetta_della_rinomina({})


def test_voce_mista_entrano_solo_le_persone_delle_vie_per_riga(tmp_path, monkeypatch):
    ""

    rinomina = {"ts": "2026-12-01T10:00:00", "kind": "rename", "file_id": "F",
                "ops": {"Speaker 1": {"old": "Speaker 1", "new": "Persona Uno", "perche": "lettore"}}}
    w = _per_riga("2026-12-15T10:00:00", "Speaker 1", [{"start_time": 360000, "end_time": 420000,
                                                        "segment_uid": None, "prima": "Persona Uno",
                                                        "dopo": "Persona Due"}])
    segs = [_seg("Speaker 1", "Persona Uno", 0, 360000), _seg("Speaker 1", "Persona Due", 360000, 420000),
            _seg("Speaker 1", "Persona Tre", 420000, 480000)]
    voci = _quadro(tmp_path, monkeypatch, [rinomina, w, _esito(w["ts"], "fatto", "e")], segs)
    mista = {"Speaker 1": {"voce_mista": True, "non_e": []}}
    assert M.nomi_sicuri(voci, mista, {}, {"Speaker 1": "lettore"}) == {
        "Speaker 1": [("Persona Due", "plaud")]
    }

    assert M.nomi_sicuri(voci, {}, {}, {"Speaker 1": "lettore"}) == {
        "Speaker 1": [("Persona Uno", "plaud"), ("Persona Due", "plaud")]}


def test_un_non_c_era_ferma_la_persona_su_ogni_voce_di_voce_e_di_riga(giro, monkeypatch):
    ""


    from tools.plaud import pl_conferme, pl_verifica

    righe = [{"id": "c1", "file_id": FID, "slot": "Speaker 1", "nome": "Persona Uno"},
             {"id": "c2", "file_id": FID, "slot": "Speaker 1", "non_c_era": "Persona Due"}]
    monkeypatch.setattr(pl_conferme, "stato", lambda: _stato(righe))
    monkeypatch.setattr(pl_verifica, "nomi_verificati", lambda: {(FID, "Speaker 3"): "Persona Due"})
    voci = [
        {"voce": "Speaker 1", "etichetta": "Persona Uno", "livello": "confermato", "classe": "nome", "minuti": 5.0},
        {"voce": "Speaker 2", "etichetta": "", "livello": "senza nome", "classe": "generico", "minuti": 7.0,
         "righe_nomi": [_riga("Speaker 2", 4.0, "plaud", "generico"), _riga("Persona Due", 3.0, "dominante_verificato")]},
        {"voce": "Speaker 3", "etichetta": "", "livello": "senza nome", "classe": "generico", "minuti": 2.0},
    ]
    q = {"registrazioni": [{"id": FID, "data": "2026-07-24", "titolo": "Chiamata", "voci": voci}]}
    (giro.parent.parent / "plaud" / "quadro" / "quadro.json").write_text(json.dumps(q))
    schede = {"persona uno": "person_uno", "persona due": "person_due"}
    monkeypatch.setattr(M, "risolvi", lambda nome, *a, **k: schede.get(M.norm(nome)))
    scritti = []
    monkeypatch.setattr(
        M, "_write_profiles", lambda: lambda fatti, dry_run: scritti.extend(fatti) or {}
    )
    M.run(True)
    assert [f.entity_id for f in scritti] == ["person_uno"]

    assert M.nomi_sicuri(voci, {}, {"Speaker 3": "Persona Due"}, {}, {"persona due"}) == {
        "Speaker 1": [("Persona Uno", "plaud")]}

    assert M.nomi_sicuri(voci, {}, {"Speaker 3": "Persona Due"}, {}) == {
        "Speaker 1": [("Persona Uno", "plaud")], "Speaker 2": [("Persona Due", "plaud")],
        "Speaker 3": [("Persona Due", "verifica")]}


def _stato(righe):
    ""

    p = Path(__file__).resolve().parents[1] / "tools" / "plaud" / "pl_conferme.py"
    spec = importlib.util.spec_from_file_location("pl_conferme_per_la_prova", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.stato(righe=righe)


def test_il_nome_dato_dal_titolare_alla_voce_ferma_le_altre_persone_di_riga():
    ""

    voci = [{"voce": "Speaker 2", "etichetta": "Persona Due", "livello": "smentito", "classe": "nome",
             "righe_nomi": [_riga("Persona Due", 3.0, "dominante_verificato"), _riga("Persona Uno", 1.0, "dominante_verificato"),
                            _riga("Speaker 2", 1.0, "plaud", "generico")]}]
    assert M.nomi_sicuri(voci, {"Speaker 2": {"nome": "Persona Uno", "non_e": []}}, {}, {}) == {
        "Speaker 2": [("Persona Uno", "owner")]}


def test_la_persona_di_riga_si_misura_sulle_righe_scritte(tmp_path, monkeypatch):
    ""

    for fine, attesa in ((18000, {}), (40000, {"Speaker 1": [("Persona Due", "plaud")]})):
        w = _per_riga("2026-12-15T10:00:00", "Speaker 1", [{"start_time": 0, "end_time": fine, "segment_uid": None,
                                                            "prima": "Speaker 1", "dopo": "Persona Due"}])
        segs = [_seg("Speaker 1", "Persona Due", 0, fine), _seg("Speaker 1", "Persona Due", fine, fine + 15000),
                _seg("Speaker 1", "Speaker 1", fine + 15000, 400000)]
        voci = _quadro(tmp_path, monkeypatch, [w, _esito(w["ts"], "fatto", "e")], segs)
        assert M.nomi_sicuri(voci, {}, {}, {}) == attesa


def test_le_scritture_incerte_non_portano_nessuno_nel_kb(tmp_path, monkeypatch):
    ""

    rinomina = {"ts": "2026-12-15T09:00:00", "kind": "rename", "file_id": "F", "esito": "in_corso",
                "ops": {"Speaker 2": {"old": "Speaker 2", "new": "Persona Uno", "perche": "verifica"}}}
    w = _per_riga("2026-12-15T10:00:00", "Speaker 1", [{"start_time": 0, "end_time": 120000, "segment_uid": None,
                                                        "prima": "Speaker 1", "dopo": "Persona Due"}])
    segs = [_seg("Speaker 1", "Persona Due", 0, 120000), _seg("Speaker 1", "Speaker 1", 120000, 400000),
            _seg("Speaker 2", "Persona Uno", 400000, 500000)]
    for storia in ([rinomina, _esito(rinomina["ts"], "errore", "e1"), w, _esito(w["ts"], "errore", "e2")],
                   [rinomina, w]):
        voci = _quadro(tmp_path, monkeypatch, storia, segs)
        per = {v["voce"]: v for v in voci}
        assert per["Speaker 2"]["provenienza"] == "noi_incerta"
        assert {x["etichetta"]: x["da"] for x in per["Speaker 1"]["righe_nomi"]}[
            "Persona Due"
        ] == "noi_incerta"
        p = tmp_path / "plaud"
        p.mkdir(exist_ok=True)
        (p / "write_history.jsonl").write_text("\n".join(json.dumps(x) for x in storia) + "\n")
        monkeypatch.setattr(M, "PLAUD", p)
        assert M.nomi_sicuri(voci, {}, {}, M.scritte_da_noi().get("F", {})) == {}


@pytest.mark.parametrize(
    "risposte",
    [
        {},
        {"titolare esempio": "person_tit_app"},
    ],
)
def test_il_titolare_non_prende_fatti_da_nessuna_delle_sue_schede(giro, monkeypatch, risposte):
    ""


    monkeypatch.setattr(M, "_NOME_PROPRIETARIO", "Titolare Esempio")
    monkeypatch.setattr(M, "risolvi", _RISOLVI_VERO)
    voce = {"voce": "Speaker 1", "etichetta": "", "livello": "senza nome", "classe": "generico", "minuti": 10.0,
            "righe_nomi": [_riga("Speaker 1", 4.0, "plaud", "generico"),
                           _riga("Titolare Esempio", 2.0, "impronta_titolare", "owner"),
                           _riga("Titolare Esteso Esempio", 1.0, "impronta_titolare", "owner"),
                           _riga("Persona Due", 3.0, "dominante_verificato")]}
    q = {"registrazioni": [{"id": FID, "data": "2026-07-24", "titolo": "Chiamata", "voci": [voce]}]}
    (giro.parent.parent / "plaud" / "quadro" / "quadro.json").write_text(json.dumps(q))
    monkeypatch.setattr(M, "indice_persone", lambda: ({"titolare esempio": [("person_tit_kb", 10)],
                                                      "persona due": [("person_due", 4)]}, {}))
    monkeypatch.setattr(M, "alias_per_nome", lambda: {"titolare esteso esempio": "person_tit_kb"})
    monkeypatch.setattr(M, "identita_di_owner", lambda: dict(risposte))
    scritti = []
    monkeypatch.setattr(
        M, "_write_profiles", lambda: lambda fatti, dry_run: scritti.extend(fatti) or {}
    )
    c = M.run(True)
    assert [f.entity_id for f in scritti] == ["person_due"]
    assert c["fatti"] == 1
