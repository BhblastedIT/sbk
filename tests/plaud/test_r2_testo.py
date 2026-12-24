""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools.plaud.regole import nomi  # noqa: E402
from tools.plaud.regole import r2_testo as r2  # noqa: E402

CAMPI = {
    "file_id", "slot", "tipo", "nome", "solo_nome", "attributo", "direzione", "regola", "famiglia", "sottotipo",
    "forza", "gruppo", "prova",
}


@pytest.fixture(autouse=True)
def senza_dati_veri(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr(nomi, "NAME_INDEX", tmp_path / "manca.json")
    monkeypatch.setattr(nomi, "PERSONE", tmp_path / "persone")
    nomi.alias_kb.cache_clear()
    yield
    nomi.alias_kb.cache_clear()


POOL = nomi.nomi_persona(con_alias=False)


def seg(slot, testo, a_s=0, b_s=None):
    a = int(a_s * 1000)
    b = int((b_s if b_s is not None else a_s + 5) * 1000)
    return {
        "original_speaker": slot,
        "speaker": slot,
        "content": testo,
        "start_time": a,
        "end_time": b,
    }


def trova(sig, **kw):
    return [s for s in sig if all(s.get(k) == v for k, v in kw.items())]





def test_pool_stretto_senza_luoghi_e_marchi():
    for x in ("dubai", "acme", "shopify", "como", "argentina", "struttura"):
        assert x not in POOL
    for x in ("marco", sorted(nomi.NOMI_ITALIANI)[43], "peppe", "giuseppe", "titolare"):
        assert x in POOL


def test_pool_prende_il_primo_nome_delle_etichette():
    p = nomi.nomi_persona(["Zebedeo Rossi", "Speaker 3", "r"], con_alias=False)
    assert "zebedeo" in p and "speaker" not in p and "r" not in p


def test_genere_dal_nome():
    assert nomi.genere_nome("Andrea Esempio") == "m"
    assert nomi.genere_nome("Luca") == "m"
    assert nomi.genere_nome("Stefania Esempio") == "f"
    assert nomi.genere_nome("Stefania") == "f"
    assert nomi.genere_nome("Peppe") == "m"
    assert nomi.genere_nome("Xq") == ""


def test_diminutivi_e_corrispondenza():
    assert nomi.nome_intero("peppe") == "giuseppe"
    assert nomi.corrisponde("Peppe", "Giuseppe Esempio")
    assert nomi.corrisponde("Tito", "titolare.esempio")
    assert not nomi.corrisponde("marco", "Giuseppe Esempio")
    assert nomi.corrisponde("marco esempio", "Marco Esempio")
    assert nomi.corrisponde("luca stabile", "Luca")
    assert not nomi.corrisponde("marco esempio", "Marco Prova")
    assert nomi.corrisponde("titolare esempio", "titolare.esempio")


def test_alias_kb_regge_solo_se_diminutivo(tmp_path, monkeypatch):
    persone = tmp_path / "persone"
    persone.mkdir()
    (persone / "p1.json").write_text(
        json.dumps({"entity_id": "p1", "canonical_name": "Sebastiano Verdi"})
    )
    (persone / "p2.json").write_text(
        json.dumps({"entity_id": "p2", "canonical_name": "Terzo Esempio"})
    )
    idx = tmp_path / "idx.json"
    idx.write_text(
        json.dumps({"alias": {"seba": ["p1"], "gianlucas": ["p2"], "partnership": ["p2"]}})
    )
    monkeypatch.setattr(nomi, "NAME_INDEX", idx)
    monkeypatch.setattr(nomi, "PERSONE", persone)
    nomi.alias_kb.cache_clear()
    assert nomi.alias_kb() == {"seba": "sebastiano"}





def test_formato_dei_segnali():
    sig = r2.segnali_registrazione(
        "f1",
        [seg("Speaker 1", "Senti Marco, che ne pensi?"), seg("Speaker 2", "Penso di sì.", 6)],
        POOL,
    )
    assert sig
    for s in sig:
        assert set(s) == CAMPI

        assert (0 < s["forza"] <= 1 or s["gruppo"] == "non_persona") and len(s["prova"]) <= 200
        assert s["direzione"] in ("a_favore", "contro", "esclude")
        assert s["tipo"] in ("voce", "roster", "attributo")


def test_vocativo_va_alla_voce_dopo_e_esclude_chi_parla():
    sig = r2.segnali_registrazione(
        "f1", [seg("Speaker 1", "Senti Marco, vieni qua."), seg("Speaker 2", "Arrivo.", 6)], POOL
    )
    a = trova(sig, regola="R2-01", slot="Speaker 2", nome="marco", direzione="a_favore")
    assert a and a[0]["solo_nome"] and a[0]["forza"] == r2.REGOLE["R2-01"][1]
    assert trova(sig, regola="R2-17", slot="Speaker 1", nome="marco", direzione="esclude")


def test_saluto_ad_altri_spento_e_saluto_a_owner_in_chiusura_va_prima():
    segs = [seg("Speaker 1", "Ciao Marco, benvenuto.", 0), seg("Speaker 2", "Eccomi qua.", 6)]
    segs += [
        seg("Speaker 2" if i % 2 else "Speaker 1", "Parliamo di lavoro.", 20 + i * 30)
        for i in range(20)
    ]
    segs += [
        seg("Speaker 3", "Allora ci vediamo.", 700),
        seg("Speaker 1", "Ciao Titolare, a presto.", 706),
    ]
    sig = r2.segnali_registrazione("f1", segs, POOL)

    assert not [s for s in sig if s["nome"] == "marco" and s["direzione"] == "a_favore"]
    assert trova(sig, regola="R2-17", slot="Speaker 1", nome="marco")
    ch = trova(sig, regola="R2-09")
    assert ch and ch[0]["slot"] == "Speaker 3" and "voce prima" in ch[0]["sottotipo"]


def test_nome_detto_per_presentarsi_non_e_vocativo():
    sig = r2.segnali_registrazione(
        "f1", [seg("Speaker 1", "Quinto, sono Quinto."), seg("Speaker 2", "Ciao.", 6)], POOL
    )
    assert not [s for s in sig if s["nome"] == "quinto"]


def test_sono_marco_spento_pronto_sono_resta():
    sig = r2.segnali_registrazione(
        "f1", [seg("Speaker 1", "Allora io sono Marco."), seg("Speaker 2", "Piacere.", 6)], POOL
    )
    assert not trova(sig, regola="R2-10")


def test_vocativo_a_owner_e_attributo_debole():
    sig = r2.segnali_registrazione(
        "f1",
        [seg("Speaker 1", "Titolare, tu che dici?"), seg("Speaker 2", "Dico di sì.", 6)],
        POOL,
    )
    s = trova(sig, regola="R2-09", slot="Speaker 2")
    assert s and s[0]["attributo"] == {"e_owner": True} and s[0]["forza"] <= 0.4
    n = trova(sig, regola="R2-17", slot="Speaker 1", attributo={"non_owner": True})
    assert n and n[0]["forza"] == 0.3


def test_dice_owner_non_basta_per_non_owner():

    sig = r2.segnali_registrazione(
        "f1",
        [
            seg("Speaker 1", "Poi Titolare mi ha detto di farlo subito."),
            seg("Speaker 2", "Ok.", 6),
        ],
        POOL,
    )
    assert not [
        s for s in sig if s["slot"] == "Speaker 1" and (s["attributo"] or {}).get("non_owner")
    ]
    assert not trova(sig, regola="R2-21")


def test_terza_persona_esclude_chi_parla_e_la_registrazione():
    sig = r2.segnali_registrazione(
        "f1",
        [seg("Speaker 1", "Ieri ho parlato con Luca del progetto."), seg("Speaker 2", "Bene.", 6)],
        POOL,
    )
    assert trova(sig, regola="R2-18", slot="Speaker 1", nome="luca", direzione="esclude")
    r = trova(sig, regola="R2-21", nome="luca")
    assert (
        r and r[0]["slot"] is None and r[0]["tipo"] == "roster" and r[0]["direzione"] == "esclude"
    )


def test_discorso_riportato_non_dice_chi_parla_dopo():
    ""

    sig = r2.segnali_registrazione(
        "f1",
        [
            seg("Speaker 1", "E io gli ho detto: senti Marco, basta."),
            seg("Speaker 2", "Hai fatto bene.", 6),
        ],
        POOL,
    )
    assert not trova(sig, regola="R2-01", nome="marco")
    e = trova(sig, regola="R2-17", nome="marco")
    assert e and e[0]["forza"] == round(r2.REGOLE["R2-17"][1] * r2.RIPORTATO, 3)


def test_cognome_accanto_e_terza_persona_non_sono_vocativi():
    m = re.search(r"(Marco)", "Esempio, aspetta, Marco.")
    r2._KB_INTERI = {"marco esempio"}
    try:
        assert r2._non_vocativo("Esempio, aspetta, Marco.", m, "marco") == "cognome accanto"
        t = "guarda Marco ha detto che va bene"
        assert (
            r2._non_vocativo(t, re.search(r"(Marco)", t), "marco") == "terza persona dopo il nome"
        )
        t = "Marco, vieni un attimo"
        assert r2._non_vocativo(t, re.search(r"(Marco)", t), "marco") is None
    finally:
        r2._KB_INTERI = None


def test_diminutivo_porta_al_nome_intero():
    sig = r2.segnali_registrazione(
        "f1", [seg("Speaker 1", "Peppe, ci sei?"), seg("Speaker 2", "Sì, ci sono.", 6)], POOL
    )
    a = [
        s
        for s in sig
        if s["slot"] == "Speaker 2" and s["direzione"] == "a_favore" and s["tipo"] == "voce"
    ]
    assert a and a[0]["nome"] == "giuseppe" and "peppe" in a[0]["prova"]


def test_presentazioni():
    sig = r2.segnali_registrazione(
        "f1",
        [
            seg("Speaker 1", "Pronto, sono Marco dello studio."),
            seg("Speaker 2", f"Ciao, io sono {r2._NOME_TITOLARE_CERCATO}.", 6),
        ],
        POOL,
    )
    assert trova(sig, regola="R2-11", slot="Speaker 1", nome="marco")
    assert trova(sig, regola="R2-15", slot="Speaker 2", attributo={"e_owner": True})


def test_senza_dati_propri_presentazione_e_vocativo_non_riconoscono_nessuno(tmp_path, monkeypatch):


    import importlib.util

    vuota = tmp_path / "privato"
    vuota.mkdir()
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(vuota))
    spec = importlib.util.spec_from_file_location("r2_testo_senza_dati", Path(r2.__file__))
    senza = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(senza)

    presentazione = [getattr(senza, k) for k in dir(senza) if k.endswith("_SELF")]
    vocativo = [getattr(senza, k) for k in dir(senza) if k.endswith("_VOC")]
    assert len(presentazione) == len(vocativo) == 1
    testi = [
        "I'm the owner",
        "Sono the owner",
        "io sono the owner",
        "Ciao the owner, dimmi",
        "Sono Owner",
        "Io sono Owner",
        "Buongiorno a tutti, partiamo dal primo punto.",
    ]
    for t in testi:
        assert presentazione[0].search(t) is None, t
        assert vocativo[0].search(t) is None, t


