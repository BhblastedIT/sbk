""









from __future__ import annotations

import ast
import importlib.util
import json
import re
import sys
import time
import types
from pathlib import Path

import pytest
import titolare as _titolare  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
AZIONI = ROOT / "tools" / "secondbrain" / "sb_inspiration_azioni.py"


@pytest.fixture
def az(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_INSPIRATION_RADICE", str(tmp_path))
    (tmp_path / "archivio").mkdir()
    spec = importlib.util.spec_from_file_location(f"azioni_lucchetto_{time.time_ns()}", AZIONI)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _archivio_finto():
    ""
    di_legge = {"d1"}
    chiamate = []

    def chiudi_domanda_superata(r, ident, perche, da):
        d = next((x for x in r["lavorazione"]["domande"] if x["id"] == ident), None)
        if d is None or d["chiusa"] or ident in di_legge:
            return None
        d["chiusa"] = True
        return d

    def domanda_trattenuta(r, ident):
        d = next((x for x in r["lavorazione"]["domande"] if x["id"] == ident), None)
        return d is not None and not d["chiusa"] and ident in di_legge

    def aggiungi_domanda(
        r,
        testo,
        serve_per="",
        fase="",
        da="",
        origine="",
        passo="",
        policy=False,
        fonte_norma="",
        sostituisce="",
    ):
        chiamate.append({"testo": testo, "sostituisce": sostituisce, "policy": policy})
        d = {"id": f"d{len(r['lavorazione']['domande']) + 1}", "testo": testo, "chiusa": False}
        if sostituisce:
            d["sostituisce"] = sostituisce
        r["lavorazione"]["domande"].append(d)
        return d

    a = types.SimpleNamespace(
        chiudi_domanda_superata=chiudi_domanda_superata,
        domanda_trattenuta=domanda_trattenuta,
        aggiungi_domanda=aggiungi_domanda,
    )
    return a, chiamate


def _voce():
    return {
        "id": "V1",
        "pareri": [],
        "lavorazione": {
            "perche": {"confermato": False},
            "domande": [
                {"id": "d1", "testo": "Sui link comprati, quale strada?", "chiusa": False},
                {"id": "d2", "testo": "Per quale progetto?", "chiusa": False},
            ],
        },
    }


def test_le_superate_di_legge_restano_aperte_e_l_esito_le_nomina(az):
    a, _ = _archivio_finto()
    r = _voce()
    out = az._applica_rilettura(
        a,
        r,
        {
            "domande": {
                "superate": [{"id": "d1", "perche": "x"}, {"id": "d2", "perche": "y"}],
                "nuove": [],
            }
        },
    )
    assert out["domande_chiuse"] == ["d2"]
    assert out["domande_trattenute"] == ["d1"]
    assert r["lavorazione"]["domande"][0]["chiusa"] is False


def test_con_un_archivio_senza_lucchetto_nessuna_trattenuta_inventata(az):
    ""
    a, _ = _archivio_finto()
    del a.domanda_trattenuta
    out = az._applica_rilettura(a, _voce(), {"domande": {"superate": [{"id": "d1"}], "nuove": []}})
    assert out["domande_trattenute"] == []


def test_sostituisce_passa_all_archivio_solo_se_lo_prende(az):
    a, chiamate = _archivio_finto()
    r = _voce()
    out = az._applica_rilettura(
        a,
        r,
        {
            "domande": {
                "superate": [],
                "nuove": [
                    {"testo": "Quale strada scegli adesso?", "policy": True, "sostituisce": "d1"}
                ],
            }
        },
    )
    assert out["domande_nuove"] == 1
    assert chiamate[-1]["sostituisce"] == "d1" and chiamate[-1]["policy"] is True
    assert r["lavorazione"]["domande"][-1]["sostituisce"] == "d1"
    assert r["lavorazione"]["domande"][0]["chiusa"] is False


    def vecchia(
        r, testo, serve_per="", fase="", da="", origine="", passo="", policy=False, fonte_norma=""
    ):
        r["lavorazione"]["domande"].append({"id": "d9", "testo": testo, "chiusa": False})
        return r["lavorazione"]["domande"][-1]

    a.aggiungi_domanda = vecchia
    out = az._applica_rilettura(
        a, r, {"domande": {"superate": [], "nuove": [{"testo": "Altra?", "sostituisce": "d1"}]}}
    )
    assert out["domande_nuove"] == 1 and "sostituisce" not in r["lavorazione"]["domande"][-1]


def test_il_motore_non_mette_mai_una_domanda_chiusa():
    ""


    albero = ast.parse(AZIONI.read_text(encoding="utf-8"))
    presi = []
    for n in ast.walk(albero):
        if (
            isinstance(n, ast.Call)
            and getattr(n.func, "attr", getattr(n.func, "id", "")) != "apri_sessione"
        ):
            presi += [n.lineno for k in n.keywords if k.arg == "chiusa"]
        if isinstance(n, ast.Assign):
            presi += [
                n.lineno
                for t in n.targets
                if isinstance(t, ast.Subscript) and getattr(t.slice, "value", None) == "chiusa"
            ]
        if isinstance(n, ast.Dict):
            presi += [
                n.lineno
                for k, v in zip(n.keys, n.values, strict=False)
                if getattr(k, "value", None) == "chiusa"
                and isinstance(v, ast.Constant)
                and v.value is True
            ]
    assert presi == []




BACHECA = ROOT / "tools" / "secondbrain" / "sb_inspiration.py"


def _terminale() -> str:
    ""

    spec = importlib.util.spec_from_file_location(
        "sb_nomi_edizione_lucchetto", ROOT / "tools" / "secondbrain" / "sb_nomi_edizione.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return str(getattr(m, "TERMINALE", "") or "terminale")


_TERMINALE = _terminale()

TRATTENUTE = (
    "La rilettura dava per superata una domanda di legge. Resta aperta finché non rispondi tu.",
    f"L'agente in {_TERMINALE} ha ritirato una domanda di legge. Resta aperta finché non rispondi tu.",
    f"L'agente in {_TERMINALE} ha chiuso una domanda di legge senza le tue parole. Resta aperta finché non rispondi tu.",
    "Il contenuto ora si vede. La domanda di legge resta aperta finché non rispondi tu.",
)
ID = re.compile(r"\b[ds]\d+\b")


@pytest.fixture
def bacheca(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_INSPIRATION_RADICE", str(tmp_path))
    monkeypatch.setitem(sys.modules, "sb_inspiration_azioni", None)
    (tmp_path / "archivio" / "pagina").mkdir(parents=True)
    spec = importlib.util.spec_from_file_location(f"bacheca_lucchetto_{time.time_ns()}", BACHECA)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.cartella = tmp_path
    return m


def _storia_a_vista(m, righe):
    ""
    v = {
        "id": "V1",
        "tipo": "video",
        "piattaforma": "instagram",
        "url": "https://www.instagram.com/reel/V1/",
        "titolo": "Titolo",
        "cattura": {"quando": "2026-11-20T10:00:00"},
        "stato": "da decidere",
        "parte": "capiti",
        "fase": "perche",
        "tocca": "te",
        "domande": [],
        "domande_owner": [],
        "a_parte": {"si": False},
        "attivita": {"agente": {}},
        "lavorazione": {"perche": {"testo": "x", "quando": "2026-11-20T10:00:00"}},
        "storia": [{"quando": f"2026-11-22T07:00:{i:02d}", "cosa": c} for i, c in enumerate(righe)],
    }
    (m.cartella / "archivio" / "pagina" / "inspiration.json").write_text(
        json.dumps({"formato": "inspiration-export", "versione": 1, "voci": [v], "domande": []})
    )
    s = m.stato()
    voce = next(x for x in s["voci"] + s["a_parte"] if x["id"] == "V1")
    return [x["cosa"] for x in voce["dettaglio"]["storia"]]


def test_le_righe_delle_domande_di_legge_trattenute_si_leggono_come_sono(bacheca):
    vista = _storia_a_vista(
        bacheca, [*TRATTENUTE, "rilettura fatto, una domanda di legge resta aperta"]
    )
    for t in TRATTENUTE:
        assert t in vista
    assert any(x.endswith(", una domanda di legge resta aperta") for x in vista)


def test_a_vista_nessun_id_di_domanda_ne_dn_ne_sn(bacheca):
    ""
    righe = [
        f"risposta {_titolare.T.it.di} alla domanda s1",
        f"risposta {_titolare.T.it.di} alla domanda d2 (a voce, da trascrivere)",
        f"la domanda s2 è chiusa con le parole {_titolare.T.it.di}",
        "la domanda s1 resta aperta, audio da verificare",
        "la domanda s3 non serve più, la tua risposta dice altro",
        f"{_titolare.T.it.Nome} ha tolto la risposta a s1, la domanda torna aperta",
        f"risposta {_titolare.T.it.di} a 2 domande insieme (d1, s2)",
        "la domanda d4 non serve più, la tua risposta l'ha superata",
    ]
    vista = _storia_a_vista(bacheca, righe)
    assert vista and not [x for x in vista if ID.search(x)]
    assert (
        bacheca._storia_parole(f"risposta {_titolare.T.it.di} alla domanda s1")
        == "Hai risposto a una domanda"
    )
    assert (
        bacheca._storia_parole(f"la domanda s2 è chiusa con le parole {_titolare.T.it.di}")
        == "Hai risposto a una domanda"
    )
