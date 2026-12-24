#!/usr/bin/env python3
""



















































































from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import glob
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


_MOTORE = str(TOOLS / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)

from audio import au_scheda as S  # noqa: E402
from sb_lingua import F  # noqa: E402




VERSIONE = 2
EXIT_BUSY = 75
EXIT_USO = 2



DEPOSITO = S.RELATIVI["catena_deposito"]
NOME_RICEVUTA = "ricevuta.json"
LUCCHETTO = "pulizia.lock"




SEGNI_DELLA_LINGUA = ("sbagliata", "in_parte", "forse")
MOTIVI_INUTILI = ("quasi_niente", "stesso_testo", "sostituita_dai_pezzi")
SEGNI_POSSIBILI = SEGNI_DELLA_LINGUA + MOTIVI_INUTILI


SEGNI_DI_PARTENZA = SEGNI_POSSIBILI



CON_SOSTITUTO = ("in_parte", "sostituita_dai_pezzi")



FONTI_DELLA_CATENA = {
    "tactiq": "tactiq",
    "attio": "attio_call",
    "plaud": "plaud",
    "voicememos": "voice_memo",
}

ORDINE = ("ricerca", "decisioni", "relazioni", "fatti_profondi", "kb")





LUCCHETTI_DELLA_CATENA = (
    "pipeline-run",
    "knowledge-extract",
    "extract-relationships",
    "deep-extract",
    "l3-index",
    "l2-episodes",
    "xs-l2-merge",
    "xs-l2-entity-resolve",
    "l4-05-recal",

    "extract-decisions",
)


AVVISO_LUCCHETTI = (
    "The tool does not write while one of the locks it lists is alive ("
    + ", ".join(LUCCHETTI_DELLA_CATENA)
    + "): it does not see a manual run of other scripts that write to the same places without a lock."
)


ID_PER_FILTRO = 500


@dataclass(frozen=True)
class Parquet:
    ""

    file: str
    fonte: str
    chiave: str




    doppioni: tuple[str, ...]
    fatto: str = ""




    quando: str = ""
    risposta: str = ""
    campi_risposta: tuple[tuple[str, str], ...] = ()





    fuori_dall_id: tuple[str, ...] = ()

    stadio: str = ""





NOME_DELLA_CHIAVE = "CHIAVE_DI_UNIONE"




PARQUET: dict[str, tuple[Parquet, ...]] = {

    "decisioni": (
        Parquet(
            "l3/nlp/decisions.parquet",
            "source",
            "meeting_id",
            ("meeting_id", "decision_text"),
            risposta="decisions",
            campi_risposta=(("decision_text", "text"),),
        ),
        Parquet(
            "l3/nlp/action-items.parquet",
            "source",
            "meeting_id",
            ("meeting_id", "action_text"),
            risposta="action_items",
            campi_risposta=(("action_text", "text"),),
        ),
        Parquet(
            "l3/nlp/financial-mentions.parquet",
            "source",
            "meeting_id",
            ("meeting_id", "amount", "entity", "type"),
            risposta="financial_mentions",
            campi_risposta=(("amount", "amount"), ("entity", "entity"), ("type", "type")),
        ),
    ),

    "relazioni": (



        Parquet(
            "l3/nlp/relationship-facts.parquet",
            "source_type",
            "source_id",
            ("fact_id",),
            "fact_id",
            quando="extracted_at",
        ),
    ),



    "fatti_profondi": (
        Parquet(
            "l3/nlp/deep-facts.parquet",
            "source_type",
            "source_id",
            ("fact_id",),
            "fact_id",
            quando="extracted_at",
            fuori_dall_id=("category", "subcategory", "counterparty", "subject_person_id"),
            stadio="fatti_profondi",
        ),
    ),
}



FILE_DEL_KB = {p.file: p for posto in ("relazioni", "fatti_profondi") for p in PARQUET[posto]}

RICERCA_DIR = "l3/vectordb"
RICERCA_TABELLA = "sbk_chunks"
RICERCA_DEPOSITO = "l3/vectordb/sbk_chunks.parquet"


RICERCA_NON_SI_TOCCA = ("in_parte",)

KB_SCHEDE = "knowledge/entities"
KB_FATTI = "knowledge/facts"




CACHE = {
    "decisioni": "l3/nlp/batch-responses",
    "relazioni": "l3/nlp/relationship-responses",
    "fatti_profondi": "l3/nlp/deep-responses",
}


class Occupato(Exception):
    ""





@dataclass
class Cattura:
    ""


    id: str
    chiave: str
    file: str
    testo_in: str
    segno: str
    tratti: list[list[float]] = field(default_factory=list)
    fonte: str = "tactiq"


    tratti_ora: list[list[float]] = field(default_factory=list)
    versione_segni: int = 0

    pezzi: list[str] = field(default_factory=list)
    pezzi_noti: bool = False

    riunione_condivisa: bool = False


    coperta: bool = False

    def ricevuta(self) -> dict[str, Any]:
        voce: dict[str, Any] = {
            "id": self.id,
            "fonte": self.fonte,
            "segno": self.segno,
            "tratti": self.tratti,
        }
        if self.pezzi_noti:
            voce["pezzi"] = len(self.pezzi)
        return voce

    def nella_catena(self) -> str:
        ""
        return FONTI_DELLA_CATENA.get(self.fonte, "")

    def chiavi_dei_fatti(self) -> set[str]:
        ""



        if self.fonte == "attio":
            return set() if self.riunione_condivisa else {self.chiave} - {""}
        if self.fonte == "voicememos":
            return {self.file} - {""}
        return {self.chiave, self.file} - {""}

    def chiave_della_ricerca(self) -> str:
        ""

        return self.chiave if self.fonte == "tactiq" else self.file


def catture_da_togliere(
    radice: Path, segni: Iterable[str] = SEGNI_DI_PARTENZA
) -> tuple[list[Cattura], str]:
    ""







    voglio = {s for s in segni if s in SEGNI_POSSIBILI}
    dalle_scelte = _segni_dalle_scelte(radice)
    if dalle_scelte is not None:
        righe, da = dalle_scelte, "scelte"
    else:
        righe, da = _segni_dall_indice(radice), "indice"
        if righe is None:
            righe, da = [], "nessuno"
    versione = _versione_segni(radice) if da == "scelte" else 0
    fuori: list[Cattura] = []
    for r in righe:
        segno = str(r.get("segno") or "")
        if segno not in voglio or segno not in SEGNI_DELLA_LINGUA:
            continue
        cid = str(r.get("id") or "")
        if not cid.startswith("tactiq:"):
            continue
        testo_in = str(r.get("testo_in") or "")
        tratti = [
            [float(a), float(b)]
            for a, b in (r.get("tratti") or [])
            if b is not None and a is not None
        ]
        if segno == "in_parte" and not tratti:
            continue
        fuori.append(
            Cattura(
                id=cid,
                chiave=str(r.get("chiave_catena") or cid.split(":", 1)[1]),
                file=Path(testo_in).stem if testo_in else "",
                testo_in=testo_in,
                segno=segno,
                tratti=tratti if segno == "in_parte" else [],
                tratti_ora=[
                    [float(a), float(b)]
                    for a, b in (r.get("tratti_ora") or [])
                    if a is not None and b is not None
                ]
                if segno == "in_parte"
                else [],
                versione_segni=versione,
                coperta=segno == "in_parte" and str(r.get("ruolo_testo") or "") == "coperta",
            )
        )
    inutili = _inutili_dalle_scelte(radice) or []
    if any(str(r.get("motivo") or "") in voglio for r in inutili):
        ix = _dall_indice(radice)
        for r in inutili:
            motivo = str(r.get("motivo") or "")
            if motivo not in voglio or motivo not in MOTIVI_INUTILI:
                continue
            cid, fonte = str(r.get("id") or ""), str(r.get("fonte") or "")
            testo_in = str(r.get("testo_in") or "").split("#", 1)[0]
            c = Cattura(
                id=cid,
                chiave=str(r.get("chiave_catena") or ""),
                file=Path(testo_in).stem if testo_in else "",
                testo_in=testo_in,
                segno=motivo,
                fonte=fonte,
            )
            if fonte == "attio":
                c.riunione_condivisa = ix.registrazioni_attio.get(c.chiave, 0) != 1
            if motivo == "sostituita_dai_pezzi" and cid in ix.pezzi:
                c.pezzi, c.pezzi_noti = ix.pezzi[cid], True
            fuori.append(c)
    return sorted(fuori, key=lambda c: c.id), da


