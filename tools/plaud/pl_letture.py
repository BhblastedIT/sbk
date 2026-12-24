""
































from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO, REPO / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import dati_propri  # noqa: E402
import titolare as _titolare  # noqa: E402



_ETICHETTA_LO = "ownerLO"

from tools.plaud import pl_conferme  # noqa: E402
from tools.plaud.regole.nomi import norm  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402


_NOME_PROPRIETARIO = dati_propri.carica("sb_plaud", "NOME_OWNER", "") or F(
    "il proprietario", "the owner"
)

OWNER = dati_propri.carica("sb_plaud", "OWNER", "") or F("il proprietario", "the owner")
CERTEZZE = ("sicuro", "probabile", "incerto")
TIPI = ("owner", "persona", "misto", "fondo", "ignoto")
MODELLO_ISTRUZIONI = Path(__file__).resolve().parent / "istruzioni-lettori.md"
FILE_PERSONE = "00-PERSONE-GIA-RICONOSCIUTE.md"
FILE_ISTRUZIONI = "02-ISTRUZIONI-LETTORI.md"
NOTE_A_MANO = "persone-a-mano.md"
EXIT_BUSY = 75


class Fermo(Exception):
    ""





def dati() -> Path:
    return Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))


def quadro() -> Path:
    return dati() / "plaud" / "quadro"


def leggi_json(p: Path, vuoto=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return vuoto


def scrivi(p: Path, testo: str) -> bool:
    ""
    if p.exists() and p.read_text(encoding="utf-8") == testo:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    tmp.write_text(testo, encoding="utf-8")
    os.replace(tmp, p)
    return True


def scrivi_json(p: Path, x) -> bool:
    return scrivi(p, json.dumps(x, ensure_ascii=False, indent=1))


def copia_datata(p: Path, cartella: Path) -> Path:
    ""
    cartella.mkdir(parents=True, exist_ok=True)
    base = f"{p.stem}.{dt.datetime.now().strftime('%Y-%m-%dT%H%M%S')}"
    c, k = cartella / f"{base}{p.suffix}", 1
    while c.exists():
        k += 1
        c = cartella / f"{base}-{k}{p.suffix}"
    shutil.copy2(p, c)
    return c





class Occupato(Exception):
    ""


def _avvio(pid: int) -> str:
    ""
    r = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True)
    return r.stdout.strip()


def _vivo(chi: dict) -> bool:
    pid = chi.get("pid")
    if not isinstance(pid, int) or pid == os.getpid():
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return not chi.get("avvio") or _avvio(pid) == chi["avvio"]


