"""SBK test configuration.

Every test runs on a fake, empty data root and on temporary folders for the files the code can write outside the repo,
unless the command that starts pytest gives them. It also loads the modules whose file names have hyphens, so a test
can write ``from conftest import xs_index``.

The shape follows the test configuration of the source the product comes from, without its machine-only guards (the git
variables of the caller, the files that must not be opened, the secrets of the caller's keychain): those stay there.
"""

import atexit
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "tools", ROOT / "tools" / "cross-source"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

#: Reading the real data is a choice of the test: the mark `@pytest.mark.dato_vero`. A marked test runs only when the
#: command points both roots at the real data; otherwise it is skipped and says why.
DATO_VERO = Path.home() / ".sbk-data"
RADICE_FINTA = False
if not os.environ.get("SBK_DATA_ROOT") and not os.environ.get("SBK_DATA"):
    #: resolved, because on macOS the temporary folder `/var/...` leads to `/private/var/...`
    _radice_finta = Path(tempfile.gettempdir()).resolve() / f"sbk-prove-dato-{os.getpid()}-{os.urandom(4).hex()}"
    _radice_finta.mkdir(parents=True, exist_ok=True)
    atexit.register(shutil.rmtree, str(_radice_finta), True)
    os.environ["SBK_DATA_ROOT"] = str(_radice_finta)
    os.environ["SBK_DATA"] = str(_radice_finta)
    os.environ["SBK_PROVE_RADICE_FINTA"] = "1"
    RADICE_FINTA = True
elif not os.environ.get("SBK_DATA_ROOT"):
    os.environ["SBK_DATA_ROOT"] = os.environ["SBK_DATA"]
elif not os.environ.get("SBK_DATA"):
    os.environ["SBK_DATA"] = os.environ["SBK_DATA_ROOT"]


def sul_dato_vero() -> bool:
    """Do both roots point at the real data? Only then a test marked `dato_vero` runs."""
    vero = DATO_VERO.resolve()
    return all(
        Path(os.environ[v]).is_absolute() and Path(os.environ[v]).resolve() == vero
        for v in ("SBK_DATA_ROOT", "SBK_DATA")
    )


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "segreti_finti(**valori): the test needs variables with a secret's name, with these fake values",
    )
    config.addinivalue_line("markers", "env_finto: the test reads a fake .env in tmp_path")
    config.addinivalue_line(
        "markers",
        "dato_vero: the test reads the real data (~/.sbk-data); it runs only with SBK_DATA_ROOT and SBK_DATA on the "
        "real data in the command, otherwise it is skipped",
    )


@pytest.fixture(autouse=True)
def _segreti_finti(request, monkeypatch):
    segno = request.node.get_closest_marker("segreti_finti")
    if segno is not None:
        for nome, valore in segno.kwargs.items():
            monkeypatch.setenv(nome, str(valore))
    if request.node.get_closest_marker("env_finto") is not None:
        monkeypatch.delenv("PYTHON_DOTENV_DISABLED", raising=False)
    else:
        monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")


def pytest_report_header(config):
    if RADICE_FINTA:
        return ["data root: fake and empty, set by the tests (the command gave none)"]
    if sul_dato_vero():
        return ["data root: the REAL data, asked in the command"]
    return ["data root: the one in the command"]


def pytest_runtest_setup(item):
    if item.get_closest_marker("dato_vero") and not sul_dato_vero():
        pytest.skip("reads the real data: start it with SBK_DATA_ROOT and SBK_DATA on the real data; here it is fake")


#: The language of the tests. SBK starts in English (`sb_nome_app.LINGUA`), while most tests come from the source, whose
#: edition is Italian, and check its Italian sentences without fixing the language. So the tests run with the edition's
#: language set to Italian: `SB_LINGUA=it` in the environment (child processes inherit it) and
#: `sb_lingua.lingua_dell_edizione` answering "it" (it is cached, so the function itself is replaced). Set here, before
#: any module is loaded, so what a module computes when imported is Italian too. The tests of SBK's own English start
#: are listed in `_PROVE_IN_INGLESE`: for them the fixture below puts back the edition's language.
_SECONDBRAIN_DIR = ROOT / "tools" / "secondbrain"
if str(_SECONDBRAIN_DIR) not in sys.path:
    sys.path.append(str(_SECONDBRAIN_DIR))
os.environ["SB_LINGUA"] = "it"
try:
    import sb_lingua as _sb_lingua

    _EDIZIONE_VERA = _sb_lingua.lingua_dell_edizione
    _sb_lingua.lingua_dell_edizione = lambda: "it"
except Exception:  # noqa: BLE001 -- without the module there is no language to fix
    _sb_lingua = None
    _EDIZIONE_VERA = None

