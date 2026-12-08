""







from __future__ import annotations

import importlib.util
import sys
import warnings
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

TESTO = "[TEXT_DETECTED:PIL_HEURISTIC — install tesseract for actual OCR]"


@pytest.fixture(scope="module")
def foto():
    spec = importlib.util.spec_from_file_location(
        "wa_foto_senza_getdata", ROOT / "tools" / "whatsapp" / "wa-l1-extract-photos.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["wa_foto_senza_getdata"] = mod
    spec.loader.exec_module(mod)
    return mod


def _salva(img: Image.Image, percorso: Path) -> str:
    img.save(percorso)
    return str(percorso)


def _bianco_e_nero(percorso: Path) -> str:
    ""
    img = Image.new("RGB", (40, 20), "white")
    img.paste((0, 0, 0), (0, 0, 20, 20))
    return _salva(img, percorso)


def _grigio(percorso: Path) -> str:
    ""
    return _salva(Image.new("RGB", (40, 20), (128, 128, 128)), percorso)


def _senza_avvisi(funzione, *argomenti):
    with warnings.catch_warnings(record=True) as presi:
        warnings.simplefilter("always")
        esito = funzione(*argomenti)
    getdata = [str(w.message) for w in presi if "getdata" in str(w.message)]
    assert getdata == [], f"deprecation warning on getdata: {getdata}"
    deprecazioni = [str(w.message) for w in presi if issubclass(w.category, DeprecationWarning)]
    assert deprecazioni == [], f"deprecation warnings: {deprecazioni}"
    return esito


def test_un_immagine_a_due_toni_dice_che_c_e_testo(foto, tmp_path):
    assert _senza_avvisi(foto._ocr_with_pil_basic, _bianco_e_nero(tmp_path / "bn.png")) == TESTO


def test_un_immagine_grigia_non_dice_niente(foto, tmp_path):
    assert _senza_avvisi(foto._ocr_with_pil_basic, _grigio(tmp_path / "grigio.png")) == ""


def test_un_immagine_vuota_non_dice_niente(foto, monkeypatch):
    ""
    monkeypatch.setattr(foto.Image, "open", lambda percorso: Image.new("RGB", (0, 0)))
    assert _senza_avvisi(foto._ocr_with_pil_basic, "vuota.png") == ""


def test_un_file_che_non_c_e_non_dice_niente(foto, tmp_path):
    assert _senza_avvisi(foto._ocr_with_pil_basic, str(tmp_path / "non-c-e.png")) == ""


def _stretta(misura: tuple[int, int], tipo: str) -> Image.Image:
    ""
    colore = {"nera": (0, 0, 0), "bianca": "white", "grigia": (128, 128, 128)}.get(tipo, "white")
    img = Image.new("RGB", misura, colore)
    if tipo == "due-toni":
        w, h = misura
        img.paste((0, 0, 0), (0, 0, max(1, w // 2), h) if w > 1 else (0, 0, w, max(1, h // 2)))
    return img




STRETTE = [
    ((1, 1), "nera", TESTO),
    ((1, 1), "bianca", TESTO),
    ((1, 1), "grigia", ""),
    ((1, 7), "due-toni", TESTO),
    ((1, 7), "grigia", ""),
    ((7, 1), "due-toni", TESTO),
    ((7, 1), "grigia", ""),
    ((1, 300), "nera", TESTO),
    ((300, 1), "bianca", TESTO),
]


@pytest.mark.parametrize(
    ("misura", "tipo", "atteso"), STRETTE, ids=[f"{m[0]}x{m[1]}-{t}" for m, t, _ in STRETTE]
)
def test_le_immagini_di_un_punto_o_di_una_riga_danno_quello_di_prima(
    foto, tmp_path, misura, tipo, atteso
):
    ""
    percorso = _salva(_stretta(misura, tipo), tmp_path / f"{misura[0]}x{misura[1]}-{tipo}.png")
    assert _senza_avvisi(foto._ocr_with_pil_basic, percorso) == atteso


def test_la_funzione_non_chiama_getdata(foto, tmp_path, monkeypatch):
    ""
    monkeypatch.delattr(Image.Image, "getdata")
    assert foto._ocr_with_pil_basic(_bianco_e_nero(tmp_path / "bn.png")) == TESTO
    assert foto._ocr_with_pil_basic(_grigio(tmp_path / "grigio.png")) == ""
