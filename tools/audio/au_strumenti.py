""


































from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from audio import au_scheda as S
from audio import au_servizi as SV

_TOOLS = Path(__file__).resolve().parents[1]
for _p in (_TOOLS, _TOOLS / "secondbrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import sb_parole  # noqa: E402
import sorgenti  # noqa: E402




STRUMENTI: tuple[dict[str, Any], ...] = (
    {
        "id": "plaud",
        "fonte": "plaud",
        "canale": "",
        "registro": "plaud",
        "nome": "fonte_plaud",
        "cartelle": ("plaud_raw",),
        "sa_dare": {"audio": "in_parte", "testo": "si", "voci_separate": "si", "nomi": "si"},
        "manca": ("manca_audio",),
    },
    {

        "id": "tactiq",
        "fonte": "tactiq",
        "canale": "",
        "registro": "tactiq",
        "nome": "fonte_tactiq",
        "cartelle": ("tactiq_raw",),
        "sa_dare": {"audio": "no", "testo": "si", "voci_separate": "si", "nomi": "si"},
        "manca": ("manca_audio_mai",),
    },
    {





        "id": "attio",
        "fonte": "attio",
        "canale": "",
        "registro": "attio",
        "nome": "fonte_attio",
        "cartelle": (
            "attio",
        ),
        "sa_dare": {"audio": "in_parte", "testo": "si", "voci_separate": "si", "nomi": "si"},
        "manca": ("manca_audio",),
    },
    {

        "id": "gemini",
        "fonte": "gdrive",
        "canale": "appunti_gemini",
        "registro": "gdrive",
        "nome": "fonte_gemini",
        "cartelle": ("gdrive_indice",),
        "sa_dare": {"audio": "no", "testo": "in_parte", "voci_separate": "in_parte", "nomi": "si"},
        "manca": ("manca_audio_mai",),
    },
    {


        "id": "meet_trascrizioni",
        "fonte": "gdrive",
        "canale": "trascrizione_meet",
        "registro": "gdrive",
        "nome": "fonte_trascrizioni_meet",
        "cartelle": (
            "gdrive_indice",
        ),
        "sa_dare": {"audio": "no", "testo": "si", "voci_separate": "si", "nomi": "si"},
        "manca": ("manca_audio_mai",),
    },
    {
        "id": "meet",
        "fonte": "gdrive",
        "canale": "registrazione_meet",
        "registro": "gdrive",
        "nome": "fonte_meet",
        "cartelle": ("gdrive_indice",),
        "sa_dare": {"audio": "in_parte", "testo": "no", "voci_separate": "no", "nomi": "no"},
        "manca": ("manca_testo",),
    },
    {
        "id": "memo",
        "fonte": "voicememos",
        "canale": "",
        "registro": "voicememos",
        "nome": "fonte_memo",
        "cartelle": ("voicememos",),
        "sa_dare": {"audio": "si", "testo": "si", "voci_separate": "no", "nomi": "no"},
        "manca": ("voci_non_separate",),
    },
    {
        "id": "porta",
        "fonte": "porta",
        "canale": "",
        "registro": "",
        "nome": "fonte_file",
        "cartelle": ("porta_ingressi",),
        "sa_dare": {"audio": "si", "testo": "si", "voci_separate": "no", "nomi": "no"},
        "manca": ("voci_non_separate",),
    },
)
VALORI = ("si", "in_parte", "no")
SEGNI = ("audio", "testo", "voci_separate", "nomi")




GRUPPI = ("chiamate", "registratori", "google", "posta")
GRUPPO_DI = {
    "plaud": "registratori",
    "memo": "registratori",
    "porta": "registratori",
    "tactiq": "chiamate",
    "attio": "chiamate",
    "gemini": "google",
    "meet_trascrizioni": "google",
    "meet": "google",
}

SA_DARE_POSTA = {"audio": "no", "testo": "in_parte", "voci_separate": "no", "nomi": "no"}

PREFISSO_POSTA = "posta_"


def _spazi_attio() -> list[Any]:
    ""

    try:
        from attio import at_spazi

        return list(at_spazi.spazi())

    except Exception:  # noqa: BLE001
        return []


def _comprende_per_spazio() -> dict[str, list[str]]:
    ""


    try:
        from attio import at_spazi

        righe = at_spazi.leggi().get("spazi") or []
    except Exception:  # noqa: BLE001
        return {}
    out: dict[str, list[str]] = {}
    for r in righe:
        if isinstance(r, dict) and isinstance(r.get("comprende"), list):
            out[str(r.get("chiave") or "")] = [str(x) for x in r["comprende"] if str(x).strip()]
    return out


def _note_per_spazio() -> dict[str, dict[str, str]]:
    ""


    try:
        from attio import at_spazi

        righe = at_spazi.leggi().get("spazi") or []
    except Exception:  # noqa: BLE001
        return {}
    return {
        str(r.get("chiave") or ""): {
            "it": str(r["nota_a_vista"].get("it") or ""),
            "en": str(r["nota_a_vista"].get("en") or ""),
        }
        for r in righe
        if isinstance(r, dict) and isinstance(r.get("nota_a_vista"), dict)
    }


def strumenti(spazi: list[Any] | None = None) -> tuple[dict[str, Any], ...]:
    ""



    spazi = _spazi_attio() if spazi is None else spazi
    comprende = _comprende_per_spazio()
    note = _note_per_spazio()
    out: list[dict[str, Any]] = []
    for s in STRUMENTI:
        if s["id"] == "attio" and spazi:
            for sp in spazi:
                out.append(
                    {
                        **s,
                        "id": sp.cartella,
                        "canale": sp.cartella,
                        "cartelle": (sp.cartella,),
                        "spazio": sp.chiave,
                        "nome_a_vista": sp.nome_a_vista,
                        "comprende": comprende.get(sp.chiave, []),
                        "nota_a_vista": note.get(sp.chiave, {}),
                        "sa_dare": dict(s["sa_dare"]),
                        "gruppo": "chiamate",
                    }
                )
            continue
        out.append({**s, "gruppo": GRUPPO_DI.get(s["id"], "chiamate")})
    return tuple(out)



REGISTRO_POSTA = "email"
CARTELLE_POSTA: tuple[str, ...] = ("emails",)


def _riga_posta(servizio: str) -> dict[str, Any]:
    ""
    s = SV.PER_CHIAVE.get(servizio)
    return {
        "id": f"{PREFISSO_POSTA}{servizio}",
        "fonte": "email",
        "canale": servizio,
        "registro": REGISTRO_POSTA,
        "nome": "fonte_posta_di",
        "nome_servizio": s.nome if s is not None else servizio,
        "servizio": servizio,
        "cartelle": CARTELLE_POSTA,
        "sa_dare": dict(SA_DARE_POSTA),
        "manca": ("manca_audio_mai",),
        "gruppo": "posta",
    }




AUDIO_ALTRI_ACCOUNT: dict[str, str] = {
}


DA_COLLEGARE_ESCLUSI = ("porta", "meet_trascrizioni")





SERVIZI_ALTRI: dict[str, tuple[str, ...]] = SV.pezzi("altri")
SERVIZI_NOSTRI: dict[str, tuple[str, ...]] = SV.pezzi("nostri")



_MANUALI: dict[str, str] | None = None


def manuali() -> dict[str, str]:
    ""

    global _MANUALI
    if _MANUALI is None:
        f = _TOOLS / "cross-source" / "xs-l0-refresh.py"
        try:
            spec = importlib.util.spec_from_file_location("xs_l0_refresh_zona_audio", f)
            if spec is None or spec.loader is None:
                raise ImportError(str(f))
            m = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = m
            spec.loader.exec_module(m)
            _MANUALI = dict(m.MANUALI)

        except Exception:  # noqa: BLE001
            _MANUALI = dict.fromkeys(sb_parole.COME_A_MANO, "")
    return _MANUALI


def stato_di(registro: str) -> str:
    ""
    if not registro:
        return "file_aggiunti"
    s = sorgenti.SORGENTI.get(registro)
    if s is None:
        return "da_collegare"
    if s.natura == "chiusa":
        return "chiuse"
    if registro in sb_parole.A_PARTE:
        return "a_parte"
    if s.natura == "da_costruire":
        return "da_collegare"
    if registro in manuali():
        return "a_mano"
    if s.genere == "inventario":
        return "inventari"
    return "da_sole"





def _quando(iso: str) -> dt.datetime | None:
    try:
        d = dt.datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.astimezone()


def strumento_di(fonte: str, canale: str = "", righe: Iterable[dict] | None = None) -> str:
    ""


    if fonte == "email":
        return f"{PREFISSO_POSTA}{canale}" if canale else ""
    for s in strumenti() if righe is None else righe:
        if s["fonte"] == fonte and (not s["canale"] or s["canale"] == canale):
            return s["id"]
    if fonte == "attio" and canale:
        return canale
    return ""



CANALE_VIDEO_MEET = "registrazione_meet"


CONTO_AUDIO_MEET = ("audio", "_audio.json")


def _video_meet(d: dict) -> bool:
    return d.get("fonte") == "gdrive" and d.get("canale") == CANALE_VIDEO_MEET


def conti(catture: Iterable[S.Cattura | dict], legate: Iterable[str] = ()) -> dict[str, dict]:
    ""





    legate_ids = set(legate)
    righe = strumenti()
    out: dict[str, dict] = {}
    drive: set[str] = set()
    for c in catture:
        d = S.a_dict(c) if isinstance(c, S.Cattura) else c
        if d.get("fonte") == "gdrive" and "/" in str(d.get("id") or ""):

            drive.add(str(d["id"]).split(":", 1)[-1].split("/", 1)[0])
        sid = strumento_di(d.get("fonte", ""), d.get("canale", ""), righe)
        if not sid or d.get("stato", "presente") != "presente":
            continue
        k = out.setdefault(
            sid,
            {
                "catture": 0,
                "legate": 0,
                "con_testo": 0,
                "_forte": None,
                "_debole": None,
                "_cieco": False,
            },
        )
        k["catture"] += 1

        if "stato_fonte" not in d and "tempi" not in d:
            k["_cieco"] = True
        elif d.get("stato_fonte") == "trascritta" or (d.get("tempi") or "nessuno") != "nessuno":
            k["con_testo"] += 1
        elif (d.get("audio") or "sul_mac") == "sul_mac":

            k["da_trascrivere"] = k.get("da_trascrivere", 0) + 1



        if "audio" in d and (d.get("fonte") in ("voicememos", "attio") or _video_meet(d)):
            k["audio_sul_mac"] = k.get("audio_sul_mac", 0) + (d.get("audio") == "sul_mac")


        for campo, si in (
            ("senza_di_te", (d.get("con_te") or "") == "no"),
            ("altra_lingua", (d.get("segno_testo") or "") == "sbagliata"),
            ("in_parte", (d.get("segno_testo") or "") == "in_parte"),
            ("di_altri", bool(d.get("di_altri"))),
            ("riassunti", d.get("fonte") == "email" and d.get("stato_fonte") == "solo_riassunto"),


            (
                "audio_nella_fonte",
                (d.get("fonte") == "attio" or _video_meet(d)) and d.get("audio") == "nella_fonte",
            ),
            ("avvisi", d.get("fonte") == "email" and d.get("stato_fonte") == "solo_avviso"),
        ):
            if si:
                k[campo] = k.get(campo, 0) + 1
        if d.get("id") in legate_ids:
            k["legate"] += 1
        q = _quando(d.get("inizio", ""))
        if q is not None:
            chi = "_debole" if d.get("inizio_da") in S.INIZIO_DEBOLE else "_forte"
            if k[chi] is None or q > k[chi]:
                k[chi] = q
    for k in out.values():
        if k.pop("_cieco"):
            k["con_testo"] = None
            k.pop("da_trascrivere", None)
        forte, debole = k.pop("_forte"), k.pop("_debole")
        scelta = forte or debole
        k["ultimo_incontro"] = scelta.isoformat() if scelta else ""
        k["ultimo_incontro_debole"] = forte is None and debole is not None
    if drive:

        out[CHIAVE_DRIVE] = {"drive_letti": len(drive)}
    return out



CHIAVE_DRIVE = "_drive"





def _leggi_json(f: Path) -> dict:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def copia_dalla_app(radice: Path) -> dict | None:
    ""



    el = _leggi_json(S.percorso("voicememos_elenco", radice))
    aggiornato = str(el.get("aggiornato") or "")
    if not aggiornato or not isinstance(el.get("memo"), list):
        return None

    t = _leggi_json(S.percorso("memo_sistema_traccia", radice))
    non_letta = bool(t) and not t.get("ok") and t.get("perche") in ("permesso", "assente", "db")
    return {"aggiornato": aggiornato, "non_letta": non_letta}


def _testo_dei_memo(scheda: dict, k: dict) -> None:
    ""


    n, t = int(k.get("catture") or 0), k.get("con_testo")
    if not n:
        return



    a = k.get("audio_sul_mac")
    if isinstance(a, int):
        scheda["sa_dare"]["audio"] = "si" if a >= n else ("in_parte" if a else "no")
        if a < n:
            scheda["audio_nella_app"] = n - a
            scheda["manca"] = [*scheda["manca"], "audio_nella_app"]
    if not isinstance(t, int):
        return
    scheda["sa_dare"]["testo"] = "si" if t >= n else ("in_parte" if t else "no")

    resto = int(k.get("da_trascrivere") or 0)
    if resto:
        scheda["da_trascrivere"] = resto
        scheda["manca"] = [*scheda["manca"], "da_trascrivere"]


def _ultimo_arrivo(s: dict, radice: Path) -> str:
    ""
    meglio = None
    for nome in s["cartelle"]:
        try:

            p = S.percorso(nome, radice) if nome in S.RELATIVI else radice / S.cartella_canale(nome)
            t = p.stat().st_mtime
        except (OSError, ValueError):
            continue
        meglio = t if meglio is None or t > meglio else meglio
    return (
        dt.datetime.fromtimestamp(meglio).astimezone().isoformat(timespec="seconds")
        if meglio
        else ""
    )


def da_collegare(conti_strumenti: dict[str, dict]) -> list[dict]:
    ""




    ha = {sid for sid, k in conti_strumenti.items() if (k or {}).get("catture")}

    if any(sid.startswith("attio") for sid in ha):
        ha.add("attio")
    out: list[dict] = []
    for s in STRUMENTI:
        if s["id"] in DA_COLLEGARE_ESCLUSI or s["id"] in ha:
            continue
        out.append(
            {
                "id": s["id"],
                "nome": s["nome"],
                "fonte": s["fonte"],
                "canale": s["canale"],
                "sa_dare": dict(s["sa_dare"]),
                "come_entra": "a_mano" if stato_di(s["registro"]) == "a_mano" else "da_sola",
                "altro_account": False,
                "stato": "da_collegare",
            }
        )
    per_id = {s["id"]: s for s in STRUMENTI}
    for reg_id, sid in AUDIO_ALTRI_ACCOUNT.items():
        reg = sorgenti.SORGENTI.get(reg_id)
        if sid in ha and reg is not None and reg.natura == "da_costruire":
            s = per_id[sid]
            out.append(
                {
                    "id": sid,
                    "nome": s["nome"],
                    "fonte": s["fonte"],
                    "canale": s["canale"],
                    "sa_dare": dict(s["sa_dare"]),
                    "come_entra": "da_sola",
                    "altro_account": True,
                    "stato": "da_collegare",
                }
            )
    return out


def schede(
    conti_strumenti: dict[str, dict],
    fuori: dict | None = None,
    *,
    radice: Path | None = None,
    oggi: dt.datetime | None = None,
) -> dict[str, list[dict]]:
    ""


    r = radice or S.radice_dato()
    adesso = oggi or dt.datetime.now().astimezone()
    out: dict[str, Any] = {"strumenti": [], "non_collegati": [], "solo_numero": []}
    righe = list(strumenti())
    noti = {s["id"] for s in righe}

    for sid in sorted(conti_strumenti):
        if (
            sid not in noti
            and sid.startswith("attio")
            and (conti_strumenti[sid] or {}).get("catture")
        ):
            base = next(s for s in STRUMENTI if s["id"] == "attio")
            righe.append(
                {**base, "id": sid, "canale": sid, "cartelle": (sid,), "gruppo": "chiamate"}
            )

    ordine_servizi = {s.chiave: i for i, s in enumerate(SV.SERVIZI)}
    posta = sorted(
        (sid[len(PREFISSO_POSTA) :] for sid in conti_strumenti if sid.startswith(PREFISSO_POSTA)),
        key=lambda x: (ordine_servizi.get(x, 999), x),
    )
    righe.extend(_riga_posta(x) for x in posta)
    usa_attio = any(
        sid.startswith("attio") and (k or {}).get("catture") for sid, k in conti_strumenti.items()
    )
    for s in righe:
        k = conti_strumenti.get(s["id"]) or {}
        chiave_attio = _ricevuta(r, s, "_chiave.json") if s["fonte"] == "attio" else {}
        senza_chiave = chiave_attio.get("chiave") == "assente"



        spazio_vuoto = bool(s.get("spazio")) and not k.get("catture") and usa_attio
        if not k.get("catture") and not senza_chiave and not spazio_vuoto:
            continue
        stato = stato_di(s["registro"])

        copia_app = copia_dalla_app(r) if s["fonte"] == "voicememos" else None
        if copia_app is not None and stato == "a_mano":
            stato = "dalla_app"
        ultimo = k.get("ultimo_incontro") or ""
        ferma = False
        reg = sorgenti.SORGENTI.get(s["registro"]) if s["registro"] else None
        if stato == "da_sole" and reg and reg.ritmo_giorni and (q := _quando(ultimo)):
            ferma = (adesso - q).total_seconds() / 86400 > reg.ritmo_giorni
        out["strumenti"].append(
            {
                "id": s["id"],
                "fonte": s["fonte"],
                "canale": s["canale"],
                "registro": s["registro"],
                "nome": s["nome"],
                "stato": stato,
                "ferma": ferma,
                "ritmo_giorni": reg.ritmo_giorni if reg else None,
                "ultimo_incontro": ultimo,
                "ultimo_incontro_debole": bool(k.get("ultimo_incontro_debole")),
                "ultimo_arrivo": _ultimo_arrivo(s, r),
                "catture": int(k.get("catture") or 0),
                "legate": int(k.get("legate") or 0),
                "sa_dare": dict(s["sa_dare"]),
                "come_entra": {"a_mano": "a_mano", "file_aggiunti": "porta"}.get(stato, "da_sola"),
                "passo": s["registro"] if s["registro"] in sb_parole.PASSI_A_MANO else "",
                "manca": list(s["manca"]),
            }
        )
        if copia_app is not None and stato == "dalla_app":
            out["strumenti"][-1]["copia_app"] = copia_app
        if s["fonte"] == "voicememos":
            _testo_dei_memo(out["strumenti"][-1], k)
        _campi_nuovi(out["strumenti"][-1], s, k, r, senza_chiave)
    out["da_collegare"] = da_collegare(conti_strumenti)

    out["non_collegati"] = [dict(x) for x in out["da_collegare"]]
    f = fuori or {}
    sl = f.get("slack") or {}
    if (sl.get("clip") or 0) + (sl.get("huddle") or 0):
        out["solo_numero"].append({"id": "slack", "nome": "fonte_slack", **sl})
    po = f.get("posta") or {}


    if po.get("verbali") and not posta:
        out["solo_numero"].append({"id": "posta", "nome": "fonte_posta", **po})
    if posta:
        out["posta"] = _posta_gruppo(r, conti_strumenti, posta)
    out["letto"] = letto(r, conti_strumenti)
    return out


def _ricevuta(radice: Path, s: dict, nome: str) -> dict:
    ""

    try:
        return _leggi_json(radice / S.cartella_canale(s["canale"] or s["id"]) / nome)
    except ValueError:
        return {}


def _campi_nuovi(scheda: dict, s: dict, k: dict, radice: Path, senza_chiave: bool) -> None:
    ""


    scheda["gruppo"] = s.get("gruppo") or GRUPPO_DI.get(s["id"], "chiamate")
    for campo in ("senza_di_te", "altra_lingua", "in_parte", "di_altri", "riassunti", "avvisi"):
        if isinstance(k.get(campo), int):
            scheda[campo] = k[campo]
    if s.get("spazio") or s["fonte"] == "attio":
        scheda["spazio"] = s.get("spazio") or ""
        scheda["nome_a_vista"] = s.get("nome_a_vista") or ""
        scheda["comprende"] = list(s.get("comprende") or [])
        scheda["nota_a_vista"] = dict(s.get("nota_a_vista") or {})
        if isinstance(k.get("audio_nella_fonte"), int):
            scheda["audio_nella_fonte"] = k["audio_nella_fonte"]
        scheda["senza_chiave"] = senza_chiave

        scheda["mai_letto"] = not senza_chiave and not k.get("catture")
        if senza_chiave or scheda["mai_letto"]:

            scheda["sa_dare"] = dict.fromkeys(SEGNI, "no")
        ric = _ricevuta(radice, s, "_audio.json")
        sul_mac = k.get("audio_sul_mac")
        if isinstance(sul_mac, int):
            scheda["audio_sul_mac"] = sul_mac
        if ric:
            scheda["audio_da_prendere"] = int(ric.get("audio_da_prendere") or 0)
            scheda["senza_video"] = int(ric.get("senza_video") or 0)

        if isinstance(sul_mac, int) and sul_mac > 0 and not senza_chiave:
            fatto = ric and not int(ric.get("audio_da_prendere") or 0)
            scheda["sa_dare"]["audio"] = "si" if fatto else "in_parte"
            scheda["manca"] = [m for m in scheda.get("manca") or [] if m != "manca_audio"]
    if s["fonte"] == "email":
        scheda["servizio"] = s.get("servizio") or s["canale"]
        scheda["nome_servizio"] = s.get("nome_servizio") or ""
    if s["fonte"] == "gdrive" and s["canale"] == CANALE_VIDEO_MEET:
        _audio_dei_video_meet(scheda, k, radice)


def conto_audio_meet(radice: Path) -> dict:
    ""

    d: dict = {}
    return {} if d.get("a_secco") else d


def _audio_dei_video_meet(scheda: dict, k: dict, radice: Path) -> None:
    ""



    for campo in ("audio_sul_mac", "audio_nella_fonte"):
        if isinstance(k.get(campo), int):
            scheda[campo] = k[campo]
    ric = conto_audio_meet(radice)
    if ric:
        scheda["audio_da_prendere"] = int(ric.get("da_prendere") or 0)
        scheda["non_piu_su_drive"] = int(ric.get("non_piu_su_drive") or 0)
        scheda["senza_audio"] = int(ric.get("senza_audio") or 0)
    sul_mac = k.get("audio_sul_mac")
    if isinstance(sul_mac, int) and sul_mac > 0:
        fatto = bool(ric) and not int(ric.get("da_prendere") or 0)
        scheda["sa_dare"]["audio"] = "si" if fatto else "in_parte"


def _senza_casella(radice: Path) -> int:
    ""
    ric: dict = {}
    n = (ric.get("stati") or {}).get("senza_gmail")
    return n if isinstance(n, int) else 0


def _caselle(radice: Path) -> tuple[int, int | None]:
    ""


    try:
        from audio.lettori import posta as lettore_posta

        return len({indirizzo for _f, indirizzo in lettore_posta.file_della_posta(radice)}), None

    except Exception:  # noqa: BLE001
        return 0, None


def letto(radice: Path, conti_strumenti: dict[str, dict]) -> dict:
    ""




    drive: dict | None = None
    if drive is None:

        n = int((conti_strumenti.get(CHIAVE_DRIVE) or {}).get("drive_letti") or 0)
        drive = {"letti": n or None, "totale": None}
    lette, totale = _caselle(radice)
    attio = [k for sid, k in conti_strumenti.items() if sid.startswith("attio") and k]
    sul_mac = sum(int(k.get("audio_sul_mac") or 0) for k in attio)
    nella_fonte = sum(int(k.get("audio_nella_fonte") or 0) for k in attio)


    meet_k = conti_strumenti.get("meet") or {}
    meet_conta = isinstance(meet_k.get("audio_sul_mac"), int) or isinstance(
        meet_k.get("audio_nella_fonte"), int
    )
    meet_sul_mac = int(meet_k.get("audio_sul_mac") or 0)
    return {
        "drive": drive,
        "caselle": {"lette": lette, "totale": totale, "senza_casella": _senza_casella(radice)},
        "audio_attio": {"sul_mac": sul_mac, "totale": sul_mac + nella_fonte}
        if attio
        else {"sul_mac": None, "totale": None},
        "audio_meet": {
            "sul_mac": meet_sul_mac,
            "totale": meet_sul_mac + int(meet_k.get("audio_nella_fonte") or 0),
        }
        if meet_conta
        else {"sul_mac": None, "totale": None},
    }




def _posta_gruppo(radice: Path, conti_strumenti: dict[str, dict], posta: list[str]) -> dict:
    ""


    lette, caselle = _caselle(radice)
    k = [conti_strumenti.get(f"{PREFISSO_POSTA}{x}") or {} for x in posta]
    return {
        "caselle_lette": lette,
        "caselle": caselle,
        "senza_casella": _senza_casella(radice),
        "riassunti": sum(int(x.get("riassunti") or 0) for x in k),
        "avvisi": sum(int(x.get("avvisi") or 0) for x in k),
        "servizi": len(posta),
    }





def _slack(radice: Path) -> dict:
    ""
    base = radice / "slack"
    file = [
        f
        for cart in ("dm", "conversations")
        if (base / cart).is_dir()
        for f in sorted((base / cart).glob("*.json"))
        if not f.name.startswith("_")
    ]
    clip = huddle = 0
    ultima = 0.0
    for f in file:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        msgs = (
            d if isinstance(d, list) else (d.get("messages") or [] if isinstance(d, dict) else [])
        )
        for m in msgs:
            if not isinstance(m, dict):
                continue
            ts = (
                float(m.get("ts") or 0)
                if str(m.get("ts") or "").replace(".", "", 1).isdigit()
                else 0.0
            )
            for fo in m.get("files") or []:
                if isinstance(fo, dict) and (
                    str(fo.get("mimetype") or "").startswith("audio/")
                    or fo.get("subtype") == "slack_audio"
                ):
                    clip += 1
                    ultima = max(ultima, ts)
            if m.get("subtype") == "huddle_thread" or m.get("room"):
                huddle += 1
                ultima = max(ultima, ts)
        del d
    return {
        "clip": clip,
        "huddle": huddle,
        "ultima": dt.datetime.fromtimestamp(ultima).astimezone().date().isoformat()
        if ultima
        else "",
        "file_letti": len(file),
    }


def _posta(radice: Path) -> dict:
    ""

    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    caselle = sorted((radice / "emails").glob("*/messages.parquet"))
    tutti = {
        **{k: ("altri", v) for k, v in SERVIZI_ALTRI.items()},
        **{k: ("nostri", v) for k, v in SERVIZI_NOSTRI.items()},
    }
    unici: dict[str, set] = {k: set() for k in tutti}
    ultima: dict[str, str] = {}
    inviti: set = set()
    for f in caselle:
        try:
            nomi = pq.read_schema(str(f)).names
            col = [c for c in ("from_addr", "date", "subject", "attachments_json") if c in nomi]
            if "from_addr" not in col:
                continue
            t = pq.read_table(str(f), columns=col)
        except (OSError, ValueError):
            continue
        da = pc.utf8_lower(pc.cast(t.column("from_addr"), "string"))
        for serv, (_, pezzi) in tutti.items():
            m = None
            for p in pezzi:
                x = pc.fill_null(pc.match_substring(da, p), False)
                m = x if m is None else pc.or_(m, x)
            if m is None or not (pc.sum(m).as_py() or 0):
                continue
            for riga in t.filter(m).to_pylist():
                data = str(riga.get("date") or "")
                chiave = (str(riga.get("subject") or "").strip().lower(), data[:16])
                unici[serv].add(chiave)
                if data[:10] > ultima.get(serv, ""):
                    ultima[serv] = data[:10]
                if ".ics" in str(riga.get("attachments_json") or "").lower():
                    inviti.add((serv, chiave))
        del t
    per_servizio = {k: len(v) for k, v in unici.items() if v}
    altri = {k: n for k, n in per_servizio.items() if tutti[k][0] == "altri"}
    nostri = {k: n for k, n in per_servizio.items() if tutti[k][0] == "nostri"}
    return {
        "verbali": sum(altri.values()),
        "per_servizio": altri,
        "inviti_ics": sum(1 for s, _ in inviti if tutti[s][0] == "altri"),
        "doppioni_nostri": sum(nostri.values()),
        "nostri_per_servizio": nostri,
        "ultima": max((ultima[k] for k in altri if k in ultima), default=""),
        "caselle_lette": len(caselle),
    }


def conta_fuori(radice: Path | None = None) -> dict:
    ""
    r = radice or S.radice_dato()
    return {
        "slack": _slack(r),
        "posta": _posta(r),
        "contato": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    }