@contextlib.contextmanager
def blocco(chi: str):
    ""

    p = quadro() / ".giro.lock"
    if not p.parent.is_dir():
        raise Fermo(f"the quadro folder is not there: {p.parent}")
    while True:
        fd = os.open(p, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            altro = os.pread(fd, 4096, 0).decode(errors="replace").strip()
            os.close(fd)
            raise Occupato(f"un altro giro è al lavoro: {altro or p}") from None
        try:
            uguale = os.fstat(fd).st_ino == os.stat(p).st_ino
        except FileNotFoundError:
            uguale = False
        if uguale:
            break
        os.close(fd)
    try:
        testo = os.pread(fd, 4096, 0).decode(errors="replace").strip()
        try:
            prima = json.loads(testo) if testo else {}
        except json.JSONDecodeError:
            prima = {}
        if not isinstance(prima, dict):
            prima = {"pid": prima}
        if _vivo(prima):
            raise Occupato(f"un altro giro è al lavoro: {testo}")
        if prima.get("pid"):
            print(f"the lock belonged to a process that no longer exists ({testo}), I am taking it")
        os.ftruncate(fd, 0)
        riga = {"pid": os.getpid(), "avvio": _avvio(os.getpid()), "chi": chi,
                "quando": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
        os.pwrite(fd, json.dumps(riga, ensure_ascii=False).encode(), 0)
        try:
            yield fd
        finally:
            p.unlink(missing_ok=True)
    finally:
        os.close(fd)





def ids_del_lotto(lotto: Path) -> list[str]:
    p = lotto / "ids.txt"
    if not p.exists():
        raise Fermo(f"{p} is missing: the batch ids, one per line")
    ids = p.read_text(encoding="utf-8").split()
    doppi = [i for i, n in Counter(ids).items() if n > 1]
    if doppi:
        raise Fermo(f"id doppi in {p}: {doppi}")
    return ids


def trascrizioni() -> dict[str, Path]:
    ""
    out: dict[str, Path] = {}
    for t in sorted((dati() / "plaud" / "raw").glob("*.txt")):
        with t.open(errors="ignore") as fh:
            m = re.search(r"# ID:\s*(\S+)", fh.read(400))
        if m:
            out[m.group(1)] = t
    return out


def etichette_nel_testo(txt: Path) -> list[tuple[str, list[str]]]:
    ""

    segs = leggi_json(txt.with_name(txt.name[: -len(".txt")] + ".json"), [])
    if not isinstance(segs, list):
        return []
    m: dict[str, dict[str, None]] = {}
    for s in segs:
        et = s.get("speaker") or ""
        m.setdefault(et, {})[s.get("original_speaker") or et] = None
    return [(et, list(sl)) for et, sl in m.items() if et and list(sl) != [et]]


def _ora(x):
    try:
        d = dt.datetime.fromisoformat(x)
    except (TypeError, ValueError):
        return None
    return d.replace(tzinfo=None) if d.tzinfo is None else d.astimezone().replace(tzinfo=None)


def eventi_calendario() -> list[tuple]:
    fs = sorted((dati() / "calendars").glob("*/events.parquet"))
    if not fs:
        return []
    import duckdb
    from sbk_resources import configure_duckdb

    con = duckdb.connect()
    configure_duckdb(con)
    sql = " union all ".join(
        "select summary, start_datetime::varchar s, end_datetime::varchar e, location, conference_url, "
        f"attendees::varchar a, description from read_parquet('{str(f).replace(chr(39), chr(39) * 2)}', union_by_name=true)"
        for f in fs
    )
    righe = con.execute(f"select distinct * from ({sql})").fetchall()
    con.close()
    out = []
    for x in righe:
        a, b = _ora(x[1]), _ora(x[2])
        if a and b:
            out.append((a, b, x))
    return out


def chi_parla(segs: list[dict], ms: float) -> tuple[str, str, str]:
    ""

    pezzi = sorted((x for x in segs if isinstance(x, dict)), key=lambda x: x.get("start_time") or 0)
    if not pezzi:
        return "", "", ""
    i = next(
        (
            k
            for k, x in enumerate(pezzi)
            if (x.get("start_time") or 0) <= ms <= (x.get("end_time") or 0)
        ),
        None,
    )
    if i is None:
        i = next(
            (k for k, x in enumerate(pezzi) if 0 <= (x.get("start_time") or 0) - ms <= 15000), None
        )
    if i is None:
        i = max((k for k, x in enumerate(pezzi) if (x.get("start_time") or 0) <= ms), default=0)
    slot = lambda x: x.get("original_speaker") or x.get("speaker") or ""  # noqa: E731
    ora = slot(pezzi[i])
    prima = next((slot(x) for x in reversed(pezzi[:i]) if slot(x) and slot(x) != ora), "")
    return ora, prima, (pezzi[i].get("content") or "").strip()[:160]


def note_owner_nel_pacchetto(file_id: str, txt: Path | None) -> list[str]:
    ""

    from tools.plaud.pl_note_owner import note_di

    note = note_di(file_id)
    if not note:
        return []
    segs = leggi_json(txt.with_name(txt.name[: -len(".txt")] + ".json"), []) if txt else []
    righe = ["", "## The owner's notes on this recording (written by them in the Plaud app: they are the strongest evidence, they count as one of "
             "their answers)"]
    for x in note:
        ora, prima, frase = chi_parla(segs if isinstance(segs, list) else [], x["ms"])
        dove = (
            f" · in quel punto parla {ora}"
            + (f", before them {prima}" if prima else "")
            + (f" («{frase}»)" if frase else "")
        )
        if x["tipo"] == "nota":
            righe.append(f"- {x['minuto']}{dove} · {_titolare.T.it.Nome} scrive «{x['testo']}»")
        else:
            righe.append(
                f"- {x['minuto']}{dove} · the owner marked the spot without writing (Plaud says “{x['plaud_dice']}”)"
            )
    return righe


def testo_pacchetto(n: int, r: dict, txt: Path | None, eventi: list[tuple]) -> str:
    t0 = dt.datetime.fromisoformat(r["inizio"])
    t1 = t0 + dt.timedelta(minutes=r.get("durata_min") or 0)
    margine = dt.timedelta(minutes=30)
    sov = {
        f"- {x[1][:16]} → {x[2][11:16]} «{x[0]}» luogo «{x[3] or ''}» videochiamata={bool(x[4])} invitati={x[5] or '[]'} "
        f"descrizione=«{(x[6] or '').strip()[:300]}»"
        for a, b, x in eventi
        if a <= t1 + margine and b >= t0 - margine
    }
    righe = [
        f"# Registrazione {n:02d} · {r['id']}",
        f"Titolo dato da Plaud: {r['titolo']}",
        f"Inizio: {r['inizio']} · durata {r.get('durata_min') or 0:.1f} min",
        f"Trascrizione: {txt or 'MANCA'}",
        "",
        "## Voices (as Plaud separated them)",
    ]
    righe += [
        f"- {v['voce']}: {v['minuti']:.1f} min, etichetta attuale «{v['etichetta']}»"
        for v in r["voci"]
    ]
    tabella = etichette_nel_testo(txt) if txt else []
    if tabella:
        righe += [
            "",
            "## Nella trascrizione queste voci hanno l'etichetta al posto dello slot",
            "In “slot” always write the slot on the right, never the label.",
        ]
        for et, sl in tabella:
            dop = (
                " (several voices with the same label: they can't be told apart in the text, the original_speaker field of the "
                f"file {txt.name[: -len('.txt')]}.json separates them)"
                if len(sl) > 1
                else ""
            )
            righe.append(f"- [{et}] → {', '.join(sl)}{dop}")
    righe += note_owner_nel_pacchetto(r["id"], txt)
    righe += ["", "## Calendar events that overlap (±30 min)"]
    righe += sorted(sov) or ["- nessuno"]
    return "\n".join(righe) + "\n"


def pacchetti(lotto: Path) -> dict:
    ids = ids_del_lotto(lotto)
    q = {
        r["id"]: r
        for r in (leggi_json(quadro() / "quadro.json", {}) or {}).get("registrazioni", [])
    }
    fuori = [i for i in ids if i not in q]
    if fuori:
        raise Fermo(f"id che il quadro non ha: {fuori}")
    nomi = {f"{n:02d}-{i[:8]}.md" for n, i in enumerate(ids, 1)}
    vecchi = {p.name for p in (lotto / "pacchetti").glob("*.md")} - nomi
    if vecchi:
        raise Fermo(f"in pacchetti/ ci sono file di altri id: {sorted(vecchi)}")
    raw, ev = trascrizioni(), eventi_calendario()
    scritti, senza, con_tabella = 0, [], 0
    for n, i in enumerate(ids, 1):
        testo = testo_pacchetto(n, q[i], raw.get(i), ev)
        scritti += scrivi(lotto / "pacchetti" / f"{n:02d}-{i[:8]}.md", testo)
        con_tabella += "## Nella trascrizione queste voci" in testo
        if i not in raw:
            senza.append(i)
    return {"pacchetti": len(ids), "scritti_ora": scritti, "senza_trascrizione": senza, "con_etichette_nel_testo": con_tabella,
            "minuti": round(sum(q[i].get("durata_min") or 0 for i in ids))}


def leggi_pacchetto(p: Path) -> dict:
    ""
    s = p.read_text(encoding="utf-8")
    m = re.search(r"· (\w{32})\b", s)
    if not m:
        raise Fermo(f"package without id: {p}")
    sez: dict[str, list[str]] = defaultdict(list)
    tit = ""
    for riga in s.splitlines():
        if riga.startswith("## "):
            tit = riga[3:]
        elif tit:
            sez[tit].append(riga)
    voci, tab = {}, {}
    for riga in sez.get("Voci (come le ha separate Plaud)", []):
        v = re.match(r"- (.+?): ([\d.]+) min(?:, etichetta attuale «(.*)»)?$", riga)
        if v:
            voci[v.group(1)] = v.group(3) or ""
    for t, righe in sez.items():
        if t.startswith("Nella trascrizione queste voci"):
            for riga in righe:
                v = re.match(r"- \[(.+)\] → (.+?)(?: \(più voci.*)?$", riga)
                if v:
                    tab[v.group(1)] = v.group(2).split(", ")
    dur = re.search(r"durata ([\d.]+) min", s)
    return {
        "id": m.group(1),
        "voci": voci,
        "tabella": tab,
        "minuti": float(dur.group(1)) if dur else 0.0,
    }





def dividi(minuti: dict[str, float], quanti: int) -> list[list[str]]:
    ""

    quanti = max(1, min(quanti, len(minuti)))
    base, resto = divmod(len(minuti), quanti)
    posti = [base + (k < resto) for k in range(quanti)]
    g: list[list[str]] = [[] for _ in range(quanti)]
    for p in sorted(minuti, key=lambda x: (-minuti[x], x)):
        k = min((k for k in range(quanti) if len(g[k]) < posti[k]),
                key=lambda k: (sum(minuti[x] for x in g[k]), k))
        g[k].append(p)
    tot = [sum(minuti[x] for x in y) for y in g]
    for _ in range(2000):
        meglio = None
        for a in range(quanti):
            for b in range(a + 1, quanti):
                for x in g[a]:
                    for y in g[b]:
                        d = minuti[y] - minuti[x]
                        na, nb = tot[a] + d, tot[b] - d
                        guad = tot[a] ** 2 + tot[b] ** 2 - na**2 - nb**2
                        if guad > 1e-6 and (meglio is None or guad > meglio[0]):
                            meglio = (guad, a, b, x, y, na, nb)
        if meglio is None:
            break
        _, a, b, x, y, tot[a], tot[b] = meglio
        g[a][g[a].index(x)], g[b][g[b].index(y)] = y, x
    return [sorted(y) for y in g]


def lettori(lotto: Path, quanti: int = 10) -> dict:
    minuti = {
        p.stem: leggi_pacchetto(p)["minuti"] for p in sorted((lotto / "pacchetti").glob("*.md"))
    }
    if not minuti:
        raise Fermo(f"no package in {lotto / 'pacchetti'}")
    num = re.search(r"(\d+)$", lotto.name)
    n = int(num.group(1)) if num else lotto.name
    out = {}
    for k, gruppo in enumerate(dividi(minuti, quanti)):
        lettera = chr(65 + k) if k < 26 else f"Z{k - 25}"
        out[f"L{n}{lettera}"] = {
            "lotto": n,
            "pacchetti": gruppo,
            "minuti": round(sum(minuti[p] for p in gruppo)),
        }
    scrivi_json(lotto / "lettori.json", out)
    return out





def persone_riconosciute() -> list[dict]:
    ""

    righe = pl_conferme.leggi()
    di = {r["id"]: r for r in righe}
    per: dict[str, dict] = {}
    for (fid, _slot), v in pl_conferme.stato(righe)["voci"].items():
        nome = v["nome"]
        if not nome or v["sospesa"] or norm(nome) == OWNER:
            continue
        x = per.setdefault(
            norm(nome), {"nome": nome, "file": set(), "quando": set(), "parole": {}, "note": {}}
        )
        x["file"].add(fid)
        x["quando"].add(str(v["quando"] or "")[:10])
        for rid in v["righe"]:
            r = di[rid]
            if norm(r.get("nome")) != norm(nome):
                continue
            for frase in re.findall(r"«([^»]+)»", r.get("fonte") or ""):
                if len(frase.split()) > 1:
                    x["parole"][frase] = None
        nota = (v["nota"] or "").strip()
        if nota and not nota.lower().startswith(("voce mista", "voce fusa")):
            x["note"][nota] = None
    return [per[k] for k in sorted(per, key=lambda k: (-len(per[k]["file"]), k))]


def cerchia_dai_fatti(minimo: int = 2, temi_per_persona: int = 3) -> list[dict]:
    ""


    let = leggi_json(quadro() / "letture-cieche.json", {}) or {}
    conta: dict[str, dict] = {}
    for x in let.values():
        for v in (x.get("voci") or {}).values() if isinstance(x, dict) else []:
            n = v.get("nome")
            if not n or v.get("certezza") != "sicuro" or v.get("tipo") == "owner" or norm(n) == OWNER:
                continue
            conta.setdefault(norm(n), {"nome": n, "volte": 0, "temi": []})["volte"] += 1
    temi = (leggi_json(quadro() / "temi.json", {}) or {}).get("temi") or []
    for t in sorted(temi, key=lambda t: t.get("data") or "", reverse=True):
        for n in t.get("persone") or []:
            x = conta.get(norm(re.sub(r"\s*\(.*?\)", "", n or "")))
            if x and len(x["temi"]) < temi_per_persona and t.get("tema"):
                tema = " ".join(t["tema"].split())
                x["temi"].append(
                    f"{t.get('data', '')[:7]} {tema[:150]}{'…' if len(tema) > 150 else ''}"
                )
    tenuti = [x for x in conta.values() if x["volte"] >= minimo]
    return sorted(tenuti, key=lambda x: (-x["volte"], norm(x["nome"])))


def nomi_interi_kb() -> set[str]:
    d = leggi_json(dati() / "plaud" / "pl-name-index.json", {}) or {}
    return {norm(k) for k in d.get("full") or {}}


def trova_note(lotto: Path, note: Path | None) -> Path | None:
    if note:
        if not note.exists():
            raise Fermo(f"the notes file is not there: {note}")
        return note
    for p in (lotto / NOTE_A_MANO, lotto.parent / NOTE_A_MANO, quadro() / NOTE_A_MANO):
        if p.exists():
            return p
    return None


def persone(lotto: Path, note: Path | None = None) -> dict:
    pr, kb = persone_riconosciute(), nomi_interi_kb()
    mano = trova_note(lotto, note)

    def giorno(x):
        return f"{x[8:10]}/{x[5:7]}" if len(x) == 10 else x

    righe = [
        "# People the owner has already recognised in the recordings",
        "",
        "Generated by `tools/plaud/pl_letture.py persone` from the owner's answers. It helps recognise",
        "who comes back. A name is given to a voice ONLY with evidence in the transcript (topic, sentence, name said, calendar).",
        "Never on topic similarity alone. It is not a closed list.",
        "The speaker numbers in the owner's words are from other recordings.",
        "",
    ]
    for x in pr:
        date = sorted(d for d in x["quando"] if d)
        quando = (
            ""
            if not date
            else (giorno(date[0]) if len(date) == 1 else f"{giorno(date[0])}-{giorno(date[-1])}")
        )
        n = len(x["file"])
        riga = f"- {x['nome']}, in {n} {'recording' if n == 1 else 'recordings'} (answers of {quando})"
        if x["note"]:
            riga += f". Nota, {'; '.join(x['note'])}"
        if x["parole"]:
            riga += F(
                f". Parole {_titolare.T.it.di} ", f". Words of {_titolare.T.en.nome} "
            ) + "; ".join(f"«{f[:160]}»" for f in list(x["parole"])[:3])
        righe.append(riga + ".")
    if not pr:
        righe.append("- (no answer from the owner with a name)")
    cerchia = [
        x for x in cerchia_dai_fatti() if norm(x["nome"]) not in {norm(p["nome"]) for p in pr}
    ]
    if cerchia:
        righe += [
            "",
            "## The circle from the facts (recognised with certainty by other readers, not yet by the owner)",
            "",
            "It helps resolve a first name. If in the text someone is called only “Nomeuno” and among what is said there is one",
            "single person below with that name and those topics, it is them: write first and last name with certainty “probabile”, “sicuro” if",
            "the text names something that is only theirs (a project, a company, a place). The calendar alone is not enough.",
            "",
        ]
        for x in cerchia:
            riga = f"- {x['nome'].title()}, riconosciuto in {x['volte']} registrazioni"
            if x["temi"]:
                riga += ". Topics: " + " | ".join(x["temi"])
            righe.append(riga)
    if mano:
        righe += [
            "",
            f"## Note a mano (da {mano}, com'erano)",
            "",
            mano.read_text(encoding="utf-8").strip(),
        ]
    scrivi(lotto / FILE_PERSONE, "\n".join(righe) + "\n")
    return {"persone": len(pr), "note_a_mano": str(mano) if mano else None,
            "da_inserire_nel_kb": [x["nome"] for x in pr if norm(x["nome"]) not in kb]}


def istruzioni(lotto: Path) -> Path:
    s = MODELLO_ISTRUZIONI.read_text(encoding="utf-8")
    for k, v in {"{{LOTTO}}": lotto.name, "{{CARTELLA}}": str(lotto.resolve()), "{{DATI}}": str(dati()),
                 "{{PERSONE}}": FILE_PERSONE, "{{PROPRIETARIO}}": _NOME_PROPRIETARIO}.items():
        s = s.replace(k, v)
    resto = re.findall(r"\{\{\w+\}\}", s)
    if resto:
        raise Fermo(f"placeholders not filled in the instructions: {resto}")
    scrivi(lotto / FILE_ISTRUZIONI, s)
    return lotto / FILE_ISTRUZIONI





def correzioni(lotto: Path) -> dict:
    p = lotto / "correzioni.json"
    try:
        d = leggi_json(p, {}) or {}
    except json.JSONDecodeError as e:
        raise Fermo(f"{p} does not open: {e}") from None
    if not isinstance(d, dict) or set(d) - {"riparazioni", "voci", "escluse"}:
        raise Fermo(f"{p}: only the keys «riparazioni», «voci» and «escluse»")
    for e in d.get("escluse") or []:
        if not (e.get("lettura") and (e.get("perche") or "").strip()):
            raise Fermo(f"{p}: excluded without a reading or without the reason {e}")
    for r in d.get("riparazioni") or []:
        if not (r.get("lettura") and r.get("da") and r.get("a")):
            raise Fermo(f"{p}: riparazione incompleta {r}")
    for v in d.get("voci") or []:
        if len(v.get("id") or "") < 8 or not v.get("slot") or v.get("tipo") not in TIPI:
            raise Fermo(f"{p}: correzione incompleta {v}")
        if v.get("certezza", "incerto") not in CERTEZZE:
            raise Fermo(f"{p}: invalid certezza {v}")
        if v["tipo"] in ("owner", "persona") and not v.get("nome") and v["tipo"] != "owner":
            raise Fermo(f"{p}: «persona» without a name {v}")
    return d


def _con_riparazioni(stem: str, d: dict, rip: list[dict]) -> tuple[dict, list[dict]]:
    ""
    usate, voci = [], []
    for v in d.get("voci") or []:
        for r in rip:
            if r["lettura"] == stem and r["da"] == v.get("slot"):
                v = {**v, "slot": r["a"]}
                usate.append(r)
                break
        voci.append(v)
    return {**d, "voci": voci}, usate


def _proposte_riparazione(stem: str, pac: dict, mancanti: set[str], in_piu: set[str]) -> list[dict]:
    ""


    def chiave(x: str) -> str:
        return norm(x.strip().strip("[]"))

    prop = []
    for e in sorted(in_piu):
        cand = {s for s in mancanti if pac["voci"].get(s) and chiave(pac["voci"][s]) == chiave(e)}
        perche = "in the quadro that voice carries that label"
        if not cand:
            for et, sl in pac["tabella"].items():
                if chiave(et) == chiave(e):
                    cand |= set(sl) & mancanti
            perche = "in the transcription that voice is written with that label"
        if len(cand) == 1:
            prop.append({"lettura": stem, "da": e, "a": cand.pop(), "perche": perche})
    c = Counter(p["a"] for p in prop)
    return [p for p in prop if c[p["a"]] == 1]



FORMA_LETTURA = "not an object with «voci», a list of voices with the slot"


def forma_della_lettura(d) -> str:
    ""

    voci = d.get("voci") or [] if isinstance(d, dict) else None
    if not isinstance(voci, list) or not all(
        isinstance(v, dict) and isinstance(v.get("slot"), str) for v in voci
    ):
        return FORMA_LETTURA
    return ""


def controlla_lettura(d, pac: dict) -> list[str]:
    ""



    if forma := forma_della_lettura(d):
        return [f"json {forma}"]
    voci = d.get("voci") or []
    err: list[str] = []
    if d.get("id") != pac["id"]:
        err.append("id")
    doppi = sorted(str(s) for s, n in Counter(v.get("slot") for v in voci).items() if n > 1)
    if doppi:
        err.append(f"slot doppi {doppi}")
    vs, slots = {v.get("slot"): v for v in voci}, set(pac["voci"])
    if set(vs) != slots:
        err.append(f"slot {sorted(str(x) for x in slots ^ set(vs))}")
    for k, v in vs.items():
        if (
            not isinstance(v.get("chi"), str)
            or not v["chi"].strip()
            or v.get("certezza") not in CERTEZZE
            or not isinstance(v.get("fondo"), bool)
            or not isinstance(v.get("mista"), bool)
            or not v.get("prove")
        ):
            err.append(f"campi {k}")
    return err


def verifica(lotto: Path) -> dict:
    ""

    c = correzioni(lotto)
    rip = c.get("riparazioni") or []


    escluse = {
        e["lettura"]: e.get("perche") or "no written reason" for e in c.get("escluse") or []
    }
    ok, male, mancano, prop, riparate = [], [], [], [], []
    stems = set()
    for p in sorted((lotto / "pacchetti").glob("*.md")):
        pac, stem = leggi_pacchetto(p), p.stem
        stems.add(stem)
        if stem in escluse:
            continue
        f = lotto / "letture" / f"{stem}.json"
        if not f.exists():
            mancano.append(stem)
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            male.append((stem, [f"json {e}"]))
            continue
        if forma := forma_della_lettura(d):
            male.append((stem, [f"json {forma}"]))
            continue
        d, usate = _con_riparazioni(stem, d, rip)
        riparate += usate

        err = controlla_lettura(d, pac)
        vs, slots = {v.get("slot"): v for v in d.get("voci") or []}, set(pac["voci"])
        if set(vs) != slots:
            prop += _proposte_riparazione(
                stem, pac, slots - set(vs), {str(x) for x in set(vs) - slots}
            )
        if err:
            male.append((stem, err))
        else:
            ok.append(stem)
    if not stems:
        raise Fermo(f"no package in {lotto / 'pacchetti'}")
    if (lotto / "ids.txt").exists():
        attesi = [f"{n:02d}-{i[:8]}" for n, i in enumerate(ids_del_lotto(lotto), 1)]
        mancano += [s for s in attesi if s not in stems]
    estranee = sorted(
        f.stem
        for f in (lotto / "letture").glob("*.json")
        if f.stem not in stems or f.stem in escluse
    )
    return {"ok": ok, "male": male, "mancano": mancano, "estranee": estranee, "riparazioni_proposte": prop,
            "riparazioni_accettate": riparate, "escluse": escluse, "verde": not (male or mancano or estranee)}


def racconta_verifica(v: dict) -> None:
    print("ok", len(v["ok"]), "male", v["male"], "mancano", v["mancano"])
    for s, perche in (v.get("escluse") or {}).items():
        print(f"esclusa di proposito {s}: {perche}")
    if v["estranee"]:
        print("readings without a package", v["estranee"])
    for r in v["riparazioni_accettate"]:
        print(
            f"riparata {r['lettura']}: slot «{r['da']}» → «{r['a']}» ({r.get('perche') or 'correzioni.json'})"
        )
    for r in v["riparazioni_proposte"]:
        print(f"RIPARAZIONE PROPOSTA {r['lettura']}: «{r['da']} → {r['a']}», {r['perche']}. Non applicata, si accetta con "
              "«verifica --accetta»")


def accetta_riparazioni(lotto: Path, prop: list[dict]) -> None:
    c = correzioni(lotto)
    oggi = dt.date.today().isoformat()
    c.setdefault("riparazioni", [])
    c["riparazioni"] += [{**r, "quando": oggi} for r in prop]
    scrivi_json(lotto / "correzioni.json", c)





def pool_nomi() -> list[str]:
    ""
    return sorted((n for n in nomi_interi_kb() if 2 <= len(n.split()) <= 4), key=len, reverse=True)


def nome_in(chi: str, pool: list[str]) -> str | None:
    c = norm(chi.split("(")[0].split(",")[0].split("|")[0])
    for n in pool:
        if c == n or c.startswith(n + " "):
            return n
    return None


def normalizza_voce(v: dict, n: str | None) -> tuple:
    ""
    c = v["certezza"]
    if v["fondo"]:
        return "fondo", None, None, "incerto"
    if v["mista"]:
        forte = n and c != "incerto"
        return "misto", None, (n if c != "incerto" else None), ("probabile" if forte else "incerto")
    if n == OWNER:
        return "owner", OWNER, None, c
    if n and c != "incerto":
        return "persona", n, None, c
    return "ignoto", None, None, "incerto"


def _senza_nota(voci: dict) -> dict:
    return {s: {k: x for k, x in v.items() if k != "nota_m3"} for s, v in voci.items()}


def normalizzate(lotto: Path) -> tuple[dict, list[tuple]]:
    ""
    c = correzioni(lotto)
    rip, a_mano = c.get("riparazioni") or [], c.get("voci") or []
    usate: set[int] = set()
    rip_usate: list[dict] = []
    pool = pool_nomi()
    if not pool:
        raise Fermo(f"there are no KB names in {dati() / 'plaud' / 'pl-name-index.json'}")
    prima = leggi_json(lotto / "letture-normalizzate.json", {}) or {}
    oggi = dt.date.today().isoformat()
    out, righe = {}, []
    for f in sorted((lotto / "letture").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        d, usata = _con_riparazioni(f.stem, d, rip)
        rip_usate += usata
        slot_riparati = {r["a"]: r["da"] for r in usata}
        voci = {}
        for v in d["voci"]:
            slot = v["slot"]
            t, nn, dom, cc = normalizza_voce(v, nome_in(v["chi"], pool))
            nota = f"normalizzata il {oggi} ({lotto.name})"
            for k, m in enumerate(a_mano):
                if d["id"].startswith(m["id"]) and m["slot"] == slot:
                    usate.add(k)
                    t = m["tipo"]
                    nn = OWNER if t == "owner" else (norm(m["nome"]) if m.get("nome") else None)
                    dom = norm(m["dominante"]) if m.get("dominante") else None
                    cc = m.get("certezza", "incerto")
                    nota += f"; corretta a mano, {m.get('perche') or 'senza motivo scritto'}"
            if slot in slot_riparati:
                nota += f"; slot repaired, the reader had written “{slot_riparati[slot]}”"
            if t == "owner" and cc == "incerto":
                nota += "; owner unsure, for the bench it is an unknown voice"
            voci[slot] = {"tipo": t, "nome": nn, "dominante": dom, "certezza": cc, "chi_lettore": v["chi"], "nota_m3": nota}
            righe.append((d["id"][:8], slot, t, nn or dom or "", v["certezza"], v["chi"][:70]))

        vecchia = (prima.get(d["id"]) or {}).get("voci") or {}
        senza_data = re.compile(r"^normalizzata il \S+")
        for s, v in voci.items():
            o = vecchia.get(s)
            if o and {**o, "nota_m3": ""} == {**v, "nota_m3": ""} and senza_data.sub("", o["nota_m3"]) == senza_data.sub("", v["nota_m3"]):
                v["nota_m3"] = o["nota_m3"]
        if d["id"] in out:
            raise Fermo(
                f"two readings with the same id {d['id']}: {f.name} and {out[d['id']]['sorgente']}"
            )
        out[d["id"]] = {"sorgente": str(f.resolve()), "voci": voci}
    perse = [m for k, m in enumerate(a_mano) if k not in usate]
    perse += [r for r in rip if r not in rip_usate]
    if perse:
        raise Fermo(f"correzioni.json: correzioni che non trovano la voce {perse}")
    return out, righe


def normalizza(lotto: Path) -> tuple[dict, list[tuple]]:
    out, righe = normalizzate(lotto)
    scrivi_json(lotto / "letture-normalizzate.json", out)
    return out, righe





def _differenze(fid: str, prima: dict, dopo: dict) -> list[str]:
    out = []
    a, b = prima.get("voci") or {}, dopo.get("voci") or {}

    def breve(x):
        return (
            "manca"
            if not x
            else f"{x['tipo']} {x.get('nome') or x.get('dominante') or ''} ({x['certezza']})".replace(
                "  ", " "
            )
        )

    for s in sorted(set(a) | set(b)):
        if _senza_nota({s: a.get(s) or {}}) != _senza_nota({s: b.get(s) or {}}):
            out.append(f"{fid[:8]} {s}: {breve(a.get(s))} → {breve(b.get(s))}")
    return out


def dove_e_cosa_della_lettura(sorgente: str | None) -> str:
    ""
    if not sorgente:
        return ""
    try:
        d = json.loads(Path(sorgente).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return str(d.get("dove_e_cosa") or "").strip() if isinstance(d, dict) else ""


def unisci(lotto: Path, sostituisci: bool = False, nome: str | None = None) -> dict:
    ""

    nome = nome or lotto.name
    v = verifica(lotto)
    if not v["verde"]:
        racconta_verifica(v)
        raise Fermo("a reading is not green: I'm not merging anything")
    out, _ = normalizzate(lotto)
    su_disco = leggi_json(lotto / "letture-normalizzate.json")
    if su_disco != out:
        raise Fermo("letture-normalizzate.json non corrisponde alle letture (manca, o sono cambiate le letture, le correzioni o "
                    "i nomi del KB): rilancia «normalizza» e riguarda")
    p = quadro() / "letture-cieche.json"
    tutte = leggi_json(p, {}) or {}
    q = leggi_json(quadro() / "quadro.json")
    nel_quadro = {r["id"] for r in (q or {}).get("registrazioni") or []}
    uguali, cambiano, nuove, fuori, diff = [], [], [], [], []
    for fid, r in out.items():
        if q is not None and fid not in nel_quadro:
            fuori.append(fid)
            continue
        c = tutte.get(fid)
        if c is None:
            nuove.append(fid)
        elif c.get("lotto") == nome and _senza_nota(c["voci"]) == _senza_nota(r["voci"]):
            uguali.append(fid)
        else:
            cambiano.append(fid)
            diff += _differenze(fid, c, r) or [
                f"{fid[:8]}: same voices, it was from «{c.get('lotto') or c.get('sorgente')}»"
            ]
    if cambiano and not sostituisci:
        for x in diff:
            print("already present,", x)
        raise Fermo(F(f"{len(cambiano)} registrazioni sono già in letture-cieche.json: non unisco niente. Se vanno sostituite, "
                    f"--sostituisci (prima leggi le differenze qui sopra, una correzione {_titolare.T.it.di} può stare lì)",
                    f"{len(cambiano)} recordings are already in letture-cieche.json: nothing merged. If they must be replaced, "
                    f"--sostituisci (read the differences above first, a correction by {_titolare.T.en.nome} may be there)"))
    esito = {"lotto": nome, "nuove": len(nuove), "sostituite": len(cambiano), "già_uguali": len(uguali), "fuori_dal_quadro": fuori,
             "differenze": diff, "copia": None, "totale": len(tutte)}
    if not nuove and not cambiano:
        return esito
    if p.exists():
        esito["copia"] = str(copia_datata(p, quadro() / "letture-cieche-storico"))
    oggi = dt.date.today().isoformat()
    for fid in nuove + cambiano:
        tutte[fid] = {**out[fid], "unito_il": oggi, "lotto": nome}


        frase = dove_e_cosa_della_lettura(out[fid].get("sorgente"))
        if frase:
            tutte[fid]["dove_e_cosa"] = frase
    scrivi_json(p, tutte)
    esito["totale"] = len(tutte)
    return esito





def confronta(lotto: Path) -> dict:
    ""
    let = leggi_json(lotto / "letture-normalizzate.json")
    if not let:
        raise Fermo("letture-normalizzate.json is missing: run «normalizza» first")
    pr = leggi_json(quadro() / "proposte.json", {}) or {}
    banco = leggi_json(quadro() / "banco-ultimo.json", {}) or {}
    r4p = quadro() / "segnali" / "r4.jsonl"
    r4 = {}
    if r4p.exists():
        for x in r4p.read_text(encoding="utf-8").splitlines():
            if x.strip():
                d = json.loads(x)
                r4[(d["file_id"], d["slot"])] = d["attributo"]
    mod = {(v["file_id"], v["slot"]): v for v in pr.get("voci") or []}
    righe = []
    for fid, r in let.items():
        for slot, lt in r["voci"].items():
            m = mod.get((fid, slot), {})
            p = m.get("proposta") or {}
            nome, lane, a = p.get("nome"), m.get("lane"), r4.get((fid, slot), {})
            t, vero = lt["tipo"], lt["nome"] or lt["dominante"]
            if t == "fondo":
                esito = (
                    "giusto, Rumore"
                    if nome == "Rumore"
                    else "giusto"
                    if not nome or m.get("tipo") == "fondo"
                    else "nome sul fondo"
                )
            elif nome in ("Rumore", "Cameriere"):
                esito = f"{nome} su {t}"
                if "camerier" in (lt.get("chi_lettore") or "").lower():
                    esito += " (cameriere per il lettore)"
            elif t in ("owner", "persona"):
                esito = "giusto" if nome == vero else ("astenuto" if not nome else "sbagliato")
            elif t == "misto":
                esito = (
                    "misto, dominante giusto"
                    if vero and nome == vero
                    else "misto, altro nome"
                    if nome
                    else "misto, astenuto"
                )
                if nome == OWNER and lane == "AUTO":
                    esito += F(
                        f" · {_titolare.T.it.Nome} in AUTO su mista!",
                        f" · {_titolare.T.en.Nome} in AUTO on a mixed voice!",
                    )
            else:
                esito = "ignoto" + (
                    F(
                        f", modello mette {_titolare.T.it.nome}",
                        f", the model puts {_titolare.T.en.nome}",
                    )
                    if nome == OWNER
                    else ""
                )
            righe.append({
                "fid": fid[:8], "slot": slot, "lettura": t + (":" + vero if vero else ""), "modello": nome, "lane": lane,
                "fiducia": p.get("fiducia"), "tipo_mod": m.get("tipo"), "esito": esito,
                "owner_dove_non_e": nome == OWNER and t != "owner" and not (t == "misto" and vero == OWNER),
                "fondo_r4": a.get("fondo"), "owner_logodds": a.get("owner_logodds"), "stessa": a.get("stessa_persona"),
                "mista_r4": a.get("voce_mista"), "da_libreria": m.get("da_libreria"), "libreria": a.get("libreria"),
                "senza_proposta": not m, "spinte": [s["prova"][:90] for s in p.get("spinte", [])[:2]],
            })
    testata = {
        "lotto": lotto.name,
        "pesi_versione": pr.get("pesi_versione"),
        "proposte_generato": pr.get("generato"),
        "banco_quando": (banco.get("config") or {}).get("quando"),
        "voci": len(righe),
        "esiti": dict(Counter(x["esito"] for x in righe).most_common()),
        "owner_dove_non_e": sum(x["owner_dove_non_e"] for x in righe),
        "voci_senza_riga_del_modello": sum(x["senza_proposta"] for x in righe),
        "voci_con_audio": sum((fid, s) in r4 for fid, r in let.items() for s in r["voci"]),
    }
    out = {"testata": testata, "righe": righe}
    scrivi_json(lotto / "confronto.json", out)
    return out





def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            __doc__,
            "The blind readings of a Plaud batch, from the packages to the merge into the bench truth.",
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    aiuti = {
        "persone": F(
            f"scrive l'elenco delle persone già riconosciute {_titolare.T.it.da}",
            "writes the list of the people you have already recognised",
        ),
        "istruzioni": "writes the readers' instructions from the single model",
        "pacchetti": "scrive un pacchetto per registrazione",
        "lettori": "splits the packages among the readers, balancing the minutes",
        "verifica": "checks the readers' deliveries (exits 1 if one is not green)",
        "normalizza": "brings the readings into the bench format",
        "unisci": "puts the batch readings in quadro/letture-cieche.json",
        "confronta": "model proposals against the readings",
    }
    sp = {k: sub.add_parser(k, help=v) for k, v in aiuti.items()}
    for x in sp.values():
        x.add_argument("--lotto", required=True, type=Path, help="the batch folder")
    sp["persone"].add_argument("--note", type=Path, help=f"file with the handwritten notes (without it, looks for {NOTE_A_MANO} in the folder "
                               "of the batch, in the one above and in the quadro)")
    sp["lettori"].add_argument("--quanti", type=int, default=10)
    sp["verifica"].add_argument("--accetta", action="store_true",
                                help="writes the proposed repairs to correzioni.json (the readings stay as they are)")
    sp["normalizza"].add_argument(
        "--mostra", action="store_true", help="prints the voices with a name and the mixed ones"
    )
    sp["normalizza"].add_argument(
        "--tutte", action="store_true", help="with --mostra, also background and unknown"
    )
    sp["unisci"].add_argument(
        "--sostituisci",
        action="store_true",
        help="also changes the recordings already present, saying what",
    )
    sp["unisci"].add_argument("--nome", help="the batch name, if it is not the folder's")
    sp["confronta"].add_argument(
        "--breve", action="store_true", help="only the header, without the rows"
    )
    a = ap.parse_args(argv)
    lotto = a.lotto.expanduser().resolve()
    try:
        if not lotto.is_dir():
            raise Fermo(f"the folder {lotto} is not there")
        if a.cmd == "persone":
            print(json.dumps(persone(lotto, a.note), ensure_ascii=False, indent=1))
        elif a.cmd == "istruzioni":
            print(istruzioni(lotto))
        elif a.cmd == "pacchetti":
            print(json.dumps(pacchetti(lotto), ensure_ascii=False))
        elif a.cmd == "lettori":
            for k, x in lettori(lotto, a.quanti).items():
                print(k, x["minuti"], " ".join(x["pacchetti"]))
        elif a.cmd == "verifica":
            v = verifica(lotto)
            racconta_verifica(v)
            if a.accetta and v["riparazioni_proposte"]:
                accetta_riparazioni(lotto, v["riparazioni_proposte"])
                print(f"accettate in {lotto / 'correzioni.json'}, rileggo")
                v = verifica(lotto)
                racconta_verifica(v)
            return 0 if v["verde"] else 1
        elif a.cmd == "normalizza":
            out, righe = normalizza(lotto)
            if a.mostra:
                for r in righe:
                    if a.tutte or r[2] in ("persona", "owner", "misto"):
                        print(*r, sep=" | ")
            print(
                len(out),
                "registrazioni",
                len(righe),
                "voci",
                {t: sum(r[2] == t for r in righe) for t in TIPI},
            )
        elif a.cmd == "unisci":
            with blocco(f"pl_letture unisci {lotto.name}"):
                e = unisci(lotto, a.sostituisci, a.nome)
            for x in e.pop("differenze"):
                print("sostituita,", x)
            if e["fuori_dal_quadro"]:
                print("NOT merged, the quadro no longer has them:", e["fuori_dal_quadro"])
            print(json.dumps(e, ensure_ascii=False))
            if not e["nuove"] and not e["sostituite"]:
                print("nothing to merge, the file was not touched")
        elif a.cmd == "confronta":
            c = confronta(lotto)
            t = c["testata"]
            print(f"{t['lotto']} · model, weights version {t['pesi_versione']}, proposals of {t['proposte_generato']}, "
                  f"bench of {t['banco_quando']}")
            for x in [] if a.breve else c["righe"]:
                print(f"{x['fid']} {x['slot']:<10} L={x['lettura']:<32} M={str(x['modello'])[:24]:<24} {str(x['lane']):<9} "
                      f"{x['esito']:<26} fondo={x['fondo_r4']} {_ETICHETTA_LO}={x['owner_logodds']} stessa={x['stessa']} mista={x['mista_r4']}"
                      + (f" LIB={x['da_libreria']}" if x["da_libreria"] else ""))
            print(json.dumps(t, ensure_ascii=False))
    except Occupato as e:
        print(e, file=sys.stderr)
        return EXIT_BUSY
    except Fermo as e:
        print(f"fermo: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
