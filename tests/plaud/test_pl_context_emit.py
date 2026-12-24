""






from tools import dati_propri
from tools.plaud import pl_context_emit as pce
from tools.plaud.pl_context_emit import (
    _ETICHETTA_TITOLARE,
    _NOME_OWNER_BATTESIMO,
    _is_plausible_name,
    emit_all,
    extract_addressing,
    extract_owner_clues,
    extract_self_introduction,
    extract_third_person_mentions,
    group_by_speaker,
)
from tools.plaud.pl_types import EvidenceDirection, EvidenceSource



_NOME_INTERO = dati_propri.carica("sb_plaud", "NOME_OWNER", "")


def _seg(speaker_id, content):
    return {"original_speaker": speaker_id, "content": content}





def test_plausible_name_accepts_real_names():
    assert _is_plausible_name("Marco") is True
    assert _is_plausible_name("Nomeplaus") is True


def test_plausible_name_rejects_interjections_bug1():

    for bad in ("Sì", "Vabbè", "Boh", "Mah", "Cioè", "Esatto"):
        assert _is_plausible_name(bad) is False, f"{bad} still passes as a name"


def test_plausible_name_rejects_verb_forms_bug1():

    for bad in ("nato", "stato", "parlato", "detto", "visto"):
        assert _is_plausible_name(bad) is False, f"{bad} still passes as a name"


def test_plausible_name_rejects_garbage():
    assert _is_plausible_name("&r@m") is False
    assert _is_plausible_name("r") is False
    assert _is_plausible_name("") is False


def test_name_pool_is_strong_filter():

    pool = frozenset({"marco", "nomeplaus", "nomeuno"})
    assert _is_plausible_name("Marco", pool) is True
    assert _is_plausible_name("Renato", pool) is False
    assert _is_plausible_name("Sì", pool) is False





def test_addressing_attributes_to_next_different_speaker():

    segs = [
        _seg("Speaker 1", "Marco, come dicevi prima?"),
        _seg("Speaker 2", "Sì allora io penso che"),
    ]
    ev = extract_addressing(segs)
    marco = [e for e in ev if e.meta.get("addressed_name") == "marco"]
    assert marco, "Marco not extracted from the addressing"
    assert marco[0].meta["target_speaker_id"] == "Speaker 2"
    assert marco[0].source == EvidenceSource.TRANSCRIPT_CONTEXT
    assert "Marco" in marco[0].quote


def test_addressing_ignores_interjection_bug1():

    segs = [_seg("Speaker 1", "Sì, esatto."), _seg("Speaker 2", "ok")]
    ev = extract_addressing(segs)
    names = [e.meta.get("addressed_name") for e in ev]
    assert "sì" not in names and "esatto" not in names





def test_self_introduction_it():
    segs = [_seg("Speaker 1", "Ciao a tutti, sono Nomeplaus")]
    ev = extract_self_introduction(segs)
    assert any(e.meta.get("self_name") == "nomeplaus" for e in ev)
    assert ev[0].meta["speaker_id"] == "Speaker 1"


def test_self_introduction_multilingual():
    segs_en = [_seg("Speaker 1", "Hi, my name is Nomeplaus")]
    assert any(e.meta.get("self_name") == "nomeplaus" for e in extract_self_introduction(segs_en))
    segs_es = [_seg("Speaker 2", "Hola, me llamo Pedro")]
    assert any(e.meta.get("self_name") == "pedro" for e in extract_self_introduction(segs_es))


def test_self_introduction_ignores_verb_form_bug1():

    segs = [_seg("Speaker 1", "Io sono nato a Tampere")]
    ev = extract_self_introduction(segs)
    assert not any(e.meta.get("self_name") == "nato" for e in ev)





def test_owner_clues_identify_speaker():
    segs = [_seg("Speaker 1", f"Allora, sono {_NOME_INTERO} e vi dico una cosa")]
    ev = extract_owner_clues(segs)
    assert ev, f"no clue of {_NOME_INTERO} extracted"
    assert any(_ETICHETTA_TITOLARE in e.claim.lower() for e in ev)


