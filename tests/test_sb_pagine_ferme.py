""







from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys

import pytest
from sb_pagine_finte import MOTORE, ambiente, carica, prepara, riga, scrivi_registro

ORA = datetime.datetime(2026, 12, 15, 4, 0, tzinfo=datetime.UTC)
VECCHIA = "2026-11-10T10:00:00Z"
RECENTE = "2026-12-14T10:00:00Z"


def _progetto(pid, codice, nome, stato, parola, visibile=True):
    return {
        "id": pid,
        "codice": codice,
        "nome": nome,
        "stato": stato,
        "parola": parola,
        "visibile": visibile,
    }


FERMO = _progetto("p1", "ALT-1", "Progetto finto uno", "fermo", "fermo da 20 giorni")
IN_CORSO = _progetto("p2", "ALT-2", "Progetto finto due", "corso", "al lavoro")
CHIUSO = _progetto("p3", "ALT-3", "Progetto finto tre", "chiuso", "chiuso, fatto")
RISERVATO = _progetto("p4", "", "Nome riservato finto", "fermo", "fermo", visibile=False)
IN_PAUSA = _progetto("p5", "ALT-5", "Progetto finto cinque", "pausa", "in pausa")

PAGINE = [
    ("a", "Pagina sola senza progetto", VECCHIA, []),
    ("b", "Pagina del progetto fermo", VECCHIA, [FERMO]),
    ("c", "Pagina del progetto vivo", VECCHIA, [IN_CORSO, FERMO]),
    ("d", "Pagina di ieri", RECENTE, []),
    ("e", "Pagina da chiudere", VECCHIA, []),
    ("f", "Pagina solo riservata", VECCHIA, [RISERVATO]),
    ("g", "Pagina senza progetto apposta", VECCHIA, []),
    ("h", "Pagina del progetto chiuso", VECCHIA, [CHIUSO]),
    ("i", "Pagina con una proposta", VECCHIA, []),
    ("k", "Pagina del progetto in pausa", VECCHIA, [IN_PAUSA, RISERVATO]),
]


def _legami():
    out = {}
    for pid, _t, _q, progetti in PAGINE:
        if progetti:
            out[f"https://claude.ai/artifact/{pid}"] = list(progetti)
    return out, {"soglia_giorni": 7, "ora": ORA}


@pytest.fixture
def m(tmp_path, monkeypatch):
    mod = carica(tmp_path, monkeypatch)
    scrivi_registro(mod, [riga(pid, titolo, quando) for pid, titolo, quando, _p in PAGINE])
    monkeypatch.setattr(mod, "_progetti_delle_pagine", _legami)
    return mod


def _ferme(m):
    return m.ferme(progetti_di=_legami, ora=ORA)


def test_ogni_pagina_sta_in_una_voce_sola_e_il_conto_torna(m):
    assert m.esegui(["chiudi", "e", "mandata a un fornitore"])["esito"]["ok"] is True
    assert m.esegui(["nessun-progetto", "g"])["esito"]["ok"] is True
    f = _ferme(m)
    assert f["denominatore"] == len(PAGINE)
    assert sum(f["conti"].values()) == f["denominatore"]
    assert f["conti"] == {
        "chiuse": 1,
        "nessun_progetto": 1,
        "recenti": 1,
        "col_progetto_in_corso": 1,
        "col_progetto_chiuso": 1,
        "solo_riservati": 1,
        "senza_progetto": 2,
        "col_progetto_fermo": 2,
    }
    assert {x["id"] for x in f["senza"]} == {"a", "i"}
    assert {x["id"] for x in f["progetto_fermo"]} == {"b", "k"}
    assert set(f["per_pagina"]) == {"a", "i", "b", "k"}


def test_col_progetto_fermo_dice_codice_nome_e_stato(m):
    f = _ferme(m)
    b = next(x for x in f["progetto_fermo"] if x["id"] == "b")
    assert b["riga"] == "ALT-1 Progetto finto uno · fermo da 20 giorni"
    assert b["progetti"][0]["codice"] == "ALT-1" and b["giorni"] >= 30
    assert f["per_pagina"]["b"] == {
        "parte": "progetto_fermo",
        "riga": b["riga"],
        "giorni": b["giorni"],
    }


def test_un_progetto_riservato_non_esce_mai_per_nome(m):
    testo = json.dumps(_ferme(m), ensure_ascii=False)
    assert "Nome riservato finto" not in testo and "p4" not in testo
    k = next(x for x in _ferme(m)["progetto_fermo"] if x["id"] == "k")
    assert [x["id"] for x in k["progetti"]] == ["p5"]


