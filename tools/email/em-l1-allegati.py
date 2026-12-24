#!/usr/bin/env python3
"""Read the text of downloaded mail attachments (L1) into a text memory and write a per-attachment output parquet."""














from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import sys
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

_TOOLS = Path(__file__).resolve().parent.parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

import memoria_testi as M  # noqa: E402

from sbk_config import EMAILS_DIR, mark_last_run  # noqa: E402

log = logging.getLogger("em-l1-allegati")

MEMORIA = EMAILS_DIR / "processed" / "allegati-testi.sqlite"

USCITA = EMAILS_DIR / "processed" / "allegati-posta.parquet"

TETTO_MEMORIA = 2_000_000
MAX_CHARS = 100_000
SCRIVI_OGNI = 200
IN_VOLO_PER_LETTORE = 4
BLOCCO = 2000
LETTI = frozenset({"scaricato", "riusato", "doppione"})


def indici() -> list[Path]:
    accounts = EMAILS_DIR / "accounts.json"
    if not accounts.is_file():
        return []
    caselle = json.loads(accounts.read_text(encoding="utf-8"))
    return [
        EMAILS_DIR / c / "allegati" / "indice.parquet"
        for c in caselle
        if (EMAILS_DIR / c / "allegati" / "indice.parquet").exists()
    ]


def allegati() -> pd.DataFrame:
    """All readable attachments of all mailboxes joined with their message headers."""
    parti = []
    for p in indici():
        casella = p.parent.parent.name
        df = pd.read_parquet(p)
        df = df[df["stato"].isin(LETTI) & (df["percorso"].fillna("") != "")].copy()
        if df.empty:
            continue
        df["casella"] = casella
        posta = pd.read_parquet(
            EMAILS_DIR / casella / "messages.parquet", columns=["id", "from_addr", "subject"]
        ).rename(columns={"id": "msg_id"})
        parti.append(df.merge(posta.drop_duplicates("msg_id"), on="msg_id", how="left"))
    return pd.concat(parti, ignore_index=True) if parti else pd.DataFrame()


def firma(p: Path) -> str:
    """Cheap change signature of a file (size + mtime)."""
    st = p.stat()
    return f"{st.st_size}:{st.st_mtime_ns}"


