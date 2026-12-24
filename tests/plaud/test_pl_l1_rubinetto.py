""





from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_ENRICH = Path(__file__).resolve().parents[2] / "tools" / "plaud" / "pl-l1-enrich.py"


def _load_enrich():
    spec = importlib.util.spec_from_file_location("pl_l1_enrich", _ENRICH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pl_l1_enrich"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_label_plaud_terzo_scende_a_055_con_flag():
    mod = _load_enrich()
    segments = [
        {
            "speaker": "persona esempio01",
            "original_speaker": "Speaker 2",
            "content": "ciao a tutti",
        },
    ]
    smap = mod.pass1_plaud_labels(segments, {"category": "meeting"})
    entry = smap.get("Speaker 2")
    assert entry is not None, "the Plaud label must produce an entry"
    assert entry["confidence"] <= 0.55, f"confidence {entry['confidence']} > 0.55: the tap is open"
    assert entry.get("unverified") is True, "the unverified flag is missing"
    assert entry["source"] == "plaud_label"


def test_label_titolare_stesso_trattamento():
    mod = _load_enrich()
    segments = [
        {
            "speaker": "titolare.esempio",
            "original_speaker": "Speaker 1",
            "content": "allora, partiamo",
        },
    ]
    smap = mod.pass1_plaud_labels(segments, {"category": "meeting"})
    entry = smap.get("Speaker 1")
    assert entry is not None
    assert entry["confidence"] <= 0.55, "even 'titolare' from a Plaud label goes through the tap"
    assert entry.get("unverified") is True


def test_costante_rubinetto_sotto_soglia():
    mod = _load_enrich()
    assert mod.PLAUD_LABEL_CONF <= 0.55







def _etichetta_del_titolare(mod):
    ""
    return next(n for n in sorted(mod.OWNER_NAMES) if n.split()[0] == mod._NOME_OWNER_BATTESIMO)


def test_chi_chiama_il_titolare_per_nome_non_e_il_titolare():
    mod = _load_enrich()
    nome = mod._NOME_OWNER_BATTESIMO
    assert mod.detect_addressing(f"Ciao {nome.capitalize()}, come va?") is True

    assert mod.detect_addressing(f"io {nome} vi dico una cosa") is False
    assert mod.detect_addressing(f"sono {nome}") is False

    assert mod.detect_addressing(f"il {nome}ne di ieri") is False
    assert mod.detect_addressing("ciao marco, come va?") is False


def test_l_etichetta_del_titolare_si_scrive_e_si_rilegge_uguale():
    mod = _load_enrich()
    segs = [
        {
            "speaker": _etichetta_del_titolare(mod),
            "original_speaker": "Speaker 1",
            "content": "allora",
        },
        {"speaker": "Speaker 1", "original_speaker": "Speaker 1", "content": "come dicevo"},
        {"speaker": "Speaker 2", "original_speaker": "Speaker 2", "content": "va bene"},
    ]
    info = {"category": "meeting"}
    mappa = mod.pass1_plaud_labels(segs, info)
    mappa = mod.pass2_calendar(mappa, segs, info, None)
    mappa = mod.pass3_contextual(mappa, segs, info)
    assert mappa["Speaker 1"]["identity"] == mod._ETICHETTA_TITOLARE

    assert mappa["Speaker 2"]["identity"] == "other"
    fatti = mod.pass4_apply(segs, mappa, info)
    assert [s["attribution"] for s in fatti] == [
        mod._ETICHETTA_TITOLARE,
        mod._ETICHETTA_TITOLARE,
        "other",
    ]


def test_il_testo_del_titolare_si_conta_dall_etichetta(tmp_path, monkeypatch):
    mod = _load_enrich()
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path)
    monkeypatch.setattr(mod, "PROC_DIR", tmp_path)
    segs = [{"speaker": "Speaker 1", "original_speaker": "Speaker 1", "content": "una cosa sola"}]
    (tmp_path / "mono.json").write_text(json.dumps(segs), encoding="utf-8")
    info = {"filename": "mono.json", "category": "monologue", "duration_min": 1, "speakers": ["Speaker 1"],
            "speaker_transitions": 0}
    r = mod.process_file(info, {})

    suoi = [
        v
        for k, v in r["stats"].items()
        if k.endswith("_chars") and not k.startswith(("other", "uncertain"))
    ]
    assert suoi == [len("una cosa sola")]