def test_genere_di_se():
    segs = [
        seg("Speaker 1", "Sono stata contenta, sono arrivata tardi."),
        seg("Speaker 2", "Io sono stanco e sono molto preoccupato.", 6),
        seg("Speaker 3", "Sono contento.", 12),
    ]
    sig = r2.segnali_registrazione("f1", segs, POOL)
    assert trova(sig, regola="R2-22", slot="Speaker 1", attributo={"genere": "f"})
    assert trova(sig, regola="R2-22", slot="Speaker 2", attributo={"genere": "m"})
    assert trova(sig, regola="R2-23", slot="Speaker 3", attributo={"genere": "m"})


def test_chi_da_del_lei_non_e_owner():
    sig = r2.segnali_registrazione(
        "f1",
        [seg("Speaker 1", "Mi dica pure, si accomodi. Come sta?"), seg("Speaker 2", "Bene.", 6)],
        POOL,
    )
    assert trova(sig, regola="R2-26", slot="Speaker 1", attributo={"non_owner": True})


def test_domande_e_quota_solo_con_tre_voci():
    def giro(n_voci):
        segs = []
        for k in range(n_voci):
            slot = f"Speaker {k + 1}"
            testo = "Come va? E poi? Davvero?" if k == 0 else "Va bene così."
            segs.append(seg(slot, testo, k * 100, k * 100 + 70 + (20 if k == 1 else 0)))
        return r2.segnali_registrazione("f1", segs, POOL)

    s3 = giro(3)
    assert trova(s3, regola="R2-27", slot="Speaker 1", attributo={"e_owner": True})
    assert trova(s3, regola="R2-28", slot="Speaker 2", attributo={"e_owner": True})
    s2 = giro(2)
    assert not trova(s2, regola="R2-27") and not trova(s2, regola="R2-28")


