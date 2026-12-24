""

















from __future__ import annotations

import datetime
import importlib.util
import json
import os
import re
import sys
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MOTORE = ROOT / "tools" / "secondbrain" / "sb_inspiration.py"


def _terminale_dell_edizione() -> str:
    ""

    spec = importlib.util.spec_from_file_location(
        "sb_nomi_edizione_prova_mattina", ROOT / "tools" / "secondbrain" / "sb_nomi_edizione.py"
    )
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return str(getattr(modulo, "TERMINALE", "") or "")


TERMINALE = _terminale_dell_edizione()

_CI_LAVORIAMO_O_TERMINALE = re.compile(
    "Ci lavoriamo" + (f"|{re.escape(TERMINALE)}" if TERMINALE else "")
)

OGGI = "2026-11-15"
IERI = "2026-11-14"


def H(hms: str) -> str:
    return f"{OGGI}T{hms}"




REEL = [

    ("Finto100000", "Ci serve questo e altri consigli per i post della settimana", "08:52:39", "11:53:22", "12:10:18", "12:15:08", 2),
    ("Finto200000", "Guarda bene e dimmi perché funziona come contenuto", "09:02:50", "11:56:16", "12:09:18", "12:15:49", 2),
    ("Dfinto40000", "Questo è da provare", "09:14:14", "11:58:48", "12:10:02", "12:16:26", 3),
    ("Dfinto10000", "Questo serve", "09:16:27", "12:00:20", "12:08:59", "12:16:57", 1),
    ("Finto300000", "Questo va messo nel nostro sito", "09:19:05", "12:02:49", "12:09:27", "12:17:36", 2),
    ("Dfinto30000", "Vorrei aggiungere questo al negozio di prova", "11:02:34", "12:04:46", "12:09:47", "12:18:10", 2),
    ("Finto40000-", "Anche qualche foto in giro per il negozio così", "11:16:34", "12:06:33", "12:09:33", "12:18:39", 2),
    ("Dfinto50000", "Questa si potrebbe fare per un cliente di prova", "11:27:34", "12:08:43", "12:10:09", "12:19:10", 2),
]
OTTO = [r[0] for r in REEL]


GRUPPO = {"letto": "11:53:11", "visto": "12:10:19", "comprensione": "12:10:19", "capito": "12:19:19", "perche": "12:20:41", "chiusa": "12:22:33"}
NONO = ("Dfinto20000", "Qualcosa del genere potrebbe servire per una pagina di presentazione", "12:41:31", "12:43:49", "12:44:33", "12:47:15", 3)
NONO_EV = {"letto": "12:43:34", "visto": "12:44:36", "comprensione": "12:44:36", "capito": "12:47:22", "perche": "12:47:55", "chiusa": "12:49:18"}
TICK = ["11:40:28", "11:51:27", "12:01:28", "12:11:32", "12:22:33", "12:33:33", "12:43:35"]

LI_SENZA_SI = ["li:0000000000000000001", "li:0000000000000000002", "li:0000000000000000003"]
LI_COL_SI = ["li:0000000000000000004", "li:0000000000000000005", "li:0000000000000000006", "li:0000000000000000007"]
VIETATO = "Finto500000"



MOMENTI = {
    "M0": ("11:52:00", {}),
    "M1": ("11:53:11", {}),
    "M1b": ("11:57:00", {}),
    "M2": ("12:03:00", {}),
    "M3": ("12:08:43", {}),
    "M4": ("12:10:19", {"senza_comprensione": True}),
    "M5": ("12:10:19", {}),
    "M6": ("12:17:00", {}),
    "M6bis": ("12:17:00", {"g4": True}),
    "M7": ("12:19:19", {}),
    "M8": ("12:20:41", {}),
    "M8chiusa": ("12:22:33", {}),
    "M9": ("12:43:35", {}),
    "M10": ("12:44:00", {}),
    "M11": ("12:46:00", {}),
    "M12": ("12:47:30", {}),
    "M13": ("12:50:58", {}),
}
SI = "3 post LinkedIn aspettano il tuo sì"
SI_CORTO = "3 post aspettano il tuo sì"