def test_senza_dati_propri_nessun_testo_e_il_titolare(tmp_path, monkeypatch):

    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    mod = _load_enrich()
    assert mod.detect_addressing("the owner, senti") is False
    assert mod.detect_addressing("ciao, the owner") is False


def _dati_propri_finti(tmp_path, monkeypatch, **chiavi_emit):
    ""
    (tmp_path / "sb_plaud.json").write_text(json.dumps({"OWNER": "alex demo"}), encoding="utf-8")
    if chiavi_emit:
        (tmp_path / "pl_context_emit.json").write_text(json.dumps(chiavi_emit), encoding="utf-8")
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))


def test_i_vocativi_vengono_dai_dati_propri_come_in_pl_context_emit(tmp_path, monkeypatch):


    _dati_propri_finti(tmp_path, monkeypatch, VOCATIVI=["lex", "al"], PRESENTAZIONI=["lex"])
    mod = _load_enrich()
    assert mod.detect_addressing("ciao lex, senti") is True
    assert mod.detect_addressing("al, senti") is True
    assert mod.detect_addressing("Alex, come va?") is True

    assert mod.detect_addressing("mi chiamo lex") is False

    assert mod.detect_addressing("un lexicon") is False


def test_senza_vocativi_nei_dati_restano_il_nome_e_le_frasi_generiche(tmp_path, monkeypatch):

    _dati_propri_finti(tmp_path, monkeypatch)
    mod = _load_enrich()
    assert mod._VOCATIVI_TITOLARE == [] and mod._PRESENTAZIONI_TITOLARE == []
    assert mod.detect_addressing("ciao lex, senti") is False
    assert mod.detect_addressing("Alex, come va?") is True
    assert mod.detect_addressing("la tua azienda cresce") is True


def test_i_modi_di_dire_del_titolare_vengono_dai_dati_propri():


    mod = _load_enrich()
    finte = _modi_di_dire_finti()
    assert finte == mod._FRASI_DEL_TITOLARE
    assert mod.detect_owner_identity(f"{_NEUTRA} {finte[1]}")[0] == 0.5
    assert mod.detect_owner_identity(_NEUTRA)[0] == 0.0

    assert mod.detect_owner_identity(_FRASI_DEL_TITOLARE)[0] == 0.7 + 0.5


def test_senza_modi_di_dire_nei_dati_restano_le_frasi_generiche(tmp_path, monkeypatch):

    finte = _modi_di_dire_finti()
    _dati_propri_finti(tmp_path, monkeypatch)
    mod = _load_enrich()
    assert mod._FRASI_DEL_TITOLARE == []
    assert mod.detect_owner_identity(f"{_NEUTRA} {finte[1]}")[0] == 0.0
    assert mod.detect_owner_identity(_FRASI_DEL_TITOLARE)[0] == 0.7 + 0.5


def _modi_di_dire_finti():
    ""
    f = Path(__file__).resolve().parents[1] / "fixtures" / "privato" / "pl-l1-enrich.json"
    return json.loads(f.read_text(encoding="utf-8"))["FRASI_DEL_TITOLARE"]


def _monologo(mod, tmp_path, monkeypatch):
    ""
    raw = tmp_path / "raw"
    raw.mkdir()
    monkeypatch.setattr(mod, "RAW_DIR", raw)
    monkeypatch.setattr(mod, "PROC_DIR", raw)
    segs = [{"speaker": "Speaker 1", "original_speaker": "Speaker 1", "content": "una cosa sola"}]
    (raw / "mono.json").write_text(json.dumps(segs), encoding="utf-8")
    info = {"filename": "mono.json", "category": "monologue", "duration_min": 1, "speakers": ["Speaker 1"],
            "speaker_transitions": 0}
    return mod.process_file(info, {})


def _etichetta_scritta_e_riletta(mod, r):


    assert r["speaker_map"]["Speaker 1"]["identity"] == mod._ETICHETTA_TITOLARE
    assert [s["attribution"] for s in r["segments"]] == [mod._ETICHETTA_TITOLARE]
    suoi = {
        k.rsplit("_", 1)[1]: v
        for k, v in r["stats"].items()
        if k.endswith(("_segments", "_chars")) and not k.startswith(("other", "uncertain"))
    }
    assert suoi == {"segments": 1, "chars": len("una cosa sola")}


def test_monologo_l_etichetta_scritta_nella_mappa_e_riletta_come_sua(tmp_path, monkeypatch):
    mod = _load_enrich()
    _etichetta_scritta_e_riletta(mod, _monologo(mod, tmp_path, monkeypatch))


