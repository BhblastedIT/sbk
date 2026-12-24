""







from __future__ import annotations

import importlib.util
import json
import os

import pytest
from sb_pagine_finte import CASA, DATI, carica, in_inglese, per_id, riga, scrivi_registro


@pytest.fixture
def m(tmp_path, monkeypatch):
    return carica(tmp_path, monkeypatch)


def test_il_modulo_e_quello_della_copia(m):
    assert os.path.dirname(m.__file__).endswith(os.path.join("tools", "secondbrain"))
    assert m.SCELTE_DIR.startswith(str(os.path.dirname(m.BASE)))
    assert m.ORGANIZZAZIONI.endswith("organizzazioni.json")


def test_il_percorso_di_una_versione_vecchia_vince_sulla_cartella(m):
    vers = [
        {
            "n": 1,
            "quando": "2026-11-20T10:00:00Z",
            "sessione": "s1",
            "cwd": f"{CASA}/Projects/acme-app",
            "principale": f"{DATI}/work/demo-holding/bilancio-2026/pagina.html",
            "files": {},
        },
        {
            "n": 2,
            "quando": "2026-11-21T10:00:00Z",
            "sessione": "s1",
            "cwd": f"{CASA}/Projects/acme-app",
            "principale": "/private/tmp/claude-501/x/scratchpad/pagina.html",
            "files": {},
        },
    ]
    scrivi_registro(m, [riga("a", "Bilancio", "2026-11-21T10:00:00Z", versioni=vers)])
    p = per_id(m.stato())["a"]
    assert (p["organizzazione"], p["progetto_posto"], p["posto_da"]) == (
        "demo-holding",
        "bilancio-2026",
        "percorso",
    )
    assert p["nome_organizzazione"] == "Demo Holding"
    assert p["nome_progetto"] == "Bilancio 2026"


def test_la_stessa_sessione_da_il_posto(m):
    scrivi_registro(
        m,
        [
            riga("a", "Con posto", principale=f"{DATI}/docs/acme/prezzi/a.html", sessione="s7"),
            riga("b", "Senza posto", principale="/private/tmp/claude-501/s/b.html", sessione="s7"),
        ],
    )
    p = per_id(m.stato())["b"]
    assert (p["organizzazione"], p["progetto_posto"], p["posto_da"]) == (
        "acme",
        "prezzi",
        "sessione",
    )


def test_la_cartella_che_sb_place_conosce_da_il_posto(m):
    scrivi_registro(
        m,
        [
            riga(
                "a",
                "Dal repo",
                principale=f"{CASA}/Projects/acme-app/x.html",
                cwd=f"{CASA}/Projects/acme-app",
            )
        ],
    )
    p = per_id(m.stato())["a"]
    assert (p["organizzazione"], p["progetto_posto"], p["posto_da"]) == (
        "acme",
        "acme-app",
        "cartella",
    )
    assert p["nome_progetto"] == "Acme app"


def test_la_cartella_sbk_non_da_mai_un_posto(m):
    scrivi_registro(
        m,
        [
            riga(
                "a",
                "Da SBK",
                principale=f"{CASA}/Projects/SBK/x.html",
                cwd=f"{CASA}/Projects/SBK",
            ),
            riga(
                "b",
                "Da una copia",
                principale=f"{CASA}/Projects/.worktrees/SBK/r/x.html",
                cwd=f"{CASA}/Projects/.worktrees/SBK/r",
            ),
        ],
    )
    s = per_id(m.stato())
    assert s["a"]["organizzazione"] == "" and s["b"]["organizzazione"] == ""
    assert s["a"]["posto_perche"] == "altro"
    assert s["a"]["posto_frase"] == m.TESTI["posto_altro"]


def test_senza_posto_il_perche(m):
    scrivi_registro(
        m,
        [
            riga("g", "Solo galleria", versioni=[]),
            riga("t", "Di passaggio", principale="/private/tmp/claude-501/s/t.html", sessione="s9"),
        ],
    )
    s = per_id(m.stato())
    assert (
        s["g"]["posto_perche"] == "galleria" and s["g"]["posto_frase"] == m.TESTI["posto_galleria"]
    )
    assert (
        s["t"]["posto_perche"] == "passaggio"
        and s["t"]["posto_frase"] == m.TESTI["posto_passaggio"]
    )


def test_il_registro_di_sb_place_assente_non_ferma_niente(tmp_path, monkeypatch):
    m = carica(tmp_path, monkeypatch, organizzazioni=None)
    scrivi_registro(m, [riga("a", "Pagina", principale=f"{DATI}/work/acme/prezzi/a.html")])
    s = m.stato()
    p = per_id(s)["a"]
    assert p["organizzazione"] == "" and p["nome_organizzazione"] == ""
    assert s["organizzazioni"] == []
    with open(m.ERRORI, encoding="utf-8") as fh:
        assert "organizzazioni illeggibile" in fh.read()


