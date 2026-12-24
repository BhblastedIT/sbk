""

























































from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
import math
import re
import sys
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from audio import au_scheda as S
from audio.lettori import minuti_da_inizi

FONTE = "plaud"

DICHIARA: dict[str, Any] = {
    "fonte": FONTE,
    "canali": ["plaud"],
    "sa_dare": {
        "inizio": True,
        "durata": True,
        "audio": "nella_fonte",
        "testo": True,
        "tempi": "inizio_e_fine",
        "voci_separate": True,
        "nomi": "lavoro_dei_nomi",
        "presenti": False,
        "riassunto": True,
        "link_fuori": True,
        "lingua": False,
    },
    "legge": [
        "plaud/quadro/quadro.json",
        "plaud/raw/_file_index.json",
        "plaud/raw/_coverage.json",
        "plaud/raw/*.txt",
        "plaud/raw/*.json",
        "plaud/quadro/proposte.json",
        "plaud/quadro/letture-cieche.json",
        "plaud/quadro/conferme-owner.jsonl",
        "plaud/quadro/lotti.json",
        "plaud/quadro/domande.json",
        "plaud/quadro/temi.json",
        "plaud/quadro/gemelli.jsonl",
        "plaud/riassunti/*.json",
    ],

    "pesante": True,
}


LINK = "https://web.plaud.ai/file/{id}"

MINUTI_VOCE = 0.5

MINUTI_VUOTA = 1.0


SOGLIA_TELEFONO = 0.5

NON_PERSONE = ("rumore", "cameriere")


GRADO_DA_CORSIA = {
    "confermata da te": ("da_te", "owner"),
    "letto, sicuro": ("letto_sicuro", "lettore"),
    "letto, forse": ("letto_forse", "lettore"),
    "proposto": ("proposto", "modello"),
    "te lo chiedo": ("da_chiedere", "modello"),
    "ipotesi": ("ipotesi", "modello"),
    "voce di fondo": ("fondo", ""),
    "non so chi è": ("non_so", ""),
}







GRADO_DA_RIGA = {
    "owner": "da_te",
    "verifica": "letto_sicuro",
    "lettore": "letto_sicuro",
    "impronta_titolare": "letto_sicuro",
    "dominante_verificato": "letto_sicuro",
    "modello": "proposto",
    "noi": "proposto",
    "prova": "proposto",
    "plaud": "piattaforma",
}

CLASSI_NOME = ("nome", "owner")



_GENERICA = re.compile(r"^speaker\s*\d+$", re.I)
NON_NOMI_RIGA = (
    "r",
    "rumore",
    "voce di fondo inutile",
    "varie",
    "demo",
    "speaker",
    "unknown",
    "sconosciuto",
)



_ACCANTO = {
    "plaud_elenco": ("plaud_raw", "_file_index.json"),
    "plaud_coverage": ("plaud_raw", "_coverage.json"),
    "plaud_lotti": ("plaud_quadro_dir", "lotti.json"),
    "plaud_audio": ("plaud", "audio"),
}


def _p(nome: str, radice: Path) -> Path:
    if nome in S.RELATIVI:
        return S.percorso(nome, radice)
    base, file = _ACCANTO[nome]
    return S.percorso(base, radice) / file


def _json(p: Path, vuoto: Any) -> Any:
    ""
    try:
        x = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vuoto
    return x if isinstance(x, type(vuoto)) else vuoto


def _righe_jsonl(p: Path) -> Iterator[dict]:
    try:
        righe = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for riga in righe:
        try:
            d = json.loads(riga)
        except ValueError:
            continue
        if isinstance(d, dict):
            yield d


def _ora(ms: float | int | None = None, locale: str = "") -> str:
    ""
    try:
        if ms:
            return (
                dt.datetime.fromtimestamp(float(ms) / 1000)
                .astimezone()
                .isoformat(timespec="seconds")
            )
        if locale:
            return dt.datetime.fromisoformat(locale).astimezone().isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return ""
    return ""


