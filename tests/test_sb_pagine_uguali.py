""






from __future__ import annotations

import os

import pytest
from sb_pagine_finte import CASA, carica, per_id, riga, scrivi_registro


@pytest.fixture
def m(tmp_path, monkeypatch):
    return carica(tmp_path, monkeypatch)


def _copia(m, nome: str, testo: str) -> str:
    os.makedirs(os.path.join(m.BASE, "copie"), exist_ok=True)
    with open(os.path.join(m.BASE, "copie", nome), "w", encoding="utf-8") as fh:
        fh.write(testo)
    return f"copie/{nome}"


def test_stesso_titolo_e_copia_identica_fanno_una_famiglia(m):
    scrivi_registro(
        m,
        [
            riga(
                "a",
                "Listino",
                "2026-12-01T10:00:00Z",
                principale="/private/tmp/claude-501/x/a.html",
                copia=_copia(m, "a.html", "<p>uguale</p>"),
            ),
            riga(
                "b",
                "Listino",
                "2026-12-02T10:00:00Z",
                principale=f"{CASA}/altro/b.html",
                copia=_copia(m, "b.html", "<p>uguale</p>"),
            ),
        ],
    )
    s = per_id(m.stato())
    assert s["a"]["famiglia"] == s["b"]["famiglia"]
    assert [p["capofamiglia"] for p in (s["b"], s["a"])] == [True, False]


def test_stesso_titolo_ma_copia_diversa_restano_due(m):
    scrivi_registro(
        m,
        [
            riga(
                "a",
                "Listino",
                "2026-12-01T10:00:00Z",
                principale="/private/tmp/claude-501/x/a.html",
                copia=_copia(m, "a.html", "<p>prima</p>"),
            ),
            riga(
                "b",
                "Listino",
                "2026-12-02T10:00:00Z",
                principale=f"{CASA}/altro/b.html",
                copia=_copia(m, "b.html", "<p>dopo!</p>"),
            ),
        ],
    )
    s = per_id(m.stato())
    assert s["a"]["famiglia"] == "" and s["b"]["famiglia"] == ""


def test_copia_identica_ma_titolo_diverso_restano_due(m):
    scrivi_registro(
        m,
        [
            riga(
                "a",
                "Listino",
                principale="/private/tmp/claude-501/x/a.html",
                copia=_copia(m, "a.html", "x"),
            ),
            riga("b", "Offerta", principale=f"{CASA}/altro/b.html", copia=_copia(m, "b.html", "x")),
        ],
    )
    s = per_id(m.stato())
    assert s["a"]["famiglia"] == "" and s["b"]["famiglia"] == ""


def test_l_impronta_si_legge_solo_per_le_candidate(m, monkeypatch):
    letti = []
    vera = m._impronta_file
    monkeypatch.setattr(m, "_impronta_file", lambda p: letti.append(os.path.basename(p)) or vera(p))
    scrivi_registro(
        m,
        [
            riga("a", "Listino", principale="/tmp/a.html", copia=_copia(m, "a.html", "uguale")),
            riga("b", "Listino", principale="/tmp/b.html", copia=_copia(m, "b.html", "uguale")),
            riga(
                "c",
                "Listino",
                principale="/tmp/c.html",
                copia=_copia(m, "c.html", "più lunga di tutte"),
            ),
            riga("d", "Altro", principale="/tmp/d.html", copia=_copia(m, "d.html", "uguale")),
        ],
    )
    m.stato()
    assert sorted(letti) == ["a.html", "b.html"]