def _versione_segni(radice: Path) -> int:
    ""
    try:
        d = json.loads(S.percorso("scelte", radice).read_text(encoding="utf-8"))
        return int(d.get("versione_segni") or 0) if isinstance(d, dict) else 0
    except (OSError, ValueError, TypeError):
        return 0


def _comune():
    ""
    cartella = str(TOOLS / "cross-source")
    if cartella not in sys.path:
        sys.path.insert(0, cartella)
    import xs_l3_common

    return xs_l3_common


def _inutili_dalle_scelte(radice: Path) -> list[dict] | None:
    ""

    try:
        d = json.loads(S.percorso("scelte", radice).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    voci = d.get("inutili") if isinstance(d, dict) else None
    if not isinstance(voci, list):
        return None
    return [v for v in voci if isinstance(v, dict)]


@dataclass
class _Indice:
    ""



    registrazioni_attio: dict[str, int] = field(default_factory=dict)
    pezzi: dict[str, list[str]] = field(default_factory=dict)


def _dall_indice(radice: Path) -> _Indice:
    ""

    out = _Indice()
    p = S.percorso("indice", radice)
    if not p.exists():
        return out
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    except sqlite3.Error:
        return out
    try:
        colonne = {r[1] for r in con.execute("PRAGMA table_info(catture)")}
        if not {"record_kb", "testo_in", "stato_fonte", "plaud"} <= colonne:
            return out
        conta: Counter = Counter()
        for (rkb,) in con.execute(
            "SELECT record_kb FROM catture WHERE fonte = 'attio' AND stato = 'presente' AND testo_in != ''"
        ):
            conta[str(rkb or "")] += 1
        out.registrazioni_attio = dict(conta)
        stati = {
            cid: (str(rkb or ""), str(sf or ""))
            for cid, rkb, sf in con.execute(
                "SELECT id, record_kb, stato_fonte FROM catture WHERE fonte = 'plaud' AND stato = 'presente'"
            )
        }
        for cid, plaud in con.execute(
            "SELECT id, plaud FROM catture WHERE fonte = 'plaud' AND stato_fonte = 'sostituita' AND stato = 'presente'"
        ):
            try:
                ids = (json.loads(plaud or "{}") or {}).get("sostituita_da") or []
            except (ValueError, AttributeError):
                continue
            pezzi = []
            for pid in ids:
                rkb, sf = stati.get(
                    pid if str(pid).startswith("plaud:") else f"plaud:{pid}", ("", "")
                )
                if sf == "trascritta" and rkb:
                    pezzi.append(rkb)
            out.pezzi[cid] = pezzi
        return out
    except sqlite3.Error:
        return out
    finally:
        con.close()





def segnato_illeggibile(file_della_risposta: Path) -> bool:
    ""



    return _e_segnato(_leggi_risposta(file_della_risposta))


def _e_segnato(dati: Any) -> bool:
    if dati is None:
        return False
    _comune()
    import xs_abbonamento

    return bool(xs_abbonamento.e_illeggibile(dati))


def _leggi_risposta(f: Path) -> Any:
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def risposta_illeggibile(f: Path) -> bool:
    ""



    dati = _leggi_risposta(f)
    if not isinstance(dati, dict):
        return False
    if _e_segnato(dati) and dati.get("_unione") != "grezza":
        return True
    r = dati.get("_risposta")
    return isinstance(r, dict) and bool(r.get("pezzi_illeggibili"))



FILE_DEGLI_STADI = {
    "decisioni": "xs-l3-extract.py",
    "relazioni": "xs-l3-extract-relationships.py",
    "fatti_profondi": "xs-l3-deep-extract.py",
}


class Stadi:
    ""




    def __init__(self, radice: Path):
        self.radice = radice
        self._moduli: dict[str, Any] = {}
        self._documenti: dict[tuple[str, str], dict[str, dict]] = {}

    def modulo(self, stadio: str):
        if stadio not in self._moduli:
            p = TOOLS / "cross-source" / FILE_DEGLI_STADI[stadio]
            if str(p.parent) not in sys.path:
                sys.path.insert(0, str(p.parent))
            spec = importlib.util.spec_from_file_location(f"au_catena_pulizia_{stadio}", p)
            m = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = m
            spec.loader.exec_module(m)
            r = self.radice

            if stadio == "decisioni":
                m.PLAUD_DIR, m.TACTIQ_DIR = r / "plaud/raw", r / "tactiq/processed"
            else:
                lettori = m if stadio == "relazioni" else m._rel_mod
                lettori.PLAUD_DIR, lettori.TACTIQ_RAW_DIR = r / "plaud/raw", r / "tactiq/raw"

                if stadio == "relazioni":
                    m.RELATIONSHIP_RESPONSES_DIR = r / CACHE["relazioni"]
                else:
                    m.DEEP_RESPONSES_DIR = r / CACHE["fatti_profondi"]
            self._moduli[stadio] = m
        return self._moduli[stadio]

    def documenti(self, stadio: str, fonte: str) -> dict[str, dict]:
        ""


        chiave = (stadio, fonte)
        if chiave not in self._documenti:
            m = self.modulo(stadio)
            if stadio == "decisioni":
                lettore = {
                    "plaud": m.load_plaud_transcripts,
                    "tactiq": m.load_tactiq_transcripts,
                }.get(fonte)
                docs = lettore() if lettore else []
                self._documenti[chiave] = {str(t.get("meeting_id")): t for t in docs}
            else:
                docs = m.documenti_della_fonte(fonte) if fonte in m.LOADERS else []
                self._documenti[chiave] = {str(d.get("source_id")): d for d in docs}
        return self._documenti[chiave]

    def prima_del_taglio(self, stadio: str, fonte: str) -> set[str]:
        ""



        chiave = (stadio, f"{fonte}:prima_del_taglio")
        if chiave not in self._documenti:
            m = self.modulo(stadio)
            if stadio == "decisioni":
                lettore = {"tactiq": m.load_tactiq_transcripts, "plaud": m.load_plaud_transcripts}
                taglia = m.taglia_in_parte
                m.taglia_in_parte = lambda docs, *_a, **_k: docs
                try:
                    docs = lettore[fonte]() if fonte in lettore else []
                finally:
                    m.taglia_in_parte = taglia
                self._documenti[chiave] = {str(t.get("meeting_id")): t for t in docs}
            else:
                docs = m.LOADERS[fonte]() if fonte in m.LOADERS else []
                self._documenti[chiave] = {str(d.get("source_id")): d for d in docs}
        return set(self._documenti[chiave])

    def ha_dato_i_fatti(self, stadio: str, doc: dict) -> tuple[bool, list[Path], bool]:
        ""












        r = self.radice
        m = self.modulo(stadio)
        if stadio == "decisioni":
            if len(m.get_full_text(doc)) < 100:
                return True, [], False
            f = r / CACHE[stadio] / m._file_risposta(doc).name
            return f.exists(), [f] if f.exists() else [], risposta_illeggibile(f)
        stato = m.stato_del_documento(doc)
        if stato == "mai":
            return True, [], False
        cartella = r / CACHE[stadio] / str(doc.get("source") or "")
        nome = m._nome(doc)
        file = sorted(
            p
            for p in [
                cartella / f"{nome}.json",
                cartella / f"{nome}_consolidated.json",
                *cartella.glob(f"{glob.escape(nome)}_chunk_*.json"),
            ]
            if p.exists()
        )
        return stato == "finito", file, any(risposta_illeggibile(p) for p in file)


@dataclass
class Sostituto:
    ""



    pronto: bool
    ora: float | None = (
        None
    )
    nuove: set[tuple] | None = None
    resta: str = ""

    a_parte: str = ""


def sostituto(
    radice: Path, c: Cattura, stadio: str, spec: Parquet | None = None, stadi: Stadi | None = None
) -> Sostituto:
    ""














    stadi = stadi or Stadi(radice)
    if c.segno == "sostituita_dai_pezzi":
        if not (c.pezzi_noti and c.pezzi):
            return Sostituto(False)
        docs = stadi.documenti(stadio, "plaud")
        tutti_pronti = True
        for p in c.pezzi:
            d = docs.get(p)
            if d is None:
                continue
            pronto, _file, illeggibile = stadi.ha_dato_i_fatti(stadio, d)
            if illeggibile:
                return Sostituto(False, resta="sostituto_illeggibile")
            tutti_pronti = tutti_pronti and pronto
        return Sostituto(tutti_pronti)
    if c.coperta:
        return Sostituto(False, resta="in_parte_coperta")
    chiave = c.chiave if stadio == "decisioni" else c.file
    d = stadi.documenti(stadio, "tactiq").get(chiave)
    if d is None:
        if chiave in stadi.prima_del_taglio(stadio, "tactiq"):
            return Sostituto(True, ora=float("inf"), nuove=set(), a_parte="in_parte_tagliata_tutta")
        return Sostituto(False, resta="in_parte_non_letta")
    if not d.get("taglio"):
        return Sostituto(False, resta="in_parte_non_tagliata")
    pronto, file, illeggibile = stadi.ha_dato_i_fatti(stadio, d)
    if illeggibile:
        return Sostituto(False, resta="sostituto_illeggibile")
    if not pronto:
        return Sostituto(False)
    if stadio != "decisioni":
        return Sostituto(True, ora=min((p.stat().st_mtime for p in file), default=float("inf")))
    nuove: set[tuple] = set()
    if file:
        try:
            risposta = json.loads(file[0].read_text(encoding="utf-8"))
        except (OSError, ValueError):
            risposta = {}
        if spec is not None and spec.risposta and isinstance(risposta, dict):
            for voce in risposta.get(spec.risposta) or []:
                if isinstance(voce, dict):
                    nuove.add(
                        tuple(str(voce.get(campo) or "") for _col, campo in spec.campi_risposta)
                    )
    return Sostituto(True, nuove=nuove)


def _ora(v: Any) -> float | None:
    ""

    if v is None or v != v:  # noqa: PLR0124
        return None
    if isinstance(v, dt.datetime):
        return (v if v.tzinfo else v.replace(tzinfo=dt.UTC)).timestamp()
    try:
        t = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.UTC)).timestamp()


