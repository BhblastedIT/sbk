""



from __future__ import annotations

import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADICE / "tools"))
sys.path.insert(0, str(RADICE / "tools" / "secondbrain"))

import sb_avvisi_fonti as A  # noqa: E402
import titolare  # noqa: E402

CHIAVI = {"copia_fuori_decide", "microfono_concesso", "microfono_negato"}


def test_col_nome_nei_dati_propri(monkeypatch):
    monkeypatch.setattr(titolare, "nome_breve", lambda: "Zeno")

    monkeypatch.setenv("SB_LINGUA", "it")
    f = A.frasi_col_titolare()
    assert set(f) == CHIAVI and all("Zeno" in v for v in f.values())
    monkeypatch.setenv("SB_LINGUA", "en")
    assert all(v.strip() and "Zeno" not in v for v in A.frasi_col_titolare().values())


def test_senza_il_dato_nessun_nome(monkeypatch):
    monkeypatch.setattr(titolare, "nome_breve", lambda: "")
    f = A.frasi_col_titolare()
    assert set(f) == CHIAVI and all(v.strip() and "Zeno" not in v for v in f.values())


def test_le_frasi_arrivano_all_app():
    assert set(A.parole_app()["app"]) >= CHIAVI


def test_il_fuso_del_motore_arriva_all_app(monkeypatch):
    ""

    import sb_cose

    assert A.parole_app()["edizione"]["fuso"] == sb_cose.FUSO.key == A.fuso_del_motore()
