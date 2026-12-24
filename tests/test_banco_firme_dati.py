""




import json
import re
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]

BANCO = RADICE / "tools" / "secondbrain" / "banco"

STATI = ("pieno", "niente", "docusign-giu")

LINGUE = ("en", "it")

ITALIANE = (
    "contratto",
    "contratti",
    "firma",
    "firmare",
    "firmano",
    "mandato",
    "aspetta",
    "arrivato",
    "giorni",
    "giorno",
    "oggi",
    "ieri",
    "alle",
    "della",
    "sono",
    "nessun",
    "persona",
    "prova",
    "perché",
    "tocca",
)

CAMPI_ID = {"id", "arg", "tipo", "tono", "link"}

SEGNAPOSTO = re.compile(r"\{\w+\}")

IDENTIFICATORE = re.compile(r"[\w]+(?:[.@:/_\-][\w]+)+")

INDIRIZZO = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")


def _leggi(percorso: Path):
    return json.loads(percorso.read_text(encoding="utf-8"))


def _testi(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in CAMPI_ID:
                yield from _testi(v)
    elif isinstance(x, list):
        for v in x:
            yield from _testi(v)
    elif isinstance(x, str):
        yield x


def test_nella_cartella_ci_sono_solo_gli_stati_attesi():
    trovati = sorted(p.name for p in BANCO.glob("firme-*.json"))
    assert trovati == sorted(f"firme-{s}.{lingua}.json" for s in STATI for lingua in LINGUE)


@pytest.mark.parametrize("lingua", LINGUE)
@pytest.mark.parametrize("stato", STATI)
def test_i_campi_nuovi_della_pagina_ci_sono(stato, lingua):
    d = _leggi(BANCO / f"firme-{stato}.{lingua}.json")
    assert d["ok"] is True and isinstance(d["verdetto"], str)
    assert d["tono"] in ("neutro", "attenzione", "errore")
    assert [t["id"] for t in d["tessere"]] == ["tocca_a_te", "da_altri_account", "dopo_gli_altri"]
    for t in d["tessere"]:
        assert set(t) >= {"id", "titolo", "valore", "nota", "tono", "azione"}
        assert t["azione"] == {"tipo": "gruppo", "arg": t["id"]}
    assert isinstance(d["giorni_max"], int)
    for riga in d["tocca_a_te"] + d["da_altri_account"] + d["dopo_gli_altri"]:
        assert {"giorni", "giorni_frase", "mail_frase"} <= set(riga)


def test_gli_stati_dicono_quello_che_promettono():
    p = _leggi(BANCO / "firme-pieno.en.json")
    assert p["tono"] == "attenzione"
    assert sorted(v["giorni"] for v in p["tocca_a_te"]) == [0, 1, 8, 36]
    assert len(p["dopo_gli_altri"]) == 2 and len(p["esclusi"]) == 2
    assert p["da_altri_account"] == [] and p["giorni_max"] == 36
    n = _leggi(BANCO / "firme-niente.en.json")
    assert n["tono"] == "neutro" and [t["valore"] for t in n["tessere"]] == ["0", "0", "0"]
    g = _leggi(BANCO / "firme-docusign-giu.en.json")
    assert g["tono"] == "errore" and len(g["errori"]) == 1 and len(g["da_altri_account"]) == 1

    t = {x["id"]: x for x in g["tessere"]}
    assert [(t[k]["valore"], t[k]["tono"]) for k in ("tocca_a_te", "dopo_gli_altri")] == [
        ("–", "neutro")
    ] * 2


FIRME_SWIFT = RADICE / "tools/secondbrain/app/Sources/SecondBrain/PaginaFirme.swift"


def problemi_conto_gruppo(testo: str) -> list[str]:
    ""

    fuori = []
    if "TitoloGruppo(titolo: titolo, conteggio: conteggio)" not in testo:
        fuori.append("il titolo del gruppo scrive ancora il numero delle righe")
    i = testo.find("private var conteggio: String")
    corpo = testo[i : testo.find("\n    }\n", i)] if i >= 0 else ""
    if "$0.azione?.arg == gruppo" not in corpo or 'Int(v) == nil { return "" }' not in corpo:
        fuori.append("il conto non guarda la tessera del suo gruppo")
    for chiave in ("toccaATe", "daAltriAccount", "dopoGliAltri"):
        if f"gruppo: GruppoFirme.{chiave})" not in testo:
            fuori.append(f"il gruppo {chiave} non dice la sua chiave")
    return fuori


def test_il_titolo_del_gruppo_non_dice_zero_quando_la_tessera_non_sa():
    assert problemi_conto_gruppo(FIRME_SWIFT.read_text(encoding="utf-8")) == []

    g = _leggi(BANCO / "firme-docusign-giu.en.json")
    t = {x["id"]: x for x in g["tessere"]}
    assert t["tocca_a_te"]["valore"] == "–" and g["tocca_a_te"] == []


def test_il_controllo_del_conto_vede_il_titolo_di_prima():
    prima = 'TitoloGruppo(titolo: titolo, conteggio: "\\(voci.count)")'
    assert "il titolo del gruppo scrive ancora il numero delle righe" in problemi_conto_gruppo(
        prima
    )


def test_i_nomi_finti_stanno_a_meta_frase():
    ""
    for lingua in LINGUE:
        testo = json.dumps(_leggi(BANCO / f"firme-pieno.{lingua}.json"), ensure_ascii=False)
        assert testo.count("Un'altra persona") + testo.count("Another person") == 0
        assert testo.count("Persona B" if lingua == "it" else "Person B") > 0


@pytest.mark.parametrize("stato", STATI)
def test_l_inglese_non_ha_parole_italiane(stato):
    for testo in _testi(_leggi(BANCO / f"firme-{stato}.en.json")):
        pulito = IDENTIFICATORE.sub(" ", SEGNAPOSTO.sub(" ", testo))
        for parola in ITALIANE:
            assert not re.search(rf"\b{re.escape(parola)}\b", pulito, re.I), (parola, testo)


@pytest.mark.parametrize("lingua", LINGUE)
@pytest.mark.parametrize("stato", STATI)
def test_nessun_indirizzo_fuori_dal_dominio_finto(stato, lingua):
    testo = (BANCO / f"firme-{stato}.{lingua}.json").read_text(encoding="utf-8")
    fuori = {a for a in INDIRIZZO.findall(testo) if not a.endswith(".invalid")}
    assert not fuori, sorted(fuori)[:5]
