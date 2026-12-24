""









from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SWIFT = ROOT / "tools" / "secondbrain" / "app" / "Sources" / "SecondBrain"
for _p in (ROOT / "tools", ROOT / "tools" / "secondbrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import impostazioni_pipeline as IMP  # noqa: E402
import sb_lingua  # noqa: E402

PRIMA_IT = {
    "a posto": "A posto.",
    "riparata": "Riparata da sola: quello che si vedeva sta uscendo dalla ricerca.",
    "da guardare": "Da guardare: la regola non può ripararla da sola.",
}
ORA_EN = {
    "a posto": "Fine.",
    "riparata": "Fixed on its own. What showed up is being removed from search.",
    "da guardare": "Needs a look. The rule can't fix this on its own.",
}


@pytest.fixture(scope="module")
def app():
    spec = importlib.util.spec_from_file_location(
        "sb_app_aiuto_regole", ROOT / "tools" / "secondbrain" / "sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _stato(tmp_path: Path) -> Path:
    cartella = tmp_path / "regole-mac"
    cartella.mkdir()
    regole = [
        {"chiave": f"prova-{i}", "nome": "Una regola", "perche": "Perché sì.", "esito": e}
        for i, e in enumerate(PRIMA_IT)
    ]
    (cartella / "stato.json").write_text(
        json.dumps({"scritto": "2031-03-10T19:06:00+00:00", "regole": regole}), encoding="utf-8"
    )
    (cartella / "registro.jsonl").write_text("", encoding="utf-8")
    return cartella


@pytest.mark.parametrize("inglese", [False, True])
def test_il_verbo_strumenti_manda_la_frase_nelle_due_lingue(app, tmp_path, monkeypatch, inglese):
    monkeypatch.setattr(sb_lingua, "EN", inglese)
    monkeypatch.setattr(app, "REGOLE_MAC_DIR", _stato(tmp_path))
    attese = ORA_EN if inglese else PRIMA_IT
    regole = app.regole_mac()["regole"]
    assert {g["esito"]: g["spiegazione"] for g in regole} == attese

    assert app._spiegazione_regola_mac("altro") == attese["da guardare"]


def test_l_inglese_nuovo_senza_due_punti_ne_calchi():
    for frase in ORA_EN.values():
        assert ":" not in frase and "—" not in frase, frase
        assert not re.search(r"To look at|leaving search", frase), frase


def test_lo_swift_legge_la_frase_del_motore_e_non_ha_inglese_suo():



    model = (SWIFT / "Model.swift").read_text(encoding="utf-8")
    blocco = model[model.index("struct RegolaMac") : model.index("struct Permessi")]
    assert "let spiegazione: String?" in blocco
    pagina = (SWIFT / "PaginaStrumenti.swift").read_text(encoding="utf-8")
    codice = "\n".join(r.split("//")[0] for r in pagina.splitlines())
    for frase in ("To look at", "leaving search", *PRIMA_IT.values()):
        assert frase not in codice, frase


def _testi_en(s: IMP.Soglia) -> list[str]:
    return [s.nome_en, s.spiegazione_en, s.unita_en] + [
        coppia[1] for _, coppia in s.valori_a_parole
    ]


def test_le_frasi_inglesi_delle_soglie_hanno_le_virgolette_inglesi():
    for s in IMP.SOGLIE:
        for t in _testi_en(s):
            assert "«" not in t and "»" not in t, (s.sezione, s.chiave, t[:100])
    per = {(s.sezione, s.chiave): s for s in IMP.SOGLIE}
    assert "you click “Auto generation” in the app" in per[("plaud", "trascrivi")].spiegazione_en
    assert "marked “To re-read”." in per[("lettura", "ore_attesa")].spiegazione_en

    assert "clicchi «Auto generation» nell'app" in per[("plaud", "trascrivi")].spiegazione
    assert "«Da rileggere»." in per[("lettura", "ore_attesa")].spiegazione
