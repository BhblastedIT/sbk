""



































































from __future__ import annotations

import bisect
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

QUI = Path(__file__).resolve().parent
TOOLS = QUI.parent
for _p in (TOOLS, QUI):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from sb_forma import numero_con_decimali  # noqa: E402
from sb_lingua import inglese  # noqa: E402


CONTRATTO = 1


GIORNO_S = 86400
SETTIMANA_S = 7 * GIORNO_S
PASSO_24H_S = 120
PASSO_7G_S = 3600

BUCO_MEMORIA_S = 600

BUCO_DISCO_S = 2 * 3600

TELEMETRIA_VECCHIA_S = 300

CAMPIONE_MAX_S = 120




FERMO_S = 300


PESO_VECCHIO_S = 20 * 60

ANELLO_VECCHIO_S = 30 * 60


ANELLO_FRESCO_S = 20 * 60

FERMI_VICINI_7G_S = 10 * 60




FERMO_FASCIA_LUNGA_S = 30 * 60

CHI_PESA_DASHBOARD = 3

REGOLE_VECCHIE_S = 3600

GIRI_BUCO_INTERVALLI = 2

STESSO_FERMO_S = 120

VICINO_S = 300

VOCI_MAX = 20
CHI_PESA_MAX = 8
MIGLIORARE_MAX = 3

BLOCCO = 256 * 1024



GIORNI_VERSIONE = 2



GIORNI_VERSIONI_LETTE = (2, 3)
GIORNO_PCT_MAX = 105
GIORNO_CAMPIONI_MAX = 86400
GIORNO_MINUTI_MAX = 25 * 60


STATUS_FERMO = {
    "yield_memoria": "ceduto",
    "killed_pressione": "fermato",
    "killed_budget": "oltre_il_suo_posto",
}

ERRORI_FERMO = ("memory_kill", "memory_yield")


MEMORIA_NEL_DETTAGLIO = re.compile(
    r"\b(memoria|memory|ram|pressione|pressure|compressore|compressor)\b", re.I
)

SOGLIA_NEL_DETTAGLIO = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")

RIPARAZIONI = {
    "tolta da Spotlight": "riparazione_ricerca",
    "rimessa fuori dalla ricerca": "riparazione_rimessa",
}
RIGA_RIAVVIO_SERVIZIO = "servizio dei file riavviato"

CELLE = {"a posto": 1, "riparata": 2, "da guardare": 3}
CELLA_ERRORE = 4

NON_LETTO_FRASE = {
    "telemetria": "non_letto_telemetria",
    "misure": "non_letto_fermi",
    "coda_falliti": "non_letto_fermi",
    "eventi_lavori": "non_letto_fermi",
    "regole_stato": "non_letto_regole",
    "regole_giri": "non_letto_giri",
    "regole_registro": "non_letto_registro",
    "sessioni": "non_letto_sessioni",
    "storia_disco": "non_letto_disco",
    "memoria_giorni": None,

    "sessioni_albero": None,

    "pulizia": "non_letto_pulizia",
}
FONTI_DEI_FERMI = {"misure", "coda_falliti", "eventi_lavori"}





def _casa() -> Path:
    return Path.home()


def _radice_dati() -> Path:
    ""
    return Path(os.environ.get("SBK_DATA_ROOT") or _casa() / ".sbk-data")


def _cartella_regole() -> Path:
    ""
    return Path(
        os.environ.get("SB_REGOLE_MAC_DIR") or _casa() / ".sbk-data" / "system" / "regole-mac"
    )


def _telemetria() -> Path:
    return Path(
        os.environ.get("SB_TELEMETRIA_MEMORIA")
        or _casa() / "Library" / "Logs" / "mem-telemetry.csv"
    )


def _coda_falliti() -> Path:
    ""
    return Path(
        os.environ.get("SBK_CODA_FALLITI") or _radice_dati() / "system" / "failure-queue.json"
    )


def _cartella_lavori() -> Path:
    ""
    return _radice_dati() / "jobs"


def _domanda_sessioni() -> Path:
    if os.environ.get("SB_DOMANDA_SESSIONI"):
        return Path(os.environ["SB_DOMANDA_SESSIONI"])
    return _risorse().DEMAND_HISTORY


def _risorse():
    import sbk_resources as R

    return R


def _parole() -> dict:
    import sb_parole as P

    return P.STATO_MAC





def _non_letto(ctx: dict, parte: str, e: BaseException) -> None:
    ""
    if parte not in ctx["non_letti"]:
        ctx["non_letti"].add(parte)
        ctx["guasti"].append({"parte": parte, "errore": type(e).__name__})


def _leggi_byte(ctx: dict, percorso: Path, parte: str) -> bytes | None:
    ""
    try:
        return percorso.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as e:
        _non_letto(ctx, parte, e)
        return None


def _leggi_json(ctx: dict, percorso: Path, parte: str):
    ""
    dati = _leggi_byte(ctx, percorso, parte)
    if dati is None:
        return None
    try:
        return json.loads(dati)
    except ValueError as e:
        _non_letto(ctx, parte, e)
        return None


def _righe_json(dati: bytes) -> list[dict]:
    ""

    out, viste = [], set()
    for riga in dati.splitlines():
        riga = riga.strip()
        if not riga or riga in viste:
            continue
        viste.add(riga)
        try:
            r = json.loads(riga.decode("utf-8", "replace"))
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out





def _pressione():
    ""

    p = _risorse().pressure()
    if not p.seg_limit:
        return None, None
    return round(p.seg_ratio * 100), round(p.compressed_bytes / 1024**3, 1)


def _uso_disco():
    return shutil.disk_usage(_radice_dati())


def _ram_gb() -> int:
    return round(_risorse().total_ram_bytes() / 1024**3)




PAGINE_USATE = ("Anonymous pages", "Pages wired down", "Pages occupied by compressor")


def _memoria_usata() -> float | None:
    ""

    R = _risorse()
    vs = R._vm_stat()
    if not all(k in vs for k in PAGINE_USATE):
        return None
    return round(sum(vs[k] for k in PAGINE_USATE) * R.PAGE_SIZE / 1024**3, 1)


def _avvio_del_mac() -> float | None:
    ""

    try:
        out = subprocess.run(
            ["sysctl", "-n", "kern.boottime"], capture_output=True, text=True, timeout=5
        ).stdout
        return float(out.split("sec =")[1].split(",")[0])
    except (OSError, subprocess.SubprocessError, IndexError, ValueError):
        return None


def _soglie_disco() -> dict:
    import impostazioni_pipeline as IMP

    return dict(IMP.leggi()["disco"])





