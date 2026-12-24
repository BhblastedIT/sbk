""





from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))
import sb_impronta  # noqa: E402


@pytest.fixture()
def pacchetto(tmp_path):
    p = tmp_path / "app"
    (p / "Sources" / "SecondBrain").mkdir(parents=True)
    (p / "Package.swift").write_text(
        "// swift-tools-version:6.0\nlet package = 1\n", encoding="utf-8"
    )
    (p / "Sources" / "SecondBrain" / "Store.swift").write_text(
        "/// Lo stato.\nstruct Store {\n    let a = 1 // conta\n}\n", encoding="utf-8"
    )


    (p / f"{sb_impronta.ICONA}.icon").mkdir()
    (p / f"{sb_impronta.ICONA}.icon" / "icon.json").write_text("{}", encoding="utf-8")
    return p


def test_un_commento_cambiato_non_e_un_app_nuova(pacchetto):
    prima = sb_impronta.contenuto_app(pacchetto)
    f = pacchetto / "Sources" / "SecondBrain" / "Store.swift"
    f.write_text(
        f.read_text().replace("/// Lo stato.", "/// Lo stato dell'app, detto meglio.")
        + "\n// fine\n"
    )
    assert sb_impronta.contenuto_app(pacchetto) == prima


def test_il_codice_cambiato_si_vede(pacchetto):
    prima = sb_impronta.contenuto_app(pacchetto)
    f = pacchetto / "Sources" / "SecondBrain" / "Store.swift"
    f.write_text(f.read_text().replace("let a = 1", "let a = 2"))
    assert sb_impronta.contenuto_app(pacchetto) != prima


def test_un_file_nuovo_e_l_icona_contano_la_build_no(pacchetto):
    prima = sb_impronta.contenuto_app(pacchetto)
    (pacchetto / ".build" / "release").mkdir(parents=True)
    (pacchetto / ".build" / "release" / "SecondBrain").write_bytes(b"\x00binario")
    assert sb_impronta.contenuto_app(pacchetto) == prima
    (pacchetto / f"{sb_impronta.ICONA}.icon" / "icon.json").write_text('{"a": 1}', encoding="utf-8")
    dopo_icona = sb_impronta.contenuto_app(pacchetto)
    assert dopo_icona != prima
    (pacchetto / "Sources" / "SecondBrain" / "Nuova.swift").write_text(
        "struct Nuova {}\n", encoding="utf-8"
    )
    assert sb_impronta.contenuto_app(pacchetto) != dopo_icona


def test_senza_pacchetto_l_impronta_e_vuota(tmp_path):
    assert sb_impronta.contenuto_app(tmp_path / "manca") == ""


def test_motore_e_installatore_danno_la_stessa_impronta():
    spec = importlib.util.spec_from_file_location(
        "sb_app_impronta", ROOT / "tools/secondbrain/sb-app.py"
    )
    app = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_impronta"] = app
    spec.loader.exec_module(app)
    imp = app._impronta({}, fresco=True)
    assert imp["contenuto"] == sb_impronta.contenuto_app(ROOT / "tools" / "secondbrain" / "app")
    assert len(imp["contenuto"]) == 12
    testo = (ROOT / "tools" / "secondbrain" / "installa.py").read_text(encoding="utf-8")
    assert '"SBContenutoApp": contenuto_app(PACCHETTO)' in testo


def test_l_icona_cercata_esiste_nel_pacchetto_dell_app():
    ""


    app = ROOT / "tools" / "secondbrain" / "app"
    nome = f"{sb_impronta.ICONA}.icon"
    assert nome in sb_impronta.DENTRO
    icona = app / nome
    assert icona.is_dir(), icona
    assert any(p.is_file() for p in icona.rglob("*")), icona

    testo = (ROOT / "tools" / "secondbrain" / "installa.py").read_text(encoding="utf-8")
    assert "from sb_impronta import ICONA" in testo
    assert 'icona_doc = PACCHETTO / f"{ICONA}.icon"' in testo
    assert not any(r.startswith("ICONA =") for r in testo.splitlines())
