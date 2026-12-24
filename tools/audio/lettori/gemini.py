""


































































from __future__ import annotations

import datetime as dt
import re
import sqlite3
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from audio import au_parlato
from audio import au_scheda as S
from audio.lettori import in_minuti, meet, secondi_battuta

DICHIARA: dict[str, Any] = {
    "fonte": "gdrive",
    "canali": ["appunti_gemini", "trascrizione_meet"],
    "sa_dare": {
        "inizio": True,
        "durata": True,
        "audio": "mai",
        "testo": True,
        "tempi": "ogni_tanto",
        "voci_separate": True,
        "nomi": "piattaforma",
        "presenti": True,
        "riassunto": True,
        "link_fuori": True,
        "lingua": True,
    },
    "legge": [
        "gdrive/**/*Gemini*.md",
        "gdrive/**/*Trascrizione*.md",
        "gdrive/**/*Transcript*.md",
        S.RELATIVI["gdrive_indice"],
        S.RELATIVI["gdrive_memoria"],
    ],
    "pesante": True,
}


SEGNO_TRASCRIZIONE = "📖"
_RX_ORA = re.compile(r"^\s*(\d{2}):(\d{2}):(\d{2})\s*$")

_RX_BATTUTA = re.compile(r"^([A-ZÀ-Ý][^:]{1,40}):\s+(.+)$")
_RX_FINE = re.compile(r"(?:terminata dopo|ended after)\s+(\d{2}):(\d{2}):(\d{2})", re.I)
_RX_INVITATI = re.compile(r"^\s*(?:Invitati|Invited)\b(.*)$", re.M)
_RX_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_RX_PAROLA = re.compile(r"\w+")

_RX_TESTA = re.compile(r"^\S.{0,200}?\s[-–]\s*(Trascrizione|Transcript)\s*$")

BATTUTE_DOPO_ORA = 5
RIGHE_DOPO_ORA = 30

ULTIMO_BLOCCO_S = 300.0


PREFISSO_MEMORIA = "memoria/"

PREFISSI_NON_SUL_DISCO: tuple[str, ...] = (PREFISSO_MEMORIA,)

CANALE_DI_TIPO = {"appunti": "appunti_gemini", "trascrizione": "trascrizione_meet"}


def e_mia(cattura_id: str) -> bool:
    ""

    fonte, _, resto = cattura_id.partition(":")
    return fonte == "gdrive" and resto.endswith(".md")


def nome_sicuro(nome: str) -> str:
    ""

    return "".join(ch if ch.isalnum() or ch in ".-_ " else "_" for ch in nome)


def _file(radice: Path) -> list[tuple[Path, str]]:
    ""
    g = S.percorso("gdrive", radice)
    if not g.is_dir():
        return []
    fuori = []
    for p in g.rglob("*.md"):
        rel = p.relative_to(g).as_posix()
        if rel.startswith(PREFISSI_NON_SUL_DISCO) or not p.is_file():
            continue
        tipo = meet.tipo_testo(p.name, rel)
        if tipo:
            fuori.append((p, tipo))
    return sorted(fuori)







def _dove_comincia(txt: str) -> tuple[str, list[str], str, str] | None:
    ""

    i = txt.find(SEGNO_TRASCRIZIONE)
    if i >= 0:

        dopo = txt[i : i + 80]
        lingua = "it" if "Trascrizione" in dopo else ("en" if "Transcript" in dopo else "")
        return txt[:i], txt[i:].splitlines()[1:], lingua, "libro"
    righe = txt.splitlines()
    for h, riga in enumerate(righe):
        m = _RX_TESTA.match(riga.strip())
        if m and any(_RX_BATTUTA.match(x) for x in righe[h + 1 :]):
            lingua = "it" if m.group(1) == "Trascrizione" else "en"
            return "\n".join(righe[:h]), righe[h + 1 :], lingua, "titolo"
    for o, riga in enumerate(righe):
        if _RX_ORA.match(riga) and (
            sum(1 for x in righe[o + 1 : o + 1 + RIGHE_DOPO_ORA] if _RX_BATTUTA.match(x))
            >= BATTUTE_DOPO_ORA
        ):
            fine = _RX_FINE.search(txt)
            lingua = ("it" if "terminata" in fine.group(0).lower() else "en") if fine else ""
            return "\n".join(righe[:o]), righe[o:], lingua, "ore"
    return None


