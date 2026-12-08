""







from __future__ import annotations

import json

import pytest

import sbk_config


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(sbk_config, "CASCADE_DEBOUNCE", {"slack": 60, "email": 120})
    monkeypatch.setattr(sbk_config, "NOISE_DOMAINS", {"rumore.example"})
    monkeypatch.setattr(sbk_config, "INTERNAL_DOMAINS", {"interno.example"})
    return tmp_path


def _scrivi(cartella, contenuto):
    p = cartella / "sbk-settings.json"
    p.write_text(
        contenuto if isinstance(contenuto, str) else json.dumps(contenuto), encoding="utf-8"
    )


def _stato():
    return (
        dict(sbk_config.CASCADE_DEBOUNCE),
        set(sbk_config.NOISE_DOMAINS),
        set(sbk_config.INTERNAL_DOMAINS),
    )


def test_senza_file_non_cambia_niente(cfg):
    prima = _stato()
    sbk_config._load_runtime_settings()
    assert _stato() == prima


def test_le_tre_correzioni_si_applicano(cfg):
    _scrivi(
        cfg,
        {
            "cascade_debounce": {"slack": 30, "email": 90.7},
            "noise_domains_extra": [" Spam.EXAMPLE ", ""],
            "internal_domains_extra": ["Altro.Example"],
        },
    )
    sbk_config._load_runtime_settings()
    assert sbk_config.CASCADE_DEBOUNCE == {"slack": 30, "email": 90}
    assert {"rumore.example", "spam.example"} == sbk_config.NOISE_DOMAINS
    assert {"interno.example", "altro.example"} == sbk_config.INTERNAL_DOMAINS


def test_valori_di_tipo_sbagliato_si_saltano(cfg):
    _scrivi(
        cfg,
        {
            "cascade_debounce": {"slack": "trenta", "email": 45},
            "noise_domains_extra": "spam.example",
            "internal_domains_extra": [3, None, "ok.example"],
        },
    )
    sbk_config._load_runtime_settings()
    assert sbk_config.CASCADE_DEBOUNCE == {"slack": 60, "email": 45}
    assert {"rumore.example"} == sbk_config.NOISE_DOMAINS
    assert {"interno.example", "ok.example"} == sbk_config.INTERNAL_DOMAINS


@pytest.mark.parametrize("contenuto", ["{non e' json", "[1, 2, 3]", '"testo"'])
def test_file_rotto_o_non_oggetto_non_cambia_niente(cfg, contenuto):
    _scrivi(cfg, contenuto)
    prima = _stato()
    sbk_config._load_runtime_settings()
    assert _stato() == prima
