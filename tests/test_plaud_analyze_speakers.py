""














from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _chiave_del_lettore(src: str, costante: str) -> tuple[str, str] | None:
    ""
    for nodo in ast.walk(ast.parse(src)):
        bersagli = (
            nodo.targets
            if isinstance(nodo, ast.Assign)
            else [nodo.target]
            if isinstance(nodo, ast.AnnAssign)
            else []
        )
        if (
            not any(isinstance(t, ast.Name) and t.id == costante for t in bersagli)
            or nodo.value is None
        ):
            continue
        for c in ast.walk(nodo.value):
            nome = (
                c.func.attr
                if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                else (c.func.id if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) else "")
            )
            if (
                nome == "carica"
                and len(c.args) >= 2
                and all(
                    isinstance(a, ast.Constant) and isinstance(a.value, str) for a in c.args[:2]
                )
            ):
                return c.args[0].value, c.args[1].value
    return None



_spec = importlib.util.spec_from_file_location(
    "pl_analyze_speakers", REPO / "tools" / "plaud" / "pl-analyze-speakers.py"
)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)



CAMPI_OBBLIGATORI = {
    "filename",
    "speakers",
    "original_speakers",
    "segments",
    "duration_min",
    "category",
    "speaker_transitions",
    mod.CHIAVE_PRESENZA_TITOLARE,
    "has_original_speaker",
    "named_speakers",
    "generic_speakers",
}


def _scrivi(tmp_path, segments):
    import json

    p = tmp_path / "rec.json"
    p.write_text(json.dumps(segments), encoding="utf-8")
    return p


def test_schema_completo(tmp_path):
    r = mod.analizza_uno(
        _scrivi(tmp_path, [{"speaker": "Marco", "start_time": 0, "end_time": 1000}])
    )
    assert set(r.keys()) == CAMPI_OBBLIGATORI, (
        "lo schema deve avere esattamente gli 11 campi letti da L1"
    )


def test_categoria_enum_chiuso(tmp_path):

    r = mod.analizza_uno(_scrivi(tmp_path, [{"speaker": "Anna", "start_time": 0, "end_time": 500}]))
    assert r["category"] in mod.CATEGORIE


def test_monologue_un_solo_named(tmp_path):
    seg = [{"speaker": "Titolare Esempio", "start_time": i, "end_time": i + 1} for i in range(5)]
    assert mod.analizza_uno(_scrivi(tmp_path, seg))["category"] == "monologue"


def test_clean_multi_coverage_alta(tmp_path):

    seg = [
        {"speaker": "Anna" if i % 2 else "Marco", "start_time": i, "end_time": i + 1}
        for i in range(10)
    ]
    assert mod.analizza_uno(_scrivi(tmp_path, seg))["category"] == "clean_multi"


def test_ghost_guest_sotto_soglia_e_no_id(tmp_path):

    seg = [{"speaker": "Speaker 1", "start_time": i, "end_time": i + 1} for i in range(99)]
    seg.append({"speaker": "Esempio", "start_time": 99, "end_time": 100})
    assert mod.analizza_uno(_scrivi(tmp_path, seg))["category"] == "no_id"


def test_partial_id_solo_original(tmp_path):

    seg = [
        {"speaker": "Speaker 1", "original_speaker": "Speaker 1", "start_time": 0, "end_time": 1},
        {"speaker": "Speaker 2", "original_speaker": "Speaker 2", "start_time": 1, "end_time": 2},
    ]
    assert mod.analizza_uno(_scrivi(tmp_path, seg))["category"] == "partial_id"


def test_no_speaker_field_e_no_id(tmp_path):

    seg = [{"content": "ciao", "start_time": 0, "end_time": 1}]
    r = mod.analizza_uno(_scrivi(tmp_path, seg))
    assert r["category"] == "no_id" and r["speakers"] == []


def test_duration_in_minuti_veri(tmp_path):

    seg = [{"speaker": "Marco", "start_time": 0, "end_time": 120000}]
    assert mod.analizza_uno(_scrivi(tmp_path, seg))["duration_min"] == 2.0


def test_owner_names_allineato_a_l1():


    src = (REPO / "tools" / "plaud" / "pl-l1-enrich.py").read_text(encoding="utf-8")


    lettore = _chiave_del_lettore(src, "OWNER_NAMES")
    attesi = None
    if lettore is not None:
        import sys

        if str(REPO / "tools") not in sys.path:
            sys.path.insert(0, str(REPO / "tools"))
        import dati_propri

        attesi = {str(x) for x in (dati_propri.carica(lettore[0], lettore[1], []) or [])}
    for nome in mod.OWNER_NAMES:
        if attesi is not None:
            assert nome in attesi, (
                f"'{nome}' non e' fra i nomi che pl-l1-enrich legge: OWNER_NAMES divergono"
            )
        else:
            assert nome in src, f"'{nome}' non e' piu' in pl-l1-enrich: OWNER_NAMES divergono"


def test_transitions_conta_i_cambi(tmp_path):
    seg = [
        {"speaker": "A", "start_time": 0, "end_time": 1},
        {"speaker": "A", "start_time": 1, "end_time": 2},
        {"speaker": "B", "start_time": 2, "end_time": 3},
        {"speaker": "A", "start_time": 3, "end_time": 4},
    ]

    assert mod.analizza_uno(_scrivi(tmp_path, seg))["speaker_transitions"] == 2
