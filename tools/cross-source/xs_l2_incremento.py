#!/usr/bin/env python3
""























































































from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
from datetime import datetime, timezone  # noqa: UP017
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import numpy as np
import pandas as pd

from sbk_config import (
    KNOWLEDGE_DIR,
    KNOWLEDGE_ENTITIES_DIR,
    KNOWLEDGE_META_DIR,
    safe_write_json,
    safe_write_parquet,
)

log = logging.getLogger("sbk.knowledge-extract.incremento")












WATERMARK_FILE = KNOWLEDGE_META_DIR / "l2-ingestione-watermarks.json"



IMPRONTE_FILE = KNOWLEDGE_META_DIR / "l2-ingestione-impronte.parquet"





_ARCHIVIO_DIR = KNOWLEDGE_DIR / "archive"




_MAX_SALTI = 10

VUOTI = frozenset({"", "none", "nan", "nat", "null", "<na>"})


def _e_vuoto(v: object) -> bool:
    return str(v or "").strip().lower() in VUOTI




_SCHEMA_CONTATORI = {

    "id_offerti": 0,
    "id_usati": 0,
    "id_rediretti": 0,
    "id_scartati_inesistenti": 0,
    "nome_fallback": 0,

    "conio_redirette": 0,
    "conio_senza_uscita": 0,
    "conio_cicli": 0,
    "conio_split_ambiguo": 0,

    "righe_totali": 0,
    "righe_lette": 0,
    "righe_saltate": 0,
    "senza_marca": 0,
    "senza_marca_saltate": 0,
    "senza_marca_senza_chiave": 0,
    "senza_colonna": 0,

    "gia_lette_per_contenuto": 0,
    "in_attesa_rilette": 0,
    "trattenute": 0,
    "protette_rilette": 0,

    "conio_rifiutato_ignoto": 0,
    "conio_rifiutato_relazione": 0,


    "conio_rifiutato_registro": 0,

    "conio_rifiutato_organizzazione": 0,

    "conio_rinascita_fermata": 0,
    "deposito_righe": 0,
    "deposito_fatti": 0,
}

CONTATORI: dict[str, int] = dict(_SCHEMA_CONTATORI)


def azzera_contatori() -> None:
    ""
    CONTATORI.clear()
    CONTATORI.update(_SCHEMA_CONTATORI)


def stats() -> dict[str, int]:
    ""
    return dict(CONTATORI)


def riga_di_log() -> str:
    ""
    c = CONTATORI
    return (
        f"increment: {c['righe_lette']}/{c['righe_totali']} rows read "
        f"(skipped {c['righe_saltate']}, of which already read by content "
        f"{c['gia_lette_per_contenuto']}, without a mark {c['senza_marca']}, waiting for reread "
        f"{c['in_attesa_rilette']}, held back {c['trattenute']}) · "
        f"ids {c['id_offerti']} offered → {c['id_usati']} used, "
        f"{c['id_rediretti']} redirected, {c['id_scartati_inesistenti']} discarded, "
        f"{c['nome_fallback']} by name · coining: {c['conio_redirette']} rebirths "
        f"avoided, {c['conio_rinascita_fermata']} stopped (deposit), "
        f"{c['conio_senza_uscita']} without exit · "
        f"rejected {c['conio_rifiutato_ignoto']} unknown + "
        f"{c['conio_rifiutato_relazione']} relationship + "
        f"{c['conio_rifiutato_registro']} registry + "
        f"{c['conio_rifiutato_organizzazione']} organization → deposit "
        f"{c['deposito_righe']} rows / {c['deposito_fatti']} facts"
    )





class RegistroVivi:
    ""






    def __init__(self, radice: Path | None = None) -> None:
        self._radice = radice or KNOWLEDGE_ENTITIES_DIR
        self._per_tipo: dict[str, set[str]] = {}

    def _ids(self, tipo: str) -> set[str]:
        if tipo not in self._per_tipo:
            d = self._radice / tipo
            try:
                self._per_tipo[tipo] = {f[:-5] for f in os.listdir(d) if f.endswith(".json")}
            except OSError:
                self._per_tipo[tipo] = set()
            log.info("store %s/: %d live entities", tipo, len(self._per_tipo[tipo]))
        return self._per_tipo[tipo]

    def vivo(self, entity_id: str, tipo: str = "person") -> bool:
        if _e_vuoto(entity_id):
            return False
        return entity_id in self._ids(tipo)