def test_frasi_di_owner_e_inglese():
    segs = [
        seg("Speaker 1", "Il nostro team chiude il trimestre."),
        seg("Speaker 2", "I think that we can do it, and this is what we have.", 6),
        seg("Speaker 2", "You are right, it is the plan that we will follow.", 12),
        seg("Speaker 2", "There is a lot of work that we have to do.", 18),
    ]
    sig = r2.segnali_registrazione("f1", segs, POOL)
    assert trova(sig, regola="R2-32", slot="Speaker 1", attributo={"e_owner": True})
    assert trova(sig, regola="R2-34", slot="Speaker 2", attributo={"lingua": "en"})


def _frasi_r2_32(sig):
    ""
    righe = trova(sig, regola="R2-32", slot="Speaker 1")
    return [r["prova"] for r in righe]


def test_i_modi_di_dire_del_titolare_vengono_dai_dati_propri():


    finte, casa = _finti_r2("FRASI_DEL_TITOLARE"), _finti_r2("FRASI_DI_CASA")
    dove = _frasi(r2).index(finte[0])
    assert _frasi(r2)[dove : dove + len(finte)] == tuple(finte)
    assert _frasi(r2).index(casa[-1]) < dove
    sig = r2.segnali_registrazione("f1", [seg("Speaker 1", f"ok {finte[1]} ok")], POOL)
    assert len(_frasi_r2_32(sig)) == 1 and _frasi_r2_32(sig)[0].endswith(finte[1])


