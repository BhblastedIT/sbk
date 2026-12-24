#!/usr/bin/env python3
""





































from __future__ import annotations

import argparse
import bisect
import contextlib
import fcntl
import hashlib
import importlib.util
import io
import json
import os
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from pathlib import Path

QUI = Path(__file__).resolve().parent
STRUMENTI = QUI.parent
for _p in (QUI, STRUMENTI):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import xs_temi_schema as TS  # noqa: E402
from episode_schema import (  # noqa: E402
    copie_episodio,
    episode_id_for,
    indice_episodi,
    normalizza_temi_episodio,
)

STADIO = "l2_temi_legami"

TABELLA_FATTI = "l3/nlp/facts-by-theme.parquet"
SEGNALIBRO = "l1-checkpoints/l2-temi-legami.json"
FATTI_PROFONDI = "l3/nlp/deep-facts.parquet"
EPISODI = "knowledge/episodes"



GRADI_SICURI = ("da_te", "letto_sicuro", "piattaforma")

CITAZIONE_MINIMA = 20

PAROLE_PEZZO = 8
PEZZO_MINIMO = 30

COLONNE_FATTI = (
    "conversazione",
    "fact_id",
    "source_type",
    "source_id",
    "episode_id",
    "category",
    "esito",
    "trovato",
    "unita_confini",
    "posizione",
    "tema_id",
    "titolo",
)



ESITI = ("tema", "fuori_dai_temi", "tema_escluso", "non_trovato", "senza_testo")


def log(riga: str) -> None:
    print(riga, flush=True)


def avviso(riga: str) -> None:
    print(riga, file=sys.stderr, flush=True)





