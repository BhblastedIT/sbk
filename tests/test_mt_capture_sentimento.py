""





from __future__ import annotations

import ast
from pathlib import Path

MT = Path(__file__).resolve().parents[1] / "tools" / "meetings" / "mt-capture.py"


def _predefiniti_del_sentimento(albero: ast.AST) -> list[ast.expr]:
    return [
        n.args[1]
        for n in ast.walk(albero)
        if isinstance(n, ast.Call)
        and ast.unparse(n.func) == "extracted.get"
        and len(n.args) == 2
        and isinstance(n.args[0], ast.Constant)
        and n.args[0].value == "sentiment"
    ]


def test_il_sentimento_predefinito_e_un_valore_scritto_non_una_frase_che_segue_la_lingua():
    albero = ast.parse(MT.read_text(encoding="utf-8"))
    (predefinito,) = _predefiniti_del_sentimento(albero)
    assert isinstance(predefinito, ast.Constant) and isinstance(predefinito.value, str)
    assert predefinito.value.strip() != ""
    importati = {
        n.module for n in ast.walk(albero) if isinstance(n, ast.ImportFrom) and n.module
    } | {a.name for n in ast.walk(albero) if isinstance(n, ast.Import) for a in n.names}
    assert "sb_lingua" not in importati
