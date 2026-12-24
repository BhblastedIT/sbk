""








from __future__ import annotations

import datetime as d
import inspect
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CARTELLA = ROOT / "tools" / "secondbrain"
if str(CARTELLA) not in sys.path:
    sys.path.append(str(CARTELLA))

import sb_forma  # noqa: E402
import sb_lingua  # noqa: E402

CASI_FILE = ROOT / "tests" / "fixtures" / "forme-casi.json"
DATI = json.loads(CASI_FILE.read_text(encoding="utf-8"))
CASI = DATI["casi"]


def _dt(s: str | None) -> d.datetime | None:
    return d.datetime.fromisoformat(s) if s else None


def _chiama(caso: dict, lingua: str | None) -> str:
    a = caso["argomenti"]
    f = caso["funzione"]
    if f in ("quando", "data_breve"):
        return getattr(sb_forma, f)(_dt(a["t"]), _dt(a["adesso"]), None, lingua)
    if f == "durata":
        return sb_forma.durata(a["s"], lingua)
    if f == "numero":
        return sb_forma.numero(a["n"], lingua)
    if f == "decimale":
        return sb_forma.decimale(a["x"], lingua, cifre=a["cifre"])
    if f == "data":
        return sb_forma.data(d.date.fromisoformat(a["giorno"]), lingua, anno=a["anno"])
    if f == "elenco":
        return sb_forma.elenco(a["pezzi"], lingua)
    if f == "virgolette":
        return sb_forma.virgolette(a["testo"], lingua)
    raise AssertionError(f"funzione senza prova: {f}")


def _nome(caso: dict) -> str:
    return (
        f"{caso['funzione']}-{caso['lingua']}-{json.dumps(caso['argomenti'], ensure_ascii=False)}"
    )


def test_i_casi_ci_sono_tutti():
    funzioni = {c["funzione"] for c in CASI}
    assert funzioni == {
        "quando",
        "data_breve",
        "durata",
        "numero",
        "decimale",
        "data",
        "elenco",
        "virgolette",
    }
    assert {c["lingua"] for c in CASI} == {"it", "en"}
    assert len(CASI) >= 170


@pytest.mark.parametrize("caso", CASI, ids=_nome)
def test_il_caso_con_la_lingua_chiesta(caso):
    assert _chiama(caso, caso["lingua"]) == caso["atteso"]


@pytest.mark.parametrize("caso", CASI, ids=_nome)
def test_il_caso_con_la_lingua_di_adesso(caso):
    with sb_lingua.con_lingua(caso["lingua"]):
        assert _chiama(caso, None) == caso["atteso"]
    assert sb_lingua.lingua() == "it"


def test_quando_coi_mesi_del_chiamante():
    ""
    t, adesso = d.datetime(2026, 4, 5, 9, 0), d.datetime(2026, 4, 20, 10, 0)
    mesi = tuple(f"M{i}" for i in range(1, 13))
    assert sb_forma.quando(t, adesso, mesi, "it") == "il 5 M4"
    assert sb_forma.quando(t, adesso, mesi, "en") == "M4 5"
    assert sb_forma.data_breve(t, adesso, mesi, "it") == "5 M4"


def test_la_firma_del_formattatore_delle_date():
    ""

    for f in (sb_forma.quando, sb_forma.data_breve):
        assert list(inspect.signature(f).parameters) == ["t", "adesso", "mesi", "lingua"]


def test_una_lingua_che_non_e_inglese_e_italiano():
    assert sb_forma.numero(2012, "fr") == "2.012"
    assert sb_forma.durata(172800, "xx") == "2 giorni"
    assert sb_forma.quando(None, None, None, "de") == "mai"
    assert sb_lingua.lingua() == "it"