def test_monologo_senza_dati_propri_l_etichetta_e_la_parola_di_ruolo(tmp_path, monkeypatch):

    vuota = tmp_path / "privato"
    vuota.mkdir()
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(vuota))
    mod = _load_enrich()

    assert mod._ETICHETTA_TITOLARE == "owner"
    assert mod._NOME_OWNER_BATTESIMO != mod._ETICHETTA_TITOLARE
    _etichetta_scritta_e_riletta(mod, _monologo(mod, tmp_path, monkeypatch))







_FRASI_DEL_TITOLARE = "la nostra azienda cresce, gli ho detto di spingere"
_NEUTRA = "certo, capisco"


def _enrich_senza_dati(tmp_path, monkeypatch):
    ""
    vuota = tmp_path / "privato"
    vuota.mkdir()
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(vuota))
    monkeypatch.setitem(sys.modules, "pl_l1_enrich", sys.modules.get("pl_l1_enrich"))
    mod = _load_enrich()

    assert mod._ETICHETTA_TITOLARE == "owner"
    return mod


def _seg(voce, testo, plaud=None):
    return {"speaker": plaud or voce, "original_speaker": voce, "content": testo}


def _riunione(mod, cartella, monkeypatch, segs, cal=None, correzioni=None):
    ""
    cartella.mkdir()
    monkeypatch.setattr(mod, "RAW_DIR", cartella)
    monkeypatch.setattr(mod, "PROC_DIR", cartella)
    (cartella / "riunione.json").write_text(json.dumps(segs), encoding="utf-8")
    if correzioni:
        (cartella / "_speaker_overrides.json").write_text(
            json.dumps({"riunione.json": correzioni}), encoding="utf-8"
        )
    info = {
        "filename": "riunione.json",
        "category": "meeting",
        "duration_min": 3,
        "speakers": sorted({s["original_speaker"] for s in segs}),
        "speaker_transitions": len(segs) - 1,
    }
    calendario = {"matches": [dict(cal, plaud_filename="riunione.json")]} if cal else {}
    return mod.process_file(info, calendario)


def _titolare_scritto_e_riletto(mod, r):
    ""
    e = mod._ETICHETTA_TITOLARE
    mappa = r["speaker_map"]
    for s in r["segments"]:
        identita = mappa.get(s["speaker_original"], {}).get("identity")
        if identita == e:
            assert s["attribution"] == e, (
                f"segmento {s['index']}: la mappa dice il titolare, l'attribuzione no"
            )
        if s["attribution"] == e:
            assert identita in (e, None), (
                f"segmento {s['index']}: attribuito al titolare ma mappato {identita}"
            )
        assert s.get("resolved_name") != e, (
            f"segmento {s['index']}: il titolare come persona con un nome"
        )

    suoi = {
        k.rsplit("_", 1)[1]: v
        for k, v in r["stats"].items()
        if k.endswith(("_segments", "_chars")) and not k.startswith(("other", "uncertain"))
    }
    attribuiti = [s for s in r["segments"] if s["attribution"] == e]
    assert suoi == {
        "segments": len(attribuiti),
        "chars": sum(len(s["content"]) for s in attribuiti if s["confidence"] >= 0.6),
    }
    return [voce for voce, v in sorted(mappa.items()) if v["identity"] == e]


def test_senza_dati_propri_due_voci_il_titolare_dalle_sue_frasi_e_riletto_come_suo(
    tmp_path, monkeypatch
):
    mod = _enrich_senza_dati(tmp_path, monkeypatch)
    e = mod._ETICHETTA_TITOLARE

    segs = [
        _seg("Speaker 1", _FRASI_DEL_TITOLARE),
        _seg("Speaker 2", _NEUTRA),
        _seg("Speaker 1", _FRASI_DEL_TITOLARE),
    ]
    r = _riunione(mod, tmp_path / "prima", monkeypatch, segs)
    assert _titolare_scritto_e_riletto(mod, r) == ["Speaker 1"]
    altra = r["speaker_map"]["Speaker 2"]
    assert (altra["identity"], altra["source"]) == ("other", "complement_rule")
    assert [s["attribution"] for s in r["segments"]] == [e, "other", e]

    segs = [
        _seg("Speaker 1", _NEUTRA),
        _seg("Speaker 2", _FRASI_DEL_TITOLARE),
        _seg("Speaker 1", _NEUTRA),
    ]
    r = _riunione(mod, tmp_path / "seconda", monkeypatch, segs)
    assert _titolare_scritto_e_riletto(mod, r) == ["Speaker 2"]
    altra = r["speaker_map"]["Speaker 1"]
    assert (altra["identity"], altra["source"]) == ("other", "complement_rule")
    assert [s["attribution"] for s in r["segments"]] == ["other", e, "other"]


