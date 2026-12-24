""








from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
TOOLS = RADICE / "tools"
LETTORE = TOOLS / "dati_propri.py"
NODO = TOOLS / "linkedin" / "dati_propri.js"
FINTI = RADICE / "tests" / "fixtures" / "privato"

serve_node = pytest.mark.skipif(
    shutil.which("node") is None, reason="node is not on this machine"
)


def _ambiente(**variabili: str) -> dict:
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("SBK_PRIVATE_DIR", "SBK_DATA_ROOT", "SBK_DATA")
    }
    env.update(variabili)
    return env


def _dal_lettore(env: dict) -> str:
    r = subprocess.run(
        [sys.executable, "-B", str(LETTORE), "--cartella"], capture_output=True, text=True, env=env
    )
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def _da_node(env: dict, modulo: str, chiave: str, predefinito: str) -> tuple[str, str, str]:
    codice = (
        "const d = require(process.argv[1]);"
        "const v = d.carica(process.argv[2], process.argv[3], process.argv[4]);"
        "process.stdout.write(JSON.stringify([d.cartella(), v]));"
    )
    r = subprocess.run(
        ["node", "-e", codice, str(NODO), modulo, chiave, predefinito],
        capture_output=True,
        text=True,
        env=env,
    )
    assert r.returncode == 0, r.stderr
    cartella, valore = json.loads(r.stdout)
    return cartella, valore, r.stderr


def test_il_lettore_dice_la_cartella_che_usa(tmp_path):
    assert _dal_lettore(_ambiente(SBK_PRIVATE_DIR=str(FINTI))) == str(FINTI)
    propri = tmp_path / "common" / "private"
    propri.mkdir(parents=True)
    assert _dal_lettore(_ambiente(SBK_DATA_ROOT=str(tmp_path))) == str(propri)


@serve_node
def test_con_la_variabile_node_legge_dove_legge_il_lettore():
    env = _ambiente(SBK_PRIVATE_DIR=str(FINTI))
    atteso = json.loads((FINTI / "li-l0-scraper.json").read_text(encoding="utf-8"))["MY_URN"]
    cartella, valore, _ = _da_node(env, "li-l0-scraper", "MY_URN", "predefinito")
    assert cartella == _dal_lettore(env) == str(FINTI)
    assert valore == atteso != "predefinito"


@serve_node
def test_la_cartella_dei_dati_propri_sotto_la_radice(tmp_path):
    propri = tmp_path / "common" / "private"
    propri.mkdir(parents=True)
    (propri / "uno.json").write_text(json.dumps({"A": "dalla-radice"}), encoding="utf-8")
    env = _ambiente(SBK_DATA_ROOT=str(tmp_path))
    cartella, valore, _ = _da_node(env, "uno", "A", "predefinito")
    assert cartella == str(propri) and valore == "dalla-radice"


@serve_node
def test_il_terzo_posto_che_le_copie_non_conoscevano(tmp_path):
    ""
    env = _ambiente(SBK_DATA_ROOT=str(tmp_path))
    personale = Path(_dal_lettore(env))
    assert personale != tmp_path / "common" / "private"
    assert tmp_path in personale.parents
    personale.mkdir(parents=True)
    (personale / "uno.json").write_text(json.dumps({"A": "dal-posto-personale"}), encoding="utf-8")
    cartella, valore, _ = _da_node(env, "uno", "A", "predefinito")
    assert cartella == str(personale) and valore == "dal-posto-personale"


@serve_node
def test_file_o_chiave_che_mancano_danno_il_predefinito_e_lo_dicono(tmp_path):
    vuota = tmp_path / "vuota"
    vuota.mkdir()
    (vuota / "uno.json").write_text(json.dumps({"A": 7}), encoding="utf-8")
    env = _ambiente(SBK_PRIVATE_DIR=str(vuota))
    _, valore, errori = _da_node(env, "non-esiste", "A", "predefinito")
    assert valore == "predefinito" and "non-esiste.json" in errori

    _, valore, errori = _da_node(env, "uno", "A", "predefinito")
    assert valore == "predefinito" and "uno.json" in errori


def test_nessun_file_js_si_ricopia_l_ordine_delle_cartelle():
    colpevoli = []
    for cartella, sotto, nomi in os.walk(TOOLS):
        sotto[:] = [d for d in sotto if d not in ("node_modules", ".venv", "__pycache__", ".git")]
        for nome in nomi:
            if not nome.endswith((".js", ".mjs", ".cjs", ".ts", ".sh", ".zsh")):
                continue
            testo = (Path(cartella) / nome).read_text(encoding="utf-8", errors="replace")
            if "SBK_PRIVATE_DIR" in testo:
                colpevoli.append(str((Path(cartella) / nome).relative_to(RADICE)))
    assert colpevoli == [], (
        "these files read the variable by themselves instead of asking the reader: "
        + ", ".join(colpevoli)
    )


@serve_node
def test_una_chiave_facoltativa_che_manca_da_node_non_si_dice(tmp_path):
    ""
    vuota = tmp_path / "vuota"
    vuota.mkdir()
    env = _ambiente(SBK_PRIVATE_DIR=str(vuota))
    codice = (
        "const d = require(process.argv[1]);"
        "const v = d.carica(process.argv[2], process.argv[3], process.argv[4], { facoltativa: true });"
        "process.stdout.write(JSON.stringify(v));"
    )
    r = subprocess.run(
        ["node", "-e", codice, str(NODO), "non-esiste", "A", "predefinito"],
        capture_output=True,
        text=True,
        env=env,
    )
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == "predefinito" and r.stderr == ""


