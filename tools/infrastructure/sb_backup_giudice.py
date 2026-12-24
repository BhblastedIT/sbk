#!/usr/bin/env python3
""



































from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

QUI = Path(__file__).resolve().parent
for _p in (QUI, QUI.parent / "secondbrain", QUI.parent / "jobs"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from sb_forma import coppie  # noqa: E402
from sb_lingua import Coppie, L, scegli  # noqa: E402



GIORNI_DANNO = 8
SERVIZIO = "com.sbk.backup"

CARTELLA = Path(os.environ.get("SB_BACKUP_DEST") or Path.home() / "Backups" / "sbk")

PEZZO_DELLO_STESSO_GIRO = timedelta(seconds=60)

MARGINE_COPIA = timedelta(minutes=5)

GIRO_SENZA_FINE = timedelta(hours=12)

GIRO_APERTO_SENZA_LAUNCHD = timedelta(hours=6)



PROVA_RIUSCITA = "riaperta"
PROVE_FALLITE = ("diversa", "archivio_rotto", "chiave_sbagliata", "non_riuscita")
PROVA_CHIAVE_ILLEGGIBILE = "chiave_illeggibile"
SUFFISSO_PROVA = ".prova.json"

STATI = ("a_posto", "in_corso", "nota_nostra", "serve_te", "danno")


MOTIVI_SORGENTI = ("prova_sorgenti", "sorgenti_incomplete", "sorgenti_mancanti")










GIORNI_L3 = 25




L3_NEL_GIRO_DAL = datetime.fromisoformat("1970-01-01T00:00:00+00:00")



GIRO_EXTRA = timedelta(hours=48)

MOTIVI_EXTRA = ("prova_extra", "extra_incompleti", "extra_mancanti")


KEEP_DEL_GIRO = {"l1": 2, "l2": 2, "l3": 1}



MIN_FREE_RATIO = 0.8
MIN_FREE_ABS_BYTES = 20 * 1024**3
MIN_FREE_PERCENT = 0.03

SALUTE = {
    "a_posto": "ok",
    "in_corso": "neutra",
    "nota_nostra": "ok",
    "serve_te": "attenzione",
    "danno": "errore",
}

_RE_SPAZIO = re.compile(r"([\d.]+) GiB free, guard needs ([\d.]+) GiB")


_RE_CONTATI = re.compile(
    r"counting [\d.]+ GiB of archives with the yes that the rotation removes, archives (l\d(?:-drive)?)"
)
_RE_COPIA = re.compile(r"^L(\d)(-drive)?: ")
_PROVA = "prova a campione di "

_MESI: Coppie = {"voci": coppie("mesi")}
_MESI_IT = scegli(_MESI, "it")["voci"]
_MESI_EN = scegli(_MESI, "en")["voci"]
_GIORNI: Coppie = {"voci": coppie("giorni")}
_GIORNI_IT = scegli(_GIORNI, "it")["voci"]
_GIORNI_EN = scegli(_GIORNI, "en")["voci"]


def _protetti() -> frozenset[str]:
    ""
    try:
        import sb_livelli

        return frozenset(sb_livelli.PROTETTI)


    except Exception:  # noqa: BLE001
        legale = "legal"
        return frozenset(
            {
                "knowledge",
                "docs",
                "whatsapp",
                "clinical",
                legale,
                "attio",
                "slack",
                "docusign",
            }
        )





@dataclass
class Copia:
    nome: str
    tipo: str
    quando: datetime
    verificato: bool
    radici_vuote: list[str] = field(default_factory=list)
    illeggibili: int = 0
    prova: str | None = None
    prova_quando: datetime | None = None
    protette_vuote: list[str] = field(default_factory=list)


    progetti_fuori: int = 0


    progetti_pezzi_fuori: int = 0


    in_attesa: list[str] = field(default_factory=list)


    ferma: str = ""



    ferma_anche_col_si: str = ""


    byte: int = 0
    grezzi: int = 0


    sparite: bool = False

    @property
    def del_necessario(self) -> bool:
        ""
        return self.tipo in ("l1", "completo")

    @property
    def buona(self) -> bool:
        return (
            self.verificato
            and not self.protette_vuote
            and (self.prova is None or self.prova not in PROVE_FALLITE)
        )

    @property
    def riaperta(self) -> bool:
        return self.prova == PROVA_RIUSCITA

    @property
    def note(self) -> set[str]:
        ""
        out = {f"cartella:{r}" for r in self.radici_vuote if r not in self.protette_vuote}
        if self.illeggibili:
            out.add("illeggibili")
        if self.progetti_fuori or self.progetti_pezzi_fuori:
            out.add("progetti")
        return out


def _ora(s: str | None) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(s or ""))
    except ValueError:
        return None
    return t if t.tzinfo else t.astimezone()


def _tipo(nome: str, d: dict) -> str | None:
    if "livello" in d:
        drive = bool(d.get("per_drive")) or "-drive-" in nome
        return f"l{d['livello']}" + ("-drive" if drive else "")
    return "completo" if "-full-" in nome else None


def prove_dal_registro(eventi: list[dict]) -> dict[str, tuple[str, datetime]]:
    ""
    out: dict[str, tuple[str, datetime]] = {}
    for e in eventi:
        d = e.get("detail") or ""
        if e.get("phase") != "end" or not d.startswith(_PROVA):
            continue
        nome = d[len(_PROVA) :].split()[0].split(";")[0].rstrip(":")
        quando = _ora(e.get("at"))
        if quando is None:
            continue
        esito = PROVA_RIUSCITA if e.get("outcome") == "ok" else "non_riuscita"

        for v in (*PROVE_FALLITE, PROVA_CHIAVE_ILLEGGIBILE, "non_provata"):
            if d.endswith(f": {v}"):
                esito = v
        if nome not in out or quando > out[nome][1]:
            out[nome] = (esito, quando)
    return out


def _progetti_fuori(p) -> int:
    ""

    if not isinstance(p, dict):
        return 0
    try:
        n = int(p.get("bundle_non_riusciti") or 0) + int(p.get("non_letti") or 0)
    except (TypeError, ValueError):
        n = 1
    return n + (1 if p.get("errore") else 0)


def _progetti_pezzi_fuori(p) -> int:
    ""

    if not isinstance(p, dict):
        return 0
    try:
        return int(p.get("stash_non_letti") or 0) + int(p.get("file_non_letti") or 0)
    except (TypeError, ValueError):
        return 1




