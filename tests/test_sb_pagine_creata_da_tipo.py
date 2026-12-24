""







import importlib.util
import json
import os
import time

import pytest

QUI = os.path.dirname(os.path.abspath(__file__))
MOTORE = os.path.join(os.path.dirname(QUI), "tools", "secondbrain", "sb_pagine.py")
URL = "https://claude.ai/artifact/Artefattofintoesempiox"
TIPO = "https://claude.ai/artifact/Tipofintoesempiodeck01"


@pytest.fixture
def pagine(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_PAGINE_BASE", str(tmp_path))
    spec = importlib.util.spec_from_file_location(f"sb_pagine_tipo_{time.time_ns()}", MOTORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_la_creazione_da_un_tipo_con_le_istruzioni_entra(pagine):
    testo = json.dumps(
        {
            "url": URL,
            "version": "1795815330-6f07",
            "instructions": "If a publish is refused, follow the refusal. Never publish index.html.",
        }
    )
    e = pagine._evento_pubblica(
        "Artifact", {"type_url": TIPO, "title": "Prova"}, testo, None, "s1", "/x", "hook"
    )
    assert e is not None
    assert e["id"] == "Artefattofintoesempiox"
    assert e["vid"] == "1795815330-6f07"


def test_un_rifiuto_senza_versione_resta_fuori(pagine):
    testo = json.dumps({"url": URL, "message": "Publish refused: the artifact changed"})
    e = pagine._evento_pubblica(
        "Artifact", {"file_path": "/x/p.html"}, testo, None, "s1", "/x", "hook"
    )
    assert e is None


def test_la_frase_di_creazione_resta_letta(pagine):
    testo = (
        f"Created a new Artifact at {URL} (version 1795815330-6f07) from the Artifact type {TIPO}"
    )
    e = pagine._evento_pubblica("Artifact", {"type_url": TIPO}, testo, None, "s1", "/x", "hook")
    assert e is not None and e["vid"] == "1795815330-6f07"