def test_il_controllo_riconosce_la_chiave_facoltativa_dei_js():
    sys.path.insert(0, str(TOOLS)) if str(TOOLS) not in sys.path else None
    import dati_propri

    assert dati_propri._RE_FACOLTATIVA.search("'', { facoltativa: true })")
    assert dati_propri._RE_FACOLTATIVA.search('"", facoltativa=True)')
    assert not dati_propri._RE_FACOLTATIVA.search("'', { facoltativa: false })")
    assert "NOME_BREVE" in dati_propri.facoltative(RADICE).get("titolare", set())


def test_il_controllo_del_lettore_conta_le_chiavi_chieste_dai_js():
    sys.path.insert(0, str(TOOLS)) if str(TOOLS) not in sys.path else None
    import dati_propri

    chiavi, _ = dati_propri.attesi(RADICE)
    assert "MY_URN" in chiavi.get("li-l0-scraper", set())
    assert "MY_MEMBER_PATTERN" in chiavi.get("fetch-sales-navigator-inbox", set())


@pytest.mark.skipif(
    not Path("/usr/bin/python3").exists(),
    reason="on this machine there is no system python3",
)
def test_il_python_di_sistema_legge_il_lettore():
    ""
    env = _ambiente(SBK_PRIVATE_DIR=str(FINTI))
    r = subprocess.run(
        ["/usr/bin/python3", "-B", str(LETTORE), "--cartella"],
        capture_output=True,
        text=True,
        env=env,
    )
    assert r.returncode == 0 and r.stdout.strip() == str(FINTI), r.stderr


def _node_grezzo(
    env: dict, modulo: str, chiave: str, predefinito: str
) -> subprocess.CompletedProcess:
    codice = (
        "const d = require(process.argv[1]);"
        "process.stdout.write(JSON.stringify(d.carica(process.argv[2], process.argv[3], process.argv[4])));"
    )
    return subprocess.run(
        ["node", "-e", codice, str(NODO), modulo, chiave, predefinito],
        capture_output=True,
        text=True,
        env=env,
    )


@serve_node
def test_la_via_d_uscita_per_il_python():
    ""
    env = _ambiente(SBK_PRIVATE_DIR=str(FINTI), DATI_PROPRI_PYTHON=sys.executable)
    cartella, valore, _ = _da_node(env, "li-l0-scraper", "MY_URN", "predefinito")
    assert cartella == str(FINTI) and valore != "predefinito"


@serve_node
def test_se_il_lettore_non_risponde_lo_script_si_ferma(tmp_path):
    ""

    assente = _ambiente(
        SBK_PRIVATE_DIR=str(FINTI), DATI_PROPRI_PYTHON=str(tmp_path / "non-esiste")
    )
    rifiuta = tmp_path / "rifiuta.sh"
    rifiuta.write_text("#!/bin/sh\necho 'licenza non accettata' >&2\nexit 69\n", encoding="utf-8")
    rifiuta.chmod(0o755)
    due_righe = tmp_path / "due.sh"
    due_righe.write_text(f"#!/bin/sh\necho avviso\necho '{FINTI}'\n", encoding="utf-8")
    due_righe.chmod(0o755)
    for env in (
        assente,
        _ambiente(SBK_PRIVATE_DIR=str(FINTI), DATI_PROPRI_PYTHON=str(rifiuta)),
        _ambiente(SBK_PRIVATE_DIR=str(FINTI), DATI_PROPRI_PYTHON=str(due_righe)),
    ):
        r = _node_grezzo(env, "li-l0-scraper", "MY_URN", "predefinito")
        assert r.returncode != 0 and r.stdout == "", r.stdout
        assert "--cartella: no answer" in r.stderr


@serve_node
def test_node_legge_come_il_lettore_anche_nei_casi_strani(tmp_path):
    ""
    strana = tmp_path / "con spazio in fondo "
    strana.mkdir()
    (strana / "uno.json").write_text(
        json.dumps({"A": "letto", "N": None, "L": ["x"]}), encoding="utf-8"
    )
    (strana / "lista.json").write_text(json.dumps(["zero"]), encoding="utf-8")
    env = _ambiente(SBK_PRIVATE_DIR=str(strana))
    assert _da_node(env, "uno", "A", "predefinito")[1] == "letto"
    for modulo, chiave in (("uno", "N"), ("uno", "L"), ("uno", "toString"), ("lista", "0")):
        assert _da_node(env, modulo, chiave, "predefinito")[1] == "predefinito", (modulo, chiave)


def test_ogni_script_node_chiama_il_lettore_col_suo_nome():
    ""

    import re

    richiede = re.compile(r"""require\(\s*['"][^'"]*dati_propri\.js['"]\s*\)""")
    giusta = re.compile(
        r"""\bconst dati_propri = require\(\s*['"][^'"]*dati_propri\.js['"]\s*\);"""
    )
    storti = []
    for cartella, sotto, nomi in os.walk(TOOLS):
        sotto[:] = [d for d in sotto if d not in ("node_modules", ".venv", "__pycache__", ".git")]
        for nome in nomi:
            if not nome.endswith((".js", ".mjs", ".cjs", ".ts")) or nome == "dati_propri.js":
                continue
            testo = (Path(cartella) / nome).read_text(encoding="utf-8", errors="replace")
            if len(richiede.findall(testo)) != len(giusta.findall(testo)):
                storti.append(str((Path(cartella) / nome).relative_to(RADICE)))
    assert storti == []
