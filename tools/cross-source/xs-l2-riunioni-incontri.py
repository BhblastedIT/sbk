#!/usr/bin/env python3
""










































































from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import importlib
import importlib.util
import json
import logging
import os
import re
import sys
import uuid
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent.parent
_REPO = _TOOLS_DIR.parent
for p in (str(_TOOLS_DIR), str(_TOOLS_DIR / "cross-source"), str(_REPO)):
    if p not in sys.path:
        sys.path.insert(0, p)

import dati_propri  # noqa: E402
from audio import au_scheda as S  # noqa: E402
from episode_schema import (  # noqa: E402
    Participant,
    copie_episodio,
    episode_id_for,
    episode_to_dict,
    make_episode,
    participant_to_dict,
    percorso_episodio,
    togli_i_doppioni,
    togli_le_altre_copie,
)
from knowledge_schema import ATTR_CLASSE, Fact, FactSource  # noqa: E402

from sbk_config import DATA_ROOT, safe_write_json  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

log = logging.getLogger("sbk-xs-l2-riunioni-incontri")


LETTORI = ("tactiq", "attio", "gemini", "posta")


FONTI: dict[str, tuple[str, str, str]] = {
    "tactiq": ("tactiq", "tactiq/raw", "riunione su Tactiq"),
    "attio": ("attio_call", "attio/call-recordings", "chiamata registrata su Attio"),
    "gdrive": ("gemini_notes", "gdrive/gemini", "meeting with the Gemini notes"),

    "meet": ("meet_transcript", "gdrive/meet", "meeting with the Meet transcript"),
    "email": ("meeting_summary", "email/riunioni", "meeting summary by email"),
}

LETTORE_DI = {
    "tactiq": "tactiq",
    "attio": "attio",
    "gdrive": "gemini",
    "meet": "gemini",
    "email": "posta",
}

CANALI_AMMESSI = {"gdrive": ("appunti_gemini", "trascrizione_meet")}

TIPO_DI_CANALE = {"appunti_gemini": "gdrive", "trascrizione_meet": "meet"}

TIPI_SENZA_FATTI = ("email",)

STATO_AVVISO = "solo_avviso"


FONTI_SOLO_TUE = S.FONTI_SOLO_TUE

MOTIVO_SENZA_TE = "riunione senza il proprietario"

CAMPO_MOTIVO = "forza_motivo"
MIE_BASI = tuple(v[1] for v in FONTI.values())
_RX_MIO_FATTO = re.compile(r"^(" + "|".join(re.escape(b) for b in MIE_BASI) + r") \((\w+)\)$")



FORZA = {"owner": 0.95, "email": 0.9, "nome": 0.85}

FORZA_RITIRATA = 0.3

SOGLIA_SICURO = 0.7

NOME_OWNER = dati_propri.carica(
    "xs-l2-riunioni-incontri", "NOME_INTERO_TITOLARE", "", facoltativa=True
)

FINESTRA_DOPPI_S = 15 * 60

CLASSE_PERSONA = "PERSONA"



PICCO_GIRO = 1.7 * 1024**3





_PLAUD: Any = None


def plaud() -> Any:
    ""

    global _PLAUD
    if _PLAUD is None:
        nome = "xs_l2_plaud_incontri"
        if nome in sys.modules:
            _PLAUD = sys.modules[nome]
        else:
            spec = importlib.util.spec_from_file_location(
                nome, Path(__file__).parent / "xs-l2-plaud-incontri.py"
            )
            mod = importlib.util.module_from_spec(spec)
            sys.modules[nome] = mod
            spec.loader.exec_module(mod)
            _PLAUD = mod
    return _PLAUD


def norm(s: str | None) -> str:
    return plaud().norm(s)


_ESTRAZIONE: Any = None


def estrazione() -> Any:
    ""



    global _ESTRAZIONE
    if _ESTRAZIONE is None:
        nome = "xs_l2_knowledge_extract"
        if nome in sys.modules:
            _ESTRAZIONE = sys.modules[nome]
        else:
            spec = importlib.util.spec_from_file_location(
                nome, Path(__file__).parent / "xs-l2-knowledge-extract.py"
            )
            mod = importlib.util.module_from_spec(spec)
            sys.modules[nome] = mod
            spec.loader.exec_module(mod)
            _ESTRAZIONE = mod
    return _ESTRAZIONE





@dataclass
class Schede:
    ""


    plaud_sicuri: set[tuple[str, str]] = field(default_factory=set)

    con_fatti_miei: list[Path] = field(default_factory=list)

    file_di: dict[str, Path] = field(default_factory=dict)

    senza_classe: set[str] = field(default_factory=set)


def leggi_schede(radice: Path) -> Schede:
    ""

    out = Schede()
    cartella = S.percorso("kb_persone", radice)
    if not cartella.is_dir():
        return out
    for f in sorted(cartella.iterdir()):
        if not f.name.endswith(".json") or f.name.startswith("_"):
            continue
        try:
            testo = f.read_text(encoding="utf-8")
            d = json.loads(testo)
        except (OSError, ValueError):
            continue
        pid = d.get("entity_id")
        fatti = d.get("facts") or []
        if nomina_fatti_miei(testo):
            out.con_fatti_miei.append(f)
        if pid:
            out.file_di[pid] = f
            if not any(x.get("attribute") == ATTR_CLASSE for x in fatti):
                out.senza_classe.add(pid)
        for x in fatti:
            src = x.get("source") or {}
            if (
                x.get("attribute") == "relationship.meeting"
                and str(src.get("source_file") or "").startswith("plaud/quadro/voci")
                and float(x.get("confidence") or 0) >= SOGLIA_SICURO
                and pid
            ):
                out.plaud_sicuri.add((str(src.get("record_id") or ""), pid))
    return out


def nomina_fatti_miei(testo: str) -> bool:
    ""
    return any(f'"{b} (' in testo for b in MIE_BASI)





