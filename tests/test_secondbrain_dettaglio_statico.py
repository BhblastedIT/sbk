""







from __future__ import annotations

import re
from pathlib import Path

SORGENTI = (
    Path(__file__).resolve().parents[1]
    / "tools"
    / "secondbrain"
    / "app"
    / "Sources"
    / "SecondBrain"
)


CHI_PUO_APRIRE = {
    "Panoramica.swift",
    "PaginaFonti.swift",
    "PaginaPipeline.swift",
    "Ricerca.swift",
    "Store.swift",
    "main.swift",
    "ProvaDettaglio.swift",
}


def chi_apre(cartella: Path) -> set[str]:
    return {
        f.name
        for f in cartella.glob("*.swift")
        if re.search(r"\bispettore\s*=\s*true\b", f.read_text())
    }


def test_solo_le_pagine_del_dettaglio_aprono_il_pannello():
    trovati = chi_apre(SORGENTI)
    assert trovati, (
        "no file opens the panel: the property name changed, the test must be updated"
    )
    assert trovati <= CHI_PUO_APRIRE, (
        f"open the panel outside the list: {sorted(trovati - CHI_PUO_APRIRE)}"
    )


def test_la_prova_vede_un_file_nuovo_che_apre_il_pannello(tmp_path):
    (tmp_path / "PaginaSpesa.swift").write_text("func x() { store.ispettore = true }\n")
    (tmp_path / "PaginaFonti.swift").write_text("store.ispettore = true\n")
    (tmp_path / "Altro.swift").write_text("store.ispettore = false\n")
    assert chi_apre(tmp_path) - CHI_PUO_APRIRE == {"PaginaSpesa.swift"}
