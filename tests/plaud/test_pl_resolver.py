""






import json
import sys as _sys
from pathlib import Path

import pytest



from sbk_config import DATA_ROOT  # noqa: E402
from tools.plaud.pl_resolver import (
    PLAUD_LABEL_WEIGHT,
    _assign_lane,
    _direct_identity_logodds,
    _fuse_candidate_evidence,
    _is_serious_challenger,
    _should_disagree,
    resolve_speakers,
)
from tools.plaud.pl_types import (
    Candidate,
    Evidence,
    EvidenceDirection,
    EvidenceSource,
    Lane,
)

RAW_DIR = DATA_ROOT / "plaud" / "raw"

_sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import casi_veri  # noqa: E402


_V = casi_veri.traduttore("test_pl_resolver")

from tools import dati_propri  # noqa: E402



_NOME_INTERO = dati_propri.carica("sb_plaud", "NOME_OWNER", "")
_SENZA_CASI = pytest.mark.skipif(
    not casi_veri.presenti("test_pl_resolver"),
    reason=f"real cases missing: {casi_veri.percorso('test_pl_resolver')} is not there",
)


def _seg(speaker_id, content, speaker=None):
    return {
        "original_speaker": speaker_id,
        "speaker": speaker if speaker is not None else speaker_id,
        "content": content,
    }





def test_plaud_label_weight_is_declassed():

    assert PLAUD_LABEL_WEIGHT == 0.55





def test_fusion_is_additive_not_max():

    one = _fuse_candidate_evidence(
        "Marco",
        [Evidence(source=EvidenceSource.TRANSCRIPT_CONTEXT, claim="e' Marco", weight=0.8)],
    ).confidence
    two = _fuse_candidate_evidence(
        "Marco",
        [
            Evidence(source=EvidenceSource.TRANSCRIPT_CONTEXT, claim="e' Marco", weight=0.8),
            Evidence(source=EvidenceSource.KNOWLEDGE_BASE, claim="e' Marco", weight=0.8),
        ],
    ).confidence

    assert two > one


def test_contradiction_lowers_confidence():
    supported = _fuse_candidate_evidence(
        "Marco",
        [Evidence(source=EvidenceSource.TRANSCRIPT_CONTEXT, claim="e' Marco", weight=0.8)],
    ).confidence
    contradicted = _fuse_candidate_evidence(
        "Marco",
        [
            Evidence(source=EvidenceSource.TRANSCRIPT_CONTEXT, claim="e' Marco", weight=0.8),
            Evidence(
                source=EvidenceSource.PLAUD_LABEL,
                claim="NON e' Marco",
                weight=0.8,
                direction=EvidenceDirection.CONTRADICT,
            ),
        ],
    ).confidence
    assert contradicted < supported





def test_lane_never_auto_without_calibration():

    lane = _assign_lane(0.99, 0.0, _calibrated=False)
    assert lane != Lane.AUTO
    assert lane in (Lane.CONFIRM, Lane.CONTEXT)


def test_lane_low_confidence_is_context():
    assert _assign_lane(0.1, 0.5, _calibrated=False) == Lane.CONTEXT





def test_resolve_speakers_basic_shape():
    segs = [
        _seg("Speaker 1", f"Allora sono {_NOME_INTERO}, iniziamo"),
        _seg("Speaker 2", "Sì certo"),
        _seg("Speaker 1", "Marco, tu che dici?"),
        _seg("Speaker 2", "Guarda io penso di sì"),
    ]
    res = resolve_speakers(segs)
    assert isinstance(res, dict)
    assert "Speaker 1" in res
    sp1 = res["Speaker 1"]
    assert sp1.speaker_id == "Speaker 1"

    assert 0.0 <= sp1.posterior <= 1.0
    assert sp1.lane in (Lane.AUTO, Lane.CONFIRM, Lane.CONTEXT)

    assert all(r.lane != Lane.AUTO for r in res.values())


def test_wrong_match_flag_can_trigger():


    segs = [
        _seg("Speaker 1", f"Ciao a tutti, sono {_NOME_INTERO}, benvenuti", speaker="Marco"),
        _seg("Speaker 1", f"Dunque, io {_NOME_INTERO} vi dico che", speaker="Marco"),
        _seg("Speaker 2", f"ok {_NOME_INTERO.split()[0]}"),
    ]
    res = resolve_speakers(segs)
    assert "Speaker 1" in res


    sp1 = res["Speaker 1"]
    assert isinstance(sp1.plaud_disagree, bool)
    assert sp1.plaud_label == "Marco"