def _impronta(*pezzi: Any) -> str:
    return hashlib.sha256(
        json.dumps(pezzi, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()[:20]




_SB_PLAUD: list[Any] = []


def _sb_plaud() -> Any | None:
    ""
    if _SB_PLAUD:
        return _SB_PLAUD[0]
    mod = sys.modules.get("sb_plaud")
    if mod is None:
        cartella = Path(__file__).resolve().parents[2] / "secondbrain"
        try:
            if str(cartella) not in sys.path:
                sys.path.insert(0, str(cartella))
            spec = importlib.util.spec_from_file_location("sb_plaud", cartella / "sb_plaud.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            sys.modules["sb_plaud"] = mod
        except Exception as e:
            print(
                f"plaud reader: sb_plaud.py does not load, {type(e).__name__}: {e}",
                file=sys.stderr,
            )
            mod = None
    _SB_PLAUD.append(mod)
    return mod


def _risposte(sbp: Any, conferme: Path) -> dict:
    ""
    mod = sbp.pl_conferme() if sbp is not None else None
    if mod is None:
        return dict(sbp.SENZA_RISPOSTE) if sbp is not None else {}
    righe = mod.leggi(conferme)
    st = mod.stato(righe)
    return {"lette": True, "voci": st["voci"], "registrazioni": st["confermate"], "assenti": st["assenti"],
            "righe": st["vive"], "su": len({f for f, _ in st["voci"]}), "domande": st["risposte"],
            "per_id": {r["id"]: r for r in righe}}


def _vista(slot: str, qv: dict, pv: dict | None) -> dict:
    ""
    if pv is None:
        return {
            "slot": slot,
            "minuti": qv.get("minuti") or 0,
            "nome": "",
            "lane": None,
            "confermato": False,
        }
    pr = pv.get("proposta") or {}
    return {"slot": slot, "minuti": pv.get("minuti") if pv.get("minuti") is not None else qv.get("minuti") or 0,
            "nome": pr.get("nome") or "", "lane": pv.get("lane"), "fiducia": pr.get("fiducia"), "tipo": pv.get("tipo"),
            "gruppo": pv.get("gruppo"), "owner": pv.get("owner"), "suono": pv.get("suono"), "stile_p": pv.get("stile_p"),
            "confermato": bool(pv.get("confermato_da_owner"))}


def grado_voce(
    sbp: Any, file_id: str, v: dict, letture: dict, risposte: dict
) -> tuple[str, str, str]:
    ""
    if sbp is None or not risposte:
        return "non_so", "", ""
    out = sbp._voce_risposta(file_id, v, letture, risposte, [])
    corsia = out.get("corsia") or ""
    grado, da = GRADO_DA_CORSIA.get(corsia, ("non_so", ""))
    nome = out.get("nome_pieno") or ""
    owner = risposte["voci"].get((file_id, v.get("slot") or "")) or {}
    if grado == "da_te" and (owner.get("non_persona") or nome.lower() in NON_PERSONE):
        return "fondo", "owner", ""
    if grado == "non_so":
        esclusi = [*(owner.get("non_e") or []), *(risposte["assenti"].get(file_id) or {})]
        lettura = (letture.get(file_id) or {}).get(v.get("slot") or "") or {}
        if (
            v.get("nome")
            and (v.get("lane") or "") not in ("AUTO", "CONFERMA")
            and not v.get("confermato")
            and not owner.get("nome")
            and lettura.get("certezza") not in sbp.CERTEZZE
            and (v.get("nome") or "").lower() not in NON_PERSONE
            and not any(sbp._stessa_persona(v.get("nome"), e) for e in esclusi)
        ):

            return "ipotesi", "modello", ""
        return "non_so", "", ""
    if grado == "fondo":
        return "fondo", da, ""
    return grado, da, nome


def _segni(v: dict, owner: dict, grado: str, sbp: Any = None) -> list[str]:
    su = v.get("suono") or {}
    out = []
    if v.get("tipo") == "mista" or owner.get("voce_mista"):
        out.append("mista")
    if grado == "fondo" or v.get("tipo") == "fondo":
        out.append("fondo")
    if float(su.get("telefono") or 0) >= SOGLIA_TELEFONO:
        out.append("telefono")

    soglia = getattr(sbp, "SOGLIA_TUA_VOCE", None) if sbp is not None else None
    if isinstance(soglia, int | float) and float(su.get("owner_coseno") or 0) >= soglia:
        out.append("ha_la_tua_voce")
    return out





def grezzi(radice: Path | None = None) -> dict[str, str]:
    ""
    out: dict[str, str] = {}
    raw = S.percorso("plaud_raw", radice)
    for t in sorted(raw.glob("*.txt")) if raw.exists() else []:
        if t.name.startswith(("_", ".")):
            continue
        try:
            with open(t, encoding="utf-8", errors="replace") as fp:
                for _ in range(6):
                    riga = fp.readline()
                    if riga.startswith("# ID:"):
                        out.setdefault(riga[5:].strip(), t.stem)
                        break
        except OSError:
            continue
    return out


def _gemelli(radice: Path) -> dict[str, list[str]]:
    ""
    out: dict[str, list[str]] = {}
    for d in _righe_jsonl(S.percorso("plaud_gemelli", radice)):
        f, fonte = d.get("file_id"), d.get("fonte")
        if isinstance(f, str) and isinstance(fonte, str) and fonte not in out.setdefault(f, []):
            out[f].append(fonte)
    return out


def _episodi_anni(radice: Path) -> list[Path]:
    d = S.percorso("kb_episodi", radice)
    try:
        return sorted(p for p in d.iterdir() if p.is_dir())
    except OSError:
        return []


def episodio(record_kb: str, anni: list[Path]) -> tuple[str, bool | None]:
    ""

    if not record_kb:
        return "", None
    ep = "ep_" + hashlib.sha256(f"plaud|{record_kb}".encode()).hexdigest()[:16]
    if not anni:
        return ep, None
    return ep, any((a / f"{ep}.json").exists() for a in anni)


def _stato_fonte(
    fid: str, q: dict | None, fallite: set[str], minuti_grezzo: dict[str, float] | None = None
) -> str:
    ""




    if q is not None and q.get("sostituita_da"):
        return "sostituita"
    if fid in fallite:
        return "fallita"
    if q is None:
        return "non_ancora_letta"
    if minuti_grezzo is not None:
        if not minuti_grezzo:
            return "trascritta"
        minuti = list(minuti_grezzo.values())
    else:
        minuti = [float(v.get("minuti") or 0) for v in q.get("voci") or []]


    if not any(m >= MINUTI_VOCE for m in minuti) and sum(minuti) < MINUTI_VUOTA:
        return "vuota"
    return "trascritta"


def _minuti_dal_grezzo(p: Path) -> dict[str, float] | None:
    ""


    segmenti = [s for s in _segmenti(p) if str(s.get("content") or "").strip()]
    if not segmenti or any(_num(s.get("end_time")) > 0 for s in segmenti):
        return None
    if not any(_num(s.get("start_time")) > 0 for s in segmenti):
        return {}
    return minuti_da_inizi(
        (_num(s.get("start_time")) / 1000, voce_della_battuta(s), str(s.get("content") or ""))
        for s in segmenti
    )


def _num(x: Any) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def voce_della_battuta(s: dict) -> str:
    ""



    return str(s.get("original_speaker") or s.get("speaker") or "?")


def _norma_etichetta(et: str) -> str:
    ""

    n = unicodedata.normalize("NFKD", et or "").encode("ascii", "ignore").decode()
    n = n.replace(".", " ").replace("_", " ")
    return re.sub(r"\s+", " ", n).strip().lower()


def e_un_nome(etichetta: str) -> bool:
    ""

    n = _norma_etichetta(etichetta)
    return not (
        not n or _GENERICA.match(n) or n in NON_NOMI_RIGA or n.startswith("misto") or len(n) <= 1
    )


def nome_della_battuta(s: dict) -> str:
    ""



    et = s.get("speaker")
    if not isinstance(et, str):
        return ""
    et = et.strip()
    return et if et and e_un_nome(et) else ""


def _parti_scritte(
    minuti: float | None, x: dict, grado: str, da: str
) -> list[tuple[float | None, str, str]]:
    ""





    if grado not in S.GRADI_SICURI_RIGA or "minuti_da" not in x or minuti is None:
        return [(minuti, grado, da)]
    md = x.get("minuti_da")
    if not isinstance(md, int | float) or isinstance(md, bool) or not math.isfinite(md) or md < 0:
        return [(minuti, GRADO_DA_RIGA["plaud"], "plaud")]
    scritti = round(float(md), 1)
    resto = round(minuti - scritti, 1)
    if resto <= 0:
        return [(minuti, grado, da)]
    parti = [(scritti, grado, da)] if scritti > 0 else []
    return [*parti, (resto, GRADO_DA_RIGA["plaud"], "plaud")]


def nomi_righe_di(qv: dict, sbp: Any = None, esclusi: Any = ()) -> list[dict]:
    ""








    out: list[dict] = []
    nome_titolare = str(getattr(sbp, "NOME_OWNER", "") or "") if sbp is not None else ""
    via = [str(e) for e in esclusi or () if isinstance(e, str) and e.strip()]
    for x in qv.get("righe_nomi") or []:
        if not isinstance(x, dict):
            continue
        da = str(x.get("da") or "")
        et = x.get("etichetta") if isinstance(x.get("etichetta"), str) else ""
        et = et.strip()
        try:
            minuti: float | None = (
                round(float(x["minuti"]), 1) if x.get("minuti") is not None else None
            )
        except (TypeError, ValueError):
            minuti = None
        if x.get("classe") in CLASSI_NOME and et:
            nome = nome_titolare if (x.get("classe") == "owner" and nome_titolare) else et
            if not any(S.stessa_persona(n, e) for n in (nome, et) for e in via):
                grado = GRADO_DA_RIGA.get(da, "proposto")
                for m, g, d in _parti_scritte(minuti, x, grado, da):
                    out.append({"nome": nome, "minuti": m, "grado": g, "da": d, "etichetta": et})
                continue
        out.append({"nome": "", "minuti": minuti, "grado": "non_so", "da": da, "etichetta": et})
    return out


def domande_di(
    radice: Path,
) -> tuple[dict[tuple[str, str], str], set[tuple[str, str]], dict[str, int]]:
    ""


    in_coda: dict[tuple[str, str], str] = {}
    a_vista_voce: set[tuple[str, str]] = set()
    a_vista_file: dict[str, int] = {}
    for d in _json(S.percorso("plaud_domande", radice), {}).get("domande") or []:
        if not isinstance(d, dict) or not isinstance(d.get("file_id"), str) or not d.get("file_id"):
            continue
        f, slot = d["file_id"], d.get("slot") or ""
        if slot and d.get("id"):
            in_coda.setdefault((f, slot), d["id"])
        if d.get("a_vista") is True:
            a_vista_file[f] = a_vista_file.get(f, 0) + 1
            if slot:
                a_vista_voce.add((f, slot))
    return in_coda, a_vista_voce, a_vista_file


def _con_campi(oggetto: Any, **campi: Any) -> Any:
    ""

    noti = {f.name for f in dataclasses.fields(oggetto)}
    for k, v in campi.items():
        if k in noti:
            setattr(oggetto, k, v)
    return oggetto





def elenca(
    impronte_prima: dict[str, str] | None = None, radice: Path | None = None
) -> Iterator[S.Cattura | S.Voce | S.Esito]:
    ""
    radice = radice or S.radice_dato()
    prima = {k: v for k, v in (impronte_prima or {}).items() if S.fonte_di(k) == FONTE}
    esito = S.Esito(fonte=FONTE)
    qp = S.percorso("plaud_quadro", radice)
    quadro = _json(qp, {})
    elenco_l = _json(_p("plaud_elenco", radice), [])
    if not quadro and not elenco_l:
        if qp.exists():
            esito.ok = False
            esito.errors.append("quadro.json cannot be read")
        esito.detail = "no Plaud recording"
        esito.sparite = len(prima)
        yield esito
        return
    regs = [r for r in quadro.get("registrazioni") or [] if isinstance(r, dict) and r.get("id")]
    nel_quadro = {r["id"]: r for r in regs}
    elenco = {
        r["id"]: r
        for r in elenco_l
        if isinstance(r, dict) and isinstance(r.get("id"), str) and not r.get("is_trash")
    }
    cov = _json(_p("plaud_coverage", radice), {})
    fallite = {
        x.get("id")
        for x in cov.get("fallite_su_plaud_elenco") or []
        if isinstance(x, dict) and x.get("id")
    }
    nomi_grezzi = grezzi(radice)
    raw = S.percorso("plaud_raw", radice)

    sbp = _sb_plaud()
    if sbp is None:
        esito.degraded = True
        esito.errors.append("sb_plaud.py does not load: voices without a grade")
    risposte = _al_riparo(
        esito,
        "the owner's answers",
        lambda: _risposte(sbp, S.percorso("plaud_conferme", radice)),
        {},
    )
    letture = {
        k: x["voci"]
        for k, x in _json(S.percorso("plaud_letture", radice), {}).items()
        if isinstance(x, dict) and isinstance(x.get("voci"), dict)
    }
    partite = {
        i
        for lt in _json(_p("plaud_lotti", radice), [])
        if isinstance(lt, dict)
        for i in lt.get("ids") or []
        if isinstance(i, str)
    }
    proposte: dict[tuple[str, str], dict] = {}
    for v in _json(S.percorso("plaud_proposte", radice), {}).get("voci") or []:
        if isinstance(v, dict) and v.get("file_id") and v.get("slot"):
            proposte[(v["file_id"], v["slot"])] = v
    domande, a_vista_voce, a_vista_file = domande_di(radice)
    temi = {
        t["id"]: t.get("tema") or ""
        for t in _json(S.percorso("plaud_temi", radice), {}).get("temi") or []
        if isinstance(t, dict) and t.get("id")
    }
    gemelli = _gemelli(radice)
    riass = S.percorso("plaud_riassunti", radice)
    riassunti = {p.stem for p in riass.glob("*.json")} if riass.exists() else set()
    aud = _p("plaud_audio", radice)
    audio_mac = {p.stem: p for p in aud.iterdir() if p.is_file()} if aud.exists() else {}
    anni = _episodi_anni(radice)

    ordine = [r["id"] for r in regs] + [i for i in elenco if i not in nel_quadro]
    for fid in ordine:
        try:
            cattura, voci = _cattura(
                fid, nel_quadro.get(fid), elenco.get(fid), radice, raw, nomi_grezzi, fallite, sbp,
                risposte, letture, partite, proposte, domande, temi, gemelli, riassunti, audio_mac, anni,
                a_vista_voce, a_vista_file,
            )
        except Exception as e:
            esito.saltate.append(S.Saltata(chiave=fid, perche=f"{type(e).__name__}: {e}"))
            continue
        vecchia = prima.pop(cattura.id, None)
        if vecchia is None:
            esito.nuove += 1
        elif vecchia == cattura.impronta:
            esito.uguali += 1
        else:
            esito.cambiate += 1
        esito.records += 1
        yield cattura
        yield from voci
    esito.sparite = len(prima)
    esito.detail = f"{esito.records} Plaud recordings, {len(nel_quadro)} read by the round"
    yield esito


def _al_riparo(esito: S.Esito, cosa: str, fa: Any, vuoto: Any) -> Any:
    try:
        return fa()
    except Exception as e:
        esito.degraded = True
        esito.errors.append(f"{cosa} cannot be read: {type(e).__name__}: {e}")
        return vuoto


def _cattura(
    fid: str, q: dict | None, e: dict | None, radice: Path, raw: Path, nomi_grezzi: dict[str, str],
    fallite: set[str], sbp: Any, risposte: dict, letture: dict, partite: set[str],
    proposte: dict, domande: dict, temi: dict, gemelli: dict, riassunti: set[str],
    audio_mac: dict[str, Path], anni: list[Path],
    a_vista_voce: set[tuple[str, str]] | None = None, a_vista_file: dict[str, int] | None = None,
) -> tuple[S.Cattura, list[S.Voce]]:
    e = e or {}
    a_vista_voce = a_vista_voce or set()
    cid = S.id_cattura(FONTE, fid)
    stem = nomi_grezzi.get(fid, "")
    durata = (
        float(q["durata_min"]) * 60
        if q is not None and q.get("durata_min") is not None
        else (float(e["duration_sec"]) if e.get("duration_sec") is not None else None)
    )
    tipo_quadro = (q or {}).get("tipo") or {1: "registratore", 102: "app", 101: "audio importato", 1000: "esempio di Plaud"}.get(e.get("scene"), "")
    inizio = _ora(e.get("st"), (q or {}).get("inizio") or "")
    ep, esiste = episodio(stem, anni)
    testo_in = ""
    minuti_grezzo: dict[str, float] | None = None
    if stem and (raw / f"{stem}.json").exists():
        testo_in = str((raw / f"{stem}.json").relative_to(radice))

        if q is not None and not any(
            (v.get("minuti") or 0) >= MINUTI_VOCE for v in q.get("voci") or []
        ):
            minuti_grezzo = _minuti_dal_grezzo(raw / f"{stem}.json")
    elif stem:
        testo_in = str((raw / f"{stem}.txt").relative_to(radice))
    a = audio_mac.get(fid)
    c = S.Cattura(
        id=cid,
        fonte=FONTE,
        canale="plaud",
        record_kb=stem,
        chiave_gemelli=fid,
        come_registrata=S.COME_REGISTRATA_DA_QUADRO.get(tipo_quadro, ""),
        inizio=inizio,
        inizio_da="fonte" if inizio else "",
        durata_s=durata,
        titolo=(q or {}).get("titolo") or e.get("filename") or "",
        audio="sul_mac" if a else "nella_fonte",
        audio_in=str(a.relative_to(radice)) if a else "",
        testo_in=testo_in,
        tempi=(
            "nessuno"
            if not testo_in or minuti_grezzo == {}
            else "solo_inizio"
            if minuti_grezzo is not None
            else "inizio_e_fine"
        ),
        riassunto_in=str(S.percorso("plaud_riassunti", radice).relative_to(radice) / f"{fid}.json")
        if fid in riassunti
        else "",
        tema=temi.get(fid, ""),
        link_fuori=LINK.format(id=fid),
        episodio_kb=ep,
        episodio_esiste=esiste,
        stato_fonte=_stato_fonte(fid, q, fallite, minuti_grezzo),
    )
    _con_campi(c, domande_a_vista=(a_vista_file or {}).get(fid, 0))
    plaud: dict[str, Any] = {"gemelli": gemelli.get(fid, [])}
    voci: list[S.Voce] = []
    if q is not None:
        plaud.update(
            {
                "sostituita_da": list(q.get("sostituita_da") or []),
                "una_voce_sola": bool(q.get("una_voce_sola")),
                "n_voci_plaud": len(q.get("voci") or []),
                "trascritta_da": q.get("trascritta_da") or "",
                "registratore": q.get("registratore") or "",
                "tipo_quadro": tipo_quadro,
                "contesto": q.get("contesto") or {},
            }
        )
        for qv in q.get("voci") or []:
            slot = qv.get("voce") or ""
            if not slot:
                continue
            v = _vista(slot, qv, proposte.get((fid, slot)))
            grado, da, nome = grado_voce(sbp, fid, v, letture, risposte)
            owner = (risposte.get("voci") or {}).get((fid, slot)) or {}
            minuti = v.get("minuti")
            if minuti_grezzo is not None:

                minuti = minuti_grezzo.get(slot, 0.0) if minuti_grezzo else None
            voce = S.Voce(
                cattura_id=cid,
                voce=slot,
                minuti=float(minuti) if minuti is not None else None,
                nome=nome,
                grado=grado,
                grado_da=da,
                segni=_segni(v, owner, grado, sbp),
                domanda=domande.get((fid, slot), ""),
            )
            voci.append(
                _con_campi(
                    voce,
                    domanda_a_vista=(fid, slot) in a_vista_voce,


                    nomi_righe=nomi_righe_di(
                        qv,
                        sbp,
                        esclusi=[
                            *(owner.get("non_e") or []),
                            *((risposte.get("assenti") or {}).get(fid) or {}),
                        ],
                    ),
                )
            )
        c.voci_separate = bool(voci)
        c.n_voci = (
            len(voci)
            if minuti_grezzo == {}
            else sum(1 for v in voci if (v.minuti or 0) >= MINUTI_VOCE)
        )
        if sbp is not None and risposte:
            riga = sbp._stato_riga({"id": fid}, q, letture, risposte, partite)
            c.stato_nomi = S.STATI_NOMI_DA_RIGA_PLAUD.get(riga, "")
    else:
        plaud["tipo_quadro"] = tipo_quadro
    c.plaud = plaud
    file_stat = [S.impronta_file(raw / f"{stem}{x}") for x in (".txt", ".json")] if stem else []
    c.impronta = _impronta(S.a_dict(c), [S.a_dict(v) for v in voci], file_stat)
    return c, voci




_MAPPE: dict[tuple[str, str, str], tuple[dict[str, str], dict[str, float]]] = {}


def _mappe(radice: Path) -> tuple[dict[str, str], dict[str, float]]:
    raw = S.percorso("plaud_raw", radice)
    el = _p("plaud_elenco", radice)
    chiave = (str(radice), S.impronta_file(raw), S.impronta_file(el))
    if chiave not in _MAPPE:
        ore = {
            r["id"]: float(r.get("st") or 0) / 1000
            for r in _json(el, [])
            if isinstance(r, dict) and isinstance(r.get("id"), str)
        }
        _MAPPE.clear()
        _MAPPE[chiave] = (grezzi(radice), ore)
    return _MAPPE[chiave]


def _file_di(cattura_id: str, radice: Path) -> tuple[Path | None, float]:
    ""
    fid = S.cattura_di(cattura_id).split(":", 1)[-1]
    nomi, ore = _mappe(radice)
    stem, st = nomi.get(fid), ore.get(fid, 0.0)
    if not stem:
        return None, st
    p = S.percorso("plaud_raw", radice) / f"{stem}.json"
    return (p if p.exists() else None), st


def _segmenti(p: Path | None) -> list[dict]:
    x = _json(p, []) if p is not None else []
    return [s for s in x if isinstance(s, dict)]


def parole(cattura_id: str, radice: Path | None = None) -> list[tuple[float, str, str]]:
    ""

    from audio import au_parlato

    p, st = _file_di(cattura_id, radice or S.radice_dato())
    if p is None or not st:
        return []
    return au_parlato.da_battute(
        (
            st + float(s.get("start_time") or 0) / 1000,
            voce_della_battuta(s),
            s.get("content") or "",
        )
        for s in _segmenti(p)
    )


def testo(cattura_id: str, radice: Path | None = None, testo_in: str = "") -> list[S.Battuta]:
    ""

    radice = radice or S.radice_dato()
    if testo_in.endswith(".json"):
        p: Path | None = radice / testo_in
    else:
        p, _st = _file_di(cattura_id, radice)
    out = []
    segmenti = _segmenti(p)

    con_tempi = any(_num(s.get("end_time")) > 0 or _num(s.get("start_time")) > 0 for s in segmenti)
    for s in segmenti:
        t = (s.get("content") or "").strip()
        if not t:
            continue
        a = s.get("end_time")
        b = S.Battuta(

            voce=voce_della_battuta(s),
            testo=t,
            da_s=float(s.get("start_time") or 0) / 1000 if con_tempi else None,
            a_s=float(a) / 1000 if a is not None and con_tempi else None,
        )


        out.append(_con_campi(b, nome=nome_della_battuta(s)))
    return out


def conta(radice: Path | None = None) -> dict[str, Any]:
    ""
    from collections import Counter

    stati, gradi, come = Counter(), Counter(), Counter()
    esito = None
    for x in elenca({}, radice):
        if isinstance(x, S.Cattura):
            stati[x.stato_fonte] += 1
            come[x.come_registrata or "?"] += 1
        elif isinstance(x, S.Voce):
            gradi[x.grado] += 1
        else:
            esito = x
    return {"stato_fonte": dict(stati), "gradi": dict(gradi), "come_registrata": dict(come),
            "esito": S.a_dict(esito) if esito else None}
