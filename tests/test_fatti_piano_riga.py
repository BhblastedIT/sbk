""








from __future__ import annotations

import importlib.util
import logging
import os
import sys
import types
from pathlib import Path

if not os.environ.get("SBK_DATA_ROOT") or not os.environ.get("SBK_DATA"):
    raise SystemExit(
        "piano del giro: lanciare con SBK_DATA_ROOT e SBK_DATA su una cartella vuota, nel comando"
    )
if Path(os.environ["SBK_DATA_ROOT"]).resolve() == (Path.home() / ".sbk-data").resolve():
    raise SystemExit("piano del giro: la radice e' quella vera, mi fermo")
os.environ["SB_AVVISI_SECCO"] = "1"

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tools" / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _deep():
    nome = "xs_l3_deep_extract_piano_riga"
    if nome in sys.modules:
        return sys.modules[nome]
    spec = importlib.util.spec_from_file_location(
        nome, ROOT / "tools/cross-source/xs-l3-deep-extract.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


ORA = "2026-12-07T00:00:00+00:00"


def _rese(D, quanti: int) -> dict:
    rese = {}
    for i in range(quanti):
        chiave = ("plaud", f"doc-{i}")
        fatti = [
            {
                "fact_id": f"id-{i}-{k}",
                "source_type": "plaud",
                "source_id": f"doc-{i}",
                "subject_person_id": "",
                "counterparty_person_id": "",
            }
            for k in range(2)
        ]
        rese[chiave] = D.Resa(
            chiave=chiave, fatti=fatti, impronta=f"impronta-{i}", segni=frozenset(), taglio=False
        )
    return rese


def _piano(D, monkeypatch, caplog, passo: int):
    ""
    letture = {"n": 0}

    def orologio() -> float:
        letture["n"] += 1
        return float(letture["n"] * passo)

    monkeypatch.setattr(D, "time", types.SimpleNamespace(monotonic=orologio))
    caplog.clear()
    with caplog.at_level(logging.INFO, logger=D.log.name):
        piano = D.piano_del_giro(_rese(D, 6), ["plaud"], None, ora=ORA)
    righe = [r.getMessage() for r in caplog.records if "piano del giro" in r.getMessage()]
    return piano, righe


def test_con_l_orologio_fermo_c_e_solo_la_riga_d_inizio(monkeypatch, caplog):
    D = _deep()
    piano, righe = _piano(D, monkeypatch, caplog, passo=0)
    assert righe == ["Fatti profondi, piano del giro: 6 documenti finiti da guardare"]
    assert len(piano.resi) == 6
    assert piano.conti["plaud"]["entrano"] == 6


def test_con_l_orologio_che_corre_dice_a_che_punto_e(monkeypatch, caplog):
    D = _deep()
    _piano_, righe = _piano(D, monkeypatch, caplog, passo=40)
    assert righe[0] == "Fatti profondi, piano del giro: 6 documenti finiti da guardare"
    avanzamento = [r for r in righe[1:] if "documenti guardati su 6" in r]
    assert avanzamento, righe
    assert all("coi fatti estratti in questo giro" in r for r in avanzamento)

    primo = int(avanzamento[0].split("piano del giro: ")[1].split(" ")[0])
    assert 1 <= primo < 6


def test_le_righe_non_cambiano_il_piano(monkeypatch, caplog):
    D = _deep()
    fermo, _r = _piano(D, monkeypatch, caplog, passo=0)
    corre, _r = _piano(D, monkeypatch, caplog, passo=40)
    assert fermo.resi == corre.resi
    assert fermo.fatti == corre.fatti
    assert fermo.conti == corre.conti
    assert fermo.registro == corre.registro
    assert fermo.cambia_registro == corre.cambia_registro


def test_la_soglia_e_un_minuto():
    assert _deep().SECONDI_FRA_LE_RIGHE_DEL_PIANO == 60