def classificatore() -> tuple[Callable[[str, str, list], Any], Callable[[str], bool], Any]:
    ""

    mod = estrazione()
    return mod._classe_entita, mod._gia_organizzazione, mod


def _natkey(attributo: Any, valore: Any) -> tuple[str, str]:
    ""
    return (str(attributo or ""), str(valore).strip().lower() if valore is not None else "")


def doppioni_per_chiave(scheda: dict) -> int:
    ""



    chiavi = Counter(_natkey(x.get("attribute"), x.get("value")) for x in scheda.get("facts") or [])
    return sum(n - 1 for n in chiavi.values() if n > 1)


def _come_fatto(x: dict) -> Any:
    ""
    from types import SimpleNamespace

    src = x.get("source") or {}
    return SimpleNamespace(
        attribute=x.get("attribute") or "",
        value=x.get("value"),
        confidence=float(x.get("confidence") or 0),
        source=SimpleNamespace(
            source_type=src.get("source_type") or "",
            record_id=src.get("record_id") or "",
            source_file=src.get("source_file") or "",
        ),
    )


def classe_dopo(
    scheda: dict, nuovi: list[dict], classifica: Callable, regole_nome: Any = None
) -> str | None:
    ""






    per_chiave: dict[tuple[str, str], dict] = {}
    for x in scheda.get("facts") or []:
        per_chiave[_natkey(x.get("attribute"), x.get("value"))] = x
    for x in nuovi:
        per_chiave.setdefault(_natkey(x.get("attribute"), x.get("value")), x)
    fatti = [_come_fatto(x) for x in per_chiave.values()]
    nome = str(scheda.get("canonical_name") or "")
    nomi = [f for f in fatti if f.attribute == "identity.name"]
    if regole_nome is not None and nomi:
        migliore = max(nomi, key=lambda f: (f.confidence, -regole_nome._e_nome_povero(f.value)))
        if migliore.confidence > 0.5 and migliore.value:
            if not (
                regole_nome._e_composito(migliore.value) and not regole_nome._e_composito(nome)
            ):
                nome = str(migliore.value)
    esito = classifica(str(scheda.get("entity_id") or ""), nome, fatti)
    return esito[0] if esito else None





DA_COME = {
    "da_owner": "owner",
    "stessa_persona": "owner",
    "email": "email",
    "alias": "nome",
    "nome_unico": "nome",
    "nome_dominante": "nome",
}

MOTIVO_COME = {"nessuna_scheda": "sconosciuto", "piu_schede": "ambiguo", "una_parola": "una_parola"}


class Risolutore:
    ""




    def __init__(self, identita: Any) -> None:
        self.identita = identita

    def risolvi(self, nome: str, email: str = "") -> tuple[str | None, str]:
        ""
        from tools.plaud.pl_conferme import non_persona

        nome = (nome or "").strip()
        email = (email or "").strip().lower()
        if not nome:
            motivo = "senza_nome"
        elif plaud().ETICHETTA_GENERICA.search(nome) or len(nome) < 3:
            motivo = "generico"
        elif non_persona(nome):
            motivo = "non_persona"
        else:
            esito = self.identita.risolvi(nome, email)
            if esito.get("persona_id"):
                return esito["persona_id"], DA_COME.get(esito.get("come"), "nome")
            motivo = MOTIVO_COME.get(esito.get("come"), str(esito.get("come") or "sconosciuto"))

        if email and "@" in email and (pid := self.identita.per_email(email)):
            return pid, "email"
        return None, motivo





@dataclass
class Riunione:
    fonte: str
    source_type: str
    record_kb: str
    chiave: str
    catture: list[Any] = field(default_factory=list)
    chiavi_gemelli: set[str] = field(default_factory=set)
    altri_record: list[str] = field(default_factory=list)
    inizio: str = ""
    data: str = ""
    titolo: str = ""
    parlanti: list[str] = field(default_factory=list)
    presenti: list[Any] = field(
        default_factory=list
    )
    email_di: dict[str, str] = field(default_factory=dict)

    con_te: str = ""

    senza_episodio: str = ""


def leggi_lettore(nome: str, radice: Path, conta: Counter) -> list[tuple[Any, list[Any]]] | None:
    ""

    try:
        mod = importlib.import_module(f"audio.lettori.{nome}")
    except ImportError:
        conta[f"lettore_mancante_{nome}"] += 1
        return None
    out: list[tuple[Any, list[Any]]] = []
    try:
        for x in mod.elenca(None, radice=radice):
            if isinstance(x, S.Cattura):
                out.append((x, []))
            elif isinstance(x, S.Voce):
                if out and out[-1][0].id == x.cattura_id:
                    out[-1][1].append(x)
            elif isinstance(x, S.Esito):
                conta[f"saltate_{nome}"] += len(x.saltate or [])
                if getattr(x, "degraded", False):
                    conta[f"lettore_ridotto_{nome}"] += 1

    except Exception as e:  # noqa: BLE001
        log.warning("lettore %s rotto: %r", nome, e)
        conta[f"lettore_rotto_{nome}"] += 1
        return None
    return out


def _forma_di_oggi(record: str, chiave: str) -> bool:
    ""
    return bool(chiave) and record.endswith("_" + chiave[:8])


def scegli_record(candidati: Iterable[str], chiave: str, source_type: str, esistenti) -> str:
    ""

    cand = sorted(set(candidati))
    con_ep = [r for r in cand if episode_id_for(source_type, r) in esistenti]
    pool = con_ep or cand
    oggi = [r for r in pool if _forma_di_oggi(r, chiave)]
    return (oggi or pool)[0]


def _data_di(inizio: str, inizio_da: str) -> str:
    if inizio_da in S.INIZIO_DEBOLE:
        return ""
    return inizio[:10] if re.match(r"\d{4}-\d{2}-\d{2}", inizio or "") else ""


def tipo_di(c: Any) -> str | None:
    ""
    if c.fonte == "gdrive":
        return TIPO_DI_CANALE.get(c.canale) if c.canale in CANALI_AMMESSI["gdrive"] else None
    if c.fonte == "email":
        return "email"
    return c.fonte if c.fonte in FONTI else None