def _stadio_dei_temi():
    ""

    nome = "xs_l3_temi_riunioni_per_i_legami"
    if nome in sys.modules:
        return sys.modules[nome]
    spec = importlib.util.spec_from_file_location(nome, QUI / "xs-l3-temi-riunioni.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[nome] = m
    spec.loader.exec_module(m)
    return m


ST = _stadio_dei_temi()





class Indice:
    ""


    def __init__(self) -> None:
        self.letto = False
        self.perche = ""
        self.conversazioni: dict[str, dict] = {}
        self.voci: dict[tuple[str, str], dict] = {}

    @classmethod
    def leggi(cls) -> Indice:
        ix = cls()
        p = ST.percorso_indice()
        if not p.exists():
            ix.perche = "the Audio area index is not there"
            return ix
        try:
            con = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
        except sqlite3.DatabaseError as e:
            ix.perche = f"the Audio area index doesn't open ({type(e).__name__})"
            return ix
        try:
            tabelle = {
                r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if "conversazioni" not in tabelle:
                ix.perche = "the Audio area index has no conversations"
                return ix
            col_c = {r[1] for r in con.execute("PRAGMA table_info(conversazioni)")}
            voluti = [c for c in ("id", "principale", "episodi_kb") if c in col_c]
            for r in con.execute(f"SELECT {', '.join(voluti)} FROM conversazioni"):
                d = dict(zip(voluti, r, strict=True))
                ix.conversazioni[str(d["id"])] = {
                    "principale": str(d.get("principale") or ""),
                    "episodi_kb": [str(x) for x in ST._json(d.get("episodi_kb"), []) if x]
                    if "episodi_kb" in d
                    else None,
                }
            if "voci" in tabelle:
                col_v = {r[1] for r in con.execute("PRAGMA table_info(voci)")}
                voluti = [
                    c for c in ("cattura_id", "voce", "nome", "persona_id", "grado") if c in col_v
                ]
                if {"cattura_id", "voce"} <= set(voluti):
                    for r in con.execute(f"SELECT {', '.join(voluti)} FROM voci"):
                        d = dict(zip(voluti, r, strict=True))
                        ix.voci[(str(d["cattura_id"] or ""), str(d["voce"] or ""))] = d
            ix.letto = True
        except sqlite3.DatabaseError as e:
            ix.perche = f"the Audio area index can't be read ({type(e).__name__})"
        finally:
            con.close()
        return ix





def nome_sicuro(riga: dict | None) -> tuple[str, str]:
    ""
    if not isinstance(riga, dict) or str(riga.get("grado") or "") not in GRADI_SICURI:
        return "", ""
    nome = " ".join(str(riga.get("nome") or "").split())
    if not nome:
        return "", ""
    return nome, str(riga.get("persona_id") or "").strip()


def metti_i_nomi(d: dict, ix: Indice) -> tuple[dict, Counter]:
    ""
    conta: Counter = Counter()
    mappa = TS.mappa_delle_voci(d)
    if mappa is None:
        conta["conversazioni_senza_mappa_delle_voci"] += 1
        return d, conta
    nuovo = json.loads(json.dumps(d))
    for t in nuovo.get("temi") or []:
        for p in t.get("chi_ne_parla") or []:
            dove = mappa.get(str(p.get("voce") or ""))
            nome, pid = nome_sicuro(ix.voci.get(dove) if dove else None)
            conta["voci_con_nome" if nome else "voci_senza_nome"] += 1
            p["nome"], p["persona_id"] = nome, pid
    return nuovo, conta





def tema_che_esce(f: dict, t: dict) -> bool:
    ""

    return (
        not t.get("superato_da")
        and not t.get("delicato")
        and t.get("tipo") == "lavoro"
        and f.get("strada") != "corta"
        and bool(t.get("tema_id"))
        and bool(t.get("titolo"))
    )


def temi_per_episodio(f: dict) -> list[dict]:
    temi = sorted(
        (t for t in f.get("temi") or [] if tema_che_esce(f, t)),
        key=lambda t: (int(t.get("ordine") or 0), t["tema_id"]),
    )
    return normalizza_temi_episodio(
        [{"tema_id": t["tema_id"], "titolo": t["titolo"]} for t in temi]
    )


def episodi_della_conversazione(f: dict, ix: Indice) -> list[str]:
    ""
    c = ix.conversazioni.get(f["conversazione"]) if ix.letto else None
    if c is not None and c.get("episodi_kb") is not None:
        return list(c["episodi_kb"])
    return list(f.get("episodi_kb") or [])





def normalizza_testo(s: str) -> str:
    ""
    s = unicodedata.normalize("NFKD", str(s or "").casefold())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join(re.sub(r"[\W_]+", " ", s).split())


class Testo:
    ""

    def __init__(self, battute: list[dict]) -> None:
        self.battute = battute
        parti, self.inizi = [], []
        pos = 0
        for b in battute:
            n = normalizza_testo(b.get("testo") or "")
            self.inizi.append(pos)
            parti.append(n)
            pos += len(n) + 1
        self.tutto = " ".join(parti)

    def trova(self, citazione: str) -> int | None:
        ""
        q = normalizza_testo(citazione)
        if len(q) < CITAZIONE_MINIMA:
            return None
        candidati = [q]
        parole = q.split()
        if len(parole) > PAROLE_PEZZO:
            meta = (len(parole) - PAROLE_PEZZO) // 2
            for da in (0, meta, len(parole) - PAROLE_PEZZO):
                pezzo = " ".join(parole[da : da + PAROLE_PEZZO])
                if len(pezzo) >= PEZZO_MINIMO and pezzo not in candidati:
                    candidati.append(pezzo)
        for c in candidati:
            i = self.tutto.find(c)
            if i >= 0:
                return max(0, bisect.bisect_right(self.inizi, i) - 1)
        return None


def posizione_della_battuta(battute: list[dict], i: int, unita: str) -> float | None:
    ""
    if unita == "battute":
        return float(i + 1)
    t = battute[i].get("da_s")
    if isinstance(t, bool) or not isinstance(t, int | float):
        return None
    return round(float(t) - TS.base_dei_tempi(battute), 3)


def tema_della_posizione(f: dict, pos: float) -> tuple[str, dict | None]:
    ""

    dentro: list[tuple[float, int, str, dict]] = []
    escluso = False
    for t in f.get("temi") or []:
        if t.get("superato_da"):
            continue
        tratti = [(a, b) for a, b in t.get("intervalli") or [] if a <= pos <= b]
        if not tratti:
            continue
        if tema_che_esce(f, t):
            corto = min(b - a for a, b in tratti)
            dentro.append((corto, int(t.get("ordine") or 0), t["tema_id"], t))
        else:
            escluso = True
    if dentro:
        dentro.sort(key=lambda x: (x[0], x[1], x[2]))
        return "tema", dentro[0][3]
    return ("tema_escluso" if escluso else "fuori_dai_temi"), None


def leggi_i_fatti(episodi: set[str]) -> dict[str, list[dict]]:
    ""

    p = TS.percorso(FATTI_PROFONDI)
    out: dict[str, list[dict]] = {}
    if not episodi or not p.exists():
        return out
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(p)
    nomi = set(pf.schema_arrow.names)
    colonne = [
        c for c in ("source_type", "source_id", "fact_id", "category", "context") if c in nomi
    ]
    if not {"source_type", "source_id", "fact_id", "context"} <= set(colonne):
        avviso(f"{STADIO}: {FATTI_PROFONDI} doesn't have the fact columns: no facts per topic")
        return out
    di_chi: dict[tuple[str, str], str | None] = {}
    visti: set[tuple[str, str, str]] = set()
    for blocco in pf.iter_batches(batch_size=50_000, columns=colonne):
        col = {c: blocco.column(c).to_pylist() for c in colonne}
        for i in range(blocco.num_rows):
            st, sid = str(col["source_type"][i] or ""), str(col["source_id"][i] or "")
            chiave = (st, sid)
            if chiave not in di_chi:
                eid = episode_id_for(st, sid) if st and sid else None
                di_chi[chiave] = eid if eid in episodi else None
            eid = di_chi[chiave]
            if eid is None:
                continue
            fid = str(col["fact_id"][i] or "")
            if not fid or (st, sid, fid) in visti:
                continue
            visti.add((st, sid, fid))
            out.setdefault(eid, []).append(
                {
                    "source_type": st,
                    "source_id": sid,
                    "fact_id": fid,
                    "category": str((col.get("category") or [""] * blocco.num_rows)[i] or ""),
                    "context": str(col["context"][i] or ""),
                    "episode_id": eid,
                }
            )
    return out


def firma_dei_fatti(f: dict, fatti: list[dict], fuori: set[str]) -> str:
    ""

    temi = [
        [t.get("tema_id"), t.get("intervalli"), tema_che_esce(f, t), bool(t.get("superato_da"))]
        for t in f.get("temi") or []
    ]
    fatti_k = sorted(
        [
            x["source_type"],
            x["source_id"],
            x["fact_id"],
            hashlib.sha256(x["context"].encode("utf-8")).hexdigest()[:16],
        ]
        for x in fatti
    )
    parti = [
        f.get("impronta_testo"),
        f.get("unita_confini"),
        f.get("strada"),
        temi,
        fatti_k,
        sorted(c for c in f.get("catture") or [] if c in fuori),
    ]
    return hashlib.sha256(json.dumps(parti, ensure_ascii=False).encode("utf-8")).hexdigest()[:32]


def righe_della_conversazione(
    f: dict, fatti: list[dict], ix: Indice, fuori: set[str], conta: Counter
) -> list[dict]:
    ""
    unita = f.get("unita_confini") or "secondi"
    testo: Testo | None = None
    con_confini = any(t.get("intervalli") for t in f.get("temi") or [])
    if fatti and con_confini and f.get("strada") != "riassunto":
        c = ix.conversazioni.get(f["conversazione"]) or {}
        conv = ST.Conversazione(
            id=f["conversazione"],
            principale=str(c.get("principale") or ""),
            catture=list(f.get("catture") or []),
        )
        try:
            battute, _r = ST.battute_della_conversazione(conv, fuori)
        except Exception as e:  # noqa: BLE001
            avviso(f"{STADIO}: the text of a conversation can't be read ({type(e).__name__})")
            battute = []
        conta["testi_letti"] += 1
        if battute:
            testo = Testo(battute)
    righe = []
    for x in fatti:
        esito, tema, pos = "senza_testo", None, None
        if testo is not None:
            i = testo.trova(x["context"])
            pos = posizione_della_battuta(testo.battute, i, unita) if i is not None else None
            if pos is None:
                esito = "non_trovato"
            else:
                esito, tema = tema_della_posizione(f, pos)
        righe.append(
            {
                "conversazione": f["conversazione"],
                "fact_id": x["fact_id"],
                "source_type": x["source_type"],
                "source_id": x["source_id"],
                "episode_id": x["episode_id"],
                "category": x["category"],
                "esito": esito,
                "trovato": esito in ("tema", "fuori_dai_temi", "tema_escluso"),
                "unita_confini": unita,
                "posizione": pos,
                "tema_id": tema["tema_id"] if tema else "",
                "titolo": tema["titolo"] if tema else "",
            }
        )
    return righe


def _chiave_riga(r: dict) -> tuple:
    return (r["conversazione"], r["source_type"], r["source_id"], r["fact_id"])


def byte_della_tabella(righe: list[dict]) -> bytes:
    import pyarrow as pa
    import pyarrow.parquet as pq

    schema = pa.schema(
        [
            (
                c,
                pa.bool_() if c == "trovato" else pa.float64() if c == "posizione" else pa.string(),
            )
            for c in COLONNE_FATTI
        ]
    )
    t = pa.Table.from_pylist(
        [{c: r[c] for c in COLONNE_FATTI} for r in sorted(righe, key=_chiave_riga)], schema=schema
    )
    buf = io.BytesIO()
    pq.write_table(t, buf)
    return buf.getvalue()


def righe_di_prima() -> dict[str, list[dict]]:
    ""
    p = TS.percorso(TABELLA_FATTI)
    if not p.exists():
        return {}
    try:
        import pyarrow.parquet as pq

        righe = pq.read_table(p).to_pylist()
    except Exception:  # noqa: BLE001
        return {}
    out: dict[str, list[dict]] = {}
    for r in righe:
        if set(COLONNE_FATTI) <= set(r):
            out.setdefault(str(r["conversazione"]), []).append({c: r[c] for c in COLONNE_FATTI})
    return out





def _scrivi_byte(p: Path, dati: bytes) -> bool:
    ""
    try:
        if p.read_bytes() == dati:
            return False
    except OSError:
        pass
    p.parent.mkdir(parents=True, exist_ok=True)
    nuovo = p.with_name(p.name + ".nuovo")
    with open(nuovo, "wb") as fh:
        fh.write(dati)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(nuovo, p)
    return True


def leggi_segnalibro() -> dict:
    try:
        d = json.loads(TS.percorso(SEGNALIBRO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict) or not isinstance(d.get("conversazioni"), dict):
        d = {"schema": 1, "conversazioni": {}}
    return d


@contextlib.contextmanager
def lucchetto_dei_temi(apply: bool):
    ""

    if not apply:
        yield True
        return
    p = TS.percorso(TS.CARTELLA) / ST.LUCCHETTO
    p.parent.mkdir(parents=True, exist_ok=True)
    fh = open(p, "a+")  # noqa: SIM115
    try:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    finally:
        fh.close()


def scrivi_temi_sugli_episodi(
    per_episodio: dict[str, list[dict]], apply: bool, conta: Counter
) -> None:
    radice = TS.percorso(EPISODI)
    indice = indice_episodi(radice)
    for eid in sorted(per_episodio):
        temi = per_episodio[eid]
        copie = copie_episodio(eid, radice, indice)
        if not copie:
            conta["episodi_assenti"] += 1
            continue
        path = copie[0]
        try:
            ep = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            conta["episodi_illeggibili"] += 1
            continue
        if not isinstance(ep, dict):
            conta["episodi_illeggibili"] += 1
            continue
        if normalizza_temi_episodio(ep.get("temi")) == temi and (bool(temi) == ("temi" in ep)):
            conta["episodi_uguali"] += 1
            continue
        if temi:
            ep["temi"] = temi
        else:
            ep.pop("temi", None)
        conta["episodi_con_temi_scritti" if temi else "episodi_temi_tolti"] += 1
        if apply:
            from sbk_config import safe_write_json

            safe_write_json(path, ep, indent=1, ensure_ascii=False)





def giro(apply: bool) -> tuple[int, Counter]:
    conta: Counter = Counter()
    files = list(TS.tutti_i_file())
    conta["conversazioni"] = len(files)
    if not files:
        log(f"{STADIO}: nessun file dei temi in {TS.CARTELLA}: niente da legare")
        return 0, conta
    ix = Indice.leggi()
    if not ix.letto:
        avviso(
            f"{STADIO}: {ix.perche}: the names on the voices stay as they are, the episodes come from the topic files"
        )
        conta["indice_non_letto"] = 1
    fuori = ST.catture_fuori_dalla_zona()


    scritti_nomi = 0
    with lucchetto_dei_temi(apply) as preso:
        if not preso:
            avviso(
                f"{STADIO}: the topics stage holds its lock: the names on the voices at the next run"
            )
            conta["nomi_rimandati"] = 1
        nuovi_files = []
        for f in files:
            if not (ix.letto and preso):
                nuovi_files.append(f)
                continue
            nuovo, c = metti_i_nomi(f, ix)
            conta.update(c)
            if TS.testo_json(nuovo) != TS.testo_json(f):
                conta["file_dei_temi_coi_nomi_cambiati"] += 1
                if apply:
                    _p, cambiato = TS.scrivi_file(nuovo)
                    scritti_nomi += int(cambiato)
            nuovi_files.append(nuovo)
        files = nuovi_files
        if apply and scritti_nomi:

            TS.appiattisci()


    per_episodio: dict[str, list[dict]] = {}
    for f in files:
        temi = temi_per_episodio(f)
        conta["temi_che_escono"] += len(temi)
        conta["temi_che_restano_nel_file"] += sum(
            1 for t in f.get("temi") or [] if not t.get("superato_da")
        ) - len(temi)
        for eid in episodi_della_conversazione(f, ix):

            per_episodio[eid] = normalizza_temi_episodio([*per_episodio.get(eid, []), *temi])
    conta["episodi_della_conversazione"] = len(per_episodio)
    scrivi_temi_sugli_episodi(per_episodio, apply, conta)


    episodi_di: dict[str, list[str]] = {
        f["conversazione"]: episodi_della_conversazione(f, ix) for f in files
    }
    fatti_per_ep = leggi_i_fatti({e for v in episodi_di.values() for e in v})
    seg = leggi_segnalibro()
    firme_prima = seg["conversazioni"]
    prima = righe_di_prima()
    firme: dict[str, str] = {}
    righe: list[dict] = []
    for f in files:
        cid = f["conversazione"]
        fatti = [x for e in episodi_di[cid] for x in fatti_per_ep.get(e, [])]
        firma = firma_dei_fatti(f, fatti, fuori)
        firme[cid] = firma
        if firme_prima.get(cid) == firma and (cid in prima or not fatti):
            r = prima.get(cid, [])
            conta["conversazioni_uguali"] += 1
        else:
            r = righe_della_conversazione(f, fatti, ix, fuori, conta)
        righe.extend(r)
    for r in righe:
        conta[f"fatti_{r['esito']}"] += 1
    conta["fatti"] = len(righe)
    dati = byte_della_tabella(righe)
    if apply:
        if _scrivi_byte(TS.percorso(TABELLA_FATTI), dati):
            conta["tabella_fatti_scritta"] = 1
        nuovo_seg = {"schema": 1, "conversazioni": dict(sorted(firme.items()))}
        _scrivi_byte(
            TS.percorso(SEGNALIBRO),
            (json.dumps(nuovo_seg, ensure_ascii=False, indent=1) + "\n").encode("utf-8"),
        )
    return 0, conta


def riga_finale(conta: Counter, apply: bool) -> str:
    fatti = conta.get("fatti", 0)
    legati = conta.get("fatti_tema", 0)
    return (
        f"{STADIO}{'' if apply else ' (a secco, niente scritto)'}: {conta.get('conversazioni', 0)} conversazioni coi "
        f"temi; {conta.get('voci_con_nome', 0)} voci col nome su "
        f"{conta.get('voci_con_nome', 0) + conta.get('voci_senza_nome', 0)}; "
        f"{conta.get('episodi_con_temi_scritti', 0)} episodi coi temi nuovi, {conta.get('episodi_uguali', 0)} uguali, "
        f"{conta.get('episodi_assenti', 0)} assenti; {legati} fatti legati a un tema su {fatti} "
        f"({conta.get('fatti_non_trovato', 0)} non trovati, {conta.get('fatti_fuori_dai_temi', 0)} fuori dai temi, "
        f"{conta.get('fatti_tema_escluso', 0)} in un tema che non esce, {conta.get('fatti_senza_testo', 0)} senza testo)"
    )


def main(argv: list[str] | None = None) -> int:


    import sys as _sys_aiuto
    from pathlib import Path as _Path_aiuto

    _sys_aiuto.path.append(str(_Path_aiuto(__file__).resolve().parents[1] / "secondbrain"))
    from sb_lingua import F

    ap = argparse.ArgumentParser(
        description=F(
            __doc__.split("\n", 1)[0],
            "L2 topics on episodes and facts: links the meeting topics to the rest of the knowledge layer, without models.",
        )
    )
    ap.add_argument("--apply", action="store_true", help="writes; without it, it only counts")
    ap.add_argument("--dry-run", action="store_true", help="dry run (the same as without --apply)")
    ap.add_argument("--json", action="store_true", help="the counts also in one JSON line")
    a = ap.parse_args(argv)
    apply = a.apply and not a.dry_run
    rc, conta = giro(apply)
    log(riga_finale(conta, apply))
    if a.json:
        log(json.dumps(dict(sorted(conta.items())), ensure_ascii=False))
    return rc


if __name__ == "__main__":
    sys.exit(main())