def leggi_testo(txt: str) -> dict[str, Any]:
    ""



    trovata = _dove_comincia(txt)
    testa = trovata[0] if trovata else txt
    invitati: list[str] = []
    if m := _RX_INVITATI.search(testa):
        invitati = list(dict.fromkeys(e.lower() for e in _RX_EMAIL.findall(m.group(1))))
    fine = _RX_FINE.search(txt)
    durata = (
        float(int(fine.group(1)) * 3600 + int(fine.group(2)) * 60 + int(fine.group(3)))
        if fine
        else None
    )
    if trovata is None:
        righe = [r.strip() for r in testa.splitlines()]
        battute = [
            S.Battuta(voce="", testo=r.lstrip("*• ").strip())
            for r in righe
            if r and not r.startswith(("📝", "Invitati", "Invited"))
        ]
        return {
            "trascrizione": False,
            "battute": battute,
            "invitati": invitati,
            "durata_s": durata,
            "lingua": "",
            "forma": "",
        }
    _, righe_trascrizione, lingua, forma = trovata
    battute: list[S.Battuta] = []
    blocco: list[tuple[str, str]] = []
    cur = 0.0
    secondi: dict[str, float] = {}

    def scarica(t0: float, t1: float) -> None:
        n = max(1, len(blocco))
        parole = [len(_RX_PAROLA.findall(frase)) for _, frase in blocco]
        tot = sum(parole)
        for j, (voce, frase) in enumerate(blocco):
            da = t0 + (t1 - t0) * j / n
            a = t0 + (t1 - t0) * (j + 1) / n
            battute.append(S.Battuta(voce=voce, testo=frase, da_s=round(da, 1), a_s=round(a, 1)))



            quota = (t1 - t0) * (parole[j] / tot if tot else 1 / n) if t1 > t0 else None
            if voce:
                secondi[voce] = secondi.get(voce, 0.0) + secondi_battuta(quota, frase)

    for riga in righe_trascrizione:
        if _RX_FINE.search(riga):
            break
        if mt := _RX_ORA.match(riga):
            nuovo = float(int(mt.group(1)) * 3600 + int(mt.group(2)) * 60 + int(mt.group(3)))
            scarica(cur, max(nuovo, cur))
            blocco, cur = [], nuovo
            continue
        if ms := _RX_BATTUTA.match(riga):
            blocco.append((ms.group(1).strip(), ms.group(2).strip()))
        elif riga.strip() and blocco:

            voce, frase = blocco[-1]
            blocco[-1] = (voce, f"{frase} {riga.strip()}")
    scarica(cur, durata if durata and durata > cur else cur + ULTIMO_BLOCCO_S)
    return {
        "trascrizione": True,
        "battute": battute,
        "invitati": invitati,
        "durata_s": durata,
        "lingua": lingua,
        "minuti_voce": {v: in_minuti(s) for v, s in secondi.items()},
        "forma": forma,
    }


def _inizio(nome: str, drive: dict | None, p: Path | None = None) -> tuple[str, str, str]:
    ""
    inizio, titolo = meet.inizio_dal_nome(nome.removesuffix(".md"))
    if inizio:
        return inizio, "fonte", titolo
    if drive and (c := meet._iso_drive(drive.get("creato", ""))):
        return c, "metadati", titolo
    if p is None:
        return "", "", titolo
    try:
        quando = dt.datetime.fromtimestamp(p.stat().st_mtime).astimezone()
    except OSError:
        return "", "", titolo
    return quando.isoformat(timespec="seconds"), "data_file", titolo


def _nome_owner() -> str:
    ""
    try:
        import dati_propri

        return (dati_propri.carica("sb_plaud", "OWNER", "") or "").strip().lower()

    except Exception:  # noqa: BLE001
        return ""


def con_te(
    *, in_casella_di_owner: bool, invitati: list[str], voci: list[str], caselle: dict, owner: str
) -> str:
    ""


    if in_casella_di_owner or any(e.lower() in caselle for e in invitati):
        return "si"
    if owner and any(v.strip().lower() == owner for v in voci):
        return "si"
    return "no"