def record_di(c: Any) -> str:
    ""

    if c.record_kb:
        return c.record_kb
    if c.fonte == "email" and ":" in c.id:
        return c.id.split(":", 1)[1]
    return ""


def raggruppa(
    letti: Iterable[tuple[Any, list[Any]]],
    esistenti: dict[str, list[Path]],
    conta: Counter,
    copie: dict[str, str] | None = None,
) -> list[Riunione]:
    ""


    copie = copie or {}
    naturale: dict[str, tuple[str, str]] = {}
    elenco_letti: list[tuple[Any, list[Any], str, str]] = []
    for c, voci in letti:
        tipo = tipo_di(c)
        if tipo is None:
            continue
        record = record_di(c)
        if not record:
            conta["senza_chiave_kb"] += 1
            continue
        if record != c.record_kb:
            c.record_kb = record
        chiave = (c.chiave_gemelli or record) if c.fonte == "tactiq" else record
        naturale[c.id] = (tipo, chiave)
        elenco_letti.append((c, voci, tipo, chiave))

    rappresentante: dict[tuple[str, str], str] = {}
    for cid, (tipo, _) in sorted(naturale.items()):
        radice = copie.get(cid)
        if radice is not None:
            rappresentante.setdefault((radice, tipo), cid)
    gruppi: dict[tuple[str, str], list[tuple[Any, list[Any]]]] = {}
    for c, voci, tipo, chiave in elenco_letti:
        radice = copie.get(c.id)
        if radice is not None:
            nuova = naturale[rappresentante[(radice, tipo)]][1]
            if nuova != chiave:
                chiave = nuova
                conta[f"copie_in_una_riunione_{tipo}"] += 1
        gruppi.setdefault((tipo, chiave), []).append((c, voci))
    out: list[Riunione] = []
    for (fonte, chiave), elenco in sorted(gruppi.items()):
        st = FONTI[fonte][0]
        elenco.sort(key=lambda cv: cv[0].id)
        record = scegli_record((c.record_kb for c, _ in elenco), chiave, st, esistenti)
        altri = sorted({c.record_kb for c, _ in elenco} - {record})
        if altri:
            conta[f"grezzi_doppi_{fonte}"] += len(altri)
        r = Riunione(
            fonte=fonte, source_type=st, record_kb=record, chiave=chiave, altri_record=altri
        )
        forti = [
            (c.inizio, c.inizio_da)
            for c, _ in elenco
            if c.inizio and c.inizio_da not in S.INIZIO_DEBOLE
        ]
        if forti:
            r.inizio = min(forti)[0]
            r.data = _data_di(r.inizio, "fonte")
        else:
            r.inizio = min((c.inizio for c, _ in elenco if c.inizio), default="")
        r.titolo = next((c.titolo for c, _ in elenco if c.titolo), "")
        parlanti: dict[str, str] = {}
        presenti: dict[str, Any] = {}
        for c, voci in elenco:
            r.catture.append(c)
            if c.chiave_gemelli:
                r.chiavi_gemelli.add(c.chiave_gemelli)
            for v in voci:
                n = (v.nome or v.voce or "").strip()
                if n:
                    parlanti.setdefault(norm(n), n)
            for p in c.presenti or []:
                if p.nome and p.email:
                    r.email_di.setdefault(norm(p.nome), p.email)
                if p.da != "piattaforma":
                    continue
                k = norm(p.nome) if p.nome else (p.email or "").lower()
                if k:
                    presenti.setdefault(k, p)
        r.parlanti = list(parlanti.values())
        r.presenti = [p for k, p in presenti.items() if k not in parlanti]
        conta[f"riunioni_{fonte}"] += 1
        out.append(r)
    return out





def gemelli(radice: Path, conta: Counter | None = None) -> dict[str, set[str]]:
    ""






    out: dict[str, set[str]] = {}
    try:
        righe = S.percorso("plaud_gemelli", radice).read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for riga in righe:
        try:
            d = json.loads(riga)
        except ValueError:
            continue
        if not (d.get("id_gemello") and d.get("file_id")):
            continue
        if d.get("sicura") is False:
            if conta is not None:
                conta["gemelli_forse_non_usati"] += 1
            continue
        copie = d.get("copie") if isinstance(d.get("copie"), list) else []
        for chiave in (d["id_gemello"], *copie):
            if chiave:
                out.setdefault(str(chiave), set()).add(str(d["file_id"]))
    return out


def legami(radice: Path) -> list[tuple[str, str]] | None:
    ""

    p = S.percorso("legami", radice)
    if not p.exists():
        return None
    from audio import au_legami

    righe, _ = au_legami.leggi(p)
    return [k for k, d in au_legami.decisioni(righe).items() if d.tipo in ("trovato", "unite")]


def legami_con_metodo(radice: Path) -> list[tuple[str, str, str]] | None:
    ""

    p = S.percorso("legami", radice)
    if not p.exists():
        return None
    from audio import au_legami

    righe, _ = au_legami.leggi(p)
    fuori = []
    for (a, b), d in au_legami.decisioni(righe).items():
        if d.tipo not in ("trovato", "unite"):
            continue
        metodo = str((d.riga.get("prova") or {}).get("metodo") or "") if d.tipo == "trovato" else ""
        fuori.append((a, b, metodo))
    return fuori


def metodi_copia() -> tuple[str, ...]:
    ""
    from audio import au_legami

    return tuple(au_legami.METODI_COPIA)


def componenti(coppie: Iterable[tuple[str, str]]) -> dict[str, str]:
    ""
    padre: dict[str, str] = {}

    def trova(x: str) -> str:
        while padre.setdefault(x, x) != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    for a, b in coppie:
        ra, rb = trova(a), trova(b)
        if ra != rb:
            padre[max(ra, rb)] = min(ra, rb)
    return {x: trova(x) for x in list(padre)}