def test_senza_la_variabile_il_registro_e_quello_di_sb_place(tmp_path, monkeypatch):
    ""


    m = carica(tmp_path, monkeypatch)
    monkeypatch.delenv("SB_PAGINE_ORGANIZZAZIONI")
    spec = importlib.util.spec_from_file_location("sb_pagine_predefinito", m.__file__)
    vero = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vero)
    import dati_propri

    assert str(dati_propri.percorso("sb_place_registry.json")) == vero.ORGANIZZAZIONI
    if not os.path.isfile(vero.ORGANIZZAZIONI):
        pytest.skip("the places registry is not in the own data of this tree")
    nomi, _ = vero._organizzazioni()
    assert nomi, "no organization comes out of the default registry"
    errori = ""
    if os.path.exists(vero.ERRORI):
        with open(vero.ERRORI, encoding="utf-8") as fh:
            errori = fh.read()
    assert "organizzazioni illeggibile" not in errori


def test_uno_slug_che_sb_place_non_conosce_non_va_a_vista(m):
    scrivi_registro(m, [riga("a", "Pagina", principale=f"{DATI}/work/sconosciuta/prezzi/a.html")])
    assert per_id(m.stato())["a"]["organizzazione"] == ""


def test_i_nomi_di_partenza_e_mai_il_secondo_nome(m, monkeypatch):
    scrivi_registro(
        m,
        [
            riga("v", "V", principale=f"{DATI}/work/alfa-beta/blog/v.html"),
            riga("b", "B", principale=f"{DATI}/work/example-corp/team/b.html"),
            riga("p", "P", principale=f"{DATI}/work/personal/casa/p.html"),
        ],
    )
    in_inglese(m, monkeypatch)
    s = per_id(m.stato())
    assert s["v"]["nome_organizzazione"] == "Alfa"
    assert s["b"]["nome_organizzazione"] == "Example Corp"
    assert s["p"]["nome_organizzazione"] == "Personal"
    in_inglese(m, monkeypatch, False)
    assert per_id(m.stato())["p"]["nome_organizzazione"] == "Personale"


def test_il_file_dei_nomi_vince(m):
    os.makedirs(m.SCELTE_DIR, exist_ok=True)
    with open(m.NOMI_POSTI, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "organizzazioni": {"acme": {"it": "Acme srl", "en": "Acme Inc"}},
                "progetti": {"acme/prezzi": "Listino"},
            },
            fh,
        )
    scrivi_registro(m, [riga("a", "A", principale=f"{DATI}/work/acme/prezzi/a.html")])
    p = per_id(m.stato())["a"]
    assert p["nome_organizzazione"] in ("Acme srl", "Acme Inc")
    assert p["nome_progetto"] == "Listino"


def test_le_organizzazioni_coi_progetti_in_ordine_e_coi_conti(m):
    scrivi_registro(
        m,
        [
            riga("a", "A", "2026-11-01T10:00:00Z", principale=f"{DATI}/work/acme/prezzi/a.html"),
            riga("b", "B", "2026-11-02T10:00:00Z", principale=f"{DATI}/work/acme/prezzi/b.html"),
            riga(
                "c", "C", "2026-11-28T10:00:00Z", principale=f"{DATI}/work/acme/onboarding/c.html"
            ),
            riga(
                "d",
                "D",
                "2026-11-30T10:00:00Z",
                principale=f"{DATI}/work/demo-holding/bilancio/d.html",
            ),
            riga(
                "e",
                "E",
                "2026-11-29T10:00:00Z",
                principale="/private/tmp/claude-501/s/e.html",
                sessione="s0",
            ),
        ],
    )
    orgs = m.stato()["organizzazioni"]
    assert [o["id"] for o in orgs] == ["demo-holding", "acme"]
    acme = orgs[1]
    assert acme["pagine"] == 3 and acme["nome"] == "Acme"
    assert [(p["id"], p["pagine"]) for p in acme["progetti"]] == [
        ("onboarding", 1),
        ("prezzi", 2),
    ]


def test_la_riga_col_posto_davanti(m):
    scrivi_registro(
        m,
        [
            riga("a", "A", principale=f"{DATI}/work/acme/prezzi/a.html"),
            riga(
                "b",
                "B",
                principale="/private/tmp/claude-501/s/b.html",
                sessione="s-sola",
                conversazione="Conversazione finta",
            ),
        ],
    )
    s = per_id(m.stato())
    assert s["a"]["riga_con_posto"].startswith("Acme › Prezzi")

    assert s["b"]["riga_con_posto"].startswith("Conversazione finta")
    assert s["b"]["riga"].startswith("Conversazione finta")
