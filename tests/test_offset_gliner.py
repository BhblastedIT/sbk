""































import sys
import types

from conftest import xs_extract









REAL_MEETING_ID = "00000000000000000000"
REAL_SOURCE = "esempio"
REAL_DATE = "2023-01-01"


_SURFACES = {
    "Azienda Alfa": "organization",
    "Paesefinto": "location",
    "Monte Esempio": "location",
}


def _transcript() -> dict:
    ""
    turni = [
        ("Owner", "Allora partiamo dal conto economico, apro il file adesso."),
        ("Persona Uno", "Perfetto, ti seguo sulla condivisione dello schermo."),
        ("Owner", "La riga dei ricavi la leggiamo dopo le rettifiche di periodo."),
        ("Persona Uno", "Va bene, prendo nota di questo passaggio."),
        ("Owner", "Ok"),
        ("Persona Uno", "Si"),
        ("Owner", "Il costo del personale lo teniamo separato dai consulenti."),
        ("Persona Uno", "Certo, e' la voce che avevamo discusso la settimana scorsa."),
        ("Owner", "mm"),
        ("Persona Uno", "Azienda Alfa entra in consolidato solo dal trimestre nuovo."),
        ("Owner", "Esatto, e la sede cittafinta resta a Paesefinto per tutto l'anno."),
        ("Persona Uno", "no"),
        ("Owner", "Su Monte Esempio invece la pratica e' ferma, non la contiamo."),
        ("Persona Uno", "Allora chiudo qui il giro e ti mando il file rivisto stasera."),
    ]
    return {
        "meeting_id": REAL_MEETING_ID,
        "title": "Conto economico — revisione trimestrale",
        "date": REAL_DATE,
        "source": REAL_SOURCE,
        "utterances": [
            {"content": c, "speaker": s, "start_time": 0, "end_time": 0} for s, c in turni
        ],
    }





class _FakeGLiNER:
    ""








    @classmethod
    def from_pretrained(cls, *_args, **_kwargs):
        return cls()

    def inference(self, texts, labels, batch_size=8, threshold=0.5, **_kw):
        out = []
        for txt in texts:
            preds = []
            for surface, label in _SURFACES.items():
                if label not in labels:
                    continue
                pos = txt.find(surface)
                while pos != -1:
                    preds.append(
                        {
                            "text": txt[pos : pos + len(surface)],
                            "label": label,
                            "score": 0.97,
                            "start": pos,
                            "end": pos + len(surface),
                        }
                    )
                    pos = txt.find(surface, pos + 1)
            out.append(preds)
        return out


def _install_fake_gliner(monkeypatch):
    modulo = types.ModuleType("gliner")
    modulo.GLiNER = _FakeGLiNER
    monkeypatch.setitem(sys.modules, "gliner", modulo)


def _isola_stato_su_disco(monkeypatch, tmp_path):
    ""
    monkeypatch.setattr(xs_extract, "NLP_DIR", tmp_path, raising=True)





def _righe_single_worker(monkeypatch, tmp_path):
    _install_fake_gliner(monkeypatch)
    _isola_stato_su_disco(monkeypatch, tmp_path)
    return xs_extract.run_ner([_transcript()], verbose=False, workers=1)


def _righe_parallelo(monkeypatch):
    _install_fake_gliner(monkeypatch)
    return xs_extract._ner_worker((0, [_transcript()], False))





def _verifica_invariante(righe, transcript):
    ""
    utterances = transcript["utterances"]
    for r in righe:
        idx = r["utterance_idx"]
        assert idx is not None, f"row without anchor: {r}"
        assert 0 <= idx < len(utterances), f"utterance_idx fuori range: {idx}"
        contenuto = utterances[idx]["content"]
        fetta = contenuto[r["char_start"] : r["char_end"]]
        assert fetta == r["entity_text"], (
            f"re-anchoring failed: utterance {idx} → {fetta!r} instead of {r['entity_text']!r}"
        )


def test_invariante_single_worker(monkeypatch, tmp_path):
    ""
    righe = _righe_single_worker(monkeypatch, tmp_path)

    assert len(righe) == 3, f"attese 3 menzioni, trovate {len(righe)}"
    assert {r["entity_text"] for r in righe} == set(_SURFACES)
    _verifica_invariante(righe, _transcript())


def test_invariante_percorso_parallelo(monkeypatch):
    ""




    righe = _righe_parallelo(monkeypatch)
    assert len(righe) == 3, f"attese 3 menzioni, trovate {len(righe)}"
    _verifica_invariante(righe, _transcript())


