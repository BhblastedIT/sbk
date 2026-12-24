""










from __future__ import annotations

import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
import titolare as _titolare  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MOTORE = ROOT / "tools" / "secondbrain" / "sb_inspiration.py"


def _nomi_dell_edizione():
    ""

    spec = importlib.util.spec_from_file_location(
        "sb_nomi_edizione_prova_t1b", ROOT / "tools" / "secondbrain" / "sb_nomi_edizione.py"
    )
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


_EDIZIONE = _nomi_dell_edizione()
TER = _EDIZIONE.TER

TERMINALE_STORIA = _EDIZIONE.TERMINALE or "terminale"
OGGI = datetime.date.today().isoformat()
MESI = (
    "gennaio",
    "febbraio",
    "marzo",
    "aprile",
    "maggio",
    "giugno",
    "luglio",
    "agosto",
    "settembre",
    "ottobre",
    "novembre",
    "dicembre",
)


def _giorno_passato(n: int) -> datetime.date:
    ""

    d = datetime.date.today() - datetime.timedelta(days=2)
    while d.day != n:
        d -= datetime.timedelta(days=1)
    return d


def _detto(d: datetime.date) -> str:
    ""
    art = "l'" if d.day in (8, 11) else "il "
    testo = f"{art}{d.day}{'°' if d.day == 1 else ''} {MESI[d.month - 1]}"
    return testo if d.year == datetime.date.today().year else f"{testo} {d.year}"



COMMIT_DI_PRIMA = "11b073c5"