def _pick_real_transcript():
    if not RAW_DIR.exists():
        return None
    for p in sorted(RAW_DIR.glob("2026-*.json")):
        try:
            data = json.loads(p.read_text())
        except (json.JSONDecodeError, OSError):
            continue
        segs = data if isinstance(data, list) else data.get("segments") or data.get("data")
        if isinstance(segs, list) and len(segs) >= 20:

            if any(
                isinstance(s, dict) and (s.get("original_speaker") or s.get("speaker"))
                for s in segs
            ):
                return segs
    return None


@pytest.mark.dato_vero
def test_resolve_on_real_transcript():
    segs = _pick_real_transcript()
    if segs is None:
        pytest.skip("no suitable real transcript in ~/.sbk-data/plaud/raw/")
    res = resolve_speakers(segs)
    assert isinstance(res, dict)
    assert len(res) >= 1
    for r in res.values():
        assert 0.0 <= r.posterior <= 1.0
        assert 0.0 <= r.contradiction_score <= 1.0
        assert r.lane != Lane.AUTO
        assert isinstance(r.plaud_disagree, bool)





def _direct_ev(name, signal, weight=0.95):
    ""
    return Evidence(
        source=EvidenceSource.TRANSCRIPT_CONTEXT,
        claim=f"e' {name}",
        weight=weight,
        direction=EvidenceDirection.SUPPORT,
        meta={"signal": signal},
    )


def test_single_direct_evidence_is_not_serious_challenger():


    single = _fuse_candidate_evidence(
        "Cognometre", [_direct_ev("Cognometre", "S2_self_intro", 0.95)]
    )
    assert _direct_identity_logodds(single) == pytest.approx(0.95)
    assert _is_serious_challenger(single) is False


def test_two_direct_evidences_are_a_serious_challenger():
    corroborated = _fuse_candidate_evidence(
        "Paolo",
        [
            _direct_ev("Paolo", "S2_self_intro", 0.95),
            _direct_ev("Paolo", "S1_addressing", 0.80),
        ],
    )
    assert _direct_identity_logodds(corroborated) >= 1.20
    assert _is_serious_challenger(corroborated) is True


def test_third_person_and_role_do_not_count_as_direct():

    cand = _fuse_candidate_evidence(
        "Nomeuno",
        [
            Evidence(
                source=EvidenceSource.TRANSCRIPT_CONTEXT,
                claim="e' Nomeuno",
                weight=0.35,
                direction=EvidenceDirection.SUPPORT,
                meta={"signal": "S3_third_person"},
            ),
            Evidence(
                source=EvidenceSource.TRANSCRIPT_CONTEXT,
                claim="e' Nomeuno",
                weight=0.50,
                direction=EvidenceDirection.SUPPORT,
                meta={"signal": "S4_role"},
            ),
        ],
    )
    assert _direct_identity_logodds(cand) == 0.0
    assert _is_serious_challenger(cand) is False


def test_isolated_example_name_does_not_dominate_or_disagree():



    segs = [
        _seg(
            "Speaker 1",
            "Guarda, io Cognometre non sono, pero' il concetto e' quello",
            speaker="Alex Demo",
        ),
        _seg("Speaker 2", "si' esatto"),
        _seg("Speaker 1", "quindi restiamo su quel modello", speaker="Alex Demo"),
    ]
    res = resolve_speakers(segs)
    sp1 = res["Speaker 1"]

    assert sp1.plaud_disagree is False

    assert sp1.best is not None
    assert sp1.best.name != "cognometre"

    citato = next((c for c in sp1.candidates if c.name == "cognometre"), None)
    if citato is not None:
        assert citato.confidence < sp1.best.confidence


def test_disagree_requires_kb_corroboration():




    segs = [
        _seg("Speaker 1", "Allora mi chiamo Paolo", speaker="Marco"),
        _seg("Speaker 1", "sono Paolo e ve lo dico chiaramente", speaker="Marco"),
        _seg("Speaker 2", "ok Paolo"),
    ]
    res = resolve_speakers(segs)
    sp1 = res["Speaker 1"]
    assert sp1.plaud_label == "Marco"
    assert sp1.best is not None and sp1.best.name == "paolo"

    assert sp1.plaud_disagree is False