def _leggi_uno(percorso: str) -> dict:
    from lettura_documenti import leggi_bytes

    p = Path(percorso)
    dati = p.read_bytes()
    r = leggi_bytes(p.name, dati, 0, TETTO_MEMORIA)
    return {
        "chiave": percorso,
        "modified": firma(p),
        "md5": hashlib.md5(dati).hexdigest(),
        "percorso": percorso,
        "stato": r.esito,
        "tipo": r.tipo,
        "lettore": r.lettore,
        "versione": r.versione,
        "testo": r.testo,
        "motivo": r.motivo,
        "letto_il": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def da_leggere(percorsi: list[str], schede: dict[str, dict]) -> list[str]:
    """Paths that are new, failed before, changed on disk or read with an outdated reader version."""
    from lettura_documenti import VERSIONI

    fuori = []
    for p in percorsi:
        if not os.path.exists(p):
            continue
        s = schede.get(p)
        if (
            s is None
            or s.get("stato") == "errore"
            or s.get("modified") != firma(Path(p))
            or s.get("versione") != VERSIONI.get(s.get("tipo") or "", "1")
        ):
            fuori.append(p)
    return fuori


def aggiorna_memoria(con, percorsi: list[str], schede: dict[str, dict], lavoratori: int) -> int:
    """Read the given files in parallel and store the results in the text memory."""
    coda = iter(percorsi)
    in_volo: dict = {}
    righe: list[dict] = []
    letti = 0
    with ThreadPoolExecutor(max_workers=lavoratori) as pool:
        while True:
            while len(in_volo) < lavoratori * IN_VOLO_PER_LETTORE:
                p = next(coda, None)
                if p is None:
                    break
                in_volo[pool.submit(_leggi_uno, p)] = p
            if not in_volo:
                break
            finiti, _ = wait(in_volo, return_when=FIRST_COMPLETED)
            for f in finiti:
                p = in_volo.pop(f)
                try:
                    riga = f.result()
                except Exception as e:  # noqa: BLE001 - a file that crashes the reader does not stop the others
                    riga = {
                        "chiave": p,
                        "percorso": p,
                        "stato": "errore",
                        "motivo": type(e).__name__,
                    }
                righe.append(riga)
                schede[p] = M.scheda(riga)
                letti += 1
            if len(righe) >= SCRIVI_OGNI:
                M.scrivi(con, righe)
                righe = []
                log.info(f"  read {letti}/{len(percorsi)}")
    if righe:
        M.scrivi(con, righe)
    return letti


def scrivi_uscita(df: pd.DataFrame, con, schede: dict[str, dict], percorso: Path) -> int:
    """Write the output parquet (attachment metadata + extracted text); return rows with text."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    df = df.copy()
    df["esito_lettura"] = df["percorso"].map(
        lambda p: (schede.get(p) or {}).get("stato") or "non_letto"
    )
    df["lettore"] = df["percorso"].map(lambda p: (schede.get(p) or {}).get("lettore") or "")
    df["caratteri"] = df["percorso"].map(
        lambda p: min(int((schede.get(p) or {}).get("caratteri") or 0), MAX_CHARS)
    )
    colonne = [
        "casella", "msg_id", "data", "nome", "byte", "mime", "percorso", "from_addr", "subject",
        "esito_lettura", "lettore", "caratteri",
    ]
    df = df[[c for c in colonne if c in df.columns]]
    schema = pa.Schema.from_pandas(df.assign(content_text=""), preserve_index=False)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(percorso.name + ".tmp")
    scrittore = pq.ParquetWriter(tmp, schema, compression="zstd")
    try:
        for i in range(0, len(df), BLOCCO):
            blocco = df.iloc[i : i + BLOCCO].copy()
            chiavi = sorted(set(blocco.loc[blocco["caratteri"] > 0, "percorso"]))
            testi = M.testi_per_chiave(con, chiavi, MAX_CHARS)
            blocco["content_text"] = blocco["percorso"].map(testi).fillna("")
            scrittore.write_table(pa.Table.from_pandas(blocco, schema=schema, preserve_index=False))
        scrittore.close()
        scrittore = None
        os.replace(tmp, percorso)
        os.chmod(percorso, 0o600)
    finally:
        if scrittore is not None:
            scrittore.close()
        tmp.unlink(missing_ok=True)
    return int((df["caratteri"] > 0).sum())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--incremental",
        action="store_true",
        help="skip if no mailbox index has changed",
    )
    args = ap.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S"
    )

    if args.incremental:
        from sbk_config import check_inputs_changed

        if not check_inputs_changed("email-allegati-l1", indici()):
            log.info("Incremental: no attachment index changed, skipping")
            mark_last_run("email-allegati-l1")
            return 0

    df = allegati()
    if df.empty:
        log.info("No attachment downloaded yet: nothing to read")
        return 0
    con = M.apri(MEMORIA)
    schede = M.schede(con)
    percorsi = sorted(set(df["percorso"]))
    nuovi = da_leggere(percorsi, schede)
    try:
        from sbk_resources import cpu_workers

        lavoratori = cpu_workers()
    except ImportError:  # pragma: no cover
        lavoratori = 2
    log.info(
        f"Attachments: {len(df)} in {len(percorsi)} files, to read {len(nuovi)}, {lavoratori} at a time"
    )
    aggiorna_memoria(con, nuovi, schede, max(1, lavoratori))
    con_testo = scrivi_uscita(df, con, schede, USCITA)
    con.close()
    log.info(f"Written {USCITA.name}: {len(df)} attachments, {con_testo} with text")

    from sbk_config import save_input_checkpoint

    save_input_checkpoint("email-allegati-l1", indici())
    mark_last_run("email-allegati-l1")
    return 0


from pipeline_decorator import pipeline_step  # noqa: E402


@pipeline_step(name="l1-email-allegati", source="email-allegati-l1", stage="l1")
def run():

    codice = main()
    if codice:
        sys.exit(codice)


if __name__ == "__main__":
    run()
