""





from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "xs_l3_knows_query_prova", ROOT / "tools/cross-source/xs-l3-knows-query.py"
)
kq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kq)


@pytest.mark.parametrize(
    "nome",
    [
        "Uno (collega di Persona Due e Persona Tre)",
        "Quattro (ufficio Beta, gruppo Alfa)",
        "Nome1 Cognome1 (Aziendauno, Cittauno)",
        "Nome1",
    ],
)
def test_una_persona_con_la_descrizione_non_e_un_gruppo(nome):
    assert kq._is_group_name(nome) is False


@pytest.mark.parametrize(
    "nome",
    [
        "Persona Cinque, Persona De Sei",
        "Persona Sette / Otto",
        "Nove and Dieci",
        "Undici & Dodici (soci)",
        "Persona Tredici e Persona Quattordici",
    ],
)
def test_i_gruppi_veri_restano_gruppi(nome):
    assert kq._is_group_name(nome) is True