class Archivio:
    ""






    def __init__(self, vivi: RegistroVivi, radice: Path | None = None) -> None:
        self._vivi = vivi
        self._radice = radice or _ARCHIVIO_DIR
        self._succ: dict[str, object] | None = None

    def _carica(self) -> dict[str, object]:
        if self._succ is not None:
            return self._succ
        succ: dict[str, object] = {}
        n = 0
        if self._radice.is_dir():
            for f in sorted(self._radice.rglob("*.json")):
                try:
                    d = json.loads(f.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if not isinstance(d, dict):
                    continue
                aid = str(d.get("entity_id") or f.stem)
                tgt = d.get("merged_into") or d.get("split_into")
                if not tgt:
                    continue
                n += 1
                succ[aid] = tgt
        self._succ = succ
        log.info("archive: %d records with a successor, %d distinct ids", n, len(succ))
        return succ

    def vive_qui(self, entity_id: str) -> bool:
        ""
        return entity_id in self._carica()

    def successore(self, entity_id: str, tipo: str = "person") -> str | None:
        ""



        succ = self._carica()
        visti: set[str] = set()
        cur = entity_id
        for _ in range(_MAX_SALTI):
            if cur in visti:
                CONTATORI["conio_cicli"] += 1
                return None
            visti.add(cur)
            tgt = succ.get(cur)
            if tgt is None:
                return None
            if isinstance(tgt, list):


                vivi = [str(t) for t in tgt if self._vivi.vivo(str(t), tipo)]
                if len(vivi) == 1:
                    return vivi[0]
                CONTATORI["conio_split_ambiguo"] += 1
                return None
            cur = str(tgt)
            if self._vivi.vivo(cur, tipo):
                return cur
        return None





def id_da_riga(
    entity_id: str | None,
    vivi: RegistroVivi,
    archivio: Archivio | None = None,
    tipo: str = "person",
) -> str | None:
    ""





    if _e_vuoto(entity_id):
        return None
    eid = str(entity_id).strip()
    CONTATORI["id_offerti"] += 1
    if vivi.vivo(eid, tipo):
        CONTATORI["id_usati"] += 1
        return eid
    if archivio is not None:
        s = archivio.successore(eid, tipo)
        if s:
            CONTATORI["id_rediretti"] += 1
            return s
    CONTATORI["id_scartati_inesistenti"] += 1
    return None


def redirige_al_conio(
    entity_id: str,
    vivi: RegistroVivi,
    archivio: Archivio,
    tipo: str = "person",
) -> str:
    ""











    if vivi.vivo(entity_id, tipo):
        return entity_id
    if not archivio.vive_qui(entity_id):
        return entity_id
    s = archivio.successore(entity_id, tipo)
    if s:
        CONTATORI["conio_redirette"] += 1
        return s
    CONTATORI["conio_senza_uscita"] += 1
    log.warning(
        "ARCHIVE: %s is archived and the chain doesn't lead to a live id: coined "
        "again (rebirth unavoidable without a deposit)",
        entity_id,
    )
    return entity_id





def puo_avanzare(dry_run: bool, entity_id: str | None, domain: str | None) -> bool:
    ""







    return not dry_run and not entity_id and not domain





FUORI_DALL_IMPRONTA = frozenset({"extracted_at"})

_NULLO = "\x00"

_BLOCCO_IMPRONTE = 50_000


def forma_canonica(v: object) -> str:
    ""


    if v is None or v is pd.NaT or v is pd.NA:
        return _NULLO
    if isinstance(v, str):
        return "s" + v
    if isinstance(v, bool):
        return "b1" if v else "b0"
    if isinstance(v, int):
        return "i" + str(v)
    if isinstance(v, float):
        return _NULLO if v != v else "f" + repr(v)
    if isinstance(v, np.generic):
        return forma_canonica(v.item())
    if isinstance(v, pd.Timestamp | datetime):
        return "t" + v.isoformat()
    if isinstance(v, bytes | bytearray | memoryview):
        return "x" + bytes(v).hex()
    if isinstance(v, list | tuple | np.ndarray):
        return "l" + json.dumps([forma_canonica(x) for x in v], ensure_ascii=False)
    if isinstance(v, dict):
        return "d" + json.dumps(
            {str(k): forma_canonica(x) for k, x in v.items()}, ensure_ascii=False, sort_keys=True
        )
    return "r" + str(v)


def impronte_di(df: pd.DataFrame) -> np.ndarray:
    ""





    colonne = sorted(str(c) for c in df.columns if str(c) not in FUORI_DALL_IMPRONTA)
    testata = ("\x1e".join(colonne) + "\x1d").encode("utf-8", "surrogatepass")
    out = np.empty(len(df), dtype="S16")
    if not len(df):
        return out
    blake = hashlib.blake2b
    for inizio in range(0, len(df), _BLOCCO_IMPRONTE):
        pezzo = df.iloc[inizio : inizio + _BLOCCO_IMPRONTE]
        valori = [pezzo[c].tolist() for c in colonne]
        for i, riga in enumerate(zip(*valori), start=inizio):
            testo = "\x1f".join([("s" + v) if type(v) is str else forma_canonica(v) for v in riga])
            out[i] = blake(
                testata + testo.encode("utf-8", "surrogatepass"), digest_size=16
            ).digest()
        del valori
    return out


def _come_array(colonna) -> np.ndarray:
    ""

    import pyarrow as pa

    if isinstance(colonna, pa.ChunkedArray):
        colonna = colonna.combine_chunks()
    if not len(colonna):
        return np.empty(0, dtype="S16")
    return np.frombuffer(
        colonna.buffers()[1], dtype="S16", count=len(colonna), offset=colonna.offset * 16
    ).copy()


def _come_colonna(arr: np.ndarray):
    import pyarrow as pa

    arr = np.ascontiguousarray(arr, dtype="S16")
    return pa.FixedSizeBinaryArray.from_buffers(
        pa.binary(16), len(arr), [None, pa.py_buffer(arr.tobytes())]
    )


class RegistroImpronte:
    ""


    LETTA = "letta"
    ATTESA = "attesa"

    def __init__(self, percorso: Path) -> None:
        self.percorso = percorso
        self.c_e = False
        self.per_sorgente: dict[str, dict[str, np.ndarray]] = {}
        self._leggi()

    def _leggi(self) -> None:
        if not self.percorso.exists():
            return
        try:
            import pyarrow.parquet as pq

            t = pq.read_table(self.percorso, columns=["sorgente", "stato", "impronta"])
        except Exception as e:  # noqa: BLE001


            log.warning("fingerprint register unreadable (%s): reading by date", e)
            return
        df = t.to_pandas(types_mapper=None)
        imp = _come_array(t.column("impronta"))
        for (sorgente, stato), idx in df.groupby(["sorgente", "stato"]).indices.items():
            self.per_sorgente.setdefault(str(sorgente), {})[str(stato)] = imp[idx]
        self.c_e = True
        log.info(
            "fingerprint register: %s",
            ", ".join(
                f"{s} {len(v.get(self.LETTA, ()))} read + {len(v.get(self.ATTESA, ()))} waiting"
                for s, v in sorted(self.per_sorgente.items())
            )
            or "vuoto",
        )

    def di(self, sorgente: str, stato: str) -> np.ndarray:
        return self.per_sorgente.get(sorgente, {}).get(stato, np.empty(0, dtype="S16"))

    def scrivi(self) -> None:
        import pyarrow as pa

        sorgenti, stati, parti = [], [], []
        for sorgente in sorted(self.per_sorgente):
            for stato in (self.LETTA, self.ATTESA):
                arr = self.per_sorgente[sorgente].get(stato)
                if arr is None or not len(arr):
                    continue
                sorgenti += [sorgente] * len(arr)
                stati += [stato] * len(arr)
                parti.append(arr)
        tutte = np.concatenate(parti) if parti else np.empty(0, dtype="S16")
        tabella = pa.table(
            {
                "sorgente": pa.array(sorgenti, type=pa.string()),
                "stato": pa.array(stati, type=pa.string()),
                "impronta": _come_colonna(tutte),
            }
        )
        self.percorso.parent.mkdir(parents=True, exist_ok=True)
        safe_write_parquet(tabella, self.percorso, compression="zstd")
        self.c_e = True


class Watermark:
    ""











    COLONNA = "extracted_at"






    CHIAVE = "fact_id"

    def __init__(self, percorso: Path | None = None, impronte: Path | None = None) -> None:
        self._percorso = percorso or WATERMARK_FILE

        if impronte is None:
            impronte = (
                IMPRONTE_FILE if percorso is None else self._percorso.with_name(IMPRONTE_FILE.name)
            )
        self._stato = self._leggi()
        self._proposte: dict[str, str] = {}
        self._proposte_impronta: dict[str, str] = {}
        self._registro = RegistroImpronte(impronte)

        self._viste: dict[str, tuple[pd.Index, np.ndarray]] = {}

        self._trattenute: dict[str, set] = {}

        self._fonte_delle_righe: dict[str, pd.Series] = {}

    @property
    def registro_c_e(self) -> bool:
        ""
        return self._registro.c_e

    def trattieni(self, sorgente: str, etichetta) -> None:
        ""

        s = self._trattenute.setdefault(sorgente, set())
        if etichetta not in s:
            s.add(etichetta)
            CONTATORI["trattenute"] += 1

    def _leggi(self) -> dict:
        try:
            d = json.loads(self._percorso.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("sorgenti"), dict):
                return d
        except (OSError, ValueError):
            pass
        return {"version": 1, "sorgenti": {}}

    def ultimo(self, sorgente: str) -> str | None:
        v = self._stato["sorgenti"].get(sorgente, {}).get("ultimo_extracted_at")
        return v if isinstance(v, str) and v else None

    def impronta(self, sorgente: str) -> str | None:
        ""
        v = self._stato["sorgenti"].get(sorgente, {}).get("impronta_senza_marca")
        return v if isinstance(v, str) and v else None

    def _impronta_di(self, df: pd.DataFrame, senza: pd.Series) -> str | None:
        ""






        if self.CHIAVE not in df.columns:
            return None
        chiavi = df.loc[senza, self.CHIAVE].astype(str)
        h = hashlib.sha256()
        h.update(f"{len(chiavi)}|".encode())
        for k in sorted(chiavi.tolist()):
            h.update(k.encode("utf-8", "replace"))
            h.update(b"\x00")
        return h.hexdigest()


    COLONNA_FONTE = "source_type"

    def fonti_in_attesa(self, sorgente: str) -> set[str]:
        ""
        v = self._stato["sorgenti"].get(sorgente, {}).get("fonti_in_attesa")
        return {str(x) for x in v} if isinstance(v, list) else set()

    def filtra(self, df: pd.DataFrame, sorgente: str, *, sempre_se_non_lette=()) -> pd.DataFrame:
        ""
















        CONTATORI["righe_totali"] += len(df)


        impronte = impronte_di(df)
        self._viste[sorgente] = (df.index, impronte)
        self._trattenute.pop(sorgente, None)
        fonti_protette = {str(x) for x in sempre_se_non_lette} | self.fonti_in_attesa(sorgente)
        if fonti_protette and self.COLONNA_FONTE in df.columns:
            protette = (
                df[self.COLONNA_FONTE].astype("string").isin(sorted(fonti_protette)).fillna(False)
            )
            self._fonte_delle_righe[sorgente] = df[self.COLONNA_FONTE]
        else:
            protette = pd.Series(False, index=df.index)
            if self.COLONNA_FONTE in df.columns:
                self._fonte_delle_righe[sorgente] = df[self.COLONNA_FONTE]
        letta = pd.Series(
            np.isin(impronte, self._registro.di(sorgente, RegistroImpronte.LETTA)), index=df.index
        )
        attesa = pd.Series(
            np.isin(impronte, self._registro.di(sorgente, RegistroImpronte.ATTESA)), index=df.index
        )
        if not self._registro.c_e:
            log.warning(
                "watermark %s: fingerprint register missing, reading by date (it is seeded by "
                "tools/cross-source/xs-l2-impronte-seme.py, and written by the first successful run)",
                sorgente,
            )
        if self.COLONNA not in df.columns:
            tieni = ~letta | (protette & ~letta)
            n_tieni = int(tieni.sum())
            CONTATORI["senza_colonna"] += len(df)
            CONTATORI["gia_lette_per_contenuto"] += len(df) - n_tieni
            CONTATORI["righe_lette"] += n_tieni
            CONTATORI["righe_saltate"] += len(df) - n_tieni
            log.warning(
                "watermark %s: column %s missing — everything is read except the rows already read by content "
                "(%d rows → %d)",
                sorgente,
                self.COLONNA,
                len(df),
                n_tieni,
            )
            return df[tieni]

        marca = pd.to_datetime(df[self.COLONNA], utc=True, errors="coerce", format="mixed")
        senza = marca.isna()
        ultimo = self.ultimo(sorgente)
        if ultimo is None:
            tieni = pd.Series(True, index=df.index)
        else:
            try:
                soglia = pd.Timestamp(ultimo)
                if soglia.tzinfo is None:
                    soglia = soglia.tz_localize("UTC")
            except (ValueError, TypeError):
                log.warning(
                    "watermark %s: threshold unreadable (%r) — reading everything", sorgente, ultimo
                )
                soglia = None
            tieni = pd.Series(True, index=df.index) if soglia is None else (marca > soglia)












        n_senza = int(senza.sum())
        n_senza_saltate = 0
        impronta_ora = None
        if n_senza:
            impronta_ora = self._impronta_di(df, senza)
            if impronta_ora is None:
                CONTATORI["senza_marca_senza_chiave"] += n_senza
            elif impronta_ora == self.impronta(sorgente):
                n_senza_saltate = n_senza
                senza = pd.Series(False, index=df.index)
        tieni = tieni | senza


        gia_lette = tieni & letta & ~attesa
        in_attesa = attesa & ~tieni
        tieni = (tieni & ~letta) | attesa

        protette_rilette = protette & ~letta & ~tieni
        tieni = tieni | protette_rilette



        if marca.notna().any():
            self._proposte[sorgente] = marca.max().isoformat()
        if impronta_ora is not None:
            self._proposte_impronta[sorgente] = impronta_ora

        n_tieni = int(tieni.sum())
        CONTATORI["senza_marca"] += n_senza - n_senza_saltate
        CONTATORI["senza_marca_saltate"] += n_senza_saltate
        CONTATORI["righe_lette"] += n_tieni
        CONTATORI["righe_saltate"] += len(df) - n_tieni
        CONTATORI["gia_lette_per_contenuto"] += int(gia_lette.sum())
        CONTATORI["in_attesa_rilette"] += int(in_attesa.sum())
        CONTATORI["protette_rilette"] += int(protette_rilette.sum())
        log.info(
            "watermark %s: %d rows → %d to read (%d skipped, of which %d already read by content; %d without a "
            "mark passed, %d without a mark already seen, %d waiting for reread, %d from protected sources not read), "
            "threshold %s",
            sorgente,
            len(df),
            n_tieni,
            len(df) - n_tieni,
            int(gia_lette.sum()),
            n_senza - n_senza_saltate,
            n_senza_saltate,
            int(in_attesa.sum()),
            int(protette_rilette.sum()),
            ultimo or "none (first run)",
        )
        return df[tieni]

    def salva(self) -> None:
        ""




        fonti_ferme: dict[str, list[str]] = {}
        if self._viste:
            for sorgente, (etichette, impronte) in self._viste.items():
                trattenute = self._trattenute.get(sorgente, set())
                ferma = (
                    np.asarray(etichette.isin(list(trattenute)))
                    if trattenute
                    else np.zeros(len(impronte), bool)
                )
                fonte = self._fonte_delle_righe.get(sorgente)
                fonti_ferme[sorgente] = (
                    sorted({str(x) for x in fonte[ferma].dropna().tolist()})
                    if fonte is not None and ferma.any()
                    else []
                )
                attesa = np.unique(impronte[ferma])
                letta = np.setdiff1d(np.unique(impronte[~ferma]), attesa, assume_unique=True)
                self._registro.per_sorgente[sorgente] = {
                    RegistroImpronte.LETTA: letta,
                    RegistroImpronte.ATTESA: attesa,
                }
            self._registro.scrivi()
            log.info(
                "fingerprint register saved: %s (%s)",
                self._registro.percorso,
                ", ".join(
                    f"{s} {len(v.get(RegistroImpronte.LETTA, ()))} read + "
                    f"{len(v.get(RegistroImpronte.ATTESA, ()))} waiting"
                    for s, v in sorted(self._registro.per_sorgente.items())
                ),
            )
        if not self._proposte and not self._proposte_impronta and not fonti_ferme:
            return
        now = datetime.now(timezone.utc).isoformat()  # noqa: UP017

        for sorgente, fonti in fonti_ferme.items():
            voce = self._stato["sorgenti"].setdefault(sorgente, {})
            if fonti:
                voce["fonti_in_attesa"] = fonti
            else:
                voce.pop("fonti_in_attesa", None)
        for sorgente, proposto in self._proposte.items():
            voce = self._stato["sorgenti"].setdefault(sorgente, {})
            prec = voce.get("ultimo_extracted_at")
            if isinstance(prec, str) and prec >= proposto:
                continue
            voce["ultimo_extracted_at"] = proposto
            voce["aggiornato"] = now


        for sorgente, imp in self._proposte_impronta.items():
            voce = self._stato["sorgenti"].setdefault(sorgente, {})
            voce["impronta_senza_marca"] = imp
            voce["aggiornato"] = now
        self._stato["version"] = 1
        KNOWLEDGE_META_DIR.mkdir(parents=True, exist_ok=True)
        safe_write_json(self._percorso, self._stato, indent=2, ensure_ascii=True, fsync=True)
        log.info("watermark saved: %s", self._percorso)