TESTA = {
    "M0": (SI, ""),
    "M1": ("8 reel nuovi, li sto scaricando. " + SI, "0 su 8"),
    "M1b": ("8 reel nuovi, 2 già scaricati. " + SI, "2 su 8"),
    "M2": ("8 reel nuovi, 5 già scaricati. " + SI, "5 su 8"),
    "M3": ("8 reel scaricati, poi li capisco. " + SI, ""),
    "M4": ("8 reel scaricati, poi li capisco. " + SI, ""),
    "M5": ("Sto capendo 8 reel. " + SI, "0 su 8"),
    "M6": ("Sto capendo 8 reel, 4 già capiti. " + SI, "4 su 8"),
    "M6bis": ("Sto capendo 8 reel, 4 già capiti. " + SI, "4 su 8"),
    "M7": ("Ho capito 8 reel, scrivo il perché. " + SI_CORTO, "8 su 8"),



    "M8": ("8 spunti da confermare. " + SI, ""),
    "M8chiusa": ("8 spunti da confermare. " + SI, ""),
    "M9": ("Sto scaricando 1 reel. 8 da confermare. 3 post aspettano il tuo sì", ""),
    "M10": ("Ho scaricato 1 reel, il resto lo faccio da solo. 11 aspettano te", ""),
    "M11": ("Sto capendo 1 reel. 8 da confermare. 3 post aspettano il tuo sì", ""),
    "M12": ("Ho capito 1 reel, adesso scrivo perché l'hai salvato. 11 aspettano te", ""),
    "M13": ("9 spunti da confermare. " + SI, ""),
}


SEGNO = {
    "letto, non sceso": ("scende", "Lo sto scaricando"),
    "sceso, aspetta il calcolo": ("capisco", "Scaricato, poi lo capisco"),
    "sceso e visto, comprensione non partita": ("capisco", "Scaricato, poi lo capisco"),
    "comprensione aperta": ("capisco", "Lo sto capendo"),
    "comprensione aperta, dossier scritto": ("capisco", "L'ho capito"),
    "capito, perché non scritto": ("capisco", "L'ho capito"),


    "tocca al titolare": ("da_confermare", "Lo sviluppiamo? · Nuovo"),
}

RIQUADRO = {
    "letto, non sceso": "Lo sto scaricando, poi lo capisco da solo. Da te non serve niente",
    "sceso, aspetta il calcolo": "L'ho scaricato oggi alle HH:MM, poi lo capisco da solo. Da te non serve niente",
    "sceso e visto, comprensione non partita": "L'ho scaricato oggi alle HH:MM, poi lo capisco da solo. Da te non serve niente",
    "comprensione aperta": "Lo sto capendo, ho cominciato oggi alle HH:MM. Poi tocca a te",
    "comprensione aperta, dossier scritto": "L'ho capito oggi alle HH:MM, poi scrivo perché l'hai salvato e tocca a te",
    "capito, perché non scritto": "L'ho capito oggi alle HH:MM, poi scrivo perché l'hai salvato e tocca a te",
    "tocca al titolare": "",
}
PRIMA_DEL_PERCHE = {"M1", "M1b", "M2", "M3", "M4", "M5", "M6", "M6bis", "M7"}
VIETATE = re.compile(
    r"\b(giro|giri|tentativ\w*|sottofondo|dossier|session[ei]|coda|tick)\b|"
    r"\b[\w-]+\.(md|json|jsonl|mp4|py|log|txt|html|wav)\b|—",
    re.I,
)