FILE_SI = (
    Path(os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data")
    / "state"
    / "backup"
    / "cancellazioni-approvate.json"
)


def si_registrati(file: Path | None = None) -> frozenset[str]:
    ""

    try:
        d = json.loads((file or FILE_SI).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return frozenset()
    voci = d.get("ok_owner") if isinstance(d, dict) else None
    if not isinstance(voci, dict):
        return frozenset()
    return frozenset(
        str(n)
        for n, v in voci.items()
        if isinstance(v, dict)
        and str(v.get("giorno") or "").strip()
        and str(v.get("dove") or "").strip()
    )


def in_attesa_del_si(copie: list[Copia], si: frozenset[str] = frozenset()) -> list[str]:
    ""


    sul_disco = {c.nome for c in copie}
    ultime: dict[str, Copia] = {}
    for c in sorted(copie, key=lambda c: c.quando):
        ultime[c.tipo] = c
    return sorted(
        {n for c in ultime.values() for n in c.in_attesa if n in sul_disco and n not in si}
    )


def rotazioni_ferme(copie: list[Copia], si: frozenset[str] = frozenset()) -> dict[str, bool]:
    ""



    sul_disco = {c.nome for c in copie}
    per_tipo: dict[str, list[Copia]] = {}
    for c in sorted(copie, key=lambda c: c.quando):
        per_tipo.setdefault(c.tipo, []).append(c)
    out: dict[str, bool] = {}
    for tipo, lista in per_tipo.items():
        ultima = lista[-1]
        if ultima.ferma and ultima.ferma in sul_disco and ultima.ferma not in si:
            out[tipo] = len(lista) > 1 and bool(lista[-2].ferma)
    return out


def ferme_col_si(copie: list[Copia], si: frozenset[str]) -> dict[str, str]:
    ""


    sul_disco = {c.nome for c in copie}
    ultime: dict[str, Copia] = {}
    for c in sorted(copie, key=lambda c: c.quando):
        ultime[c.tipo] = c
    return {
        tipo: c.ferma
        for tipo, c in ultime.items()
        if c.ferma and c.ferma in sul_disco and c.ferma in si and not c.ferma_anche_col_si
    }


def ferme_anche_col_si(copie: list[Copia], si: frozenset[str]) -> dict[str, Copia]:
    ""


    sul_disco = {c.nome for c in copie}
    ultime: dict[str, Copia] = {}
    for c in sorted(copie, key=lambda c: c.quando):
        ultime[c.tipo] = c
    return {
        tipo: c
        for tipo, c in ultime.items()
        if c.ferma and c.ferma in sul_disco and c.ferma in si and c.ferma_anche_col_si
    }


def tenute_dalla_rotazione(copie: list[Copia], si: frozenset[str]) -> list[str]:
    ""

    return (
        in_attesa_del_si(copie, si)
        + _archivi_fermi(copie, rotazioni_ferme(copie, si))
        + sorted(ferme_col_si(copie, si).values())
        + sorted(c.ferma for c in ferme_anche_col_si(copie, si).values())
    )


def _ferma_altrove(lista: list[Copia], si: frozenset[str]) -> list[str]:
    ""






    girate = [c for c in lista if c.verificato and not c.protette_vuote]
    if not girate:
        return []
    nomi = {c.nome for c in lista}
    ultima = girate[-1]
    tenuti = ([ultima.ferma] if ultima.ferma else []) + list(ultima.in_attesa)
    fermi = {n for n in tenuti if n in nomi and n not in si}
    if ultima.ferma and ultima.ferma_anche_col_si and ultima.ferma in nomi:
        fermi.add(ultima.ferma)
    return sorted(fermi)


def da_togliere_col_si(copie: list[Copia], tipo: str, si: frozenset[str]) -> list[Copia]:
    ""




    keep = KEEP_DEL_GIRO.get(tipo)
    if not keep or not si:
        return []
    lista = sorted((c for c in copie if c.tipo == tipo), key=lambda c: c.quando)
    if _ferma_altrove(lista, si):
        return []
    return [c for c in lista[: max(len(lista) + 1 - keep, 0)] if c.nome in si]


def spazio_richiesto(totale: int, stima: int) -> int:
    ""

    return stima + max(
        int(stima * MIN_FREE_RATIO), MIN_FREE_ABS_BYTES, int(totale * MIN_FREE_PERCENT)
    )


def spazio_richiesto_col_si(totale: int, stima: int, liberabili: int) -> int:
    ""


    serve = spazio_richiesto(totale, stima)
    if liberabili <= 0:
        return serve
    return max(serve - liberabili, stima + max(MIN_FREE_ABS_BYTES, int(totale * MIN_FREE_PERCENT)))


def copie_in_piu(copie: list[Copia], tenute: list[str] = ()) -> dict[str, list[Copia]]:
    ""


    per_tipo: dict[str, list[Copia]] = {}
    for c in sorted(copie, key=lambda c: c.quando):
        per_tipo.setdefault(c.tipo, []).append(c)
    nomi = set(tenute)
    out: dict[str, list[Copia]] = {}
    for tipo, lista in per_tipo.items():
        keep = KEEP_DEL_GIRO.get(tipo)
        oltre = lista[: max(len(lista) - keep, 0)] if keep else []
        scelte = {c.nome for c in oltre} | {c.nome for c in lista if c.nome in nomi}
        if scelte:
            out[tipo] = [c for c in lista if c.nome in scelte]
    return out


def spazio_per_gli_extra(
    copie: list[Copia], libero: int | None, totale: int | None, si: frozenset[str] = frozenset()
) -> tuple[bool, int, int]:
    ""





    extra = [c for c in copie if c.tipo == "l3" and c.grezzi > 0]
    if not extra or libero is None or totale is None:
        return False, 0, libero or 0
    stima = max(c.grezzi for c in extra)
    liberabili = sum(c.byte for c in da_togliere_col_si(copie, "l3", si))
    serve = spazio_richiesto_col_si(totale, stima, liberabili)
    return libero < serve, serve, libero


def rifiutati_contando(g: dict | None) -> set[str]:
    ""

    out: set[str] = set()
    for p in (g or {}).get("pezzi") or []:
        m = _RE_CONTATI.search(p.get("dettaglio") or "") if p.get("tipo") == "spazio" else None
        if m:
            out.add(m.group(1))
    return out


def col_si_a_mano(
    copie: list[Copia], si: frozenset[str], stretto: bool, rifiutati: set[str] = frozenset()
) -> set[str]:
    ""



    return {t for t in ferme_col_si(copie, si) if (t == "l3" and stretto) or t in rifiutati}



META_COL_SI = 0.5


def perche_non_basta(nuova: Copia, vecchia: Copia | None) -> str:
    ""



    if not nuova.verificato:
        return "non_verificata"
    if nuova.illeggibili:
        return "illeggibili"
    if nuova.radici_vuote:
        return "cartelle"
    if nuova.sparite:
        return "sparite"
    if nuova.grezzi <= 0 or (
        vecchia is not None and vecchia.grezzi and nuova.grezzi < vecchia.grezzi * META_COL_SI
    ):
        return "piccola"
    return ""


def vecchie_uniche(copie: list[Copia], si: frozenset[str], tipi) -> dict[str, dict]:
    ""





    col_si = ferme_col_si(copie, si)
    per_nome = {c.nome: c for c in copie}
    out: dict[str, dict] = {}
    for t in tipi:
        vecchia = per_nome.get(col_si.get(t, ""))
        if vecchia is None:
            continue
        dopo = sorted(
            (c for c in copie if c.tipo == t and c.quando > vecchia.quando), key=lambda c: c.quando
        )
        if not dopo or not perche_non_basta(dopo[-1], vecchia):
            continue
        nuove = [(c.nome, p) for c in dopo if (p := perche_non_basta(c, vecchia))]
        out[t] = {"vecchia": vecchia.nome, "nuove": nuove, "unica": len(nuove) == len(dopo)}
    return out


def _archivi_fermi(copie: list[Copia], ferme: dict[str, bool]) -> list[str]:
    ""
    ultime: dict[str, Copia] = {}
    for c in sorted(copie, key=lambda c: c.quando):
        ultime[c.tipo] = c
    return [ultime[t].ferma for t in ferme if t in ultime and ultime[t].ferma]


def _disco(
    cartella: Path, libero_oggi: float | None, disco: tuple[int, int] | None
) -> tuple[int | None, int | None]:
    ""

    if disco is not None:
        return int(disco[0]), int(disco[1])
    try:
        u = shutil.disk_usage(cartella if cartella.exists() else Path.home())
    except OSError:
        return (int(libero_oggi * 1e9) if libero_oggi is not None else None), None
    return (int(libero_oggi * 1e9) if libero_oggi is not None else u.free), u.total


def _archivio_fermo(v) -> str:
    ""
    if isinstance(v, dict):
        return str(v.get("archivio") or "")
    return ""


def _anche_col_si_di(v) -> str:
    ""
    if isinstance(v, dict) and v.get("archivio"):
        return str(v.get("anche_col_si") or "")
    return ""


def leggi_copie(cartella: Path = CARTELLA, eventi: list[dict] | None = None) -> list[Copia]:
    ""

    dal_registro = prove_dal_registro(eventi or [])
    protetti = _protetti()
    out: list[Copia] = []
    for m in sorted(cartella.glob("sbk-*.manifest.json")) if cartella.exists() else []:
        try:
            d = json.loads(m.read_text(encoding="utf-8"))
            quando = _ora(d["timestamp"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        nome = m.name.removesuffix(".manifest.json")
        tipo = _tipo(nome, d)
        try:
            byte = (cartella / nome).stat().st_size
        except OSError:
            byte = 0
        try:
            grezzi = int((d.get("totals") or {}).get("bytes") or 0)
        except (TypeError, ValueError, AttributeError):
            grezzi = 0
        if tipo is None or quando is None:
            continue
        vuote = [str(r) for r in d.get("radici_vuote") or []]
        prova, prova_quando = None, None
        try:
            p = json.loads((cartella / (nome + SUFFISSO_PROVA)).read_text(encoding="utf-8"))
            prova, prova_quando = str(p.get("esito") or "") or None, _ora(p.get("quando"))
        except (OSError, ValueError, TypeError, AttributeError):
            if nome in dal_registro:
                prova, prova_quando = dal_registro[nome]
        out.append(
            Copia(
                nome=nome,
                tipo=tipo,
                quando=quando,
                verificato=d.get("verificato") is not False,
                radici_vuote=vuote,
                illeggibili=int((d.get("totals") or {}).get("unreadable") or 0),
                prova=prova,
                prova_quando=prova_quando,
                protette_vuote=sorted(r for r in vuote if r in protetti),
                progetti_fuori=_progetti_fuori(d.get("progetti")),
                progetti_pezzi_fuori=_progetti_pezzi_fuori(d.get("progetti")),
                in_attesa=[str(n) for n in d.get("rotazione_in_attesa") or [] if n],
                ferma=_archivio_fermo(d.get("rotazione_ferma")),
                ferma_anche_col_si=_anche_col_si_di(d.get("rotazione_ferma")),
                byte=byte,
                grezzi=grezzi,
                sparite=bool(d.get("radici_sparite_nel_giro")),
            )
        )
    return sorted(out, key=lambda c: c.quando)


def l3_dovuto(copie: list[Copia], adesso: datetime) -> bool:
    ""


    buone = [c for c in copie if c.tipo == "l3" and c.buona and c.quando <= adesso]
    return not buone or adesso - buone[-1].quando > timedelta(days=GIORNI_L3)


def livelli_del_giro(copie: list[Copia], adesso: datetime) -> list[int]:
    ""
    return [1, 2, 3] if l3_dovuto(copie, adesso) else [1, 2]


def copia_buona_dal_manifest(manifest: dict) -> bool:
    ""

    protetti = _protetti()
    vuote = [str(r) for r in manifest.get("radici_vuote") or []]
    return manifest.get("verificato") is not False and not any(r in protetti for r in vuote)





def _a_mano(e: dict) -> bool:
    d = e.get("detail") or ""
    return "[manuale]" in d or d == "dry run"


def _tipo_pezzo(dettaglio: str, esito: str | None) -> str:
    if dettaglio.startswith(_PROVA):
        return "prova"
    if "not enough free disk" in dettaglio:
        return "spazio"
    if dettaglio.startswith("chiave") or "SegretoNonLeggibile" in dettaglio:
        return "chiave"
    if _RE_COPIA.match(dettaglio):
        return "copia"
    if esito in ("ok", "nothing", "skipped"):
        return "altro"
    return "errore"


def giri(eventi: list[dict]) -> list[dict]:
    ""


    righe = sorted(
        (e for e in eventi if e.get("job", SERVIZIO) == SERVIZIO and _ora(e.get("at"))),
        key=lambda e: _ora(e.get("at")),
    )
    tenuti: list[dict] = []
    for e in righe:
        if e.get("phase") == "end" and _a_mano(e):
            for i in range(len(tenuti) - 1, -1, -1):
                if tenuti[i].get("phase") == "start":
                    del tenuti[i]
                    break
                if tenuti[i].get("phase") == "end":
                    break
            continue
        if not _a_mano(e):
            tenuti.append(e)
    out: list[dict] = []
    ultimo_t: datetime | None = None
    for e in tenuti:
        t = _ora(e.get("at"))
        if e.get("phase") == "start":


            lontano = ultimo_t is None or t - ultimo_t > PEZZO_DELLO_STESSO_GIRO
            nuovo = (
                not out or (lontano and not out[-1]["aperto"]) or (t - ultimo_t > GIRO_SENZA_FINE)
            )
            if nuovo:
                out.append({"inizio": t, "fine": None, "aperto": True, "pezzi": []})
            out[-1]["aperto"] = True
            out[-1]["pezzi"].append(
                {"inizio": t, "fine": None, "esito": None, "dettaglio": "", "tipo": None}
            )
            ultimo_t = t
        elif e.get("phase") == "end" and out:
            pezzo = next((p for p in reversed(out[-1]["pezzi"]) if p["fine"] is None), None)
            if pezzo is None:
                continue
            d = e.get("detail") or ""
            pezzo.update(
                fine=t, esito=e.get("outcome"), dettaglio=d, tipo=_tipo_pezzo(d, e.get("outcome"))
            )
            out[-1]["fine"] = t
            out[-1]["aperto"] = any(p["fine"] is None for p in out[-1]["pezzi"])
            ultimo_t = t
    return out


def leggi_eventi(mesi: int = 3) -> list[dict]:
    ""
    try:
        import jb_model

        return [e for e in jb_model.read_events(months=mesi) if e.get("job") == SERVIZIO]

    except Exception:  # noqa: BLE001
        return []





def _locale(t: datetime, adesso: datetime) -> datetime:
    return t.astimezone(adesso.tzinfo) if adesso.tzinfo else t.astimezone()


def _data_it(t: datetime, adesso: datetime) -> str:
    t = _locale(t, adesso)
    anno = f" {t.year}" if t.year != adesso.year else ""
    return f"{t.day} {_MESI_IT[t.month - 1]}{anno}"


def _data_en(t: datetime, adesso: datetime) -> str:
    t = _locale(t, adesso)
    anno = f" {t.year}" if t.year != adesso.year else ""
    return f"{_MESI_EN[t.month - 1]} {t.day}{anno}"


def _del(t: datetime, adesso: datetime) -> str:
    ""
    d = _data_it(t, adesso)
    return L(
        ("dell'" if d.split()[0] in ("1", "8", "11") else "del ") + d, "from " + _data_en(t, adesso)
    )


def _il(t: datetime, adesso: datetime) -> str:
    ""
    d = _data_it(t, adesso)
    return L(("l'" if d.split()[0] in ("1", "8", "11") else "il ") + d, "on " + _data_en(t, adesso))


def _ora_detta(t: datetime, adesso: datetime) -> str:
    ""
    t = _locale(t, adesso)
    return f"{t.hour}.{t.minute:02d}"


def _giro_detto(g: dict, adesso: datetime) -> str:
    ""
    t = _locale(g["inizio"], adesso)
    return L(
        f"Il giro di {_GIORNI_IT[t.weekday()]} {_data_it(t, adesso)}",
        f"The run of {_GIORNI_EN[t.weekday()]} {_data_en(t, adesso)}",
    )


def _spazio(g: dict | None, cartella: Path, adesso: datetime, libero_oggi: float | None) -> str:
    ""
    if not g:
        return ""
    for p in g["pezzi"]:
        m = _RE_SPAZIO.search(p["dettaglio"] or "")
        if not m:
            continue

        libero, serve = (float(m.group(i)) * 1024**3 / 1e9 for i in (1, 2))
        if libero_oggi is None:
            try:
                libero_oggi = (
                    shutil.disk_usage(cartella if cartella.exists() else Path.home()).free / 1e9
                )
            except OSError:
                libero_oggi = None
        oggi = (
            L(f", oggi ne restano {libero_oggi:.0f}", f", {libero_oggi:.0f} left today")
            if libero_oggi is not None
            else ""
        )
        quando = p["fine"] or g["inizio"]
        il = _il(quando, adesso)
        return L(
            f" {il[:1].upper()}{il[1:]} servivano {serve:.0f} GB liberi e ce n'erano {libero:.0f}{oggi}.",
            f" {il[:1].upper()}{il[1:]} {serve:.0f} GB free were needed and there were {libero:.0f}{oggi}.",
        )
    return ""


def _sorgenti_di(c: Copia | None, copie: list[Copia]) -> Copia | None:
    ""

    if c is None:
        return None
    l2 = [x for x in copie if x.tipo == "l2" and c.quando <= x.quando <= c.quando + GIRO_SENZA_FINE]
    return l2[-1] if l2 else None


def _extra_di(c: Copia | None, copie: list[Copia]) -> Copia | None:
    ""
    if c is None:
        return None
    l3 = [x for x in copie if x.tipo == "l3" and c.quando <= x.quando <= c.quando + GIRO_EXTRA]
    return l3[-1] if l3 else None


def _note_di(c: Copia, copie: list[Copia]) -> set[str]:
    ""
    s = _sorgenti_di(c, copie)
    x = _extra_di(c, copie)
    return (
        c.note
        | ({f"sorgenti:{n}" for n in s.note} if s else set())
        | ({f"extra:{n}" for n in x.note} if x else set())
    )


def _nota_extra(extra: Copia | None) -> list[str]:
    ""
    parti = []
    cartelle = [n for n in (extra.note if extra else ()) if n.startswith("cartella:")]
    if len(cartelle) == 1:
        parti.append(
            L(
                "una cartella di lavoro è rimasta fuori dalla copia degli extra",
                "a working folder was left out of the copy of the extras",
            )
        )
    elif cartelle:
        parti.append(
            L(
                f"{len(cartelle)} cartelle di lavoro sono rimaste fuori dalla copia degli extra",
                f"{len(cartelle)} working folders were left out of the copy of the extras",
            )
        )
    n = extra.illeggibili if extra else 0
    if n == 1:
        parti.append(
            L(
                "nella copia degli extra un file non si è potuto leggere",
                "in the copy of the extras one file could not be read",
            )
        )
    elif n:
        parti.append(
            L(
                f"nella copia degli extra {n} file non si sono potuti leggere",
                f"in the copy of the extras {n} files could not be read",
            )
        )
    return parti


def _nota_detta(c: Copia, sorgenti: Copia | None = None, extra: Copia | None = None) -> str:
    parti = []
    cartelle = [n for n in c.note if n.startswith("cartella:")]
    if len(cartelle) == 1:
        parti.append(L("una cartella di lavoro è rimasta fuori", "a working folder was left out"))
    elif cartelle:
        parti.append(
            L(
                f"{len(cartelle)} cartelle di lavoro sono rimaste fuori",
                f"{len(cartelle)} working folders were left out",
            )
        )
    if c.illeggibili == 1:
        parti.append(L("un file non si è potuto leggere", "one file could not be read"))
    elif c.illeggibili:
        parti.append(
            L(
                f"{c.illeggibili} file non si sono potuti leggere",
                f"{c.illeggibili} files could not be read",
            )
        )
    if c.progetti_fuori == 1:
        parti.append(
            L(
                "un repo di un altro progetto non è entrato nella copia",
                "one repository of another project did not get into the copy",
            )
        )
    elif c.progetti_fuori:
        parti.append(
            L(
                f"{c.progetti_fuori} repo di altri progetti non sono entrati nella copia",
                f"{c.progetti_fuori} repositories of other projects did not get into the copy",
            )
        )
    if c.progetti_pezzi_fuori == 1:
        parti.append(
            L(
                "un pezzo del lavoro di un altro progetto non è entrato nella copia",
                "one piece of the work of another project did not get into the copy",
            )
        )
    elif c.progetti_pezzi_fuori:
        parti.append(
            L(
                f"{c.progetti_pezzi_fuori} pezzi del lavoro di altri progetti non sono entrati nella copia",
                f"{c.progetti_pezzi_fuori} pieces of the work of other projects did not get into the copy",
            )
        )
    s_cartelle = [n for n in (sorgenti.note if sorgenti else ()) if n.startswith("cartella:")]
    if len(s_cartelle) == 1:
        parti.append(
            L(
                "una cartella di lavoro è rimasta fuori dalla copia delle sorgenti",
                "a working folder was left out of the copy of the sources",
            )
        )
    elif s_cartelle:
        parti.append(
            L(
                f"{len(s_cartelle)} cartelle di lavoro sono rimaste fuori dalla copia delle sorgenti",
                f"{len(s_cartelle)} working folders were left out of the copy of the sources",
            )
        )
    n = sorgenti.illeggibili if sorgenti else 0
    if n == 1:
        parti.append(
            L(
                "nella copia delle sorgenti un file non si è potuto leggere",
                "in the copy of the sources one file could not be read",
            )
        )
    elif n:
        parti.append(
            L(
                f"nella copia delle sorgenti {n} file non si sono potuti leggere",
                f"in the copy of the sources {n} files could not be read",
            )
        )
    parti += _nota_extra(extra)
    return L(" e ", " and ").join(parti)





def _copertura(copie: list[Copia], adesso: datetime) -> tuple[datetime | None, Copia | None]:
    ""




    fino: datetime | None = None
    chi: Copia | None = None
    for c in copie:
        if not (c.del_necessario and c.buona) or c.quando > adesso:
            continue
        if fino is None or c.quando <= fino:
            fino, chi = c.quando + timedelta(days=GIORNI_DANNO), c
            continue
        if c.riaperta and c.prova_quando is not None and c.prova_quando <= adesso:
            fino, chi = c.quando + timedelta(days=GIORNI_DANNO), c
    return fino, chi


def _problema_del_giro(
    g: dict, copie: list[Copia], adesso: datetime, in_corso: bool, fermo_dal: datetime | None
):
    ""
    if g["aperto"]:
        if in_corso:
            return None
        return ("fermo", fermo_dal) if fermo_dal else ("interrotto", None)
    fine = g["fine"] or g["inizio"]
    nata = any(c.del_necessario and g["inizio"] <= c.quando <= fine + MARGINE_COPIA for c in copie)
    falliti = [p for p in g["pezzi"] if p["esito"] not in ("ok", "nothing")]
    for p in falliti:
        if p["tipo"] in ("spazio", "chiave"):
            return (p["tipo"], None)
    for p in falliti:

        if p["tipo"] == "errore" and p["esito"] == "failed":
            return ("errore", None)
    if not nata:
        return ("errore", None)
    for p in falliti:


        if p["tipo"] == "prova" and "-l1-" not in p["dettaglio"] and "-full-" not in p["dettaglio"]:
            return ("prova_extra" if "-l3-" in p["dettaglio"] else "prova_sorgenti", None)


    sorgenti = [
        c for c in copie if c.tipo == "l2" and g["inizio"] <= c.quando <= fine + MARGINE_COPIA
    ]
    if any(c.protette_vuote for c in sorgenti):
        return ("sorgenti_incomplete", None)
    necessario = any(p["dettaglio"].startswith("L1: ") for p in g["pezzi"])
    pezzo_sorgenti = any(p["dettaglio"].startswith("L2: ") for p in g["pezzi"])
    if necessario and not sorgenti and not pezzo_sorgenti:
        return ("sorgenti_mancanti", None)



    extra = [c for c in copie if c.tipo == "l3" and g["inizio"] <= c.quando <= fine + MARGINE_COPIA]
    if any(c.protette_vuote for c in extra):
        return ("extra_incompleti", None)
    pezzo_extra = any(p["dettaglio"].startswith("L3: ") for p in g["pezzi"])
    if (
        necessario
        and not extra
        and not pezzo_extra
        and g["inizio"] >= L3_NEL_GIRO_DAL
        and l3_dovuto(copie, g["inizio"])
    ):
        return ("extra_mancanti", None)
    return None


def giudica(
    adesso: datetime,
    copie: list[Copia],
    eventi: list[dict] | None = None,
    *,
    in_corso: bool = False,
    non_partito: bool = False,
    fermo_dal: datetime | None = None,
    cartella: Path = CARTELLA,
    libero_oggi: float | None = None,
    si: frozenset[str] | None = None,
    disco: tuple[int, int] | None = None,
) -> dict:
    ""




























    adesso = adesso if adesso.tzinfo else adesso.astimezone()
    si = si_registrati() if si is None else si
    copie = [c for c in copie if c.quando <= adesso]
    eventi = [e for e in eventi or [] if (_ora(e.get("at")) or adesso) <= adesso]
    tutti_i_giri = giri(eventi)
    corrente = tutti_i_giri[-1] if tutti_i_giri and tutti_i_giri[-1]["aperto"] else None
    chiusi = [g for g in tutti_i_giri if not g["aperto"]]
    ultimo_chiuso = chiusi[-1] if chiusi else None
    ultimo = tutti_i_giri[-1] if tutti_i_giri else None

    necessarie = [c for c in copie if c.del_necessario]
    buone = [c for c in necessarie if c.buona]
    ultima_buona = buone[-1] if buone else None
    ultima = necessarie[-1] if necessarie else None
    fino, _ = _copertura(copie, adesso)
    prove = sorted(
        (c for c in copie if c.prova and c.prova_quando and c.prova_quando <= adesso),
        key=lambda c: c.prova_quando,
    )
    chiave_sbagliata = bool(prove) and prove[-1].prova == "chiave_sbagliata"

    stato, motivo = "a_posto", None


    ferme = rotazioni_ferme(copie, si)
    col_si = ferme_col_si(copie, si)
    anche = ferme_anche_col_si(copie, si)


    in_piu = copie_in_piu(copie, tenute_dalla_rotazione(copie, si))
    spazio = spazio_per_gli_extra(copie, *_disco(cartella, libero_oggi, disco), si)

    a_mano = col_si_a_mano(copie, si, spazio[0])




    if ultimo_chiuso is not None:
        fine_chiuso = ultimo_chiuso["fine"] or ultimo_chiuso["inizio"]
        ancora = {
            t
            for t in rifiutati_contando(ultimo_chiuso)
            if not any(c.tipo == t and c.buona and c.quando > fine_chiuso for c in copie)
        }
        if ancora:
            a_mano |= col_si_a_mano(copie, si, spazio[0], ancora)
    note_ripetute = False
    if chiave_sbagliata:
        stato, motivo = "danno", "chiave_sbagliata"
    elif ultima_buona is None:
        stato, motivo = "danno", "senza_copia"
    elif fino is None or adesso > fino:
        stato, motivo = (
            "danno",
            "vecchia"
            if adesso - ultima_buona.quando > timedelta(days=GIORNI_DANNO)
            else "da_provare",
        )
    elif in_corso:
        stato = "in_corso"
    else:
        dopo = lambda t: [c for c in buone if c.quando > t]  # noqa: E731

        dopo_sorgenti = lambda t: [  # noqa: E731
            c for c in copie if c.tipo == "l2" and c.buona and c.quando > t
        ]

        dopo_extra = lambda t: [  # noqa: E731
            c for c in copie if c.tipo == "l3" and c.buona and c.quando > t
        ]
        problema = None
        if ultima is not None and not ultima.buona:
            problema = ("copia_incompleta" if ultima.protette_vuote else "prova_non_riuscita", None)
        elif ultima is not None and ultima.prova == PROVA_CHIAVE_ILLEGGIBILE:
            problema = (PROVA_CHIAVE_ILLEGGIBILE, None)
        elif non_partito:
            problema = ("non_partito", None)
        elif ultimo is not None:
            p = _problema_del_giro(ultimo, copie, adesso, in_corso, fermo_dal)

            chiude = (
                dopo_sorgenti
                if p and p[0] in MOTIVI_SORGENTI
                else dopo_extra
                if p and p[0] in MOTIVI_EXTRA
                else dopo
            )
            if p and not chiude(ultimo["fine"] or ultimo["inizio"]):
                problema = p
                if p[0] == "spazio":
                    a_mano |= col_si_a_mano(copie, si, spazio[0], rifiutati_contando(ultimo))
        aspettano = in_attesa_del_si(copie, si)
        if problema:
            stato, motivo = "serve_te", problema[0]
        elif (
            ultima is not None
            and ultima.buona
            and (
                note := _note_di(ultima, copie)
                | ({"rotazione"} if aspettano else set())
                | ({"rotazione_ferma"} if ferme else set())
                | ({"rotazione_col_si"} if col_si else set())
                | ({"rotazione_anche_col_si"} if anche else set())
            )
        ):
            precedenti = [c for c in necessarie if c.quando < ultima.quando]
            note_ripetute = bool(precedenti and _note_di(precedenti[-1], copie) & note)
            if anche:
                stato, motivo = "serve_te", "anche_col_si"
            elif (aspettano or ferme or col_si) and (spazio[0] or a_mano):
                stato, motivo = "serve_te", "copie_in_piu"
            elif "l3" in ferme:
                stato, motivo = "serve_te", "extra_fermi"
            elif note_ripetute or any(ferme.values()):
                stato, motivo = "serve_te", "nota_ripetuta"
            else:
                stato, motivo = "nota_nostra", "nota"

    if stato not in STATI:  # pragma: no cover
        stato, motivo = "serve_te", "sconosciuto"


    unica = vecchie_uniche(copie, si, a_mano)
    giro_detto = ultimo_chiuso if stato != "in_corso" else corrente
    if motivo in ("interrotto", "fermo") and corrente is not None:
        giro_detto = corrente
    parole = _parole(
        stato,
        motivo,
        adesso,
        ultima_buona,
        ultima,
        giro_detto,
        corrente,
        cartella,
        libero_oggi,
        fermo_dal,
        _sorgenti_di(ultima, copie),
        _extra_di(ultima, copie),
        aspettano=in_attesa_del_si(copie, si),
        ferme=ferme,
        col_si=col_si,
        note_ripetute=note_ripetute,
        in_piu=in_piu,
        spazio=spazio,
        a_mano=a_mano,
        anche=anche,
        copie=copie,
        unica=unica,
    )
    chiave_fatto, serie = _chiave_fatto(
        stato, motivo, ultima_buona, ultima, ultimo_chiuso, corrente, fino, prove, adesso
    )
    return {
        "stato": stato,
        "motivo": motivo,
        "salute": SALUTE[stato],
        **parole,
        "ultima_buona": ultima_buona.quando.isoformat(timespec="seconds") if ultima_buona else None,
        "ultima_buona_nome": ultima_buona.nome if ultima_buona else None,
        "riaperta": bool(ultima_buona and ultima_buona.riaperta),
        "senza_copia_dal": fino.isoformat(timespec="seconds")
        if stato == "danno" and fino
        else None,
        "giro": {
            "inizio": giro_detto["inizio"].isoformat(timespec="seconds"),
            "fine": giro_detto["fine"].isoformat(timespec="seconds")
            if giro_detto["fine"]
            else None,
        }
        if giro_detto
        else None,
        "chiave_fatto": chiave_fatto,



        "a_mano": sorted(set(a_mano) - set(unica)),
        "unica": unica,


        "serie": serie,

        "notifica": stato in ("danno", "serve_te"),

        "pillola": stato in ("danno", "serve_te"),
    }


def _chiave_fatto(
    stato, motivo, ultima_buona, ultima, ultimo_chiuso, corrente, fino, prove, adesso
) -> tuple[str, str | None]:
    ""



    def iso(t):
        return t.isoformat(timespec="seconds") if t else ""

    def del_giro(g):
        return f"giro@{iso(g['inizio'])}", iso(g["fine"] or g["inizio"])

    if stato == "danno":
        if motivo == "chiave_sbagliata" and prove:
            return f"chiave@{iso(prove[-1].prova_quando)}", iso(prove[-1].prova_quando)

        if ultimo_chiuso and (fino is None or ultimo_chiuso["inizio"] >= fino):
            return del_giro(ultimo_chiuso)
        return f"senza_copia@{iso(fino)}", iso(fino) or None
    if stato == "serve_te":
        if motivo in ("prova_non_riuscita", PROVA_CHIAVE_ILLEGGIBILE) and ultima:
            return f"copia@{iso(ultima.quando)}", iso(ultima.prova_quando or ultima.quando)
        if (
            motivo
            in ("copia_incompleta", "nota_ripetuta", "copie_in_piu", "extra_fermi", "anche_col_si")
            and ultima
        ):
            return f"copia@{iso(ultima.quando)}", iso(ultima.quando)
        if motivo in ("interrotto", "fermo") and corrente:
            return f"giro@{iso(corrente['inizio'])}", iso(adesso)
        if ultimo_chiuso:
            return del_giro(ultimo_chiuso)
        return "serve_te@", None
    if stato == "nota_nostra" and ultima:
        return f"copia@{iso(ultima.quando)}", iso(ultima.quando)
    return "", None



_DEL_TIPO = {
    "l1": ("del necessario", "of the essentials"),
    "l1-drive": ("del necessario per il Drive", "of the essentials for Drive"),
    "l2": ("delle sorgenti", "of the sources"),
    "l3": ("degli extra", "of the extras"),
}


def _in_ordine(tipi) -> list[str]:
    ""
    return [t for t in _DEL_TIPO if t in tipi] + sorted(t for t in tipi if t not in _DEL_TIPO)


def _copia_di(
    tipo: str, nome: str, per_nome: dict[str, Copia], adesso: datetime
) -> tuple[str, str]:
    ""

    it, en = _DEL_TIPO.get(tipo, ("", ""))
    c = per_nome.get(nome)
    if c is not None:
        it = f"{it} {_data_del(c.quando, adesso)}".strip()
        en = f"{en} from {_data_en(c.quando, adesso)}".strip()
    return it, en


def _data_del(t: datetime, adesso: datetime) -> str:
    ""
    d = _data_it(t, adesso)
    return ("dell'" if d.split()[0] in ("1", "8", "11") else "del ") + d


def _vecchie(voci: list[tuple[str, str]], maiuscola: bool = False) -> tuple[str, str, bool]:
    ""

    it = [v[0] for v in voci]
    en = [v[1] for v in voci]
    if len(voci) == 1:
        out = (f"la copia vecchia {it[0]}".strip(), f"the old copy {en[0]}".strip(), False)
    else:
        out = (
            f"le copie vecchie {', '.join(it[:-1])} e {it[-1]}",
            f"the old copies {', '.join(en[:-1])} and {en[-1]}",
            True,
        )
    if maiuscola:
        return out[0][:1].upper() + out[0][1:], out[1][:1].upper() + out[1][1:], out[2]
    return out



_PERCHE_NON_BASTA = {
    "illeggibili": ("alcuni file non si leggono", "some files cannot be read"),
    "cartelle": ("alcune cartelle sono rimaste fuori", "some folders were left out"),
    "sparite": (
        "durante il giro sono sparite delle cartelle",
        "some folders vanished during the run",
    ),
    "piccola": (
        "il giro ha letto meno della metà della vecchia",
        "the run read less than half of the old one",
    ),
    "non_verificata": ("la verifica non è riuscita", "the check did not pass"),
}


def _incomplete(tipo: str, uniche: dict, per_nome: dict[str, Copia], adesso: datetime) -> str:
    ""

    t_it, t_en = _DEL_TIPO.get(tipo, ("", ""))
    gruppi: dict[str, list[Copia]] = {}
    for nome, perche in uniche["nuove"]:
        if nome in per_nome:
            gruppi.setdefault(perche, []).append(per_nome[nome])
    out = ""
    for perche, lista in gruppi.items():
        g_it = [_data_del(c.quando, adesso) for c in lista]
        g_en = ["from " + _data_en(c.quando, adesso) for c in lista]
        giorni_it = g_it[0] if len(g_it) == 1 else f"{', '.join(g_it[:-1])} e {g_it[-1]}"
        giorni_en = g_en[0] if len(g_en) == 1 else f"{', '.join(g_en[:-1])} and {g_en[-1]}"
        p_it, p_en = _PERCHE_NON_BASTA.get(perche, ("non basta", "it is not enough"))
        out += L(
            f" {'Le copie nuove' if len(lista) > 1 else 'La copia nuova'} {t_it} {giorni_it} "
            f"{'sono incomplete' if len(lista) > 1 else 'è incompleta'} perché {p_it}.",
            f" {'The new copies' if len(lista) > 1 else 'The new copy'} {t_en} {giorni_en} "
            f"{'are' if len(lista) > 1 else 'is'} incomplete because {p_en}.",
        )
    v_it, v_en, _p = _vecchie(
        [_copia_di(tipo, uniche["vecchia"], per_nome, adesso)], maiuscola=True
    )
    out += (
        L(
            f" {v_it} resta perché è l'unica completa.",
            f" {v_en} stays because it is the only complete one.",
        )
        if uniche["unica"]
        else L(f" {v_it} resta.", f" {v_en} stays.")
    )
    ultima = uniche["nuove"][-1][1] if uniche["nuove"] else ""
    out += (
        L(
            " Va sistemata la lettura dei file, apri l'agente per farlo guardare.",
            " The reading of the files has to be fixed, open the agent to have it looked at.",
        )
        if ultima == "illeggibili"
        else L(" Apri l'agente per farlo guardare.", " Open the agent to have it looked at.")
    )
    return out


def _si_c_e(
    col_si: dict[str, str],
    a_mano: set[str] = frozenset(),
    per_nome: dict[str, Copia] | None = None,
    adesso: datetime | None = None,
    cartella: Path = CARTELLA,
    unica: dict[str, dict] | None = None,
    ultime: dict[str, Copia] | None = None,
) -> str:
    ""









    per_nome = per_nome or {}
    adesso = adesso or datetime.now().astimezone()
    unica = unica or {}
    ultime = ultime or {}
    out = ""

    con_nota = {
        t: _nota_della_copia(ultime[t])
        for t in col_si
        if t not in a_mano and t in ultime and _nota_della_copia(ultime[t])
    }
    promesse = [
        _copia_di(t, col_si[t], per_nome, adesso)
        for t in _in_ordine(col_si)
        if t not in a_mano and t not in con_nota
    ]
    for t in _in_ordine(con_nota):
        v_it, v_en, _p = _vecchie([_copia_di(t, col_si[t], per_nome, adesso)], maiuscola=True)
        p_it, p_en = _PERCHE_NON_BASTA.get(con_nota[t], ("c'è una nota", "there is a note"))
        u = ultime[t]
        out += L(
            f" {v_it} ha il sì, ma si toglie solo dopo una copia nuova completa, perché in quella "
            f"{_data_del(u.quando, adesso)} {p_it}.",
            f" {v_en} has your yes, but it goes away only after a complete new copy, because in the one from "
            f"{_data_en(u.quando, adesso)} {p_en}.",
        )
    if promesse:
        it, en, plurale = _vecchie(promesse, maiuscola=True)
        out += L(
            f" {it} {'si tolgono' if plurale else 'si toglie'} al prossimo giro, il sì c'è.",
            f" {en} {'go' if plurale else 'goes'} away at the next run, you already said yes.",
        )
    if any(t in a_mano for t in col_si):
        out += L(
            " Il sì c'è, ma lo spazio non basta lo stesso.",
            " You already said yes, but the space is still not enough.",
        )
    fermi = [
        _copia_di(t, col_si[t], per_nome, adesso)
        for t in _in_ordine(col_si)
        if t in a_mano and t not in unica
    ]
    if fermi:
        it, en, plurale = _vecchie(fermi, maiuscola=True)
        dove_it = f"dalla cartella {cartella.name} dentro {cartella.parent.name}"
        dove_en = f"from the {cartella.name} folder inside {cartella.parent.name}"
        out += L(
            f" {it} {'vanno tolte' if plurale else 'va tolta'} a mano {dove_it}.",
            f" {en} {'have' if plurale else 'has'} to be removed by hand {dove_en}.",
        )
    for t in _in_ordine(col_si):
        if t in a_mano and t in unica:
            out += _incomplete(t, unica[t], per_nome, adesso)
    return out


def _anche_detta(anche: dict[str, Copia], per_nome: dict[str, Copia], adesso: datetime) -> str:
    ""

    out = ""
    for t in _in_ordine(anche):
        c = anche[t]
        n_it, n_en = _copia_di(t, c.nome, per_nome, adesso)
        v_it, v_en, _p = _vecchie([_copia_di(t, c.ferma, per_nome, adesso)])
        if c.ferma_anche_col_si == "radici_sparite":
            out += L(
                f" Durante la copia nuova {n_it} sono sparite delle cartelle, e {v_it} resta anche col sì.",
                f" Some folders vanished during the new copy {n_en}, and {v_en} stays even with your yes.",
            )
        else:
            out += L(
                f" La copia nuova {n_it} legge meno della metà della vecchia, e {v_it} resta anche col sì.",
                f" The new copy {n_en} reads less than half of the old one, and {v_en} stays even with your "
                "yes.",
            )
    return out


def _nota_della_copia(c: Copia) -> str:
    ""

    if not c.verificato:
        return "non_verificata"
    if c.illeggibili:
        return "illeggibili"
    if c.radici_vuote:
        return "cartelle"
    return ""


def attesa_con_nota(copie: list[Copia], aspettano: list[str]) -> dict[str, tuple[list[str], str]]:
    ""

    ultime: dict[str, Copia] = {}
    for c in sorted(copie, key=lambda c: c.quando):
        ultime[c.tipo] = c
    out: dict[str, tuple[list[str], str]] = {}
    for tipo, c in ultime.items():
        perche = _nota_della_copia(c)
        nomi = [n for n in c.in_attesa if n in aspettano]
        if perche and nomi:
            out[tipo] = (nomi, perche)
    return out


def _attesa_con_nota_detta(
    copie: list[Copia], aspettano: list[str], per_nome: dict[str, Copia], adesso: datetime
) -> str:
    ""



    out = ""
    resta = attesa_con_nota(copie, aspettano)
    for tipo in _in_ordine(resta):
        nomi, perche = resta[tipo]
        v_it, v_en, plurale = _vecchie(
            [_copia_di(tipo, n, per_nome, adesso) for n in nomi], maiuscola=True
        )
        p_it, p_en = _PERCHE_NON_BASTA.get(perche, ("c'è una nota", "there is a note"))
        out += L(
            f" {v_it} col sì {'si tolgono' if plurale else 'si toglie'} solo dopo una copia nuova completa, perché nell'ultima copia {p_it}.",
            f" {v_en} {'go' if plurale else 'goes'} away with your yes only after a complete new copy, because in the last copy {p_en}.",
        )
    return out


def _parole(
    stato,
    motivo,
    adesso,
    ultima_buona,
    ultima,
    giro,
    corrente,
    cartella,
    libero_oggi,
    fermo_dal,
    sorgenti=None,
    extra=None,
    aspettano: list[str] | None = None,
    ferme: dict[str, bool] | None = None,
    note_ripetute: bool = True,
    in_piu: dict[str, list[Copia]] | None = None,
    spazio: tuple[bool, int, int] = (False, 0, 0),
    col_si: dict[str, str] | None = None,
    a_mano: set[str] | None = None,
    anche: dict[str, Copia] | None = None,
    copie: list[Copia] | None = None,
    unica: dict[str, dict] | None = None,
) -> dict:
    ""



    n_ferme = len(ferme or {})
    per_nome = {c.nome: c for c in copie or []}
    ultime_per_tipo: dict[str, Copia] = {}
    for c in sorted(copie or [], key=lambda c: c.quando):
        ultime_per_tipo[c.tipo] = c

    def tenuta(t: str) -> tuple[str, str]:
        return _copia_di(t, ultime_per_tipo[t].ferma, per_nome, adesso)


    voci_ferme = [
        tenuta(t)
        for t in _in_ordine(ferme or {})
        if t in ultime_per_tipo and ultime_per_tipo[t].ferma
    ]
    aspettano = aspettano or []
    n_piu = sum(len(v) for v in (in_piu or {}).values())
    gb_piu = sum(c.byte for v in (in_piu or {}).values() for c in v) / 1e9

    peso = L(f", {gb_piu:.0f} GB", f", {gb_piu:.0f} GB") if gb_piu >= 1 else ""
    quante = (
        L("una copia in più", "one extra copy")
        if n_piu <= 1
        else L(f"{n_piu} copie in più", f"{n_piu} extra copies")
    ) + peso

    quante_e = quante + ("," if peso else "")
    if voci_ferme:
        v_it, v_en, plurale = _vecchie(voci_ferme)
        copie_in_piu = L(
            f"il backup tiene {quante_e} perché {v_it} {'non tornano' if plurale else 'non torna'} coi conti",
            f"the backup keeps {quante_e} because {v_en} {'do' if plurale else 'does'} not add up",
        )
        una_ferma = L(
            f" {v_it[:1].upper()}{v_it[1:]} {'non tornano' if plurale else 'non torna'} coi conti, lo guardiamo noi.",
            f" {v_en[:1].upper()}{v_en[1:]} {'do' if plurale else 'does'} not add up, we will look into it.",
        )
    else:
        copie_in_piu = L(
            f"il backup tiene {quante_e} perché le vecchie non tornano coi conti",
            f"the backup keeps {quante_e} because the old ones do not add up",
        )
        una_ferma = L(
            " Una delle vecchie non torna coi conti, lo guardiamo noi.",
            " One of the old ones does not add up, we will look into it.",
        )


    domanda = L(
        " Posso togliere le copie vecchie?", " Can I remove the old copies?"
    ) + _attesa_con_nota_detta(copie or [], aspettano, per_nome, adesso)


    si_c_e = _si_c_e(
        col_si or {}, a_mano or set(), per_nome, adesso, cartella, unica, ultime_per_tipo
    )

    anche_detta = _anche_detta(anche or {}, per_nome, adesso)


    tiene = (
        (
            L(f" Il backup tiene {quante}.", f" The backup keeps {quante}.")
            if n_piu and (aspettano or n_ferme or si_c_e or anche_detta)
            else ""
        )
        + (domanda if (aspettano or n_ferme) and n_piu else "")
        + anche_detta
        + si_c_e
    )
    buona = _del(ultima_buona.quando, adesso) if ultima_buona else ""
    ultima_buona_frase = (
        L(f" L'ultima copia buona è {buona}.", f" The last good copy is {buona}.") if buona else ""
    )
    if stato == "a_posto":
        frase = (
            L(
                f"L'ultima copia è {buona} e si riapre, la prova di ripristino è riuscita.",
                f"The last copy is {buona} and it reopens, the restore test passed.",
            )
            if ultima_buona.riaperta
            else L(f"L'ultima copia è {buona}.", f"The last copy is {buona}.")
        )
        return {
            "titolo": L("Il backup è a posto", "The backup is fine"),
            "frase": frase,
            "nota_breve": L("si riapre", "restore tested")
            if ultima_buona.riaperta
            else L("ultima copia", "last copy"),
        }
    if stato == "in_corso":
        inizio = corrente["inizio"] if corrente else adesso
        frase = L(
            f"Il backup è in corso dalle {_ora_detta(inizio, adesso)}.",
            f"The backup has been running since {_ora_detta(inizio, adesso)}.",
        )
        fallito = corrente and any(p["esito"] == "failed" for p in corrente["pezzi"])
        if fallito:
            frase += L(
                " Una parte del giro non è riuscita, il giro va avanti con il resto.",
                " Part of the run did not work, the run goes on with the rest.",
            )
        return {
            "titolo": L(
                "Il backup è in corso, una parte non è riuscita",
                "The backup is running, part of it did not work",
            )
            if fallito
            else L("Il backup è in corso", "The backup is running"),
            "frase": frase,
            "nota_breve": L("in corso", "running"),
            "parte_fallita": bool(fallito),
        }
    if stato == "nota_nostra":
        si_riapre = L(" e si riapre", " and it reopens") if ultima.riaperta else ""
        nota = _nota_detta(ultima, sorgenti, extra)
        frase = L(
            f"La copia {_del(ultima.quando, adesso)} è fatta{si_riapre}.",
            f"The copy {_del(ultima.quando, adesso)} is done{si_riapre}.",
        )
        if nota:
            frase += L(
                f" {nota[:1].upper()}{nota[1:]}, lo sistemiamo noi.",
                f" {nota[:1].upper()}{nota[1:]}, we will fix it.",
            )
        if aspettano:

            frase += L(f" Il backup tiene {quante}.", f" The backup keeps {quante}.") + domanda
            if n_ferme:
                frase += una_ferma
        elif n_ferme:
            frase += L(
                f" {copie_in_piu[:1].upper()}{copie_in_piu[1:]}, lo guardiamo noi.",
                f" {copie_in_piu[:1].upper()}{copie_in_piu[1:]}, we will look into it.",
            )
        elif si_c_e and n_piu:
            frase += L(f" Il backup tiene {quante}.", f" The backup keeps {quante}.")
        frase += si_c_e
        return {
            "titolo": L("Il backup è fatto, con una nota", "The backup is done, with a note"),
            "frase": frase,
            "nota_breve": L("con una nota", "with a note"),
        }
    giro_detto = _giro_detto(giro, adesso) if giro else L("L'ultimo giro", "The last run")
    if stato == "serve_te":
        titolo = L("Il backup ha bisogno di te", "The backup needs you")
        breve = L("serve te", "needs you")
        if motivo == "spazio":
            frase = L(
                f"{giro_detto} non ha fatto la copia perché mancava spazio.",
                f"{giro_detto} did not make the copy because space was missing.",
            )
            frase += _spazio(giro, cartella, adesso, libero_oggi) + ultima_buona_frase
            frase += L(
                " Decidi tu che cosa togliere prima del prossimo giro.",
                " You decide what to remove before the next run.",
            )

            frase += tiene
            breve = L("manca spazio", "out of space")
        elif motivo == "copie_in_piu":
            servono, liberi = spazio[1] / 1e9, spazio[2] / 1e9
            if aspettano or n_ferme:
                frase = L(
                    f"Il backup tiene {quante}, e lo spazio libero non basta più per la prossima copia degli extra "
                    f"(ne servono {servono:.0f} GB, ce ne sono {liberi:.0f}).",
                    f"The backup keeps {quante}, and the free space is no longer enough for the next copy of the "
                    f"extras ({servono:.0f} GB needed, {liberi:.0f} available).",
                )
                frase += domanda + si_c_e
            else:

                frase = L(
                    f"Il backup tiene {quante}, e anche contando le copie vecchie che hanno il sì lo spazio libero "
                    f"non basta per la prossima copia degli extra (ne servono {servono:.0f} GB, ce ne sono "
                    f"{liberi:.0f}).",
                    f"The backup keeps {quante}, and even counting the old copies you already said yes to, the free "
                    f"space is not enough for the next copy of the extras ({servono:.0f} GB needed, {liberi:.0f} "
                    "available).",
                )

                frase += si_c_e + (
                    ""
                    if a_mano
                    else L(
                        " Decidi tu che cosa togliere prima del prossimo giro.",
                        " You decide what to remove before the next run.",
                    )
                )
            breve = L("copie in più", "extra copies")
        elif motivo == "extra_fermi":
            x_it, x_en, _p = (
                _vecchie([tenuta("l3")])
                if "l3" in ultime_per_tipo and ultime_per_tipo["l3"].ferma
                else ("la copia vecchia degli extra", "the old copy of the extras", False)
            )
            frase = L(
                f"Il backup tiene {quante_e} perché {x_it} non torna coi conti, e gli extra "
                "si rifanno solo una volta al mese.",
                f"The backup keeps {quante_e} because {x_en} does not add up, and the extras "
                "are made again only once a month.",
            )
            frase += domanda + si_c_e
            breve = L("copie in più", "extra copies")
        elif motivo == "anche_col_si":
            frase = anche_detta.strip() + " "
            if n_piu:
                frase += L(f"Il backup tiene {quante}. ", f"The backup keeps {quante}. ")
            frase += L("Apri l'agente per farlo guardare.", "Open the agent to have it looked at.")
            frase += si_c_e
            breve = L("copie in più", "extra copies")
        elif motivo in ("chiave", PROVA_CHIAVE_ILLEGGIBILE):
            frase = (
                L(
                    f"{giro_detto} non ha potuto leggere la chiave del backup dal Portachiavi.",
                    f"{giro_detto} could not read the backup key from the Keychain.",
                )
                + ultima_buona_frase
            )
            breve = L("chiave non letta", "key not read")
        elif motivo == "interrotto":
            frase = (
                L(
                    f"{giro_detto} si è interrotto prima della fine.",
                    f"{giro_detto} stopped before the end.",
                )
                + ultima_buona_frase
            )
        elif motivo == "fermo":
            ora = _ora_detta(fermo_dal or adesso, adesso)
            frase = (
                L(
                    f"{giro_detto} è fermo dalle {ora} e non va avanti.",
                    f"{giro_detto} has been stuck since {ora}.",
                )
                + ultima_buona_frase
            )
            breve = L("fermo", "stuck")
        elif motivo == "non_partito":
            frase = (
                L("Il giro della domenica non è partito.", "The Sunday run did not start.")
                + ultima_buona_frase
            )
            breve = L("non partito", "did not start")
        elif motivo == "prova_non_riuscita":
            frase = (
                L(
                    f"La copia {_del(ultima.quando, adesso)} non ha passato la prova di ripristino.",
                    f"The copy {_del(ultima.quando, adesso)} did not pass the restore test.",
                )
                + ultima_buona_frase
            )
        elif motivo == "prova_sorgenti":
            frase = (
                L(
                    f"{giro_detto} ha fatto la copia delle sorgenti, ma non ha passato la prova di ripristino.",
                    f"{giro_detto} made the copy of the sources, but it did not pass the restore test.",
                )
                + ultima_buona_frase
            )
        elif motivo == "sorgenti_incomplete":
            frase = L(
                f"{giro_detto} ha fatto la copia delle sorgenti, ma le manca una parte importante del dato.",
                f"{giro_detto} made the copy of the sources, but it is missing an important part of the data.",
            )
            frase += ultima_buona_frase + L(
                " Apri l'agente per farlo guardare.", " Open the agent to have it looked at."
            )
        elif motivo == "sorgenti_mancanti":
            frase = L(
                f"{giro_detto} non ha fatto la copia delle sorgenti.",
                f"{giro_detto} did not make the copy of the sources.",
            )
            frase += ultima_buona_frase + L(
                " Apri l'agente per farlo guardare.", " Open the agent to have it looked at."
            )
        elif motivo == "copia_incompleta":
            frase = (
                L(
                    f"Alla copia {_del(ultima.quando, adesso)} manca una parte importante del dato.",
                    f"The copy {_del(ultima.quando, adesso)} is missing an important part of the data.",
                )
                + ultima_buona_frase
            )
        elif motivo == "prova_extra":
            frase = (
                L(
                    f"{giro_detto} ha fatto la copia degli extra, ma non ha passato la prova di ripristino.",
                    f"{giro_detto} made the copy of the extras, but it did not pass the restore test.",
                )
                + ultima_buona_frase
            )
        elif motivo == "extra_incompleti":
            frase = L(
                f"{giro_detto} ha fatto la copia degli extra, ma le manca una parte importante del dato.",
                f"{giro_detto} made the copy of the extras, but it is missing an important part of the data.",
            )
            frase += ultima_buona_frase + L(
                " Apri l'agente per farlo guardare.", " Open the agent to have it looked at."
            )
        elif motivo == "extra_mancanti":
            frase = L(
                f"{giro_detto} doveva fare anche la copia degli extra, che si fa una volta al mese, e non l'ha fatta.",
                f"{giro_detto} also had to make the monthly copy of the extras, and it did not.",
            )
            frase += ultima_buona_frase + L(
                " Apri l'agente per farlo guardare.", " Open the agent to have it looked at."
            )
        elif motivo == "nota_ripetuta":
            nota = _nota_detta(ultima, sorgenti, extra)
            frase = ""
            if note_ripetute and nota:
                frase = L(f"Nelle ultime due copie {nota}. ", f"In the last two copies {nota}. ")
            if n_ferme:
                frase += f"{copie_in_piu[:1].upper()}{copie_in_piu[1:]}. "
            frase += L(
                "È successo due volte di fila, apri l'agente per farlo sistemare.",
                "It happened twice in a row, open the agent to get it fixed.",
            )
            frase += si_c_e
        elif motivo == "errore":
            frase = L(
                f"{giro_detto} si è fermato per un nostro errore.",
                f"{giro_detto} stopped because of an error on our side.",
            )
            frase += ultima_buona_frase + L(
                " Apri l'agente per farlo guardare.", " Open the agent to have it looked at."
            )
        else:
            frase = L(
                f"{giro_detto} ha qualcosa che non so classificare.",
                f"{giro_detto} has something I cannot classify.",
            )
            frase += ultima_buona_frase + L(
                " Apri l'agente per farlo guardare.", " Open the agent to have it looked at."
            )


        if aspettano and n_piu and domanda not in frase:
            if quante not in frase:
                frase += L(f" Il backup tiene {quante}.", f" The backup keeps {quante}.")
            frase += domanda
        return {"titolo": titolo, "frase": frase, "nota_breve": breve}

    titolo = L("Manca una copia buona del backup", "The backup has no good copy")
    if motivo == "chiave_sbagliata":
        frase = L(
            "La chiave del backup non apre le copie. Serve la chiave che custodisci tu.",
            "The backup key does not open the copies. You need the key you keep.",
        )
        return {"titolo": titolo, "frase": frase, "nota_breve": L("chiave sbagliata", "wrong key")}
    if motivo == "senza_copia":
        frase = L("Non c'è nessuna copia buona del backup.", "There is no good backup copy.")
    elif motivo == "da_provare":
        frase = L(
            f"La copia {buona} c'è, ma dopo giorni senza copie buone serve la prova di ripristino per fidarsi.",
            f"The copy {buona} is there, but after days without good copies it needs the restore test to be trusted.",
        )
    else:
        giorni = round((adesso - ultima_buona.quando).total_seconds() / 86400)
        frase = L(
            f"Il backup non ha una copia buona da {giorni} giorni, l'ultima è {buona}.",
            f"The backup has had no good copy for {giorni} days, the last one is {buona}.",
        )
    if giro and motivo != "da_provare":
        if any(p["tipo"] == "spazio" for p in giro["pezzi"]):
            frase += L(
                f" {giro_detto} non ha fatto la copia perché mancava spazio.",
                f" {giro_detto} did not make the copy because space was missing.",
            )
            frase += _spazio(giro, cartella, adesso, libero_oggi) + L(
                " Decidi tu che cosa togliere.", " You decide what to remove."
            )
        elif any(p["tipo"] == "chiave" for p in giro["pezzi"]):
            frase += L(
                f" {giro_detto} non ha potuto leggere la chiave dal Portachiavi.",
                f" {giro_detto} could not read the key from the Keychain.",
            )
    return {"titolo": titolo, "frase": frase, "nota_breve": L("manca una copia", "no good copy")}





def _pid_del_giro() -> tuple[bool, int | None]:
    ""

    if os.environ.get("SB_LAUNCHCTL_MUTO"):
        return False, None
    try:
        r = subprocess.run(["launchctl", "list"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False, None
    if r.returncode != 0:
        return False, None
    for riga in r.stdout.splitlines():
        pezzi = riga.split("\t")
        if len(pezzi) == 3 and pezzi[2] == SERVIZIO and pezzi[0].isdigit():
            pid = int(pezzi[0])
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True, None
            except PermissionError:
                return True, pid
            return True, pid
    return True, None


def giudica_dal_vivo(*, guarda_launchd: bool = True, adesso: datetime | None = None) -> dict:
    ""

    adesso = adesso or datetime.now().astimezone()
    eventi = leggi_eventi()
    in_corso = False
    if guarda_launchd:
        risposto, pid = _pid_del_giro()
        if risposto:
            in_corso = pid is not None
        else:
            g = giri(eventi)
            in_corso = bool(
                g and g[-1]["aperto"] and adesso - g[-1]["inizio"] < GIRO_APERTO_SENZA_LAUNCHD
            )
    return giudica(adesso, leggi_copie(CARTELLA, eventi), eventi, in_corso=in_corso)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--livelli-del-giro" in argv:


        try:
            adesso = datetime.now().astimezone()
            livelli = livelli_del_giro(leggi_copie(CARTELLA, leggi_eventi()), adesso)
        except Exception:  # noqa: BLE001
            livelli = [1, 2, 3]
        print(" ".join(str(x) for x in livelli))
        return 0
    if "--esito-del-giro" in argv:

        g = giudica_dal_vivo(guarda_launchd=False)
        print(json.dumps({k: g[k] for k in ("stato", "motivo", "frase")}, ensure_ascii=False))
        return 1 if g["stato"] == "danno" else 0
    print(json.dumps(giudica_dal_vivo(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
