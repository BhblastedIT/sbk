""

























































from __future__ import annotations

import copy
import importlib.util
import json
import sys
from collections import Counter
from datetime import datetime, timezone  # noqa: UP017
from pathlib import Path

import pytest

_XS = Path(__file__).resolve().parent.parent / "tools" / "cross-source"
if str(_XS.parent) not in sys.path:
    sys.path.insert(0, str(_XS.parent))


def _load(nome: str, file: str):
    spec = importlib.util.spec_from_file_location(nome, _XS / file)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


ks = _load("knowledge_schema", "knowledge_schema.py")
xke = _load("xs_l2_knowledge_extract", "xs-l2-knowledge-extract.py")



from sbk_config import DATA_ROOT  # noqa: E402

STORE = DATA_ROOT / "knowledge/entities"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casi_veri  # noqa: E402


_CASO = casi_veri.leggi("test_merge_tripla_T40") or {}
PROFILO_VERO = STORE / "person" / f"{_CASO.get('eid', 'person_assente')}.json"


EID = "person_0000a001"
VALORE = "Persona Due"


SORGENTE = "l3/nlp/relationship-facts.parquet"




SEI_RUN = [
    ("00000000-0000-4000-8000-000000000001", "2009-05-21T15:39:00+00:00"),
    ("00000000-0000-4000-8000-000000000002", "2009-04-11T16:24:00+00:00"),
    ("00000000-0000-4000-8000-000000000003", "2009-06-21T16:05:00+00:00"),
    ("00000000-0000-4000-8000-000000000004", "2009-05-25T09:51:00+00:00"),
    ("00000000-0000-4000-8000-000000000005", "2009-06-28T03:08:00+00:00"),
    ("00000000-0000-4000-8000-000000000006", "2009-05-10T22:32:00+00:00"),
]



ANCORATO = ("00000000-0000-4000-8000-000000000007", "000000000000a001")

CITAZIONE = "Persona Uno mentioned meeting with Persona Due during a short call last month"
SPEAKER = "Persona Uno"


def _osservazione(record_id: str, extracted_at: str) -> ks.FactObservation:
    return ks.FactObservation(
        source_file=SORGENTE,
        record_id=record_id,
        source_type="tactiq",
        valid_from=None,
        extracted_at=extracted_at,
        confidence=0.6,
        speaker=SPEAKER,
        evidence_quote=CITAZIONE,
    )


def _fatto_post_collasso(record_id: str = "", eid: str = EID, valore: str = VALORE) -> ks.Fact:
    ""





    superstite, quando = SEI_RUN[0]
    f = ks.Fact(
        fact_id=superstite,
        entity_id=eid,
        entity_type="person",
        attribute="relationship.works_with",
        value=valore,
        confidence=0.6,
        valid_from=None,
        valid_to=None,
        created_at=quando,
        expired_at=None,
        source=ks.FactSource(
            source_type="tactiq",
            source_file=SORGENTE,
            record_id=record_id,
            extracted_at=quando,
            speaker=SPEAKER,
            evidence_quote=CITAZIONE,
        ),
    )
    f.observations = [_osservazione(record_id, ea) for _fid, ea in SEI_RUN]
    return f


def _fatto_in_arrivo(
    record_id: str = "", quando: str | None = None, eid: str = EID, valore: str = VALORE
) -> ks.Fact:
    ""

    quando = quando or datetime.now(timezone.utc).isoformat()  # noqa: UP017
    return ks.Fact(
        fact_id="uuid-del-run-nuovo",
        entity_id=eid,
        entity_type="person",
        attribute="relationship.works_with",
        value=valore,
        confidence=0.6,
        valid_from=None,
        valid_to=None,
        created_at=quando,
        expired_at=None,
        source=ks.FactSource(
            source_type="tactiq",
            source_file=SORGENTE,
            record_id=record_id,
            extracted_at=quando,
            speaker=SPEAKER,
            evidence_quote=CITAZIONE,
        ),
    )









def _merge_di_HEAD(prev: ks.Fact, f: ks.Fact) -> list:
    obs = {(o.source_file, o.record_id): o for o in prev.observations}
    for o in f.observations:
        obs[(o.source_file, o.record_id)] = o
    if f.source and f.source.record_id:
        obs.setdefault(
            (f.source.source_file, f.source.record_id),
            ks.FactObservation(
                source_file=f.source.source_file,
                record_id=f.source.record_id,
                source_type=f.source.source_type,
                valid_from=f.valid_from,
                extracted_at=f.source.extracted_at,
                confidence=f.confidence,
            ),
        )
    return list(obs.values())


def _merge_di_oggi(prev: ks.Fact, f: ks.Fact) -> list:
    ""




    nuove = list(f.observations)
    if f.source and f.source.record_id:
        righe = {xke._chiave_riga(o) for o in prev.observations}
        righe |= {xke._chiave_riga(o) for o in nuove}
        if (f.source.source_file, f.source.record_id) not in righe:
            nuove.append(
                ks.FactObservation(
                    source_file=f.source.source_file,
                    record_id=f.source.record_id,
                    source_type=f.source.source_type,
                    valid_from=f.valid_from,
                    extracted_at=f.source.extracted_at,
                    confidence=f.confidence,
                )
            )
    return xke.fondi_osservazioni(prev.observations, nuove)