def _cattura_e_voci(
    *,
    cid: str,
    txt: str,
    nome: str,
    canale: str,
    record_kb: str,
    chiave_gemelli: str,
    testo_in: str,
    drive: dict | None,
    impronta: str,
    p: Path | None,
    dove: dict[str, Any],
) -> tuple[S.Cattura, list[S.Voce]]:
    letto = leggi_testo(txt)
    inizio, inizio_da, titolo = _inizio(nome, drive, p)
    voci_nomi = list(dict.fromkeys(b.voce for b in letto["battute"] if b.voce))
    presenti = [S.Presente(nome=n, da="piattaforma") for n in voci_nomi] + [
        S.Presente(email=e, da="invitati") for e in letto["invitati"]
    ]
    durata = letto["durata_s"]
    if durata is None and letto["trascrizione"] and letto["battute"]:
        durata = letto["battute"][-1].a_s
    if canale == "trascrizione_meet":
        stato_fonte = "trascritta" if letto["trascrizione"] and voci_nomi else "vuota"
    else:

        stato_fonte = "trascritta" if letto["trascrizione"] else "solo_appunti"
    c = S.Cattura(
        id=cid,
        fonte="gdrive",
        canale=canale,
        record_kb=record_kb,
        chiave_gemelli=chiave_gemelli,
        tipo="riunione_online",
        tipo_grado="letto_sicuro",
        inizio=inizio,
        inizio_da=inizio_da,
        durata_s=durata,
        titolo=titolo,
        lingua=letto["lingua"],
        audio="mai",
        testo_in=testo_in,
        tempi="ogni_tanto" if letto["trascrizione"] else "nessuno",
        voci_separate=bool(voci_nomi),
        n_voci=len(voci_nomi),
        presenti=presenti,
        link_fuori=(drive or {}).get("link", ""),
        stato_fonte=stato_fonte,
        impronta=impronta,
    )
    meet.imposta(
        c,
        id_documento=(drive or {}).get("id", ""),
        visto_da=list(dove.get("visto_da") or []),
        di_altri=bool(dove.get("di_altri")),
        con_te=con_te(
            in_casella_di_owner=not dove.get("di_altri"),
            invitati=letto["invitati"],
            voci=voci_nomi,
            caselle=dove.get("caselle") or {},
            owner=dove.get("owner") or "",
        ),
    )
    minuti = letto.get("minuti_voce") or {}
    voci = [
        S.Voce(
            cattura_id=cid,
            voce=n,
            minuti=minuti.get(n),
            nome=n,
            grado="piattaforma",
            grado_da="piattaforma",
        )
        for n in voci_nomi
    ]
    return c, voci





def _apri_memoria(radice: Path) -> sqlite3.Connection | None:
    p = S.percorso("gdrive_memoria", radice)
    if not p.is_file():
        return None
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True)


def _dalla_memoria(con: sqlite3.Connection, file_id: str) -> tuple[str, int] | None:
    ""

    r = con.execute("SELECT testo, caratteri FROM testi WHERE file_id = ?", (file_id,)).fetchone()
    if not r or not r[0]:
        return None
    return zlib.decompress(r[0]).decode("utf-8", errors="replace"), int(r[1] or 0)


def id_memoria(file_id: str, nome: str) -> str:
    ""
    return S.id_cattura("gdrive", f"{PREFISSO_MEMORIA}{file_id}/{nome_sicuro(nome)}.md")


def _file_id_memoria(cattura_id: str) -> str:
    resto = cattura_id.split(":", 1)[1] if ":" in cattura_id else ""
    if not resto.startswith(PREFISSO_MEMORIA):
        return ""
    return resto[len(PREFISSO_MEMORIA) :].split("/", 1)[0]





def _conta(esito: S.Esito, prima: dict[str, str], c: S.Cattura) -> None:
    if c.id not in prima:
        esito.nuove += 1
    elif prima[c.id] == c.impronta:
        esito.uguali += 1
    else:
        esito.cambiate += 1
    esito.records += 1