def test_i_due_siti_gemelli_producono_la_stessa_riga(monkeypatch, tmp_path):
    ""
    seriali = _righe_single_worker(monkeypatch, tmp_path)
    paralleli = _righe_parallelo(monkeypatch)
    chiave = lambda r: (r["entity_text"], r["utterance_idx"], r["char_start"])  # noqa: E731
    assert sorted(seriali, key=chiave) == sorted(paralleli, key=chiave)





def test_span_non_attraversa_il_turno(monkeypatch, tmp_path):
    ""
    transcript = _transcript()
    for r in _righe_single_worker(monkeypatch, tmp_path):
        fetta = transcript["utterances"][r["utterance_idx"]]["content"][
            r["char_start"] : r["char_end"]
        ]
        assert "\n" not in fetta, f"span across two turns: {fetta!r}"


def test_speaker_coincide_con_quello_dell_utterance_ancorata(monkeypatch, tmp_path):
    ""
    transcript = _transcript()
    for r in _righe_single_worker(monkeypatch, tmp_path):
        if not r["speaker"]:
            continue
        assert r["speaker"] == transcript["utterances"][r["utterance_idx"]]["speaker"]




_CHIAVI_STORICHE = (
    "entity_text",
    "entity_type",
    "meeting_id",
    "meeting_title",
    "speaker",
    "date",
    "source",
    "confidence",
)


def test_le_otto_chiavi_storiche_restano_identiche(monkeypatch, tmp_path):
    ""
    transcript = _transcript()
    righe = _righe_single_worker(monkeypatch, tmp_path)
    for r in righe:
        assert set(r) == set(_CHIAVI_STORICHE) | {"char_start", "char_end", "utterance_idx"}
        assert r["meeting_id"] == REAL_MEETING_ID
        assert r["meeting_title"] == transcript["title"]
        assert r["date"] == REAL_DATE
        assert r["source"] == REAL_SOURCE
        assert r["entity_type"] == _SURFACES[r["entity_text"]]
        assert r["confidence"] == 0.97


def test_offset_sono_interi_nel_parquet(monkeypatch, tmp_path):
    ""
    import pandas as pd

    righe = _righe_single_worker(monkeypatch, tmp_path)
    originale = xs_extract.ENTITIES_FILE
    xs_extract.ENTITIES_FILE = tmp_path / "entities.parquet"
    try:
        xs_extract.save_entities(righe)
        df = pd.read_parquet(xs_extract.ENTITIES_FILE)
    finally:
        xs_extract.ENTITIES_FILE = originale
    for col in ("char_start", "char_end", "utterance_idx"):
        assert col in df.columns, f"column {col} missing from the parquet"
        assert str(df[col].dtype) == "Int64", f"{col} is {df[col].dtype}, not Int64"
    assert df["char_start"].notna().all()





def test_esca_indice_ingenuo_e_rosso(monkeypatch, tmp_path):
    ""






    transcript = _transcript()
    righe = _righe_single_worker(monkeypatch, tmp_path)
    utterances = transcript["utterances"]


    tenute = [i for i, u in enumerate(utterances) if len((u.get("content") or "").strip()) >= 10]
    filtrato_per_originale = {orig: pos for pos, orig in enumerate(tenute)}



    assert any(r["utterance_idx"] > tenute[filtrato_per_originale[tenute[0]]] for r in righe)

    sbagliate = 0
    for r in righe:
        idx_ingenuo = filtrato_per_originale[r["utterance_idx"]]
        if idx_ingenuo == r["utterance_idx"]:
            continue
        fetta = utterances[idx_ingenuo]["content"][r["char_start"] : r["char_end"]]
        assert fetta != r["entity_text"], (
            "the naive index re-anchored the same way: the sample is not "
            "representative, the bait proves nothing"
        )
        sbagliate += 1

    assert sbagliate >= 2, (
        f"only {sbagliate} mentions tell the right formula from the "
        "naive one: the fixture does not reproduce the real pathology"
    )





def test_lead_dello_strip_e_riportato_sul_content_grezzo(monkeypatch, tmp_path):
    ""







    tr = _transcript()
    tr["utterances"][9]["content"] = "   " + tr["utterances"][9]["content"]
    _install_fake_gliner(monkeypatch)
    _isola_stato_su_disco(monkeypatch, tmp_path)
    righe = xs_extract.run_ner([tr], verbose=False, workers=1)
    assert len(righe) == 3, f"attese 3 menzioni, trovate {len(righe)}"
    _verifica_invariante(righe, tr)
    alfa = next(r for r in righe if r["entity_text"] == "Azienda Alfa")
    assert alfa["char_start"] == 3, f"lead not added: char_start={alfa['char_start']}"
