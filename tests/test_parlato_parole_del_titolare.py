""






from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

PARLATO = Path(__file__).resolve().parents[1] / "tools" / "cross-source" / "xs-l2-analyze-speech.py"
CODA = "alfa beta gamma delta epsilon zeta theta"


def _carica(nome: str):
    sys.path.insert(0, str(PARLATO.parent))
    spec = importlib.util.spec_from_file_location(nome, PARLATO)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def _senza_dati(tmp_path, monkeypatch):
    vuota = tmp_path / "privato"
    vuota.mkdir()
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(vuota))
    return _carica("xs_l2_analyze_speech_senza_parole")


def _punteggio(m, frase: str) -> int:
    ""
    scelte = m.extract_golden_phrases([{"content": frase + "."}])
    return scelte[0]["score"] if scelte else 0


def test_le_parole_del_titolare_vengono_dai_dati_propri():
    m = _carica("xs_l2_analyze_speech_parole")
    assert r"(?:si|no),?\s*(?:si va avanti|procediamo)" in m.DECISION_PATTERNS
    trovate = m.find_pattern_matches("Allora si, si va avanti cosi", m.DECISION_PATTERNS)
    assert [t["match"] for t in trovate if "procediamo" in t["pattern"]] == ["si, si va avanti"]
    assert m.is_imperative("remiamo, forza") is True

    assert _punteggio(m, f"noi remiamo {CODA}") == 2
    assert _punteggio(m, f"bisogna remare e resistere {CODA}") == 2


def test_senza_parole_nei_dati_restano_quelle_generiche(tmp_path, monkeypatch):
    m = _senza_dati(tmp_path, monkeypatch)

    assert r"(?:si|no),?\s*procediamo" in m.DECISION_PATTERNS
    assert m.find_pattern_matches("Allora si, procediamo", m.DECISION_PATTERNS)
    assert not [
        t
        for t in m.find_pattern_matches("si, si va avanti", m.DECISION_PATTERNS)
        if "procediamo" in t["pattern"]
    ]
    assert m.is_imperative("remiamo, forza") is False
    assert m.is_imperative("procediamo, forza") is True
    assert _punteggio(m, f"noi remiamo {CODA}") == 0
    assert _punteggio(m, f"noi facciamo {CODA}") == 2
    assert _punteggio(m, f"bisogna remare e resistere {CODA}") == 0


def test_un_dato_di_forma_diversa_vale_come_nessuna_parola(tmp_path, monkeypatch):
    vuota = tmp_path / "privato"
    vuota.mkdir()
    (vuota / "xs-l2-analyze-speech.json").write_text(
        json.dumps(
            {
                "PAROLE_DEL_TITOLARE": {
                    "decisione": "solo-testo",
                    "verbi_forti": ["", 3, "remare"],
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(vuota))
    m = _carica("xs_l2_analyze_speech_forma_diversa")
    assert r"(?:si|no),?\s*procediamo" in m.DECISION_PATTERNS
    assert m._parole_del_titolare("verbi_forti") == ["remare"]
    assert m._parole_del_titolare("imperativi") == []