def test_senza_dati_propri_tre_voci_col_calendario_il_titolare_e_riletto_come_suo(
    tmp_path, monkeypatch
):
    mod = _enrich_senza_dati(tmp_path, monkeypatch)
    e = mod._ETICHETTA_TITOLARE

    cal = {
        "attendees": ["Persona Uno <uno@esempio.example>", "Persona Due <due@esempio.example>"],
        "match_confidence": "high",
    }
    segs = [
        _seg("Speaker 1", _FRASI_DEL_TITOLARE),
        _seg("Speaker 2", _NEUTRA),
        _seg("Speaker 3", _NEUTRA),
    ]
    r = _riunione(mod, tmp_path / "raw", monkeypatch, segs, cal=cal)
    assert _titolare_scritto_e_riletto(mod, r) == ["Speaker 1"]
    assert r["speaker_map"]["Speaker 1"]["source"] == "calendar_heuristic"
    assert [s["attribution"] for s in r["segments"]] == [e, "other", "other"]


def test_senza_dati_propri_tre_voci_il_titolare_scritto_e_uno_solo(tmp_path, monkeypatch):
    mod = _enrich_senza_dati(tmp_path, monkeypatch)

    segs = [
        _seg("Speaker 1", _FRASI_DEL_TITOLARE),
        _seg("Speaker 2", _NEUTRA),
        _seg("Speaker 3", _NEUTRA),
    ]
    r = _riunione(mod, tmp_path / "raw", monkeypatch, segs)
    assert _titolare_scritto_e_riletto(mod, r) == ["Speaker 1"]
    assert [s["attribution"] for s in r["segments"]] == [
        mod._ETICHETTA_TITOLARE,
        "uncertain",
        "uncertain",
    ]


def test_senza_dati_propri_la_correzione_a_mano_da_un_altro_nome_a_una_voce(tmp_path, monkeypatch):
    mod = _enrich_senza_dati(tmp_path, monkeypatch)
    e = mod._ETICHETTA_TITOLARE
    segs = [_seg("Speaker 1", _FRASI_DEL_TITOLARE), _seg("Speaker 2", _NEUTRA)]
    r = _riunione(mod, tmp_path / "raw", monkeypatch, segs, correzioni={"Speaker 2": "persona uno"})
    assert _titolare_scritto_e_riletto(mod, r) == ["Speaker 1"]
    altra = r["speaker_map"]["Speaker 2"]
    assert (altra["identity"], altra["source"]) == ("persona uno", "manual_override")
    assert [(s["attribution"], s.get("resolved_name")) for s in r["segments"]] == [
        (e, None),
        ("other", "persona uno"),
    ]


def test_senza_dati_propri_l_etichetta_di_ruolo_da_plaud_e_il_calendario(tmp_path, monkeypatch):
    mod = _enrich_senza_dati(tmp_path, monkeypatch)
    e = mod._ETICHETTA_TITOLARE


    cal = {"attendees": ["Persona Uno <uno@esempio.example>"], "match_confidence": "high"}
    segs = [_seg("Speaker 1", _NEUTRA, plaud=e), _seg("Speaker 2", _NEUTRA)]
    r = _riunione(mod, tmp_path / "raw", monkeypatch, segs, cal=cal)
    assert _titolare_scritto_e_riletto(mod, r) == ["Speaker 1"]
    altra = r["speaker_map"]["Speaker 2"]
    assert (altra["identity"], altra["source"]) == ("Persona Uno", "calendar_match")


def _voci_finte():
    ""
    f = Path(__file__).resolve().parents[1] / "fixtures" / "privato" / "sb_plaud.json"
    return json.loads(f.read_text(encoding="utf-8"))


def test_le_righe_del_titolare_leggono_le_voci_finte():
    mod = _load_enrich()
    voci = _voci_finte()
    assert voci["NOME_OWNER"].split()[0] == mod._NOME_TITOLARE
    assert voci["OWNER"].split()[0] == mod._NOME_OWNER_BATTESIMO
    assert voci["OWNER"].split()[0] == mod._ETICHETTA_TITOLARE