def con_te_riunione(
    catture: list[Any],
    vicine: Iterable[str] = (),
    lette: dict[str, Any] | None = None,
    con_gemello_plaud: bool = False,
) -> str:
    ""




    lette = lette or {}

    def sua(c: Any) -> bool:
        return getattr(c, "con_te", "") == "si" or (
            c.fonte in FONTI_SOLO_TUE
            and not getattr(c, "di_altri", False)
            and getattr(c, "stato", "") != "sparita"
        )

    if con_gemello_plaud or any(sua(c) for c in catture):
        return "si"
    valori = [getattr(c, "con_te", "") or "" for c in catture]
    vicine = list(vicine)
    for cid in vicine:
        c = lette.get(cid)
        if c is None:

            if S.fonte_di(cid) in FONTI_SOLO_TUE:
                return "si"
            valori.append("")
        elif sua(c):
            return "si"
        else:
            valori.append(getattr(c, "con_te", "") or "")
    return unisci_con_te(valori)


def unisci_con_te(valori: Iterable[str]) -> str:
    ""
    valori = list(valori)
    if "si" in valori:
        return "si"
    if valori and all(v == "no" for v in valori):
        return "no"
    return ""


def registrazioni_della_zona(
    radice: Path,
) -> tuple[dict[str, str], dict[str, set[str]], dict[str, str]] | None:
    ""


    import sqlite3

    p = S.percorso("indice", radice)
    if not p.exists():
        return None
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
    except sqlite3.Error:
        return None
    try:
        colonne = {r[1] for r in con.execute("PRAGMA table_info(catture)")}
        if not {"id", "conversazione"} <= colonne:
            return None
        di_cattura: dict[str, str] = {}
        catture_di: dict[str, set[str]] = {}
        for cid, cv in con.execute("SELECT id, conversazione FROM catture"):
            if cid and cv:
                di_cattura[cid] = cv
                catture_di.setdefault(cv, set()).add(cid)
        con_te_di: dict[str, str] = {}
        if "con_te" in {r[1] for r in con.execute("PRAGMA table_info(conversazioni)")}:
            for cv, v in con.execute("SELECT id, con_te FROM conversazioni"):
                con_te_di[cv] = v or ""
        return di_cattura, catture_di, con_te_di
    except sqlite3.Error:
        return None
    finally:
        con.close()





def episodi_esistenti(radice: Path) -> dict[str, list[Path]]:
    ""

    out: dict[str, list[Path]] = {}
    base = S.percorso("kb_episodi", radice)
    if not base.is_dir():
        return out
    for p in base.glob("*/ep_*.json"):
        out.setdefault(p.stem, []).append(p)
    return out


def valore_incontro(data: str, parola: str, titolo: str) -> str:
    ""
    g = f"{data[8:10]}/{data[5:7]}/{data[:4]}" if re.match(r"\d{4}-\d{2}-\d{2}", data or "") else ""
    titolo = (titolo or "").strip()
    testo = f"{parola} «{titolo}»" if titolo else parola
    return f"{g}, {testo}" if g else testo[:1].upper() + testo[1:]


def _write_profiles():
    ""
    return estrazione().write_profiles


def da_rettificare(
    fatto: dict, coppie_sicure: dict[tuple[str, str], str], pid: str, fonti_lette: set[str]
) -> float | None:
    ""







    src = fatto.get("source") or {}
    m = _RX_MIO_FATTO.match(str(src.get("source_file") or ""))
    if fatto.get("attribute") != "relationship.meeting" or not m:
        return None
    if m.group(1) not in fonti_lette:
        return None
    da = coppie_sicure.get((str(src.get("record_id") or ""), pid))
    nuova = FORZA.get(da, FORZA["nome"]) if da else FORZA_RITIRATA
    if da and float(fatto.get("confidence") or 0) > nuova:
        return None
    return None if fatto.get("confidence") == nuova else nuova


def _riscrivi_file_dei_fatti(scheda: Path, d: dict) -> bool:
    ""

    fp = scheda.parent.parent.parent / "facts" / scheda.parent.name / f"{d.get('entity_id')}.jsonl"
    if not fp.exists():
        return False
    from sbk_config import safe_write_text

    safe_write_text(
        fp, "".join(json.dumps(x, default=str) + "\n" for x in d.get("facts") or []), fsync=True
    )
    return True


def _scrivi_scheda(f: Path, d: dict) -> bool:
    ""

    safe_write_json(f, d, indent=2, ensure_ascii=True, fsync=True)
    return _riscrivi_file_dei_fatti(f, d)


def _chiave_mia(fatto: dict) -> tuple[str, str] | None:
    ""
    src = fatto.get("source") or {}
    m = _RX_MIO_FATTO.match(str(src.get("source_file") or ""))
    if fatto.get("attribute") != "relationship.meeting" or not m:
        return None
    return m.group(1), str(src.get("record_id") or "")


def rettifica(
    schede: list[Path],
    coppie_sicure: dict[tuple[str, str], str],
    fonti_lette: set[str],
    apply: bool,
    senza_te: set[tuple[str, str]] | None = None,
) -> Counter:
    ""

    conta = Counter()
    senza_te = senza_te or set()
    for f in schede:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        cambiati = 0
        for fatto in d.get("facts") or []:
            nuova = da_rettificare(fatto, coppie_sicure, d.get("entity_id"), fonti_lette)
            if nuova is None:

                k = _chiave_mia(fatto)
                if (
                    fatto.get(CAMPO_MOTIVO) == MOTIVO_SENZA_TE
                    and k is not None
                    and k[0] in fonti_lette
                    and (k[1], d.get("entity_id")) in coppie_sicure
                ):
                    del fatto[CAMPO_MOTIVO]
                    conta["motivi_tolti"] += 1
                    cambiati += 1
                continue
            conta["fatti_abbassati" if nuova == FORZA_RITIRATA else "fatti_rialzati"] += 1
            fatto["confidence"] = nuova
            if nuova == FORZA_RITIRATA and _chiave_mia(fatto) in senza_te:
                fatto[CAMPO_MOTIVO] = MOTIVO_SENZA_TE
                conta["fatti_abbassati_senza_proprietario"] += 1
            elif nuova != FORZA_RITIRATA and fatto.get(CAMPO_MOTIVO) == MOTIVO_SENZA_TE:
                del fatto[CAMPO_MOTIVO]
            cambiati += 1
        if cambiati:
            conta["schede_rettificate"] += 1
        if cambiati and apply and _scrivi_scheda(f, d):
            conta["file_dei_fatti_rettificati"] += 1
    return conta


