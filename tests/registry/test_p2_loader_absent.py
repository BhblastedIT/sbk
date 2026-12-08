""




import pathlib
import sys
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))

from registry.launch import _default_perimeter_check  # noqa: E402


class _Job:
    ""

    def __init__(self, perimeter):
        self.perimeter = perimeter


def test_perimeter_denied_when_loader_import_fails(monkeypatch):


    monkeypatch.setitem(sys.modules, "security", types.ModuleType("security"))
    monkeypatch.delitem(sys.modules, "security.perimeter_loader", raising=False)
    assert _default_perimeter_check(_Job("qualsiasi-sorgente")) is False


def test_no_perimeter_declared_passes():

    assert _default_perimeter_check(_Job(None)) is True
