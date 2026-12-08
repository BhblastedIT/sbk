""






from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
FILE = TOOLS_DIR / "linkedin" / "li-l0-import-export.py"


def _modulo():
    spec = importlib.util.spec_from_file_location("li_l0_import_export_prova", FILE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _prepara(monkeypatch, tmp_path: Path, argv: list[str]):
    mod = _modulo()
    raw = tmp_path / "raw"
    (raw / "export-finto").mkdir(parents=True)
    uscita = tmp_path / "uscita-che-non-deve-nascere"
    segnati: list[str] = []
    monkeypatch.setattr(mod, "LINKEDIN_RAW_DIR", raw)
    monkeypatch.setattr(mod, "OUTPUT_DIR", uscita)
    monkeypatch.setattr(mod, "mark_last_run", segnati.append)
    monkeypatch.setattr(sys, "argv", ["li-l0-import-export.py", "--source", "export-finto", *argv])
    return mod, uscita, segnati


def test_a_secco_non_crea_la_cartella_e_non_segna_il_giro(monkeypatch, tmp_path):
    mod, uscita, segnati = _prepara(monkeypatch, tmp_path, ["--dry-run"])
    mod.main()
    assert not uscita.exists()
    assert segnati == []


def test_il_giro_vero_segna_ancora_il_giro(monkeypatch, tmp_path):
    mod, uscita, segnati = _prepara(monkeypatch, tmp_path, [])
    mod.main()
    assert uscita.is_dir()
    assert segnati == ["linkedin-export"]


def test_da_riga_di_comando_a_secco_salta_il_decoratore():
    testo = FILE.read_text(encoding="utf-8")
    coda = testo[testo.index('if __name__ == "__main__":') :]
    assert '"--dry-run" in sys.argv[1:]' in coda
    assert "main()" in coda
