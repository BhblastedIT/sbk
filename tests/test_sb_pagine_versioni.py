""







import importlib.util
import json
import os
import time

import pytest

QUI = os.path.dirname(os.path.abspath(__file__))
MOTORE = os.path.join(os.path.dirname(QUI), "tools", "secondbrain", "sb_pagine.py")
URL = "https://claude.ai/artifact/Artefattofintoesempiox"


@pytest.fixture
def pagine(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_PAGINE_BASE", str(tmp_path))
    spec = importlib.util.spec_from_file_location(f"sb_pagine_versioni_{time.time_ns()}", MOTORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _hook(pagine, vid="1795628565-8c21", seq=7, quando=None):
    testo = json.dumps({"url": URL, "version": vid, "seq": seq})
    return pagine._pubblicazione_strutturata(
        {"file_path": "/x/p.html"}, testo, quando, "s1", "/x", "hook"
    )


def test_l_hook_legge_id_e_numero_di_versione(pagine):
    e = _hook(pagine)
    assert e["vid"] == "1795628565-8c21"
    assert e["versione"] == 7
    assert e["chiave"] == "p:Artefattofintoesempiox:1795628565-8c21"
    assert pagine._epoch(e["quando"]) == 1795628565


def test_un_version_che_non_e_un_id_non_diventa_un_id(pagine):
    e = _hook(pagine, vid="bozza", seq=None, quando=1795628000.0)
    assert e["vid"] == "" and e["versione"] is None


def test_hook_senza_id_e_transcript_con_id_sono_una_versione_sola(pagine):
    vecchio = {
        "tipo": "pubblica",
        "id": "Artefattofintoesempiox",
        "chiave": "p:Artefattofintoesempiox:2026-11-24T10:00:03+00:00",
        "vid": "",
        "quando": "2026-11-24T10:00:03+00:00",
        "slot": "conto-uno",
    }
    t = pagine._epoch("2026-11-24T10:00:00+00:00")
    dal_transcript = {
        "tipo": "pubblica",
        "id": "Artefattofintoesempiox",
        "chiave": f"p:Artefattofintoesempiox:{int(t)}-aa11",
        "vid": f"{int(t)}-aa11",
        "quando": "2026-11-24T10:00:00+00:00",
    }
    lontano = dict(
        vecchio,
        chiave="p:Artefattofintoesempiox:2026-11-24T12:00:00+00:00",
        quando="2026-11-24T12:00:00+00:00",
    )
    uniti = pagine._unisci_eventi([vecchio, lontano], [dal_transcript])
    assert len(uniti) == 2
    con_id = [e for e in uniti if e["vid"]]
    assert len(con_id) == 1 and con_id[0]["slot"] == "conto-uno"
    assert [e for e in uniti if not e["vid"]][0]["quando"] == "2026-11-24T12:00:00+00:00"


def test_la_copia_si_rinnova_quando_cambia_la_versione_anche_senza_id(pagine, tmp_path):
    src = tmp_path / "src.html"
    src.write_text("<p>uno</p>")
    riga = {
        "id": "Artefattofintoesempiox",
        "versioni": [
            {"vid": "", "quando": "2026-11-24T10:00:00+00:00", "principale": str(src), "files": {}}
        ],
    }
    assert pagine.copia_pagina(riga, {}).get("copia")
    src.write_text("<p>due</p>")
    riga["versioni"].append(
        {"vid": "", "quando": "2026-11-25T10:00:00+00:00", "principale": str(src), "files": {}}
    )
    assert pagine.copia_pagina(riga, {}).get("copia")
    copiato = (tmp_path / "Artefattofintoesempiox" / "src.html").read_text()
    assert copiato == "<p>due</p>"
    meta = json.loads((tmp_path / "Artefattofintoesempiox" / "copia.json").read_text())
    assert meta["versione_id"] == "2026-11-25T10:00:00+00:00"


def test_una_pagina_creata_da_un_tipo_entra_nel_registro(pagine):
    ""

    testo = (
        f"Created a new Artifact at {URL} (version 1795784495-f969) from the Artifact type "
        "https://claude.ai/artifact/Tipofintoesempiodeck01 (release 1795728923-7a5b)."
    )
    inp = {"type_url": "https://claude.ai/artifact/Tipofintoesempiodeck01", "title": "Deck"}
    e = pagine._evento_pubblica("Artifact", inp, testo, None, "s1", "/x", "hook")
    assert e["id"] == "Artefattofintoesempiox"
    assert e["vid"] == "1795784495-f969"
    assert e["titolo_input"] == "Deck"


def test_un_rifiuto_della_creazione_da_tipo_non_entra(pagine):
    inp = {"type_url": "https://claude.ai/artifact/Tipofintoesempiodeck01", "title": "Deck"}
    assert (
        pagine._evento_pubblica(
            "Artifact", inp, "Publish refused: nothing was published", None, "s1", "/x", "hook"
        )
        is None
    )