#: test files that check SBK's own start in the edition's language (English)
_PROVE_IN_INGLESE: frozenset = frozenset(
    {"test_dati_propri.py", "test_kit_english_cli_aliases.py", "test_kit_english_runtime.py"}
)


@pytest.fixture(autouse=True)
def _lingua_delle_prove(request, monkeypatch):
    if _sb_lingua is None:
        return
    nome = Path(str(request.node.fspath)).name
    if nome in _PROVE_IN_INGLESE:
        monkeypatch.delenv("SB_LINGUA", raising=False)
        monkeypatch.setattr(_sb_lingua, "lingua_dell_edizione", _EDIZIONE_VERA)
    else:
        monkeypatch.setenv("SB_LINGUA", "it")
        monkeypatch.setattr(_sb_lingua, "lingua_dell_edizione", lambda: "it")


#: session diaries are counted as absent, and `launchctl` is never asked about the Mac's services
if not os.environ.get("SB_DIARI_CHIUSI"):
    os.environ["SB_DIARI_CHIUSI"] = "1"
if not os.environ.get("SB_LAUNCHCTL_MUTO"):
    os.environ["SB_LAUNCHCTL_MUTO"] = "1"

#: the failure queue of the tests is a temporary file, also for the scripts the tests start (they inherit it)
if "SBK_CODA_FALLITI" not in os.environ:
    _coda_prove = Path(tempfile.gettempdir()) / f"sbk-prove-coda-{os.getpid()}-{os.urandom(4).hex()}"
    atexit.register(shutil.rmtree, str(_coda_prove), True)
    os.environ["SBK_CODA_FALLITI"] = str(_coda_prove / "failure-queue.json")

#: your own data (tools/dati_propri.py) are fake in the tests: placeholders in tests/fixtures/privato/. Set before the
#: loads below, because modules read them when imported. Real cases stay in your own data folder, <data root>/personal/data
#: (sb_personal.CARTELLA_DATI), and SBK_CASI_VERI_DIR points there.
if "SBK_CASI_VERI_DIR" not in os.environ:
    if os.environ.get("SBK_PRIVATE_DIR"):
        _casi_veri = Path(os.environ["SBK_PRIVATE_DIR"])
    elif os.environ.get("SBK_DATA_ROOT") and not RADICE_FINTA:
        _casi_veri = Path(os.environ["SBK_DATA_ROOT"]) / "personal" / "data"
    else:
        _casi_veri = DATO_VERO / "personal" / "data"
    os.environ["SBK_CASI_VERI_DIR"] = str(_casi_veri)
os.environ["SBK_PRIVATE_DIR"] = str(Path(__file__).resolve().parent / "fixtures" / "privato")

#: the roots the tests could write for real go to a temporary folder, created only if a test writes there
_radici_prove = Path(tempfile.gettempdir()) / f"sbk-prove-radici-{os.getpid()}-{os.urandom(4).hex()}"
atexit.register(shutil.rmtree, str(_radici_prove), True)
for _var, _dove in (
    ("SBK_JOBS_ROOT", "jobs"),
    ("SB_AVVISI_DETTI", "avvisi/detti.json"),
    ("SB_AVVISI_REGISTRO", "avvisi/registro.json"),
    ("SBK_CLICKUP_CURSORE", "clickup-cursore.json"),
    ("SB_PAGINE_BASE", "pagine"),
    ("SB_PAGINE_SCELTE", "pagine/scelte"),
    ("SBK_CONTROLLI_DIR", "controlli"),
    ("SBK_CONTROLLI_LOCK", "locks/controlli.lock"),
    ("SBK_DA_RIPRENDERE", "da-riprendere"),
    ("SBK_LAUNCH_AGENTS", "launch-agents"),
    ("SB_REGOLE_MAC_DIR", "regole-mac"),
):
    if not os.environ.get(_var):
        os.environ[_var] = str(_radici_prove / _dove)

TOOLS_DIR = ROOT / "tools"
CROSS_SOURCE_DIR = TOOLS_DIR / "cross-source"
EMAIL_DIR = TOOLS_DIR / "email"
SLACK_DIR = TOOLS_DIR / "slack"
WHATSAPP_DIR = TOOLS_DIR / "whatsapp"