def _forse_doppi(riunioni: list[Riunione], sicuri: dict[int, dict[str, str]]) -> int:
    ""


    def t(r: Riunione) -> float | None:
        try:
            return dt.datetime.fromisoformat(r.inizio).timestamp()
        except (TypeError, ValueError):
            return None

    tq = [(t(r), i) for i, r in enumerate(riunioni) if r.fonte == "tactiq" and t(r) is not None]
    at = [(t(r), i) for i, r in enumerate(riunioni) if r.fonte == "attio" and t(r) is not None]
    n = 0
    for ta, ia in at:
        for tt, it in tq:
            if abs(ta - tt) <= FINESTRA_DOPPI_S and set(sicuri.get(ia, {})) & set(
                sicuri.get(it, {})
            ):
                n += 1
    return n





@dataclass
class LetturaRiunioni:
    ""

    riunioni: list[Riunione]
    fonti_lette: set[str]
    gemelli: dict[str, set[str]]

    coppie_legate: list[tuple[str, str]] | None


def leggi_riunioni(
    radice: Path, esistenti: dict[str, list[Path]], conta: Counter, lettori: Iterable[str] = LETTORI
) -> LetturaRiunioni:
    ""
    letti: list[tuple[Any, list[Any]]] = []
    lettori_ok: set[str] = set()
    for nome in lettori:
        uno = leggi_lettore(nome, radice, conta)
        if uno is not None:
            letti.extend(uno)
            lettori_ok.add(nome)
    fonti_lette = {FONTI[f][1] for f, lt in LETTORE_DI.items() if lt in lettori_ok}
    con_metodo = legami_con_metodo(radice)
    coppie_legate = None if con_metodo is None else [(a, b) for a, b, _ in con_metodo]
    copia = metodi_copia()
    copie = componenti((a, b) for a, b, m in con_metodo or [] if m in copia)
    riunioni = raggruppa(letti, esistenti, conta, copie=copie)
    gem = gemelli(radice, conta)



    zona = registrazioni_della_zona(radice)
    if zona is None:
        conta["con_te_dalle_coppie_del_registro"] += 1
        dirette: dict[str, set[str]] = {}
        for a, b in coppie_legate or []:
            dirette.setdefault(a, set()).add(b)
            dirette.setdefault(b, set()).add(a)
    else:
        conta["con_te_dall_indice"] += 1
        di_cattura, catture_di, con_te_di = zona
    lette = {c.id: c for c, _ in letti}
    for r in riunioni:
        ids = {c.id for c in r.catture}
        vicine: set[str] = set()
        con_gemello = any(gem.get(k) for k in r.chiavi_gemelli)
        if zona is None:
            for x in ids:
                vicine |= dirette.get(x, set())
            vicine -= ids
            r.con_te = con_te_riunione(r.catture, sorted(vicine), lette, con_gemello)
        else:
            conv = {di_cattura[x] for x in ids if x in di_cattura}
            for cv in conv:
                vicine |= catture_di.get(cv, set())
            vicine -= ids
            valori = [con_te_di.get(cv) for cv in sorted(conv)]
            if conv and all(v is not None for v in valori):

                r.con_te = "si" if con_gemello or "si" in valori else unisci_con_te(valori)
            else:
                r.con_te = con_te_riunione(r.catture, sorted(vicine), lette, con_gemello)
        conta[f"riunioni_con_te_{r.con_te or 'non_si_sa'}"] += 1
        if r.fonte == "email":
            if all(getattr(c, "stato_fonte", "") == STATO_AVVISO for c in r.catture):
                r.senza_episodio = "avviso"
            elif any(S.fonte_di(v) != "email" for v in vicine):
                r.senza_episodio = "riassunto_unito"
    return LetturaRiunioni(riunioni, fonti_lette, gem, coppie_legate)


def senza_te_di(riunioni: Iterable[Riunione]) -> set[tuple[str, str]]:
    ""
    fuori: set[tuple[str, str]] = set()
    for r in riunioni:
        if r.con_te == "no":
            for rec in (r.record_kb, *r.altri_record):
                fuori.add((FONTI[r.fonte][1], rec))
    return fuori





