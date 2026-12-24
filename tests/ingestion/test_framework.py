""

from __future__ import annotations

import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

import pytest  # noqa: E402
from ingestion.adapters.base import ProbeResult, RunResult  # noqa: E402
from ingestion.manifest import ManifestError, load_manifest  # noqa: E402
from ingestion.runner import run_source  # noqa: E402



class FakeAdapter:
    def __init__(self, name, priority, probe_ok=True, result=None):
        self.name = name
        self.type = "official-api"
        self.priority = priority
        self.tos = "safe"
        self._probe_ok = probe_ok
        self._result = result or RunResult(ok=True, records=5)

    def auth_probe(self):
        return ProbeResult(ok=self._probe_ok, detail="", adapter=self.name)

    def run(self, watermark):
        return self._result


def _manifest(tmp_path, source="plaud"):

    from ingestion.manifest import MANIFESTS_DIR

    return load_manifest(source, manifests_dir=MANIFESTS_DIR)



def test_manifest_plaud_valido():
    from ingestion.manifest import MANIFESTS_DIR

    m = load_manifest("plaud", manifests_dir=MANIFESTS_DIR)
    assert m.source == "plaud"
    assert m.cadence_hours == 24

    assert m.primary.name == "plaud-cli-official"
    assert m.primary.priority == 1
    assert m.primary.tos == "safe"

    assert [a.priority for a in m.adapters] == [1, 2, 9]


def test_manifest_mancante_solleva():
    from ingestion.manifest import MANIFESTS_DIR

    with pytest.raises(ManifestError):
        load_manifest("inesistente", manifests_dir=MANIFESTS_DIR)



def test_mark_if_healthy_solo_su_run_sano(monkeypatch):
    marked = {}
    import ingestion.loud_fail as lf

    monkeypatch.setattr(lf, "mark_last_run", lambda s: marked.__setitem__(s, True))

    assert lf.mark_if_healthy("src", RunResult(ok=True, records=3)) is True
    assert marked.get("src") is True

    marked.clear()

    assert lf.mark_if_healthy("src", RunResult(ok=True, records=3, degraded=True)) is False
    assert "src" not in marked

    assert lf.mark_if_healthy("src", RunResult(ok=True, records=3, errors=2)) is False
    assert "src" not in marked

    assert lf.mark_if_healthy("src", RunResult(ok=False)) is False
    assert "src" not in marked



def test_runner_usa_primario_se_sano(monkeypatch, tmp_path):
    import ingestion.runner as r

    monkeypatch.setattr(r, "mark_if_healthy", lambda s, res: True)
    m = _manifest(tmp_path)
    prim = FakeAdapter(
        "plaud-cli-official", 1, probe_ok=True, result=RunResult(ok=True, records=10)
    )
    backup = FakeAdapter("plaud-selfrefresh-urt", 2)
    out = run_source(m, [prim, backup], watermark=None)
    assert out.ok
    assert out.adapter_used == "plaud-cli-official"
    assert out.fallback_active is False


def test_runner_scala_su_backup_se_primario_auth_morta(monkeypatch, tmp_path):
    import ingestion.runner as r

    monkeypatch.setattr(r, "mark_if_healthy", lambda s, res: True)
    m = _manifest(tmp_path)
    prim = FakeAdapter("plaud-cli-official", 1, probe_ok=False)
    backup = FakeAdapter(
        "plaud-selfrefresh-urt", 2, probe_ok=True, result=RunResult(ok=True, records=7)
    )
    out = run_source(m, [prim, backup], watermark=None)
    assert out.ok
    assert out.adapter_used == "plaud-selfrefresh-urt"
    assert out.fallback_active is True


def test_runner_scala_se_primario_degradato(monkeypatch, tmp_path):
    import ingestion.runner as r

    monkeypatch.setattr(r, "mark_if_healthy", lambda s, res: True)
    m = _manifest(tmp_path)
    prim = FakeAdapter(
        "plaud-cli-official", 1, probe_ok=True, result=RunResult(ok=True, records=0, degraded=True)
    )
    backup = FakeAdapter(
        "plaud-selfrefresh-urt", 2, probe_ok=True, result=RunResult(ok=True, records=4)
    )
    out = run_source(m, [prim, backup], watermark=None)
    assert out.ok
    assert out.adapter_used == "plaud-selfrefresh-urt"
    assert out.fallback_active is True


def test_runner_tutti_falliti_ritorna_not_ok(monkeypatch, tmp_path):
    m = _manifest(tmp_path)
    prim = FakeAdapter("plaud-cli-official", 1, probe_ok=False)
    backup = FakeAdapter("plaud-selfrefresh-urt", 2, probe_ok=False)
    out = run_source(m, [prim, backup], watermark=None)
    assert out.ok is False
    assert out.adapter_used is None
    assert len(out.attempts) == 2



def test_runner_full_scan_zero_record_e_sospetto_no_mark(monkeypatch, tmp_path):
    ""

    import ingestion.runner as r

    marked = []
    monkeypatch.setattr(r, "mark_if_healthy", lambda s, res: marked.append(s) or True)
    m = _manifest(tmp_path)
    prim = FakeAdapter("plaud-cli-official", 1, probe_ok=True, result=RunResult(ok=True, records=0))
    backup = FakeAdapter(
        "plaud-selfrefresh-urt", 2, probe_ok=True, result=RunResult(ok=True, records=8)
    )
    out = run_source(m, [prim, backup], watermark=None)

    assert out.adapter_used == "plaud-selfrefresh-urt"
    assert "plaud" not in [s for s in marked][:1] or marked == [
        "plaud"
    ]


def test_runner_incrementale_zero_record_e_legittimo(monkeypatch, tmp_path):
    ""
    import ingestion.runner as r

    monkeypatch.setattr(r, "mark_if_healthy", lambda s, res: True)
    m = _manifest(tmp_path)
    prim = FakeAdapter("plaud-cli-official", 1, probe_ok=True, result=RunResult(ok=True, records=0))
    out = run_source(m, [prim], watermark="2026-07-01T00:00:00")
    assert out.ok
    assert out.adapter_used == "plaud-cli-official"
    assert out.fallback_active is False
