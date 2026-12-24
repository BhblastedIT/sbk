""






import importlib.util
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "tools/email/em-util-inbox-zero.py"


RIPIEGO_LETTO = True



def _carica(monkeypatch, tmp_path, **variabili):
    for nome in ("SB_INBOX_ZERO_DIR", "SBK_INBOX_ZERO_DIR", "SBK_DATA_ROOT"):
        monkeypatch.delenv(nome, raising=False)
    for nome, valore in variabili.items():
        monkeypatch.setenv(nome, str(valore))
    monkeypatch.setenv("HOME", str(tmp_path / "casa"))
    spec = importlib.util.spec_from_file_location("em_util_inbox_zero_cartella", SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_la_variabile_di_sempre_vince(monkeypatch, tmp_path):
    mod = _carica(
        monkeypatch,
        tmp_path,
        SB_INBOX_ZERO_DIR=tmp_path / "a",
        SBK_INBOX_ZERO_DIR=tmp_path / "b",
    )
    assert tmp_path / "a" == mod.DIR


def test_il_nome_di_prima_vale_come_ripiego(monkeypatch, tmp_path):
    mod = _carica(monkeypatch, tmp_path, SBK_INBOX_ZERO_DIR=tmp_path / "b")
    assert (tmp_path / "b" == mod.DIR) is RIPIEGO_LETTO


def test_senza_variabili_una_cartella_sotto_la_casa(monkeypatch, tmp_path):
    mod = _carica(monkeypatch, tmp_path)
    assert str(mod.DIR).startswith(str(tmp_path / "casa"))