def _ripulito(x):
    ""

    if x is None or isinstance(x, bool):
        return x
    if isinstance(x, int):
        return x if -(2**63) <= x < 2**63 else None
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, str):
        return x.encode("utf-8", "ignore").decode("utf-8")
    if isinstance(x, dict):
        return {_ripulito(str(k)): _ripulito(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [_ripulito(v) for v in x]
    return _ripulito(str(x))


def risposta_json(risposta) -> bytes:
    ""


    try:
        return json.dumps(risposta, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, UnicodeEncodeError, RecursionError):
        try:
            return json.dumps(_ripulito(risposta), ensure_ascii=False, allow_nan=False).encode(
                "utf-8"
            )
        except (ValueError, TypeError, UnicodeEncodeError, RecursionError):
            lingua = "en" if _en() else "it"
            return json.dumps(
                {
                    "ok": False,
                    "contratto": CONTRATTO,
                    "lingua": lingua,
                    "frase": ILLEGGIBILE[lingua],
                    "guasti": [{"parte": "risposta"}],
                },
                ensure_ascii=False,
            ).encode("utf-8")





def _en() -> bool:
    return inglese()


def _num(x: float, decimali: int = 0) -> str:
    ""

    return numero_con_decimali(x, decimali, "en" if _en() else "it")


def _gb(x: float) -> str:
    ""
    return _num(x, 0 if abs(x) >= 10 else 1)


def _peso(x: float) -> str:
    ""


    W = _parole()
    if x < 0.05:
        return W["peso_minimo"]
    return W["peso_gb"].format(n=_num(x, 1 if x < 100 else 0))


def _gb_scritto(x: float) -> str:
    ""
    W = _parole()
    return W["peso_minimo"] if x < 0.05 else W["peso_gb"].format(n=_gb(x))


def _uno(W: dict, chiave: str, numero: str) -> str:
    ""
    return W[chiave + "_1"] if numero == "1" and chiave + "_1" in W else W[chiave]


def _ora(t: float) -> str:
    return datetime.fromtimestamp(t).strftime("%H:%M")


def _data(t: float) -> str:
    import sb_parole as P

    d = datetime.fromtimestamp(t)
    mese = P.MESI_CORTI[d.month - 1]
    return f"{mese} {d.day}" if _en() else f"{d.day} {mese}"


def _quando(t: float) -> str:
    return f"{_data(t)} · {_ora(t)}"


def _maiuscola(s: str) -> str:
    return s[:1].upper() + s[1:]


def _minuscola(s: str) -> str:
    return s[:1].lower() + s[1:]


def _durata(minuti: float) -> str:
    ""
    W = _parole()
    m = int(round(minuti))
    h, resto = divmod(m, 60)
    if h and resto:
        if h == 1 and resto == 1:
            return W["durata_ora_1_1min"]
        if h == 1:
            return W["durata_ora_1_min"].format(m=resto)
        if resto == 1:
            return W["durata_ore_1min"].format(h=h)
        return W["durata_ore_min"].format(h=h, m=resto)
    if h:
        return W["durata_ora_1"] if h == 1 else W["durata_ore"].format(h=h)
    return W["durata_min_1"] if m == 1 else W["durata_min"].format(m=m)


def _secondi_iso(s) -> float | None:
    ""
    try:
        return datetime.fromisoformat(str(s)).timestamp()
    except (TypeError, ValueError, OverflowError):
        return None


def _secondi_utc(s) -> float | None:
    ""
    try:
        d = datetime.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=UTC)
    try:
        return d.timestamp()
    except (OverflowError, ValueError):
        return None


def _numero(x) -> float | None:
    ""
    return float(x) if type(x) in (int, float) and math.isfinite(x) else None





def _scala() -> dict:
    ""
    R = _risorse()
    return {
        "sforzo": round(R.SEG_OK * 100),
        "attesa": round(R.SEG_ADMIT_MAX * 100),
        "avviso": round(R.SEG_WARN * 100),
        "cedi": round(R.SEG_YIELD * 100),
        "critica": round(R.SEG_CRITICAL * 100),
        "muro": round(R.SEG_PANIC * 100),
    }


def _livello(pct: int | None, s: dict) -> str:
    if pct is None:
        return "non_misurata"
    if pct >= s["critica"]:
        return "critica"
    if pct >= s["attesa"]:
        return "attesa"
    if pct >= s["sforzo"]:
        return "sforzo"
    return "bene"







T, PCT, GB, SWAP, TOT, FERMO, FERMO_DAL = range(7)


class _Intestazione(ValueError):
    ""


def _epoca(ts: str, cache: dict) -> float | None:
    ""

    try:
        chiave = ts[:13]
        base = cache.get(chiave)
        if base is None:
            base = time.mktime(
                (int(ts[0:4]), int(ts[5:7]), int(ts[8:10]), int(ts[11:13]), 0, 0, 0, 0, -1)
            )
            cache[chiave] = base
        return base + int(ts[14:16]) * 60 + int(ts[17:19])
    except (ValueError, IndexError, OverflowError):
        return None


def _finito(testo: str) -> float | None:
    try:
        x = float(testo)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def _coda_telemetria(percorso: Path, da_t: float, a_t: float) -> list[tuple]:
    ""


    cache: dict = {}
    with percorso.open("rb") as f:
        intestazione = f.readline().decode("utf-8", "replace").strip().split(",")
        try:
            i_ts = intestazione.index("ts")
            i_pct = intestazione.index("seg_pct")
            i_gb = intestazione.index("compressed_gb")
        except ValueError as e:
            raise _Intestazione(str(intestazione[:4])) from e
        i_swap = intestazione.index("swap_used_mb") if "swap_used_mb" in intestazione else None

        i_tot = intestazione.index("seg_total") if "seg_total" in intestazione else None
        i_lim = intestazione.index("seg_limit") if "seg_limit" in intestazione else None
        inizio = f.tell()
        f.seek(0, os.SEEK_END)
        pos = f.tell()
        pezzi: list[bytes] = []
        while pos > inizio:
            quanto = min(BLOCCO, pos - inizio)
            pos -= quanto
            f.seek(pos)
            pezzo = f.read(quanto)
            pezzi.append(pezzo)
            a_capo = pezzo.find(b"\n")
            if a_capo >= 0:
                fine = pezzo.find(b"\n", a_capo + 1)
                prima = pezzo[a_capo + 1 : fine if fine >= 0 else None].decode("utf-8", "replace")
                t = _epoca(prima.split(",", 1)[0], cache) if prima else None
                if t is not None and t < da_t:
                    break
        dati = b"".join(reversed(pezzi))
        if pos > inizio:

            dati = dati[dati.find(b"\n") + 1 :]
    letti = []
    massimo_i = max(i for i in (i_ts, i_pct, i_gb, i_swap, i_tot, i_lim) if i is not None)
    viste: set[float] = set()
    for riga in dati.decode("utf-8", "replace").splitlines():
        parti = riga.split(",")
        if len(parti) <= massimo_i:
            continue
        t = _epoca(parti[i_ts], cache)
        if t is None or t < da_t or t > a_t or t in viste:
            continue
        gb = _finito(parti[i_gb])
        tot = _finito(parti[i_tot]) if i_tot is not None else None
        lim = _finito(parti[i_lim]) if i_lim is not None else None
        pct = 100.0 * tot / lim if tot is not None and lim else _finito(parti[i_pct])
        if pct is None or gb is None:
            continue
        swap = _finito(parti[i_swap]) if i_swap is not None else None
        viste.add(t)
        letti.append((t, pct, gb, swap / 1024 if swap is not None else None, tot))
    letti.sort(key=lambda r: r[0])

    righe = []
    fermo_dal = tot_prima = t_prima = None
    for t, pct, gb, swap, tot in letti:
        di_fila = t_prima is not None and 0 < t - t_prima <= CAMPIONE_MAX_S
        fermo = False
        if tot is None:
            fermo_dal = None
        elif di_fila and tot == tot_prima and fermo_dal is not None:
            fermo = t_prima - fermo_dal >= FERMO_S
        else:
            fermo_dal = t
        tot_prima, t_prima = tot, t
        righe.append((t, pct, gb, swap, tot, fermo, fermo_dal))
    return righe


def _inizio_passo(t: float, passo: int) -> float:
    ""
    resto = t % passo
    return t - resto + passo if resto else t


def _serie(righe: list[tuple], da: float, a: float, passo: int, buco: int) -> dict:
    ""
    secchi: dict[int, list] = {}
    ultimo = max(0, -int(-(a - da) // passo) - 1)
    tratto = 0
    prima_t = None
    buchi = []
    for r in righe:
        t, pct, gb = r[T], r[PCT], r[GB]
        if t < da or t > a:
            continue
        if prima_t is not None and t - prima_t > buco:
            tratto += 1
            buchi.append({"da": int(prima_t), "a": int(t)})
        prima_t = t

        i = min(int((t - da) // passo), ultimo)
        s = secchi.get(i)
        if s is None:
            secchi[i] = [pct, gb, pct, 1, tratto]
        else:
            s[0] = max(s[0], pct)
            s[1] = max(s[1], gb)
            s[2] += pct
            s[3] += 1
    if righe:
        primo = next((r[T] for r in righe if r[T] >= da), None)
        if primo is not None and primo - da > buco:
            buchi.insert(0, {"da": int(da), "a": int(primo)})
        if prima_t is not None and a - prima_t > buco:
            buchi.append({"da": int(prima_t), "a": int(a)})
    punti = []
    for i in sorted(secchi):
        mx, gb, somma, n, tr = secchi[i]
        punti.append(
            {
                "t": int(da + i * passo),
                "pct": round(mx),
                "media": round(somma / n),
                "gb": round(gb, 1),
                "tratto": tr,
            }
        )
    return {"punti": punti, "buchi": buchi}


def _tratti_fermi(
    righe: list[tuple],
    da: float,
    a: float,
    soglia: int | None = None,
    unisci_s: float = 0,
    sempre_sopra: int | None = None,
    lungo_s: float = 0,
) -> list[dict] | None:
    ""





    if righe and all(r[TOT] is None for r in righe):
        return None
    out: list[dict] = []
    corrente = None
    for r in righe:
        if r[T] < da or r[T] > a or not r[FERMO] or (soglia is not None and r[PCT] < soglia):
            continue
        if corrente is not None and corrente["_dal"] == r[FERMO_DAL]:
            corrente["a"] = int(r[T])
            corrente["_max"] = max(corrente["_max"], r[PCT])
            continue
        corrente = {
            "da": int(max(r[FERMO_DAL], da)),
            "a": int(r[T]),
            "_dal": r[FERMO_DAL],
            "_max": r[PCT],
        }
        out.append(corrente)
    if lungo_s:
        out = [
            x
            for x in out
            if x["a"] - x["da"] >= lungo_s
            or (sempre_sopra is not None and x["_max"] >= sempre_sopra)
        ]
    for x in out:
        x.pop("_dal")
        x.pop("_max")
    if unisci_s and out:
        uniti = [out[0]]
        for x in out[1:]:
            if x["da"] - uniti[-1]["a"] < unisci_s:
                uniti[-1]["a"] = max(uniti[-1]["a"], x["a"])
            else:
                uniti.append(x)
        out = uniti
    return out


def _secondi_sopra(righe: list[tuple], soglie: list[int]) -> tuple[dict, dict]:
    ""

    sopra = dict.fromkeys(soglie, 0.0)
    fermi = dict.fromkeys(soglie, 0.0)
    for i, r in enumerate(righe):
        dopo = righe[i + 1][T] if i + 1 < len(righe) else r[T] + 30
        peso = max(0.0, min(dopo - r[T], CAMPIONE_MAX_S))
        for s in soglie:
            if r[PCT] >= s:
                sopra[s] += peso
                if r[FERMO]:
                    fermi[s] += peso
    return sopra, fermi


def _frase_fermo(W: dict, tratti) -> str | None:
    return W["legenda_fermo"] if tratti is not None else None





def _parte_memoria_24h(ctx: dict) -> dict | None:
    ""
    righe = ctx["telemetria"]
    if righe is None:
        return None
    W = _parole()
    adesso = ctx["adesso"]


    da = _inizio_passo(adesso - GIORNO_S, PASSO_24H_S)
    finestra = [r for r in righe if da <= r[T] <= adesso]
    serie = _serie(finestra, da, adesso, PASSO_24H_S, BUCO_MEMORIA_S)
    for p in serie["punti"]:
        p.pop("media", None)
    massimo = None
    if finestra:
        top = max(finestra, key=lambda r: r[PCT])
        massimo = {
            "pct": round(top[PCT]),
            "t": int(top[T]),
            "ora": _ora(top[T]),
            "frase": W["massimo_24h"].format(n=round(top[PCT]), ora=_ora(top[T])),
        }
    ultima = righe[-1][T] if righe else None
    vecchia = ultima is None or adesso - ultima > TELEMETRIA_VECCHIA_S
    s = ctx["scala"]

    fermo = _tratti_fermi(
        finestra, da, adesso, sempre_sopra=s["sforzo"], lungo_s=FERMO_FASCIA_LUNGA_S
    )
    return {
        "da": int(da),
        "a": int(adesso),
        "passo_s": PASSO_24H_S,
        "punti": serie["punti"],
        "buchi": serie["buchi"],
        "massimo": massimo,
        "ultima_lettura": int(ultima) if ultima is not None else None,
        "vecchia": vecchia,
        "frase_vecchia": W["nessuna_lettura"].format(ora=_ora(ultima))
        if vecchia and ultima is not None
        else None,
        "soglie": [
            {"pct": s["sforzo"], "nome": W["soglia_sforzo"].format(n=s["sforzo"])},
            {"pct": s["attesa"], "nome": W["soglia_attesa"].format(n=s["attesa"])},
            {"pct": s["muro"], "nome": W["soglia_muro"]},
        ],
        "fermo": fermo,
        "frase_fermo": _frase_fermo(W, fermo),
        "segni": [g for g in ctx["segni"] if da <= g["t"] <= adesso],
    }


def _giorni_dalla_coda(righe: list[tuple], soglie: list[int]) -> list[dict]:
    ""

    import sb_parole as P

    per_giorno: dict[str, list] = {}
    for r in righe:
        per_giorno.setdefault(datetime.fromtimestamp(r[T]).strftime("%Y-%m-%d"), []).append(r)
    out = []
    for chiave in sorted(per_giorno):
        rr = per_giorno[chiave]
        d = datetime.fromtimestamp(rr[0][T])
        sopra, fermi = _secondi_sopra(rr, soglie)
        col_contatore = any(r[TOT] is not None for r in rr)
        out.append(
            {
                "giorno": chiave,
                "etichetta": f"{P.GIORNI_CORTI[d.weekday()]} {d.day}",
                "max": round(max(r[PCT] for r in rr)),
                "campioni": len(rr),
                "minuti_sopra": {str(s): round(v / 60) for s, v in sopra.items()},
                "minuti_fermo": {str(s): round(v / 60) for s, v in fermi.items()}
                if col_contatore
                else None,
            }
        )
    return out


def _giorno_plausibile(v) -> bool:
    ""


    if not isinstance(v, dict) or not isinstance(v.get("giorno"), str):
        return False
    mx, campioni = _numero(v.get("max")), v.get("campioni")
    if mx is None or not 0 <= mx <= GIORNO_PCT_MAX:
        return False
    if type(campioni) is not int or not 0 < campioni <= GIORNO_CAMPIONI_MAX:
        return False
    minuti = _numero(v.get("minuti"))
    tetto = min(minuti, GIORNO_MINUTI_MAX) if minuti is not None else GIORNO_MINUTI_MAX
    if minuti is not None and not 0 <= minuti <= GIORNO_MINUTI_MAX:
        return False
    sopra = v.get("sopra")
    if not isinstance(sopra, dict):
        return False
    for k, x in sopra.items():
        x = _numero(x)
        if x is None or not 0 <= x <= tetto + 1:
            return False
        fermo = v.get("sopra_fermo")
        if isinstance(fermo, dict) and k in fermo:
            y = _numero(fermo[k])
            if y is None or not 0 <= y <= x + 0.1:
                return False
    return True


def _giorni_dal_giro(ctx: dict, soglie: list[int]) -> list[dict]:
    ""


    import sb_parole as P

    d = _leggi_json(ctx, _cartella_regole() / "memoria-giorni.json", "memoria_giorni")
    if d is None:
        return []
    if not isinstance(d, dict) or d.get("versione") not in GIORNI_VERSIONI_LETTE:
        _non_letto(ctx, "memoria_giorni", ValueError("versione"))
        return []
    voci = d.get("giorni")

    oggi = datetime.fromtimestamp(ctx["adesso"]).strftime("%Y-%m-%d")
    aggiornato = _secondi_iso(d.get("aggiornato"))
    dopo_adesso = aggiornato is not None and aggiornato > ctx["adesso"]
    out = []
    for v in voci if isinstance(voci, list) else []:
        if not _giorno_plausibile(v):
            _non_letto(ctx, "memoria_giorni", ValueError("giorno"))
            continue
        if v["giorno"] > oggi or (dopo_adesso and v["giorno"] == oggi):
            continue
        try:
            giorno = datetime.strptime(v["giorno"], "%Y-%m-%d")
        except ValueError:
            _non_letto(ctx, "memoria_giorni", ValueError("giorno"))
            continue
        soglie_giro = v.get("soglie") if isinstance(v.get("soglie"), dict) else {}

        def per_soglia(conti) -> dict | None:
            if not isinstance(conti, dict):
                return None
            m = {}
            for nome, x in conti.items():
                f, x = _numero(soglie_giro.get(nome)), _numero(x)
                if f is not None and x is not None:
                    m[str(round(f * 100 if f <= 1.5 else f))] = round(x)
            return {str(s): m.get(str(s), 0) for s in soglie}

        out.append(
            {
                "giorno": v["giorno"],
                "etichetta": f"{P.GIORNI_CORTI[giorno.weekday()]} {giorno.day}",
                "max": round(v["max"]),
                "campioni": v["campioni"],
                "minuti_sopra": per_soglia(v["sopra"]),
                "minuti_fermo": per_soglia(v.get("sopra_fermo")),
            }
        )
    return out


def _parte_memoria_7g(ctx: dict) -> dict | None:
    ""
    righe = ctx["telemetria"]
    if righe is None:
        return None
    W = _parole()
    adesso = ctx["adesso"]
    da = _inizio_passo(adesso - SETTIMANA_S, PASSO_7G_S)
    serie = _serie(righe, da, adesso, PASSO_7G_S, PASSO_7G_S)
    punti = [
        {"t": p["t"], "max": p["pct"], "media": p["media"], "gb": p["gb"], "tratto": p["tratto"]}
        for p in serie["punti"]
    ]
    s = ctx["scala"]
    soglie = sorted({s["sforzo"], s["attesa"], s["avviso"], s["cedi"], s["critica"]})


    primo = datetime.fromtimestamp(da).strftime("%Y-%m-%d")
    per_giorno: dict[str, dict] = {}
    for g in _giorni_dalla_coda(righe, soglie) + _giorni_dal_giro(ctx, soglie):
        if g["giorno"] < primo:
            continue
        c = per_giorno.get(g["giorno"])
        if c is None or (g.get("campioni") or 0) > (c.get("campioni") or 0):
            per_giorno[g["giorno"]] = g
    giorni = [per_giorno[k] for k in sorted(per_giorno)][-8:]

    nella_finestra = [r for r in righe if da <= r[T] <= adesso]
    sopra, fermi = _secondi_sopra(nella_finestra, [s["attesa"]])
    minuti = sopra[s["attesa"]] / 60
    minuti_fermi = fermi[s["attesa"]] / 60
    if round(minuti) and round(minuti_fermi):
        frase = W["memoria_7g_frase_fermo"].format(
            soglia=s["attesa"], durata=_durata(minuti), fermo=_durata(minuti_fermi)
        )
    elif round(minuti):
        frase = W["memoria_7g_frase"].format(soglia=s["attesa"], durata=_durata(minuti))
    else:
        frase = W["memoria_7g_mai"].format(soglia=s["attesa"])
    swap = None
    con_swap = [r for r in nella_finestra if r[SWAP] is not None]
    if con_swap:
        adesso_gb = con_swap[-1][SWAP]
        massimo_gb = max(r[SWAP] for r in con_swap)
        swap = {
            "adesso_gb": round(adesso_gb, 1),
            "massimo_gb": round(massimo_gb, 1),
            "frase": W["swap_frase"].format(adesso=_gb(adesso_gb), massimo=_gb(massimo_gb)),
        }



    fermo = _tratti_fermi(
        nella_finestra, da, adesso, soglia=ctx["scala"]["sforzo"], unisci_s=FERMI_VICINI_7G_S
    )
    return {
        "da": int(da),
        "a": int(adesso),
        "passo_s": PASSO_7G_S,
        "punti": punti,
        "buchi": serie["buchi"],
        "giorni": giorni,
        "frase": frase,
        "swap": swap,
        "fermo": fermo,
        "frase_fermo": _frase_fermo(W, fermo),
        "segni": [g for g in ctx["segni"] if da <= g["t"] <= adesso],
    }





def _passo_per_owner(stadio_id, script) -> str | None:
    ""


    import sb_parole as P

    W = _parole()
    sid = str(stadio_id or "")
    if sid in P.STADI:
        return P.nome_stadio(sid, sid)
    if sid.startswith("l1:"):
        fonte = sid[3:]
        if fonte in P.FONTI:
            return W["lettura_fonte"].format(fonte=P.nome_fonte(fonte))
    dallo_script = (
        str(script or "").removesuffix(".py").removeprefix("xs-").replace("-", "_").lower()
    )
    if dallo_script in P.STADI:
        return P.nome_stadio(dallo_script, dallo_script)
    return None


def _nome_passo(stadio_id, script) -> str:
    ""
    return _passo_per_owner(stadio_id, script) or _parole()["passo_generico"]



ARTICOLI = (
    "The ",
    "A ",
    "An ",
    "Il ",
    "Lo ",
    "La ",
    "I ",
    "Gli ",
    "Le ",
    "L'",
    "Un ",
    "Uno ",
    "Una ",
    "Un'",
)


def _con_articolo_minuscolo(nome: str) -> str:
    ""
    return _minuscola(nome) if nome.startswith(ARTICOLI) else nome


def _passo_in_frase(stadio_id, script) -> str:
    ""


    import sb_parole as P

    W = _parole()
    sid = str(stadio_id or "")
    dallo_script = (
        str(script or "").removesuffix(".py").removeprefix("xs-").replace("-", "_").lower()
    )
    for chiave in (sid, dallo_script):
        if chiave in P.STADI:
            return W["passo_in_frase"].format(nome=P.nome_stadio(chiave, chiave))
    return _con_articolo_minuscolo(_nome_passo(stadio_id, script))


def _file_delle_misure(ctx: dict, da_t: float) -> list[Path]:
    ""


    cartella = _radice_dati() / "system"
    out = []
    for f in sorted(cartella.glob("pipeline-metrics-*.jsonl")):
        try:
            modificato = f.stat().st_mtime
        except FileNotFoundError:
            continue
        except OSError as e:
            _non_letto(ctx, "misure", e)
            continue
        if modificato >= da_t:
            out.append(f)
    out.append(cartella / "pipeline-metrics.jsonl")
    return out


def _fermi_dalle_misure(ctx: dict, da_t: float, a_t: float) -> list[dict]:
    ""

    segni = tuple(s.encode() for s in STATUS_FERMO)
    out = []
    viste: set[bytes] = set()
    for f in _file_delle_misure(ctx, da_t):
        dati = _leggi_byte(ctx, f, "misure")
        if dati is None:
            continue
        for riga in dati.splitlines():
            if not any(s in riga for s in segni):
                continue
            riga = riga.strip()
            if riga in viste:
                continue
            viste.add(riga)
            try:
                r = json.loads(riga.decode("utf-8", "replace"))
            except ValueError:
                continue
            tipo = STATUS_FERMO.get(r.get("status")) if isinstance(r, dict) else None
            t = _secondi_utc(r.get("ts")) if tipo else None
            if t is None or t < da_t or t > a_t:
                continue
            seg = _numero(r.get("seg_ratio_inizio"))
            out.append(
                {
                    "t": t,
                    "tipo": tipo,
                    "fonte": str(r.get("source") or r.get("script") or ""),
                    "cosa": _nome_passo(r.get("stadio_id"), r.get("script")),
                    "cosa_frase": _passo_in_frase(r.get("stadio_id"), r.get("script")),
                    "pct": round(seg * 100) if seg is not None else None,
                }
            )
    return out


def _fermi_dalla_coda(ctx: dict, a_t: float) -> list[dict]:
    ""

    coda = _leggi_json(ctx, _coda_falliti(), "coda_falliti")
    out = []
    for v in coda if isinstance(coda, list) else []:
        if not isinstance(v, dict) or v.get("error_type") not in ERRORI_FERMO:
            continue
        t = _secondi_utc(v.get("timestamp"))
        if t is None or t > a_t:
            continue
        msg = str(v.get("error_message") or "")
        if v.get("error_type") == "memory_yield":
            tipo = "ceduto"
        elif "pressione" in msg:
            tipo = "fermato"
        else:
            tipo = "oltre_il_suo_posto"
        out.append(
            {
                "t": t,
                "tipo": tipo,
                "fonte": str(v.get("source") or v.get("script_name") or ""),
                "cosa": _nome_passo(None, v.get("script_name")),
                "cosa_frase": _passo_in_frase(None, v.get("script_name")),
                "pct": None,
            }
        )
    return out


_NOMI_LAVORI: dict[bool, dict] = {}


def _nomi_lavori() -> dict[str, str]:
    ""

    if _en() in _NOMI_LAVORI:
        return _NOMI_LAVORI[_en()]
    import ast

    nomi: dict[str, str] = {}
    try:
        testo = (QUI / "sb-app.py").read_text(encoding="utf-8")
        inizio = testo.index("\nNOMI_LAVORI = {")
        fine = testo.index("\n}\n", inizio)
        albero = ast.parse(testo[inizio + 1 : fine + 2])
        diz = albero.body[0].value
        for k, v in zip(diz.keys, diz.values, strict=False):
            if (
                isinstance(k, ast.Constant)
                and isinstance(k.value, str)
                and isinstance(v, ast.Call)
                and len(v.args) == 2
                and all(isinstance(a, ast.Constant) and isinstance(a.value, str) for a in v.args)
            ):
                nomi[k.value] = v.args[1].value if _en() else v.args[0].value
    except (OSError, ValueError, SyntaxError, AttributeError, IndexError):
        nomi = {}
    _NOMI_LAVORI[_en()] = nomi
    return nomi


def _fermi_dei_lavori(ctx: dict, da_t: float, a_t: float) -> list[dict]:
    ""

    W = _parole()
    mesi = sorted({datetime.fromtimestamp(t).strftime("%Y%m") for t in (da_t, a_t)})
    out = []
    viste: set[bytes] = set()
    for mese in mesi:
        dati = _leggi_byte(ctx, _cartella_lavori() / f"events-{mese}.jsonl", "eventi_lavori")
        if dati is None:
            continue
        for riga in dati.splitlines():
            if b'"skipped"' not in riga:
                continue
            riga = riga.strip()
            if riga in viste:
                continue
            viste.add(riga)
            try:
                r = json.loads(riga.decode("utf-8", "replace"))
            except ValueError:
                continue
            if not isinstance(r, dict) or r.get("outcome") != "skipped":
                continue
            t = _secondi_iso(r.get("at"))
            dettaglio = str(r.get("detail") or "")
            if t is None or t < da_t or t > a_t or not MEMORIA_NEL_DETTAGLIO.search(dettaglio):
                continue
            soglia = SOGLIA_NEL_DETTAGLIO.search(dettaglio)
            try:
                allora = round(float(soglia.group(1).replace(",", "."))) if soglia else None
            except ValueError:
                allora = None
            lavoro = str(r.get("job") or "")
            cosa = _nomi_lavori().get(lavoro) or W["lavoro_a_orario"]
            out.append(
                {
                    "t": t,
                    "tipo": "non_partito",
                    "fonte": lavoro,
                    "cosa": cosa,
                    "cosa_frase": _con_articolo_minuscolo(cosa),
                    "generico": cosa == W["lavoro_a_orario"],
                    "pct": None,
                    "soglia_allora": allora,
                }
            )
    return out


def _memoria_vicina(righe: list[tuple] | None, t: float) -> int | None:
    ""
    if not righe:
        return None
    i = bisect.bisect_left(righe, (t,))
    migliori = [righe[j] for j in (i - 1, i) if 0 <= j < len(righe)]
    if not migliori:
        return None
    r = min(migliori, key=lambda r: abs(r[T] - t))
    return round(r[PCT]) if abs(r[T] - t) <= VICINO_S else None


def _tutti_i_fermi(ctx: dict) -> list[dict]:
    ""


    adesso = ctx["adesso"]
    misure = _fermi_dalle_misure(ctx, adesso - SETTIMANA_S, adesso)
    tutti = list(misure)
    for c in _fermi_dalla_coda(ctx, adesso):
        if any(c["fonte"] == m["fonte"] and abs(c["t"] - m["t"]) <= STESSO_FERMO_S for m in misure):
            continue
        tutti.append(c)
    tutti += _fermi_dei_lavori(ctx, adesso - SETTIMANA_S, adesso)
    s = ctx["scala"]
    soglia = {"ceduto": s["cedi"], "fermato": s["critica"], "non_partito": s["attesa"]}
    for f in tutti:
        if f["pct"] is None:
            f["pct"] = _memoria_vicina(ctx["telemetria"], f["t"])
        f["serviva"] = (
            None if f["pct"] is None or f["tipo"] not in soglia else f["pct"] >= soglia[f["tipo"]]
        )
        if f["tipo"] == "non_partito":
            f["soglia_oggi"] = s["attesa"]


            if f.get("soglia_allora") is not None and f["soglia_allora"] != s["attesa"]:
                f["serviva"] = None
    tutti.sort(key=lambda f: f["t"], reverse=True)
    return tutti


def _fatto_fermo(f: dict) -> str:
    ""


    W = _parole()
    chiave = {
        "ceduto": "fermo_ceduto",
        "fermato": "fermo_fermato",
        "non_partito": "fermo_non_partito",
    }.get(f["tipo"], "fermo_oltre")
    return _maiuscola(W[chiave].format(cosa=f.get("cosa_frase") or f["cosa"]))




SEGNO_PER_TIPO = {
    "ceduto": "segno_ceduto",
    "fermato": "segno_fermato",
    "oltre_il_suo_posto": "segno_fermato",
    "non_partito": "segno_non_partito",
}


def _voce_fermo(f: dict) -> dict:
    W = _parole()
    parti = [_quando(f["t"]), _fatto_fermo(f)]
    if f["pct"] is not None:
        parti.append(W["fermo_memoria"].format(n=f["pct"]))
    voce = {
        "t": int(f["t"]),
        "quando": _quando(f["t"]),
        "cosa": _maiuscola(f["cosa"]),
        "tipo": f["tipo"],
        "memoria_pct": f["pct"],
        "serviva": f["serviva"],
    }
    if f["tipo"] == "non_partito":
        voce["soglia_allora"] = f.get("soglia_allora")
        voce["soglia_oggi"] = f.get("soglia_oggi")
        if f.get("soglia_allora") is not None and f["soglia_allora"] != f.get("soglia_oggi"):
            parti.append(
                W["fermo_soglia_cambiata"].format(allora=f["soglia_allora"], oggi=f["soglia_oggi"])
            )
    voce["frase"] = " · ".join(parti)
    return voce


def _fermi_letti(ctx: dict) -> bool:
    return not (FONTI_DEI_FERMI & ctx["non_letti"])


def _parte_fermi(ctx: dict) -> dict:
    W = _parole()
    da = ctx["adesso"] - SETTIMANA_S
    tutti = ctx["fermi"]
    settimana = [f for f in tutti if f["t"] >= da]
    vecchi = [f for f in tutti if f["t"] < da]
    letti = _fermi_letti(ctx)
    return {
        "letti": letti,

        "n_settimana": len(settimana) if letti else None,
        "frase": W["fermi_frase"].format(n=len(settimana)) if letti else W["fermi_non_letti"],
        "frase_vuota": W["fermi_vuota"] if letti and not settimana else None,
        "voci": [_voce_fermo(f) for f in settimana[:VOCI_MAX]],
        "piu_vecchi": [_voce_fermo(f) for f in vecchi[:VOCI_MAX]],
        "ultimo_prima": W["fermi_ultimo"].format(data=_data(tutti[0]["t"])) if tutti else None,
    }





def _stato_regole(ctx: dict) -> dict | None:
    s = _leggi_json(ctx, _cartella_regole() / "stato.json", "regole_stato")
    if s is not None and not isinstance(s, dict):
        _non_letto(ctx, "regole_stato", ValueError("forma"))
        return None
    return s


def _giri(ctx: dict) -> list[dict]:
    ""

    dati = _leggi_byte(ctx, _cartella_regole() / "giri.jsonl", "regole_giri")
    out = []
    for g in _righe_json(dati or b""):
        if not isinstance(g.get("regole"), dict):
            continue
        t = _secondi_iso(g.get("ora"))
        if t is not None and t <= ctx["adesso"]:
            out.append({**g, "_t": t})
    out.sort(key=lambda g: g["_t"])
    return out


def _registro(ctx: dict) -> list[dict]:
    ""
    dati = _leggi_byte(ctx, _cartella_regole() / "registro.jsonl", "regole_registro")
    out = []
    for r in _righe_json(dati or b""):
        t = _secondi_iso(r.get("ora"))
        if t is not None and t <= ctx["adesso"]:
            out.append({**r, "_t": t})
    out.sort(key=lambda r: r["_t"])
    return out


def _cosa(r: dict) -> str | None:
    ""
    c = r.get("cosa")
    return c if isinstance(c, str) else None


def _regola(stato: dict | None, chiave: str) -> dict:
    for r in (stato or {}).get("regole") or []:
        if isinstance(r, dict) and r.get("chiave") == chiave:
            return r
    return {}


def _nome_regola(r: dict) -> str:
    if _en() and r.get("nome_en"):
        return str(r["nome_en"])
    return str(r.get("nome") or r.get("chiave") or "")


def _intervallo_normale(giri: list[dict]) -> float | None:
    ""
    passi = sorted(
        b["_t"] - a["_t"] for a, b in zip(giri, giri[1:], strict=False) if b["_t"] > a["_t"]
    )
    return passi[len(passi) // 2] if passi else None


def _riavvii_servizio(ctx: dict) -> list[dict]:
    ""




    out = []
    registro = ctx["registro"]
    for r in registro:
        if _cosa(r) != RIGA_RIAVVIO_SERVIZIO:
            continue
        out.append(
            {
                "t": r["_t"],
                "chi": "da_solo",
                "prima_gb": _numero(r.get("prima_gb")),
                "dopo_gb": _numero(r.get("dopo_gb")),
                "esito": str(r.get("esito") or ""),
            }
        )
    righe_regola = [
        r["_t"]
        for r in registro
        if (_cosa(r) or "").startswith("riavvio del servizio dei file")
        or _cosa(r) == RIGA_RIAVVIO_SERVIZIO
    ]
    avvio = ctx["avvio_mac"]
    misura = _regola(ctx["stato"], "memoria-fseventsd").get("misura") or {}
    normale = _intervallo_normale(ctx["giri"])
    prima = None
    for g in ctx["giri"]:
        v = g["regole"].get("memoria-fseventsd")
        if not isinstance(v, dict) or type(v.get("pid")) is not int:
            continue
        if prima is not None and v["pid"] != prima[1]["pid"]:
            da, a = prima[0], g["_t"]
            della_regola = any(da - 60 <= t <= a + 60 for t in righe_regola)
            col_mac = avvio is not None and da <= avvio <= a
            buco = normale is None or a - da > GIRI_BUCO_INTERVALLI * normale
            if not della_regola and not col_mac and not buco:
                quando = a

                partito = _secondi_iso(misura.get("dal")) if misura.get("pid") == v["pid"] else None
                if partito is not None and da - 60 <= partito <= a + 60:
                    quando = partito
                out.append(
                    {
                        "t": quando,
                        "chi": "non_registrato",
                        "prima_gb": _numero(prima[1].get("gb")),
                        "dopo_gb": _numero(v.get("gb")),
                        "esito": "riparata",
                    }
                )
        prima = (g["_t"], v)
    out.sort(key=lambda x: x["t"], reverse=True)
    return out


def _soglia_servizio(ctx: dict) -> float | None:
    ""
    return _numero(_regola(ctx["stato"], "memoria-fseventsd").get("riavvio_gb"))


def _non_dalla_regola(ctx: dict, chiave: str) -> str:
    ""

    W = _parole()
    soglia = _soglia_servizio(ctx)
    return W[chiave + "_gb"].format(gb=_gb(soglia)) if soglia is not None else W[chiave]


def _segni(ctx: dict) -> list[dict]:
    ""
    W = _parole()
    out = []
    for r in ctx["riavvii"]:
        parola = (
            _non_dalla_regola(ctx, "segno_servizio_non_registrato")
            if r["chi"] == "non_registrato"
            else W["segno_servizio_da_solo"]
        )
        if r["prima_gb"] is not None and r["dopo_gb"] is not None:

            frase = W["segno_servizio_frase_gb"].format(
                ora=_ora(r["t"]),
                parola=parola,
                prima=_gb_scritto(r["prima_gb"]),
                dopo=_gb_scritto(r["dopo_gb"]),
            )
        else:
            frase = W["segno_servizio_frase"].format(ora=_ora(r["t"]), parola=parola)
        out.append(
            {
                "t": int(r["t"]),
                "tipo": "servizio_file",
                "chi": r["chi"],
                "parola": parola,
                "frase": frase,
            }
        )
    for f in ctx["fermi"]:
        if f["t"] < ctx["adesso"] - SETTIMANA_S:
            continue
        out.append(
            {
                "t": int(f["t"]),
                "tipo": "fermo",
                "chi": "guardiano",
                "parola": W[SEGNO_PER_TIPO.get(f["tipo"], "segno_fermo")],
                "frase": _voce_fermo(f)["frase"],
            }
        )
    out.sort(key=lambda g: g["t"])
    return out


def _parte_successo(ctx: dict) -> dict:
    W = _parole()
    da = ctx["adesso"] - SETTIMANA_S
    tutte = []
    for r in ctx["riavvii"]:
        if r["esito"] == "fallito":
            frase = W["servizio_fallito"]
        elif r["esito"] == "non riparata":
            frase = W["servizio_non_liberato"]
        elif r["chi"] == "non_registrato":
            frase = _non_dalla_regola(ctx, "servizio_riavviato_non_registrato")
        else:
            frase = W["servizio_riavviato_da_solo"]
        tutte.append((r["t"], r["chi"], "servizio_file", frase))
    for r in ctx["registro"]:
        chiave = RIPARAZIONI.get(_cosa(r) or "")
        if chiave:
            tutte.append((r["_t"], "da_solo", "riparazione", W[chiave]))
    for f in ctx["fermi"]:
        tutte.append((f["t"], "guardiano", "fermo", _fatto_fermo(f)))
    tutte.sort(key=lambda x: x[0], reverse=True)
    parole_chi = {
        "da_solo": W["chi_da_solo"],
        "non_registrato": W["chi_non_registrato"],
        "guardiano": W["chi_per_la_memoria"],
    }
    voci = [
        {
            "t": int(t),
            "quando": _quando(t),
            "chi": chi,
            "chi_parola": parole_chi[chi],
            "tipo": tipo,
            "frase": frase,
        }
        for t, chi, tipo, frase in tutte
        if t >= da
    ][:VOCI_MAX]
    vuoto = None
    if not voci:
        if ctx["non_letti"] & ({"regole_registro", "regole_giri"} | FONTI_DEI_FERMI):
            vuoto = W["successo_non_letto"]
        elif tutte:
            vuoto = W["successo_vuoto"].format(data=_data(tutte[0][0]))
        else:
            vuoto = W["successo_vuoto_mai"]
    servizio = None
    regola = _regola(ctx["stato"], "memoria-fseventsd")
    soglia = _numero(regola.get("riavvio_gb"))
    if soglia is not None:
        riavvii = [r for r in ctx["riavvii"] if r["chi"] == "da_solo" and r["t"] >= da]
        servizio = {
            "soglia_gb": soglia,
            "frase_regola": W["servizio_regola"].format(gb=_gb(soglia)),
            "riavvii": [
                {
                    "t": int(r["t"]),
                    "quando": _quando(r["t"]),
                    "chi": r["chi"],
                    "prima_gb": r["prima_gb"],
                    "dopo_gb": r["dopo_gb"],
                    "esito": r["esito"],
                    "frase": W["servizio_riavviato_da_solo"]
                    if r["esito"] == "riparata"
                    else W["servizio_non_liberato"]
                    if r["esito"] == "non riparata"
                    else W["servizio_fallito"],
                }
                for r in riavvii
            ],
            "vuoto": None
            if riavvii
            else W["non_letto"]
            if "regole_registro" in ctx["non_letti"]
            else W["servizio_vuoto"],
        }
    return {"voci": voci, "vuoto": vuoto, "servizio_file": servizio}





def _nome_primo(x: dict) -> tuple[str, bool] | None:
    ""



    W = _parole()
    tipo, nome = x.get("tipo"), x.get("nome")
    ha_nome = isinstance(nome, str) and bool(nome)
    if tipo == "app":
        return (nome if ha_nome else W["lavoro_app_generico"]), False
    if tipo == "macos":
        return (W["servizio_nome"] if nome == "fseventsd" else W["lavoro_macos"]), False
    if tipo == "script":
        if not ha_nome:
            return W["lavoro_script_generico"], False
        return (_passo_per_owner(None, nome) or W["lavoro_nostro_script"]), True
    if tipo == "programma":
        return W["lavoro_programma_generico"], False
    return None


def _ultima_riga_valida(dati: bytes | None, adesso: float) -> dict | None:
    ""
    for riga in reversed((dati or b"").splitlines()):
        try:
            r = json.loads(riga.decode("utf-8", "replace"))
        except ValueError:
            continue
        t = _numero(r.get("t")) if isinstance(r, dict) else None
        if t is not None and t <= adesso:
            return r
    return None


def _voce_sessioni(
    gb: float, n: int | None, albero_gb: float | None = None, dall_anello=False
) -> dict:
    ""


    W = _parole()
    gb = round(gb, 1)
    peso = _peso(gb)
    voce = {
        "chiave": "sessioni",
        "nome": W["sessioni_nome"].format(n=n) if n is not None else W["sessioni_nome_senza"],
        "gb": gb,
        "peso": peso,
        "nostro": True,
        "frase": None,
    }
    if dall_anello:
        albero_gb = gb
    if albero_gb is not None:
        voce["albero_gb"] = round(albero_gb, 1)
        voce["albero_peso"] = _peso(round(albero_gb, 1))
    if n:
        if dall_anello:
            voce["frase"] = W["sessioni_frase_anello"].format(n=n, peso=peso)
        elif albero_gb is not None:
            voce["frase"] = W["sessioni_frase_albero"].format(
                n=n, peso=peso, albero=voce["albero_peso"]
            )
        else:
            voce["frase"] = W["sessioni_frase"].format(n=n, peso=peso, media=_peso(gb / n))
    if n is not None:
        voce["n"] = n
    return voce


def _parte_chi_pesa(ctx: dict) -> dict | None:
    ""


    W = _parole()
    adesso = ctx["adesso"]
    voci: list[dict] = []
    tempi: list[float] = []
    primi = None
    giro = ctx["giri"][-1] if ctx["giri"] else None
    if giro is not None and adesso - giro["_t"] <= PESO_VECCHIO_S:
        p = giro["regole"].get("memoria-processi")
        if isinstance(p, dict) and isinstance(p.get("primi"), list):
            primi = p["primi"]



    parte_anello = "sessioni" if primi is None else "sessioni_albero"
    ultima = _ultima_riga_valida(_leggi_byte(ctx, _domanda_sessioni(), parte_anello), adesso)
    eta_anello = None
    if (
        isinstance(ultima, dict)
        and _numero(ultima.get("b")) is not None
        and type(ultima.get("n")) is int
        and ultima["n"] > 0
        and _numero(ultima.get("t")) is not None
        and adesso - ultima["t"] >= 0
    ):
        eta_anello = adesso - ultima["t"]
    albero_gb = (
        ultima["b"] / 1024**3 if eta_anello is not None and eta_anello <= ANELLO_FRESCO_S else None
    )
    sessioni_dal_giro = False
    if primi is None and eta_anello is not None and eta_anello <= ANELLO_VECCHIO_S:
        voci.append(_voce_sessioni(ultima["b"] / 1024**3, ultima["n"], dall_anello=True))
        tempi.append(float(ultima["t"]))
    stato = ctx["stato"]
    scritto = _secondi_iso((stato or {}).get("scritto"))
    fs = _regola(stato, "memoria-fseventsd")
    misura = fs.get("misura") if isinstance(fs.get("misura"), dict) else {}
    if _numero(misura.get("gb")) is not None:
        soglia = _numero(fs.get("riavvio_gb"))
        voci.append(
            {
                "chiave": "servizio_file",
                "nome": W["servizio_nome"],
                "gb": round(float(misura["gb"]), 1),
                "peso": _peso(round(float(misura["gb"]), 1)),
                "nostro": False,
                "frase": W["servizio_peso_frase"].format(gb=_gb(soglia)) if soglia else None,
            }
        )
        t = _secondi_iso(fs.get("misurata_il")) or scritto
        if t:
            tempi.append(t)
    if primi is not None:
        for x in primi:
            if not isinstance(x, dict) or _numero(x.get("gb")) is None:
                continue
            n = x.get("n") if type(x.get("n")) is int else None
            if x.get("tipo") == "sessioni":
                voci.append(_voce_sessioni(float(x["gb"]), n, albero_gb))
                sessioni_dal_giro = True
                continue
            nome = _nome_primo(x)
            if nome is None:
                continue
            if (
                x.get("tipo") == "macos"
                and x.get("nome") == "fseventsd"
                and any(v["chiave"] == "servizio_file" for v in voci)
            ):
                continue
            voce = {
                "chiave": "lavoro",
                "nome": nome[0],
                "gb": round(float(x["gb"]), 1),
                "peso": _peso(round(float(x["gb"]), 1)),
                "nostro": nome[1],
                "frase": None,
            }
            if n is not None:
                voce["n"] = n
            voci.append(voce)
        tempi.append(giro["_t"])
    if not voci:
        return None
    voci.sort(key=lambda v: -v["gb"])
    voci = voci[:CHI_PESA_MAX]
    piu_vecchia = min(tempi) if tempi else None
    vecchia = piu_vecchia is not None and adesso - piu_vecchia > PESO_VECCHIO_S


    usata = ctx.get("usata")
    usata = usata if _numero(usata) is not None else None
    chiave_resto = "resto_frase" if sessioni_dal_giro else "resto_frase_senza_sessioni"

    def resto(quante: list[dict]) -> tuple[float | None, str | None, str | None]:
        if usata is None or vecchia:
            return None, None, None
        r = round(max(0.0, usata - sum(v["gb"] for v in quante)), 1)
        peso = (
            W["peso_minimo"] if r < 0.05 else W["peso_circa"].format(n=_num(r, 1 if r < 10 else 0))
        )
        return r, peso, W[chiave_resto].format(peso=peso)

    resto_gb, resto_peso, frase_resto = resto(voci)
    primi_gb, primi_peso, frase_primi = resto(voci[:CHI_PESA_DASHBOARD])
    return {
        "voci": voci,
        "ram_gb": ctx["ram_gb"],
        "ora": _ora(piu_vecchia) if piu_vecchia else None,
        "vecchia": vecchia,
        "frase_vecchia": W["alle"].format(ora=_ora(piu_vecchia)) if vecchia else None,
        "usata_gb": usata,
        "usata_peso": _peso(usata) if usata is not None else None,
        "resto_gb": resto_gb,
        "resto_peso": resto_peso,
        "frase_resto": frase_resto,
        "resto_primi_gb": primi_gb,
        "resto_primi_peso": primi_peso,
        "frase_resto_primi": frase_primi,
    }





def _storia_disco(ctx: dict) -> tuple[list[dict], bool]:
    ""

    punti = []
    dal_giro = False
    for percorso, del_giro in (
        (_radice_dati() / "system" / "secondbrain-disco.jsonl", False),
        (_cartella_regole() / "disco.jsonl", True),
    ):
        for p in _righe_json(_leggi_byte(ctx, percorso, "storia_disco") or b""):
            t, libero = _numero(p.get("t")), _numero(p.get("libero"))
            if t is None or libero is None or libero < 0 or t > ctx["adesso"]:
                continue
            punti.append({"t": t, "libero": int(libero)})
            dal_giro = dal_giro or del_giro
    punti.sort(key=lambda p: p["t"])
    return punti, dal_giro


def _chiede_disco(W: dict, disco: dict | None) -> tuple[str, str | None]:
    ""

    if (
        not disco
        or disco.get("salute") not in ("attenzione", "errore")
        or disco.get("motivo") == "raffica"
    ):
        return "neutro", None
    chiede = None
    if disco["motivo"] == "percento":
        chiede = W["chiede_disco_percento"].format(pct=_num(disco["percento_libero"]))
    elif disco["motivo"] == "autonomia" and disco.get("giorni_autonomia") is not None:
        n = _num(disco["giorni_autonomia"])
        chiede = _uno(W, "chiede_disco_autonomia", n).format(giorni=n)
    elif disco["motivo"] == "ore" and disco.get("ore_alla_fine") is not None:
        n = _num(disco["ore_alla_fine"])
        chiede = _uno(W, "chiede_disco_ore", n).format(ore=n)
    return disco["salute"], chiede


def _parte_disco(ctx: dict) -> dict | None:
    ""

    W = _parole()
    adesso = ctx["adesso"]
    try:
        u = ctx["uso_disco"]()
    except OSError:
        return None
    storia, dal_giro = _storia_disco(ctx)
    letta = "storia_disco" not in ctx["non_letti"]
    storia = [p for p in storia if adesso - p["t"] <= SETTIMANA_S]
    libero = u.free / 1e9
    totale = u.total / 1e9
    pct = 100 * u.free / u.total if u.total else 100.0
    recenti = [p for p in storia if adesso - p["t"] <= 3 * 3600]
    ritmo_ora = None
    if letta and recenti and adesso - recenti[0]["t"] >= 1800:
        ritmo_ora = (recenti[0]["libero"] - u.free) / 1e9 / ((adesso - recenti[0]["t"]) / 3600)
    ore = libero / ritmo_ora if ritmo_ora and ritmo_ora > 0.2 else None
    al_giorno = None
    giorni = None
    vecchie = [p for p in storia if GIORNO_S <= adesso - p["t"] <= SETTIMANA_S]
    if letta and vecchie:
        al_giorno = (vecchie[0]["libero"] - u.free) / 1e9 / ((adesso - vecchie[0]["t"]) / GIORNO_S)
        if al_giorno > 0:
            giorni = libero / al_giorno
    s_ = ctx["soglie_disco"]
    if (
        pct < s_["errore_pct"]
        or (giorni is not None and giorni < s_["autonomia_errore_giorni"])
        or (ore is not None and ore < 6)
    ):
        salute = "errore"
    elif (
        pct < s_["attenzione_pct"]
        or (giorni is not None and giorni < s_["autonomia_attenzione_giorni"])
        or (ritmo_ora is not None and ritmo_ora > s_["raffica_gb_ora"])
        or (ore is not None and ore < 24)
    ):
        salute = "attenzione"
    else:
        salute = "ok"
    motivo = None
    if salute != "ok":
        soglia_pct, soglia_giorni, ore_limite = (
            (s_["errore_pct"], s_["autonomia_errore_giorni"], 6)
            if salute == "errore"
            else (s_["attenzione_pct"], s_["autonomia_attenzione_giorni"], 24)
        )
        if pct < soglia_pct:
            motivo = "percento"
        elif giorni is not None and giorni < soglia_giorni:
            motivo = "autonomia"
        elif ore is not None and ore < ore_limite:
            motivo = "ore"
        else:
            motivo = "raffica"
    if al_giorno is not None and al_giorno > 0:
        frase_ritmo = (
            _uno(W, "disco_ritmo", _num(giorni)).format(gb=_num(al_giorno), giorni=_num(giorni))
            if giorni is not None
            else W["disco_ritmo_senza_giorni"].format(gb=_num(al_giorno))
        )
    elif al_giorno is not None:
        frase_ritmo = W["disco_non_scende"]
    else:
        frase_ritmo = None

    punti, buchi, tratto, prima = [], [], 0, None
    for p in [*storia, {"t": adesso, "libero": u.free}]:
        if prima is not None and p["t"] - prima > BUCO_DISCO_S:
            tratto += 1
            buchi.append({"da": int(prima), "a": int(p["t"])})
        prima = p["t"]
        punti.append({"t": int(p["t"]), "gb": round(p["libero"] / 1e9, 1), "tratto": tratto})
    proiezione = (
        {"giorni": round(giorni, 1), "fine_t": int(adesso + giorni * GIORNO_S)} if giorni else None
    )

    giorni_testo = None
    if proiezione:
        n = _num(giorni)
        giorni_testo = W["giorni_circa_1"] if n == "1" else W["giorni_circa_n"].format(n=n)
    frase_ritmo_ore = None
    if ritmo_ora is not None and ritmo_ora > 0:
        n_punti = len(recenti)
        gb_ora = _num(ritmo_ora, 1)
        frase_ritmo_ore = (
            W["disco_ritmo_ore_1"].format(gb=gb_ora)
            if n_punti == 1
            else W["disco_ritmo_ore_n"].format(gb=gb_ora, n=n_punti)
        )
    ore_buchi = round(sum(max(0, b["a"] - b["da"]) for b in buchi) / 3600)
    frase_buchi_ore = (
        None
        if ore_buchi < 1
        else W["ore_senza_dato_1"]
        if ore_buchi == 1
        else W["ore_senza_dato_n"].format(n=ore_buchi)
    )
    frase_soglie = None
    if "attenzione_pct" in s_ and "errore_pct" in s_:
        a_, e_ = _num(s_["attenzione_pct"]), _num(s_["errore_pct"])
        if "autonomia_attenzione_giorni" in s_ and "autonomia_errore_giorni" in s_:
            frase_soglie = W["disco_soglie_frase"].format(
                a=a_,
                e=e_,
                ga=_num(s_["autonomia_attenzione_giorni"]),
                ge=_num(s_["autonomia_errore_giorni"]),
            )
        else:
            frase_soglie = W["disco_soglie_frase_senza_giorni"].format(a=a_, e=e_)
    parte = {
        "salute": salute,
        "motivo": motivo,
        "percento_libero": round(pct, 1),
        "giorni_autonomia": round(giorni, 1) if giorni is not None else None,
        "ore_alla_fine": round(ore, 1) if ore is not None else None,
    }
    tono_testa, chiede = _chiede_disco(W, parte)


    if not letta:
        frase_testa = None
    elif chiede and motivo != "autonomia":
        frase_testa = f"{chiede} {frase_ritmo}" if frase_ritmo else chiede
    else:
        frase_testa = frase_ritmo or chiede
    return {
        "libero_gb": round(libero),
        "libero_testo": W["peso_gb"].format(n=_num(libero)),
        "giorni_testo": giorni_testo,
        "frase_ritmo_ore": frase_ritmo_ore,
        "frase_buchi_ore": frase_buchi_ore,
        "frase_soglie": frase_soglie,
        "frase_testa": frase_testa,
        "tono_testa": tono_testa,
        "totale_gb": round(totale),
        "percento_libero": round(pct, 1),
        "ritmo_gb_giorno": round(al_giorno, 1) if al_giorno is not None else None,
        "ritmo_gb_ora": round(ritmo_ora, 1) if ritmo_ora is not None else None,
        "ritmo_ore_punti": len(recenti) if ritmo_ora is not None else None,
        "giorni_autonomia": round(giorni, 1) if giorni is not None else None,
        "ore_alla_fine": round(ore, 1) if ore is not None else None,
        "salute": salute,
        "motivo": motivo,
        "frase": W["disco_frase"].format(libero=_num(libero), totale=_num(totale)),
        "frase_ritmo": frase_ritmo,
        "storia_letta": letta,
        "storia": punti,
        "buchi": buchi,
        "frase_buchi": None if dal_giro else W["disco_buchi"],
        "proiezione": proiezione,
        "soglie": {
            k: s_[k]
            for k in (
                "attenzione_pct",
                "errore_pct",
                "autonomia_attenzione_giorni",
                "autonomia_errore_giorni",
            )
            if k in s_
        },
        "chi_riempie": None,
    }





def _parte_regole(ctx: dict) -> dict | None:
    W = _parole()
    stato = ctx["stato"]
    if stato is None:
        return None
    adesso = ctx["adesso"]
    regole = [r for r in stato.get("regole") or [] if isinstance(r, dict) and r.get("chiave")]
    scritto = _secondi_iso(stato.get("scritto"))
    vecchia = scritto is None or adesso - scritto > REGOLE_VECCHIE_S
    da_guardare = [r for r in regole if r.get("esito") == "da guardare"]
    a_posto = len(regole) - len(da_guardare)

    def dal(r):
        return _secondi_iso(r.get("dal"))

    scegliere = []
    for r in sorted(da_guardare, key=lambda r: (dal(r) is None, dal(r) or 0)):
        t = dal(r)
        dal_frase = None
        if t is not None:
            dal_frase = (W["regole_dal_almeno"] if r.get("dal_almeno") else W["regole_dal"]).format(
                data=_data(t)
            )
        scegliere.append(
            {
                "chiave": str(r["chiave"]),
                "nome": _nome_regola(r),
                "dal": r.get("dal") if isinstance(r.get("dal"), str) else None,
                "dal_frase": dal_frase,
                "gravita": "errore" if r.get("gravita") == "errore" else None,
                "frase": W["regole_scelta"],
            }
        )

    da = adesso - SETTIMANA_S
    riparazioni = [r for r in ctx["registro"] if (_cosa(r) or "") in RIPARAZIONI]
    riparazioni += [
        r
        for r in ctx["registro"]
        if _cosa(r) == RIGA_RIAVVIO_SERVIZIO and r.get("esito") == "riparata"
    ]
    riparazioni.sort(key=lambda r: r["_t"], reverse=True)

    def frase_riparazione(r):
        if _cosa(r) == RIGA_RIAVVIO_SERVIZIO:
            return W["servizio_riavviato_da_solo"]
        return W[RIPARAZIONI[_cosa(r)]]

    sistemate = [
        {"t": int(r["_t"]), "quando": _quando(r["_t"]), "frase": frase_riparazione(r)}
        for r in riparazioni
        if r["_t"] >= da
    ][:VOCI_MAX]
    sistemate_vuoto = None
    if not sistemate:
        if "regole_registro" in ctx["non_letti"]:
            sistemate_vuoto = W["non_letto"]
        elif riparazioni:
            sistemate_vuoto = W["regole_sistemate_vuoto"].format(data=_data(riparazioni[0]["_t"]))
        else:
            sistemate_vuoto = W["regole_sistemate_mai"]


    ore = 168
    inizio = int(adesso // 3600 * 3600 - (ore - 1) * 3600)
    striscia = None
    sempre: list[str] = []
    frase_sempre = None
    if "regole_giri" not in ctx["non_letti"]:
        giri = [g for g in ctx["giri"] if g["_t"] >= inizio]
        righe_striscia = []
        for r in regole:
            celle = [0] * ore
            n_giri = n_guardare = 0
            for g in giri:
                v = g["regole"].get(r["chiave"])
                if not isinstance(v, dict):
                    continue
                cella = CELLE.get(v.get("esito"), 0) if isinstance(v.get("esito"), str) else 0
                if cella == 3 and v.get("gravita") == "errore":
                    cella = CELLA_ERRORE
                if not cella:
                    continue
                i = min(ore - 1, int((g["_t"] - inizio) // 3600))
                celle[i] = max(celle[i], cella)
                n_giri += 1
                n_guardare += cella >= 3
            righe_striscia.append(
                {
                    "chiave": str(r["chiave"]),
                    "nome": _nome_regola(r),
                    "celle": celle,
                    "giri": n_giri,
                    "giri_da_guardare": n_guardare,
                    "_adesso": r.get("esito") == "da guardare",
                }
            )
        righe_striscia.sort(key=lambda x: (not x["_adesso"], not x["giri_da_guardare"]))
        sempre = [
            x["chiave"] for x in righe_striscia if not x["_adesso"] and not x["giri_da_guardare"]
        ]
        for x in righe_striscia:
            x.pop("_adesso")
        primo = giri[0]["_t"] if giri else None

        dal_primo = ctx["giri"][0]["_t"] if ctx["giri"] else None
        corta = dal_primo is not None and dal_primo > inizio
        if sempre:
            if corta:
                chiave = "regole_sempre_1_dal" if len(sempre) == 1 else "regole_sempre_n_dal"
                frase_sempre = W[chiave].format(n=len(sempre), data=_data(dal_primo))
            else:
                frase_sempre = (
                    W["regole_sempre_1"]
                    if len(sempre) == 1
                    else W["regole_sempre_n"].format(n=len(sempre))
                )
        striscia = {
            "inizio": inizio,
            "ore": ore,
            "da": int(primo) if primo is not None else None,
            "frase_inizio": W["striscia_inizio"].format(data=_data(primo))
            if primo is not None
            else None,
            "legenda": {
                "0": W["celle_nessun_dato"],
                "1": W["celle_a_posto"],
                "2": W["celle_riparata"],
                "3": W["celle_da_guardare"],
                "4": W["celle_errore"],
            },
            "regole": righe_striscia,
        }
    return {
        "scritto": stato.get("scritto") if isinstance(stato.get("scritto"), str) else None,
        "vecchia": vecchia,
        "frase_vecchia": W["regole_vecchia"] if vecchia else None,
        "totale": len(regole),
        "a_posto": a_posto,
        "frase_conto": W["regole_conto"].format(ok=a_posto, n=len(regole)),
        "da_scegliere": scegliere,
        "sistemate": sistemate,
        "sistemate_vuoto": sistemate_vuoto,
        "striscia": striscia,
        "sempre_a_posto": sempre,
        "frase_sempre": frase_sempre,
    }






GRUPPI_PULIZIA = ("chiave", "spazio")


def _task_della_pulizia(chiuse_dal_ms: int) -> dict:
    ""
    import sb_attivita as A

    return A.task_della_pulizia(chiuse_dal_ms)


def _giorni_di_attesa(W: dict, giorni: int) -> str:
    if giorni <= 0:
        return W["pulizia_aspetta_oggi"]
    return W["pulizia_aspetta_1"] if giorni == 1 else W["pulizia_aspetta_n"].format(n=giorni)


def _voce_pulizia(W: dict, x: dict, adesso: float) -> dict | None:
    ""
    if not isinstance(x, dict) or not isinstance(x.get("id"), str):
        return None
    stato = x.get("stato") if isinstance(x.get("stato"), dict) else {}
    creata_ms = _numero(x.get("creata_ms"))
    creata = creata_ms / 1000 if creata_ms is not None else None
    giorni = max(0, int((adesso - creata) // GIORNO_S)) if creata is not None else None
    p = x.get("priorita") if type(x.get("priorita")) is int else 2
    return {
        "id": x["id"],
        "titolo": str(x.get("titolo") or ""),
        "pulizia": x.get("pulizia"),
        "stato_nome": stato.get("nome"),
        "stato_tipo": stato.get("tipo"),
        "stato_segno": stato.get("segno"),
        "stato_colore": stato.get("colore"),
        "priorita": p,
        "priorita_nome": x.get("priorita_nome") or f"P{p}",
        "creata": int(creata) if creata is not None else None,
        "giorni": giorni,
        "aspetta": _giorni_di_attesa(W, giorni) if giorni is not None else None,
    }


def _parte_pulizia(ctx: dict) -> dict:
    ""

    W = _parole()
    adesso = ctx["adesso"]
    dal = adesso - SETTIMANA_S
    lette = ctx["task_pulizia"](int(dal * 1000))
    gruppi = {g: {"voci": [], "chiuse": []} for g in GRUPPI_PULIZIA}
    for x in lette.get("aperte") or []:
        v = _voce_pulizia(W, x, adesso)
        if v is not None and v["pulizia"] in gruppi:
            gruppi[v["pulizia"]]["voci"].append(v)
    for x in lette.get("chiuse") or []:
        v = _voce_pulizia(W, x, adesso)
        chiusa_ms = _numero(x.get("chiusa_ms")) if isinstance(x, dict) else None
        if v is None or v["pulizia"] not in gruppi or chiusa_ms is None:
            continue
        chiusa = chiusa_ms / 1000
        if chiusa < dal or chiusa > adesso:
            continue
        v["chiusa"] = int(chiusa)
        v["frase_chiusa"] = W["pulizia_chiusa"].format(
            stato=_maiuscola(v["stato_nome"] or W["pulizia_chiusa_senza_stato"]), data=_data(chiusa)
        )
        gruppi[v["pulizia"]]["chiuse"].append(v)

    n = {k: len(g["voci"]) for k, g in gruppi.items()}
    totale = sum(n.values())
    for g in gruppi.values():

        g["voci"].sort(key=lambda v: (v["priorita"], -(v["giorni"] or 0), v["titolo"].casefold()))
        g["chiuse"].sort(key=lambda v: -v["chiusa"])
        g["voci"] = g["voci"][: VOCI_MAX * 5]
        g["chiuse"] = g["chiuse"][:VOCI_MAX]
    pezzi = []
    for k in GRUPPI_PULIZIA:
        if n[k]:
            pezzi.append(_uno(W, f"pulizia_conto_{k}", str(n[k])).format(n=n[k]))
    giorni = [v["giorni"] for g in gruppi.values() for v in g["voci"] if v["giorni"] is not None]
    giorni_max = max(giorni) if giorni else None
    frase_vecchia = None
    if giorni_max is not None:
        frase_vecchia = (
            W["pulizia_vecchia_oggi"]
            if giorni_max <= 0
            else W["pulizia_vecchia_1"]
            if giorni_max == 1
            else W["pulizia_vecchia_n"].format(n=giorni_max)
        )
    nessuna = not totale and not any(g["chiuse"] for g in gruppi.values())
    return {
        "letto": True,
        "n_aperte": totale,
        "valore": W["pulizia_valore_n"].format(n=totale) if totale else W["pulizia_valore_0"],
        "frase_conto": ", ".join(pezzi) or None,
        "frase_vecchia": frase_vecchia,
        "giorni_max": giorni_max,
        "giorni_chiuse": SETTIMANA_S // GIORNO_S,
        "titolo_chiuse": W["pulizia_chiuse_titolo"],
        "vuoto": W["pulizia_vuoto"] if nessuna else None,
        "gruppi": [
            {
                "chiave": k,
                "titolo": W[f"pulizia_gruppo_{k}"],
                "n": n[k],
                "vuoto": W[f"pulizia_vuoto_{k}"],
                "voci": gruppi[k]["voci"],
                "chiuse": gruppi[k]["chiuse"],
            }
            for k in GRUPPI_PULIZIA
        ],
    }





def _fermo_da_migliorare(f: dict, sotto: int) -> bool:
    ""



    if f["tipo"] == "oltre_il_suo_posto" or f["serviva"] is not False:
        return False
    if f["pct"] is None or f["pct"] >= sotto:
        return False
    if f["tipo"] == "non_partito":
        return f.get("soglia_allora") is not None and f["soglia_allora"] == f.get("soglia_oggi")
    return True


def _parte_da_migliorare(ctx: dict, parti: dict) -> dict:
    ""
    W = _parole()
    voci = []

    disco = parti.get("disco")
    soglia = (ctx.get("soglie_disco") or {}).get("autonomia_attenzione_giorni")
    if (
        disco
        and disco.get("giorni_autonomia") is not None
        and type(soglia) in (int, float)
        and disco["giorni_autonomia"] < soglia
        and disco.get("ritmo_gb_giorno")
    ):
        n = _num(disco["giorni_autonomia"])
        voci.append(
            {
                "chiave": "disco_autonomia",
                "frase": _uno(W, "migliorare_disco", n).format(
                    gb=_num(disco["ritmo_gb_giorno"]), giorni=n
                ),
                "chi": "noi",
                "chi_parola": W["chi_noi"],
            }
        )

    da = ctx["adesso"] - SETTIMANA_S
    sotto = ctx["scala"]["sforzo"]
    for f in ctx["fermi"]:
        if len(voci) >= MIGLIORARE_MAX:
            break
        if f["t"] < da or not _fermo_da_migliorare(f, sotto):
            continue
        cosa = f.get("cosa_frase") or f["cosa"]
        if f["tipo"] == "non_partito":
            chiave = (
                "migliorare_non_partito_generico" if f.get("generico") else "migliorare_non_partito"
            )
            frase = W[chiave].format(cosa=cosa, data=_data(f["t"]), ora=_ora(f["t"]), n=f["pct"])
        else:
            frase = W["migliorare_fermo"].format(
                cosa=cosa, data=_data(f["t"]), ora=_ora(f["t"]), n=f["pct"]
            )
        voci.append(
            {
                "chiave": "fermo_senza_bisogno",
                "frase": _maiuscola(frase),
                "chi": "noi",
                "chi_parola": W["chi_noi"],
            }
        )
    voci = voci[:MIGLIORARE_MAX]
    ora = _ora(ctx["adesso"])
    vuoto = None
    vicino = None
    if not voci:
        vuoto = (
            W["migliorare_vuoto"] if _fermi_letti(ctx) else W["migliorare_vuoto_senza_fermi"]
        ).format(ora=ora)



        if disco and disco.get("giorni_autonomia") is not None and type(soglia) in (int, float):
            vicino = {
                "chiave": "disco_autonomia",
                "misura": disco["giorni_autonomia"],
                "soglia": soglia,
                "unita": "giorni",
                "frase": W["vicino_disco"].format(
                    giorni=_num(disco["giorni_autonomia"]), soglia=_num(soglia)
                ),
            }
    return {"voci": voci, "vuoto": vuoto, "controllato_alle": ora, "vicino": vicino}





def _fermo_adesso(ctx: dict, pct: int | None) -> dict | None:
    ""

    righe = ctx.get("telemetria") or []
    if pct is None or pct < ctx["scala"]["sforzo"] or not righe:
        return None
    r = righe[-1]
    if (
        ctx["adesso"] - r[T] > TELEMETRIA_VECCHIA_S
        or r[FERMO_DAL] is None
        or r[T] - r[FERMO_DAL] < FERMO_S
        or round(r[PCT]) != pct
    ):
        return None
    dal = r[FERMO_DAL]
    i = bisect.bisect_left(righe, (dal,))
    return {
        "dal": int(dal),
        "ora": _ora(dal),
        "frase": _parole()["fermo_adesso"].format(n=pct, ora=_ora(dal)),
        "_gb_dal": righe[i][GB] if i < len(righe) else None,
    }


def _parte_adesso(ctx: dict, parti: dict) -> dict:
    W = _parole()
    s = ctx["scala"]
    try:
        pct, compressa = ctx["pressione"]()
    except Exception:  # noqa: BLE001
        pct, compressa = None, None
    if pct is not None and _numero(pct) is None:
        pct = None
    if compressa is not None and _numero(compressa) is None:
        compressa = None
    livello = _livello(pct, s)
    disco = parti.get("disco")
    regole = parti.get("regole")
    tono_disco, chiede = _chiede_disco(W, disco)
    fermo = _fermo_adesso(ctx, pct)
    gb_dal = fermo.pop("_gb_dal") if fermo else None
    nota = None
    if livello == "bene":
        frase = W["verdetto_bene_corto"] if chiede else W["verdetto_bene"]
    elif livello == "sforzo" and fermo:

        frase = fermo["frase"]
        if compressa is not None:
            giu = gb_dal is not None and gb_dal - compressa >= 1
            frase += " " + (W["verdetto_fermo_giu"] if giu else W["verdetto_fermo_pari"]).format(
                gb=_gb(compressa)
            )
    elif livello == "sforzo":
        frase = W["verdetto_sforzo"]
    elif livello == "attesa":
        frase = W["verdetto_attesa"].format(n=pct)
    elif livello == "critica":
        frase = W["verdetto_critica"].format(n=pct)
    else:
        frase = W["verdetto_non_misurata"]
    if fermo and livello in ("attesa", "critica"):
        nota = fermo["frase"]
    tono_memoria = {"attesa": "attenzione", "critica": "errore"}.get(livello, "neutro")
    ordine = ("neutro", "attenzione", "errore")
    tono = max(tono_memoria, tono_disco, key=ordine.index)
    non_si_sa = []
    if regole and regole.get("vecchia"):
        non_si_sa.append(W["non_si_sa_regole"])
    for g in ctx["guasti"]:
        chiave = NON_LETTO_FRASE.get(g["parte"])
        if chiave and W[chiave] not in non_si_sa:
            non_si_sa.append(W[chiave])
    numeri: dict = {}
    if pct is not None:
        numeri["memoria"] = {
            "vista": "memoria",
            "titolo": W["numero_memoria_titolo"],
            "valore": W["numero_memoria_valore"].format(n=pct),
            "nota": W["numero_memoria_nota"].format(gb=_gb(compressa))
            if compressa is not None
            else None,
            "tono": tono_memoria,
        }
    fermi = parti.get("fermi")

    if fermi is not None and fermi.get("letti"):
        numeri["fermi"] = {
            "vista": "memoria",
            "titolo": W["numero_fermi_titolo"],
            "valore": str(fermi["n_settimana"]),
            "nota": W["numero_fermi_nota"],
            "tono": "neutro",
        }
    if disco:
        if not disco.get("storia_letta", True):
            nota_disco = W["numero_disco_nota_non_letta"]
        elif disco.get("ritmo_gb_giorno") is None:
            nota_disco = W["numero_disco_nota_senza"]
        elif disco["ritmo_gb_giorno"] > 0:
            nota_disco = W["numero_disco_nota"].format(gb=_num(disco["ritmo_gb_giorno"]))
        else:
            nota_disco = W["numero_disco_nota_ferma"]
        numeri["disco"] = {
            "vista": "disco",
            "titolo": W["numero_disco_titolo"],
            "valore": W["numero_disco_valore"].format(gb=_num(disco["libero_gb"])),
            "nota": nota_disco,
            "tono": tono_disco,
        }
    scelte = None
    if regole:
        n = len(regole["da_scegliere"])
        if n == 0:
            nota_regole = W["numero_regole_nota_tutte"]
        elif n == 1:
            nota_regole = W["numero_regole_nota_1"]
        else:
            nota_regole = W["numero_regole_nota_n"].format(n=n)
        numeri["regole"] = {
            "vista": "regole",
            "titolo": W["numero_regole_titolo"],
            "valore": W["numero_regole_valore"].format(ok=regole["a_posto"], n=regole["totale"]),
            "nota": nota_regole,
            "tono": "neutro",
        }
        if n:

            urgente = any(x.get("gravita") == "errore" for x in regole["da_scegliere"])
            if urgente:
                frase_scelte = (
                    W["scelte_tue_1_semplice"] if n == 1 else W["scelte_tue_n_semplice"].format(n=n)
                )
            else:
                frase_scelte = W["scelte_tue_1"] if n == 1 else W["scelte_tue_n"].format(n=n)
            scelte = {"n": n, "urgente": urgente, "frase": frase_scelte}
    return {
        "memoria_pct": pct,
        "compressa_gb": compressa,

        "compressa_testo": W["peso_gb"].format(n=_gb(compressa)) if compressa is not None else None,
        "livello": livello,
        "soglie": dict(s),
        "fermo": fermo,
        "verdetto": {
            "frase": frase,
            "tono": tono,
            "chiede": chiede,
            "non_si_sa": non_si_sa,
            "nota": nota,
        },
        "numeri": numeri,
        "scelte_tue": scelte,
    }





def _prova(guasti: list, nome: str, fai, vuoto=None):
    try:
        return fai()

    except Exception as e:  # noqa: BLE001
        guasti.append({"parte": nome, "errore": type(e).__name__})
        return vuoto


def stato_mac(adesso: float | None = None) -> dict:
    ""
    guasti: list[dict] = []
    try:
        adesso = time.time() if adesso is None else adesso
        ctx: dict = {
            "adesso": adesso,
            "pressione": _pressione,
            "uso_disco": _uso_disco,
            "task_pulizia": _task_della_pulizia,
            "guasti": guasti,
            "non_letti": set(),
        }
        ctx["scala"] = _prova(guasti, "scala", _scala)
        if ctx["scala"] is None:

            raise RuntimeError("scala")

        def telemetria():
            try:
                return _coda_telemetria(_telemetria(), adesso - SETTIMANA_S - PASSO_7G_S, adesso)
            except FileNotFoundError:
                return None

        ctx["telemetria"] = _prova(guasti, "telemetria", telemetria)
        ctx["stato"] = _prova(guasti, "regole_stato", lambda: _stato_regole(ctx))
        ctx["giri"] = _prova(guasti, "regole_giri", lambda: _giri(ctx), [])
        ctx["registro"] = _prova(guasti, "regole_registro", lambda: _registro(ctx), [])
        ctx["avvio_mac"] = _prova(guasti, "avvio_mac", _avvio_del_mac)
        ctx["ram_gb"] = _prova(guasti, "ram", _ram_gb)
        ctx["usata"] = _prova(guasti, "memoria_usata", _memoria_usata)
        ctx["soglie_disco"] = _prova(guasti, "soglie_disco", _soglie_disco)
        ctx["fermi"] = _prova(guasti, "fermi", lambda: _tutti_i_fermi(ctx), [])
        ctx["riavvii"] = _prova(guasti, "riavvii", lambda: _riavvii_servizio(ctx), [])
        ctx["segni"] = _prova(guasti, "segni", lambda: _segni(ctx), [])
        parti: dict = {}
        parti["memoria_24h"] = _prova(guasti, "memoria_24h", lambda: _parte_memoria_24h(ctx))
        parti["memoria_7g"] = _prova(guasti, "memoria_7g", lambda: _parte_memoria_7g(ctx))
        parti["fermi"] = _prova(guasti, "fermi", lambda: _parte_fermi(ctx))
        parti["successo"] = _prova(guasti, "successo", lambda: _parte_successo(ctx))
        parti["chi_pesa"] = _prova(guasti, "chi_pesa", lambda: _parte_chi_pesa(ctx))

        parti["disco"] = (
            _prova(guasti, "disco", lambda: _parte_disco(ctx)) if ctx["soglie_disco"] else None
        )
        parti["regole"] = _prova(guasti, "regole", lambda: _parte_regole(ctx))


        parti["pulizia"] = _prova(guasti, "pulizia", lambda: _parte_pulizia(ctx))
        parti["da_migliorare"] = _prova(
            guasti, "da_migliorare", lambda: _parte_da_migliorare(ctx, parti)
        )
        adesso_parte = _prova(guasti, "adesso", lambda: _parte_adesso(ctx, parti))
        parole = _prova(guasti, "parole", lambda: dict(_parole()), {})
        return {
            "ok": True,
            "contratto": CONTRATTO,
            "scritto": datetime.fromtimestamp(adesso).astimezone().isoformat(timespec="seconds"),
            "lingua": "en" if _en() else "it",
            "parole": parole,
            "adesso": adesso_parte,
            **parti,
            "guasti": guasti,
        }
    except Exception as e:  # noqa: BLE001
        guasti.append({"parte": "verbo", "errore": type(e).__name__})
        return _risposta_illeggibile(guasti)




ILLEGGIBILE = {
    "en": "Mac status can't be read right now.",
    "it": "Lo stato del Mac adesso non si legge.",
}


def _risposta_illeggibile(guasti: list) -> dict:
    ""

    lingua = "en" if _en() else "it"
    try:
        frase = _parole()["stato_non_si_legge"]
    except Exception:  # noqa: BLE001
        frase = ILLEGGIBILE[lingua]
    return {"ok": False, "contratto": CONTRATTO, "lingua": lingua, "frase": frase, "guasti": guasti}


def rispondi() -> int:
    ""

    try:
        out = stato_mac()
    except Exception as e:  # noqa: BLE001
        out = _risposta_illeggibile([{"parte": "verbo", "errore": type(e).__name__}])
    sys.stdout.buffer.write(risposta_json(out) + b"\n")
    sys.stdout.buffer.flush()
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(rispondi())