def load_module(name: str, filepath: Path):
    """Load a Python module from a file path (supports hyphens in the path)."""
    spec = importlib.util.spec_from_file_location(name, filepath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


#: modules with hyphens in the file name, loaded once for the tests that import them from here. A module that does not
#: load leaves its name out: only the tests that import that name fail, and they say which one.
_DA_CARICARE = (
    ("xs_merge", "xs_l2_merge", CROSS_SOURCE_DIR / "xs-l2-merge.py"),
    ("xs_people_universe", "xs_l2_people_universe", CROSS_SOURCE_DIR / "xs-l2-people-universe.py"),
    ("name_variants", "name_variants", CROSS_SOURCE_DIR / "name_variants.py"),
    ("xs_entity", "xs_l2_entity_resolve", CROSS_SOURCE_DIR / "xs-l2-entity-resolve.py"),
    ("xs_common", "xs_l3_common", CROSS_SOURCE_DIR / "xs_l3_common.py"),
    ("xs_index", "xs_l3_index", CROSS_SOURCE_DIR / "xs-l3-index.py"),
    ("xs_search", "xs_l3_search", CROSS_SOURCE_DIR / "xs-l3-search.py"),
    ("xs_extract", "xs_l3_extract", CROSS_SOURCE_DIR / "xs-l3-extract.py"),
    ("xs_graph", "xs_l3_graph", CROSS_SOURCE_DIR / "xs-l3-graph.py"),
    ("xs_resolve", "xs_l3_resolve", CROSS_SOURCE_DIR / "xs-l3-resolve.py"),
    ("xs_tasks", "xs_l3_tasks", CROSS_SOURCE_DIR / "xs-l3-tasks.py"),
    ("xs_extract_rel", "xs_l3_extract_relationships", CROSS_SOURCE_DIR / "xs-l3-extract-relationships.py"),
    ("xs_annotate", "xs_l3_annotate", CROSS_SOURCE_DIR / "xs-l3-annotate.py"),
    ("xs_resolve_names", "xs_l2_resolve_names", CROSS_SOURCE_DIR / "xs-l2-resolve-names.py"),
    ("query_preprocessor", "query_preprocessor", CROSS_SOURCE_DIR / "query_preprocessor.py"),
    ("text_utils", "text_utils", TOOLS_DIR / "text_utils.py"),
    ("em_enrich", "em_l1_enrich", EMAIL_DIR / "em-l1-enrich.py"),
    ("xs_contacts_enrich", "xs_l1_contacts_enrich", CROSS_SOURCE_DIR / "xs-l1-contacts-enrich.py"),
    ("sl_enrich", "sl_l1_enrich", SLACK_DIR / "sl-l1-enrich.py"),
    ("xs_pipeline", "xs_pipeline_run", CROSS_SOURCE_DIR / "xs-pipeline-run.py"),
    ("xs_decay", "xs_l3_decay", CROSS_SOURCE_DIR / "xs-l3-decay.py"),
    ("plaud_quality", "plaud_quality", CROSS_SOURCE_DIR / "plaud_quality.py"),
    ("knowledge_schema", "knowledge_schema", CROSS_SOURCE_DIR / "knowledge_schema.py"),
    ("xs_knowledge_extract", "xs_l2_knowledge_extract", CROSS_SOURCE_DIR / "xs-l2-knowledge-extract.py"),
    ("xs_knowledge_conflict", "xs_knowledge_conflict", CROSS_SOURCE_DIR / "xs_knowledge_conflict.py"),
    ("xs_splink_resolve", "xs_l6_splink_resolve", CROSS_SOURCE_DIR / "xs-l6-splink-resolve.py"),
    ("golden_record", "golden_record", CROSS_SOURCE_DIR / "golden_record.py"),
    ("wa_l1_enrich", "wa_l1_enrich", WHATSAPP_DIR / "wa-l1-enrich.py"),
    ("wa_l0l3_full", "wa_l0l3_full", WHATSAPP_DIR / "wa-l0l3-full.py"),
)
for _nome, _modulo, _file in _DA_CARICARE:
    if not _file.is_file():
        continue
    try:
        globals()[_nome] = load_module(_modulo, _file)
    except Exception:  # noqa: BLE001 -- one module that does not load must not stop every test
        sys.modules.pop(_modulo, None)

#: the sessions' demand ring (`sbk_resources.DEMAND_HISTORY`) follows the data root in the tests
_DOMANDA_PROVE = Path(os.environ["SBK_DATA_ROOT"]) / "runtime" / "demand-history.jsonl"
try:
    import sbk_resources as _risorse

    _risorse.DEMAND_HISTORY = _DOMANDA_PROVE
except Exception:  # noqa: BLE001 -- without the module there is nothing to move
    pass


@pytest.fixture(autouse=True)
def _domanda_nella_radice(monkeypatch):
    try:
        import sbk_resources
    except Exception:  # noqa: BLE001 -- without the module there is nothing to move
        return
    monkeypatch.setattr(sbk_resources, "DEMAND_HISTORY", _DOMANDA_PROVE)