def test_owner_addressed_is_not_owner():

    segs = [_seg("Speaker 1", f"Ciao {_NOME_INTERO.split()[0]}, come stai?")]
    ev = extract_owner_clues(segs)
    contradict = [e for e in ev if e.direction == EvidenceDirection.CONTRADICT]
    assert contradict, "the contradiction 'whoever addresses the owner is not the owner' is missing"





def test_emit_all_with_name_pool_filters_garbage():

    segs = [
        _seg("Speaker 1", "Sì, esatto, vabbè."),
        _seg("Speaker 2", "Marco, dicevi?"),
        _seg("Speaker 1", "certo"),
    ]
    pool = frozenset({"marco"})
    ev = emit_all(segs, pool)
    addressed = [
        e.meta.get("addressed_name") for e in ev if e.meta.get("signal", "").startswith("S1")
    ]
    assert "marco" in addressed
    assert "sì" not in addressed and "vabbè" not in addressed


def test_group_by_speaker_returns_dict():
    segs = [_seg("Speaker 1", "sono Nomeplaus"), _seg("Speaker 2", "ok")]
    grouped = group_by_speaker(emit_all(segs))
    assert isinstance(grouped, dict)
    assert "Speaker 1" in grouped


def test_third_person_mention_low_weight():
    segs = [_seg("Speaker 1", "Ho parlato con Nomeuno ieri")]
    ev = extract_third_person_mentions(segs)
    nomeuno = [e for e in ev if "nomeuno" in e.claim.lower()]
    assert nomeuno
    assert nomeuno[0].weight <= 0.5


def test_senza_dati_propri_nessun_testo_e_il_titolare(tmp_path, monkeypatch):

    import importlib.util
    from pathlib import Path

    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    p = Path(__file__).resolve().parents[2] / "tools" / "plaud" / "pl_context_emit.py"
    spec = importlib.util.spec_from_file_location("pl_context_emit_senza_dati", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    segs = [_seg("Speaker 1", "the owner, senti"), _seg("Speaker 2", "I'm the owner here")]
    assert m.extract_owner_clues(segs) == []


def _frasi_del_titolare(segs):
    ""
    return [e.meta["phrase"] for e in extract_owner_clues(segs) if "phrase" in e.meta]


def test_i_modi_di_dire_del_titolare_vengono_dai_dati_propri():


    finte = dati_propri.carica("pl_context_emit", "FRASI_DEL_TITOLARE", [])
    elenco = _elenco_delle_frasi(pce)
    assert finte and list(elenco[-len(finte) :]) == finte
    assert _frasi_del_titolare([_seg("Speaker 1", f"ok {finte[1]} ok")]) == [finte[1]]

    assert _frasi_del_titolare([_seg("Speaker 1", f"{finte[0]} {elenco[0]}")]) == [elenco[0]]


def _elenco_delle_frasi(modulo):
    ""
    (elenco,) = [getattr(modulo, k) for k in dir(modulo) if k.endswith("_IDENTITY_PHRASES")]
    return elenco


def test_senza_modi_di_dire_nei_dati_restano_le_frasi_generiche(tmp_path, monkeypatch):

    import importlib.util
    from pathlib import Path

    finte = dati_propri.carica("pl_context_emit", "FRASI_DEL_TITOLARE", [])
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    p = Path(__file__).resolve().parents[2] / "tools" / "plaud" / "pl_context_emit.py"
    spec = importlib.util.spec_from_file_location("pl_context_emit_senza_frasi", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    elenco = _elenco_delle_frasi(m)
    assert finte and not set(finte) & set(elenco)
    voce = [_seg("Speaker 1", f"ok {finte[1]} ok")]
    assert [e for e in m.extract_owner_clues(voce) if "phrase" in e.meta] == []
    generica = [_seg("Speaker 1", f"ok {elenco[0]} ok")]
    assert [e.meta["phrase"] for e in m.extract_owner_clues(generica)] == [elenco[0]]


def test_le_righe_del_titolare_leggono_le_voci_finte():

    import json
    from pathlib import Path

    f = Path(__file__).resolve().parents[1] / "fixtures" / "privato" / "sb_plaud.json"
    voci = json.loads(f.read_text(encoding="utf-8"))
    assert voci["OWNER"].split()[0] == _NOME_OWNER_BATTESIMO
    assert voci["OWNER"].split()[0] == _ETICHETTA_TITOLARE