def _challenger(name, entity_id, confidence):
    ""

    evs = [
        Evidence(
            source=EvidenceSource.TRANSCRIPT_CONTEXT,
            claim=f"e' {name}",
            weight=0.95,
            meta={"signal": "S2_self_intro"},
        ),
        Evidence(
            source=EvidenceSource.TRANSCRIPT_CONTEXT,
            claim=f"e' {name}",
            weight=0.95,
            meta={"signal": "S2_self_intro"},
        ),
    ]
    return Candidate(name=name, entity_id=entity_id, confidence=confidence, evidence=evs)


def test_disagree_gate_requires_kb_entity():

    no_kb = _challenger("paolo", entity_id=None, confidence=0.9)
    assert _should_disagree(no_kb, "Marco", confirms_plaud=False, contradiction=0.2) is False


def test_disagree_gate_fires_with_kb_corroboration():

    with_kb = _challenger("paolo", entity_id="ent_paolo", confidence=0.9)
    assert _should_disagree(with_kb, "Marco", confirms_plaud=False, contradiction=0.2) is True


def test_disagree_gate_never_when_confirms_plaud():
    cand = _challenger("marco", entity_id="ent_marco", confidence=0.9)
    assert _should_disagree(cand, "Marco", confirms_plaud=True, contradiction=0.1) is False


def test_disagree_gate_needs_confidence_and_low_contradiction():
    cand = _challenger("paolo", entity_id="ent_paolo", confidence=0.9)
    low = _challenger("paolo", entity_id="ent_paolo", confidence=0.3)
    assert _should_disagree(low, "Marco", confirms_plaud=False, contradiction=0.2) is False
    assert _should_disagree(cand, "Marco", confirms_plaud=False, contradiction=0.9) is False


@pytest.mark.dato_vero
@_SENZA_CASI
def test_brainstorming_transcript_has_no_junk_disagree():


    fname = _V("registrazione-vera.json")
    path = RAW_DIR / fname
    if not path.exists():
        pytest.skip(f"demo transcript not present: {fname}")
    data = json.loads(path.read_text())
    segs = data if isinstance(data, list) else data.get("segments") or data.get("data")




    try:
        from tools.plaud.pl_name_index import load_or_build

        name_index = load_or_build()
    except Exception:  # pragma: no cover
        pytest.skip("KB name_index not available: the demo runs with name_index")

    res = resolve_speakers(segs, file_ctx={"filename": fname}, name_index=name_index)


    junk = {
        str(x).lower()
        for x in (casi_veri.leggi("test_pl_resolver") or {}).get("NOMI_ESEMPIO", [])
        if isinstance(x, str)
    }

    assert all(r.plaud_disagree is False for r in res.values())
    for r in res.values():
        best = r.best
        if best is None:
            continue

        if r.plaud_label:
            assert best.name not in junk

        if best.name in junk:
            assert best.confidence < 0.5


def test_il_claim_del_titolare_non_diventa_un_nome_da_cercare():


    from tools.plaud.pl_context_emit import extract_owner_clues
    from tools.plaud.pl_resolver import _extract_mentioned_names

    ev = extract_owner_clues([_seg("Speaker 1", f"Allora, sono {_NOME_INTERO} e vi dico una cosa")])
    assert ev, "il titolare finto che si presenta deve dare un claim"
    assert _extract_mentioned_names({"Speaker 1": ev}, {}) == set()


def test_senza_dati_propri_il_claim_del_titolare_resta_fuori_dai_nomi(tmp_path, monkeypatch):


    import importlib.util

    vuota = tmp_path / "privato"
    vuota.mkdir()
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(vuota))
    cartella = Path(__file__).resolve().parents[2] / "tools" / "plaud"

    def carica(nome, file):
        spec = importlib.util.spec_from_file_location(nome, cartella / file)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    emit = carica("pl_context_emit_senza_dati", "pl_context_emit.py")
    res = carica("pl_resolver_senza_dati", "pl_resolver.py")

    assert res._ETICHETTA_TITOLARE == "owner"
    ev = emit.extract_owner_clues([_seg("Speaker 1", "la nostra azienda cresce")])
    assert ev and all(e.claim == "e' owner" for e in ev)
    assert res._extract_mentioned_names({"Speaker 1": ev}, {}) == set()


def test_la_riga_del_titolare_legge_le_voci_finte():

    from tools.plaud import pl_resolver

    f = Path(__file__).resolve().parents[1] / "fixtures" / "privato" / "sb_plaud.json"
    voci = json.loads(f.read_text(encoding="utf-8"))
    assert voci["OWNER"].split()[0] == pl_resolver._ETICHETTA_TITOLARE