def _segni_dalle_scelte(radice: Path) -> list[dict] | None:
    ""





    try:
        d = json.loads(S.percorso("scelte", radice).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    segni = d.get("segnate") if isinstance(d, dict) else None
    if not isinstance(segni, list):
        return None
    return [s for s in segni if isinstance(s, dict) and s.get("fonte", "tactiq") == "tactiq"]


def _segni_dall_indice(radice: Path) -> list[dict] | None:
    ""
    p = S.percorso("indice", radice)
    if not p.exists():
        return None
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    except sqlite3.Error:
        return None
    try:
        colonne = {r[1] for r in con.execute("PRAGMA table_info(catture)")}
        if not {"segno_testo", "segni_testo"} <= colonne:
            return []
        righe = []
        for cid, testo_in, chiave, segno, segni in con.execute(
            "SELECT id, testo_in, chiave_gemelli, segno_testo, segni_testo FROM catture "
            "WHERE fonte = 'tactiq' AND stato = 'presente' AND segno_testo != ''"
        ):
            try:
                finestre = (json.loads(segni or "{}") or {}).get("finestre") or []
            except ValueError:
                finestre = []
            righe.append(
                {
                    "id": cid,
                    "testo_in": testo_in or "",
                    "chiave_catena": chiave or "",
                    "segno": segno,
                    "tratti": finestre,
                }
            )
        return righe
    except sqlite3.Error:
        return None
    finally:
        con.close()





@dataclass
class Scelta:
    ""

    posto: str
    file: str
    righe: int = 0
    maschera: list[bool] = field(default_factory=list)

    famiglie: list[str] = field(default_factory=list)
    per_segno: Counter = field(default_factory=Counter)
    catture: set[str] = field(default_factory=set)

    aspettano: Counter = field(default_factory=Counter)
    catture_aspettano: set[str] = field(default_factory=set)


    non_si_distingue: Counter = field(default_factory=Counter)

    attesa: list[bool] = field(default_factory=list)


    restano: Counter = field(default_factory=Counter)

    documenti_restano: dict[str, set[str]] = field(default_factory=dict)

    escono_a_parte: Counter = field(default_factory=Counter)
    documenti_a_parte: dict[str, set[str]] = field(default_factory=dict)

    vuote: Counter = field(default_factory=Counter)
    misti: int = 0

    schede: dict[str, list[str]] = field(default_factory=dict)

    ids: list[str] = field(default_factory=list)

    @property
    def da_togliere(self) -> int:
        if self.posto == "kb":
            return sum(len(v) for v in self.schede.values())
        if self.posto == "ricerca":
            return len(self.ids)
        return sum(self.maschera)


def _per_fonte(catture: list[Cattura], come) -> dict[tuple[str, str], Cattura]:
    ""
    out: dict[tuple[str, str], Cattura] = {}
    for c in catture:
        fonte = c.nella_catena()
        if not fonte:
            continue
        for k in come(c):
            if k:
                out[(fonte, k)] = c
    return out


def _attio_condivise(catture: list[Cattura]) -> dict[str, Cattura]:
    ""

    return {
        c.chiave: c for c in catture if c.fonte == "attio" and c.riunione_condivisa and c.chiave
    }




CHIAVE_A_PEZZI = re.compile(r"^(?P<chiave>.+)_chunk_\d+$")


def _scegli_parquet(
    radice: Path,
    posto: str,
    spec: Parquet,
    catture: list[Cattura],
    sost: dict,
    stadi: Stadi | None = None,
) -> Scelta:
    import pyarrow.parquet as pq

    sc = Scelta(posto=posto, file=spec.file)
    p = radice / spec.file
    if not p.exists():
        return sc
    nomi = set(pq.read_schema(p).names)
    extra = [c for c, _ in spec.campi_risposta] + ([spec.quando] if spec.quando else [])
    colonne = [spec.fonte, spec.chiave, *[c for c in extra if c in nomi]]
    t = pq.read_table(p, columns=list(dict.fromkeys(colonne)))
    col = {n: t.column(n).to_pylist() for n in t.column_names}
    del t
    per_chiave = _per_fonte(catture, Cattura.chiavi_dei_fatti)
    condivise = _attio_condivise(catture)
    fonti, chiavi = col[spec.fonte], col[spec.chiave]
    sc.righe = len(fonti)
    sc.maschera = [False] * sc.righe
    sc.famiglie = [""] * sc.righe
    sc.attesa = [False] * sc.righe
    stadi = stadi or Stadi(radice)
    for i, (f, k) in enumerate(zip(fonti, chiavi, strict=True)):
        f, k = str(f or ""), str(k or "")
        c = per_chiave.get((f, k))
        a_pezzi = False
        if c is None:
            m = CHIAVE_A_PEZZI.match(k)
            if m:
                k = m.group("chiave")
                c = per_chiave.get((f, k))
                a_pezzi = c is not None
        if c is None:
            if f == "attio_call" and k in condivise:
                sc.non_si_distingue["riunione_di_attio"] += 1
            continue
        if c.segno in CON_SOSTITUTO:
            chiave_s = (c.id, posto, spec.file)
            if chiave_s not in sost:
                sost[chiave_s] = sostituto(radice, c, posto, spec, stadi)
            s = sost[chiave_s]
            if s.resta:
                sc.restano[s.resta] += 1
                sc.documenti_restano.setdefault(s.resta, set()).add(c.id)
                continue
            if not s.pronto:
                sc.aspettano[c.segno] += 1
                sc.catture_aspettano.add(c.id)
                sc.attesa[i] = True
                continue
            if c.segno == "in_parte":


                vecchio = True if (a_pezzi or s.a_parte) else _e_vecchio(spec, col, i, s)
                if vecchio is None:
                    sc.non_si_distingue["in_parte_senza_ora"] += 1
                    continue
                if not vecchio:
                    continue
            if s.a_parte:
                sc.escono_a_parte[s.a_parte] += 1
                sc.documenti_a_parte.setdefault(s.a_parte, set()).add(c.id)
        sc.maschera[i] = True
        sc.famiglie[i] = c.segno
        sc.per_segno[c.segno] += 1
        sc.catture.add(c.id)
    return sc













MARGINE_TAGLIO_S = 60


def _e_vecchio(spec: Parquet, col: dict, i: int, s: Sostituto) -> bool | None:
    ""
    if spec.quando:
        if s.ora == float("inf"):
            return True
        if s.ora is None or spec.quando not in col:
            return None
        ora = _ora(col[spec.quando][i])
        return None if ora is None else ora < s.ora - MARGINE_TAGLIO_S
    if s.nuove is None or not spec.campi_risposta:
        return None
    if any(c not in col for c, _ in spec.campi_risposta):
        return None
    chiave = tuple(str(col[c][i] or "") for c, _ in spec.campi_risposta)
    return chiave not in s.nuove


def _tabella_ricerca(radice: Path):
    if not (radice / RICERCA_DIR / f"{RICERCA_TABELLA}.lance").exists():
        return None
    import lancedb

    return lancedb.connect(str(radice / RICERCA_DIR)).open_table(RICERCA_TABELLA)


def _chiave_della_riga(source_id: str) -> tuple[str, str, str]:
    ""
    parti = str(source_id or "").split(":")
    if len(parti) >= 3:
        return parti[0], ":".join(parti[1:-1]), parti[-1]
    if len(parti) == 2:
        return parti[0], parti[1], ""
    return parti[0], "", ""


def _scegli_ricerca(radice: Path, catture: list[Cattura]) -> Scelta:
    ""

    sc = Scelta(posto="ricerca", file=f"{RICERCA_DIR}/{RICERCA_TABELLA}.lance")
    tbl = _tabella_ricerca(radice)
    if tbl is None:
        return sc
    per_chiave = _per_fonte(
        [c for c in catture if c.segno not in RICERCA_NON_SI_TOCCA],
        lambda c: {c.chiave_della_ricerca()},
    )
    tipi = sorted({f for f, _k in per_chiave})
    sc.righe = tbl.count_rows()
    if not tipi:
        return sc
    filtro = "source_type IN (" + ", ".join(f"'{t}'" for t in tipi) + ")"
    t = tbl.search().where(filtro).select(["id", "source_id"]).limit(100_000_000).to_arrow()
    for rid, sid in zip(t.column("id").to_pylist(), t.column("source_id").to_pylist(), strict=True):
        tipo, chiave, _n = _chiave_della_riga(sid)
        c = per_chiave.get((tipo, chiave))
        if c is None:
            continue
        sc.ids.append(str(rid))
        sc.per_segno[c.segno] += 1
        sc.catture.add(c.id)
    return sc


@dataclass
class FattiDelKB:
    ""


    tolti: dict[str, set[str]]
    famiglia: dict[str, str]
    attesa: dict[str, set[str]]



    sostenuti: dict[str, int] = field(default_factory=dict)



    sostenuti_diversi: dict[str, int] = field(default_factory=dict)


def fatti_sbagliati(radice: Path, scelte: dict[str, list[Scelta]]) -> FattiDelKB:
    ""


















    import pyarrow.parquet as pq

    out = FattiDelKB({f: set() for f in FILE_DEL_KB}, {}, {f: set() for f in FILE_DEL_KB})
    restano: dict[str, set[str]] = {}

    campi_restano: dict[str, dict[str, set[tuple]]] = {}
    sostenuti: dict[str, set[str]] = {f: set() for f in FILE_DEL_KB}
    diversi: dict[str, set[str]] = {f: set() for f in FILE_DEL_KB}

    def _campi(tabella, spec: Parquet) -> list[tuple] | None:
        ""
        nomi = tabella.schema.names
        if not any(c in nomi for c in spec.fuori_dall_id):
            return None
        vuota = [None] * tabella.num_rows
        colonne = [
            tabella.column(c).to_pylist() if c in nomi else vuota for c in spec.fuori_dall_id
        ]
        return [tuple("" if v is None else str(v) for v in r) for r in zip(*colonne, strict=True)]

    def _leggi(percorso: Path, spec: Parquet):
        nomi = pq.read_schema(percorso).names
        voglio = [spec.fatto, *(c for c in spec.fuori_dall_id if c in nomi)]
        t = pq.read_table(percorso, columns=voglio)
        return t.column(spec.fatto).to_pylist(), _campi(t, spec)

    def _sostenuto(file: str, x: str, campi: tuple | None) -> None:
        sostenuti[file].add(x)
        noti = campi_restano.get(file)
        if campi is not None and noti is not None and campi not in noti.get(x, ()):
            diversi[file].add(x)

    def _segna_chi_resta(
        file: str, ids: list, campi: list[tuple] | None, maschera: list[bool]
    ) -> None:
        restano[file] = {str(x) for x, m in zip(ids, maschera, strict=True) if x and not m}
        if campi is not None:
            per: dict[str, set[tuple]] = {}
            for x, m, c in zip(ids, maschera, campi, strict=True):
                if x and not m:
                    per.setdefault(str(x), set()).add(c)
            campi_restano[file] = per

    for posto in ("relazioni", "fatti_profondi"):
        for sc in scelte.get(posto, []):
            spec = FILE_DEL_KB[sc.file]
            if not any(sc.maschera) and not any(sc.attesa):
                continue
            ids, campi = _leggi(radice / sc.file, spec)
            _segna_chi_resta(sc.file, ids, campi, sc.maschera)
            for i, (x, m, fam, a) in enumerate(
                zip(ids, sc.maschera, sc.famiglie, sc.attesa, strict=True)
            ):
                if not x:
                    continue
                if m:
                    if str(x) in restano[sc.file]:
                        _sostenuto(sc.file, str(x), campi[i] if campi is not None else None)
                        continue
                    out.tolti[sc.file].add(str(x))

                    out.famiglia.setdefault(str(x), fam)
                elif a:
                    out.attesa[sc.file].add(str(x))
    for ric in _ricevute(radice):

        if ric.get("stato") not in ("applicata", "rimessa_in_parte"):
            continue
        for voce in ric.get("posti") or []:
            if voce.get("rimessa"):
                continue
            if voce.get("file") in FILE_DEL_KB and voce.get("deposito"):
                d = radice / voce["deposito"]
                if d.exists():
                    spec = FILE_DEL_KB[voce["file"]]
                    if voce["file"] not in restano:

                        vivo = radice / voce["file"]
                        if vivo.exists():
                            ids_v, campi_v = _leggi(vivo, spec)
                            _segna_chi_resta(voce["file"], ids_v, campi_v, [False] * len(ids_v))
                        else:
                            restano[voce["file"]] = set()
                    ids_d, campi_d = _leggi(d, spec)
                    for i, x in enumerate(ids_d):
                        if not x:
                            continue
                        if str(x) in restano[voce["file"]]:
                            _sostenuto(
                                voce["file"], str(x), campi_d[i] if campi_d is not None else None
                            )
                            continue
                        out.tolti[voce["file"]].add(str(x))
                        out.famiglia.setdefault(str(x), "deposito")
    out.sostenuti = {f: len(v) for f, v in sostenuti.items() if v}
    out.sostenuti_diversi = {f: len(v) for f, v in diversi.items() if v}
    return out


def _provenienze(fatto: dict) -> list[tuple[str, str]]:
    righe = []
    for o in [fatto.get("source") or {}, *(fatto.get("observations") or [])]:
        if isinstance(o, dict):
            righe.append((str(o.get("source_file") or ""), str(o.get("record_id") or "")))
    return righe


def esito_fatto(
    fatto: dict, tolti: dict[str, set[str]], attesa: dict[str, set[str]] | None = None
) -> str:
    ""


    attesa = attesa or {}
    prov = _provenienze(fatto)
    escono = [(f, r) for f, r in prov if r and r in tolti.get(f, ())]
    aspettano = [(f, r) for f, r in prov if r and r in attesa.get(f, ())]
    if not escono and not aspettano:
        return ""
    if len(escono) + len(aspettano) < len(prov):
        return "misto"
    return "aspetta" if aspettano else "solo"


def _schede(radice: Path) -> Iterator[Path]:
    base = radice / KB_SCHEDE
    if not base.exists():
        return
    for tipo in sorted(base.iterdir()):
        if tipo.is_dir():
            yield from sorted(tipo.glob("*.json"))


def _scegli_kb(radice: Path, fk: FattiDelKB) -> Scelta:
    sc = Scelta(posto="kb", file=KB_SCHEDE)


    for n in fk.sostenuti.values():
        sc.restano["id_ancora_nel_file"] += n
    for n in fk.sostenuti_diversi.values():
        sc.restano["id_ancora_nel_file_con_campi_diversi"] += n
    if not any(fk.tolti.values()) and not any(fk.attesa.values()):
        return sc
    for p in _schede(radice):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        sc.righe += 1
        escono = []
        fatti = d.get("facts") or []
        for f in fatti:
            e = esito_fatto(f, fk.tolti, fk.attesa)
            if e == "solo":
                escono.append(str(f.get("fact_id") or ""))
                prima = next((r for _f, r in _provenienze(f) if r in fk.famiglia), "")
                sc.per_segno[fk.famiglia.get(prima, "")] += 1
            elif e == "aspetta":
                sc.aspettano["fatti"] += 1
            elif e == "misto":
                sc.misti += 1
        if escono:
            sc.schede[str(p.relative_to(radice))] = escono
            if len(escono) == len(fatti):


                sc.vuote[p.parent.name] += 1
    return sc


def scegli(
    radice: Path, catture: list[Cattura], posti: Iterable[str] = ORDINE
) -> dict[str, list[Scelta]]:
    ""
    voglio = [p for p in ORDINE if p in set(posti)]
    sost: dict = {}
    stadi = Stadi(radice)
    out: dict[str, list[Scelta]] = {}
    for posto in voglio:
        if posto == "ricerca":
            out[posto] = [_scegli_ricerca(radice, catture)]
        elif posto in PARQUET:
            out[posto] = [
                _scegli_parquet(radice, posto, spec, catture, sost, stadi)
                for spec in PARQUET[posto]
            ]
    if "kb" in voglio:

        per_kb = {
            posto: out.get(posto)
            or [
                _scegli_parquet(radice, posto, spec, catture, sost, stadi)
                for spec in PARQUET[posto]
            ]
            for posto in ("relazioni", "fatti_profondi")
        }
        out["kb"] = [_scegli_kb(radice, fatti_sbagliati(radice, per_kb))]
    return out


def _conta_cache(radice: Path, catture: list[Cattura]) -> dict[str, Any]:
    ""
    per = Counter()
    for c in catture:
        fonte = c.nella_catena()
        if not fonte:
            continue


        chiavi = c.chiavi_dei_fatti()
        for stadio in ("decisioni", "relazioni", "fatti_profondi"):
            cart = (
                radice / CACHE[stadio] if stadio == "decisioni" else radice / CACHE[stadio] / fonte
            )
            if not cart.exists():
                continue
            visti: set[str] = set()
            for k in chiavi:
                b = glob.escape(f"{fonte}_{k}" if stadio == "decisioni" else k)
                visti |= {p.name for p in cart.glob(f"{b}.json")}
                visti |= {p.name for p in cart.glob(f"{b}_chunk_*.json")}
                visti |= {p.name for p in cart.glob(f"{b}_consolidated.json")}
            per[stadio] += len(visti)
    return {"file": sum(per.values()), "per_stadio": dict(per), "restano": True}


def piano(
    radice: Path | None = None,
    *,
    posti: Iterable[str] = ORDINE,
    segni: Iterable[str] = SEGNI_DI_PARTENZA,
) -> dict[str, Any]:
    ""
    radice = radice or S.radice_dato()
    catture, da = catture_da_togliere(radice, segni)
    scelte = scegli(radice, catture, posti)
    return _riassunto(radice, catture, da, scelte, segni)


def _documenti_per_motivo(lista: list[Scelta], campo: str) -> dict[str, int]:
    ""
    per: dict[str, set[str]] = {}
    for sc in lista:
        for motivo, catture in getattr(sc, campo).items():
            per.setdefault(motivo, set()).update(catture)
    return {k: len(v) for k, v in per.items()}


def _riassunto(radice, catture, da, scelte, segni) -> dict[str, Any]:
    posti = []
    for posto, lista in scelte.items():
        per_segno, aspettano = Counter(), Counter()
        catt, catt_a = set(), set()
        for sc in lista:
            per_segno.update(sc.per_segno)
            aspettano.update(sc.aspettano)
            catt |= sc.catture
            catt_a |= sc.catture_aspettano
        voce = {
            "posto": posto,
            "file": [sc.file for sc in lista],
            "righe": sum(sc.righe for sc in lista),
            "da_togliere": sum(sc.da_togliere for sc in lista),
            "per_file": {sc.file: sc.da_togliere for sc in lista},
            "per_segno": {k: v for k, v in per_segno.items() if k},
            "catture": len(catt),
            "aspettano": dict(aspettano),
            "catture_aspettano": len(catt_a),
            "non_si_distingue": dict(sum((sc.non_si_distingue for sc in lista), Counter())),
            "restano": dict(sum((sc.restano for sc in lista), Counter())),
            "restano_documenti": _documenti_per_motivo(lista, "documenti_restano"),
            "escono_a_parte": dict(sum((sc.escono_a_parte for sc in lista), Counter())),
            "escono_a_parte_documenti": _documenti_per_motivo(lista, "documenti_a_parte"),
        }
        if posto == "kb":
            voce["aspettano"] = aspettano.get("fatti", 0)
            voce["schede"] = sum(len(sc.schede) for sc in lista)
            voce["misti"] = sum(sc.misti for sc in lista)

            voce["schede_vuote"] = dict(sum((sc.vuote for sc in lista), Counter()))
        posti.append(voce)
    fuori_catena = Counter(c.fonte for c in catture if not c.nella_catena())
    return {
        "a_secco": True,
        "radice": str(radice),
        "segni": [s for s in SEGNI_POSSIBILI if s in set(segni)],
        "segni_da": da,
        "inutili_da": "scelte" if _inutili_dalle_scelte(radice) is not None else "nessuno",
        "catture": [c.ricevuta() for c in catture],
        "catture_per_segno": dict(Counter(c.segno for c in catture)),
        "catture_per_fonte": dict(Counter(f"{c.fonte}:{c.segno}" for c in catture)),
        "fonti_fuori_dalla_catena": dict(fuori_catena),
        "sostituite_senza_pezzi_noti": sum(
            1
            for c in catture
            if c.segno == "sostituita_dai_pezzi" and not (c.pezzi_noti and c.pezzi)
        ),
        "attio_riunioni_condivise": sum(
            1 for c in catture if c.fonte == "attio" and c.riunione_condivisa
        ),
        "posti": posti,
        "cache": _conta_cache(radice, catture),
    }





def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for pezzo in iter(lambda: fh.read(1 << 20), b""):
            h.update(pezzo)
    return h.hexdigest()


def _fsync_cartella(d: Path) -> None:
    try:
        fd = os.open(d, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


@contextlib.contextmanager
def _passaggio(dove: Path) -> Iterator[Path]:
    ""

    dove.parent.mkdir(parents=True, exist_ok=True)
    fd, nome = tempfile.mkstemp(dir=dove.parent, prefix=".pulizia-", suffix=".tmp")
    os.close(fd)
    tmp = Path(nome)
    fatto = False
    try:
        yield tmp
        with open(tmp, "rb+") as fh:
            os.fsync(fh.fileno())
        if dove.exists():
            os.chmod(tmp, dove.stat().st_mode & 0o777)
        os.replace(tmp, dove)
        _fsync_cartella(dove.parent)
        fatto = True
    finally:
        if not fatto and tmp.exists():
            tmp.unlink()


def _copia(da: Path, a: Path) -> None:
    ""
    with _passaggio(a) as tmp:
        shutil.copyfile(da, tmp)
        shutil.copymode(da, tmp)


def _scrivi_parquet(tab, dove: Path) -> None:
    import pyarrow.parquet as pq

    with _passaggio(dove) as tmp:
        pq.write_table(tab, tmp)


def _scrivi_testo(testo: str, dove: Path) -> None:
    with _passaggio(dove) as tmp:
        tmp.write_text(testo, encoding="utf-8")





FORME_DELLE_SCHEDE: tuple[tuple[dict[str, Any], str], ...] = (
    ({"indent": 2, "ensure_ascii": True}, ""),
    ({"indent": 2, "ensure_ascii": False}, ""),
    ({"indent": 2, "ensure_ascii": True}, "\n"),
    ({"indent": 2, "ensure_ascii": False}, "\n"),
)


def forma_della_scheda(testo: str, d: dict) -> tuple[dict[str, Any], str]:
    ""

    for kw, fine in FORME_DELLE_SCHEDE:
        if json.dumps(d, default=str, **kw) + fine == testo:
            return kw, fine
    return FORME_DELLE_SCHEDE[0]


def _scheda_come_era(d: dict, forma: tuple[dict[str, Any], str]) -> str:
    kw, fine = forma
    return json.dumps(d, default=str, **kw) + fine


def _lucchetti_vivi(radice: Path) -> list[str]:
    vivi = []
    for nome in LUCCHETTI_DELLA_CATENA:
        p = radice / f"{nome}.pid"
        try:
            pid = int(p.read_text().strip())
        except (OSError, ValueError):
            continue
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            continue
        except PermissionError:
            pass
        vivi.append(nome)
    return vivi


@contextlib.contextmanager
def _uno_alla_volta(radice: Path) -> Iterator[None]:
    ""





    base = S.percorso("catena_deposito", radice)
    base.mkdir(parents=True, exist_ok=True)

    fh = open(base / LUCCHETTO, "a+")  # noqa: SIM115
    try:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e:
            raise Occupato("another cleanup is running") from e
        vivi = _lucchetti_vivi(radice)
        if vivi:
            raise Occupato(f"the chain is running ({', '.join(vivi)}): nothing is written now")
        yield
    finally:
        fh.close()


def _nuova_cartella(radice: Path) -> Path:
    base = S.percorso("catena_deposito", radice)
    nome = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    d = base / nome
    n = 1
    while d.exists():
        n += 1
        d = base / f"{nome}-{n}"
    d.mkdir(parents=True)
    return d


def _ricevute(radice: Path) -> list[dict]:
    out = []
    base = S.percorso("catena_deposito", radice)
    if not base.exists():
        return out
    for p in sorted(base.glob(f"*/{NOME_RICEVUTA}")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return out


def _salva_ricevuta(ric: dict, dove: Path) -> None:
    _scrivi_testo(json.dumps(ric, ensure_ascii=False, indent=1) + "\n", dove)


def _adesso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")





def applica(
    radice: Path | None = None,
    *,
    posti: Iterable[str] = ORDINE,
    segni: Iterable[str] = SEGNI_DI_PARTENZA,
) -> dict[str, Any]:
    ""

    radice = radice or S.radice_dato()
    with _uno_alla_volta(radice):
        catture, da = catture_da_togliere(radice, segni)
        scelte = scegli(radice, catture, posti)
        riassunto = _riassunto(radice, catture, da, scelte, segni)
        riassunto["a_secco"] = False
        riassunto["avvisi"] = [AVVISO_LUCCHETTI]
        if not any(sc.da_togliere for lista in scelte.values() for sc in lista):
            riassunto["ricevuta"] = None
            return riassunto
        dep = _nuova_cartella(radice)
        ric_p = dep / NOME_RICEVUTA
        ric: dict[str, Any] = {
            "versione": VERSIONE,
            "fatta": _adesso(),
            "stato": "in_corso",
            "segni": riassunto["segni"],
            "segni_da": da,
            "catture": [c.ricevuta() for c in catture],
            "posti": [],
        }
        _salva_ricevuta(ric, ric_p)
        for posto in ORDINE:
            for sc in scelte.get(posto, []):
                if not sc.da_togliere:
                    continue
                if posto == "ricerca":
                    _applica_ricerca(radice, dep, sc, ric, ric_p)
                elif posto == "kb":
                    _applica_kb(radice, dep, sc, ric, ric_p)
                else:
                    _applica_parquet(radice, dep, sc, ric, ric_p)
                _salva_ricevuta(ric, ric_p)
        ric["stato"] = "applicata"
        ric["finita"] = _adesso()
        _salva_ricevuta(ric, ric_p)
        riassunto["ricevuta"] = str(ric_p)
        return riassunto


def _applica_parquet(radice: Path, dep: Path, sc: Scelta, ric: dict, ric_p: Path) -> dict:
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    p = radice / sc.file
    voce = {
        "posto": sc.posto,
        "file": sc.file,
        "fase": "deposito",
        "sha_prima": _sha(p),
        "righe_prima": sc.righe,
        "tolte": sc.da_togliere,
        "deposito": f"{DEPOSITO}/{dep.name}/{sc.file}",
        "originale": f"{DEPOSITO}/{dep.name}/originali/{sc.file}",
        "per_segno": dict(sc.per_segno),
        "catture": sorted(sc.catture),
    }
    ric["posti"].append(voce)

    _copia(p, radice / voce["originale"])
    tab = pq.read_table(p)
    if tab.num_rows != sc.righe:
        raise RuntimeError(
            f"{sc.file}: {tab.num_rows} rows now, {sc.righe} in the plan: the file has changed"
        )
    maschera = pa.array(sc.maschera, type=pa.bool_())
    _scrivi_parquet(tab.filter(maschera), radice / voce["deposito"])
    _salva_ricevuta(ric, ric_p)

    tenute = tab.filter(pc.invert(maschera))
    del tab
    _scrivi_parquet(tenute, p)
    voce["righe_dopo"] = tenute.num_rows
    voce["sha_dopo"] = _sha(p)
    voce["fase"] = "scritto"
    return voce


def _applica_ricerca(radice: Path, dep: Path, sc: Scelta, ric: dict, ric_p: Path) -> dict:
    import pyarrow as pa

    tbl = _tabella_ricerca(radice)
    voce: dict[str, Any] = {
        "posto": "ricerca",
        "file": sc.file,
        "fase": "deposito",
        "versione_prima": tbl.version,
        "righe_prima": tbl.count_rows(),
        "tolte": len(sc.ids),
        "deposito": f"{DEPOSITO}/{dep.name}/{RICERCA_DEPOSITO}",
        "per_segno": dict(sc.per_segno),
        "catture": sorted(sc.catture),
        "ids": sc.ids,
    }
    ric["posti"].append(voce)
    colonne = [f.name for f in tbl.schema]
    pezzi = []
    for k in range(0, len(sc.ids), ID_PER_FILTRO):
        pezzo = sc.ids[k : k + ID_PER_FILTRO]
        pezzi.append(
            tbl.search().where(_filtro_id(pezzo)).limit(len(pezzo) + 10).to_arrow().select(colonne)
        )
    righe = pa.concat_tables(pezzi).cast(tbl.schema)
    if righe.num_rows != len(sc.ids):
        raise RuntimeError(f"ricerca: {righe.num_rows} rows read, {len(sc.ids)} in the plan")
    _scrivi_parquet(righe, radice / voce["deposito"])
    _salva_ricevuta(ric, ric_p)
    for k in range(0, len(sc.ids), ID_PER_FILTRO):
        tbl.delete(_filtro_id(sc.ids[k : k + ID_PER_FILTRO]))
    voce["versione_dopo"] = tbl.version
    voce["righe_dopo"] = tbl.count_rows()
    voce["fase"] = "scritto"
    return voce


def _filtro_id(ids: list[str]) -> str:
    return "id IN (" + ", ".join("'" + x.replace("'", "''") + "'" for x in ids) + ")"


def _applica_kb(radice: Path, dep: Path, sc: Scelta, ric: dict, ric_p: Path) -> None:
    for rel, escono in sorted(sc.schede.items()):
        p = radice / rel
        tipo, nome = p.parent.name, p.stem
        jsonl_rel = f"{KB_FATTI}/{tipo}/{nome}.jsonl"
        j = radice / jsonl_rel
        voce: dict[str, Any] = {
            "posto": "kb",
            "file": rel,
            "fase": "deposito",
            "sha_prima": _sha(p),
            "tolte": len(escono),
            "fatti": escono,
            "deposito": f"{DEPOSITO}/{dep.name}/{rel}",
            "originale": f"{DEPOSITO}/{dep.name}/originali/{rel}",
        }
        if j.exists():
            voce.update(
                {
                    "fatti_file": jsonl_rel,
                    "fatti_sha_prima": _sha(j),
                    "fatti_deposito": f"{DEPOSITO}/{dep.name}/{jsonl_rel}",
                    "fatti_originale": f"{DEPOSITO}/{dep.name}/originali/{jsonl_rel}",
                }
            )
        ric["posti"].append(voce)
        testo = p.read_text(encoding="utf-8")
        d = json.loads(testo)
        forma = forma_della_scheda(testo, d)


        voce["forma"] = "uguale" if _scheda_come_era(d, forma) == testo else "dello_scrittore"
        fuori = set(escono)
        tolti = [f for f in d.get("facts") or [] if str(f.get("fact_id") or "") in fuori]
        tenuti = [f for f in d.get("facts") or [] if str(f.get("fact_id") or "") not in fuori]

        _copia(p, radice / voce["originale"])
        _scrivi_testo(_scheda_come_era({**d, "facts": tolti}, forma), radice / voce["deposito"])
        righe_j: list[str] = []
        if j.exists():
            _copia(j, radice / voce["fatti_originale"])
            righe_j = j.read_text(encoding="utf-8").splitlines(keepends=True)
            _scrivi_testo(
                "".join(r for r in righe_j if _id_riga(r) in fuori), radice / voce["fatti_deposito"]
            )
        _salva_ricevuta(ric, ric_p)

        _scrivi_testo(_scheda_come_era({**d, "facts": tenuti}, forma), p)
        voce["sha_dopo"] = _sha(p)
        voce["fatti_dopo"] = len(tenuti)
        if j.exists():
            _scrivi_testo("".join(r for r in righe_j if _id_riga(r) not in fuori), j)
            voce["fatti_sha_dopo"] = _sha(j)
        voce["fase"] = "scritto"
        _salva_ricevuta(ric, ric_p)


def _id_riga(riga: str) -> str:
    try:
        return str((json.loads(riga) or {}).get("fact_id") or "")
    except ValueError:
        return ""





def rimetti(
    ricevuta: Path,
    *,
    a_secco: bool = False,
    posti: Iterable[str] | None = None,
    radice: Path | None = None,
) -> dict[str, Any]:
    ""

    ricevuta = Path(ricevuta)
    ric = json.loads(ricevuta.read_text(encoding="utf-8"))

    radice = radice or ricevuta.resolve().parent.parents[len(Path(DEPOSITO).parts)]
    voglio = set(posti) if posti else set(ORDINE)
    fatti: list[dict] = []
    avvisi = _avvisi_del_rimetti(ric, voglio) + _avviso_del_kb_da_solo(ric, voglio)
    if not a_secco:

        for a in avvisi:
            print(a, file=sys.stderr)
    gestore = contextlib.nullcontext() if a_secco else _uno_alla_volta(radice)
    with gestore:
        for voce in reversed(ric.get("posti") or []):
            if voce.get("posto") not in voglio or voce.get("rimessa"):
                continue
            if voce["posto"] == "ricerca":
                fatti.append(_rimetti_ricerca(radice, voce, a_secco))
            elif voce["posto"] == "kb":
                fatti.extend(_rimetti_kb(radice, voce, a_secco))
            else:
                fatti.append(_rimetti_parquet(radice, voce, a_secco))
            if not a_secco:
                voce["rimessa"] = _adesso()
                _salva_ricevuta(ric, ricevuta)
        if not a_secco:
            tutti = all(v.get("rimessa") for v in ric.get("posti") or [])
            ric["stato"] = "rimessa" if tutti else "rimessa_in_parte"
            ric.setdefault("rimessa", {"posti": []})
            ric["rimessa"]["quando"] = _adesso()
            ric["rimessa"]["posti"].extend(fatti)
            _salva_ricevuta(ric, ricevuta)
    return {"a_secco": a_secco, "ricevuta": str(ricevuta), "posti": fatti, "avvisi": avvisi}


def _avviso_del_kb_da_solo(ric: dict, voglio: set[str]) -> list[str]:
    ""

    if "kb" not in voglio or not any(
        v.get("posto") == "kb" and not v.get("rimessa") for v in ric.get("posti") or []
    ):
        return []
    fuori = sorted(
        {
            str(v.get("posto"))
            for v in ric.get("posti") or []
            if v.get("file") in FILE_DEL_KB
            and v.get("deposito")
            and not v.get("rimessa")
            and v.get("posto") not in voglio
        }
    )
    if not fuori:
        return []
    return [
        f"The facts put back in the KB come from rows that stay in the store ({', '.join(fuori)}): the next KB round "
        "removes them again. To keep them, put those places back too."
    ]


def _avvisi_del_rimetti(ric: dict, voglio: set[str]) -> list[str]:
    ""



    if "ricerca" not in voglio or not any(
        v.get("posto") == "ricerca" and not v.get("rimessa") for v in ric.get("posti") or []
    ):
        return []
    try:
        X = _comune()
        indice = bool(X.SCELTA_DELLA_ZONA.get("indice_ricerca"))
        segni = sorted(k for k, v in (X.SEGNI_FUORI_DALLA_CATENA or {}).items() if v)
        inutili = sorted(
            k for k, v in (getattr(X, "INUTILI_FUORI_DALLA_CATENA", {}) or {}).items() if v
        )
    except (ImportError, AttributeError):
        indice, segni, inutili = True, ["(not read)"], ["(not read)"]
    stato = F(
        f'oggi `SCELTA_DELLA_ZONA["indice_ricerca"]` è {"acceso" if indice else "spento"}, in '
        f"SEGNI_FUORI_DALLA_CATENA sono accesi {', '.join(segni) or 'nessuno'}, in INUTILI_FUORI_DALLA_CATENA "
        f"{', '.join(inutili) or 'nessuno'}",
        f'today `SCELTA_DELLA_ZONA["indice_ricerca"]` is {"on" if indice else "off"}, in '
        f"SEGNI_FUORI_DALLA_CATENA these are on: {', '.join(segni) or 'none'}, in INUTILI_FUORI_DALLA_CATENA "
        f"{', '.join(inutili) or 'none'}",
    )

    return [
        "The rows put back from the store with the switches on are removed again at the next round: to put them back, "
        "first turn off the switch of their sign in xs_l3_common (SEGNI_FUORI_DALLA_CATENA or "
        f"INUTILI_FUORI_DALLA_CATENA). The next round is the search index one, which rebuilds their source; {stato}."
    ]


def _chiave_di_unione(radice: Path, spec: Parquet) -> tuple[str, ...]:
    ""


    if spec.stadio:
        try:
            dichiarata = getattr(Stadi(radice).modulo(spec.stadio), NOME_DELLA_CHIAVE, None)

        except Exception:  # noqa: BLE001
            dichiarata = None
        if dichiarata:
            return tuple(str(c) for c in dichiarata)
    return spec.doppioni


def _rimetti_parquet(radice: Path, voce: dict, a_secco: bool) -> dict:
    import pyarrow as pa
    import pyarrow.parquet as pq

    p = radice / voce["file"]
    esito = {"posto": voce["posto"], "file": voce["file"], "righe": voce.get("tolte", 0)}
    adesso = _sha(p) if p.exists() else ""
    if voce.get("fase") != "scritto" and adesso == voce.get("sha_prima"):
        esito["come"] = "niente"
        return esito
    if adesso and adesso == voce.get("sha_dopo"):
        esito["come"] = "originale"
        if not a_secco:
            _copia(radice / voce["originale"], p)
        return esito
    esito["come"] = "unione"
    if a_secco:
        return esito
    spec = next(s for lista in PARQUET.values() for s in lista if s.file == voce["file"])
    tolte = pq.read_table(radice / voce["deposito"])
    cur = pq.read_table(p) if p.exists() else tolte.slice(0, 0)
    chiave = _chiave_di_unione(radice, spec)
    chiavi = {tuple(r) for r in zip(*(cur.column(c).to_pylist() for c in chiave), strict=True)}
    nuove = [
        tuple(r) not in chiavi
        for r in zip(*(tolte.column(c).to_pylist() for c in chiave), strict=True)
    ]

    insieme = pa.concat_tables(
        [cur, tolte.filter(pa.array(nuove, type=pa.bool_()))], promote_options="permissive"
    )
    _scrivi_parquet(insieme, p)
    esito["righe"] = sum(nuove)
    return esito


def _rimetti_ricerca(radice: Path, voce: dict, a_secco: bool) -> dict:
    import pyarrow as pa
    import pyarrow.parquet as pq

    esito = {"posto": "ricerca", "file": voce["file"], "come": "unione"}
    dep = radice / voce["deposito"]
    if not dep.exists():
        esito.update({"come": "niente", "righe": 0})
        return esito
    tolte = pq.read_table(dep)
    tbl = _tabella_ricerca(radice)
    ci_sono: set[str] = set()
    ids = tolte.column("id").to_pylist()
    for k in range(0, len(ids), ID_PER_FILTRO):
        pezzo = ids[k : k + ID_PER_FILTRO]
        t = tbl.search().where(_filtro_id(pezzo)).select(["id"]).limit(len(pezzo) + 10).to_arrow()
        ci_sono |= set(t.column("id").to_pylist())
    mancano = pa.array([i not in ci_sono for i in ids], type=pa.bool_())
    da_mettere = tolte.filter(mancano)
    esito["righe"] = da_mettere.num_rows
    if not a_secco and da_mettere.num_rows:
        tbl.add(da_mettere.cast(tbl.schema))
    return esito


def _rimetti_kb(radice: Path, voce: dict, a_secco: bool) -> Iterator[dict]:
    p = radice / voce["file"]
    adesso = _sha(p) if p.exists() else ""
    esito = {"posto": "kb", "file": voce["file"], "righe": voce.get("tolte", 0)}
    if voce.get("fase") != "scritto" and adesso == voce.get("sha_prima"):
        esito["come"] = "niente"
    elif adesso and adesso == voce.get("sha_dopo"):
        esito["come"] = "originale"
        if not a_secco:
            _copia(radice / voce["originale"], p)
    else:
        esito["come"] = "unione"
        if not a_secco:
            testo = p.read_text(encoding="utf-8")
            cur = json.loads(testo)
            forma = forma_della_scheda(testo, cur)
            ci_sono = {str(f.get("fact_id") or "") for f in cur.get("facts") or []}
            tolti = (
                json.loads((radice / voce["deposito"]).read_text(encoding="utf-8")).get("facts")
                or []
            )
            nuovi = [f for f in tolti if str(f.get("fact_id") or "") not in ci_sono]
            cur["facts"] = list(cur.get("facts") or []) + nuovi
            _scrivi_testo(_scheda_come_era(cur, forma), p)
            esito["righe"] = len(nuovi)
    yield esito
    if not voce.get("fatti_file"):
        return
    j = radice / voce["fatti_file"]
    adesso = _sha(j) if j.exists() else ""
    esito_j = {"posto": "kb", "file": voce["fatti_file"], "righe": voce.get("tolte", 0)}
    if voce.get("fase") != "scritto" and adesso == voce.get("fatti_sha_prima"):
        esito_j["come"] = "niente"
    elif adesso and adesso == voce.get("fatti_sha_dopo"):
        esito_j["come"] = "originale"
        if not a_secco:
            _copia(radice / voce["fatti_originale"], j)
    else:
        esito_j["come"] = "unione"
        if not a_secco:
            righe = j.read_text(encoding="utf-8").splitlines(keepends=True) if j.exists() else []
            ci_sono = {_id_riga(r) for r in righe}
            tolte = (
                (radice / voce["fatti_deposito"])
                .read_text(encoding="utf-8")
                .splitlines(keepends=True)
            )
            nuove = [r for r in tolte if _id_riga(r) not in ci_sono]
            _scrivi_testo("".join(righe + nuove), j)
            esito_j["righe"] = len(nuove)
    yield esito_j





def _peso(radice: Path) -> int:
    ""


    disco = sum(
        (radice / s.file).stat().st_size
        for lista in PARQUET.values()
        for s in lista
        if (radice / s.file).exists()
    )
    grezzi = sum(
        f.stat().st_size
        for cartella in ("plaud/raw", "tactiq/raw")
        if (radice / cartella).exists()
        for f in (radice / cartella).glob("*.json")
    )
    return disco * 8 + grezzi * 3 + (512 << 20)


def _posto_in_memoria(radice: Path):
    ""
    from sbk_resources import Lease, total_ram_bytes

    lz = Lease("au-catena-pulizia", need_frac=max(0.01, _peso(radice) / total_ram_bytes()))
    return lz if lz.acquire() else None


def _stampa(d: dict[str, Any]) -> None:
    if d.get("posti") and isinstance(d["posti"][0], dict) and "da_togliere" in d["posti"][0]:
        testa = "Dry run, nothing changed" if d.get("a_secco") else "Messo da parte"
        print(
            F(
                f"{testa}. Famiglie {', '.join(d['segni']) or 'nessuna'}; segno della lingua da {d['segni_da']}, "
                f"inutili da {d['inutili_da']}.",
                f"{testa}. Families {', '.join(d['segni']) or 'none'}; language mark from {d['segni_da']}, "
                f"useless ones from {d['inutili_da']}.",
            )
        )
        print(f"Catture: {len(d['catture'])} {d['catture_per_fonte']}")
        for v in d["posti"]:
            extra = (
                f", mixed that remain {v['misti']}, cards {v['schede']}, cards left without facts "
                f"(kept with an empty list: every fact of theirs came from texts that leave) {v['schede_vuote']}"
                if v["posto"] == "kb"
                else ""
            )
            aspetta = f", aspettano {v['aspettano']}" if v["aspettano"] else ""
            nsd = f", indistinguishable {v['non_si_distingue']}" if v["non_si_distingue"] else ""
            restano = (
                f", restano {v['restano']} (documenti {v.get('restano_documenti')})"
                if v.get("restano")
                else ""
            )
            a_parte = (
                f", escono a parte {v['escono_a_parte']} (documenti {v.get('escono_a_parte_documenti')})"
                if v.get("escono_a_parte")
                else ""
            )
            print(
                f"  {v['posto']:<15} da togliere {v['da_togliere']:>7} su {v['righe']:>9}"
                f"  catture {v['catture']:>4}  {v['per_segno']}{aspetta}{nsd}{restano}{a_parte}{extra}"
            )
            if v.get("restano", {}).get("sostituto_illeggibile"):
                print(
                    f"      unreadable substitute: the earlier facts remain "
                    f"({v['restano_documenti'].get('sostituto_illeggibile', 0)} documenti)"
                )
            if len(v["per_file"]) > 1:
                for f, n in v["per_file"].items():
                    print(f"      {f}: {n}")
        c = d["cache"]
        print(f"  cache (restano) {c['file']} file {c['per_stadio']}")
        if d.get("ricevuta"):
            print(f"Ricevuta: {d['ricevuta']}")
        for a in d.get("avvisi") or []:
            print(f"Attenzione. {a}")
        return
    testa = "A secco, rimetterebbe" if d.get("a_secco") else "Rimesso"
    print(f"{testa} from the receipt {d['ricevuta']}:")
    for v in d["posti"]:
        print(f"  {v['posto']:<15} {v['file']}: {v['come']}, righe {v.get('righe', 0)}")
    for a in d.get("avvisi") or []:
        print(f"Attenzione. {a}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "Sets aside what the chain has already written from wrong texts and from useless ones.",
        )
    )
    ap.add_argument("--applica", action="store_true", help="writes (without it: dry run)")
    ap.add_argument(
        "--rimetti", metavar="RICEVUTA", help="puts back what the receipt set aside"
    )
    ap.add_argument("--posto", action="append", help=f"one place at a time: {', '.join(ORDINE)}")
    ap.add_argument("--segni", default=",".join(SEGNI_DI_PARTENZA), help=", ".join(SEGNI_POSSIBILI))
    ap.add_argument("--json", action="store_true", help="the output as JSON")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return EXIT_USO
    posti = a.posto or list(ORDINE)
    sbagliati = [p for p in posti if p not in ORDINE]
    segni = [s.strip() for s in a.segni.split(",") if s.strip()]
    if sbagliati or not segni or any(s not in SEGNI_POSSIBILI for s in segni):
        print(
            f"unknown place or sign: places {', '.join(ORDINE)}; signs {', '.join(SEGNI_POSSIBILI)}",
            file=sys.stderr,
        )
        return EXIT_USO
    radice = S.radice_dato()
    lz = _posto_in_memoria(radice)
    if lz is None:
        print(
            "The Mac memory has no room right now: try again later (exit 75).",
            file=sys.stderr,
        )
        return EXIT_BUSY
    try:
        if a.rimetti:
            esito = rimetti(Path(a.rimetti), a_secco=not a.applica, posti=a.posto, radice=None)
        elif a.applica:
            esito = applica(radice, posti=posti, segni=segni)
        else:
            esito = piano(radice, posti=posti, segni=segni)
    except Occupato as e:
        print(f"{e} (uscita 75)", file=sys.stderr)
        return EXIT_BUSY
    finally:
        rilascia = getattr(lz, "release", None)
        if rilascia:
            rilascia()
    if a.json:
        print(json.dumps(esito, ensure_ascii=False, indent=1))
    else:
        _stampa(esito)
    return 0


if __name__ == "__main__":
    sys.exit(main())
