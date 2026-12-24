""










from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tools" / "secondbrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import guardia_scritture as GS  # noqa: E402
import posta_giro  # noqa: E402


def _fusione(parti: list[pd.DataFrame]) -> pd.DataFrame:
    ""
    return pd.concat(parti, ignore_index=True).drop_duplicates(subset=["id"], keep="last")


def test_la_fusione_che_toglie_un_doppione_non_scrive_la_colonna_dell_indice(tmp_path: Path):
    f = tmp_path / "messages.parquet"
    vecchio = pd.DataFrame({"id": ["a", "b", "c"], "subject": ["x", "y", "w"]})
    col_testo = pd.DataFrame({"id": ["b"], "subject": ["y"], "body_text": ["testo"]})
    fusa = _fusione([vecchio, col_testo])
    assert not isinstance(fusa.index, pd.RangeIndex), "il caso non riproduce l'indice coi buchi"

    posta_giro.scrivi_parquet(fusa, f, non_scende=["id"])

    assert pq.ParquetFile(f).schema_arrow.names == ["id", "subject", "body_text"]
    letto = pd.read_parquet(f)
    assert sorted(letto["id"]) == ["a", "b", "c"]
    assert letto.loc[letto["id"] == "b", "body_text"].item() == "testo"


def test_fra_un_giro_coi_doppioni_e_uno_senza_le_colonne_non_scendono(tmp_path: Path):
    ""
    f = tmp_path / "messages.parquet"
    vecchio = pd.DataFrame({"id": ["a", "b", "c"], "subject": ["x", "y", "w"]})
    posta_giro.scrivi_parquet(
        _fusione([vecchio, pd.DataFrame({"id": ["b"], "subject": ["y"], "body_text": ["t"]})]), f
    )
    prima = list(pq.ParquetFile(f).schema_arrow.names)

    nuovo = pd.DataFrame({"id": ["d"], "subject": ["z"], "body_text": ["altro"]})
    posta_giro.scrivi_parquet(_fusione([pd.read_parquet(f), nuovo]), f, non_scende=["id"])
    dopo = list(pq.ParquetFile(f).schema_arrow.names)

    assert [c for c in prima if c not in dopo] == []
    assert len(pd.read_parquet(f)) == 4


def test_un_indice_col_nome_resta_nel_file(tmp_path: Path):
    ""
    f = tmp_path / "con-indice.parquet"
    df = pd.DataFrame({"valore": [1, 2]}, index=pd.Index(["k1", "k2"], name="chiave"))

    posta_giro.scrivi_parquet(df, f)

    assert "chiave" in pq.ParquetFile(f).schema_arrow.names
    assert list(pd.read_parquet(f).index) == ["k1", "k2"]


def test_un_file_gia_in_fila_si_scrive_come_prima(tmp_path: Path):
    ""
    df = pd.DataFrame({"id": ["a", "b"], "subject": ["x", "y"]})
    dalla_porta, diretto = tmp_path / "porta.parquet", tmp_path / "diretto.parquet"

    posta_giro.scrivi_parquet(df, dalla_porta)
    df.to_parquet(diretto)

    assert dalla_porta.read_bytes() == diretto.read_bytes()


def test_la_riga_della_perdita_dice_quali_colonne():
    prima = {
        "file": (),
        "righe": {"casella-finta/messages.parquet": (3, ["id", "subject", "body_text"])},
    }
    dopo = {"file": (), "righe": {"casella-finta/messages.parquet": (3, ["id", "subject"])}}

    righe = GS.perdite_scarico(prima, dopo)

    assert righe == ["casella-finta/messages.parquet ha perso 1 colonne (body_text)"]


def test_l_app_legge_ancora_il_conto_dalla_riga_coi_nomi():
    ""
    import sb_errori

    riga = "email: casella-finta/messages.parquet ha perso 2 colonne (body_text, bcc)"
    trovato = sb_errori._RE_PERSE_COLONNE.search(riga)

    assert trovato is not None
    assert trovato["n"] == "2"