def _frasi(modulo):
    ""

    (elenco,) = [
        v for k, v in vars(modulo).items() if k.startswith("FRASI_") and isinstance(v, tuple)
    ]
    return elenco


def _finti_r2(chiave):
    ""
    f = _REPO / "tests" / "fixtures" / "privato" / "r2_testo.json"
    return json.loads(f.read_text(encoding="utf-8"))[chiave]


def test_senza_modi_di_dire_nei_dati_restano_le_frasi_generiche(tmp_path, monkeypatch):

    import importlib.util

    finte, casa = _finti_r2("FRASI_DEL_TITOLARE"), _finti_r2("FRASI_DI_CASA")
    vuota = tmp_path / "privato"
    vuota.mkdir()
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(vuota))
    spec = importlib.util.spec_from_file_location("r2_testo_senza_frasi", Path(r2.__file__))
    senza = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(senza)

    assert list(_frasi(senza)) == [f for f in _frasi(r2) if f not in finte and f not in casa]
    sig = senza.segnali_registrazione("f1", [seg("Speaker 1", f"ok {finte[1]} ok")], POOL)
    assert _frasi_r2_32(sig) == []
    generica = _frasi(senza)[-1]
    sig = senza.segnali_registrazione("f1", [seg("Speaker 1", f"ok {generica} ok")], POOL)
    assert len(_frasi_r2_32(sig)) == 1 and _frasi_r2_32(sig)[0].endswith(generica)


def test_accorpa_conta_le_volte():
    segs = [
        seg("Speaker 1", "Ieri ho parlato con Luca."),
        seg("Speaker 1", "Poi ho parlato con Luca di nuovo.", 6),
    ]
    sig = r2.segnali_registrazione("f1", segs, POOL)
    a = trova(sig, regola="R2-18", nome="luca")
    assert len(a) == 1 and a[0]["prova"].startswith("2 volte")





def test_file_spezzati_entro_dieci_minuti():
    regs = [
        {"fid": "a", "st": 1_000_000, "dur": 600, "nomi": ["marco esempio"]},
        {"fid": "b", "st": 1_000_000 + 600_000 + 300_000, "dur": 60, "nomi": []},
        {
            "fid": "c",
            "st": 1_000_000 + 600_000 + 300_000 + 60_000 + 1_200_000,
            "dur": 60,
            "nomi": ["luca"],
        },
    ]
    sig = r2.segnali_spezzati(regs)
    b = trova(sig, file_id="b", regola="R2-33")
    assert (
        b and b[0]["nome"] == "marco esempio" and b[0]["tipo"] == "roster" and b[0]["slot"] is None
    )
    assert not trova(sig, file_id="c") and not trova(sig, file_id="b", nome="luca")


