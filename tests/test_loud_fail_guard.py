""









from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

from ingestion.loud_fail import ZeroSuspicious, guard_zero_suspicious  # noqa: E402


def test_zero_sotto_soglia_alza():

    with pytest.raises(ZeroSuspicious):
        guard_zero_suspicious(0, min_expected=1, context="empty dump")


def test_incrementale_a_zero_e_legittimo():

    guard_zero_suspicious(0, min_expected=0, context="incrementale")


def test_sopra_soglia_passa():
    guard_zero_suspicious(1000, min_expected=1, context="pieno")


def test_e_un_errore_permanente():


    from ingestion.loud_fail import PermanentAPIError

    assert issubclass(ZeroSuspicious, PermanentAPIError)


def test_soglia_esatta_non_alza():

    guard_zero_suspicious(1, min_expected=1, context="al limite")
