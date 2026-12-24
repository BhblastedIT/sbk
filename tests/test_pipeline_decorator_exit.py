""







from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import pipeline_decorator as pd  # noqa: E402


def _cattura(monkeypatch):
    marche, metriche = [], []
    monkeypatch.setattr(pd, "mark_last_run", lambda s: marche.append(s))
    monkeypatch.setattr(pd, "_log_metrics", lambda *a, **k: metriche.append((a, k)))
    return marche, metriche


def test_sys_exit_0_non_marca_e_si_dice_exited(monkeypatch):
    marche, metriche = _cattura(monkeypatch)

    @pd.pipeline_step(name="finto-help", source="finto", stage="l0")
    def main():
        sys.exit(0)

    try:
        main()
    except SystemExit as e:
        assert e.code == 0
    assert marche == [], "sys.exit(0) ha marcato la sorgente come eseguita"
    assert metriche and metriche[-1][0][3] == "exited"


def test_ritorno_normale_marca(monkeypatch):
    marche, metriche = _cattura(monkeypatch)

    @pd.pipeline_step(name="finto-ok", source="finto", stage="l0")
    def main():
        return 0

    main()
    assert marche == ["finto"]
    assert metriche[-1][0][3] == "success"


def test_sys_exit_75_non_marca_e_non_va_in_coda(monkeypatch):
    ""


    marche, metriche = _cattura(monkeypatch)
    coda = []
    monkeypatch.setattr(pd, "_record_failure", lambda *a, **k: coda.append(a))

    @pd.pipeline_step(name="finto-lock", source="finto", stage="l1")
    def main():
        sys.exit(75)

    try:
        main()
    except SystemExit as e:
        assert e.code == 75
    else:
        raise AssertionError("l'uscita 75 deve arrivare a chi ha lanciato lo stadio")
    assert marche == []
    assert coda == [], "un exit 75 non è un fallimento"
    assert metriche[-1][0][3] == pd.STATO_NON_ADESSO
    assert metriche[-1][1]["exit_code"] == 75


def test_sys_exit_1_va_ancora_in_coda(monkeypatch):
    marche, _ = _cattura(monkeypatch)
    coda = []
    monkeypatch.setattr(pd, "_record_failure", lambda *a, **k: coda.append(a))
    monkeypatch.setattr(pd, "_con_il_perche", lambda m: m)

    @pd.pipeline_step(name="finto-guasto", source="finto", stage="l1")
    def main():
        sys.exit(1)

    try:
        main()
    except SystemExit as e:
        assert e.code == 1
    assert marche == [] and coda
