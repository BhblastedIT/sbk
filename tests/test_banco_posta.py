""







import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
BANCO = RADICE / "tools" / "secondbrain" / "banco"
SCRIPT = BANCO / "fa_posta_banco.py"
STATI = (
    "a-posto",
    "da-portare",
    "arrivo",
    "prima-volta",
    "nuovi",
    "mittenti",
    "regole",
    "non-letta",
)
LINGUE = ("en", "it")


ITALIANE = (
    "della",
    "delle",
    "sono",
    "giorni",
    "giorno",
    "oggi",
    "ieri",
    "alle",
    "mittenti",
    "mittente",
    "regole",
    "posta",
    "casella",
    "caselle",
    "lette",
    "letta",
    "aspettano",
    "nessun",
    "nessuna",
    "tutte",
    "anche",
    "perché",
    "più",
    "da portare",
    "in arrivo",
)

IDENTIFICATORE = re.compile(r"[\w]+(?:[.@:/_\-][\w]+)+")

SEGNAPOSTO = re.compile(r"\{\w+\}")
INDIRIZZO = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")


def _leggi(percorso: Path):
    return json.loads(percorso.read_text(encoding="utf-8"))


def _forma(x):
    ""
    if isinstance(x, dict):
        return {k: _forma(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_forma(x[0])] if x else []
    return None



CAMPI_ID = {
    "id",
    "arg",
    "tipo",
    "tono",
    "categoria",
    "proposta",
    "casella",
    "mittente",
    "simbolo",
    "colore",
}


def _testi(x):
    ""
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in CAMPI_ID:
                yield from _testi(v)
    elif isinstance(x, list):
        for v in x:
            yield from _testi(v)
    elif isinstance(x, str):
        yield x


@pytest.fixture(scope="module")
def rifatti(tmp_path_factory):
    ""
    uscita = tmp_path_factory.mktemp("banco-posta")
    r = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), str(uscita)],
        capture_output=True,
        text=True,
        timeout=600,
        cwd=RADICE,




        env={**os.environ, "TZ": "UTC"},
        check=False,
    )
    assert r.returncode == 0, (r.stdout[-1500:], r.stderr[-1500:])
    return uscita


@pytest.mark.parametrize("lingua", LINGUE)
@pytest.mark.parametrize("stato", STATI)
def test_il_file_del_repo_e_quello_che_lo_script_rifa(rifatti, stato, lingua):
    nome = f"posta-{stato}.{lingua}.json"
    assert (BANCO / nome).is_file(), nome
    assert _forma(_leggi(BANCO / nome)) == _forma(_leggi(rifatti / nome))

    assert _leggi(BANCO / nome) == _leggi(rifatti / nome)


def test_nella_cartella_ci_sono_solo_gli_stati_attesi():
    trovati = sorted(p.name for p in BANCO.glob("posta-*.json"))
    assert trovati == sorted(f"posta-{s}.{lingua}.json" for s in STATI for lingua in LINGUE)


@pytest.mark.parametrize("lingua", LINGUE)
@pytest.mark.parametrize("stato", STATI)
def test_i_campi_nuovi_della_pagina_ci_sono(stato, lingua):
    d = _leggi(BANCO / f"posta-{stato}.{lingua}.json")
    p = d["posta"]
    assert p["ok"] is True
    assert p["tono"] in ("neutro", "attenzione")
    assert [t["id"] for t in p["tessere"]] == ["regole"]
    for c in p["caselle"]:
        for cat in c["per_categoria"]:
            assert cat["etichetta"] and "mail_90gg" in cat
    if stato == "non-letta":
        assert "conto" not in d
        return
    c = d["conto"]
    assert [t["id"] for t in c["tessere"]] == ["in_arrivo", "oltre_un_mese", "nuovi"]
    for t in p["tessere"] + c["tessere"]:
        assert t["tono"] in ("neutro", "attenzione", "errore")
        assert set(t) >= {"id", "titolo", "valore", "nota", "tono", "azione"}
    assert len(c["serie"]["giorni"]) == 30
    for casella in c["caselle"]:
        assert {"recenti", "da_decidere"} <= set(casella)


