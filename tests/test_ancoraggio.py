""



















from __future__ import annotations

import importlib.util
import json
import sys
import sys as _sys  # noqa: E402
from pathlib import Path
from pathlib import Path as _Path  # noqa: E402

import pytest

_sys.path.insert(0, str(_Path(__file__).resolve().parents[0]))
import casi_veri  # noqa: E402


_V = casi_veri.traduttore("test_ancoraggio")
_SENZA_CASI = pytest.mark.skipif(
    not casi_veri.presenti("test_ancoraggio"),
    reason=f"casi veri assenti: manca {casi_veri.percorso('test_ancoraggio')}",
)

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools" / "cross-source"))


CALL_VERA = _V("00000001-0000-4000-8000-0000000000b0")


@pytest.fixture(scope="module")
def an():
    perc = REPO / "tools" / "cross-source" / "ancoraggio.py"
    spec = importlib.util.spec_from_file_location("ancoraggio_test", perc)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ancoraggio_test"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def tr():
    perc = REPO / "tools" / "cross-source" / "trascrizioni.py"
    spec = importlib.util.spec_from_file_location("trascrizioni_anc", perc)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["trascrizioni_anc"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def testo_call(tr):
    import sbk_config as cfg

    perc = cfg.ATTIO_TRANSCRIPTS_DIR / f"{CALL_VERA}.json"
    if not perc.exists():  # pragma: no cover
        pytest.skip(f"trascrizione reale assente: {perc}")
    testo = tr.testo_leggibile(json.loads(perc.read_text()))
    if len(testo) < 5000:  # pragma: no cover
        pytest.skip("trascrizione reale troppo corta")
    return testo





@_SENZA_CASI
def test_caso_reale_una_frase_vera_si_ancora_alla_lettera(an, testo_call):
    ""

    turni = an.DocTurni(testo_call)
    assert len(turni) > 20, "the real call must have speaking turns"


    i = max(range(len(turni)), key=lambda k: len(turni.turni[k].testo))
    frase = turni.turni[i].testo[:120].rsplit(" ", 1)[0]
    assert len(frase.split()) >= 6, "a sentence is needed, not two words"

    a = turni.ancora(frase)
    assert a is not None, f"a sentence copied from the call does not anchor: {frase!r}"
    assert a.stato == an.ESATTO
    assert a.e_citazione
    assert a.speaker == turni.turni[i].speaker

    assert testo_call[a.char_start : a.char_end].lower().startswith(frase.split()[0].lower())
    assert frase.split()[-1].lower() in testo_call[a.char_start : a.char_end].lower()


@_SENZA_CASI
def test_caso_reale_documento_intero_stesso_verdetto(an, testo_call):
    ""

    turni = an.DocTurni(testo_call)
    doc = an.Documento(testo_call)
    i = max(range(len(turni)), key=lambda k: len(turni.turni[k].testo))
    frase = turni.turni[i].testo[:120].rsplit(" ", 1)[0]
    a_turno = turni.ancora(frase)
    a_doc = an.ancora(doc, frase)
    assert a_turno is not None and a_doc is not None
    assert a_turno.stato == a_doc.stato == an.ESATTO
    assert a_doc.turno is None and a_turno.turno is not None


@_SENZA_CASI
def test_caso_reale_una_traduzione_non_si_ancora(an, testo_call):
    ""

    turni = an.DocTurni(testo_call)


    finta = "The participants are discussing the operational management of the team"
    a = turni.ancora(finta)
    assert a is None or a.stato != an.ESATTO, (
        "a sentence never spoken cannot come out as quoted word for word"
    )







_BATTUTA_UNO = "Persona Titolare: dunque, il preventivo di Aziendauno lo ricontrolliamo con calma, pero' entro marzo"
_BATTUTA_DUE = (
    "Nomeuno: certo certo, pero' la scheda a Nomedue va mandata prima, se no si blocca tutto"
)
_BATTUTA_TRE = "Persona Titolare: eh no aspetta, i test li guardo proprio io, quando cambia qualcosa ci metto un attimo"
_BATTUTA_QUATTRO = (
    "Nomeuno: d'accordo, allora ci sentiamo la settimana prossima e chiudiamo la lista"
)
CONVERSAZIONE = "\n".join([_V(_BATTUTA_UNO), _BATTUTA_DUE, _V(_BATTUTA_TRE), _BATTUTA_QUATTRO])


def test_verbatim_si_ancora_e_gli_offset_riportano_al_testo(an):
    doc = an.Documento(CONVERSAZIONE)
    citazione = "il preventivo di Aziendauno lo ricontrolliamo con calma"
    a = an.ancora(doc, citazione)
    assert a is not None and a.stato == an.ESATTO
    assert CONVERSAZIONE[a.char_start : a.char_end] == citazione


def test_le_disfluenze_passano_dal_fuzzy_non_dall_esatto(an):
    ""

    doc = an.Documento(CONVERSAZIONE)
    disfluente = "i test li guardo io, quando cambia ci metto un attimo"
    a = an.ancora(doc, disfluente)
    assert a is not None
    assert a.stato == an.FUZZY
    assert not a.e_citazione, "fuzzy matching proves the passage, not the words"
    assert a.copertura >= an.SOGLIA_COPERTURA
    assert a.densita >= an.SOGLIA_DENSITA


def test_il_riassunto_sparso_viene_respinto_dalla_densita(an):
    ""

    doc = an.Documento(CONVERSAZIONE)
    sparso = "dunque preventivo scheda test settimana"
    a = an.ancora(doc, sparso)
    assert a is None, f"a scattered summary is not a quote: {a}"


def test_la_traduzione_viene_respinta_dalla_copertura(an):
    doc = an.Documento(CONVERSAZIONE)
    traduzione = "They agreed to send the form before checking the quote again"
    a = an.ancora(doc, traduzione)
    assert a is None


def test_le_soglie_sono_quelle_di_google(an):
    ""
    assert an.SOGLIA_COPERTURA == 0.75
    assert an.SOGLIA_DENSITA == 1 / 3





def test_lo_speaker_viene_dalla_sorgente_non_dal_modello(an):
    ""

    turni = an.DocTurni(CONVERSAZIONE)
    pezzo = "la scheda a Nomedue va mandata prima"
    a = turni.ancora(pezzo)
    assert a is not None
    assert a.speaker == "Nomeuno"
    assert a.turno == 1


def test_lo_span_non_attraversa_il_turno_di_un_altro(an):
    ""

    a_cavallo = "entro marzo certo certo pero' la scheda a Nomedue va mandata prima"
    doc = an.Documento(CONVERSAZIONE)
    a_doc = an.ancora(doc, a_cavallo)
    assert a_doc is not None, "on the whole document the span across turns anchors"
    assert "Nomeuno:" in CONVERSAZIONE[a_doc.char_start : a_doc.char_end]

    turni = an.DocTurni(CONVERSAZIONE)
    a_turno = turni.ancora(a_cavallo, finestra=1)
    assert (
        a_turno is None or "Nomeuno:" not in CONVERSAZIONE[a_turno.char_start : a_turno.char_end]
    ), "inside a one-turn window nobody can be skipped"


def test_gli_offset_dei_turni_sono_quelli_del_documento(an):
    turni = an.DocTurni(CONVERSAZIONE)
    for t in turni.turni:
        assert CONVERSAZIONE[t.inizio : t.inizio + len(t.testo)] == t.testo


def test_le_occorrenze_multiple_si_dichiarano(an):
    ""


    testo = "Nomeanca: va bene\nNomeancb: non torna\nNomeancc: va bene"
    doc = an.Documento(testo)
    a = an.ancora(doc, "va bene")
    assert a is not None and a.stato == an.ESATTO
    assert a.occorrenze == 2


def test_niente_citazione_niente_ancora(an):
    doc = an.Documento(CONVERSAZIONE)
    assert an.ancora(doc, "") is None
    assert an.ancora(an.Documento(""), "qualcosa") is None
    assert an.DocTurni("").ancora("qualcosa") is None