def test_una_pagina_chiusa_non_compare_e_riaperta_torna(m):
    m.esegui(["chiudi", "a", "di servizio"])
    f = _ferme(m)
    assert "a" not in f["per_pagina"] and f["conti"]["chiuse"] == 1
    voce = m._scelte_famiglia(m._leggi_scelte()[0], ["a"])
    assert voce["chiusa"] is True and voce["chiusa_perche"] == "di servizio"
    m.esegui(["riapri", "a"])
    assert "a" in _ferme(m)["per_pagina"]


def test_la_proposta_si_vede_nella_riga_della_pagina_senza_progetto(m):
    out = m.esegui(
        ["proponi", "i", "ALT-9 Progetto proposto", "stesso tema del titolo", "titolo della pagina"]
    )
    assert out["esito"]["ok"] is True
    i = next(x for x in _ferme(m)["senza"] if x["id"] == "i")
    assert i["proposta"]["verso"] == "ALT-9 Progetto proposto"
    assert i["proposta"]["perche"] == "stesso tema del titolo"
    assert i["riga"] == "Si potrebbe legare a ALT-9 Progetto proposto"

    p = {x["id"]: x for x in out["pagine"]}
    assert p["i"]["proposta"]["verso"] == "ALT-9 Progetto proposto"
    assert p["a"]["chiusa"] is False and p["a"]["nessun_progetto"] is False


def test_una_proposta_senza_progetto_o_un_perche_su_due_righe_non_scrive(m):
    assert m.esegui(["proponi", "i"])["esito"]["ok"] is False
    assert m.esegui(["chiudi", "a", "prima riga\nseconda riga"])["esito"]["ok"] is False
    assert m.esegui(["chiudi", "a", "x" * 201])["esito"]["ok"] is False
    assert not os.path.exists(m.SCELTE)


def test_il_gesto_ferme_torna_l_elenco_con_le_ferme_e_non_scrive(m):
    out = m.esegui(["ferme"])
    assert out["esito"]["ok"] is True
    assert out["ferme"]["denominatore"] == len(PAGINE)
    assert out["pagine"] and not os.path.exists(m.SCELTE)


def test_la_soglia_sposta_le_pagine_fra_recenti_e_ferme(m):
    assert m.ferme(soglia_giorni=60, progetti_di=_legami, ora=ORA)["conti"]["recenti"] == len(
        PAGINE
    )


def test_il_file_delle_scelte_nasce_solo_nella_cartella_della_prova(m, tmp_path):
    m.esegui(["chiudi", "e"])
    assert os.path.realpath(m.SCELTE).startswith(os.path.realpath(str(tmp_path)))
    assert ".sbk-data" not in m.SCELTE


@pytest.fixture
def env(tmp_path):
    prepara(str(tmp_path))
    e = {**os.environ, **ambiente(str(tmp_path)), "PYTHONDONTWRITEBYTECODE": "1"}
    with open(os.path.join(e["SB_PAGINE_BASE"], "registro.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(riga("a", "Pagina finta", VECCHIA), ensure_ascii=False) + "\n")
    return e


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_le_parole_nuove_nelle_due_lingue_senza_due_punti_ne_lineette(env, lingua):
    out = subprocess.run(
        [sys.executable, MOTORE, "gesto", "chiudi", "a", "una prova"],
        env={**env, "SB_LINGUA": lingua},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert out.returncode == 0, out.stderr
    d = json.loads(out.stdout)
    assert d["esito"]["ok"] is True
    nuove = (
        "ferme",
        "ferme_n",
        "aiuto_ferme",
        "parte_senza",
        "parte_fermo",
        "ferme_in_lettura",
        "ferme_non_lette",
        "nessuna_ferma",
        "ferma_altri",
        "proposta_riga",
        "chiudi_pagina",
        "riapri_pagina",
        "nessun_progetto_pagina",
        "chiusa_riga",
        "senza_apposta_riga",
        "aiuto_chiusa",
        "perche_non_valido",
        "proposta_non_valida",
    )
    for k in nuove:
        t = d["testi"][k]
        assert t and ":" not in t and "—" not in t and " - " not in t, (k, t)
    assert (d["testi"]["ferme"] == "Stalled") is (lingua == "en")
    assert d["pagine"][0]["chiusa"] is True
