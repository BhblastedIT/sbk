#!/usr/bin/env python3
""












































from __future__ import annotations

import datetime
import importlib
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
TOOLS = QUI.parent
for _p in (str(QUI), str(TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import sb_audio  # noqa: E402
import sb_audio_testi as T  # noqa: E402
from audio import au_legami as G  # noqa: E402
from audio import au_scheda as S  # noqa: E402


INDICE = TOOLS / "audio" / "au-indice.py"

USCITA_GIRO = "ultimo-giro.txt"


TRACCIA_RIFIUTO = "giro-rifiutato.json"


ATTESA_GIRO_MAX_S = 1800


VITA_LANCIO_MAX_S = ATTESA_GIRO_MAX_S + 900

FUTURO_TOLLERANZA_S = 60

ORIGINE_FONTE = sb_audio.ORIGINE_FONTE
GESTI = (
    "stacca",
    "unisci",
    "diverse",
    "principale",
    "annulla",
    "rileggi",
    "task",

    "impegno",
    "aggiungi",
    "porta_dentro",
    "trascrivi",
    "completa",

    "usa_testo",
    "usa_audio",
    "automatica",
)


PAROLE_RIFIUTO = {
    "cattura_sconosciuta": "gesto_no_cattura_sconosciuta",
    "registrazione_sconosciuta": "gesto_no_registrazione_sconosciuta",
    "niente_da_staccare": "gesto_no_niente_da_staccare",
    "pezzi_non_si_staccano": "gesto_no_pezzi_non_si_staccano",
    "coppia_non_valida": "gesto_no_coppia_non_valida",
    "cattura_fuori_dalla_registrazione": "gesto_no_cattura_fuori_dalla_registrazione",
    "riga_non_trovata": "gesto_no_riga_non_trovata",
    "si_annulla_solo_una_scelta_di_owner": "gesto_no_si_annulla_solo_una_scelta_di_owner",
    "gia_annullata": "gesto_no_gia_annullata",
    "titolo_vuoto": "gesto_no_titolo_vuoto",
    "attivita": "gesto_no_attivita",
    "nessun_file": "gesto_no_nessun_file",
    "si_trascrivono_solo_i_file_aggiunti": "gesto_no_solo_file_aggiunti",
    "data_non_valida": "gesto_no_data_non_valida",
    "data": "gesto_no_data_nel_futuro",
    "non_trovato": "file_non_trovato",
    "senza_indice": "errore_indice",
    "gesto_sconosciuto": "gesto_no_gesto_sconosciuto",

    "senza_testo": "gesto_no_senza_testo",
    "senza_audio": "gesto_no_senza_audio",
    "niente_da_tornare": "gesto_no_niente_da_tornare",

    "impegno_sconosciuto": "gesto_no_impegno_sconosciuto",
    "impegno_task_eliminata": "gesto_no_impegno_task_eliminata",
}

PAROLA_NON_PRONTO = "gesto_no_non_pronto"
PAROLA_ALTRO = "gesto_no_altro"


def _parola(chiave: str, *riserve: str, **kw: Any) -> str:
    ""

    for k in (chiave, *riserve):
        if k in T.TESTI:
            return T.t(k, **kw)
    return ""


def _parola_no(chiave: str) -> str:
    ""
    return _parola(chiave, PAROLA_ALTRO, "errore_lettura")


def parola_rifiuto(chiave: str) -> str:
    ""
    if chiave in PAROLE_RIFIUTO:
        return PAROLE_RIFIUTO[chiave]
    if chiave.endswith("_non_ancora"):
        return PAROLA_NON_PRONTO
    return PAROLA_ALTRO


class Rifiuto(Exception):
    ""


    def __init__(self, chiave: str, parola: str = "") -> None:
        super().__init__(chiave)
        self.chiave = chiave
        self.parola = parola or parola_rifiuto(chiave)


def _risposta(gesto: str, **campi: Any) -> dict:
    out = {
        "ok": True,
        "registrata": False,
        "gesto": gesto,
        "id": "",
        "messaggio": "",
        "annulla": "",
        "rileggi": True,
    }
    out.update(campi)
    return out


def _no(gesto: str, chiave: str, parola: str = "") -> dict:
    return {"ok": False, "registrata": False, "gesto": gesto, "id": "", "errore": chiave, "annulla": "", "rileggi": False,
            "messaggio": _parola_no(parola or parola_rifiuto(chiave))}


def _indice() -> sb_audio.Indice:
    con = sb_audio._apri_indice()
    if con is None:
        raise Rifiuto("senza_indice")
    return sb_audio.Indice(con)


def _cattura_valida(cid: str) -> str:
    ""
    cid = (cid or "").strip()
    if ":" not in cid or cid.startswith("c:") or S.fonte_di(cid) not in S.FONTI:
        raise Rifiuto("cattura_sconosciuta")
    return cid


def _catture_nell_indice(*ids: str) -> None:
    ""

    ix = _indice()
    try:
        for c in ids:
            if not ix.conversazione_di(c):
                raise Rifiuto("cattura_sconosciuta")
    finally:
        ix.con.close()





def _cartella_indice() -> Path:
    return S.percorso("indice_dir")


def _adesso() -> datetime.datetime:
    return datetime.datetime.now().astimezone()


def _scrivi_json(p: Path, dati: dict) -> None:
    ""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def _leggi_json(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _vivo(pid: Any) -> bool:
    try:
        os.kill(int(pid), 0)
    except (OSError, ValueError, TypeError):
        return False
    return True


def _lancio_vivo() -> dict:
    ""




    d = _leggi_json(S.percorso("indice_ultimo_lancio"))
    if not d or not _vivo(d.get("pid")):
        return {}
    q = sb_audio._dt_locale(str(d.get("quando") or ""))
    if q is None:
        return {}
    q = q if q.tzinfo else q.astimezone()
    if (_adesso() - q).total_seconds() > VITA_LANCIO_MAX_S:
        return {}
    return d


def _giro_in_corso() -> bool:
    ""
    return sb_audio._giro_in_corso() or bool(_lancio_vivo())


def _lancia_indice(gesto: str) -> dict:
    ""




    cart = _cartella_indice()
    cart.mkdir(parents=True, exist_ok=True)
    lancio = S.percorso("indice_ultimo_lancio")
    prima = _lancio_vivo()
    dopo = sb_audio._giro_in_corso() or bool(prima)
    if dopo:
        if prima.get("modo") == "dopo_il_giro":

            return {"partito": False, "dopo_il_giro": True, "pid": int(prima["pid"])}

        aspetta = [str(int(prima["pid"]))] if prima.get("pid") else []
        cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "--giro-dopo", *aspetta]
    else:
        cmd = [sys.executable, "-B", str(INDICE)]
    with open(cart / USCITA_GIRO, "w") as uscita:
        p = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=uscita,
            stderr=uscita,
            start_new_session=True,
            env={**os.environ, "SBK_DATA": str(S.radice_dato())},
        )
    _scrivi_json(lancio, {"quando": _adesso().isoformat(timespec="seconds"), "pid": p.pid, "gesto": gesto,
                          "modo": "dopo_il_giro" if dopo else "subito", "uscita": f"{S.RELATIVI['indice_dir']}/{USCITA_GIRO}"})
    return {"partito": not dopo, "dopo_il_giro": dopo, "pid": p.pid}


def _aspetta_e_gira(pid: int = 0) -> int:
    ""

    fine = time.monotonic() + ATTESA_GIRO_MAX_S
    while sb_audio._giro_in_corso() or (pid and _vivo(pid)):
        if time.monotonic() > fine:
            print(json.dumps({"ok": False, "perche": "giro_in_corso_troppo_a_lungo"}), flush=True)
            return 1
        time.sleep(0.5)


    lancio = S.percorso("indice_ultimo_lancio")
    d = _leggi_json(lancio)
    if str(d.get("pid")) == str(os.getpid()):
        _scrivi_json(
            lancio, {**d, "modo": "subito", "partito": _adesso().isoformat(timespec="seconds")}
        )
    sys.stdout.flush()
    os.execv(sys.executable, [sys.executable, "-B", str(INDICE)])
    return 0


def _ultimo_json(p: Path) -> dict | None:
    ""
    try:
        righe = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for r in reversed(righe):
        r = r.strip()
        if r.startswith("{"):
            try:
                d = json.loads(r)
            except ValueError:
                continue
            return d if isinstance(d, dict) else None
    return None


def _rifiuto_recente() -> dict | None:
    ""



    fatti: list[tuple[datetime.datetime, bool]] = []
    cart = _cartella_indice()
    traccia = (
        S.percorso("indice_rifiutato")
        if "indice_rifiutato" in S.RELATIVI
        else cart / TRACCIA_RIFIUTO
    )
    d = sb_audio._dt_locale(str(_leggi_json(traccia).get("quando") or ""))
    if d is not None:
        fatti.append((d, True))
    uscita = cart / USCITA_GIRO
    ultimo = _ultimo_json(uscita)
    if ultimo is not None:
        quando = datetime.datetime.fromtimestamp(uscita.stat().st_mtime).astimezone()
        fatti.append(
            (quando, bool(ultimo.get("occupato")) or ultimo.get("perche") == "nessun_posto")
        )
    try:
        con = sb_audio._apri_indice()
        if con is not None:
            try:
                g = sb_audio.Indice(con).giro()
            finally:
                con.close()
            d = sb_audio._dt_locale(str(g.get("fine") or g.get("quando") or ""))
            if d is not None:
                fatti.append((d, False))

    except Exception:  # noqa: BLE001
        pass
    fatti = [(q if q.tzinfo else q.astimezone(), r) for q, r in fatti]
    if not fatti:
        return None
    quando, rifiutato = max(fatti, key=lambda x: x[0])
    if not rifiutato:
        return None
    return {
        "quando": quando.isoformat(timespec="seconds"),
        "frase": _parola("indice_rifiutato", ora=sb_audio._ora(quando)),
    }


def _giro(gesto: str) -> dict:
    ""

    rifiuto = _rifiuto_recente()
    try:
        lancio = _lancia_indice(gesto)
    except OSError:
        lancio = {"partito": False, "dopo_il_giro": False}
    partito, dopo = bool(lancio.get("partito")), bool(lancio.get("dopo_il_giro"))
    frase = (
        _parola("indice_aggiorno_dopo") if dopo else (_parola("indice_aggiorno") if partito else "")
    )
    out = {
        "partito": partito,
        "dopo_il_giro": dopo,
        "in_aggiornamento": partito or dopo,
        "frase": frase,
    }
    if rifiuto:
        out["rifiutato"] = rifiuto
    return out





def stacca(cattura: str) -> dict:
    ""
    cattura = _cattura_valida(cattura)
    ix = _indice()
    try:
        conv = ix.conversazione_di(cattura)
        if not conv:
            raise Rifiuto("cattura_sconosciuta")
        altre = [m["cattura"] for m in ix.membri([conv]) if m["cattura"] != cattura]
        motivi = {m["cattura"]: m.get("motivo") for m in ix.membri([conv])}
    finally:
        ix.con.close()
    if not altre:
        raise Rifiuto("niente_da_staccare")
    if motivi.get(cattura) == "pezzi":

        raise Rifiuto("pezzi_non_si_staccano")
    e = G.stacca(cattura, altre, via="app")
    ids = ",".join(e["id"])
    return _risposta("stacca", registrata=e["registrata"], id=ids, annulla=ids, messaggio=T.t("esito_staccata"),
                     indice=_giro("stacca"))


def unisci(a: str, b: str) -> dict:
    ""
    a, b = _cattura_valida(a), _cattura_valida(b)
    if a == b:
        raise Rifiuto("coppia_non_valida")
    _catture_nell_indice(a, b)
    e = G.unisci(a, b, via="app")
    return _risposta("unisci", registrata=e["registrata"], id=e["id"], annulla=e["id"], messaggio=T.t("esito_unite"),
                     indice=_giro("unisci"))


def diverse(a: str, b: str) -> dict:
    ""
    a, b = _cattura_valida(a), _cattura_valida(b)
    if a == b:
        raise Rifiuto("coppia_non_valida")
    _catture_nell_indice(a, b)
    e = G.stacca(a, [b], via="app")
    ids = ",".join(e["id"])
    return _risposta("diverse", registrata=e["registrata"], id=ids, annulla=ids,
                     messaggio=_parola("esito_diverse", "esito_staccata"), indice=_giro("diverse"))


def principale(conversazione: str, cattura: str) -> dict:
    ""
    cattura = _cattura_valida(cattura)
    conv = S.id_conversazione((conversazione or "").strip())
    ix = _indice()
    try:
        if ix.conversazione_di(cattura) != conv:
            raise Rifiuto("cattura_fuori_dalla_registrazione")
    finally:
        ix.con.close()
    e = G.scegli_principale(conv, cattura, via="app")
    return _risposta("principale", registrata=e["registrata"], id=e["id"], annulla=e["id"],
                     messaggio=_parola("esito_principale", "azione_principale"), indice=_giro("principale"))




TIPI_AUTOMATICA = {"testo": "testo", "audio": "audio", "voci": "principale"}


def _cattura_della_registrazione(conversazione: str, cattura: str) -> tuple[str, str, dict]:
    ""

    cattura = _cattura_valida(cattura)
    conv = S.id_conversazione((conversazione or "").strip())
    ix = _indice()
    try:
        if ix.conversazione_di(cattura) != conv:
            raise Rifiuto("cattura_fuori_dalla_registrazione")
        c = ix.catture([cattura]).get(cattura) or {}
    finally:
        ix.con.close()
    return conv, cattura, c


def usa_testo(conversazione: str, cattura: str) -> dict:
    ""


    conv, cattura, c = _cattura_della_registrazione(conversazione, cattura)
    if not sb_audio._ha_testo(c):
        raise Rifiuto("senza_testo")
    e = G.scegli_testo(conv, cattura, via="app")
    return _risposta("usa_testo", registrata=e["registrata"], id=e["id"], annulla=e["id"],
                     messaggio=_parola("esito_testo", "esito_usa_testo"), indice=_giro("usa_testo"))


def usa_audio(conversazione: str, cattura: str) -> dict:
    ""

    conv, cattura, c = _cattura_della_registrazione(conversazione, cattura)
    if c.get("audio") not in ("sul_mac", "nella_fonte"):
        raise Rifiuto("senza_audio")
    e = G.scegli_audio(conv, cattura, via="app")
    return _risposta("usa_audio", registrata=e["registrata"], id=e["id"], annulla=e["id"],
                     messaggio=_parola("esito_audio", "esito_usa_audio"), indice=_giro("usa_audio"))


def automatica(conversazione: str, quale: str = "") -> dict:
    ""


    conv = S.id_conversazione((conversazione or "").strip())
    if quale and quale not in TIPI_AUTOMATICA:
        raise Rifiuto("niente_da_tornare")
    tipi = {TIPI_AUTOMATICA[quale]} if quale else set(TIPI_AUTOMATICA.values())
    ix = _indice()
    try:
        if ix.conversazione(conv) is None:
            raise Rifiuto("registrazione_sconosciuta")
        catture = {m["cattura"] for m in ix.membri([conv])}
    finally:
        ix.con.close()
    p = G.percorso_legami()
    righe, _ = G.leggi(p)
    gia = G.ritirate(righe)
    da_ritirare = [
        r["id"]
        for r in righe
        if r.get("tipo") in tipi
        and r.get("da") == "owner"
        and r.get("id") not in gia
        and (
            r.get("cattura") in catture or S.id_conversazione(r.get("conversazione") or "") == conv
        )
    ]
    if not da_ritirare:
        raise Rifiuto("niente_da_tornare")
    nuove = [G.nuova_riga("ritira", rif=i, da="owner", via="app") for i in da_ritirare]
    G.accoda(nuove, p)
    lette = {r.get("id") for r in G.leggi(p)[0]}
    return _risposta("automatica", registrata=all(r["id"] in lette for r in nuove),
                     id=",".join(r["id"] for r in nuove), ritirate=da_ritirare,
                     messaggio=_parola("esito_automatica"), indice=_giro("automatica"))


def annulla(rif: str) -> dict:
    ""

    ids = list(dict.fromkeys(x.strip() for x in (rif or "").split(",") if x.strip()))
    if not ids:
        raise Rifiuto("riga_non_trovata")
    p = G.percorso_legami()
    righe, _ = G.leggi(p)
    per_id = {r.get("id"): r for r in righe}
    gia = G.ritirate(righe)
    for i in ids:
        bersaglio = per_id.get(i)
        if bersaglio is None:
            raise Rifiuto("riga_non_trovata")
        if bersaglio.get("da") != "owner" or bersaglio.get("tipo") == "ritira":
            raise Rifiuto("si_annulla_solo_una_scelta_di_owner")
        if i in gia:
            raise Rifiuto("gia_annullata")
    nuove = [G.nuova_riga("ritira", rif=i, da="owner", via="app") for i in ids]
    G.accoda(nuove, p)
    lette = {r.get("id") for r in G.leggi(p)[0]}
    return _risposta("annulla", registrata=all(r["id"] in lette for r in nuove), id=",".join(r["id"] for r in nuove),
                     messaggio=_parola("esito_annullato", "azione_annulla_gesto"), indice=_giro("annulla"))





def rileggi() -> dict:
    ""


    rifiuto = _rifiuto_recente()
    if _giro_in_corso():
        indice = {"partito": False, "dopo_il_giro": False, "in_aggiornamento": True,
                  "frase": _parola("indice_aggiorno")}
        if rifiuto:
            indice["rifiutato"] = rifiuto
        return _risposta("rileggi", registrata=True, avviato=False, gia_in_corso=True, indice=indice,
                         messaggio=_parola("indice_aggiorno"))
    try:
        lancio = _lancia_indice("rileggi")
    except OSError:
        lancio = {"partito": False, "dopo_il_giro": False, "pid": 0}
    indice = {"partito": bool(lancio.get("partito")), "dopo_il_giro": bool(lancio.get("dopo_il_giro")),
              "in_aggiornamento": bool(lancio.get("partito") or lancio.get("dopo_il_giro")),
              "frase": _parola("indice_aggiorno") if lancio.get("pid") else ""}
    if rifiuto:
        indice["rifiutato"] = rifiuto
    return _risposta("rileggi", registrata=True, avviato=bool(lancio.get("pid")), gia_in_corso=False,
                     id=str(lancio.get("pid") or ""), indice=indice,
                     messaggio=rifiuto["frase"] if rifiuto else indice["frase"])





def _cartella_attivita() -> Path:
    ""


    return Path(os.environ.get("SB_ATTIVITA_DIR") or S.radice_dato() / "attivita")


def _sb_attivita() -> Any:
    ""


    cartella = _cartella_attivita()
    prima = os.environ.get("SB_ATTIVITA_DIR")
    os.environ["SB_ATTIVITA_DIR"] = str(cartella)
    try:
        spec = importlib.util.spec_from_file_location(
            "sb_attivita_dalla_zona", QUI / "sb_attivita.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
    finally:
        if prima is None:
            os.environ.pop("SB_ATTIVITA_DIR", None)
        else:
            os.environ["SB_ATTIVITA_DIR"] = prima
    mod.CARTELLA = cartella
    return mod


def task(conversazione: str, titolo: str = "") -> dict:
    ""


    ix = _indice()
    try:
        conv_id = sb_audio._risolvi(ix, conversazione)
        v = ix.conversazione(conv_id) if conv_id else None
    finally:
        ix.con.close()
    if v is None:
        raise Rifiuto("registrazione_sconosciuta")
    titolo = (titolo or "").strip() or (v.get("titolo") or "").strip()
    if not titolo:
        raise Rifiuto("titolo_vuoto")
    att = _sb_attivita()
    try:
        tid = att.crea({"titolo": titolo, "origine": {"fonte": ORIGINE_FONTE, "id": conv_id}})
    except att.Errore as e:
        raise Rifiuto("attivita") from e
    letta = tid in att._carica_di([tid], att._eventi())
    return _risposta("task", registrata=bool(letta), id=tid, messaggio=T.t("esito_task_fatta"),
                     registrazione=conv_id)



TITOLO_IMPEGNO_MAX = 160


def _titolo_da_impegno(che_cosa: str) -> str:
    t = " ".join((che_cosa or "").split())
    if len(t) <= TITOLO_IMPEGNO_MAX:
        return t
    return t[: TITOLO_IMPEGNO_MAX - 1].rsplit(" ", 1)[0].rstrip(" ,.;") + "…"


def task_da_impegno(conversazione: str, impegno: str, titolo: str = "") -> dict:
    ""







    ix = _indice()
    try:
        conv_id = sb_audio._risolvi(ix, conversazione)
        v = ix.conversazione(conv_id) if conv_id else None
        catture = [m["cattura"] for m in ix.membri([conv_id])] if v else []
    finally:
        ix.con.close()
    if v is None:
        raise Rifiuto("registrazione_sconosciuta")
    d = sb_audio.file_dei_temi(conv_id, catture)
    tema, imp = None, None
    for t in (d or {}).get("temi") or []:
        if t.get("delicato") or t.get("superato_da"):
            continue
        imp = next((i for i in t.get("impegni") or [] if i.get("impegno_id") == impegno), None)
        if imp is not None:
            tema = t
            break
    if tema is None or imp is None or not (imp.get("che_cosa") or "").strip():
        raise Rifiuto("impegno_sconosciuto")
    titolo = " ".join((titolo or "").split()) or _titolo_da_impegno(imp.get("che_cosa") or "")
    if not titolo:
        raise Rifiuto("titolo_vuoto")
    unita = (d or {}).get("unita_confini") or "secondi"
    giorno = sb_audio._giorno_iso((d or {}).get("data")) or sb_audio._giorno_iso(v.get("inizio"))
    dove = sb_audio._dove_dell_impegno(imp.get("minuto_s"), unita)
    descrizione = T.t(
        "impegno_descrizione" if dove else "impegno_descrizione_senza_punto",
        titolo=(v.get("titolo") or "").strip() or conv_id,
        giorno=T.data(giorno, anno=True) if giorno else "",
        tema=tema.get("titolo") or T.t("tema_senza_titolo"),
        dove=dove,
    )
    campi: dict = {
        "titolo": titolo,
        "descrizione": descrizione,
        "origine": {
            "fonte": sb_audio.ORIGINE_IMPEGNI,

            "id": sb_audio.origine_dell_impegno(conv_id, impegno),
        },
    }
    entro = sb_audio._giorno_iso(imp.get("entro"))
    if entro and entro >= datetime.date.today():
        campi["scadenza"] = entro.isoformat()
    att = _sb_attivita()
    pid = sb_audio.progetto_della_task(
        sb_audio.progetti_dei_temi([tema.get("tema_id") or ""]).get(tema.get("tema_id") or "", [])
    )
    if pid:
        try:
            campi["progetto"] = att._id_progetto(pid)
        except att.Errore:
            pid = None
    try:
        campi["origine"] = att._origine_da(campi["origine"]["fonte"], campi["origine"]["id"], None)
        with att._Lucchetto():

            c_era = att._task_dell_origine(
                att._eventi(), campi["origine"]["fonte"], campi["origine"]["id"]
            )
            if c_era is not None and c_era.get("eliminata"):
                raise Rifiuto("impegno_task_eliminata")
            if c_era is None:
                tid, _ = att._crea_dentro(campi)
    except att.Errore as e:
        raise Rifiuto("attivita") from e
    if c_era is not None:
        return _risposta("impegno", registrata=True, id=c_era["id"], messaggio=T.t("impegno_task_c_era"),
                         registrazione=conv_id, impegno=impegno, c_era=True)
    letta = tid in att._carica_di([tid], att._eventi())
    return _risposta("impegno", registrata=bool(letta), id=tid, messaggio=T.t("esito_task_fatta"),
                     registrazione=conv_id, impegno=impegno, progetto=pid or "", c_era=False)





def _modulo(nome: str) -> Any:
    try:
        return importlib.import_module(f"audio.{nome}")
    except ImportError as e:
        raise Rifiuto(f"{nome}_non_ancora") from e


def _data_a_vista(iso: str) -> str:
    ""
    d = sb_audio._dt(iso or "")
    if d is None:
        return ""
    return T.data(d.date(), anno=d.year != datetime.date.today().year)


def _esito_file(e: dict, ingressi: dict[str, dict]) -> dict:
    ""


    esito = e.get("esito") or ""
    if esito == "gia_c_era":
        inizio = e.get("inizio") or ""
        prima = ingressi.get(e.get("id") or "", {})
        debole = (prima.get("inizio_da") or e.get("inizio_da") or "") in S.INIZIO_DEBOLE
        giorno = "" if debole else _data_a_vista(inizio)
        parola = (
            T.t("file_doppio", data=giorno)
            if giorno
            else _parola("file_doppio_senza_data", "file_doppio", data="")
        )
    else:
        parola = {
            "entrato": "",
            "formato": T.t("file_formato"),
            "non_trovato": T.t("file_non_trovato"),
        }.get(esito, "")
    return {"id": e.get("id") or "", "nome": e.get("nome") or e.get("nome_origine") or "", "esito": esito,
            "trascrizione": e.get("trascrizione") or "", "messaggio": parola}


def _whisper_al_lavoro() -> bool:
    ""
    try:
        r = subprocess.run(
            ["pgrep", "-x", "whisper-cli"], capture_output=True, timeout=5, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


def _mac_occupato() -> bool:
    ""

    try:
        from sbk_resources import SEG_OK, pressure

        if pressure().seg_ratio >= SEG_OK:
            return True

    except Exception:  # noqa: BLE001
        pass
    return _whisper_al_lavoro()


def _parola_trascrizione() -> str:
    return T.t("file_in_coda") if _mac_occupato() else T.t("file_in_corso")


def _dopo_porta(esiti: list[dict], trascrivi: bool, gesto: str, au_porta: Any) -> dict:
    try:
        ingressi = au_porta.stato_ingressi() if hasattr(au_porta, "stato_ingressi") else {}

    except Exception:  # noqa: BLE001
        ingressi = {}
    fuori = [_esito_file(e if isinstance(e, dict) else S.a_dict(e), ingressi) for e in esiti or []]
    lanciate = False
    if trascrivi:
        au_trascrivi = _modulo("au_trascrivi")
        for e in fuori:
            if e["esito"] == "entrato" and e["trascrizione"] == "da_fare":
                au_trascrivi.lancia(e["id"])
                e["trascrizione"] = "in_coda"
                lanciate = True
    entrati = [e["id"] for e in fuori if e["esito"] == "entrato"]
    campi: dict[str, Any] = {"registrata": bool(entrati), "id": ",".join(entrati), "esiti": fuori,
                             "messaggio": _parola_trascrizione() if lanciate else ""}
    if entrati:
        campi["indice"] = _giro(gesto)
    return _risposta(gesto, **campi)


def aggiungi(percorsi: list[str], trascrivi: bool = False) -> dict:
    ""
    if not percorsi:
        raise Rifiuto("nessun_file")
    au_porta = _modulo("au_porta")
    return _dopo_porta(
        au_porta.aggiungi([Path(p) for p in percorsi]), trascrivi, "aggiungi", au_porta
    )


def porta_dentro(trascrivi: bool = False) -> dict:
    au_porta = _modulo("au_porta")
    return _dopo_porta(au_porta.porta_dentro(), trascrivi, "porta_dentro", au_porta)


def _trascrivi_chiamata(cattura: str) -> dict:
    ""



    ix = _indice()
    try:
        c = ix.catture([cattura]).get(cattura)
    finally:
        ix.con.close()
    if not c:
        raise Rifiuto("cattura_sconosciuta")
    canale = sb_audio.CHIAMATE_DA_TRASCRIVERE.get(S.fonte_di(cattura))
    if canale and (c.get("canale") or "") != canale:

        raise Rifiuto("si_trascrivono_solo_i_file_aggiunti")
    au_trascrivi = _modulo("au_trascrivi")
    if not hasattr(au_trascrivi, "e_chiamata"):
        raise Rifiuto("au_trascrivi_chiamate_non_ancora")
    s = au_trascrivi.stato(cattura)
    if s.get("errore") == "non_trovato":
        raise Rifiuto("cattura_sconosciuta")
    if s.get("stato") == "pronta" or (c.get("testo_fatto_da") or "") == "zona":
        return _risposta("trascrivi", id=cattura, pid=0, messaggio=T.t("chiamata_fatta"))
    if sb_audio._ha_testo(c):
        return _risposta(
            "trascrivi", id=cattura, pid=0, rileggi=False, messaggio=T.t("chiamata_non_serve")
        )
    if c.get("audio") != "sul_mac" or au_trascrivi.audio_chiamata(cattura) is None:
        raise Rifiuto("senza_audio", "gesto_no_chiamata_senza_audio")
    occupato = _mac_occupato()
    pid = au_trascrivi.lancia(cattura)
    return _risposta("trascrivi", registrata=bool(pid), id=cattura, pid=pid,
                     messaggio=T.t("chiamata_in_coda") if occupato else T.t("chiamata_in_corso"))


def trascrivi(cattura: str) -> dict:
    ""



    cattura = _cattura_valida(cattura)
    if S.fonte_di(cattura) in sb_audio.CHIAMATE_DA_TRASCRIVERE:
        return _trascrivi_chiamata(cattura)
    if S.fonte_di(cattura) not in ("porta", "voicememos"):
        raise Rifiuto("si_trascrivono_solo_i_file_aggiunti")
    au_trascrivi = _modulo("au_trascrivi")
    s = au_trascrivi.stato(cattura) if hasattr(au_trascrivi, "stato") else {}
    if s.get("errore") == "non_trovato":
        raise Rifiuto("non_trovato")
    if S.fonte_di(cattura) == "voicememos" and s.get("stato") != "pronta":
        from audio.lettori import memo

        if memo.audio_di(cattura) is None:
            raise Rifiuto("non_trovato")
    if s.get("stato") == "non_serve":
        return _risposta(
            "trascrivi", id=cattura, pid=0, rileggi=False, messaggio=T.t("file_non_serve")
        )
    if s.get("stato") == "pronta":
        return _risposta("trascrivi", id=cattura, pid=0, messaggio=T.t("file_fatto"))
    occupato = _mac_occupato()
    pid = au_trascrivi.lancia(cattura)
    return _risposta("trascrivi", registrata=bool(pid), id=cattura, pid=pid,
                     messaggio=T.t("file_in_coda") if occupato else T.t("file_in_corso"))


def completa(cattura: str, inizio: str) -> dict:
    ""


    cattura = _cattura_valida(cattura)
    try:
        d = datetime.datetime.fromisoformat((inizio or "").strip().replace("Z", "+00:00"))
    except ValueError as e:
        raise Rifiuto("data_non_valida") from e
    d = d.astimezone() if d.tzinfo else d.replace(tzinfo=_adesso().tzinfo)
    if d > _adesso() + datetime.timedelta(seconds=FUTURO_TOLLERANZA_S):
        raise Rifiuto("data")
    au_porta = _modulo("au_porta")
    fa = getattr(au_porta, "completa", None)
    if fa is None:
        raise Rifiuto("au_porta_completa_non_ancora")
    e = fa(cattura, inizio=d.isoformat())
    e = e if isinstance(e, dict) else {}
    if not e.get("ok"):


        errore = e.get("errore") or ""
        if errore == "non_trovato":
            raise Rifiuto("non_trovato")
        if errore == "data":
            raise Rifiuto("data" if e.get("perche") == "futuro" else "data_non_valida")
        raise Rifiuto("altro")
    registrata = bool(e.get("registrata", True))
    locale = d.astimezone()
    parola = T.t("file_data_confermata", data=T.data(locale.date(), anno=locale.year != _adesso().year),
                 ora=sb_audio._ora(locale))
    campi: dict[str, Any] = {"registrata": registrata, "id": cattura, "messaggio": parola}
    if registrata:
        campi["indice"] = _giro(
            "completa"
        )
    return _risposta("completa", **campi)





def esegui(argv: list[str]) -> dict:
    ""
    pos, opz = sb_audio._argomenti(argv)
    gesto = pos[0] if pos else ""
    args = pos[1:]
    try:
        if gesto == "stacca" and len(args) == 1:
            return stacca(args[0])
        if gesto == "unisci" and len(args) == 2:
            return unisci(args[0], args[1])
        if gesto == "diverse" and len(args) == 2:
            return diverse(args[0], args[1])
        if gesto == "principale" and len(args) == 2:
            return principale(args[0], args[1])
        if gesto == "annulla" and len(args) == 1:
            return annulla(args[0])
        if gesto == "rileggi" and not args:
            return rileggi()
        if gesto == "task" and args:
            return task(args[0], " ".join(args[1:]))
        if gesto == "impegno" and len(args) >= 2:
            return task_da_impegno(args[0], args[1], " ".join(args[2:]))
        if gesto == "aggiungi":
            return aggiungi(args, bool(opz.get("trascrivi")))
        if gesto == "porta_dentro" and not args:
            return porta_dentro(bool(opz.get("trascrivi")))
        if gesto == "trascrivi" and len(args) == 1:
            return trascrivi(args[0])
        if gesto == "completa" and len(args) == 1:
            return completa(args[0], str(opz.get("inizio") or ""))
        if gesto == "usa_testo" and len(args) == 2:
            return usa_testo(args[0], args[1])
        if gesto == "usa_audio" and len(args) == 2:
            return usa_audio(args[0], args[1])
        if gesto == "automatica" and 1 <= len(args) <= 2:
            return automatica(args[0], args[1] if len(args) > 1 else "")
        if gesto == "regole" and not args:


            return sb_audio.esegui(["regole"])
    except Rifiuto as r:
        return _no(gesto, r.chiave, r.parola)
    except G.RigaNonValida as e:
        return _no(gesto, str(e))
    return _no(gesto or "", "gesto_sconosciuto")


def main(argv: list[str]) -> int:
    if argv[:1] == ["--giro-dopo"]:
        pid = argv[1] if len(argv) > 1 else ""
        return _aspetta_e_gira(int(pid) if pid.isdigit() else 0)
    print(json.dumps(esegui(argv), ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