def elenca(
    impronte_prima: dict[str, str] | None = None, *, radice: Path | None = None
) -> Iterator[S.Cattura | S.Voce | S.Esito]:
    ""



    r = radice or S.radice_dato()
    prima = {k: v for k, v in (impronte_prima or {}).items() if e_mia(k)}
    esito = S.Esito(fonte="gdrive", detail="appunti_gemini,trascrizione_meet")
    try:
        utili = meet.voci_drive(r)
    except (OSError, ValueError) as e:
        utili = {}
        esito.degraded = True
        esito.errors.append(f"Drive index not read, no link: {e!r}"[:300])
    drive = {"appunti": utili.get("gemini") or {}, "trascrizione": utili.get("trascrizioni") or {}}
    comune = {"caselle": meet.caselle_owner(r), "owner": _nome_owner()}
    visti: set[str] = set()
    gdrive = S.percorso("gdrive", r)


    for p, tipo in _file(r):
        rel_g = p.relative_to(gdrive).as_posix()
        rel_d = p.relative_to(r).as_posix()
        info = drive[tipo].get(rel_g)
        casella = (info or {}).get("casella") or rel_g.split("/", 1)[0]
        try:
            c, voci = _cattura_e_voci(
                cid=S.id_cattura("gdrive", rel_g),
                txt=p.read_text(encoding="utf-8", errors="replace"),
                nome=p.name,
                canale=CANALE_DI_TIPO[tipo],
                record_kb=rel_d,
                chiave_gemelli=rel_d,
                testo_in=rel_d,
                drive=info,
                impronta=S.impronta_file(p),
                p=p,
                dove={**comune, "visto_da": [casella], "di_altri": False},
            )
        except (OSError, UnicodeError, ValueError) as e:
            esito.saltate.append(S.Saltata(chiave=rel_g, perche=repr(e)[:200]))
            continue
        visti.add(c.id)
        _conta(esito, prima, c)
        yield c
        yield from voci


    memoria = [m for m in utili.get("memoria") or [] if m.get("id")]
    con = None
    try:
        con = _apri_memoria(r) if memoria else None
    except sqlite3.Error as e:
        esito.degraded = True
        esito.errors.append(f"text memory not read: {e!r}"[:300])
    for m in memoria:
        if m.get("rel") and (gdrive / m["rel"]).is_file():
            continue
        cid = id_memoria(m["id"], m["nome"])
        try:
            trovato = _dalla_memoria(con, m["id"]) if con is not None else None
        except (sqlite3.Error, zlib.error, ValueError) as e:
            esito.saltate.append(S.Saltata(chiave=cid, perche=repr(e)[:200]))
            continue
        if trovato is None:
            esito.saltate.append(S.Saltata(chiave=cid, perche="no text in memory"))
            continue
        txt, caratteri = trovato
        c, voci = _cattura_e_voci(
            cid=cid,
            txt=txt,
            nome=nome_sicuro(m["nome"]),
            canale=CANALE_DI_TIPO[m["tipo"]],
            record_kb=f"gdrive/memoria/{m['id']}",
            chiave_gemelli="",
            testo_in=S.RELATIVI["gdrive_memoria"],
            drive=m,
            impronta=f"{m['id']}:{caratteri}",
            p=None,
            dove={**comune, "visto_da": [m.get("casella") or ""], "di_altri": False},
        )
        visti.add(c.id)
        _conta(esito, prima, c)
        yield c
        yield from voci
    if con is not None:
        con.close()

    esito.sparite = len(set(prima) - visti)
    yield esito


def _dove_sta(cattura_id: str, radice: Path) -> tuple[str, Path | str] | None:
    ""

    if not e_mia(cattura_id):
        return None
    rel = cattura_id.split(":", 1)[1]
    if rel.startswith(PREFISSO_MEMORIA):
        fid = _file_id_memoria(cattura_id)
        return ("memoria", fid) if fid else None
    base = S.percorso("gdrive", radice)
    p = (base / rel).resolve()

    if base.resolve() not in p.parents or not p.is_file():
        return None
    return "file", p


def _testo_di(cattura_id: str, radice: Path) -> tuple[str, str] | None:
    ""
    dove = _dove_sta(cattura_id, radice)
    if dove is None:
        return None
    if dove[0] == "file":
        p = dove[1]
        assert isinstance(p, Path)
        return p.read_text(encoding="utf-8", errors="replace"), p.name
    con = _apri_memoria(radice)
    if con is None:
        return None
    try:
        trovato = _dalla_memoria(con, str(dove[1]))
    finally:
        con.close()
    if trovato is None:
        return None
    return trovato[0], cattura_id.rsplit("/", 1)[-1]


def testo(cattura_id: str, *, radice: Path | None = None) -> list[S.Battuta]:
    ""
    r = radice or S.radice_dato()
    letto = _testo_di(cattura_id, r)
    if letto is None:
        return []
    return leggi_testo(letto[0])["battute"]


def parole(cattura_id: str, *, radice: Path | None = None) -> list[tuple[float, str, str]]:
    ""

    r = radice or S.radice_dato()
    letto = _testo_di(cattura_id, r)
    if letto is None:
        return []
    txt, nome = letto
    battute = leggi_testo(txt)
    if not battute["trascrizione"]:
        return []
    inizio, inizio_da, _ = _inizio(nome, None, None)
    if not inizio or inizio_da in S.INIZIO_DEBOLE:
        return []
    t0 = dt.datetime.fromisoformat(inizio).timestamp()
    return au_parlato.da_battute(
        (t0 + (b.da_s or 0.0), b.voce, b.testo) for b in battute["battute"]
    )