def test_il_calendario():
    for lingua in ("it", "en"):
        vista = {k: list(v) for k, v in sb_forma.calendario(lingua).items()}
        assert vista == DATI["calendario"][lingua]
    coppie = DATI["coppie_di_sb_audio_testi"]
    assert [list(x) for x in sb_forma._CALENDARIO["mesi"]] == coppie["mesi"]
    assert [list(x) for x in sb_forma._CALENDARIO["giorni"]] == coppie["giorni"]

    assert list(sb_forma.MESI) == DATI["calendario"]["it"]["mesi"]
    assert list(sb_forma.GIORNI_CORTI) == DATI["calendario"]["it"]["giorni_corti"]


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_dal_vivo_contro_sb_audio_testi(lingua):
    import sb_audio_testi as T

    for c in CASI:
        a = c["argomenti"]
        if c["lingua"] != lingua:
            continue
        if c["funzione"] == "numero":
            assert sb_forma.numero(a["n"], lingua) == T.numero(a["n"], lingua)
        elif c["funzione"] == "decimale":
            assert sb_forma.decimale(a["x"], lingua, cifre=a["cifre"]) == T.decimale(
                a["x"], lingua, cifre=a["cifre"]
            )
        elif c["funzione"] == "data":
            g = d.date.fromisoformat(a["giorno"])
            assert sb_forma.data(g, lingua, anno=a["anno"]) == T.data(g, lingua, anno=a["anno"])


_FIGLIO = r"""
import importlib.util, json, sys, datetime as d
from pathlib import Path
R = Path(sys.argv[1]); casi = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["casi"]
for p in (R / "tools", R / "tools" / "cross-source", R / "tools" / "secondbrain"):
    sys.path.insert(0, str(p))
spec = importlib.util.spec_from_file_location("sb_app_forma_casi", R / "tools/secondbrain/sb-app.py")
app = importlib.util.module_from_spec(spec); sys.modules["sb_app_forma_casi"] = app; spec.loader.exec_module(app)
import sb_forma
lingua = sys.argv[3]
dt = lambda s: d.datetime.fromisoformat(s) if s else None
diversi, confrontati = [], 0
for c in casi:
    if c["lingua"] != lingua or c["funzione"] not in ("quando", "data_breve", "durata"):
        continue
    a = c["argomenti"]; confrontati += 1
    if c["funzione"] == "durata":
        oggi, nuovo = app.durata(a["s"]), sb_forma.durata(a["s"])
    else:
        oggi = getattr(app, c["funzione"])(a["t"], dt(a["adesso"]))
        nuovo = getattr(sb_forma, c["funzione"])(dt(a["t"]), dt(a["adesso"]))
    if oggi != nuovo or oggi != c["atteso"]:
        diversi.append([c["funzione"], a, oggi, nuovo, c["atteso"]])
print(json.dumps({"confrontati": confrontati, "lingua_del_motore": app.L("it", "en"), "diversi": diversi}, ensure_ascii=False))
"""


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_dal_vivo_contro_sb_app(tmp_path, lingua):
    ""

    env = {k: v for k, v in os.environ.items() if k != "SB_LINGUA"}
    env.update(
        {
            "SB_LINGUA": lingua,
            "SBK_DATA_ROOT": str(tmp_path),
            "SBK_DATA": str(tmp_path),
            "SBK_PRIVATE_DIR": str(tmp_path),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    p = subprocess.run(
        [sys.executable, "-B", "-c", _FIGLIO, str(ROOT), str(CASI_FILE), lingua],
        capture_output=True,
        text=True,
        env=env,
        cwd=tmp_path,
        timeout=300,
    )
    assert p.returncode == 0, p.stderr[-3000:]
    esito = json.loads(p.stdout.strip().splitlines()[-1])
    assert esito["lingua_del_motore"] == lingua
    assert esito["confrontati"] == sum(
        1
        for c in CASI
        if c["lingua"] == lingua and c["funzione"] in ("quando", "data_breve", "durata")
    )
    assert esito["diversi"] == []