def correggi_senza_te(
    radice: Path | None = None, apply: bool = False, ricevuta: Path | None = None
) -> dict:
    ""



    r0 = Path(radice) if radice else DATA_ROOT
    if apply and ricevuta is None:
        raise ValueError(
            "writing needs the receipt (--ricevuta), from which --ripristina goes back"
        )
    conta: Counter = Counter()
    lr = leggi_riunioni(r0, episodi_esistenti(r0), conta)
    senza = senza_te_di(lr.riunioni)
    for r in lr.riunioni:
        if r.con_te == "no":
            for canale in sorted({c.canale or c.fonte for c in r.catture}):
                conta[f"riunioni_senza_proprietario_{canale}"] += 1
    adesso = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    piano: list[dict] = []
    cartella = S.percorso("kb_persone", r0)
    for f in sorted(cartella.iterdir()) if cartella.is_dir() else []:
        if not f.name.endswith(".json") or f.name.startswith("_"):
            continue
        try:
            testo = f.read_text(encoding="utf-8")
            if not nomina_fatti_miei(testo):
                continue
            d = json.loads(testo)
        except (OSError, ValueError):
            conta["schede_illeggibili"] += 1
            continue
        for n, fatto in enumerate(d.get("facts") or []):
            k = _chiave_mia(fatto)
            if k is None or k not in senza:
                continue
            if k[0] not in lr.fonti_lette:
                conta["fatti_di_fonti_non_lette"] += 1
                continue
            prima = float(fatto.get("confidence") or 0)
            if prima <= FORZA_RITIRATA:
                conta["fatti_gia_a_0_3"] += 1
                continue
            conta[f"fatti_da_abbassare_da_{prima:g}"] += 1
            piano.append(
                {
                    "file": f.name,
                    "scheda": d.get("entity_id") or "",
                    "fact_id": fatto.get("fact_id") or "",
                    "posizione": n,
                    "source_file": (fatto.get("source") or {}).get("source_file") or "",
                    "record_id": k[1],
                    "forza_prima": prima,
                    "forza_dopo": FORZA_RITIRATA,
                    "motivo": MOTIVO_SENZA_TE,
                    "quando": adesso,
                    "scritto": apply,
                }
            )
    conta["fatti_da_abbassare"] = len(piano)
    conta["schede_da_toccare"] = len({p["file"] for p in piano})
    conta["riunioni_con_fatti_da_abbassare"] = len({p["record_id"] for p in piano})
    if ricevuta is not None:
        ricevuta.parent.mkdir(parents=True, exist_ok=True)
        from sbk_config import safe_write_text

        safe_write_text(
            ricevuta, "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in piano), fsync=True
        )
    if apply:
        per_file: dict[str, list[dict]] = {}
        for p in piano:
            per_file.setdefault(p["file"], []).append(p)
        for nome, righe in sorted(per_file.items()):
            f = cartella / nome
            d = json.loads(f.read_text(encoding="utf-8"))
            fatti = d.get("facts") or []
            for p in righe:
                fatto = _trova_fatto(fatti, p)
                if fatto is None or float(fatto.get("confidence") or 0) != p["forza_prima"]:
                    conta["fatti_cambiati_nel_frattempo"] += 1
                    continue
                fatto["confidence"] = FORZA_RITIRATA
                fatto[CAMPO_MOTIVO] = MOTIVO_SENZA_TE
                conta["fatti_abbassati"] += 1
            if _scrivi_scheda(f, d):
                conta["file_dei_fatti_rettificati"] += 1
            conta["schede_scritte"] += 1
    return dict(sorted(conta.items()))


def _trova_fatto(fatti: list[dict], p: dict) -> dict | None:
    ""
    if p.get("fact_id"):
        return next((x for x in fatti if x.get("fact_id") == p["fact_id"]), None)
    n = p.get("posizione")
    if isinstance(n, int) and 0 <= n < len(fatti):
        x = fatti[n]
        src = x.get("source") or {}
        if src.get("source_file") == p.get("source_file") and str(
            src.get("record_id") or ""
        ) == p.get("record_id"):
            return x
    return None


def ripristina(ricevuta: Path, radice: Path | None = None, apply: bool = False) -> dict:
    ""

    r0 = Path(radice) if radice else DATA_ROOT
    conta: Counter = Counter()
    per_file: dict[str, list[dict]] = {}
    for riga in ricevuta.read_text(encoding="utf-8").splitlines():
        if riga.strip():
            p = json.loads(riga)
            per_file.setdefault(p["file"], []).append(p)
    cartella = S.percorso("kb_persone", r0)
    for nome, righe in sorted(per_file.items()):
        f = cartella / nome
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            conta["schede_illeggibili"] += len(righe)
            continue
        cambiati = 0
        for p in righe:
            fatto = _trova_fatto(d.get("facts") or [], p)
            if (
                fatto is None
                or float(fatto.get("confidence") or 0) != p["forza_dopo"]
                or fatto.get(CAMPO_MOTIVO) != p["motivo"]
            ):
                conta["fatti_cambiati_dopo_la_correzione"] += 1
                continue
            fatto["confidence"] = p["forza_prima"]
            del fatto[CAMPO_MOTIVO]
            cambiati += 1
        conta["fatti_da_rimettere"] += cambiati
        if cambiati and apply:
            _scrivi_scheda(f, d)
            conta["schede_scritte"] += 1
    return dict(sorted(conta.items()))





