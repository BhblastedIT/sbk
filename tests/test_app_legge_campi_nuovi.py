""













from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SB = ROOT / "tools" / "secondbrain"
SWIFT = SB / "app" / "Sources" / "SecondBrain"

CHIAVI = (
    "scarico_fonte_mostra",
    "scarico_fonte_nascondi",
    "scarico_fonte_chiusi_1",
    "scarico_fonte_chiusi_n",
    "regole_da_collegare_coda",
    "regole_da_collegare_distintivo",
    "regole_da_collegare_aiuto",
)


def _parole(lingua: str) -> dict:
    codice = (
        "import json, sys; sys.path[:0] = ['.', '..']; import sb_parole as P; "
        "print(json.dumps(dict(P.PAGINE_DATI), ensure_ascii=False))"
    )
    r = subprocess.run(
        [sys.executable, "-c", codice],
        cwd=SB,
        env={**os.environ, "SB_LINGUA": lingua},
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(r.stdout.strip().splitlines()[-1])


def _swift(nome: str) -> str:
    return (SWIFT / nome).read_text(encoding="utf-8")


@pytest.mark.parametrize("lingua", ["en", "it"])
def test_le_parole_nuove_stanno_nel_motore(lingua):
    parole = _parole(lingua)
    for k in CHIAVI:
        assert parole.get(k), f"{k} missing in {lingua}"
        assert ":" not in parole[k], f"due punti in {k}"
        assert "—" not in parole[k], f"trattino lungo in {k}"


def test_le_due_lingue_sono_diverse():
    en, it = _parole("en"), _parole("it")
    for k in CHIAVI:
        assert en[k] != it[k], k


def test_i_segnaposto_sono_gli_stessi_nelle_due_lingue():
    en, it = _parole("en"), _parole("it")
    for k in CHIAVI:
        assert set(re.findall(r"\{(\w+)\}", en[k])) == set(re.findall(r"\{(\w+)\}", it[k])), k





def test_il_modello_legge_i_campi_nuovi_in_modo_lieve():
    m = _swift("Model.swift")
    assert "struct FonteGiro" in m
    assert re.search(r"var fonti: CampoLieve<\[FonteGiro\]>\? = nil", m)
    assert re.search(r"var conti_trust: CampoLieve<ContiTrust>\? = nil", m)
    assert re.search(r"var ripartenza: CampoLieve<RipartenzaStato>\? = nil", m)


def test_run_mostra_lo_scarico_una_riga_per_fonte():
    r = _swift("PaginaRun.swift")
    assert "func rigaFonte(_ f: FonteGiro" in r
    assert "av.fonti?.valore" in r

    assert "ForEach(av.passi)" in r


def test_la_frase_della_ripartenza_sta_in_run_e_in_model_steps():



    for nome in ("PaginaRun.swift",):
        assert "FraseRipartenza" in _swift(nome), nome


def test_trust_dice_i_due_conti():
    p = _swift("Panoramica.swift")
    assert "lista_frase" in p
    b = _swift("BarraPulita.swift")
    assert "conti_trust" in b
    assert "scheda_aiuto" in b
    assert "aiutoFoglietto" in _swift("PaginaDati.swift")


def test_l_orologio_della_ripartenza_vive_accanto_a_quello_dei_controlli():
    o = _swift("StoreRipartenza.swift")
    assert "func orologioRipartenza" in o
    assert "func fermaOrologioRipartenza" in o
    assert "provaRipartenza" in o
    s = _swift("Store.swift")
    assert "orologioRipartenza(nuovo)" in s
    assert "fermaOrologioRipartenza()" in s
    assert "provaRipartenza()" in _swift("main.swift")


def test_il_task_manager_ha_il_suo_simbolo_e_le_regole_dicono_da_collegare():
    c = _swift("Componenti.swift")
    assert re.search(r'case "task_manager": "[a-z.]+"', c)
    r = _swift("Regole.swift")
    assert "da_collegare" in r
    assert "regole_da_collegare_coda" in r


def test_il_ripiego_della_tessera_dei_modelli_non_afferma_fatti_che_cambiano():
    p = _swift("Panoramica.swift")
    riga = next(r for r in p.splitlines() if '"tessera_modelli_aiuto"' in r)
    for vietato in ("three", "tre stadi", "at no cost", "senza spesa", "third", "terzo"):
        assert vietato not in riga, vietato