def _E(fatti) -> int:
    ""
    return sum(max(1, len(f.observations)) for f in fatti)





@pytest.mark.parametrize("record_id", ["", ANCORATO[1]])
def test_ESCA_la_coppia_ne_teneva_una_sola(record_id):
    ""





    prev = _fatto_post_collasso(record_id)
    assert len(prev.observations) == 6

    sopravvissute = _merge_di_HEAD(copy.deepcopy(prev), _fatto_in_arrivo(record_id))

    assert len(sopravvissute) == 1, "the bait no longer triggers: it is no longer the HEAD code"

    perse = {ea for _fid, ea in SEI_RUN} - {o.extracted_at for o in sopravvissute}
    assert len(perse) == 5


def test_ESCA_lo_schiacciamento_fa_calare_E():
    ""

    prev = _fatto_post_collasso()
    prima = _E([prev])
    dopo_head = copy.deepcopy(prev)
    dopo_head.observations = _merge_di_HEAD(copy.deepcopy(prev), _fatto_in_arrivo())
    assert prima == 6
    assert _E([dopo_head]) == 1
    assert _E([dopo_head]) < prima





@pytest.mark.parametrize("record_id", ["", ANCORATO[1]])
def test_la_tripla_conserva_tutte_le_osservazioni(record_id):
    prev = _fatto_post_collasso(record_id)
    fuse = _merge_di_oggi(copy.deepcopy(prev), _fatto_in_arrivo(record_id))

    assert len(fuse) == 6



    assert len({(o.source_file, o.record_id, o.extracted_at) for o in fuse}) == 6
    assert _E([prev]) == 6


def test_le_citazioni_degli_assorbiti_non_evaporano():
    ""

    prev = _fatto_post_collasso()
    fuse = _merge_di_oggi(copy.deepcopy(prev), _fatto_in_arrivo())
    assert sum(1 for o in fuse if o.evidence_quote == CITAZIONE) == 6
    assert sum(1 for o in fuse if o.speaker == SPEAKER) == 6

    schiacciate = _merge_di_HEAD(copy.deepcopy(prev), _fatto_in_arrivo())
    assert sum(1 for o in schiacciate if o.evidence_quote) == 1





@pytest.mark.parametrize("record_id", ["", ANCORATO[1]])
def test_la_rilettura_non_moltiplica_le_osservazioni(record_id):
    ""



    prev = _fatto_post_collasso(record_id)
    for _ in range(10):
        prev.observations = _merge_di_oggi(prev, _fatto_in_arrivo(record_id))
        assert len(prev.observations) == 6
    assert _E([prev]) == 6


def test_il_verso_sbagliato_gonfia_lo_store():
    ""






    def _merge_ingenuo(prev, f):
        obs = {xke._chiave_osservazione(o): o for o in prev.observations}
        obs[(f.source.source_file, f.source.record_id, f.source.extracted_at)] = _osservazione(
            f.source.record_id, f.source.extracted_at
        )
        return list(obs.values())

    ingenuo = _fatto_post_collasso()
    nostro = _fatto_post_collasso()
    for _ in range(10):
        arrivo = _fatto_in_arrivo()
        ingenuo.observations = _merge_ingenuo(ingenuo, arrivo)
        nostro.observations = _merge_di_oggi(nostro, arrivo)

    assert len(ingenuo.observations) == 16, "the naive one has to inflate: that is the point of the test"
    assert len(nostro.observations) == 6


def test_la_tripla_riletta_identica_non_crea_un_doppione():
    ""

    prev = _fatto_post_collasso()
    quando = SEI_RUN[2][1]
    fuse = _merge_di_oggi(prev, _fatto_in_arrivo(quando=quando))
    assert len(fuse) == 6
    assert sum(1 for o in fuse if o.extracted_at == quando) == 1





def test_extracted_at_sotto_record_vale_come_quello_top_level():
    ""


    prev = _fatto_post_collasso()
    for o in prev.observations:
        o.record = ks.FactRecord(extracted_at=o.extracted_at)
        o.extracted_at = None
    assert len({xke._chiave_osservazione(o) for o in prev.observations}) == 6
    fuse = _merge_di_oggi(prev, _fatto_in_arrivo())
    assert len(fuse) == 6

    assert len(_merge_di_HEAD(copy.deepcopy(prev), _fatto_in_arrivo())) == 1





def test_union_observations_non_spacca_le_riletture_dello_stesso_run():
    ""



    gruppo = [
        xke._make_fact(
            EID,
            "person",
            "relationship.works_with",
            VALORE,
            "tactiq",
            SORGENTE,
            record_id=ANCORATO[1],
            confidence=c,
        )
        for c in (0.5, 0.6, 0.7)
    ]
    assert len({f.source.extracted_at for f in gruppo}) >= 1
    obs = xke._union_observations(gruppo)
    assert len(obs) == 1
    assert obs[0].confidence_curve == [0.5, 0.6, 0.7]


