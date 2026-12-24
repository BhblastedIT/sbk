""






from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MOTORE = ROOT / "tools" / "secondbrain" / "sb_inspiration.py"


@pytest.fixture
def insp(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_INSPIRATION_RADICE", str(tmp_path))
    (tmp_path / "archivio" / "pagina").mkdir(parents=True)
    spec = importlib.util.spec_from_file_location(f"sb_inspiration_prova_{time.time_ns()}", MOTORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.cartella = tmp_path
    return m


def _voce(vid, **altro):
    v = {
        "id": vid,
        "tipo": "video",
        "piattaforma": "instagram",
        "url": f"https://www.instagram.com/reel/{vid}/",
        "titolo": f"Titolo {vid}",
        "autore": "@qualcuno",
        "cattura": {
            "quando": "2026-10-31T16:21:57",
            "testo_di_owner": "",
            "permalink": f"https://slack/p{vid}",
        },
        "copia": {},
        "disponibilita": {"stato": "online", "visto_online_ultima_volta": "2026-11-02T10:18"},
        "contenuto_visto": {"si": False, "cosa": [], "manca": ["il video", "il parlato"]},
        "comprensione": {"promette": "", "realizzato": "", "simili": []},
        "pareri": [],
        "destinazione": {"progetto": "Acme", "tipo": "feature", "obiettivo": "un obiettivo"},
        "stato": "da capire",
        "parte": "da capire",
        "domande_owner": [],
        "a_parte": {"si": False},
        "storia": [],
    }
    v.update(altro)
    return v


def _esporta(m, voci, domande=()):
    dati = {"formato": "inspiration-export", "versione": 1, "voci": voci, "domande": list(domande)}
    (m.cartella / "archivio" / "pagina" / "inspiration.json").write_text(
        json.dumps(dati), encoding="utf-8"
    )


def test_la_bacheca_legge_l_esportazione(insp):
    _esporta(
        insp,
        [
            _voce("A"),
            _voce(
                "B",
                stato="da decidere",
                parte="capiti",
                contenuto_visto={"si": True, "cosa": ["video intero"]},
            ),
            _voce("C", a_parte={"si": True, "motivo": "un file", "da": "regola"}, tipo="file"),
        ],
        domande=[{"testo": "Lo proviamo?", "voci": ["A"]}],
    )
    s = insp.stato()
    assert s["fonte"] == "esportazione"
    assert [v["id"] for v in s["voci"]] == ["A", "B"] and [v["id"] for v in s["a_parte"]] == ["C"]
    schede = {x["id"]: x["n"] for x in s["schede"]}
    assert schede == {
        "da_decidere": 1,
        "in_lavorazione": 1,
        "attivita": 0,
        "riferimenti": 0,
        "tutti": 2,
    }
    assert s["scheda_iniziale"] == "da_decidere", "si apre su «Da decidere» quando non è vuota"
    assert s["domande"] == [{"testo": "Lo proviamo?", "voci": ["A"]}]
    assert {t["id"] for t in s["tipi"]} == {"video"}, (
        "i tipi della lista a parte non entrano nei filtri"
    )


def test_senza_niente_da_decidere_si_apre_su_tutti(insp):
    _esporta(insp, [_voce("A")])
    assert insp.stato()["scheda_iniziale"] == "tutti"


def test_senza_esportazione_si_legge_l_archivio(insp):
    righe = [_voce("A"), _voce("B")]
    (insp.cartella / "archivio" / "archivio.jsonl").write_text(
        "\n".join(json.dumps(r) for r in righe) + "\n", encoding="utf-8"
    )
    s = insp.stato()
    assert s["fonte"] == "archivio" and len(s["voci"]) == 2


def test_i_non_visti_stanno_a_parte_col_loro_segno(insp):
    _esporta(
        insp,
        [
            _voce("V"),
            _voce("P", tipo="post"),
            _voce(
                "W", tipo="pagina", piattaforma="web", url="https://www.esempio.com/x", autore=""
            ),
            _voce("M", disponibilita={"stato": "vietato ai minori"}, titolo="", autore=""),
            _voce("S", contenuto_visto={"si": True, "cosa": ["immagini", "testo intero"]}),
            _voce(
                "K",
                parte="capiti",
                stato="capito",
                contenuto_visto={"si": True, "cosa": ["video intero"]},
            ),
        ],
    )
    per_id = {v["id"]: v for v in insp.stato()["voci"]}
    assert (
        per_id["V"]["badge"]["parola"] == "Video non visto" and per_id["V"]["parte"] == "non_visti"
    )
    assert per_id["P"]["badge"]["parola"] == "Post non visto"
    assert per_id["W"]["badge"]["parola"] == "Pagina non vista" and per_id["W"]["sotto"].startswith(
        "esempio.com"
    )
    assert per_id["M"]["badge"]["parola"] == "Vietato ai minori"
    assert per_id["M"]["titolo"] == "Video da Instagram", "senza titolo, il tipo e la piattaforma"
    assert per_id["S"]["badge"] is None and per_id["S"]["parte"] == "visti"
    assert per_id["K"]["parte"] == "capiti"
    assert (
        per_id["V"]["dettaglio"]["dalla_didascalia"] is True
        and per_id["K"]["dettaglio"]["dalla_didascalia"] is False
    )
    assert per_id["V"]["dettaglio"]["contenuto"] == "Video non visto. Mancano il video, il parlato."


def test_senza_titolo_parlano_le_parole_di_owner(insp):
    ""
    _esporta(
        insp,
        [
            _voce(
                "A",
                titolo="",
                cattura={"quando": "2026-11-02T02:51:00", "testo_di_owner": "Vediamo se riusciamo"},
            ),
            _voce("B", titolo=""),
        ],
    )
    per_id = {v["id"]: v for v in insp.stato()["voci"]}
    assert per_id["A"]["titolo"] == "«Vediamo se riusciamo»" and per_id["A"]["frase_owner"] == ""
    assert per_id["B"]["titolo"] == "Video da Instagram"


def test_le_frasi_senza_ora_e_senza_parole(insp):
    ""

    t = insp.TESTI
    assert "{ora}" in t["errore"] and "{ora}" not in t["errore_senza_ora"]
    assert "--" not in t["errore_senza_ora"] and t["errore_senza_ora"].endswith(
        "l'ultima copia salvata."
    )
    assert t["nessuna_parola"] == "Su questo non mi hai ancora detto niente."


def test_le_parole_di_owner_sono_solo_i_dettagli_e_portano_l_audio(insp):
    ""


    audio = insp.cartella / "a.m4a"
    audio.write_bytes(b"x")
    pareri = [
        {"quando": "2026-11-03T10:00:00", "testo": "Un dettaglio scritto", "attribuzione": "dal titolare: dettaglio nell'app"},
        {"quando": "2026-11-03T10:01:00", "audio": str(audio), "audio_stato": "trascritto", "durata_s": 6, "testo": "Un dettaglio a voce", "trascrizione": "Un dettaglio a voce"},
        {"quando": "2026-11-03T10:02:00", "testo": "Sui isnomea di Beta", "domanda": "d1"},
        {"quando": "2026-11-03T10:03:00", "audio": str(audio), "audio_stato": "da trascrivere", "domanda": "d2"},
        {"quando": "2026-11-03T10:04:00", "testo": "Lo voglio per Beta", "su": "perche"},
        {"quando": "2026-11-03T10:05:00", "audio": str(audio), "audio_stato": "da trascrivere", "su": "perche"},
        {"quando": "2026-11-03T10:06:00", "audio": str(audio), "audio_stato": "da trascrivere", "durata_s": 12},
    ]
    _esporta(
        insp,
        [
            _voce("A", pareri=pareri),
            _voce("B"),
            _voce("C", pareri=[{"quando": "2026-11-03T10:02:00", "testo": "Sì", "domanda": "d1"}]),
            _voce("D", domande=[{"id": "d1", "testo": "Chiusa dal sistema", "chiusa": True, "risposta": "chiusa da sola", "da_sistema": True}]),
            _voce("E", pareri=[{"quando": "2026-11-03T10:06:00", "audio": str(audio), "audio_stato": "da trascrivere"}]),
        ],
    )
    per_id = {v["id"]: v for v in insp.stato()["voci"]}
    parole = per_id["A"]["dettaglio"]["parole_owner"]
    assert [p["testo"] for p in parole] == ["Un dettaglio scritto", "Un dettaglio a voce"]
    assert parole[0]["audio"] == "" and parole[1]["audio"] == str(audio)
    assert parole[1]["quando"] == "il 3 novembre, dal tuo audio di 6 secondi" or parole[1][
        "quando"
    ].endswith("dal tuo audio di 6 secondi")
    assert [a["frase"] for a in per_id["A"]["dettaglio"]["audio_owner"]] == [
        "Il tuo audio di 12 secondi, da trascrivere."
    ]
    assert (
        per_id["A"]["nessuna_parola_vale"] is False
        and per_id["A"]["dettaglio"]["nessuna_parola_vale"] is False
    )
    assert (
        per_id["B"]["nessuna_parola_vale"] is True and per_id["B"]["dettaglio"]["parole_owner"] == []
    )
    assert per_id["C"]["nessuna_parola_vale"] is False, (
        "una risposta a una domanda è una sua parola, anche se sta sotto la domanda"
    )
    assert per_id["C"]["dettaglio"]["parole_owner"] == [] and per_id["C"]["frase_owner"] == ""
    assert per_id["D"]["nessuna_parola_vale"] is True, (
        "una domanda chiusa dal sistema non è una parola del titolare"
    )
    assert per_id["E"]["nessuna_parola_vale"] is False, (
        "un audio ancora da trascrivere è già una cosa detta"
    )


def test_i_pareri_a_voce(insp):
    ""

    audio = insp.cartella / "a.m4a"
    audio.write_bytes(b"x")
    pareri = [
        {
            "quando": "2026-11-02T09:00:00",
            "via": "audio nel thread",
            "audio": str(audio),
            "audio_stato": "trascritto",
            "durata_s": 24,
            "testo": "Fallo per Acme",
            "trascrizione": "Fallo per Acme",
            "permalink": "p1",
        },
        {
            "quando": "2026-11-02T09:05:00",
            "via": "audio col link",
            "audio": str(audio),
            "audio_stato": "trascritto",
            "durata_s": 65,
            "testo": "Guarda questo",
            "trascrizione": "E poi mettilo in roadmap",
            "permalink": "p2",
        },
        {
            "quando": "2026-11-02T09:10:00",
            "via": "audio dopo il link",
            "audio": str(audio),
            "audio_stato": "da trascrivere",
            "durata_s": 12,
            "testo": "",
            "permalink": "p3",
        },
        {
            "quando": "2026-11-02T09:11:00",
            "audio": str(insp.cartella / "manca.m4a"),
            "audio_stato": "senza parlato",
            "durata_s": 3,
            "permalink": "p4",
        },
        {
            "quando": "2026-11-02T09:12:00",
            "audio": str(audio),
            "audio_stato": "non riuscita",
            "permalink": "p5",
        },
    ]
    _esporta(insp, [_voce("A", pareri=pareri, disponibilita={"stato": "non raggiungibile"})])
    v = insp.stato()["voci"][0]
    parole = v["dettaglio"]["parole_owner"]
    assert [p["testo"] for p in parole] == [
        "Fallo per Acme",
        "Guarda questo",
        "E poi mettilo in roadmap",
    ]
    assert parole[0]["quando"].endswith("dal tuo audio di 24 secondi")
    assert "dal tuo audio" not in parole[1]["quando"], (
        "le parole scritte nel messaggio non vengono dall'audio"
    )
    assert parole[2]["quando"].endswith("dal tuo audio di un minuto e 5 secondi")
    assert [a["frase"] for a in v["dettaglio"]["audio_owner"]] == [
        "Il tuo audio di 12 secondi, da trascrivere.",
        "Il tuo audio di 3 secondi, senza parlato.",
        "Il tuo audio, la trascrizione non è riuscita.",
    ]
    assert v["dettaglio"]["audio_owner"][0]["permalink"] == "p3" and v["dettaglio"]["audio_owner"][0][
        "audio"
    ] == str(audio)
    assert v["dettaglio"]["audio_owner"][1]["audio"] is None, "il file che non c'è non si offre"
    assert v["dettaglio"]["online"] == "Non raggiungibile all'ultimo controllo."


def test_sulla_scheda_l_audio_non_ancora_trascritto(insp):
    ""

    audio = {
        "audio": "/x.m4a",
        "audio_stato": "da trascrivere",
        "durata_s": 12,
        "testo": "",
        "permalink": "p",
    }
    _esporta(
        insp,
        [
            _voce(
                "A",
                pareri=[
                    {"quando": "2026-11-02T09:00:00", "testo": "Prima scritto"},
                    {**audio, "quando": "2026-11-02T10:00:00"},
                ],
            ),
            _voce(
                "B",
                pareri=[
                    {**audio, "quando": "2026-11-02T09:00:00"},
                    {"quando": "2026-11-02T10:00:00", "testo": "Poi scritto"},
                ],
            ),
        ],
    )
    per_id = {v["id"]: v for v in insp.stato()["voci"]}
    assert per_id["A"]["frase_audio"] == "Il tuo audio di 12 secondi, da trascrivere"
    assert per_id["B"]["frase_audio"] == "" and per_id["B"]["frase_owner"] == "Poi scritto"


def test_copertina_e_video_solo_se_il_file_c_e(insp):
    copertina = insp.cartella / "c.jpg"
    copertina.write_bytes(b"x")
    _esporta(
        insp,
        [
            _voce(
                "A", copia={"copertina": str(copertina), "video": str(insp.cartella / "manca.mp4")}
            ),
            _voce("B", copia={"copertina": str(insp.cartella / "nessuna.jpg")}),
        ],
    )
    per_id = {v["id"]: v for v in insp.stato()["voci"]}
    assert per_id["A"]["copertina"] == str(copertina) and per_id["A"]["video"] is None
    assert per_id["B"]["copertina"] is None


def test_le_parole_di_owner_senza_doppioni(insp):
    _esporta(
        insp,
        [
            _voce(
                "A",
                cattura={
                    "quando": "2026-11-01T17:48:46",
                    "testo_di_owner": "Per example corp",
                    "permalink": "p",
                },
                pareri=[
                    {"quando": "2026-11-01T17:48:46", "testo": "Per example corp"},
                    {"quando": "2026-11-02T09:00:00", "testo": "Proviamolo in Acme"},
                ],
            )
        ],
    )
    v = insp.stato()["voci"][0]
    assert [p["testo"] for p in v["dettaglio"]["parole_owner"]] == [
        "Per example corp",
        "Proviamolo in Acme",
    ]
    assert v["frase_owner"] == "Proviamolo in Acme", "sulla scheda l'ultima cosa che ha detto"
    assert "proviamolo" in v["ricerca"].lower()


def test_la_bacheca_risponde_senza_il_motore(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SB_INSPIRATION_RADICE", str(tmp_path))
    for nome in ("sb_app", "xs_pipeline_run", "sb_inspiration"):
        monkeypatch.delitem(sys.modules, nome, raising=False)
    spec = importlib.util.spec_from_file_location(
        f"lanciatore_{time.time_ns()}", MOTORE.parent / "sb-motore.py"
    )
    lanciatore = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lanciatore)
    assert lanciatore._veloce(["sb-motore.py", "inspiration"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True and out["voci"] == []
    assert "xs_pipeline_run" not in sys.modules and "sb_app" not in sys.modules


def test_le_parole_della_bacheca_passano_la_guardia():
    spec = importlib.util.spec_from_file_location("sb_app", ROOT / "tools/secondbrain/sb-app.py")
    app = importlib.util.module_from_spec(spec)
    sys.modules["sb_app"] = app
    spec.loader.exec_module(app)
    parole = [(d, x) for d, x in app.parole_del_motore() if d.startswith("sb_inspiration")]
    assert len(parole) > 60
    assert app.problemi_parole_motore(parole) == []