def test_gli_stati_dicono_quello_che_promettono():
    def d(stato):
        return _leggi(BANCO / f"posta-{stato}.en.json")

    a = d("a-posto")

    assert [c["nome"] for c in a["posta"]["caselle"]] == [
        "mailbox-one",
        "mailbox-two",
        "mailbox-three",
        "mailbox-four",
        "mailbox-five",
    ]
    it = _leggi(BANCO / "posta-a-posto.it.json")
    assert [c["nome"] for c in it["posta"]["caselle"]] == [
        "casella-uno",
        "casella-due",
        "casella-tre",
        "casella-quattro",
        "casella-cinque",
    ]
    assert a["posta"]["tono"] == "neutro" and a["posta"]["da_fare"] == 0
    assert a["conto"]["totale"] == 700 and len(a["conto"]["nuovi"]) == 186
    assert a["conto"]["serie"]["giorni_letti"] == 24 and a["conto"]["serie"]["frase_buchi"]
    p = d("da-portare")
    assert p["posta"]["da_fare"] == 3 and p["posta"]["da_guardare"] == 1
    assert p["posta"]["tono"] == "attenzione"
    assert sum(1 for c in p["conto"]["caselle"] if not c["letta"]) == 1

    assert p["conto"]["frase"] == "560 emails in the inbox of 4 of 5 mailboxes, 1 didn't answer."
    r = d("arrivo")
    assert r["conto"]["serie"]["giorni_letti"] == 30 and not r["conto"]["serie"]["frase_buchi"]
    assert sum(1 for c in r["conto"]["caselle"] if c["in_arrivo"] == 0) == 1
    assert d("prima-volta")["conto"]["serie"]["frase_vuota"]
    assert len(d("nuovi")["conto"]["nuovi"]) == 70
    m = d("mittenti")["posta"]["mittenti"]
    assert sum(1 for x in m if x["casella"] == m[0]["casella"]) == 200
    storia = d("regole")["posta"]["storia"]
    assert len(storia) == 8
    assert not any("firme" in s["frase"].lower() for s in storia)


@pytest.mark.parametrize("stato", STATI)
def test_l_inglese_non_ha_parole_italiane(stato):
    for testo in _testi(_leggi(BANCO / f"posta-{stato}.en.json")):
        pulito = IDENTIFICATORE.sub(" ", SEGNAPOSTO.sub(" ", testo))
        for parola in ITALIANE:
            assert not re.search(rf"\b{re.escape(parola)}\b", pulito, re.I), (parola, testo)


@pytest.mark.parametrize("stato", STATI)
def test_l_inglese_non_ha_le_caselle_italiane(stato):
    ""

    testo = (BANCO / f"posta-{stato}.en.json").read_text(encoding="utf-8")
    assert testo.count("casella-") == 0


SWIFT = RADICE / "tools" / "secondbrain" / "app" / "Sources" / "SecondBrain"


def problemi_verdetto_216(pagina: str, dashboard: str) -> list[str]:
    ""


    fuori = []
    if 'arrivoNonLetto ? posta.t("conto_non_letto") : posta.verdetto' not in pagina:
        fuori.append("il verdetto non dice la posta non letta")
    if "arrivoNonLetto ? [RigaVerdetto(testo: posta.verdetto)] + righe : righe" not in pagina:
        fuori.append("la frase delle regole non scende sotto")
    if "let alPosto = nonLetta && posta.tonoVerdetto == Tono.neutro.rawValue" not in dashboard:
        fuori.append("la Dashboard non sceglie il verdetto della posta non letta")
    if "arrivoNonLetto: alPosto" not in dashboard or "if nonLetta, !alPosto {" not in dashboard:
        fuori.append("la Dashboard ripete la riga arancio accanto al verdetto")
    return fuori


def test_il_verdetto_della_216_dice_la_posta_non_letta():
    pagina = (SWIFT / "PaginaPosta.swift").read_text(encoding="utf-8")
    dashboard = (SWIFT / "PostaDashboard.swift").read_text(encoding="utf-8")
    assert problemi_verdetto_216(pagina, dashboard) == []


@pytest.mark.parametrize("stato", STATI)
def test_l_inglese_non_ha_gli_indirizzi_italiani(stato):
    ""

    testo = (BANCO / f"posta-{stato}.en.json").read_text(encoding="utf-8")
    for parola in (
        "esempio",
        "persona.",
        "conti.n",
        "incontri.n",
        "avvisi.n",
        "codice",
        "Contratto",
    ):
        assert testo.count(parola) == 0, parola
    it = (BANCO / f"posta-{stato}.it.json").read_text(encoding="utf-8")
    assert it.count("example.invalid") == 0


@pytest.mark.parametrize("lingua", LINGUE)
@pytest.mark.parametrize("stato", STATI)
def test_nessun_indirizzo_fuori_dal_dominio_finto(stato, lingua):
    testo = (BANCO / f"posta-{stato}.{lingua}.json").read_text(encoding="utf-8")
    fuori = {a for a in INDIRIZZO.findall(testo) if not a.endswith(".invalid")}
    assert not fuori, sorted(fuori)[:5]
