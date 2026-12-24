"""The values the first run writes are the values the code reads.

The first run (tools/primo_avvio.py) writes your names, addresses and domains into your own data; sbk_config,
xs-l2-network-profiles and xs-l3-draft read them through tools/dati_propri.py. The order is: your own data, then
sbk.config.json as before, then empty. A value of the wrong shape breaks nothing and leaves the next one.

Each case runs in a fresh process, because the modules read these values when they are imported. Every value here is
invented.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "privato"

PROBE = r"""
import importlib.util, json, sys
from pathlib import Path

root = Path(sys.argv[1])
sys.path[:0] = [str(root / "tools"), str(root / "tools" / "cross-source"), str(root / "tools" / "secondbrain")]

if sys.argv[2] == "write":
    import sb_primo_avvio
    out = sb_primo_avvio.esegui("salva", sys.argv[3])
    print("PROBE=" + json.dumps({"ok": out.get("ok"), "errori": out.get("errori")}))
    raise SystemExit(0)

import sbk_config


def load(rel):
    name = "probe_" + rel.replace("/", "_").replace("-", "_").replace(".", "_")
    spec = importlib.util.spec_from_file_location(name, root / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


profiles = load("tools/cross-source/xs-l2-network-profiles.py")
draft = load("tools/cross-source/xs-l3-draft.py")
person = {"name": "Robin Sample", "tier": "tier_2", "role": "N/D", "base": "N/D", "relationship": "N/D"}
profile = profiles.generate_profile(
    "robin", person, {"score": "N/D", "total_msgs": "N/D", "last_date": "N/D"}, {"total_events": "N/D"}, 0, 0, []
)
_system, prompt = draft.build_draft_prompt(
    "other", {"found": False, "email": "robin@sample.invalid"}, "say hello", "email", None,
    [{"subject": "Hi", "date": "2026-01-01", "text": "Hello"}], {},
)
values = {
    "OWNER_NAME": sbk_config.OWNER_NAME,
    "OWN_EMAILS": sorted(sbk_config.OWN_EMAILS),
    "OWN_NAMES_NORMALIZED": sorted(sbk_config.OWN_NAMES_NORMALIZED),
    "INTERNAL_DOMAINS": sorted(sbk_config.INTERNAL_DOMAINS),
    "types": [type(sbk_config.OWN_EMAILS).__name__, type(sbk_config.OWN_NAMES_NORMALIZED).__name__,
              type(sbk_config.INTERNAL_DOMAINS).__name__],
    "profiles_first_name": profiles.NOME_DI_BATTESIMO,
    "draft_first_name": draft.NOME_DI_BATTESIMO,
    "draft_by": draft.DA_TITOLARE,
    "profile": profile,
    "prompt": prompt,
}
print("PROBE=" + json.dumps(values))
"""


def _env(private: Path | None, data: Path, config: Path | None) -> dict:
    """A clean environment; without `private` your own data live where the first run puts them under `data`."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("SBK_")}
    env.update(
        SBK_DATA_ROOT=str(data),
        SBK_DATA=str(data),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHON_DOTENV_DISABLED="1",
    )
    if private is not None:
        env["SBK_PRIVATE_DIR"] = str(private)
    if config is not None:
        env["SBK_CONFIG"] = str(config)
    return env


def _run(private: Path, data: Path, config: Path | None = None, *args: str) -> tuple[dict, str]:
    data.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        [sys.executable, "-B", "-c", PROBE, str(ROOT), *(args or ("read",))],
        capture_output=True,
        text=True,
        timeout=180,
        env=_env(private, data, config),
        check=False,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    line = [x for x in r.stdout.splitlines() if x.startswith("PROBE=")][-1]
    return json.loads(line[len("PROBE=") :]), r.stderr


def _write(folder: Path, name: str, value) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    text = value if isinstance(value, str) else json.dumps(value)
    (folder / name).write_text(text, encoding="utf-8")


OTHER_CONFIG = {
    "owner": "Sam Other",
    "own_names": ["Sammy"],
    "own_emails": ["Sam@Other.invalid"],
    "organisations": {"names": ["Other Co"], "domains": {"Other Co": ["Other.invalid"]}},
}


def _assert_empty(v: dict) -> None:
    assert v["OWNER_NAME"] == ""
    assert v["OWN_EMAILS"] == [] and v["OWN_NAMES_NORMALIZED"] == [] and v["INTERNAL_DOMAINS"] == []
    assert v["profiles_first_name"] == "" and v["draft_first_name"] == ""
    assert v["draft_by"] == "by the user"
    assert "- **Relationship**: N/D" in v["profile"] and "## What they do\n" in v["profile"]
    assert "sent by the user (style reference)" in v["prompt"]
    assert "following the user's style" in v["prompt"]


def _assert_from_config(v: dict) -> None:
    assert v["OWNER_NAME"] == "Sam Other"
    assert v["OWN_EMAILS"] == ["sam@other.invalid"]
    assert v["OWN_NAMES_NORMALIZED"] == ["sam other", "sammy"]
    assert v["INTERNAL_DOMAINS"] == ["other.invalid"]
    assert v["profiles_first_name"] == "Sam" and v["draft_first_name"] == "Sam"
    assert v["draft_by"] == "by Sam"


def test_what_the_first_run_writes_is_read(tmp_path):
    """The real first run writes the answers; a fresh process reads all six values from them."""
    private = tmp_path / "private"
    private.mkdir()
    answers = tmp_path / "answers.json"
    _write(
        tmp_path,
        "answers.json",
        {
            "nome_intero": "Alex Demo",
            "caselle": {"work": "Alex@Demo-Co.invalid"},
            "altre_caselle": ["alex.old@mail.invalid"],
            "domini": ["Demo-Co.invalid"],
        },
    )
    wrote, _err = _run(private, tmp_path / "data", None, "write", str(answers))
    assert wrote["ok"], wrote
    for name in ("sbk_config.json", "titolare.json", "xs-l2-network-profiles.json", "xs-l3-draft.json"):
        assert (private / name).is_file(), name

    v, _err = _run(private, tmp_path / "data")
    assert v["types"] == ["set", "set", "set"]
    assert v["OWNER_NAME"] == "Alex Demo"
    assert v["OWN_EMAILS"] == ["alex.old@mail.invalid", "alex@demo-co.invalid"]
    assert v["OWN_NAMES_NORMALIZED"] == ["alex demo"]
    assert v["INTERNAL_DOMAINS"] == ["demo-co.invalid"]
    assert v["profiles_first_name"] == "Alex" and v["draft_first_name"] == "Alex"
    assert v["draft_by"] == "by Alex"
    assert "- **Relationship with Alex**: N/D" in v["profile"]
    assert "## What they do for Alex" in v["profile"]
    assert "sent by Alex (style reference)" in v["prompt"]
    assert "as Alex would write it" in v["prompt"]


def test_own_data_win_over_sbk_config_json(tmp_path):
    """With both, your own data win, silently: a tool says one clear line, and this choice adds none."""
    private = tmp_path / "private"
    _write(private, "sbk_config.json", {"OWN_NAMES_NORMALIZED": ["Alex Demo"], "INTERNAL_DOMAINS": ["@Demo-Co.invalid"]})
    _write(private, "titolare.json", {"CASELLE": {"work": "Alex@Demo-Co.invalid"}})
    _write(private, "sb_plaud.json", {"NOME_OWNER": "Alex Demo"})
    _write(private, "xs-l2-network-profiles.json", {"NOME_DI_BATTESIMO": " Alex "})
    _write(private, "xs-l3-draft.json", {"NOME_DI_BATTESIMO": "Alex", "DA_TITOLARE": "by Alex"})
    _write(private, "sbk.config.json", OTHER_CONFIG)

    v, err = _run(private, tmp_path / "data")
    assert v["OWN_EMAILS"] == ["alex@demo-co.invalid"]
    # names add up: the first run's, plus the nicknames written by hand in sbk.config.json
    assert v["OWN_NAMES_NORMALIZED"] == ["alex demo", "sammy"]
    assert v["INTERNAL_DOMAINS"] == ["demo-co.invalid"]
    assert v["profiles_first_name"] == "Alex" and v["draft_by"] == "by Alex"
    assert v["OWNER_NAME"] == "Alex Demo"
    assert "sbk_config:" not in err


def test_the_own_emails_key_wins_over_titolare(tmp_path):
    """As in the source: OWN_EMAILS of sbk_config.json, when written, wins over the addresses of titolare.json."""
    v, _err = _run(FIXTURES, tmp_path / "data")
    key = json.loads((FIXTURES / "sbk_config.json").read_text(encoding="utf-8"))
    owner = json.loads((FIXTURES / "titolare.json").read_text(encoding="utf-8"))
    assert v["OWN_EMAILS"] == sorted(key["OWN_EMAILS"])
    assert len(owner["CASELLE"]) + len(owner["ALTRE_CASELLE"]) > len(v["OWN_EMAILS"])
    assert v["OWN_NAMES_NORMALIZED"] == sorted(key["OWN_NAMES_NORMALIZED"])
    assert v["INTERNAL_DOMAINS"] == sorted(key["INTERNAL_DOMAINS"])
    assert v["draft_first_name"] == "Titolare" and v["draft_by"] == "by Titolare"
    assert v["OWNER_NAME"] == "Titolare Esempio"
    assert v["profiles_first_name"] == "Titolare"


def test_without_own_data_sbk_config_json_stays(tmp_path):
    private = tmp_path / "private"
    private.mkdir()
    config = tmp_path / "sbk.config.json"
    _write(tmp_path, "sbk.config.json", OTHER_CONFIG)
    v, _err = _run(private, tmp_path / "data", config)
    _assert_from_config(v)
    assert "- **Relationship with Sam**: N/D" in v["profile"]
    assert "as Sam would write it" in v["prompt"]


def test_without_either_the_values_stay_empty(tmp_path):
    private = tmp_path / "private"
    private.mkdir()
    v, _err = _run(private, tmp_path / "data")
    _assert_empty(v)


@pytest.mark.parametrize("with_config", [True, False])
def test_a_wrong_value_breaks_nothing_and_leaves_the_fallback(tmp_path, with_config):
    private = tmp_path / "private"
    _write(private, "sbk_config.json", {"OWN_NAMES_NORMALIZED": 5, "INTERNAL_DOMAINS": {"a": 1}, "OWN_EMAILS": True})
    _write(private, "titolare.json", {"CASELLE": ["not-a-mapping"], "ALTRE_CASELLE": "not-a-list"})
    _write(private, "sb_plaud.json", {"NOME_OWNER": 5})
    _write(private, "xs-l2-network-profiles.json", {"NOME_DI_BATTESIMO": {"x": 1}})
    _write(private, "xs-l3-draft.json", {"NOME_DI_BATTESIMO": ["Alex"], "DA_TITOLARE": 7})
    config = None
    if with_config:
        config = tmp_path / "sbk.config.json"
        _write(tmp_path, "sbk.config.json", OTHER_CONFIG)

    v, err = _run(private, tmp_path / "data", config)
    if with_config:
        _assert_from_config(v)
    else:
        _assert_empty(v)
    for key in ("OWN_NAMES_NORMALIZED", "INTERNAL_DOMAINS", "OWN_EMAILS", "ALTRE_CASELLE"):
        assert key in err, key


def test_unreadable_own_data_files_leave_the_fallback(tmp_path):
    private = tmp_path / "private"
    _write(private, "sbk_config.json", "{ not json")
    _write(private, "titolare.json", "[1, 2]")
    _write(private, "xs-l2-network-profiles.json", "")
    _write(private, "xs-l3-draft.json", "null")
    config = tmp_path / "sbk.config.json"
    _write(tmp_path, "sbk.config.json", OTHER_CONFIG)
    v, _err = _run(private, tmp_path / "data", config)
    _assert_from_config(v)


def test_first_run_from_the_command_line_fills_sbk_config(tmp_path):
    """The first run with answers from a file (--da) on a fake data root, no private folder given: sbk_config then
    has OWNER_NAME, OWN_NAMES_NORMALIZED, INTERNAL_DOMAINS and OWN_EMAILS, from what the first run wrote."""
    data = tmp_path / "root"
    data.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    _write(
        tmp_path,
        "answers.json",
        {
            "nome_intero": "Alex Demo",
            "caselle": {"work": "alex@demo-co.invalid", "home": "Alex.Home@Mail.invalid"},
            "altre_caselle": ["alex.old@mail.invalid"],
            "domini": ["demo-co.invalid", "@Other-Co.invalid"],
        },
    )
    env = _env(None, data, None)
    env["HOME"] = str(home)
    r = subprocess.run(
        [sys.executable, "-B", str(ROOT / "tools" / "primo_avvio.py"), "--da", str(tmp_path / "answers.json")],
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    own = data / "personal" / "data"
    for name in ("sbk_config.json", "titolare.json", "sb_plaud.json"):
        assert (own / name).is_file(), name

    r = subprocess.run(
        [sys.executable, "-B", "-c", PROBE, str(ROOT), "read"],
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    v = json.loads([x for x in r.stdout.splitlines() if x.startswith("PROBE=")][-1][len("PROBE=") :])
    assert v["OWNER_NAME"] == "Alex Demo"
    assert v["OWN_NAMES_NORMALIZED"] == ["alex demo"]
    assert v["INTERNAL_DOMAINS"] == ["demo-co.invalid", "other-co.invalid"]
    assert v["OWN_EMAILS"] == ["alex.home@mail.invalid", "alex.old@mail.invalid", "alex@demo-co.invalid"]
    assert "sbk.config.json has no" not in r.stderr


def test_the_first_run_entries_are_known_as_read():
    """dati_propri --controlla and the first run see the five keys as read by the code (optional: sbk.config.json is
    the fallback); OWN_EMAILS stays derived by the code from titolare.json."""
    import dati_propri
    import primo_avvio_domande as R

    keys, _files = dati_propri.attesi()
    optional = dati_propri.facoltative()
    for module, key in (
        ("sbk_config", "OWN_NAMES_NORMALIZED"),
        ("sbk_config", "INTERNAL_DOMAINS"),
        ("xs-l2-network-profiles", "NOME_DI_BATTESIMO"),
        ("xs-l3-draft", "NOME_DI_BATTESIMO"),
        ("xs-l3-draft", "DA_TITOLARE"),
    ):
        assert any(v.modulo == module and v.chiave == key for v in R.voci()), (module, key)
        assert key in keys.get(module, set()), (module, key)
        assert key in optional.get(module, set()), (module, key)
    assert any(v.modulo == "sbk_config" and v.chiave == "OWN_EMAILS" and v.nel_codice for v in R.voci())
    # every entry the first run writes has a reader in the code: 0 written and not read
    unread = sorted(
        (v.modulo, R.chiave_vera(v.chiave))
        for v in R.voci()
        if R.chiave_vera(v.chiave) not in keys.get(v.modulo, set())
    )
    assert unread == []
    assert "NOME_OWNER" in keys.get("sb_plaud", set())
    assert {"CASELLE", "ALTRE_CASELLE"} <= keys.get("titolare", set())