def test_etichette_nome_toglie_generiche_owner_e_nostre():
    segs = [
        {"original_speaker": "Speaker 1", "speaker": "Marco Esempio", "content": "x", "start_time": 0, "end_time": 9},
        {"original_speaker": "Speaker 2", "speaker": "titolare esempio", "content": "x", "start_time": 0, "end_time": 9},
        {"original_speaker": "Speaker 3", "speaker": "Speaker 3", "content": "x", "start_time": 0, "end_time": 9},
        {"original_speaker": "Speaker 4", "speaker": "Luca Prova", "content": "x", "start_time": 0, "end_time": 9},
    ]
    assert r2.etichette_nome(segs, {"Speaker 4": "Luca Prova"}) == ["marco esempio"]


def _rinomina(ts, slot, nuovo, fid="f", esito=None):
    v = {"ts": ts, "kind": "rename", "file_id": fid, "sources": ["raw"],
         "ops": {slot: {"old": slot, "new": nuovo, "perche": "verifica"}}}
    if esito is not None:
        v["esito"] = esito
    return v


def _esito(voce_ts, esito, fid="f"):
    return {
        "ts": voce_ts + "-e",
        "kind": "esito",
        "file_id": fid,
        "voce_ts": voce_ts,
        "esito": esito,
    }



_DEL_30_09 = {
    "ts": "t-vecchia",
    "kind": "segment_relabel",
    "file_id": "f",
    "backup_raw": "/x/a.json",
    "by": "prova",
}
_PER_RIGA = {"ts": "t-righe", "kind": "segment_relabel", "versione": 2, "file_id": "f", "esito": "in_corso",
             "righe_per_slot": {"Speaker 6": {"nome": "titolare", "perche": "impronta_titolare", "regola": "prova",
                                              "righe": [{"start_time": 0, "end_time": 9, "segment_uid": None,
                                                         "prima": "Speaker 6", "dopo": "Nomesei"}]}},
             "fonti": ["raw"], "copia_grezzo": "/g", "copia_rifinito": None}


def _nostre_di_prima(p):
    ""
    out = {}
    for line in p.read_text().splitlines():
        try:
            w = json.loads(line)
        except json.JSONDecodeError:
            continue
        for slot, op in (w.get("ops") or {}).items():
            if isinstance(op, dict) and op.get("new"):
                out.setdefault(w.get("file_id", ""), {})[slot] = op["new"]
    return out


def test_nostre_conta_le_scritture_nostre_anche_incerte(tmp_path, monkeypatch):
    ""




    voci = [
        _rinomina("t1", "Speaker 1", "Nomeuno"),
        _rinomina("t2", "Speaker 2", "Nomedue", esito="in_corso"),
        _esito("t2", "fatto"),
        _rinomina("t3", "Speaker 3", "Nometre", esito="in_corso"),
        _esito("t3", "errore"),
        _rinomina("t4", "Speaker 4", "Nomequattro", esito="in_corso"),
        _rinomina("t5", "Speaker 5", "Nomecinque", esito="in_corso"),
        _esito("t5", "fatto"),
        {
            "ts": "t6",
            "kind": "ritorno",
            "file_id": "f",
            "voce_ts": "t5",
            "fonti": ["raw"],
            "esito": "in_corso",
        },
        _esito("t6", "fatto"),
        _PER_RIGA,
        _esito("t-righe", "fatto"),
        _DEL_30_09,
    ]
    p = tmp_path / "write_history.jsonl"
    p.write_text("\n".join(json.dumps(v) for v in voci) + "\nnon json\n\n", encoding="utf-8")
    monkeypatch.setattr(r2, "WRITE_HISTORY", p)
    assert dict(r2._nostre()) == {"f": {"Speaker 1": "Nomeuno", "Speaker 2": "Nomedue", "Speaker 3": "Nometre",
                                        "Speaker 4": "Nomequattro"}}
    monkeypatch.setattr(r2, "WRITE_HISTORY", tmp_path / "manca.jsonl")
    assert dict(r2._nostre()) == {}