def _reel_tutti():
    out = [(r, GRUPPO) for r in REEL] + [(NONO, NONO_EV)]
    return [
        {
            "id": r[0],
            "parole": r[1],
            "mandato": r[2],
            "sceso": r[3],
            "calcolo": r[4],
            "dossier": r[5],
            "domande": r[6],
            **{k: v for k, v in ev.items()},
        }
        for r, ev in out
    ]


def stato_vero(r: dict, hms: str, opz: dict) -> str:
    if hms < r["letto"]:
        return "non c'è"
    if hms >= r["perche"]:
        return "tocca al titolare"
    if hms >= r["comprensione"] and not opz.get("senza_comprensione"):
        if hms >= r["capito"] or (opz.get("g4") and r["dossier"] <= hms):
            return "capito, perché non scritto"
        return (
            "comprensione aperta, dossier scritto" if r["dossier"] <= hms else "comprensione aperta"
        )
    if r["sceso"] <= hms:
        return (
            "sceso e visto, comprensione non partita"
            if hms >= r["visto"]
            else "sceso, aspetta il calcolo"
        )
    return "letto, non sceso"





def _carica(nome: str):
    spec = importlib.util.spec_from_file_location(nome, MOTORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def mattina(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_INSPIRATION_RADICE", str(tmp_path))

    monkeypatch.setitem(sys.modules, "sb_inspiration_azioni", None)
    (tmp_path / "archivio" / "pagina").mkdir(parents=True)
    (tmp_path / "archivio" / "contenuti").mkdir()
    m = _carica(f"sb_inspiration_mattina_{time.time_ns()}")
    m.cartella = tmp_path

    def leggi(nome: str, **altro) -> dict:
        hms, opz = MOMENTI[nome]
        opz = {**opz, **altro}
        _prepara(m, hms, opz)
        adesso = datetime.datetime.fromisoformat(H(hms))

        class Ora(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls.fromisoformat(adesso.isoformat())

        class Giorno(datetime.date):
            @classmethod
            def today(cls):
                return adesso.date()

        monkeypatch.setattr(
            m,
            "datetime",
            types.SimpleNamespace(datetime=Ora, date=Giorno, timedelta=datetime.timedelta),
        )
        return m.stato()

    m.leggi = leggi
    return m


def _cartella(i: str) -> str:
    return "Finto40000" if i == "Finto40000-" else i


def _file(m, i: str, nome: str, hms: str, adesso: str) -> None:
    ""
    d = m.cartella / "archivio" / "contenuti" / i
    p = d / nome
    if hms <= adesso:
        d.mkdir(exist_ok=True)
        p.write_bytes(b"x")
        t = datetime.datetime.fromisoformat(H(hms)).timestamp()
        os.utime(p, (t, t))
    elif p.exists():
        p.unlink()


def _parere(testo: str, quando: str) -> dict:
    return {"quando": quando, "via": "testo col link", "testo": testo, "audio": ""}


def _base(vid: str, tipo="video", piattaforma="instagram", parole="", mandato="") -> dict:
    mandato = mandato or H("09:00:00")
    return {
        "id": vid,
        "tipo": tipo,
        "piattaforma": piattaforma,
        "url": f"https://www.instagram.com/reel/{vid}/",
        "titolo": "",
        "autore": "",
        "cattura": {"quando": mandato, "testo_di_owner": parole},
        "copia": {"cartella": f"/altrove/archivio/contenuti/{vid.replace(':', '-')}"},
        "disponibilita": {"stato": "mai controllato"},
        "contenuto_visto": {"si": False, "cosa": [], "manca": ["il video", "i fotogrammi", "il parlato"], "quando": ""},
        "comprensione": {},
        "pareri": [_parere(parole, mandato)] if parole else [],
        "destinazione": {},
        "stato": "da capire",
        "parte": "da capire",
        "domande_owner": [],
        "a_parte": {"si": False},
        "storia": [],
        "fase": "da capire",
        "tocca": "",
        "domande": [],
        "attivita": {"agente": {}},
        "lavorazione": {"perche": {}, "sessione": {}, "piano": {}, "scheda": {}},
    }


def _reel_a(r: dict, hms: str, opz: dict, gruppo: list[str]) -> dict | None:
    ""
    s = stato_vero(r, hms, opz)
    if s == "non c'è":
        return None
    v = _base(r["id"], parole=r["parole"], mandato=H(r["mandato"]))
    v["copia"]["cartella"] = f"/altrove/archivio/contenuti/{_cartella(r['id'])}"
    if hms >= r["visto"]:
        v["disponibilita"] = {"stato": "online"}
        v["contenuto_visto"] = {"si": True, "cosa": ["video intero", "fotogrammi", "parlato"], "manca": [], "quando": H(r["visto"])}
    if hms >= r["comprensione"] and not opz.get("senza_comprensione"):
        com = {
            "pannello": "",
            "sottofondo": True,
            "titolo": f"Capisco · {len(gruppo)} spunti"
            if len(gruppo) > 1
            else f"Capisco · {r['id']}",
            "aperta_quando": H(r["comprensione"]),
            "chiusa_quando": "",
            "voci": gruppo,
            "avvio": "da_solo",
            "tentativi": 1,
        }
        if hms >= r["chiusa"]:
            com.update(
                chiusa_quando=H(r["chiusa"]),
                esito={"stato": "fatto", "motivo": "", "quando": H(r["chiusa"])},
            )
        v["lavorazione"]["comprensione"] = com
    if s in ("capito, perché non scritto", "tocca al titolare"):
        v.update(titolo=f"Il titolo del dossier di {r['id']}", stato="da decidere", parte="capiti", fase="perche", tocca="pipeline")
        v["comprensione"] = {"promette": "Quello che promette", "dal_contenuto": True}
    if s == "tocca al titolare":
        v["lavorazione"]["perche"] = {"esito": "funzione", "esito_parole": "una funzione da aggiungere", "testo": "L'hai salvato per provarlo", "quando": H(r["perche"]), "confermato": False}
        v["domande"] = [
            {
                "id": f"d{n + 1}",
                "testo": f"La domanda {n + 1}?",
                "serve_per": "perche",
                "fase": "perche",
                "chiusa": False,
                "risposta": "",
                "stato": "",
                "in_trascrizione": False,
            }
            for n in range(r["domande"])
        ]
        v["tocca"] = "te"
    return v


def _prepara(m, hms: str, opz: dict) -> None:
    arch = m.cartella / "archivio"
    voci = []
    for vid in LI_SENZA_SI + LI_COL_SI:
        voci.append(_base(vid, tipo="post", piattaforma="linkedin", mandato=H("08:00:00")))
        voci[-1]["titolo"] = f"Un post LinkedIn {vid[-4:]}"
        voci[-1]["contenuto_visto"]["manca"] = ["il testo intero"]
    v = _base(
        VIETATO,
        parole="Questo va guardato con calma, una scena alla volta",
        mandato=H("06:00:00"),
    )
    v["disponibilita"] = {"stato": "vietato ai minori"}
    voci.append(v)
    tutti = _reel_tutti()
    for r in tutti:
        gruppo = OTTO if r["id"] in OTTO else [r["id"]]
        v = _reel_a(r, hms, opz, gruppo)
        cart = r["id"] if r["id"] != "Finto40000-" else "Finto40000-"
        for nome, quando in (
            ("video.mp4", r["sceso"]),
            ("calcolo.json", r["calcolo"]),
            ("DOSSIER.md", r["dossier"]),
        ):
            _file(m, cart, nome, quando, hms)
        if v is not None:
            voci.append(v)
    (arch / "pagina" / "inspiration.json").write_text(
        json.dumps({"formato": "inspiration-export", "versione": 1, "voci": voci, "domande": []}),
        encoding="utf-8",
    )
    t = datetime.datetime.fromisoformat(H(hms)).timestamp()
    os.utime(arch / "pagina" / "inspiration.json", (t, t))
    tick = max(H(x) for x in TICK if x <= hms)
    (arch / "capisci-da-solo.json").write_text(
        json.dumps(
            {
                "acceso": not opz.get("spento"),
                "intervallo_minuti": 10,
                "ultimo_tick": tick,
                "ultimo_controllo": tick,
                "ultimo_scarico": H("11:53:11") if hms >= "11:53:11" else f"{IERI}T22:34:12",
                "fermi": LI_COL_SI,
                "aspettano_te": LI_COL_SI + LI_SENZA_SI + [VIETATO],
                "si_di_owner": LI_COL_SI,
            }
        ),
        encoding="utf-8",
    )
    if hms >= "12:43:35":
        letto, nuove = H("12:43:35"), [NONO[0]]
    elif hms >= "11:53:11":
        letto, nuove = H("11:53:11"), OTTO
    else:
        letto, nuove = f"{IERI}T22:34:11", []
    (arch / "ultima-rilettura.json").write_text(
        json.dumps(
            {
                "quando": letto,
                "quando_esito": letto,
                "nuove": [{"id": i, "titolo": i} for i in nuove],
            }
        ),
        encoding="utf-8",
    )


def _per_id(b: dict) -> dict:
    return {v["id"]: v for v in b["voci"]}


def _senza_citazioni(s: str) -> str:
    return re.sub(r"«[^»]*»", "«»", s or "")


def _frasi(v: dict) -> list[str]:
    L = v["lavorazione"]
    b = v["badge"] or {}
    return [
        v["segno"]["parola"],
        v["segno"]["aiuto"],
        b.get("parola", ""),
        b.get("aiuto", ""),
        L["stato_scheda"],
        L["tocca_frase"],
        L["dopo_frase"],
        L["stato_riquadro"],
    ]


def _senza_ore(s: str) -> str:
    return re.sub(r"\d\d:\d\d", "HH:MM", s or "")



def _testi_della_bacheca(b: dict) -> list[str]:
    t, r = b["testa"], b["ritmo"]
    testi = [
        t["frase"],
        t["pulsante"],
        t["pulsante_aiuto"],
        t["dettagli_parola"],
        t["rileggi_parola"],
    ]
    testi += [x for d in t["dettagli"] for x in (d["titolo"], *d["righe"])]
    return testi + [r["frase"], r["pulsante"], r["pulsante_aiuto"], *r["righe"]]





@pytest.mark.parametrize("nome", list(MOMENTI))
def test_a_ogni_momento_ogni_scheda_dice_dov_e(mattina, nome):
    hms, opz = MOMENTI[nome]
    b = mattina.leggi(nome)
    voci = _per_id(b)
    stati = {r["id"]: stato_vero(r, hms, opz) for r in _reel_tutti()}
    gruppi: dict[str, set] = {}
    for i, s in stati.items():
        if s == "non c'è":
            assert i not in voci, (nome, i)
            continue
        v = voci[i]
        L = v["lavorazione"]
        assert (v["segno"]["tipo"], v["segno"]["parola"]) == SEGNO[s], (nome, i, s, v["segno"])
        assert v["segno"]["aiuto"], (nome, i)
        if s != "tocca al titolare":
            assert _senza_ore(L["stato_riquadro"]) == RIQUADRO[s], (nome, i, s, L["stato_riquadro"])

            assert L["tocca_frase"] == L["stato_riquadro"] and L["dopo_frase"] == "", (nome, i)

        gruppi.setdefault(s, set()).add(
            (
                v["segno"]["tipo"],
                v["segno"]["parola"],
                _senza_ore(v["segno"]["aiuto"]) if s != "tocca al titolare" else "",
                _senza_ore(L["stato_riquadro"]),
                (v["badge"] or {}).get("parola", ""),
            )
        )

        assert (v["badge"] or {}).get("parola") or L["stato_scheda"], (nome, i)
        for f in _frasi(v):
            assert not VIETATE.search(_senza_citazioni(f)), (nome, i, f)
            assert not re.search(r"\{[a-z_]+\}", f), (nome, i, f)
        prima = nome in PRIMA_DEL_PERCHE if i in OTTO else nome in ("M9", "M10", "M11", "M12")
        if prima:
            a = L["azioni"]
            for f in _frasi(v):
                assert not _CI_LAVORIAMO_O_TERMINALE.search(f), (nome, i, f)
            assert not a["ci_lavoriamo"] and not a["vai_comprensione"], (nome, i)


            assert a["capisci_pannello"] is False, (nome, i)
            assert a["capisci_pannello_menu"] is s.startswith(("letto", "sceso")), (nome, i, a)
        if s == "tocca al titolare":
            assert v["segno"]["salute"] == "accento" and v["tocca"] == "te", (nome, i)
    assert all(len(x) == 1 for x in gruppi.values()), (nome, gruppi)


@pytest.mark.parametrize("nome", list(MOMENTI))
def test_a_ogni_momento_la_testa_e_quella_della_regola_giusta(mattina, nome):
    b = mattina.leggi(nome)
    t = b["testa"]
    frase, avanzamento = TESTA[nome]
    assert t["frase"] == frase, (nome, t["frase"])
    assert (t["avanzamento"] or "") == avanzamento, (nome, t["avanzamento"])


    assert t["pulsante"] == "Leggi 3 post LinkedIn" and t["pulsante_verbo"] == "capisci tutte"

    assert t["salute"] == ("ok" if nome in ("M0", "M8", "M8chiusa", "M13") else "in_corso")
    for f in _testi_della_bacheca(b):
        assert not VIETATE.search(_senza_citazioni(f)), (nome, f)
        if nome in PRIMA_DEL_PERCHE:
            assert not _CI_LAVORIAMO_O_TERMINALE.search(f), (nome, f)


def test_la_mattina_in_fila_il_segno_degli_otto_cambia_solo_quando_cambia_lo_stato(mattina):
    ""
    ordine = {"scende": 0, "capisco": 1, "da_confermare": 2}
    for i in ("Finto100000", "Dfinto50000"):
        visti = []
        for nome in ("M1", "M1b", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M8chiusa"):
            visti.append(_per_id(mattina.leggi(nome))[i]["segno"]["tipo"])
        assert all(visti), (i, visti)
        assert [ordine[x] for x in visti] == sorted(ordine[x] for x in visti), (i, visti)
    assert visti[-2:] == ["da_confermare", "da_confermare"]


def test_la_schermata_4_di_owner_adesso_dice_dov_e_ognuno(mattina):
    ""

    b = mattina.leggi("M1b")
    v = _per_id(b)
    scesi = [i for i in OTTO if v[i]["segno"]["tipo"] == "capisco"]
    assert scesi == ["Finto100000", "Finto200000"]
    assert {v[i]["badge"]["parola"] for i in OTTO} == {
        "Lo sto scaricando",
        "Scaricato, poi lo capisco",
    }
    assert b["testa"]["avanzamento"] == "2 su 8"
    assert "6 reel li sto scaricando, appena scaricati li capisco da solo" in b["ritmo"]["righe"]





def test_finding_1_chiuso_capiscilo_in_orca_solo_quando_serve_owner(mattina):
    ""

    for nome in ("M1", "M2", "M3", "M4"):
        v = _per_id(mattina.leggi(nome))
        for i in OTTO:
            a = v[i]["lavorazione"]["azioni"]
            assert a["capisci"] and not a["capisci_pannello"] and a["capisci_pannello_menu"], (
                nome,
                i,
                a,
            )
        a = v[LI_SENZA_SI[0]]["lavorazione"]["azioni"]
        assert a["capisci_pannello"] and a["capisci_pannello_menu"], a
    b = mattina.leggi("M2", spento=True)
    v = _per_id(b)
    for i in OTTO:
        a = v[i]["lavorazione"]["azioni"]
        assert a["capisci_pannello"] and a["capisci_pannello_menu"], (i, a)

        assert v[i]["segno"]["tipo"] == "tocca_te", (i, v[i]["segno"])


def test_finding_2_chiuso_l_ora_di_scaricato_resta_quella_del_video(mattina):
    prima = _per_id(mattina.leggi("M3"))["Finto100000"]
    dopo = _per_id(mattina.leggi("M4"))["Finto100000"]
    for v in (prima, dopo):
        assert "11:53" in v["segno"]["aiuto"], v["segno"]["aiuto"]
        assert "11:53" in v["badge"]["aiuto"], v["badge"]["aiuto"]
        assert "11:53" in v["lavorazione"]["stato_riquadro"], v["lavorazione"]["stato_riquadro"]


def test_finding_3_chiuso_la_voce_capita_dice_l_ho_capito_come_prima(mattina):
    ""

    frasi = []
    for nome in ("M6", "M6bis", "M7"):
        b = mattina.leggi(nome)
        v = _per_id(b)["Finto100000"]
        frasi.append(v["lavorazione"]["stato_riquadro"])
        assert v["segno"]["parola"] == "L'ho capito" and v["badge"]["parola"] == "L'ho capito", nome
    assert len(set(frasi)) == 1 and frasi[0].startswith("L'ho capito") and "12:15" in frasi[0], (
        frasi
    )
    assert b["testa"]["frase"].startswith("Ho capito 8 reel")


def test_finding_4_chiuso_la_riga_dell_app_installata_conta_i_reel_da_scaricare(mattina):
    assert (
        "3 reel li sto scaricando, appena scaricati li capisco da solo"
        in mattina.leggi("M2")["ritmo"]["righe"]
    )
    assert not any("sto scaricando" in r for r in mattina.leggi("M3")["ritmo"]["righe"])


def test_finding_5_chiuso_una_voce_sola_capita_la_testa_dice_ho_capito(mattina):
    ""
    frase = mattina.leggi("M12")["testa"]["frase"]
    assert frase.startswith("Ho capito 1 reel, ") and "Sto capendo" not in frase, frase





@pytest.mark.parametrize("nome", ["M0", "M2", "M7", "M13"])
def test_finding_6_chiuso_nessun_segnaposto_a_vista(mattina, nome):
    ""
    b = mattina.leggi(nome)
    rotte = [f for f in _testi_della_bacheca(b) if re.search(r"\{[a-z_]+\}", f)]
    assert not rotte, rotte
    adesso = next(d for d in b["testa"]["dettagli"] if d["titolo"] == "Adesso")
    assert any("ogni 10 minuti" in r for r in adesso["righe"]), adesso


def test_la_testa_non_supera_70_caratteri_in_nessun_momento(mattina):
    lunghe = {nome: f for nome in MOMENTI if len(f := mattina.leggi(nome)["testa"]["frase"]) > 70}
    assert not lunghe, lunghe


def test_osservazione_11_chiusa_i_fermi_per_errore_dicono_come_ripartono(mattina):
    ""

    b = mattina.leggi("M1")
    testi = _testi_della_bacheca(b)
    assert not any("quando l'ho sistemato" in f for f in testi), testi

    righe = [
        r for r in b["ritmo"]["righe"] if r.startswith("4 post LinkedIn fermi per un mio errore")
    ]
    assert len(righe) == 1, b["ritmo"]["righe"]
    v = _per_id(b)[LI_COL_SI[0]]
    assert v["segno"]["tipo"] == "fermo" and v["segno"]["parola"] == "Fermo per un mio errore", v[
        "segno"
    ]
