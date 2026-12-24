""









































from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
for _p in (RADICE / "tools", RADICE / "tools" / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import knowledge_schema as ks  # noqa: E402


def _carica(nome: str, percorso: Path):
    if nome in sys.modules:
        return sys.modules[nome]
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


XS = _carica("xs_l2_pseudo_test", RADICE / "tools" / "cross-source" / "xs-l2-knowledge-extract.py")
SPLIT = _carica("sb_split_pseudo_test", RADICE / "tools" / "util" / "sb-split-speaker.py")
PSEUDO = _carica("sb_pseudo_test", RADICE / "tools" / "util" / "sb-pseudo.py")

_sys_casi = str(Path(__file__).resolve().parent)
if _sys_casi not in sys.path:
    sys.path.insert(0, _sys_casi)
import casi_veri  # noqa: E402



_v = casi_veri.traduttore("test_pseudo_identita")
pytestmark = pytest.mark.skipif(
    not casi_veri.presenti("test_pseudo_identita"),
    reason=f"casi veri assenti: manca {casi_veri.percorso('test_pseudo_identita')}",
)


ETICHETTA = "Speaker 1"
REGISTRAZIONE = _v("CHIAVE_RIUNIONE")
ID_ESTRATTORE = _v("ID_ESTRATTORE")
ID_SPLIT = _v("ID_SPLIT")

ID_PERSONA_VERA = _v("ID_PERSONA_VERA")



FONTE_VUOTA = (set(), set(), [])


def _fatto(eid, attributo, valore, **extra):
    return {
        "fact_id": f"f-{attributo}-{eid}",
        "entity_id": eid,
        "entity_type": "person",
        "attribute": attributo,
        "value": valore,
        "confidence": 1.0,
        "valid_from": "2026-08-22",
        "valid_to": None,
        "expired_at": None,
        "created_at": "2026-08-22T00:00:00Z",
        "source": {
            "source_type": "test",
            "source_file": "x",
            "record_id": "",
            "extracted_at": "2026-08-22T00:00:00Z",
        },
        **extra,
    }


def _profilo(radice: Path, eid: str, nome: str, fatti: list[dict]):
    radice.mkdir(parents=True, exist_ok=True)
    (radice / f"{eid}.json").write_text(
        json.dumps(
            {
                "entity_id": eid,
                "entity_type": "person",
                "canonical_name": nome,
                "facts": fatti,
                "created_at": "2026-08-22T00:00:00Z",
                "updated_at": "2026-08-22T00:00:00Z",
                "version": 1,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )





def test_i_due_coni_riproducono_gli_id_veri_dello_store():
    ""
    eid, nome = XS._id_pseudo_identita(ETICHETTA, REGISTRAZIONE)
    assert eid == ID_ESTRATTORE, f"the extractor minting is no longer the store one: {eid}"
    assert nome == f"{ETICHETTA} @ {REGISTRAZIONE}"
    assert SPLIT._id(f"{REGISTRAZIONE}|{ETICHETTA}") == ID_SPLIT


def test_i_due_coni_non_si_incontrano_mai():
    ""






    assert XS._id_pseudo_identita(ETICHETTA, REGISTRAZIONE)[0] != SPLIT._id(
        f"{REGISTRAZIONE}|{ETICHETTA}"
    )


def test_il_marchio_esce_una_volta_sola_per_run():
    ""
    XS._PSEUDO_MARCATE.discard(ID_ESTRATTORE)
    primo = XS._marchio_pseudo(ID_ESTRATTORE, "x.parquet", "r1")
    assert primo is not None
    assert primo.attribute == ks.ATTR_CLASSE
    assert primo.value == ks.CLASSE_PSEUDO
    assert XS._marchio_pseudo(ID_ESTRATTORE, "x.parquet", "r2") is None





def test_il_classificatore_non_cancella_il_marchio():
    ""




    mp = pytest.MonkeyPatch()
    try:
        tmp = Path(tempfile.mkdtemp())
        mp.setattr(XS, "KNOWLEDGE_ENTITIES_DIR", tmp / "entities")
        mp.setattr(XS, "KNOWLEDGE_FACTS_DIR", tmp / "facts")
        mp.setattr(XS, "_RICLASSIFICATI", set())
        mp.setattr(XS, "_classe_entita", lambda *_a, **_k: ("NON-PERSONA", "etichetta"))
        XS._PSEUDO_MARCATE.discard(ID_ESTRATTORE)
        fatti = [
            XS._make_fact(
                ID_ESTRATTORE,
                "person",
                "identity.name",
                f"{ETICHETTA} @ {REGISTRAZIONE}",
                "deep",
                "deep-facts.parquet",
            ),
            XS._marchio_pseudo(ID_ESTRATTORE, "deep-facts.parquet", "r1"),
        ]
        stats = XS.write_profiles(fatti)
        scritto = json.loads(
            (tmp / "entities" / "person" / f"{ID_ESTRATTORE}.json").read_text(encoding="utf-8")
        )
    finally:
        mp.undo()

    classi = [f["value"] for f in scritto["facts"] if f["attribute"] == ks.ATTR_CLASSE]
    assert classi == [ks.CLASSE_PSEUDO], (
        f"il marchio e' stato cancellato dal classificatore: {classi}"
    )
    assert ks.e_pseudo_identita(scritto["facts"]) is True
    assert stats["pseudo_senza_marchio"] == 0
    assert stats["pseudo_coniate"] >= 1


def test_il_presidio_del_conio_conta_una_pseudo_senza_marchio():
    ""
    mp = pytest.MonkeyPatch()
    try:
        tmp = Path(tempfile.mkdtemp())
        mp.setattr(XS, "KNOWLEDGE_ENTITIES_DIR", tmp / "entities")
        mp.setattr(XS, "KNOWLEDGE_FACTS_DIR", tmp / "facts")
        mp.setattr(XS, "_RICLASSIFICATI", set())
        mp.setattr(XS, "_classe_entita", lambda *_a, **_k: None)
        XS._id_pseudo_identita(ETICHETTA, REGISTRAZIONE)
        fatti = [
            XS._make_fact(
                ID_ESTRATTORE,
                "person",
                "identity.name",
                f"{ETICHETTA} @ {REGISTRAZIONE}",
                "deep",
                "deep-facts.parquet",
            )
        ]
        stats = XS.write_profiles(fatti)
    finally:
        mp.undo()
    assert stats["pseudo_senza_marchio"] == 1





def test_una_persona_vera_non_e_una_pseudo_identita():
    ""
    fatti = [
        _fatto(ID_PERSONA_VERA, "identity.name", "Persona Vera Esempio"),
        _fatto(ID_PERSONA_VERA, "contact.email", "persona.vera@gruppo-alfa.example"),
        _fatto(ID_PERSONA_VERA, ks.ATTR_CLASSE, "PERSONA"),
    ]
    assert ks.e_pseudo_identita(fatti) is False
    assert ks.e_seconda_classe(fatti) is False


def test_la_fusione_regge_il_marchio_assorbito_non_conta():
    ""









    marchio_della_pseudo = _fatto(ID_ESTRATTORE, ks.ATTR_CLASSE, ks.CLASSE_PSEUDO)
    fatti_della_pseudo = [
        _fatto(ID_ESTRATTORE, "deep.business", "ha i prezzi di spedizione piu' bassi"),
        marchio_della_pseudo,
    ]
    assert ks.e_pseudo_identita(fatti_della_pseudo) is True

    canonico = [_fatto(ID_PERSONA_VERA, "identity.name", "Persona Vera Esempio")]
    for f in fatti_della_pseudo:
        canonico.append({**f, "entity_id": ID_PERSONA_VERA, "source_entity_id": f["entity_id"]})

    assert ks.e_pseudo_identita(canonico) is False, (
        "the real person left the census because it absorbed a placeholder: "
        "the count adds up and the merge is broken"
    )

    assert ks.CLASSE_PSEUDO in ks.classi_dichiarate(canonico)


def test_la_pseudo_esce_dal_censimento_e_la_persona_vera_resta():
    ""
    persone = _carica("sb_persone_pseudo_test", RADICE / "tools" / "util" / "sb-persone.py")
    tmp = Path(tempfile.mkdtemp()) / "person"
    _profilo(
        tmp,
        ID_ESTRATTORE,
        f"{ETICHETTA} @ {REGISTRAZIONE}",
        [
            _fatto(ID_ESTRATTORE, "identity.name", f"{ETICHETTA} @ {REGISTRAZIONE}"),
            _fatto(ID_ESTRATTORE, ks.ATTR_CLASSE, ks.CLASSE_PSEUDO),
        ],
    )
    _profilo(
        tmp,
        ID_PERSONA_VERA,
        "Persona Vera Esempio",
        [
            _fatto(ID_PERSONA_VERA, "identity.name", "Persona Vera Esempio"),
            _fatto(ID_PERSONA_VERA, "contact.email", "persona.vera@gruppo-alfa.example"),
        ],
    )
    m = persone.misura(radice=tmp)
    assert m["pseudo_identita"].valore == 1
    assert m["pseudo_identita"].su == 2, "la popolazione dichiarata deve essere quella INTERA"
    assert m["senza_prova"].su == 1, "the people denominator must leave out the placeholder"





def test_il_conio_non_copre_quello_che_lo_split_ha_diviso():
    ""










    tmp = Path(tempfile.mkdtemp()) / "person"
    _profilo(
        tmp,
        "person_11111111",
        "Speaker 2 company @ 2025-11-02 #0c0d",
        [_fatto("person_11111111", "identity.name", "Speaker 2 company @ 2025-11-02 #0c0d")],
    )
    _profilo(
        tmp,
        ID_PERSONA_VERA,
        "Persona Vera Esempio",
        [_fatto(ID_PERSONA_VERA, "contact.email", "persona.vera@gruppo-alfa.example")],
    )
    c, guai = PSEUDO.verifica(tmp, fonte=FONTE_VUOTA)
    assert c["scoperti_dal_conio"] == 1, "the discovered vocabulary was not counted"
    assert c["da_marcare"] == 0, "M7 does not mark what the minting does not recognize"
    assert any("the minting does not" in g for g in guai), f"no violation reported: {guai}"


def test_una_persona_vera_non_finisce_fra_gli_scoperti():
    ""
    tmp = Path(tempfile.mkdtemp()) / "person"
    _profilo(
        tmp,
        ID_PERSONA_VERA,
        "Persona Vera Esempio",
        [_fatto(ID_PERSONA_VERA, "contact.email", "persona.vera@gruppo-alfa.example")],
    )
    c, guai = PSEUDO.verifica(tmp, fonte=FONTE_VUOTA)
    assert c["scoperti_dal_conio"] == 0
    assert guai == [], f"the check shouts on a clean root: {guai}"


def test_anche_il_secondo_conio_stampa_il_marchio():
    ""






    mp = pytest.MonkeyPatch()
    try:
        tmp = Path(tempfile.mkdtemp()) / "person"
        mp.setattr(SPLIT, "PERSON", tmp)
        mp.setattr(SPLIT, "JOURNAL", tmp.parent / "journal.jsonl")

        mp.setattr(SPLIT, "_MAPPA", {"r1": REGISTRAZIONE, "r2": REGISTRAZIONE})
        chimera = _fatto("person_chimera", "deep.business", "prezzi di spedizione bassi")
        chimera["source"]["record_id"] = "r1"
        _profilo(tmp, "person_chimera", ETICHETTA, [chimera])

        esito = SPLIT.esegui(dry=False)
        assert esito["pseudo_create"] == 1
        assert esito["marchi_scritti"] == 1, "the second minting wrote a silent placeholder"

        nato = ID_SPLIT if (tmp / f"{ID_SPLIT}.json").exists() else None
        assert nato, (
            f"the expected pseudo-identity was not born: {sorted(p.name for p in tmp.glob('*.json'))}"
        )
        d = json.loads((tmp / f"{nato}.json").read_text(encoding="utf-8"))
        assert ks.e_pseudo_identita(d["facts"]) is True





        prima = set(tmp.glob("*.json"))
        esito2 = SPLIT.esegui(dry=False)
        assert set(tmp.glob("*.json")) == prima, "the split divided its own output"
        assert esito2["pseudo_create"] == 0
        assert esito2["marchi_scritti"] == 0
        assert esito2["gia_pseudo"] == 1
        d2 = json.loads((tmp / f"{nato}.json").read_text(encoding="utf-8"))
        marchi = [f for f in d2["facts"] if f.get("value") == ks.CLASSE_PSEUDO]
        assert len(marchi) == 1, f"il marchio si e' duplicato al secondo giro: {len(marchi)}"
    finally:
        mp.undo()


def test_il_marchio_della_migrazione_non_gonfia_la_provenienza():
    ""







    f = PSEUDO._fatto_marchio(ID_ESTRATTORE)
    assert f["source"]["record_id"] == "", (
        "il marchio della migrazione si conterebbe fra i fatti con puntatore"
    )
    assert f["attribute"] == ks.ATTR_CLASSE
    assert f["value"] == ks.CLASSE_PSEUDO





def test_esca_il_presidio_diventa_rosso_su_una_pseudo_senza_marchio():
    ""





    tmp = Path(tempfile.mkdtemp()) / "person"
    _profilo(
        tmp,
        ID_ESTRATTORE,
        f"{ETICHETTA} @ {REGISTRAZIONE}",
        [_fatto(ID_ESTRATTORE, "identity.name", f"{ETICHETTA} @ {REGISTRAZIONE}")],
    )
    _profilo(
        tmp,
        ID_PERSONA_VERA,
        "Persona Vera Esempio",
        [_fatto(ID_PERSONA_VERA, "identity.name", "Persona Vera Esempio")],
    )
    c, guai = PSEUDO.verifica(tmp, fonte=FONTE_VUOTA)
    assert c["da_marcare"] == 1, "il presidio non ha visto la pseudo-identita' senza marchio"
    assert any("senza marchio" in g for g in guai), f"no violation reported: {guai}"


def test_esca_il_controllo_positivo_il_presidio_torna_verde_dopo_la_marcatura():
    ""



    tmp = Path(tempfile.mkdtemp()) / "person"
    _profilo(
        tmp,
        ID_ESTRATTORE,
        f"{ETICHETTA} @ {REGISTRAZIONE}",
        [_fatto(ID_ESTRATTORE, "identity.name", f"{ETICHETTA} @ {REGISTRAZIONE}")],
    )
    _profilo(
        tmp,
        ID_PERSONA_VERA,
        "Persona Vera Esempio",
        [_fatto(ID_PERSONA_VERA, "identity.name", "Persona Vera Esempio")],
    )
    c, _ = PSEUDO.verifica(tmp, fonte=FONTE_VUOTA)
    esito = PSEUDO.marca(tmp, c["bersagli"], applica=True)
    assert esito["toccati"] == 1
    c2, guai2 = PSEUDO.verifica(tmp, fonte=FONTE_VUOTA)
    assert c2["da_marcare"] == 0
    assert c2["gia_marcate"] == 1
    assert guai2 == [], f"the check stays red after the cure: {guai2}"