def _carica(percorso: Path, nome: str):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def insp(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_INSPIRATION_RADICE", str(tmp_path))

    monkeypatch.setitem(sys.modules, "sb_inspiration_azioni", None)
    (tmp_path / "archivio" / "pagina").mkdir(parents=True)
    (tmp_path / "archivio" / "contenuti").mkdir()
    m = _carica(MOTORE, f"sb_inspiration_b_{time.time_ns()}")
    m.cartella = tmp_path
    return m


def _ora(minuti_fa: int = 0) -> str:
    return (datetime.datetime.now() - datetime.timedelta(minutes=minuti_fa)).isoformat(
        timespec="seconds"
    )


def _voce(vid, fase="da capire", tocca="", tipo="video", piattaforma="instagram", **altro):
    v = {
        "id": vid,
        "tipo": tipo,
        "piattaforma": piattaforma,
        "url": f"https://www.instagram.com/reel/{vid}/",
        "titolo": "",
        "autore": "",
        "cattura": {"quando": f"{OGGI}T09:00:00", "testo_di_owner": f"Parole su {vid}"},
        "copia": {"cartella": f"/altrove/archivio/contenuti/{vid.replace(':', '-')}"},
        "disponibilita": {"stato": "online"},
        "contenuto_visto": {"si": False, "cosa": [], "manca": ["il video", "il parlato"]},
        "comprensione": {},
        "pareri": [],
        "destinazione": {},
        "stato": "da capire",
        "parte": "non_visti",
        "domande_owner": [],
        "a_parte": {"si": False},
        "storia": [],
        "fase": fase,
        "tocca": tocca,
        "domande": [],
        "attivita": {"agente": {}},
        "lavorazione": {"perche": {}, "sessione": {}, "piano": {}, "scheda": {}},
    }
    v.update(altro)
    return v


def _esporta(m, voci):
    (m.cartella / "archivio" / "pagina" / "inspiration.json").write_text(
        json.dumps({"formato": "inspiration-export", "versione": 1, "voci": voci, "domande": []}),
        encoding="utf-8",
    )


def _ritmo(m, **cfg):
    base = {"acceso": True, "intervallo_minuti": 10, "aspettano_te": [], "fermi": []}
    base.update(cfg)
    (m.cartella / "archivio" / "capisci-da-solo.json").write_text(json.dumps(base))


def _letto(m, quando=None, nuove=()):
    (m.cartella / "archivio" / "ultima-rilettura.json").write_text(
        json.dumps(
            {
                "quando": quando or _ora(5),
                "quando_esito": quando or _ora(5),
                "nuove": [{"id": i, "titolo": i} for i in nuove],
            }
        )
    )


def _scendi(m, vid, nome="video.mp4"):
    d = m.cartella / "archivio" / "contenuti" / vid.replace(":", "-")
    d.mkdir(exist_ok=True)
    (d / nome).write_bytes(b"x")
    return d


def _vedi(v, quando=None):
    v["contenuto_visto"] = {
        "si": True,
        "cosa": ["video intero"],
        "manca": [],
        "quando": quando or _ora(3),
    }
    return v


def _apri_comprensione(v, quando, voci=None):
    v["lavorazione"]["comprensione"] = {
        "aperta_quando": quando,
        "sottofondo": True,
        "titolo": "Capisco · 8 spunti",
        "voci": voci or [v["id"]],
        "tentativi": 1,
    }
    return v


def _per_id(b):
    return {v["id"]: v for v in b["voci"]}





def test_i_momenti_di_una_voce_hanno_sempre_un_segno_giusto(insp):
    ""

    _ritmo(insp, ultimo_tick=_ora(1))
    _letto(insp, nuove=["R"])
    v = _voce("R")
    visti = []

    def segno():
        _esporta(insp, [v])
        b = insp.stato()
        r = _per_id(b)["R"]
        visti.append(r["segno"]["tipo"])
        assert r["segno"]["tipo"] and r["segno"]["parola"] and r["segno"]["aiuto"], r["segno"]
        return r, b


    r, b = segno()
    assert r["segno"] == {
        "tipo": "scende",
        "parola": "Lo sto scaricando",
        "aiuto": insp.TESTI["segno_scende_aiuto"],
        "salute": "neutra",
    }
    assert r["contenuto_salute"] == "neutra" and b["testa"]["salute"] == "in_corso"

    L = r["lavorazione"]
    assert L["tocca_frase"] == L["stato_riquadro"] == insp.TESTI["riquadro_scende"]
    assert L["dopo_frase"] == ""

    _scendi(insp, "R")
    r, _ = segno()
    assert r["segno"]["tipo"] == "capisco" and r["segno"]["parola"] == "Scaricato, poi lo capisco"

    _vedi(v)
    _scendi(insp, "R", "calcolo.json")
    r, _ = segno()
    assert r["segno"]["tipo"] == "capisco" and r["segno"]["parola"] == "Scaricato, poi lo capisco"

    aperta = _ora(2)
    _apri_comprensione(v, aperta)
    r, _ = segno()
    assert r["segno"]["tipo"] == "capisco" and r["segno"]["parola"] == "Lo sto capendo"
    assert r["badge"]["parola"] == "Lo sto capendo", "l'app di prima vede il segno anche sui visti"

    os.utime(
        _scendi(insp, "R", "DOSSIER.md") / "DOSSIER.md",
        (time.time() + 5, time.time() + 5),
    )
    r, _ = segno()

    assert r["segno"]["tipo"] == "capisco" and r["segno"]["parola"] == "L'ho capito"
    assert "poi scrivo perché" in r["segno"]["aiuto"]

    v.update(fase="perche", tocca="pipeline", stato="da decidere", parte="capiti")
    r, _ = segno()
    L = r["lavorazione"]
    assert r["segno"]["tipo"] == "capisco" and r["segno"]["parola"] == "L'ho capito"

    assert L["tocca_frase"].startswith("L'ho capito ") and L["dopo_frase"] == ""
    assert "poi scrivo perché l'hai salvato" in L["tocca_frase"]
    assert r["segno"]["aiuto"] == L["tocca_frase"] == L["stato_riquadro"]
    assert "Ci lavoriamo" not in L["tocca_frase"] and "giro" not in L["tocca_frase"]
    assert L["azioni"]["ci_lavoriamo"] is False
    assert L["percorso"][0]["stato"] == "adesso"
    assert L["percorso"][0]["aiuto"] == L["tocca_frase"]

    v["lavorazione"]["comprensione"]["chiusa_quando"] = _ora(0)
    v["lavorazione"]["perche"] = {"testo": "L'hai salvato per Acme.", "esito": "funzione"}
    v["tocca"] = "te"
    v["domande"] = [{"id": "d1", "testo": "Quale?", "chiusa": False}]
    r, b = segno()


    assert r["segno"] == {
        "tipo": "da_confermare",
        "parola": "Lo sviluppiamo? · Nuovo",
        "aiuto": "Lo sviluppiamo · una domanda",
        "salute": "accento",
        "domanda": "Lo sviluppiamo?",
        "domanda_corta": "Lo sviluppiamo?",
        "accanto": "Nuovo",
    }
    assert r["lavorazione"]["azioni"]["ci_lavoriamo"] is True
    assert visti == [
        "scende",
        "capisco",
        "capisco",
        "capisco",
        "capisco",
        "capisco",
        "da_confermare",
    ]


def test_otto_reel_la_testa_conta_dai_file_k_su_n(insp):
    ""

    _ritmo(insp, ultimo_tick=_ora(1))
    _letto(insp)
    ids = [f"R{n}" for n in range(8)]
    voci = [_voce(i) for i in ids]
    for i in ids[:5]:
        _scendi(insp, i)
    _esporta(insp, voci)
    t = insp.stato()["testa"]

    assert t["frase"] == "8 reel nuovi, 5 già scaricati. Li capisco da solo"
    assert t["avanzamento"] == "5 su 8"
    assert t["salute"] == "in_corso" and t["pulsante"] == ""

    aperta = _ora(2)
    for v in voci:
        _scendi(insp, v["id"])
        _apri_comprensione(_vedi(v), aperta, ids)
    for i in ids[:3]:
        d = _scendi(insp, i, "DOSSIER.md")
        os.utime(d / "DOSSIER.md", (time.time() + 5, time.time() + 5))
    _esporta(insp, voci)
    b = insp.stato()
    assert b["testa"]["frase"] == "Sto capendo 8 reel, 3 già capiti. Poi tocca a te"
    assert b["testa"]["avanzamento"] == "3 su 8"
    assert {v["segno"]["tipo"] for v in b["voci"]} == {"capisco"}

    for v in voci[:3]:
        v.update(fase="perche", tocca="pipeline", stato="da decidere")
    _esporta(insp, voci)
    b = insp.stato()
    assert b["testa"]["avanzamento"] == "3 su 8"
    assert {v["segno"]["tipo"] for v in b["voci"]} == {"capisco"}
    assert all(
        _per_id(b)[i]["lavorazione"]["tocca_frase"].startswith("L'ho capito ") for i in ids[:3]
    )

    for i in ids[3:]:
        d = _scendi(insp, i, "DOSSIER.md")
        os.utime(d / "DOSSIER.md", (time.time() + 5, time.time() + 5))
    _esporta(insp, voci)
    t = insp.stato()["testa"]
    assert t["frase"] == "Ho capito 8 reel, adesso scrivo perché li hai salvati. Poi tocca a te"
    assert t["avanzamento"] == "8 su 8"





def test_la_testa_segue_le_quattro_regole_in_ordine(insp):
    ""

    letto = f"{OGGI}T08:00:00"
    _ritmo(insp, ultimo_tick=_ora(1), aspettano_te=["li:1"])
    _letto(insp, quando=letto)
    li = _voce("li:1", tipo="post", piattaforma="linkedin")
    reel = [_voce("R1"), _voce("R2")]

    _esporta(insp, [])
    t = insp.stato()["testa"]
    assert t["frase"] == "DM letto oggi alle 08:00" and t["salute"] == "ok" and t["pulsante"] == ""
    assert t["dettagli_parola"] == "Dettagli" and t["rileggi_parola"] == "Rileggi adesso il DM"
    assert t["pulsante_verbo"] == "capisci tutte"

    _esporta(insp, reel)
    t = insp.stato()["testa"]
    assert t["frase"] == "2 reel nuovi, li sto scaricando. Li capisco da solo"
    assert t["salute"] == "in_corso"
    assert t["pulsante"] == ""

    _esporta(insp, [li, *reel])
    t = insp.stato()["testa"]

    assert t["frase"] == "2 reel nuovi, li sto scaricando. 1 post LinkedIn aspetta il tuo sì"

    assert t["pulsante"] == "Leggi 1 post LinkedIn" and t["avanzamento"] == "0 su 2"
    assert [g["titolo"] for g in t["dettagli"]] == ["Dal tuo DM", "Adesso", "Aspettano il tuo sì"]
    _esporta(insp, [li])
    t = insp.stato()["testa"]
    assert t["frase"] == "1 post LinkedIn aspetta il tuo sì" and t["salute"] == "ok"


    (insp.cartella / "archivio" / "giro-tick.log").write_text(
        f"{OGGI}T08:00:00 giro: dm letto, niente di nuovo\n"
        f"{OGGI}T08:10:00 giro: dm non letto (Non sono riuscito a leggere il tuo DM su Slack)\n"
    )
    _esporta(insp, [li, *reel])
    t = insp.stato()["testa"]
    assert t["frase"] == "Non riesco a leggere il tuo DM, quello che vedi è di oggi alle 08:00"
    assert t["salute"] == "attenzione" and t["pulsante"] == "Rileggi adesso il DM"
    assert t["pulsante_verbo"] == "rileggi"
    gruppo_si = next(g for g in t["dettagli"] if g["titolo"] == "Aspettano il tuo sì")
    assert (
        gruppo_si["pulsante"] == "Leggi 1 post LinkedIn"
        and gruppo_si["pulsante_verbo"] == "capisci tutte"
    )

    (insp.cartella / "archivio" / "giro-tick.log").write_text(
        f"{OGGI}T08:10:00 giro: dm non letto (Sto già rileggendo il tuo DM. Aspetta che finisca)\n"
    )
    assert insp.stato()["testa"]["salute"] == "in_corso"





def test_il_si_di_owner_non_mostra_mai_aspetta_il_tuo_si(insp):
    ""




    si = [f"li:{n}" for n in range(4)]
    voci = [_voce(i, tipo="post", piattaforma="linkedin") for i in si]
    for v in voci:
        v["lavorazione"]["comprensione"] = {
            "aperta_quando": f"{OGGI}T07:00:00",
            "chiusa_quando": f"{OGGI}T07:10:00",
            "tentativi": 3,
            "esito": {"stato": "fermo", "motivo": "la sessione si è chiusa senza scrivere l'esito"},
        }
    nuovo = _voce("li:9", tipo="post", piattaforma="linkedin")
    col_si = _voce("li:5", tipo="post", piattaforma="linkedin")
    _esporta(insp, [*voci, nuovo, col_si])


    _ritmo(
        insp,
        fermi=si,
        aspettano_te=[*si, "li:9"],
        si_di_owner=[*si, "li:5"],
        ultimo_tick=_ora(1),
        chiave_nuova_di_a={"x": 1},
    )
    b = insp.stato()
    per_id = _per_id(b)
    for i in si:
        assert per_id[i]["segno"]["tipo"] == "fermo"
        assert per_id[i]["segno"]["parola"] == "Fermo per un mio errore"
        assert "Il tuo sì" not in per_id[i]["segno"]["aiuto"]
        assert "da solo" not in per_id[i]["segno"]["aiuto"], (
            "a interruttore spento non riparte da solo"
        )
        assert per_id[i]["badge"]["parola"] == "Fermo per un mio errore"
        assert per_id[i]["lavorazione"]["tocca_frase"] == insp.TESTI["riquadro_a_vuoto"]
    assert per_id["li:5"]["segno"]["parola"] == "Il tuo sì c'è"
    assert per_id["li:5"]["lavorazione"]["tocca_frase"] == insp.TESTI["riquadro_si"]
    assert per_id["li:9"]["segno"]["parola"] == "Aspetta il tuo sì"


    assert b["testa"]["pulsante"] == "Leggi 1 post LinkedIn" and b["da_capire_visti"] == 1
    assert b["testa"]["frase"] == "1 post LinkedIn aspetta il tuo sì"
    assert b["ritmo"]["pulsante"] == "Leggi 1 post LinkedIn"
    righe = b["ritmo"]["righe"]
    assert not any("non riesco a capirl" in r for r in righe), (
        "i fermi col sì non sono da riaprire a mano"
    )
    assert "Apro 1 post LinkedIn e il resto lo faccio da solo, il tuo sì ce l'ho" in righe
    assert "4 post LinkedIn fermi per un mio errore, li faccio ripartire io uno alla volta" in righe
    gruppi = {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}
    assert gruppi["Il tuo sì c'è"][0].startswith("1 post LinkedIn.")
    assert gruppi["Fermi per un mio errore"][0].startswith("4 post LinkedIn.")
    assert "Non riesco a capirli" not in gruppi


def test_il_vietato_ai_minori_sta_fuori_dal_conto_in_un_gruppo_suo(insp):
    ""

    v = _voce("Finto100000", disponibilita={"stato": "vietato ai minori"})
    v["titolo"] = "Questo lo devi studiare"
    li = _voce("li:1", tipo="post", piattaforma="linkedin")
    _esporta(insp, [v, li])
    _ritmo(insp, aspettano_te=["Finto100000", "li:1"], ultimo_tick=_ora(1))
    b = insp.stato()
    r = _per_id(b)["Finto100000"]
    assert r["segno"]["tipo"] == "fermo" and r["segno"]["parola"] == "Vietato ai minori"
    assert r["segno"]["salute"] == "attenzione" and r["contenuto_salute"] == "attenzione"
    assert r["badge"]["parola"] == "Vietato ai minori"
    assert b["testa"]["frase"] == "1 post LinkedIn aspetta il tuo sì"
    assert b["da_capire_visti"] == 1 and b["ritmo"]["pulsante"] == "Leggi 1 post LinkedIn"
    gruppi = {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}
    assert gruppi["Vietati ai minori"] == [
        "«Questo lo devi studiare». Instagram lo mostra solo a chi entra col suo account"
    ]
    assert "Finto100000" not in " ".join(gruppi["Aspettano il tuo sì"])
    assert (
        "1 reel vietato ai minori, Instagram lo mostra solo a chi entra col suo account"
        in b["ritmo"]["righe"]
    )


def test_fermo_dopo_tre_volte_ha_il_suo_segno_e_il_motivo_in_parole_semplici(insp):
    ""

    v = _vedi(_voce("R"))
    v["lavorazione"]["comprensione"] = {
        "aperta_quando": f"{OGGI}T07:00:00",
        "chiusa_quando": f"{OGGI}T07:10:00",
        "tentativi": 3,
        "esito": {"stato": "fermo", "motivo": "la sessione si è chiusa senza scrivere l'esito"},
    }
    _esporta(insp, [v])
    _ritmo(insp, fermi=["R"], aspettano_te=["R"], ultimo_tick=_ora(1))
    b = insp.stato()
    r = _per_id(b)["R"]
    assert r["segno"]["tipo"] == "fermo" and r["segno"]["parola"] == "Non riesco a capirlo"
    assert "si è interrotta prima di finire" in r["segno"]["aiuto"]
    assert "sessione" not in r["lavorazione"]["tocca_frase"]
    assert b["testa"]["pulsante"] == "" and b["da_capire_visti"] == 0
    gruppi = {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}

    assert gruppi["Non riesco a capirli"] == [
        "«Parole su R». La comprensione si è interrotta prima di finire"
    ]

    assert "Oggi alle 07:10, la comprensione si è interrotta prima di finire" in r["segno"]["aiuto"]
    assert (
        "«Parole su R» non riesco a capirlo da solo. Aprilo e premi Fallo adesso"
        in b["ritmo"]["righe"]
    )




VIETATE = re.compile(
    r"\b(giro|giri|tentativ[oi]|sottofondo|dossier|session[ei]|coda|tick|whisper)\b"
    r"|\b[\w-]+\.(?:md|jsonl?|py|log|m4a|mp4|txt|wav)\b|(?:[\w.~-]+/){2,}[\w.~-]+|\bd\d+\b",
    re.I,
)


CAMPI_ESCLUSI = {
    "titolo": "titolo dello spunto (dal contenuto) o parole del titolare fra virgolette",
    "sotto": "autore o sito e data",
    "frase_owner": "parole del titolare",
    "ricerca": "testo per la ricerca, mai a vista",
    "url": "indirizzo",
    "permalink": "indirizzo",
    "copertina": "percorso",
    "video": "percorso",
    "trascrizione": "percorso del file o parole del titolare",
    "audio": "percorso",
    "file": "percorso",
    "cartella": "percorso",
    "cartella_registro": "percorso",
    "scheda": "percorso",
    "ritorno": "percorso",
    "ritorno_parziale": "percorso",
    "correzione_audio_file": "percorso",
    "destinazione": "dal contenuto",
    "testo": "parole del titolare, testo delle domande o del perché scritti dalla sessione",
    "promette": "contenuto",
    "realizzato": "contenuto",
    "perche": "nelle cose simili è testo del contenuto",
    "cosa_originale": "la riga dell'archivio com'era, tenuta apposta accanto a quella tradotta",
    "dove_arrivare": "testo della sessione",
    "su_cosa_poggia": "testo della sessione",
    "su_cosa_poggia_frase": "testo della sessione",
    "correzione": "parole del titolare",
    "prima_dicevo": "testo della sessione",
    "risposta": "parole del titolare",
    "parole_sentite": "parole del titolare",
    "da": "chi ha fatto la domanda, etichetta interna mai a vista",
    "riga_motivo": "testo della sessione",
    "riga_nota": "regole di sb_inspiration_smista.py, fuori da questo file",
    "passi": "testo della sessione",
    "dati": "testo della sessione",
    "punto_di_arrivo": "testo della sessione",
    "cosa_non_fare": "testo della sessione",
    "perche_breve": "testo della sessione",
    "id": "identificativo",
    "ultimo_tick": "data",
    "quando": "data già detta in parole",
    "task": "indirizzo",
    "tocca": "codice per l'app (te, sessione, agente, pipeline), mai a vista",

    "chi": "codice per l'app, mai a vista",


    "chiave": "codice per l'app, mai a vista",
}

CAMMINI_ESCLUSI = {
    "lavorazione.sessione.titolo",
    "lavorazione.comprensione.titolo",
    "lavorazione.lavoro.titolo",
}


def _stringhe_con_parole_vietate(x, cammino="", out=None):
    out = [] if out is None else out
    if isinstance(x, dict):
        for k, val in x.items():


            if (
                isinstance(val, str)
                and k in CAMPI_ESCLUSI
                and not (k == "titolo" and cammino.endswith("dettagli[]"))
            ):
                continue
            _stringhe_con_parole_vietate(val, f"{cammino}.{k}" if cammino else k, out)
    elif isinstance(x, list):
        for val in x:
            _stringhe_con_parole_vietate(val, cammino + "[]", out)
    elif isinstance(x, str):
        nudo = re.sub(r"^(voci|a_parte)\[\]\.", "", cammino)

        if (
            nudo in CAMMINI_ESCLUSI
            or cammino.startswith("domande")
            or cammino.endswith(("simili[].nome", "progetti[].nome"))
        ):
            return out
        fuori = re.sub(r"«[^»]*»", "", x)
        m = VIETATE.search(fuori)
        if m:
            out.append((cammino, m.group(0), x))
    return out



STORIA_FORME = [
    f"buttato dentro (DM Slack, messaggio del {OGGI} 11:27)",
    f"parere {_titolare.T.it.di} (testo col link)",
    "registrata, il contenuto non è ancora stato capito",
    "contenuto visto, video intero, fotogrammi, parlato",
    "comprensione partita in sottofondo (Capisco · 8 spunti, da sola, tentativo 2)",
    "da «da capire» a «capito», dossier rifatto dal contenuto visto (video intero, fotogrammi, parlato)",
    "da «capito» a «da decidere», c'è un tuo parere",
    "comprensione presa dal dossier rifatto (archivio/contenuti/Dfinto50000/DOSSIER.md), «Contenuto visto il 2026-11-15, video intero di 17 s, whisper»",
    "perché proposto, un contenuto da fare, 1 cose che mi mancano",
    "smistamento proposto, da fare, non adesso",
    "comprensione fatto",
    "comprensione ferma, la sessione si è chiusa senza scrivere l'esito",
    "reimportato da giro-di-prima (dati v2)",
    "archivio v3, campi nuovi aggiunti (tipo, cattura), niente tolto",
    f"passaggio una tantum da «elaborato» a «da capire», il contenuto non è stato visto, quindi non è capito (regola {_titolare.T.it.di} del 01/11). La destinazione resta come proposta da rivedere col contenuto.",
    f"sessione di comprensione aperta in {TERMINALE_STORIA} (Capisco · 7 spunti)",
    f"audio {_titolare.T.it.di} senza parlato (lingua en, 13.7 s, voce 0.0 s)",
    f"la domanda d2 è chiusa con le parole {_titolare.T.it.di}",
    f"risposta {_titolare.T.it.di} a 3 domande insieme (d1, d2, d3) (a voce, da trascrivere)",
    "l'audio per «d1» torna a whisper con la catena di adesso, ho sentito prima «Anansız edin»; d1 aperta",
    "rilettura partita in sottofondo con la sua risposta delle 22:19 (Rileggo · I ventitré …)",
    "rilettura fatto, il perché è riscritto con le sue parole, 1 domande nuove",
    f"sessione dello spunto aperta in {TERMINALE_STORIA} («Spunto · Tbnomea …»), dal clic {_titolare.T.it.di} su «Ci lavoriamo»",
    f"la sessione dello spunto non è più aperta in {TERMINALE_STORIA}, vista alla lettura della bacheca",
    "comprensione fermo, fatti 4 su 7, il reel di Mittentefinto è fermo nella coda del giro (tick)",
    "una forma mai vista con la sessione di lavoro in sottofondo e archivio/lavorazione/x/ESITO.json",
    "domanda di registrare dal telefono chiusa da sola, la pagina ora dà il contenuto, «online» (pagina intera nel browser con l'accesso (ig-accedi.py (con accesso)))",
]


def _bacheca_ricca(insp):
    ""

    _letto(insp, nuove=["R1"])
    (insp.cartella / "archivio" / "giro-tick.log").write_text(
        f"{OGGI}T08:00:00 giro: dm non letto (Slack non ha risposto)\n"
    )
    voci = [
        _voce("R1"),
        _vedi(_voce("R2")),
        _apri_comprensione(_vedi(_voce("R3")), _ora(2)),
        _voce("li:1", tipo="post", piattaforma="linkedin"),
        _voce("li:2", tipo="post", piattaforma="linkedin"),
        _voce("V", disponibilita={"stato": "vietato ai minori"}),
        _voce("S", disponibilita={"stato": "sparito"}),
    ]
    c = _apri_comprensione(_vedi(_voce("C", fase="perche", tocca="pipeline")), _ora(2))
    fermo = _vedi(_voce("F"))
    fermo["lavorazione"]["comprensione"] = {
        "aperta_quando": f"{OGGI}T07:00:00",
        "chiusa_quando": f"{OGGI}T07:10:00",
        "tentativi": 3,
        "esito": {"stato": "fermo", "motivo": "la sessione si è chiusa senza scrivere l'esito"},
    }
    perche = {"testo": "L'hai salvato per Acme.", "esito": "funzione"}
    conf = {**perche, "confermato": True, "confermato_quando": f"{OGGI}T09:00:00"}
    capito = _vedi(_voce("P", fase="perche", tocca="te"))
    capito["lavorazione"]["perche"] = perche
    capito["domande"] = [{"id": "d1", "testo": "Quale?", "chiusa": False}]
    lav = _vedi(_voce("L", fase="lavorazione", tocca="sessione"))
    lav["lavorazione"].update(
        perche=conf, sessione={"aperta": True, "aperta_quando": f"{OGGI}T10:00:00"}
    )


    lav["lavorazione"]["smistamento"] = {
        "confermato": {"esito": "in lavorazione", "quando": f"{OGGI}T09:00:00"}
    }
    lav0 = _vedi(_voce("L0", fase="lavorazione", tocca="te"))
    lav0["lavorazione"]["perche"] = conf
    pronta = _vedi(_voce("PR", fase="pronta", tocca="te"))
    pronta["lavorazione"]["perche"] = conf
    avviata = _vedi(_voce("AV", fase="avviata", tocca="agente"))
    avviata["lavorazione"]["perche"] = conf
    avviata["attivita"] = {"agente": {"avviato_quando": f"{OGGI}T10:00:00"}}
    tenuta = _vedi(_voce("TE", fase="tenuta"))
    tenuta["lavorazione"]["perche"] = {**conf, "esito": "da tenere"}
    for v in (*voci, c, fermo, capito):
        v["storia"] = [{"quando": f"{OGGI}T09:00:00", "cosa": cosa} for cosa in STORIA_FORME]
    _esporta(insp, [*voci, c, fermo, capito, lav, lav0, pronta, avviata, tenuta])

    errore = "nessun abbonamento è libero adesso, la comprensione in sottofondo non parte"
    _ritmo(
        insp,
        aspettano_te=["li:1", "li:2", "V", "F"],
        fermi=["F"],
        si_di_owner=["li:2"],
        ultimo_tick=_ora(40),
        ultimo_controllo=_ora(5),
        prossimo_controllo=_ora(-5),
        ultimo_scarico=_ora(5),
        ultimo_errore=errore,
    )
    return insp.stato()


def test_nessuna_parola_del_meccanismo_nell_export_di_una_bacheca_ricca(insp):
    ""

    b = _bacheca_ricca(insp)
    trovate = _stringhe_con_parole_vietate(b)
    assert trovate == [], "\n".join(f"{c} «{w}» in {x[:120]}" for c, w, x in trovate)

    segni = {v["id"]: v["segno"]["tipo"] for v in b["voci"]}
    assert segni == {
        "R1": "scende",
        "R2": "capisco",
        "R3": "capisco",

        "li:1": "da_far_partire",
        "li:2": "scende",
        "V": "fermo",
        "S": "fermo",
        "C": "capisco",
        "F": "fermo",

        "P": "da_confermare",

        "L": "agente_aperto",
        "L0": "da_confermare",
        "PR": "da_avviare",
        "AV": "lavora",

        "TE": "uscito",
    }


    storia = _per_id(b)["R1"]["dettaglio"]["storia"]
    assert [s["cosa_originale"] for s in storia] == [
        x for x in STORIA_FORME if not x.startswith(("reimportato da ", "archivio v3, campi nuovi"))
    ]
    assert len(storia) == len(STORIA_FORME) - 2
    assert storia[0]["cosa"] == "Arrivato dal tuo DM, me l'hai mandato oggi alle 11:27"

    assert storia[8]["cosa"] == "Ti ho detto cosa ho capito, un contenuto, una domanda"


def test_la_storia_in_parole_semplici(insp):
    ""

    p = insp._storia_parole
    tre = _giorno_passato(3)
    assert p(f"buttato dentro (DM Slack, messaggio del {tre.isoformat()} 07:23)") == (
        f"Arrivato dal tuo DM, me l'hai mandato {_detto(tre)}"
    )

    assert p("da «capito» a «da decidere», c'è un tuo parere") == "Capito, adesso decidi tu"

    assert p("da «capito» a «da decidere», il dossier dice «da usare»") == (
        "Capito, adesso decidi tu. Per me è «da usare»"
    )
    assert p("comprensione presa dal dossier rifatto (archivio/contenuti/X/DOSSIER.md), «…»") == (
        "Ho capito il contenuto"
    )
    assert p("comprensione partita in sottofondo (Capisco · X, da sola, tentativo 3)") == (
        "Ho cominciato a capirlo da solo, per la terza volta"
    )

    assert p("perché proposto, altro, 1 cose che mi mancano") == (
        "Ti ho detto cosa ho capito, una domanda"
    )
    assert p("perché proposto, un flusso da creare, 2 cose che mi mancano") == (
        "Ti ho detto cosa ho capito, 2 domande"
    )
    assert p(f"audio {_titolare.T.it.di} trascritto (lingua it, 24.1 s, voce 17.92 s)") == (
        "Il tuo audio è trascritto, 24 secondi"
    )
    otto = _giorno_passato(8)
    assert (
        p(f"contenuto visto il {otto.isoformat()}, testo intero")
        == f"Contenuto visto {_detto(otto)}, testo intero"
    )

    t = p("la sessione di lavoro in sottofondo ha scritto archivio/lavorazione/x/ESITO.json")
    assert not VIETATE.search(t), t

    uno = _giorno_passato(1)
    assert p(f"buttato dentro (DM Slack, messaggio del {uno.isoformat()} 07:23)") == (
        f"Arrivato dal tuo DM, me l'hai mandato {_detto(uno)}"
    )
    assert "1°" in _detto(uno)

    assert p(f"la sessione si è chiusa in {TERMINALE_STORIA}") == (
        f"L'agente si è chiuso in {TERMINALE_STORIA}"
    )
    assert p("la sessione di lavoro è partita") == "Il lavoro è partito"
    assert p("una sessione nuova aperta") == "Un agente nuovo aperto"

    assert p(f"parere {_titolare.T.it.di} (fammi fare un giro su questo, mettilo in coda)") == (
        "Le tue parole, fammi fare un giro su questo, mettilo in coda"
    )
    assert (
        p(f"risposta {_titolare.T.it.di} alla domanda d1 (vai in coda)")
        == "Hai risposto a una domanda, vai in coda"
    )

    assert (
        p(f"sessione di comprensione aperta in {TERMINALE_STORIA} (Capisco · 7 spunti)")
        == f"Ho cominciato a capirlo {TER.it.dentro}"
    )
    assert p("comprensione ferma, la sessione si è chiusa senza scrivere l'esito") == (
        "La comprensione si è interrotta prima di finire"
    )
    assert p(
        f"{_titolare.T.it.Nome} ha tolto la risposta a d1, d2, la domanda torna aperta (l'audio resta sul Mac)"
    ) == ("Hai tolto la risposta a 2 domande, tornano aperte")
    assert p(f"{_titolare.T.it.Nome} ha tolto la risposta a d3, la domanda torna aperta") == (
        "Hai tolto la risposta a una domanda, torna aperta"
    )
    assert p(
        f"{_titolare.T.it.Nome} conferma le parole sentite nell'audio per «d1»: «la mia risposta»"
    ) == ("Hai confermato le parole del tuo audio, «la mia risposta»")
    assert (
        p(f"audio {_titolare.T.it.di} non riuscita (lingua it, 3.2 s, voce 0.0 s)")
        == "Il tuo audio non si è trascritto"
    )
    assert p("trascrizione dell'audio non riuscita (errore x), tentativo 2 su 3") == (
        "La trascrizione del tuo audio non è riuscita, ci ho provato 2 volte su 3"
    )
    assert p(
        f"avviata {_titolare.T.it.da}, sessione di lavoro in {TERMINALE_STORIA} («Lavoro · x»), da «pronta» ad «attività», task https://x"
    ) == (f"Hai premuto Avvia, il lavoro è partito {TER.it.dentro}")
    assert p(
        f"mandato da te nel DM ({tre.isoformat()} 07:23), la cattura della sessione passa fra le altre"
    ) == (f"Me l'hai mandato tu nel DM {_detto(tre)}")
    assert p(f"ritorno letto {_titolare.T.it.da}") == "Hai letto il ritorno"
    assert p(f"dettaglio {_titolare.T.it.di} nell'app") == "Hai aggiunto un dettaglio"
    assert p(f"smistamento rimesso {_titolare.T.it.da}, era da fare, non adesso") == (
        "Hai riaperto dove va, prima era da fare, non adesso"
    )
    assert p(
        f"perché corretto a voce {_titolare.T.it.da}, un flusso da creare, si conferma quando la trascrizione arriva"
    ) == ("Hai raddrizzato a voce cosa ho capito, vale quando il tuo audio è trascritto")





def test_le_frasi_sbagliate_di_v5_sono_corrette(insp):
    ""

    li = _voce("li:1", tipo="post", piattaforma="linkedin")
    li["contenuto_visto"] = {"si": False, "manca": ["il testo intero"]}
    reel = _voce("R")
    _esporta(insp, [li, reel])
    per_id = _per_id(insp.stato())
    assert per_id["li:1"]["dettaglio"]["contenuto"] == "Post non visto. Manca il testo intero."
    assert per_id["R"]["dettaglio"]["contenuto"] == "Video non visto. Mancano il video, il parlato."
    assert "video" not in insp.TESTI["dalla_didascalia"]
    assert all("in chat" not in f for f in insp.DOPO.values())

    assert insp.TESTI["capisci_pannello"] == f"Capiscilo {TER.it.dentro}"
    assert insp.TESTI["pulsante_a_te"] == "Leggi {cosa}"

    assert insp.DOPO["comprensione_ferma"] == "Ripremi Fallo adesso"
    assert "mezz'ora" not in insp.DOPO["comprensione_ferma_riprovo"]
    assert (
        "Ci lavoriamo" not in insp.TOCCA["pipeline"]
        and "Ci lavoriamo" not in insp.DOPO["perche_pipeline"]
    )
    assert insp.TESTI["rilettura_ferma_risposta"].endswith("La risposta resta qui")

    assert insp.FRASI["sparito"] == "Non c'è più"
    assert "avevamo" not in insp.FRASI["sparito_aiuto"]
    assert (
        insp.TESTI["segno_vietato_aiuto"] == "Instagram lo mostra solo a chi entra col suo account"
    )

    assert "Uno per volta" in insp.TESTI["aiuto_avvia"]
    assert "il perché è deciso" in insp.DOPO["perche_te"]

    for tabella in (insp.TESTI, insp.TOCCA, insp.DOPO, insp.PERCORSO):
        for k, f in tabella.items():
            assert "pannell" not in str(f), k


def test_un_audio_senza_parole_non_copre_le_sue_parole_sulla_scheda(insp):
    ""

    v = _voce("Finto200000", fase="perche", tocca="te")
    v["titolo"] = "Titolo finto"
    v["pareri"] = [
        {
            "quando": f"{OGGI}T08:00:51",
            "testo": "Voglio capire se questo funziona",
            "via": "testo col link",
        },
        {
            "quando": f"{OGGI}T09:46:10",
            "audio": "/x/annullati/tutte.m4a",
            "audio_stato": "senza parlato",
            "domanda": "tutte",
            "domande": ["d1"],
            "durata_s": 13.7,
        },
    ]
    v["cattura"]["testo_di_owner"] = "Voglio capire se questo funziona"
    da_trascrivere = _voce("A", fase="perche", tocca="te")
    da_trascrivere["titolo"] = "Altro"
    da_trascrivere["pareri"] = [
        {"quando": f"{OGGI}T08:00:00", "testo": "Prima scritto"},
        {
            "quando": f"{OGGI}T09:00:00",
            "audio": "/x.m4a",
            "audio_stato": "da trascrivere",
            "durata_s": 12,
        },
    ]
    _esporta(insp, [v, da_trascrivere])
    per_id = _per_id(insp.stato())
    assert per_id["Finto200000"]["frase_audio"] == ""
    assert per_id["Finto200000"]["frase_owner"] == "Voglio capire se questo funziona"

    assert per_id["A"]["frase_audio"] == "Il tuo audio di 12 secondi, da trascrivere"


def _cammini(x, p="", out=None):
    out = {} if out is None else out
    out.setdefault(p, set()).add(type(x).__name__)
    if isinstance(x, dict):
        for k, val in x.items():
            _cammini(val, f"{p}.{k}", out)
    elif isinstance(x, list):
        for val in x:
            _cammini(val, f"{p}[]", out)
    return out


def test_l_export_nuovo_ha_tutte_le_chiavi_di_quello_di_prima(insp, tmp_path):
    ""


    try:
        sorgente = subprocess.run(
            [
                "git",
                "-C",
                str(ROOT),
                "show",
                f"{COMMIT_DI_PRIMA}:tools/secondbrain/sb_inspiration.py",
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("il motore di prima non si legge da git")

    vecchio = tmp_path / "motore-di-prima" / "sb_inspiration.py"
    vecchio.parent.mkdir()
    vecchio.write_text(sorgente, encoding="utf-8")
    smista = ROOT / "tools" / "secondbrain" / "sb_inspiration_smista.py"
    (vecchio.parent / "sb_inspiration_smista.py").write_text(
        smista.read_text(encoding="utf-8"), encoding="utf-8"
    )
    nuovo = _bacheca_ricca(insp)
    prima = _carica(vecchio, f"sb_inspiration_prima_{time.time_ns()}").stato()
    a, b = _cammini(prima), _cammini(nuovo)
    persi = sorted(k for k in a if k not in b)
    assert persi == [], persi
    cambiati = sorted(k for k in a if not a[k] <= b[k])
    assert cambiati == [], [(k, a[k], b[k]) for k in cambiati]

    assert {
        ".testa",
        ".voci[].segno",
        ".voci[].contenuto_salute",
        ".voci[].lavorazione.stato_riquadro",
    } <= set(b)
    assert set(nuovo["testa"]) == {
        "frase",
        "salute",
        "avanzamento",
        "pulsante",
        "pulsante_verbo",
        "pulsante_aiuto",
        "dettagli",
        "dettagli_parola",
        "rileggi_parola",

        "righe",
    }
    for v in nuovo["voci"]:

        pezzi = {"domanda", "domanda_corta", "accanto"}
        assert {"tipo", "parola", "aiuto", "salute"} <= set(v["segno"]), v["segno"]
        assert set(v["segno"]) - {"tipo", "parola", "aiuto", "salute"} in (set(), pezzi), v["segno"]
        assert v["segno"]["tipo"] in (

            "agente_aperto",
            "",
            "scende",
            "capisco",
            "tocca_te",
            "lavora",
            "fermo",

            "da_confermare",
            "da_far_partire",
            "domanda",
            "da_avviare",
            "ritorno",
            "da_scegliere",
            "task_da_creare",

            "uscito",
        )
        assert v["segno"]["salute"] in ("neutra", "accento", "attenzione")
        assert v["contenuto_salute"] in ("ok", "neutra", "attenzione")
        assert "_interno" not in v





def test_g4_voce_capita_mentre_la_comprensione_del_gruppo_e_aperta(insp):
    ""



    _ritmo(insp, ultimo_tick=_ora(1))
    _letto(insp)
    aperta = _ora(3)
    ids = ["G1", "G2", "G3"]
    capita = _apri_comprensione(
        _vedi(_voce("G1", fase="perche", tocca="pipeline", stato="da decidere")), aperta, ids
    )
    altre = [_apri_comprensione(_vedi(_voce(i)), aperta, ids) for i in ids[1:]]
    _esporta(insp, [capita, *altre])
    b = insp.stato()
    g1 = _per_id(b)["G1"]
    assert g1["lavorazione"]["comprensione"]["aperta"] is False, "il campo di oggi resta com'era"
    assert g1["segno"]["tipo"] == "capisco" and g1["segno"]["parola"] == "L'ho capito"
    L = g1["lavorazione"]
    assert "Ci lavoriamo" not in L["tocca_frase"] and L["dopo_frase"] == ""
    assert L["azioni"]["ci_lavoriamo"] is False

    assert b["ritmo"]["in_corso"] == ["G2", "G3"]
    assert b["testa"]["avanzamento"] == "1 su 3"
    assert b["testa"]["frase"] == "Sto capendo 3 reel, 1 già capito. Poi tocca a te"

    capita["lavorazione"]["comprensione"]["chiusa_quando"] = _ora(0)
    capita["lavorazione"]["comprensione"]["esito"] = {"stato": "fatto"}
    capita["lavorazione"]["perche"] = {"testo": "L'hai salvato per Acme.", "esito": "funzione"}
    capita["tocca"] = "te"
    _esporta(insp, [capita])
    g1 = _per_id(insp.stato())["G1"]
    assert (
        g1["segno"]["tipo"] == "da_confermare"
        and g1["lavorazione"]["azioni"]["ci_lavoriamo"] is True
    )


    capita["lavorazione"]["perche"] = {}
    capita["tocca"] = "pipeline"
    _esporta(insp, [capita])
    b = insp.stato()
    g1 = _per_id(b)["G1"]
    assert g1["segno"] == {
        "tipo": "capisco",
        "parola": "L'ho capito",
        "aiuto": insp.TESTI["segno_manca_perche_aiuto"],
        "salute": "neutra",
    }
    for frase in (
        g1["segno"]["aiuto"],
        g1["lavorazione"]["tocca_frase"],
        g1["lavorazione"]["dopo_frase"],
    ):
        assert "Ci lavoriamo" not in frase, frase
    assert g1["lavorazione"]["tocca_frase"] == insp.TESTI["riquadro_perche_mancante"]
    gruppi = {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}
    assert "Non riesco a capirli" not in gruppi

    _ritmo(insp, acceso=False)
    g1 = _per_id(insp.stato())["G1"]
    assert g1["lavorazione"]["tocca_frase"] == insp.TESTI["riquadro_perche_mancante_spento"]
    assert "Fallo adesso" in g1["segno"]["aiuto"]


def test_le_chiavi_nuove_di_a_fermi_a_vuoto_e_senza_accesso(insp):
    ""




    quattro = [f"li:{n}" for n in range(4)]
    voci = [_voce(i, tipo="post", piattaforma="linkedin") for i in quattro]
    for v in voci:
        v["lavorazione"]["comprensione"] = {
            "aperta_quando": f"{OGGI}T07:00:00",
            "chiusa_quando": f"{OGGI}T07:10:00",
            "tentativi": 3,
            "esito": {
                "stato": "fermo",
                "motivo": "non è partita per un guasto nostro sul Mac, il contenuto non c'entra",
            },
        }
    vietato = _voce("Finto100000", disponibilita={"stato": "vietato ai minori"})
    rimosso = _voce("RM")
    nuovo = _voce("li:9", tipo="post", piattaforma="linkedin")
    _esporta(insp, [*voci, vietato, rimosso, nuovo])
    _ritmo(
        insp,
        fermi=quattro,
        aspettano_te=[*quattro, "li:9"],
        si_di_owner=quattro,
        fermi_a_vuoto=quattro,
        senza_accesso=["Finto100000", "RM"],
        in_fila_col_si=[],
        riparti_fermi_a_vuoto=False,
        ultimo_motivo="4 fermi a vuoto con riparti_fermi_a_vuoto spento",
        ultimo_tick=_ora(1),
    )
    b = insp.stato()
    per_id = _per_id(b)
    for i in quattro:
        s = per_id[i]["segno"]
        assert s["tipo"] == "fermo" and s["parola"] == "Fermo per un mio errore"
        assert "Fallo adesso" not in s["aiuto"] and "tocca a te" not in s["aiuto"].lower()

        assert s["aiuto"] == insp.TESTI["segno_a_vuoto_aiuto"] and "da solo" not in s["aiuto"]
        assert per_id[i]["badge"]["parola"] == "Fermo per un mio errore"
        assert per_id[i]["lavorazione"]["tocca_frase"] == insp.TESTI["riquadro_a_vuoto"]
        assert per_id[i]["lavorazione"]["dopo_frase"] == ""
    assert per_id["Finto100000"]["segno"]["parola"] == "Vietato ai minori"
    assert (
        per_id["RM"]["segno"]["tipo"] == "fermo"
        and per_id["RM"]["segno"]["parola"] == "Non c'è più"
    )

    assert (
        b["testa"]["pulsante"] == "Leggi 1 post LinkedIn"
        and b["ritmo"]["pulsante"] == "Leggi 1 post LinkedIn"
    )
    assert b["da_capire_visti"] == 1 and b["testa"]["frase"] == "1 post LinkedIn aspetta il tuo sì"
    righe = b["ritmo"]["righe"]
    assert not any("non riesco a capirl" in r or "il tuo sì ce l'ho" in r for r in righe), righe
    assert "4 post LinkedIn fermi per un mio errore, li faccio ripartire io uno alla volta" in righe
    gruppi = {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}
    assert gruppi["Fermi per un mio errore"][0] == (
        "4 post LinkedIn. Il contenuto non c'entra. Li faccio ripartire io uno alla volta, da te non serve niente"
    )
    assert "Il tuo sì c'è" not in gruppi and "Vietati ai minori" in gruppi

    assert not any("riparti_fermi_a_vuoto" in r for g in gruppi.values() for r in g)
    assert not _stringhe_con_parole_vietate(b)

    _ritmo(
        insp,
        fermi=quattro,
        si_di_owner=quattro,
        fermi_a_vuoto=quattro,
        riparti_fermi_a_vuoto="uno",
        aspettano_te=["li:9"],
        ultimo_tick=_ora(1),
    )
    b = insp.stato()
    s = _per_id(b)["li:0"]["segno"]
    assert s["aiuto"] == insp.TESTI["segno_a_vuoto_aiuto_acceso"] and "uno alla volta" in s["aiuto"]
    assert (
        "4 post LinkedIn fermi per un mio errore, ripartono da soli, uno alla volta"
        in b["ritmo"]["righe"]
    )

    _ritmo(insp, acceso=False, fermi_a_vuoto=quattro, senza_accesso=["Finto100000", "RM"])
    assert insp.stato()["da_capire_visti"] == 1


def test_le_righe_della_storia_scritte_dal_motore_di_a(insp):
    ""
    p = insp._storia_parole
    assert p("comprensione partita in sottofondo (Capisco · X, premuto Fallo adesso)") == (
        "Hai premuto Fallo adesso, ho cominciato a capirlo"
    )

    assert (
        p(
            "comprensione ferma, non è partita per un guasto nostro sul Mac, il contenuto non c'entra"
        )
        == "La comprensione non è partita per un guasto nostro sul Mac, il contenuto non c'entra"
    )
    assert p("comprensione fermo, si è interrotta prima di finire") == (
        "La comprensione si è interrotta prima di finire"
    )
    assert p("comprensione fermo, La comprensione si è interrotta prima di finire") == (
        "La comprensione si è interrotta prima di finire"
    )
    assert p("rilettura fermo, la rilettura si è interrotta prima di finire") == (
        "La rilettura si è interrotta prima di finire"
    )
    assert p(
        f"la sessione di comprensione non è più aperta in {TERMINALE_STORIA}, vista alla lettura della bacheca"
    ) == (f"L'agente {TER.it.dentro} non c'è più")
    assert p(f"la sessione di lavoro non è più aperta in {TERMINALE_STORIA}") == (
        f"L'agente {TER.it.dentro} non c'è più"
    )

    v = _vedi(_voce("R"))
    v["lavorazione"]["comprensione"] = {
        "aperta_quando": f"{OGGI}T07:00:00",
        "chiusa_quando": f"{OGGI}T07:10:00",
        "tentativi": 1,
        "esito": {
            "stato": "fermo",
            "motivo": "si è interrotta prima di finire",
            "quando": f"{OGGI}T07:10:00",
        },
    }

    assert insp._lavorazione(v)["tocca_frase"] == (
        "Oggi alle 07:10, la comprensione si è interrotta prima di finire"
    )
    v["lavorazione"]["comprensione"]["esito"]["motivo"] = (
        "Gli abbonamenti Claude erano tutti al limite fino alle 14:00"
    )
    assert insp._lavorazione(v)["tocca_frase"] == (
        "Oggi alle 07:10, gli abbonamenti Claude erano tutti al limite fino alle 14:00"
    )


def test_i_campi_chiesti_da_d(insp):
    ""

    con_titolo = _vedi(_voce("T"))
    con_titolo["titolo"] = "Un titolo dal contenuto"
    _esporta(insp, [_voce("R"), con_titolo])
    b = insp.stato()
    per_id = _per_id(b)
    assert per_id["R"]["titolo"] == "«Parole su R»" and per_id["R"]["titolo_sono_parole"] is True
    assert per_id["T"]["titolo_sono_parole"] is False
    assert per_id["R"]["contenuto_salute"] == "neutra" and per_id["T"]["contenuto_salute"] == "ok"
    assert b["testi"]["capisci_pannello_menu"] == f"Capiscilo {TER.it.dentro}"
    assert b["testi"]["capisci_minore"] == "Fallo adesso"





def test_r1_7_una_riga_lunga_non_blocca_la_bacheca(insp):
    ""

    righe = [
        "a" * 20_000,
        "giro " + "a/b " * 5_000,
        "(" * 10_000 + "x.md" + ")" * 10_000,
        "sessione " + "x.y " * 5_000,
        ("a" * 50 + "/") * 400,
    ]
    for riga in righe:
        via = time.perf_counter()
        insp._storia_parole(riga)
        assert time.perf_counter() - via < 1.0, len(riga)


def test_r1_dati_sporchi_non_fanno_cadere_la_bacheca(insp):
    ""
    voci = [
        _voce("A", copia=["x"]),
        _voce("B", copia="x"),
        _voce("C", disponibilita="online"),
        _voce("D", fase="perche", tocca="te", copia="x", disponibilita="vietato ai minori"),
    ]
    _esporta(insp, voci)
    _ritmo(insp, ultimo_tick=_ora(1))
    b = insp.stato()
    assert {v["id"] for v in b["voci"]} == {"A", "B", "C", "D"}
    assert all(v["segno"]["tipo"] for v in b["voci"])


def test_r1_6_il_file_del_ritmo_si_legge_dopo_importa(insp, monkeypatch):
    ""

    import types

    quattro = [f"li:{n}" for n in range(4)]
    _esporta(insp, [_voce(i, tipo="post", piattaforma="linkedin") for i in quattro])
    _ritmo(insp, si_di_owner=quattro, aspettano_te=[], ultimo_tick=_ora(1))
    file_ritmo = insp.cartella / "archivio" / "capisci-da-solo.json"

    def importa(voci=None):
        cfg = json.loads(file_ritmo.read_text())
        cfg.update(fermi=quattro, fermi_a_vuoto=quattro, riparti_fermi_a_vuoto=False)
        file_ritmo.write_text(json.dumps(cfg))
        return {"scritto": False}

    finto = types.ModuleType("sb_inspiration_azioni")
    finto.CASA_ARCHIVIO = str(insp.cartella / "archivio")
    finto.importa = importa
    monkeypatch.setitem(sys.modules, "sb_inspiration_azioni", finto)
    b = insp.stato()
    assert {v["segno"]["parola"] for v in b["voci"]} == {"Fermo per un mio errore"}
    assert (
        "4 post LinkedIn fermi per un mio errore, li faccio ripartire io uno alla volta"
        in b["ritmo"]["righe"]
    )
    assert {g["titolo"] for g in b["testa"]["dettagli"]} >= {"Fermi per un mio errore"}


def test_r2_le_frasi_che_erano_false_o_storte(insp):
    ""


    assert insp.TESTI["ultima_rilettura"] == "DM letto {quando}" == insp.TESTI["testa_dm_letto"]

    assert insp._errore_del_giro(
        "Adesso gli abbonamenti Claude sono tutti al limite fino alle 14:00, quindi non lo capisco ancora"
    ) == (
        "Gli abbonamenti Claude sono tutti al limite fino alle 14:00, fino ad allora non capisco niente. "
        "Poi riparto da solo"
    )

    _ritmo(insp, ultimo_tick=_ora(1))
    _letto(insp, quando=f"{OGGI}T08:00:00")
    _esporta(insp, [_voce("R")])
    r = insp.stato()["ritmo"]
    assert (
        r["frase"]
        == "Capisco da solo gli spunti che arrivano, e il tuo DM lo leggo ogni 10 minuti circa"
    )

    assert r["righe"][0] == "Ho letto il DM l'ultima volta oggi alle 08:00"
    assert not any("prossim" in x for x in r["righe"])

    v = _vedi(_voce("P", fase="perche", tocca="te"))
    v["lavorazione"]["perche"] = {
        "testo": "L'hai salvato per Acme.",
        "sicurezza": "bassa",
        "su_cosa_poggia": "Nessuna parola tua. La destinazione del dossier dice Acme",
    }
    v2 = _vedi(_voce("Q", fase="perche", tocca="te"))
    v2["lavorazione"]["perche"] = {
        "testo": "L'hai salvato per Acme.",
        "sicurezza": "alta",
        "su_cosa_poggia": "le tue parole e la destinazione del dossier",
    }
    _esporta(insp, [v, v2])
    per_id = _per_id(insp.stato())
    assert per_id["P"]["lavorazione"]["perche"]["su_cosa_poggia_frase"] == (
        "Sto indovinando, senza parole tue. Dove l'avevo messo io dice Acme"
    )
    assert per_id["Q"]["lavorazione"]["perche"]["su_cosa_poggia_frase"] == (
        "Ne sono sicuro, per le tue parole e dove l'avevo messo io"
    )





def _voce_con_esito(vid, **comprensione):
    v = _vedi(_voce(vid))
    v["lavorazione"]["comprensione"] = {
        "aperta_quando": f"{OGGI}T07:00:00",
        "chiusa_quando": f"{OGGI}T07:10:00",
        "tentativi": 1,
        "esito": {"stato": "fermo", "quando": f"{OGGI}T07:10:00"},
    }
    esito = comprensione.pop("esito", {})
    v["lavorazione"]["comprensione"].update(comprensione)
    v["lavorazione"]["comprensione"]["esito"].update(esito)
    return v


def test_t3_1_le_date_delle_prove_vengono_dal_giorno_corrente(insp):
    ""

    assert STORIA_FORME[0] == f"buttato dentro (DM Slack, messaggio del {OGGI} 11:27)"
    for n in (1, 3, 8, 11):
        d = _giorno_passato(n)
        assert (datetime.date.today() - d).days >= 2 and d.day == n
        assert insp._giorno_parole(d.isoformat()) == _detto(d)


def test_t3_2_l_ora_di_scaricato_resta_quella_del_file(insp):
    ""

    _ritmo(insp, ultimo_tick=_ora(1))
    v = _vedi(_voce("R"), quando=_ora(0))
    file = _scendi(insp, "R") / "video.mp4"
    prima = time.time() - 17 * 60
    os.utime(file, (prima, prima))
    _esporta(insp, [v])
    r = _per_id(insp.stato())["R"]
    ora_file = datetime.datetime.fromtimestamp(prima).strftime("%H:%M")
    assert r["segno"]["parola"] == "Scaricato, poi lo capisco"
    assert ora_file in r["segno"]["aiuto"] and ora_file in r["lavorazione"]["stato_riquadro"]
    assert ora_file in r["badge"]["aiuto"]


def test_t3_3_la_voce_capita_col_perche_in_scrittura_dice_l_ho_capito(insp):
    ""

    _ritmo(insp, ultimo_tick=_ora(1))
    v = _apri_comprensione(_vedi(_voce("C", fase="perche", tocca="pipeline")), _ora(5))
    _esporta(insp, [v])
    r = _per_id(insp.stato())["C"]
    assert r["segno"]["tipo"] == "capisco" and r["segno"]["parola"] == "L'ho capito"
    assert r["lavorazione"]["stato_riquadro"] == insp.TESTI["riquadro_perche_in_scrittura"]
    assert r["lavorazione"]["stato_riquadro"].startswith("L'ho capito")
    d = _scendi(insp, "C", "DOSSIER.md")
    os.utime(d / "DOSSIER.md", (time.time(), time.time()))
    r = _per_id(insp.stato())["C"]
    assert r["lavorazione"]["stato_riquadro"].startswith("L'ho capito oggi alle ")
    assert r["segno"]["aiuto"] == r["badge"]["aiuto"] == r["lavorazione"]["stato_riquadro"]
    assert "Lo sto ancora capendo" not in json.dumps(r, ensure_ascii=False)


def test_t3_4_la_riga_dell_app_installata_non_dice_scaricando_a_video_scesi(insp):
    ""

    _ritmo(insp, ultimo_tick=_ora(1))
    voci = [_voce(f"R{n}") for n in range(3)]
    _scendi(insp, "R0")
    _scendi(insp, "R1")
    _esporta(insp, voci)
    righe = insp.stato()["ritmo"]["righe"]
    assert "Sto scaricando 1 reel, poi il resto lo faccio da solo" in righe
    assert not any("3 reel li sto scaricando" in x or "2 reel" in x for x in righe), righe


def test_t3_5_una_voce_sola_capita_la_testa_dice_ho_capito(insp):
    ""

    _ritmo(insp, ultimo_tick=_ora(1))
    _letto(insp)
    v = _apri_comprensione(_vedi(_voce("C", fase="perche", tocca="pipeline")), _ora(5))
    _esporta(insp, [v])
    t = insp.stato()["testa"]
    assert t["frase"] == "Ho capito 1 reel, adesso scrivo perché l'hai salvato. Poi tocca a te"


def test_t3_6_prima_del_perche_nessun_secondo_pulsante_verso_orca(insp):
    ""


    li = _voce("li:si", tipo="post", piattaforma="linkedin")
    riprovo = _voce_con_esito(
        "RP", esito={"motivo": "La comprensione si è interrotta prima di finire"}
    )
    voci = [
        _voce("SC"),
        _vedi(_voce("SS")),
        li,
        riprovo,
        _voce("li:a", tipo="post", piattaforma="linkedin"),
    ]
    _esporta(insp, voci)
    _ritmo(insp, si_di_owner=["li:si"], aspettano_te=["li:a"], ultimo_tick=_ora(1))
    per_id = _per_id(insp.stato())
    for i in ("SC", "SS", "li:si", "RP"):
        az = per_id[i]["lavorazione"]["azioni"]
        assert az["capisci_pannello"] is False and az["capisci_pannello_menu"] is True, i
        assert az["capisci"] is True, i

    assert per_id["li:a"]["lavorazione"]["azioni"]["capisci_pannello"] is True
    _ritmo(insp, acceso=False)
    per_id = _per_id(insp.stato())
    assert all(per_id[i]["lavorazione"]["azioni"]["capisci_pannello"] is True for i in ("SC", "SS"))


def test_t3_7_l_allineamento_alla_seconda_riconsegna_di_a(insp):
    ""



    tetto = _voce_con_esito(
        "T",
        tentativi=0,
        tentativi_a_vuoto=12,
        esito={
            "a_vuoto": True,
            "motivo": "Non è partita per un mio errore 12 volte, il contenuto non c'entra. Ci riprovo quando premi Fallo adesso",
            "motivo_ultimo": "Nessun abbonamento Claude era libero, il primo torna alle 14:00",
        },
    )
    ripresa = _voce_con_esito(
        "RF",
        ripresa_a_vuoto=True,
        esito={"motivo": "La comprensione si è interrotta prima di finire"},
    )
    tre = _voce_con_esito(
        "TV", tentativi=3, esito={"motivo": "La comprensione si è interrotta prima di finire"}
    )
    una = _voce_con_esito(
        "UNA", esito={"motivo": "Non è partita per un mio errore, il contenuto non c'entra"}
    )
    _esporta(insp, [tetto, ripresa, tre, una])
    _ritmo(insp, fermi=["RF", "TV", "T"], fermi_a_vuoto=["RF"], ultimo_tick=_ora(1))
    b = insp.stato()
    per_id = _per_id(b)

    for i in ("T", "RF", "TV"):
        L = per_id[i]["lavorazione"]
        assert (
            per_id[i]["segno"]["tipo"] == "fermo"
            and per_id[i]["segno"]["parola"] == "Non riesco a capirlo"
        ), i
        assert "Ci riprovo da solo" not in L["dopo_frase"], i
    assert per_id["UNA"]["segno"]["parola"] == "Ci riprovo da solo"

    assert per_id["UNA"]["lavorazione"]["dopo_frase"] == ""

    assert per_id["RF"]["segno"]["aiuto"] == (
        "Oggi alle 07:10, la comprensione si è interrotta prima di finire. Aprilo e premi Fallo adesso"
    )

    assert per_id["T"]["segno"]["aiuto"] == (
        "Oggi alle 07:10, la comprensione non è partita per un mio errore 12 volte, il contenuto non c'entra. "
        "Ci riprovo quando premi Fallo adesso"
    )
    assert per_id["TV"]["segno"]["aiuto"].startswith(
        "Ho provato tre volte. Oggi alle 07:10, la comprensione"
    )
    assert per_id["UNA"]["segno"]["aiuto"] == (
        "Oggi alle 07:10, la comprensione non è partita per un mio errore, il contenuto non c'entra. Ci riprovo da solo"
    )
    assert (
        per_id["UNA"]["lavorazione"]["tocca_frase"]
        == per_id["UNA"]["segno"]["aiuto"]
        == (
            "Oggi alle 07:10, la comprensione non è partita per un mio errore, il contenuto non c'entra. "
            "Ci riprovo da solo"
        )
    )
    p = insp._storia_parole
    assert p("comprensione fermo, La comprensione si è interrotta prima di finire") == (
        "La comprensione si è interrotta prima di finire"
    )
    assert p(
        "comprensione ferma, Non è partita per un mio errore 12 volte, il contenuto non c'entra. "
        "Ci riprovo quando premi Fallo adesso"
    ) == (
        "La comprensione non è partita per un mio errore 12 volte, il contenuto non c'entra. "
        "Ci riprovo quando premi Fallo adesso"
    )
    tutte = json.dumps(b, ensure_ascii=False)
    for storto in (", La ", ", Non è", "..", ". .", "fermo, La", "fermata, La"):
        assert storto not in tutte, storto

    gruppi = {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}
    riga_t = next(r for r in gruppi["Non riesco a capirli"] if r.startswith("«Parole su T»"))
    assert riga_t.endswith(
        "L'ultima volta, nessun abbonamento Claude era libero, il primo torna alle 14:00"
    )
    assert "L'ultima volta" not in per_id["T"]["segno"]["aiuto"]





def _bacheca_di_testa(insp, stadio, n, k, misti, n_si, si_misti):
    ""

    for d in (insp.cartella / "archivio" / "contenuti").iterdir():
        for f in d.iterdir():
            f.unlink()
        d.rmdir()
    voci, aperta = [], _ora(5)
    ids = [f"M{i}" for i in range(n)]
    for j, i in enumerate(ids):
        tipo = ("video", "post", "pagina")[j % 3] if misti else "video"
        pf = "web" if tipo == "pagina" else "instagram"
        v = _voce(i, tipo=tipo, piattaforma=pf)
        if stadio == "scende":
            if j < k:
                _scendi(insp, i, "video.mp4" if tipo == "video" else "pagina.html")
        else:
            _vedi(v)
            if stadio == "capisco":
                _apri_comprensione(v, aperta, ids)
                if j < k:
                    d = _scendi(insp, i, "DOSSIER.md")
                    os.utime(d / "DOSSIER.md", (time.time() + 5, time.time() + 5))
        voci.append(v)
    si = []
    for j in range(n_si):
        tipo, pf = ("post", "linkedin") if not si_misti or j % 2 else ("video", "x")
        si.append(_voce(f"S{j}", tipo=tipo, piattaforma=pf))
    _esporta(insp, voci + si)
    _ritmo(insp, aspettano_te=[v["id"] for v in si], ultimo_tick=_ora(1))
    return insp.stato()["testa"]


def test_t4_1_la_riga_di_testa_sta_in_70_caratteri(insp):
    ""


    _letto(insp)
    viste = set()

    casi = [(1, 0), (1, 1), (8, 0), (8, 3), (8, 99), (99, 0), (99, 1), (99, 99), (12, 12)]
    for stadio in ("scende", "capisco", "scesi"):
        for n, n_si in casi:
            for k in sorted({0, 1, n - 1, n} & set(range(n + 1))) if stadio != "scesi" else (0,):
                for misti in (False, True) if n > 1 else (False,):
                    for si_misti in (False, True) if n_si > 1 else (False,):
                        t = _bacheca_di_testa(insp, stadio, n, k, misti, n_si, si_misti)
                        assert len(t["frase"]) <= 70, (stadio, n, k, misti, n_si, t["frase"])
                        viste.add(t["frase"])

    assert "8 reel nuovi, 7 già scaricati. Li capisco da solo" in viste
    assert "Ho capito 8 reel, adesso scrivo perché li hai salvati. Poi tocca a te" in viste

    assert "Ho capito 8 reel, scrivo il perché. 3 post aspettano il tuo sì" in viste

    for quando in (
        _ora(5),
        f"{_giorno_passato(13).isoformat()}T08:00:00",
        f"{_giorno_passato(1).isoformat()}T08:00:00",
    ):
        _letto(insp, quando=quando)
        (insp.cartella / "archivio" / "giro-tick.log").write_text(
            f"{datetime.datetime.now().isoformat(timespec='seconds')} giro: dm non letto (Slack non ha risposto)\n"
        )
        f = insp.stato()["testa"]["frase"]
        assert (
            len(f) <= 70 and " di il " not in f and f.startswith("Non riesco a leggere il tuo DM")
        ), f


def test_t4_2_la_regola_fra_le_due_frasi_del_ritmo(insp):
    ""


    _letto(insp)
    _esporta(insp, [_voce("R")])
    sempre = "Capisco da solo gli spunti che arrivano, e il tuo DM lo leggo ogni 10 minuti circa"
    for tick, leggi, attesa in (
        (_ora(3), None, sempre),
        (_ora(40), None, None),
        (_ora(3), False, None),
    ):
        cfg = {"ultimo_tick": tick, "intervallo_minuti": 10}
        if leggi is not None:
            cfg["leggi_dm"] = leggi
        _ritmo(insp, **cfg)
        b = insp.stato()
        adesso = {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}["Adesso"]
        if attesa:
            assert b["ritmo"]["frase"] == attesa and attesa in adesso
        else:
            assert b["ritmo"]["frase"] == insp.TESTI["ritmo_acceso"]
            assert insp.TESTI["ritmo_acceso"] in adesso
        assert not any("{" in r for r in adesso)

    assert "La lettura del DM ad app chiusa è spenta" in b["ritmo"]["righe"]
    assert b["ritmo"]["anche_ad_app_chiusa"] is True


def test_t4_3_la_riga_di_poi_e_vuota_quando_da_owner_non_serve_niente(insp):
    ""

    riprovo = _voce_con_esito(
        "RP", esito={"motivo": "La comprensione si è interrotta prima di finire"}
    )
    fermo = _voce_con_esito(
        "FE", tentativi=3, esito={"motivo": "La comprensione si è interrotta prima di finire"}
    )
    voci = [
        _voce("SC"),
        _vedi(_voce("SS")),
        _apri_comprensione(_vedi(_voce("CA")), _ora(2)),
        _voce("li:si", tipo="post", piattaforma="linkedin"),
        riprovo,
        _voce("li:a", tipo="post", piattaforma="linkedin"),
        fermo,
    ]
    _esporta(insp, voci)
    _ritmo(insp, si_di_owner=["li:si"], aspettano_te=["li:a"], ultimo_tick=_ora(1))
    per_id = _per_id(insp.stato())
    for i in ("SC", "SS", "CA", "li:si", "RP"):
        assert per_id[i]["segno"]["tipo"] in ("scende", "capisco"), i
        assert per_id[i]["lavorazione"]["dopo_frase"] == "", i
        assert "Fallo adesso" not in per_id[i]["lavorazione"]["tocca_frase"], i
    assert per_id["li:a"]["lavorazione"]["dopo_frase"] == insp.TESTI["riquadro_aspetta_si_dopo"]
    assert per_id["FE"]["lavorazione"]["dopo_frase"] == "Ripremi Fallo adesso"



GRAFFE = re.compile(r"[{}]")



MODELLI = ("testi", "parole", "invio")


def _graffe(x, cammino="", out=None):
    out = [] if out is None else out
    if isinstance(x, dict):
        for k, val in x.items():
            if k in MODELLI:
                continue
            if (
                isinstance(val, str)
                and k in CAMPI_ESCLUSI
                and not (k == "titolo" and cammino.endswith("dettagli[]"))
            ):
                continue
            _graffe(val, f"{cammino}.{k}" if cammino else k, out)
    elif isinstance(x, list):
        for val in x:
            _graffe(val, cammino + "[]", out)
    elif isinstance(x, str) and GRAFFE.search(x):
        out.append((cammino, x))
    return out


def test_t4_4_nessun_segnaposto_a_vista_nell_export(insp):
    ""


    b = _bacheca_ricca(insp)
    assert _graffe(b) == [], _graffe(b)[:5]
    _ritmo(
        insp,
        ultimo_tick=_ora(2),
        intervallo_minuti=10,
        fermi_a_vuoto=["li:2"],
        riparti_fermi_a_vuoto=False,
        aspettano_te=["li:1"],
    )
    b = insp.stato()
    adesso = {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}["Adesso"]
    assert (
        "Capisco da solo gli spunti che arrivano, e il tuo DM lo leggo ogni 10 minuti circa"
        in adesso
    )
    assert _graffe(b) == [], _graffe(b)[:5]


def test_t4_5_i_fermi_per_un_mio_errore_non_dicono_quando_l_ho_sistemato(insp):
    ""



    quattro = [f"li:{n}" for n in range(4)]
    _esporta(insp, [_voce(i, tipo="post", piattaforma="linkedin") for i in quattro])
    _ritmo(insp, fermi=quattro, si_di_owner=quattro, fermi_a_vuoto=quattro, ultimo_tick=_ora(1))
    b = insp.stato()
    s = _per_id(b)["li:0"]
    spento = "Si è fermato per un mio errore, il contenuto non c'entra. Lo faccio ripartire io, da te non serve niente"
    assert s["segno"]["tipo"] == "fermo" and s["segno"]["parola"] == "Fermo per un mio errore"
    assert s["segno"]["aiuto"] == spento
    assert s["lavorazione"]["tocca_frase"] == spento
    gruppi = {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}
    assert gruppi["Fermi per un mio errore"][0] == (
        "4 post LinkedIn. Il contenuto non c'entra. Li faccio ripartire io uno alla volta, da te non serve niente"
    )
    assert (
        "4 post LinkedIn fermi per un mio errore, li faccio ripartire io uno alla volta"
        in b["ritmo"]["righe"]
    )
    tutto = json.dumps(b, ensure_ascii=False)
    assert "sistemato" not in tutto
    for frase in (
        s["segno"]["aiuto"],
        s["lavorazione"]["tocca_frase"],
        *gruppi["Fermi per un mio errore"],
    ):
        assert "Fallo adesso" not in frase, frase
    _esporta(insp, [_voce("li:0", tipo="post", piattaforma="linkedin")])
    _ritmo(insp, fermi=["li:0"], si_di_owner=["li:0"], fermi_a_vuoto=["li:0"], ultimo_tick=_ora(1))
    b = insp.stato()
    assert {g["titolo"]: g["righe"] for g in b["testa"]["dettagli"]}["Fermi per un mio errore"][
        0
    ] == (
        "1 post LinkedIn. Il contenuto non c'entra. Lo faccio ripartire io, da te non serve niente"
    )
    assert "1 post LinkedIn fermo per un mio errore, lo faccio ripartire io" in b["ritmo"]["righe"]

    _ritmo(
        insp,
        fermi=["li:0"],
        si_di_owner=["li:0"],
        fermi_a_vuoto=["li:0"],
        riparti_fermi_a_vuoto=True,
        ultimo_tick=_ora(1),
    )
    assert (
        _per_id(insp.stato())["li:0"]["segno"]["aiuto"] == insp.TESTI["segno_a_vuoto_aiuto_acceso"]
    )


def test_b5_dove_va_solo_quando_il_perche_c_e(insp):
    ""



    _ritmo(insp, ultimo_tick=_ora(1))
    in_scrittura = _apri_comprensione(_vedi(_voce("C", fase="perche", tocca="pipeline")), _ora(5))
    mancante = _vedi(_voce("M", fase="perche", tocca="te"))
    perche = {"testo": "L'hai salvato per Acme.", "esito": "funzione"}
    scritto_senza = _vedi(_voce("S", fase="perche", tocca="te"))
    scritto_senza["lavorazione"]["perche"] = perche
    con_proposta = _vedi(_voce("P", fase="perche", tocca="te"))
    con_proposta["lavorazione"]["perche"] = perche
    con_proposta["lavorazione"]["smistamento"] = {
        "proposta": {"esito": "backlog", "attivita": "prodotto", "chi_esegue": "team"}
    }
    confermato = _vedi(_voce("K", fase="tenuta", tocca=""))
    confermato["lavorazione"]["perche"] = perche
    confermato["lavorazione"]["smistamento"] = {
        "proposta": {"esito": "tenuto"},
        "confermato": {"esito": "tenuto", "quando": f"{OGGI}T08:00:00"},
    }
    _esporta(insp, [in_scrittura, mancante, scritto_senza, con_proposta, confermato])
    per_id = _per_id(insp.stato())
    for i in ("C", "M"):
        sm = per_id[i]["lavorazione"]["smistamento"]
        assert sm["c_e"] is False, i
        assert sm["azioni"] == {"si": False, "cambia": False, "rimetti": False}, i
        assert sm["riga_esito"] == "" and sm["riga_dove"] == "" and len(sm["esiti"]) == 6, i
    S = per_id["S"]["lavorazione"]["smistamento"]
    assert S["c_e"] and S["azioni"] == {"si": False, "cambia": True, "rimetti": False}
    assert S["riga_esito"] == "" and len(S["esiti"]) == 6
    P = per_id["P"]["lavorazione"]["smistamento"]
    assert (
        P["c_e"]
        and P["riga_esito"]
        and P["azioni"] == {"si": True, "cambia": True, "rimetti": False}
    )
    K = per_id["K"]["lavorazione"]["smistamento"]
    assert K["c_e"] and K["confermato"] and K["azioni"]["rimetti"] and K["riga_dove"]