def run(
    apply: bool,
    radice: Path | None = None,
    scrivi_fatti: Callable[[list[Fact]], dict] | None = None,
) -> dict:
    ""

    r0 = Path(radice) if radice else DATA_ROOT
    conta: Counter = Counter()
    schede = leggi_schede(r0)
    from audio import au_identita

    ident = au_identita.Identita(r0, una_parola_solo_alias=True)
    ris = Risolutore(ident)
    conta["risposte_di_owner_sull_identita"] = int(ident.registro.get("vive") or 0)
    nomi_kb = ident.nomi_kb
    owner_pid = ident.risolvi(NOME_OWNER).get("persona_id") or None
    if not owner_pid:

        conta["chi_registra_senza_scheda"] += 1
    esistenti = episodi_esistenti(r0)
    lr = leggi_riunioni(r0, esistenti, conta)
    riunioni, fonti_lette, gem, coppie_legate = (
        lr.riunioni,
        lr.fonti_lette,
        lr.gemelli,
        lr.coppie_legate,
    )


    parlano: dict[int, dict[str, str]] = {}
    presenti: dict[int, dict[str, str]] = {}
    for i, r in enumerate(riunioni):
        pa: dict[str, str] = {}
        for n in r.parlanti:
            pid, da = ris.risolvi(n, r.email_di.get(norm(n), ""))
            if not pid:
                conta[f"nomi_saltati_{da}"] += 1
                continue
            if pid not in pa or FORZA[da] > FORZA[pa[pid]]:
                pa[pid] = da
        pr: dict[str, str] = {}
        for p in r.presenti:
            pid, da = ris.risolvi(p.nome, p.email)
            if not pid:
                conta[f"presenti_saltati_{da}"] += 1
                continue
            if pid not in pa:
                pr[pid] = da
        parlano[i], presenti[i] = pa, pr
    sicuri = {i: {p: d for p, d in pa.items() if p != owner_pid} for i, pa in parlano.items()}


    fatti_di: dict[int, dict[str, str]] = {}
    for i, r in enumerate(riunioni):
        fid_gemelli = set()
        for k in r.chiavi_gemelli:
            fid_gemelli |= gem.get(k, set())
        if fid_gemelli:
            conta["riunioni_con_gemello_plaud"] += 1
        if r.fonte in TIPI_SENZA_FATTI:
            fatti_di[i] = {}
            continue
        if r.con_te == "no":

            conta["riunioni_senza_proprietario"] += 1
            conta["incontri_senza_proprietario"] += len(sicuri[i])
            fatti_di[i] = {}
            continue
        resto = {}
        for pid, da in sicuri[i].items():
            if any((fid, pid) in schede.plaud_sicuri for fid in fid_gemelli):
                conta["incontri_gia_dal_plaud"] += 1
                continue
            resto[pid] = da
        fatti_di[i] = resto
    if coppie_legate is None:
        conta["legami_assenti"] += 1
        conta["forse_doppi_tactiq_attio"] = _forse_doppi(riunioni, sicuri)
    else:
        di_cattura = {c.id: i for i, r in enumerate(riunioni) for c in r.catture}
        catture = {c.id: c for r in riunioni for c in r.catture}
        for a, b in coppie_legate:
            if a not in di_cattura or b not in di_cattura or di_cattura[a] == di_cattura[b]:
                continue
            princ = S.principale_fra([catture[a], catture[b]]).id
            ip, im = di_cattura[princ], di_cattura[b if princ == a else a]
            conta["riunioni_legate_nella_zona"] += 1
            for pid in list(fatti_di[im]):
                if pid in sicuri[ip]:
                    del fatti_di[im][pid]
                    conta["incontri_gia_dalla_principale"] += 1







    nuovi_di: dict[str, list[dict]] = {}
    for i, r in enumerate(riunioni):
        st, base, parola = FONTI[r.fonte]
        valore = valore_incontro(r.data, parola, r.titolo)
        for pid, da in fatti_di[i].items():
            nuovi_di.setdefault(pid, []).append(
                {
                    "attribute": "relationship.meeting",
                    "value": valore,
                    "confidence": FORZA[da],
                    "source": {
                        "source_type": st,
                        "source_file": f"{base} ({da})",
                        "record_id": r.record_kb,
                    },
                }
            )
    da_guardare = set(nuovi_di) | (
        {p for i in parlano for p in (*parlano[i], *presenti[i])} & schede.senza_classe
    )
    fuori: dict[str, str] = {}




    con_doppioni: dict[str, int] = {}
    if da_guardare:
        classifica, e_organizzazione, regole_nome = classificatore()
        for pid in sorted(da_guardare):
            if pid == owner_pid:
                continue
            if e_organizzazione(pid):
                fuori[pid] = "organizzazione"
                continue
            f = schede.file_di.get(pid)
            try:
                d = json.loads(f.read_text(encoding="utf-8")) if f else None
            except (OSError, ValueError):
                d = None
            if d is None:
                continue
            classe = classe_dopo(d, nuovi_di.get(pid, []), classifica, regole_nome)
            if classe and classe != CLASSE_PERSONA:
                fuori[pid] = classe
            elif pid in nuovi_di and (n := doppioni_per_chiave(d)):
                con_doppioni[pid] = n
    if con_doppioni:
        conta["schede_con_doppioni"] = len(con_doppioni)
        conta["doppioni_gia_nelle_schede"] = sum(con_doppioni.values())
        log.info(
            "cards that receive a meeting and already have duplicate facts by key (they are written, the writer keeps them): %s",
            ", ".join(sorted(con_doppioni)),
        )
    for pid, classe in sorted(fuori.items()):
        conta[f"schede_fuori_per_classe_{classe}"] += 1
        conta["fatti_non_scritti_per_classe"] += len(nuovi_di.get(pid, []))
    if fuori:
        for i in parlano:
            for tab in (parlano[i], presenti[i], sicuri[i], fatti_di[i]):
                for pid in [p for p in tab if p in fuori]:
                    del tab[pid]


    adesso = dt.datetime.now(dt.UTC).isoformat()
    coppie_sicure: dict[tuple[str, str], str] = {}
    fatti: list[Fact] = []
    for i, r in enumerate(riunioni):
        st, base, parola = FONTI[r.fonte]
        if r.senza_episodio:

            conta[f"senza_episodio_{r.senza_episodio}"] += 1
            continue
        eid = episode_id_for(st, r.record_kb)
        percorsi = esistenti.get(eid) or []
        if len(percorsi) > 1:
            conta["episodi_in_piu_cartelle"] += 1



        radice_ep = S.percorso("kb_episodi", r0)
        cartelle = {eid: sorted(p.parent.name for p in percorsi)}
        path = percorso_episodio(eid, r.data, radice_ep, cartelle)
        sorgente = (
            path
            if path.exists()
            else next((p for p in copie_episodio(eid, radice_ep, cartelle) if p != path), None)
        )
        parti = [Participant(p, nomi_kb.get(p, ""), "spoke", True) for p in sorted(parlano[i])] + [
            Participant(p, nomi_kb.get(p, ""), "attended", True) for p in sorted(presenti[i])
        ]
        nuovi_p = [participant_to_dict(x) for x in parti]
        if sorgente is not None:
            try:
                ep = json.loads(sorgente.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                conta["episodi_illeggibili"] += 1
                continue
            if sorgente != path:

                if not ep.get("occurred_at"):
                    ep["occurred_at"] = r.inizio or r.data or None
                conta["episodi_spostati"] += 1
                if apply:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    safe_write_json(path, ep, indent=1, ensure_ascii=False)
                    togli_le_altre_copie(eid, path, radice_ep, cartelle)
                    esistenti[eid] = [path]
            elif len(percorsi) > 1:

                conta["doppioni_tolti"] += 1
                if apply:
                    togli_i_doppioni(eid, path, radice_ep, cartelle)
                    esistenti[eid] = [path]
            if ep.get("source_file") == base:

                if nuovi_p != ep.get("participants"):
                    ep["participants"] = nuovi_p
                    conta["episodi_rifatti"] += 1
                    if apply:
                        safe_write_json(path, ep, indent=1, ensure_ascii=False)
                else:
                    conta["episodi_uguali"] += 1
            else:

                gia = {p.get("person_id") for p in ep.get("participants") or []}
                aggiunti = [participant_to_dict(p) for p in parti if p.person_id not in gia]
                if aggiunti:
                    ep.setdefault("participants", []).extend(aggiunti)
                    conta["episodi_completati"] += 1
                    conta["partecipanti_aggiunti"] += len(aggiunti)
                    if apply:
                        safe_write_json(path, ep, indent=1, ensure_ascii=False)
                else:
                    conta["episodi_gia_completi"] += 1
        else:
            try:
                ep_n = make_episode(
                    st, r.record_kb, source_file=base, occurred_at=r.inizio or None, title=r.titolo
                )
            except ValueError:
                conta[f"tipo_episodio_mancante_{st}"] += 1
                continue
            if r.data == "" and r.inizio:
                ep_n.occurred_at = (
                    None
                )
            ep_n.participants = parti
            conta["episodi_nuovi"] += 1
            if not parti:
                conta["episodi_nuovi_senza_nomi"] += 1
            if apply:
                path.parent.mkdir(parents=True, exist_ok=True)
                safe_write_json(path, episode_to_dict(ep_n), indent=1, ensure_ascii=False)
        if not r.data:
            conta["riunioni_senza_data"] += 1
        valore = valore_incontro(r.data, parola, r.titolo)
        for pid, da in sorted(fatti_di[i].items()):


            for rec in (r.record_kb, *r.altri_record):
                chiave_sicura = (rec, pid)
                if (
                    chiave_sicura not in coppie_sicure
                    or FORZA[da] > FORZA[coppie_sicure[chiave_sicura]]
                ):
                    coppie_sicure[chiave_sicura] = da
            fatti.append(
                Fact(
                    fact_id=str(uuid.uuid4()),
                    entity_id=pid,
                    entity_type="person",
                    attribute="relationship.meeting",
                    value=valore,
                    confidence=FORZA[da],
                    valid_from=r.data or None,
                    valid_to=None,
                    created_at=adesso,
                    expired_at=None,
                    source=FactSource(
                        source_type=st,
                        source_file=f"{base} ({da})",
                        record_id=r.record_kb,
                        extracted_at=adesso,
                    ),
                    superseded_by=None,
                )
            )
            conta[f"fatti_{r.fonte}_da_{da}"] += 1
    conta["fatti"] = len(fatti)
    conta["persone"] = len({f.entity_id for f in fatti})
    if apply and fatti:
        stats = (scrivi_fatti or (lambda fs: _write_profiles()(fs, dry_run=False)))(fatti)
        log.info(
            "written to the KB: %s",
            {k: v for k, v in (stats or {}).items() if not isinstance(v, dict)},
        )
    conta.update(
        rettifica(
            schede.con_fatti_miei, coppie_sicure, fonti_lette, apply, senza_te=senza_te_di(riunioni)
        )
    )
    out: dict[str, Any] = dict(sorted(conta.items()))
    if con_doppioni:
        out["schede_con_doppioni_id"] = sorted(con_doppioni)
    return out


@contextlib.contextmanager
def posto(nome: str = "xs-l2-riunioni-incontri"):
    ""






    import sbk_resources as R


    lz = R.Lease(nome, need_frac=max(0.01, PICCO_GIRO * 1.25 / R.total_ram_bytes()))
    if lz.acquire():
        pass
    elif R.pressure().seg_ratio < R.SEG_OK:
        lz.registra(lz.need_frac)
    else:
        yield None
        return
    try:
        yield lz
    finally:
        lz.release()


def main() -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "xs-l2-riunioni-incontri — Tactiq, Attio and Gemini meeting notes into the knowledge base, free: who spoke, who was there.",
        )
    )
    ap.add_argument("--apply", action="store_true", help="writes episodes and facts to the KB")
    ap.add_argument(
        "--correggi-senza-te",
        action="store_true",
        help="only the correction of the meetings already written on meetings without the owner (D87); dry without --apply",
    )
    ap.add_argument(
        "--ricevuta",
        type=Path,
        help="with --correggi-senza-te: the JSONL file of the plan (dry) or of the receipt (with --apply, mandatory)",
    )
    ap.add_argument(
        "--ripristina",
        type=Path,
        metavar="RICEVUTA",
        help="puts the previous strength back on the facts of a receipt; dry without --apply",
    )
    a = ap.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S"
    )
    if a.ripristina is not None:
        r = ripristina(a.ripristina, apply=a.apply)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        if not a.apply:
            print("dry run, nothing written: --apply to write")
        return 0
    if a.correggi_senza_te:
        if a.apply and a.ricevuta is None:
            print("writing needs --ricevuta <file>: from there --ripristina goes back")
            return 2
        from sbk_resources import EXIT_BUSY

        with posto("xs-l2-riunioni-incontri-correzione") as lz:
            if lz is None:
                log.warning("no room in memory and pressure not low: retry later")
                return EXIT_BUSY
            r = correggi_senza_te(apply=a.apply, ricevuta=a.ricevuta)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        if not a.apply:
            print("dry run, nothing written to the KB: --apply to write")
        return 0
    if os.environ.get("SBK_CODA_RUN"):

        r = run(a.apply)
    else:
        from sbk_resources import EXIT_BUSY

        with posto() as lz:
            if lz is None:
                log.warning("no room in memory and pressure not low: retry later")
                return EXIT_BUSY
            r = run(a.apply)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if not a.apply:
        print("dry run, nothing written: --apply to write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
