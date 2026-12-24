#!/usr/bin/env python3
""






























from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent.parent
for _p in (_TOOLS, _TOOLS / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from xs_l2_incremento import (  # noqa: E402
    IMPRONTE_FILE,
    WATERMARK_FILE,
    RegistroImpronte,
    Watermark,
    impronte_di,
)

from sbk_config import (  # noqa: E402
    DEEP_FACTS_FILE,
    KNOWLEDGE_DIR,
    RELATIONSHIP_FACTS_FILE,
)

log = logging.getLogger("sbk.knowledge-extract.seme")



_RX_RELAZIONI = re.compile(
    rb'"source_file": "l3/nlp/relationship-facts\.parquet", "record_id": "([^"\\]*)"'
)


def _versioni(vivo: Path) -> list[Path]:
    ""
    out = sorted((vivo.parent / ".backup").glob(f"{vivo.name}.*"))
    if vivo.name == "deep-facts.parquet":
        out += sorted((vivo.parent / "deep-facts-deposito").glob(f"*/{vivo.name}"))
    return [p for p in out if p.is_file()]


def _soglia(wm: Watermark, sorgente: str):
    ultimo = wm.ultimo(sorgente)
    if not ultimo:
        return None
    s = pd.Timestamp(ultimo)
    return s.tz_localize("UTC") if s.tzinfo is None else s


def _marca(df: pd.DataFrame) -> pd.Series:
    if Watermark.COLONNA not in df.columns:
        return pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
    return pd.to_datetime(df[Watermark.COLONNA], utc=True, errors="coerce", format="mixed")


def _id_relazioni_nel_kb() -> set[str]:
    ""
    ids: set[str] = set()
    radici = [KNOWLEDGE_DIR / "facts", KNOWLEDGE_DIR / "archive", KNOWLEDGE_DIR / "deposito"]
    n_file = 0
    for radice in radici:
        if not radice.is_dir():
            continue
        for cartella, _sotto, file in os.walk(radice):
            for nome in file:
                if not nome.endswith((".json", ".jsonl")):
                    continue
                try:
                    dati = (Path(cartella) / nome).read_bytes()
                except OSError:
                    continue
                n_file += 1
                ids.update(m.decode("utf-8", "replace") for m in _RX_RELAZIONI.findall(dati))
    log.info("record_id of relationship-facts in the KB: %d from %d files", len(ids), n_file)
    return ids


def semina(
    vivo: Path,
    sorgente: str,
    wm: Watermark,
    id_nel_kb: set[str] | None,
    *,
    fonti_protette=(),
    lette_prima: np.ndarray | None = None,
) -> tuple[np.ndarray, dict]:
    ""





    df = pd.read_parquet(vivo)
    imp = impronte_di(df)
    marca = _marca(df)
    soglia = _soglia(wm, sorgente)
    cifre: dict = {"righe": len(df), "soglia": str(soglia) if soglia is not None else None}
    fonti_protette = {str(x) for x in fonti_protette} | wm.fonti_in_attesa(sorgente)
    protette = np.zeros(len(df), bool)
    if fonti_protette and Watermark.COLONNA_FONTE in df.columns:
        protette = (
            df[Watermark.COLONNA_FONTE].astype("string").isin(sorted(fonti_protette)).fillna(False)
        ).to_numpy()
    gia_prima = (
        np.isin(imp, lette_prima)
        if lette_prima is not None and len(lette_prima)
        else np.zeros(len(df), bool)
    )
    if soglia is None:

        cifre.update(per_data=0, senza_marca=0, per_versioni=0, per_fact_id=0, lette=0)
        return np.empty(0, dtype="S16"), cifre
    per_data = (marca <= soglia).to_numpy()
    senza = marca.isna().to_numpy()
    blocco = np.zeros(len(df), bool)
    if senza.any():
        impronta_blocco = wm._impronta_di(df, pd.Series(senza, index=df.index))
        if impronta_blocco is not None and impronta_blocco == wm.impronta(sorgente):
            blocco = senza
    viste: list[np.ndarray] = []
    piu_vecchia: np.ndarray | None = None
    for v in _versioni(vivo):
        try:
            vecchio = pd.read_parquet(v)
        except Exception as e:  # noqa: BLE001
            log.warning("version %s unreadable (%s): skipped", v, e)
            continue
        sotto = (_marca(vecchio) <= soglia).to_numpy()
        if sotto.any():
            viste.append(impronte_di(vecchio[sotto]))
        if piu_vecchia is None and v.parent.name == ".backup":

            piu_vecchia = np.unique(impronte_di(vecchio))
        log.info(
            "version %s: %d rows, %d below the threshold", v.name, len(vecchio), int(sotto.sum())
        )
        del vecchio
    per_versioni = (
        np.isin(imp, np.unique(np.concatenate(viste))) if viste else np.zeros(len(df), bool)
    )
    per_fact_id = np.zeros(len(df), bool)
    if id_nel_kb is not None and "fact_id" in df.columns and piu_vecchia is not None:



        per_fact_id = df["fact_id"].astype(str).isin(id_nel_kb).to_numpy() & np.isin(
            imp, piu_vecchia
        )
    lette = ((per_data | blocco | per_versioni | per_fact_id) & ~protette) | (protette & gia_prima)
    cifre.update(
        per_data=int((per_data & ~protette).sum()),
        senza_marca=int((blocco & ~protette).sum()),
        per_versioni=int((per_versioni & ~per_data & ~protette).sum()),
        per_fact_id=int((per_fact_id & ~per_data & ~per_versioni & ~blocco & ~protette).sum()),
        protette=int(protette.sum()),
        protette_gia_lette=int((protette & gia_prima).sum()),
        lette=int(lette.sum()),
        da_leggere=int((~lette).sum()),
    )
    return np.unique(imp[lette]), cifre


def fonti_protette_del_seme(registro_presente: bool) -> set[str]:
    ""



    if not registro_presente:
        return set()
    try:
        import impostazioni_pipeline as _ip

        return set(_ip.fonti_senza_conio())

    except Exception as e:  # noqa: BLE001
        log.warning("settings not read (%s): sources without minting at their default", e)
        return {"gdrive"}


def main(argv: list[str] | None = None) -> int:


    import sys as _sys_aiuto
    from pathlib import Path as _Path_aiuto

    _sys_aiuto.path.append(str(_Path_aiuto(__file__).resolve().parents[1] / "secondbrain"))
    from sb_lingua import F

    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "Il seme del registro per contenuto dello stadio dei fatti.").split("\n\n")[
                0
            ],
            "The seed of the by-content register of the facts stage.",
        )
    )
    ap.add_argument("--scrivi", action="store_true", help="writes the register (without it, dry run)")
    ap.add_argument(
        "--rifai",
        action="store_true",
        help="with --scrivi, it also rewrites a register that already exists",
    )
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if a.scrivi and IMPRONTE_FILE.exists() and not a.rifai:
        print(
            f"the register already exists ({IMPRONTE_FILE}): every successful run rewrites it. With --rifai it is seeded again."
        )
        return 1
    wm = Watermark(percorso=WATERMARK_FILE, impronte=IMPRONTE_FILE)


    registro = RegistroImpronte(IMPRONTE_FILE)
    prima = {k: v.get(RegistroImpronte.LETTA) for k, v in registro.per_sorgente.items()}
    registro.per_sorgente = {}
    fonti_protette = fonti_protette_del_seme(IMPRONTE_FILE.exists())
    esito = {}
    for vivo, id_kb in (
        (RELATIONSHIP_FACTS_FILE, _id_relazioni_nel_kb()),
        (DEEP_FACTS_FILE, None),
    ):
        if not vivo.exists():
            print(f"{vivo.name}: the file is not there, nothing to seed")
            continue
        lette, cifre = semina(
            vivo,
            vivo.name,
            wm,
            id_kb,
            fonti_protette=fonti_protette,
            lette_prima=prima.get(vivo.name),
        )
        registro.per_sorgente[vivo.name] = {RegistroImpronte.LETTA: lette}
        esito[vivo.name] = cifre
        print(f"{vivo.name}: {json.dumps(cifre, ensure_ascii=False)}")
    if not a.scrivi:
        print("dry run: nothing written (--scrivi to write the register)")
        return 0
    registro.scrivi()
    print(f"register written: {IMPRONTE_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
