""








from __future__ import annotations

import ast
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
CS = ROOT / "tools" / "cross-source"


def _carica(nome, percorso):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


def test_il_punteggio_tiene_il_tipo_e_i_campi_degli_altri(tmp_path):
    rq02 = _carica("rq_02_scoring_k2", CS / "rq-02-scoring.py")
    scheda = tmp_path / "persona.uno@esempio.example.json"
    scheda.write_text(
        json.dumps(
            {
                "relationship_type": "cliente",
                "type_method": "rules",
                "warm_intros": [{"via": "persona.due@esempio.example"}],
                "deep_analysis_at": "2026-11-30T00:00:00+00:00",
                "score": 1.0,
            }
        )
    )
    assert rq02.aggiorna_scheda(
        scheda, {"score": 7.5, "dunbar_circle": "sympathy_group", "last_scored": "x"}
    )
    dopo = json.loads(scheda.read_text())
    assert dopo["relationship_type"] == "cliente" and dopo["type_method"] == "rules"
    assert dopo["warm_intros"] and dopo["deep_analysis_at"]
    assert dopo["score"] == 7.5 and dopo["dunbar_circle"] == "sympathy_group"


def test_la_scheda_nuova_ha_i_campi_del_punteggio(tmp_path):
    rq02 = _carica("rq_02_scoring_k2_nuova", CS / "rq-02-scoring.py")
    scheda = tmp_path / "nuova.json"
    assert rq02.aggiorna_scheda(scheda, {"score": 2.0})
    assert json.loads(scheda.read_text()) == {"score": 2.0}


def test_la_scheda_illeggibile_non_si_riscrive(tmp_path):
    rq02 = _carica("rq_02_scoring_k2_rotta", CS / "rq-02-scoring.py")
    scheda = tmp_path / "rotta.json"
    scheda.write_text('{"relationship_type": "cliente", "warm_int')
    assert rq02.aggiorna_scheda(scheda, {"score": 2.0}) is False
    assert scheda.read_text() == '{"relationship_type": "cliente", "warm_int', (
        "it stays as it was, for whoever repairs it"
    )


def _chiamate(percorso: Path) -> list[str]:
    ""
    out = []
    for nodo in ast.walk(ast.parse(percorso.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Call):
            f = nodo.func
            if (
                isinstance(f, ast.Attribute)
                and f.attr == "write_text"
                and isinstance(f.value, ast.Name)
            ):
                out.append(f"{f.value.id}.write_text")
            if isinstance(f, ast.Name) and f.id == "safe_write_json" and nodo.args:
                primo = nodo.args[0]
                out.append(f"safe_write_json({primo.id if isinstance(primo, ast.Name) else '?'})")
    return out


def test_le_schede_dei_rapporti_si_scrivono_solo_atomiche():
    ""
    for nome in (
        "rq-02-scoring.py",
        "rq-03-type-detection.py",
        "rq-04-third-party.py",
        "rq-07-deep-analysis.py",
    ):
        chiamate = _chiamate(CS / nome)
        assert "detail_file.write_text" not in chiamate, nome
    for nome in ("rq-03-type-detection.py", "rq-04-third-party.py", "rq-07-deep-analysis.py"):
        assert "safe_write_json(detail_file)" in _chiamate(CS / nome), nome


def test_rq02_scrive_la_scheda_solo_attraverso_aggiorna_scheda():
    ""
    testo = (CS / "rq-02-scoring.py").read_text(encoding="utf-8")
    albero = ast.parse(testo)
    main = next(n for n in albero.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    chiamate = [
        n.func.id
        for n in ast.walk(main)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    ]
    assert "aggiorna_scheda" in chiamate


def test_una_scheda_illeggibile_non_riparte_da_vuota_negli_altri_tre():
    ""
    for nome in ("rq-03-type-detection.py", "rq-04-third-party.py", "rq-07-deep-analysis.py"):
        albero = ast.parse((CS / nome).read_text(encoding="utf-8"))
        for nodo in ast.walk(albero):
            if isinstance(nodo, ast.Try) and "detail_file.read_text" in ast.unparse(nodo.body[0]):
                corpi = [ast.unparse(h) for h in nodo.handlers]
                assert all("continue" in c for c in corpi), (nome, corpi)