def test_union_observations_conserva_quelle_gia_portate_dal_fatto():
    ""

    membro = _fatto_post_collasso(ANCORATO[1])
    fresco = xke._make_fact(
        EID,
        "person",
        "relationship.works_with",
        VALORE,
        "tactiq",
        SORGENTE,
        record_id=ANCORATO[1],
    )
    obs = xke._union_observations([membro, fresco])
    assert len(obs) == 6





@pytest.mark.dato_vero
@pytest.mark.skipif(not PROFILO_VERO.is_file(), reason="store vivo assente")
@pytest.mark.skipif(
    not casi_veri.presenti("test_merge_tripla_T40"),
    reason=f"casi veri assenti: manca {casi_veri.percorso('test_merge_tripla_T40')}",
)
def test_write_profiles_non_disfa_il_collasso(tmp_path, monkeypatch):
    ""




    caso = casi_veri.richiedi("test_merge_tripla_T40")
    eid, valore = caso["eid"], caso["valore"]
    ent = tmp_path / "entities"
    (ent / "person").mkdir(parents=True)
    monkeypatch.setattr(xke, "KNOWLEDGE_ENTITIES_DIR", ent)
    monkeypatch.setattr(xke, "KNOWLEDGE_FACTS_DIR", tmp_path / "facts")

    d = json.loads(PROFILO_VERO.read_text())
    tenuti = [
        f
        for f in d["facts"]
        if not (
            f["attribute"] == "relationship.works_with"
            and str(f["value"]).strip().lower() == valore.lower()
            and not (f.get("source") or {}).get("record_id")
        )
    ]
    assert len(d["facts"]) - len(tenuti) == 6, "the real case is no longer the reference one"
    superstite = ks.fact_to_dict(_fatto_post_collasso(eid=eid, valore=valore))
    d["facts"] = tenuti + [superstite]
    (ent / "person" / f"{eid}.json").write_text(json.dumps(d))

    prima = json.loads((ent / "person" / f"{eid}.json").read_text())
    quanti_prima = sum(
        len(f.get("observations") or [])
        for f in prima["facts"]
        if f["fact_id"] == superstite["fact_id"]
    )
    assert quanti_prima == 6

    xke.write_profiles([_fatto_in_arrivo(eid=eid, valore=valore)], dry_run=False)

    dopo = json.loads((ent / "person" / f"{eid}.json").read_text())
    sopravvissuto = [f for f in dopo["facts"] if f["fact_id"] == superstite["fact_id"]]
    assert len(sopravvissuto) == 1, "merge A.4 did not recognize the natural key"
    assert len(sopravvissuto[0].get("observations") or []) == 6, (
        "the write-path undid the collapse: it is the §10-bis defect"
    )





@pytest.mark.dato_vero
@pytest.mark.skipif(not STORE.is_dir(), reason="store vivo assente")
def test_controllo_positivo_store_vero():
    ""





    files = sorted(p for dd in sorted(STORE.iterdir()) if dd.is_dir() for p in dd.glob("*.json"))
    assert files, "empty store"
    passo = max(1, len(files) // 250)

    confrontati = 0
    diverse = 0
    cresciute = 0
    esposti_oggi = 0
    for i, path in enumerate(files):
        if i % passo:
            continue
        try:
            prof = ks.dict_to_profile(json.loads(path.read_text()))
        except Exception:  # noqa: BLE001
            continue
        for fatto in prof.facts:
            if not fatto.source:
                continue
            c = Counter((o.source_file, o.record_id) for o in fatto.observations)
            if any(v > 1 for v in c.values()):
                esposti_oggi += 1
            confrontati += 1
            arrivo = _fatto_in_arrivo(fatto.source.record_id)
            arrivo.attribute = fatto.attribute
            arrivo.value = fatto.value
            arrivo.source.source_file = fatto.source.source_file
            arrivo.source.source_type = fatto.source.source_type
            vecchio = _merge_di_HEAD(copy.deepcopy(fatto), copy.deepcopy(arrivo))
            nuovo = _merge_di_oggi(copy.deepcopy(fatto), copy.deepcopy(arrivo))
            if [ks.fact_observation_to_dict(o) for o in vecchio] != [
                ks.fact_observation_to_dict(o) for o in nuovo
            ]:
                diverse += 1
            if len(nuovo) > max(1, len(fatto.observations)):
                cresciute += 1

    assert confrontati > 1000, f"campione troppo magro: {confrontati}"
    assert esposti_oggi == 0, "the store is no longer at zero exposed: was the collapse applied?"
    assert diverse == 0, f"{diverse} fatti normali su {confrontati} cambiano comportamento"
    assert cresciute == 0, f"{cresciute} fatti normali guadagnano osservazioni"
