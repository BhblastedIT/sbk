""







from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "secondbrain"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import sb_pagine  # noqa: E402

SEI = (
    "sessione_al_momento",
    "ultima_lettura",
    "cambi_terminale",
    "abbonamento_in_uso",
    "abbonamento_del_terminale",
    "galleria_in_uso",
)

DI_PRIMA = (
    "session",
    "sessione",
    "terminal",
    "terminale",
    "rebuilt",
    "ricostruito",
    "read from",
    "letto da",
)


@pytest.mark.parametrize("chiave", SEI)
def test_le_sei_frasi_dicono_quanto_e_sicuro_e_che_cosa_fare(chiave):
    for frase in sb_pagine.COME[chiave]:
        basso = frase.lower()
        assert not any(p in basso for p in DI_PRIMA), (chiave, frase)
        assert "online" in basso, "dicono che cosa succede aprendo la pagina online"
        assert ":" not in frase and "—" not in frase


def test_sicure_e_probabili_restano_distinte():
    ""
    sicure = {
        sb_pagine.COME[k]
        for k in (
            "sessione_al_momento",
            "abbonamento_in_uso",
            "abbonamento_del_terminale",
            "galleria_in_uso",
        )
    }
    probabili = {sb_pagine.COME[k] for k in ("ultima_lettura", "cambi_terminale")}
    assert len(sicure) == 1 and len(probabili) == 1 and sicure != probabili
    ((it, en),) = probabili
    assert "prova gli altri" in it and "try the others" in en


@pytest.mark.parametrize("chiave", SEI)
def test_le_righe_vecchie_ritrovano_la_chiave(chiave):
    for frase in sb_pagine.COME_PRIMA[chiave]:
        assert sb_pagine._chiave_da_frase(frase) == (chiave, {})


def test_la_galleria_vecchia_ritrova_anche_la_frase_dentro():
    vecchia = "that account's gallery viewed from a session, read from the session at publish time"
    assert sb_pagine._chiave_da_frase(vecchia) == (
        "galleria_vista",
        {"sotto": "sessione_al_momento", "sotto_dati": {}},
    )
    nuova = sb_pagine._frase_come("galleria_vista", {"sotto": "cambi_terminale", "sotto_dati": {}})
    assert nuova in (
        "Sta nella galleria di questo account. Probabilmente è quello giusto. Se online la pagina non si apre, prova "
        "gli altri.",
        "It's in this account's gallery. Probably the right one. If the page doesn't open online, try the others.",
    )


def test_le_frasi_nuove_ritrovano_una_chiave_della_stessa_certezza():
    k, _ = sb_pagine._chiave_da_frase(sb_pagine.COME["cambi_terminale"][1])
    assert sb_pagine.COME[k] == sb_pagine.COME["cambi_terminale"]


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_le_frasi_passano_lo_strumento_dei_testi(tmp_path, lingua):
    i = 0 if lingua == "it" else 1
    frasi = [sb_pagine.COME[k][i] for k in SEI] + [
        sb_pagine.COME["galleria_vista"][i].replace(" {sotto}", "")
    ]
    f = tmp_path / f"come-{lingua}.txt"
    f.write_text("\n".join(frasi) + "\n", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "util" / "sb-testi.py"), str(f)],
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "SB_LINGUA": lingua},
    )
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]


def test_la_pagina_porta_la_frase_nuova_da_una_riga_vecchia(tmp_path):
    ""
    riga = {"come": "ricostruito dai cambi di abbonamento del terminale"}
    k, d = sb_pagine._chiave_da_frase(riga["come"])
    assert k == "cambi_terminale"
    assert sb_pagine._frase_come(k, d) in sb_pagine.COME["cambi_terminale"]
    assert json.dumps(sb_pagine._frase_come(k, d))
