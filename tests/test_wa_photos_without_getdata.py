"""Basic in-photo text detection (`_ocr_with_pil_basic` of `wa-l1-extract-photos.py`) without `getdata()`.

Pillow deprecates `Image.getdata()` from 12.1 and removes it in 14: the function's `except Exception` would make it
return "" in silence for every photo. The pixel list only told whether the image was empty, and the size already
says that. Here we check the result stays the same and that no deprecation warning fires. Images are generated in
the test.
"""

from __future__ import annotations

import importlib.util
import sys
import warnings
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

TEXT = "[TEXT_DETECTED:PIL_HEURISTIC — install tesseract for actual OCR]"


@pytest.fixture(scope="module")
def photo():
    spec = importlib.util.spec_from_file_location(
        "wa_photos_without_getdata", ROOT / "tools" / "whatsapp" / "wa-l1-extract-photos.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["wa_photos_without_getdata"] = mod
    spec.loader.exec_module(mod)
    return mod


def _save(img: Image.Image, path: Path) -> str:
    img.save(path)
    return str(path)


def _black_and_white(path: Path) -> str:
    """Half black and half white: everything at the extremes, like a page of text."""
    img = Image.new("RGB", (40, 20), "white")
    img.paste((0, 0, 0), (0, 0, 20, 20))
    return _save(img, path)


def _gray(path: Path) -> str:
    """All medium gray: nothing at the extremes."""
    return _save(Image.new("RGB", (40, 20), (128, 128, 128)), path)


def _without_warnings(func, *args):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = func(*args)
    getdata = [str(w.message) for w in caught if "getdata" in str(w.message)]
    assert getdata == [], f"getdata deprecation warning: {getdata}"
    deprecations = [str(w.message) for w in caught if issubclass(w.category, DeprecationWarning)]
    assert deprecations == [], f"deprecation warnings: {deprecations}"
    return result


def test_a_two_tone_image_says_there_is_text(photo, tmp_path):
    assert (
        _without_warnings(photo._ocr_with_pil_basic, _black_and_white(tmp_path / "bw.png")) == TEXT
    )


def test_a_gray_image_says_nothing(photo, tmp_path):
    assert _without_warnings(photo._ocr_with_pil_basic, _gray(tmp_path / "gray.png")) == ""


def test_an_empty_image_says_nothing(photo, monkeypatch):
    """Zero by zero: before, the pixel list was empty and the function returned ""; now the size says it."""
    monkeypatch.setattr(photo.Image, "open", lambda path: Image.new("RGB", (0, 0)))
    assert _without_warnings(photo._ocr_with_pil_basic, "empty.png") == ""


def test_a_missing_file_says_nothing(photo, tmp_path):
    assert _without_warnings(photo._ocr_with_pil_basic, str(tmp_path / "not-here.png")) == ""


def _narrow(size: tuple[int, int], kind: str) -> Image.Image:
    """One-pixel or single-row images: black, white, gray, or half black and half white."""
    color = {"black": (0, 0, 0), "white": "white", "gray": (128, 128, 128)}.get(kind, "white")
    img = Image.new("RGB", size, color)
    if kind == "two-tone":
        w, h = size
        img.paste((0, 0, 0), (0, 0, max(1, w // 2), h) if w > 1 else (0, 0, w, max(1, h // 2)))
    return img


#: (size, kind, expected): the result the old function with getdata() gave on each shape; it must not change
NARROW = [
    ((1, 1), "black", TEXT),
    ((1, 1), "white", TEXT),
    ((1, 1), "gray", ""),
    ((1, 7), "two-tone", TEXT),
    ((1, 7), "gray", ""),
    ((7, 1), "two-tone", TEXT),
    ((7, 1), "gray", ""),
    ((1, 300), "black", TEXT),
    ((300, 1), "white", TEXT),
]


@pytest.mark.parametrize(
    ("size", "kind", "expected"), NARROW, ids=[f"{s[0]}x{s[1]}-{k}" for s, k, _ in NARROW]
)
def test_one_pixel_or_single_row_images_give_the_old_result(photo, tmp_path, size, kind, expected):
    """A stricter size check (for example fewer than two pixels per side) would make them come back empty."""
    path = _save(_narrow(size, kind), tmp_path / f"{size[0]}x{size[1]}-{kind}.png")
    assert _without_warnings(photo._ocr_with_pil_basic, path) == expected


def test_the_function_does_not_call_getdata(photo, tmp_path, monkeypatch):
    """With Pillow 14 `getdata` is gone: removing it must leave the same result."""
    monkeypatch.delattr(Image.Image, "getdata")
    assert photo._ocr_with_pil_basic(_black_and_white(tmp_path / "bw.png")) == TEXT
    assert photo._ocr_with_pil_basic(_gray(tmp_path / "gray.png")) == ""