def test_nostre_sulle_voci_di_prima_da_quello_che_dava_prima(tmp_path, monkeypatch):
    ""

    voci = [
        _rinomina("t1", "Speaker 1", "Nomeuno"),
        _rinomina("t2", "Speaker 2", "Nomedue", fid="g"),
        _DEL_30_09,
        _rinomina("t3", "Speaker 1", "Nomeuno Cognomeuno"),
        {"ts": "t4", "kind": "rename", "file_id": "f", "ops": {"Speaker 3": {"old": "Speaker 3"}}},
    ]
    p = tmp_path / "write_history.jsonl"
    p.write_text("\n".join(json.dumps(v) for v in voci) + "\n", encoding="utf-8")
    monkeypatch.setattr(r2, "WRITE_HISTORY", p)
    attese = {"f": {"Speaker 1": "Nomeuno Cognomeuno"}, "g": {"Speaker 2": "Nomedue"}}
    assert _nostre_di_prima(p) == attese
    assert dict(r2._nostre()) == attese


def test_nostre_non_legge_ops_dentro_una_voce_per_riga(tmp_path, monkeypatch):
    ""

    ops = {"Speaker 6": {"old": "Speaker 6", "new": "Nomesei", "perche": "verifica"}}
    voci = [{**_PER_RIGA, "ops": ops}, _esito("t-righe", "fatto"),
            {"ts": "t-nulla", "kind": "segment_relabel", "versione": 2, "file_id": "f", "righe_per_slot": None,
             "ops": ops}]
    p = tmp_path / "write_history.jsonl"
    p.write_text("\n".join(json.dumps(v) for v in voci) + "\n", encoding="utf-8")
    monkeypatch.setattr(r2, "WRITE_HISTORY", p)
    assert dict(r2._nostre()) == {}


def test_indirizzo_email_detto_a_voce_e_chi_parla():
    ""
    segs = [
        seg("Speaker 1", "Dammi il tuo indirizzo che ti scrivo.", 0),
        seg("Speaker 2", "Facile, te lo dico adesso: andrea. prova@esempio. com.", 6),
        seg("Speaker 1", "Allora scrivi a marco.rossi@esempio.example per il resto.", 12),
    ]
    sig = r2.segnali_registrazione("f1", segs, POOL)
    a_favore = trova(sig, regola="R2-11", direzione="a_favore")
    assert [(s["slot"], s["nome"]) for s in a_favore] == [("Speaker 2", "andrea prova")]
    assert "indirizzo email" in a_favore[0]["sottotipo"]


def test_indirizzo_di_una_casella_che_si_crea_non_e_di_chi_parla():
    ""
    segs = [
        seg(
            "Speaker 1",
            "Allora per lui facciamo la casella primo. verdi@ext. alfa. com, sul nostro dominio.",
            0,
        ),
        seg("Speaker 2", "Ok, va bene.", 6),
    ]
    sig = r2.segnali_registrazione("f1", segs, POOL | {"primo", "verdi"})
    assert trova(sig, regola="R2-11", direzione="a_favore") == []


def test_frasi_di_servizio_e_forma_della_voce():
    ""
    segs = [
        seg("Speaker 1", "Allora domani sentiamo il commercialista per la fattura", 0),
        seg("Speaker 2", "Vi porto il conto? Oppure volete un dolce, abbiamo il tiramisù", 10),
        seg("Speaker 1", "Sì grazie", 20),
        seg("Speaker 3", "Ok.", 25),
        seg("Speaker 1", "E poi vediamo", 30),
    ]
    sig = r2.segnali_registrazione("f1", segs, POOL)
    per = {(s["slot"], s["regola"]): s for s in sig}
    serv = per[("Speaker 2", "R2-41")]
    assert serv["forza"] == 0.0 and serv["attributo"]["servizio"] >= 3
    assert {"conto", "dolce", "prendete"} <= set(serv["attributo"]["tipi"])
    assert ("Speaker 1", "R2-41") not in per
    forma = per[("Speaker 3", "R2-42")]["attributo"]["forma"]
    assert forma == {"seg": 1, "parole": 1, "corti": 1, "panino": 1, "q": 0}
    assert per[("Speaker 1", "R2-42")]["attributo"]["forma"]["seg"] == 3
    assert all(set(s) == CAMPI for s in sig)


def test_le_righe_del_titolare_leggono_le_voci_finte():

    f = Path(__file__).resolve().parents[1] / "fixtures" / "privato" / "sb_plaud.json"
    voci = json.loads(f.read_text(encoding="utf-8"))
    assert voci["NOME_OWNER"].split()[0] == r2._NOME_TITOLARE
    assert voci["NOME_OWNER"].split()[0] == r2._NOME_TITOLARE_CERCATO
