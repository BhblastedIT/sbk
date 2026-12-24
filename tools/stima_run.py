""

































from __future__ import annotations

import bisect
import importlib.util
import json
import os
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"


TENUTE = 30
ULTIMI_TENTATIVI = 10

POCHE_MISURE = 3


ORDINE_MODI = ("propaga", "ricostruisci", "ingest", "tutto")


RIUSCITI = frozenset({"completed", "success"})

NON_LAVORATI = frozenset(
    {
        "timeout",
        "lock",
        "yield_memoria",
        "non_adesso",
        "senza_abbonamento",
        "esecutore_non_parte",
        "riprende",
        "exited",
        "dry_run",
        "killed_budget",
        "killed_pressione",
    }
)

CODICI_NON_LAVORATI = frozenset({124, -2, 75})




SECONDI_PER_RICHIESTA_02_12 = {"l3_extract_rel": 3.92, "l3_extract": 4.82}
ATTESA_02_12_S = 865.0


TOKEN_PER_PUNTO = (533_000, 781_000)


@dataclass(frozen=True)
class Misura:
    ""

    secondi: float | None
    misure: int
    ultima: str | None
    massimo: float | None
    durate: tuple[float, ...] = field(default_factory=tuple)
    da_dove: str = "misure"

    @staticmethod
    def mai() -> Misura:
        return Misura(None, 0, None, None, (), "mai")


def _data_root() -> Path:
    return Path(os.environ.get("SBK_DATA_ROOT", str(Path.home() / ".sbk-data")))





def _modulo(nome: str, percorso: Path):
    ""
    if nome in sys.modules:
        return sys.modules[nome]
    try:
        for p in (str(TOOLS), str(TOOLS / "cross-source")):
            if p not in sys.path:
                sys.path.insert(0, p)
        spec = importlib.util.spec_from_file_location(nome, percorso)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[nome] = mod
        spec.loader.exec_module(mod)
        return mod

    except Exception:  # noqa: BLE001
        sys.modules.pop(nome, None)
        return None


def _catena():
    return _modulo("xs_pipeline_run", TOOLS / "cross-source" / "xs-pipeline-run.py")


def _giro_l0():
    return _modulo("xs_l0_refresh", TOOLS / "cross-source" / "xs-l0-refresh.py")


def nomi_del_catalogo(xpr=None) -> dict[str, str]:
    ""
    xpr = xpr or _catena()
    return {p.nome: p.id for p in getattr(xpr, "CATENA", [])} if xpr else {}


def letture_del_catalogo(xpr=None) -> dict[str, str]:
    ""
    xpr = xpr or _catena()
    if not xpr:
        return {}
    gruppi = (
        ("L1_SCRIPTS_BASE", "l1_phase1"),
        ("L1_SCRIPTS_DEPENDENT", "l1_phase2"),
        ("L1_SCRIPTS_WA_DEEP", "l1_phase3_wa_deep"),
        ("L1_SCRIPTS_SPEAKERS", "l1_speaker_analysis"),
    )
    out: dict[str, str] = {}
    for attributo, stadio in gruppi:
        for fonte in getattr(xpr, attributo, {}) or {}:
            out[fonte] = stadio
    for fonte in getattr(xpr, "L1_SCRIPTS_PRE", {}) or {}:
        stadio = xpr.stadio_di_lettura(fonte) if hasattr(xpr, "stadio_di_lettura") else None
        if stadio:
            out[fonte] = stadio
    return out





def file_delle_misure(archivi: int = 12) -> list[Path]:
    ""
    sistema = _data_root() / "system"
    vecchi = sorted(sistema.glob("pipeline-metrics-*.jsonl"))[-archivi:] if archivi else []
    return [*vecchi, sistema / "pipeline-metrics.jsonl"]


def diari_dello_scarico() -> list[Path]:
    ""
    base = _data_root() / "work" / "sbk"
    return sorted(
        [*base.glob("pipeline-fullrun/*/esiti.tsv"), *base.glob("pipeline-scarichi/*/esiti.tsv")]
    )


def _ha_lavorato(riga: dict, *, solo_riuscite: bool) -> bool:
    stato = str(riga.get("status") or "")
    if stato in RIUSCITI:
        lavoro = riga.get("lavoro")
        return not (isinstance(lavoro, dict) and lavoro.get("niente_di_nuovo"))
    if solo_riuscite or stato in NON_LAVORATI or stato.startswith("killed_"):
        return False
    codice = riga.get("exit_code")
    return codice not in CODICI_NON_LAVORATI


def _righe_delle_misure(files: list[Path]):
    for f in files:
        try:
            with f.open(encoding="utf-8", errors="replace") as fh:
                for testo in fh:
                    try:
                        riga = json.loads(testo)
                    except ValueError:
                        continue
                    if isinstance(riga, dict):
                        yield riga
        except OSError:
            continue


def _righe_dei_diari(diari: list[Path]):
    ""

    for diario in diari:
        try:
            righe = diario.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        prima: datetime | None = None
        for testo in righe:
            campi = testo.split("\t")
            if len(campi) < 3:
                continue

            ts = ora_del_diario(diario.parent.name, campi[0])
            if ts is None:
                continue
            if campi[1] == "backup-kb" and campi[2].startswith("rc="):
                rc = campi[2].removeprefix("rc=")
                if prima is not None and rc.lstrip("-").isdigit():
                    yield {
                        "ts": ts.strftime("%Y-%m-%dT%H:%M:%S"),
                        "stadio_id": "l0:backup-kb",
                        "status": "completed" if rc == "0" else "failed",
                        "exit_code": int(rc),
                        "duration_s": max(0.0, (ts - prima).total_seconds()),
                        "caller": "giro-l0",
                    }
            elif len(campi) >= 5 and campi[2].startswith("tent."):
                rc = campi[3].removeprefix("rc=")
                durata = campi[4].removesuffix("s")
                if rc.lstrip("-").isdigit() and durata.replace(".", "", 1).isdigit():
                    numero = campi[2].removeprefix("tent.")
                    yield {
                        "ts": ts.strftime("%Y-%m-%dT%H:%M:%S"),
                        "stadio_id": f"l0:{campi[1]}",
                        "status": "completed" if rc == "0" else "failed",
                        "exit_code": int(rc),
                        "duration_s": float(durata),
                        "caller": "giro-l0",

                        "tentativo": int(numero) if numero.isdigit() else 1,
                    }
            prima = ts


def ora_del_diario(cartella: str, campo: str) -> datetime | None:
    ""



    anno = cartella[:4] if cartella[:4].isdigit() else f"{datetime.now():%Y}"
    try:
        ts = datetime.strptime(f"{anno}/{campo}", "%Y/%d/%m %H:%M:%S")
    except ValueError:
        return None
    try:
        giorno = datetime.strptime(cartella[:10], "%Y-%m-%d")
    except ValueError:
        return ts
    if ts < giorno - timedelta(days=2):
        try:
            return ts.replace(year=ts.year + 1)
        except ValueError:
            return None
    return ts


def _quando_nel_diario(diario: Path, campo: str) -> datetime | None:
    return ora_del_diario(diario.parent.name, campo)


def durate_dello_scarico_per_giro(diari: list[Path] | None = None) -> dict[str, Misura]:
    ""






    diari = diari_dello_scarico() if diari is None else diari
    per_chiave: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for diario in diari:
        aperti: dict[str, list[datetime]] = {}
        chiusi: list[tuple[str, datetime, datetime]] = []
        for riga in _righe_dei_diari([diario]):
            ts = datetime.strptime(riga["ts"], "%Y-%m-%dT%H:%M:%S")
            chiave = riga["stadio_id"]
            inizio = ts - timedelta(seconds=float(riga["duration_s"]))
            if int(riga.get("tentativo") or 1) <= 1 or chiave not in aperti:
                if chiave in aperti:
                    chiusi.append((chiave, *aperti[chiave]))
                aperti[chiave] = [inizio, ts]
            else:
                aperti[chiave][1] = max(aperti[chiave][1], ts)
        chiusi += [(k, *v) for k, v in aperti.items()]
        for chiave, inizio, fine in chiusi:
            per_chiave[chiave].append(
                (fine.strftime("%Y-%m-%dT%H:%M:%S"), max(0.0, (fine - inizio).total_seconds()))
            )
    return {k: _misura(sorted(v), "per_giro") for k, v in per_chiave.items()}


def misure_dello_scarico(
    riuscite: dict[str, Misura] | None = None, **come_durate
) -> dict[str, Misura]:
    ""




    per_giro = durate_dello_scarico_per_giro(come_durate.get("diari"))
    if riuscite is None:
        riuscite = durate_per_id(solo_riuscite=True, **come_durate)
    out = {k: m for k, m in riuscite.items() if k.startswith("l0:")}
    out.update(per_giro)
    return out



_RUN_DELLA_STESSA_FORMA = {"tutto": ("poi-tutto", "poi-ingest"), "ingest": ("poi-ingest",)}


def ultimo_run_intero(modo: str, diari: list[Path] | None = None) -> dict | None:
    ""


    forme = _RUN_DELLA_STESSA_FORMA.get(modo)
    if not forme:
        return None
    diari = diari_dello_scarico() if diari is None else diari
    trovato = None
    for diario in diari:
        if diario.parent.parent.name != "pipeline-fullrun":
            continue
        try:
            righe = [
                r.split("\t")
                for r in diario.read_text(encoding="utf-8", errors="replace").splitlines()
            ]
        except OSError:
            continue
        inizio = next((c for c in righe if len(c) >= 4 and c[1] == "INIZIO"), None)
        fine = next((c for c in reversed(righe) if len(c) >= 3 and c[1] == "FINE"), None)
        if not inizio or not fine or inizio[3] not in forme or len(inizio) > 4:
            continue
        if fine[2] != "non chiusi: nessuno":
            continue
        t0, t1 = _quando_nel_diario(diario, inizio[0]), _quando_nel_diario(diario, fine[0])
        copia = next(
            (c for c in righe if len(c) >= 3 and c[1] == "backup-kb" and c[2] == "rc=0"), None
        )
        t_copia = _quando_nel_diario(diario, copia[0]) if copia else None
        if t0 is None or t1 is None or t1 < t0:
            continue
        voce = {
            "inizio": t0.strftime("%Y-%m-%dT%H:%M:%S"),
            "fine": t1.strftime("%Y-%m-%dT%H:%M:%S"),
            "s": (t1 - t0).total_seconds(),
            "scarico_s": (t_copia - t0).total_seconds() if t_copia and t_copia >= t0 else None,
            "forma": inizio[3].removeprefix("poi-"),
        }
        if trovato is None or voce["inizio"] > trovato["inizio"]:
            trovato = voce
    return trovato




QUOTA_DEL_PIANO = 0.75


_SCARTI_Q15 = range(-48, 57)

_SCARTO_TOLLERANZA_S = 120


def _scarto_del_run(
    fine_locale: datetime,
    ore_utc: list[datetime],
    inizio_rilettura: datetime | None = None,
    somme: list[float] | None = None,
) -> timedelta | None:
    ""







    trovati = []
    for q in _SCARTI_Q15:
        scarto = timedelta(minutes=15 * q)
        bersaglio = fine_locale - scarto
        i = bisect.bisect_left(ore_utc, bersaglio - timedelta(seconds=_SCARTO_TOLLERANZA_S))
        if i < len(ore_utc) and ore_utc[i] <= bersaglio + timedelta(seconds=_SCARTO_TOLLERANZA_S):
            if inizio_rilettura is None or somme is None:
                return scarto
            trovati.append(scarto)
    if not trovati:
        return None
    vera = (fine_locale - inizio_rilettura).total_seconds()

    def distanza(scarto: timedelta) -> float:
        a = bisect.bisect_left(ore_utc, inizio_rilettura - scarto)
        b = bisect.bisect_right(ore_utc, fine_locale - scarto + timedelta(seconds=5))
        return abs((somme[b] - somme[a]) - vera)

    return min(trovati, key=distanza)


def run_interi(
    *,
    metrics: list[Path] | None = None,
    diari: list[Path] | None = None,
    nomi: dict[str, str] | None = None,
    letture: dict[str, str] | None = None,
    passi_del_piano: int | None = None,
) -> list[dict]:
    ""








    diari = diari_dello_scarico() if diari is None else diari
    if passi_del_piano is None:
        l0r = _giro_l0()
        passi_del_piano = len(getattr(l0r, "PIANO", ()) or ()) if l0r else 0
    sorgenti = _sorgenti_dei_passi()
    candidati = []
    for diario in diari:
        if diario.parent.parent.name != "pipeline-fullrun":
            continue
        try:
            righe = [
                r.split("\t")
                for r in diario.read_text(encoding="utf-8", errors="replace").splitlines()
            ]
        except OSError:
            continue
        inizio = next((c for c in righe if len(c) >= 4 and c[1] == "INIZIO"), None)
        fine = next((c for c in reversed(righe) if len(c) >= 3 and c[1] == "FINE"), None)
        copia = next(
            (c for c in righe if len(c) >= 3 and c[1] == "backup-kb" and c[2] == "rc=0"), None
        )
        if not inizio or not fine or not copia or len(inizio) > 4:
            continue
        if inizio[3] not in ("poi-ingest", "poi-tutto"):
            continue
        finale = next(
            (
                c
                for c in reversed(righe)
                if len(c) >= 4 and c[1] in ("ingest", "tutto") and c[2].startswith("tent.")
            ),
            None,
        )
        if not finale or finale[3] != "rc=0":
            continue
        n = inizio[2].split(" ", 1)[0]
        if passi_del_piano and (not n.isdigit() or int(n) < QUOTA_DEL_PIANO * passi_del_piano):
            continue
        t0, tc, t1 = (_quando_nel_diario(diario, c[0]) for c in (inizio, copia, fine))
        if not (t0 and tc and t1) or not (t0 <= tc <= t1):
            continue
        candidati.append(
            (
                diario,
                t0,
                tc,
                t1,
                inizio[3],
                _falliti_dello_scarico(righe, sorgenti),
                _senza_falliti_del_diario(diario, righe),
            )
        )
    if not candidati:
        return []
    nomi = nomi_del_catalogo() if nomi is None else nomi
    letture = letture_del_catalogo() if letture is None else letture
    metrics = file_delle_misure() if metrics is None else metrics
    righe_catena: list[tuple[datetime, dict]] = []
    for riga in _righe_delle_misure(metrics):
        if riga.get("caller") not in (None, "orchestrator"):
            continue
        try:
            ts = datetime.strptime(str(riga.get("ts") or "")[:19], "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            continue
        righe_catena.append((ts, riga))
    righe_catena.sort(key=lambda x: x[0])
    ore = [t for t, _ in righe_catena]

    somme = [0.0]
    for _, riga in righe_catena:
        d = riga.get("duration_s")
        somme.append(somme[-1] + (float(d) if isinstance(d, int | float) else 0.0))
    out: list[dict] = []
    for diario, t0, tc, t1, forma, falliti, senza_falliti in candidati:
        scarto = _scarto_del_run(t1, ore, tc, somme)
        stadi: dict[str, float] = defaultdict(float)
        if scarto is not None:
            a = bisect.bisect_left(ore, tc - scarto)
            b = bisect.bisect_right(ore, t1 - scarto + timedelta(seconds=5))
            for _, riga in righe_catena[a:b]:
                chiave = _chiave(riga, nomi, letture)
                durata = riga.get("duration_s")
                if not chiave or not isinstance(durata, int | float):
                    continue
                if chiave.startswith("l1:"):
                    chiave = letture.get(chiave.removeprefix("l1:")) or chiave
                stadi[chiave] += float(durata)
        out.append(
            {
                "run": diario.parent.name,
                "fine": t1.strftime("%Y-%m-%dT%H:%M:%S"),
                "scarico_s": (tc - t0).total_seconds(),
                "rilettura_s": (t1 - tc).total_seconds(),
                "legato": scarto is not None,
                "stadi": dict(stadi),


                "forma": forma,
                "falliti_s": falliti,


                "senza_falliti_s": senza_falliti,
            }
        )
    out.sort(key=lambda r: r["fine"])
    return out


def _sorgenti_dei_passi() -> dict[str, str]:
    ""
    l0r = _giro_l0()
    out = {}
    for p in getattr(l0r, "PIANO", ()) or ():
        nome, sorgente = getattr(p, "nome", None), getattr(p, "sorgente", None)
        if nome and sorgente:
            out[str(nome)] = str(sorgente)
    return out


def _falliti_dello_scarico(righe: list[list[str]], sorgenti: dict[str, str] | None = None) -> float:
    ""





    sorgenti = sorgenti or {}
    per_fonte: dict[str, float] = defaultdict(float)
    for c in righe:
        if len(c) < 5 or not c[2].startswith("tent.") or c[1] in ("ingest", "tutto"):
            continue
        rc = c[3].removeprefix("rc=")
        durata = c[4].removesuffix("s")
        if not rc.lstrip("-").isdigit() or rc == "0":
            continue
        try:
            per_fonte[sorgenti.get(c[1], c[1])] += float(durata)
        except ValueError:
            continue
    return round(max(per_fonte.values(), default=0.0), 1)


def _senza_falliti_del_diario(diario: Path, righe: list[list[str]]) -> float | None:
    ""



    corsie = [
        [x.strip() for x in c[2].split(",") if x.strip()]
        for c in righe
        if len(c) >= 3 and c[1].startswith("corsia:") and c[2] != "non partita"
    ]
    if not corsie:
        return None
    riusciti: dict[str, float] = defaultdict(float)
    copia_s, prima = None, None
    for c in righe:
        ts = ora_del_diario(diario.parent.name, c[0]) if c and c[0] else None
        if len(c) >= 5 and c[2].startswith("tent.") and c[3] == "rc=0":
            try:
                riusciti[c[1]] += float(c[4].removesuffix("s"))
            except ValueError:
                pass
        if (
            len(c) >= 3
            and c[1] == "backup-kb"
            and c[2] == "rc=0"
            and ts
            and prima
            and copia_s is None
        ):
            copia_s = max(0.0, (ts - prima).total_seconds())
        if ts is not None:
            prima = ts
    if copia_s is None:
        return None
    lunga = max(sum(riusciti.get(p, 0.0) for p in passi) for passi in corsie)
    return round(lunga + copia_s, 1)


def scarico_senza_falliti(riuscite: dict[str, Misura], corsie: list[list[str]]) -> float | None:
    ""



    if not corsie:
        return None
    lunga = 0.0
    for passi in corsie:
        s = 0.0
        for nome in passi:
            m = riuscite.get(f"l0:{nome}")
            if m is None or m.secondi is None:
                return None
            s += m.secondi
        lunga = max(lunga, s)
    copia = riuscite.get("l0:backup-kb")
    if copia is None or copia.secondi is None:
        return None
    return round(lunga + copia.secondi, 1)


def intervallo_dei_run_interi(runs: list[dict]) -> dict | None:
    ""





    tenuti = sorted(runs, key=lambda r: r["fine"])[-TENUTE:]
    if len(tenuti) < POCHE_MISURE:
        return None
    interi = [float(r["scarico_s"]) + float(r["rilettura_s"]) for r in tenuti]
    scarichi = [float(r["scarico_s"]) for r in tenuti]
    return {
        "runs": len(tenuti),
        "min_s": round(min(interi), 1),
        "max_s": round(max(interi), 1),
        "scarico_min_s": round(min(scarichi), 1),
        "scarico_max_s": round(max(scarichi), 1),
        "falliti_max_s": round(max(float(r.get("falliti_s") or 0.0) for r in tenuti), 1),
        "senza_modelli": all(r.get("forma") == "poi-ingest" for r in tenuti),


        **_intervallo_senza_falliti(tenuti),
    }




MIN_RUN_SENZA_FALLITI = 2


def _intervallo_senza_falliti(runs: list[dict]) -> dict:
    valori = [float(r["senza_falliti_s"]) for r in runs if r.get("senza_falliti_s") is not None]
    if len(valori) < MIN_RUN_SENZA_FALLITI:
        return {
            "senza_falliti_runs": len(valori),
            "senza_falliti_min_s": None,
            "senza_falliti_max_s": None,
        }
    return {
        "senza_falliti_runs": len(valori),
        "senza_falliti_min_s": round(min(valori), 1),
        "senza_falliti_max_s": round(max(valori), 1),
    }


def cifra_dello_scarico(
    riuscite: dict[str, Misura], corsie: list[list[str]], intervallo: dict | None
) -> tuple[float | None, str]:
    ""




    if intervallo and intervallo.get("senza_falliti_max_s") is not None:
        return float(intervallo["senza_falliti_max_s"]), "senza_falliti"
    s = scarico_senza_falliti(riuscite, corsie)
    return (s, "senza_falliti_almeno") if s is not None else (None, "")


def misure_dei_run_interi(runs: list[dict]) -> dict[str, Misura]:
    ""

    per: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for r in runs:
        per["l0_download"].append((r["fine"], float(r["scarico_s"])))
        if not r.get("legato"):
            continue
        for stadio, s in (r.get("stadi") or {}).items():
            per[stadio].append((r["fine"], float(s)))
    return {k: _misura(sorted(v), "run_interi") for k, v in per.items()}


def _chiave(riga: dict, nomi: dict[str, str], letture: dict[str, str]) -> str | None:
    if riga.get("stadio_id"):
        return str(riga["stadio_id"])
    fonte = riga.get("source")
    if not fonte:
        return None
    if fonte in nomi:
        return nomi[fonte]
    if fonte in letture:
        return f"l1:{fonte}"
    return None


def _misura(durate: list[tuple[str, float]], da_dove: str) -> Misura:
    tenute = durate[-TENUTE:]
    if not tenute:
        return Misura.mai()
    valori = [d for _, d in tenute]
    return Misura(
        secondi=round(statistics.median(valori), 1),
        misure=len(valori),
        ultima=tenute[-1][0],
        massimo=max(valori[-ULTIMI_TENTATIVI:]),
        durate=tuple(valori),
        da_dove=da_dove,
    )


def _modi_validi(modo: str | None) -> set[str] | None:
    if modo is None or modo not in ORDINE_MODI:
        return None
    return set(ORDINE_MODI[ORDINE_MODI.index(modo) :])


def durate_per_id(
    *,
    lavorate: bool = True,
    solo_riuscite: bool = False,
    modo: str | None = None,
    metrics: list[Path] | None = None,
    diari: list[Path] | None = None,
    nomi: dict[str, str] | None = None,
    letture: dict[str, str] | None = None,
) -> dict[str, Misura]:
    ""
    nomi = nomi_del_catalogo() if nomi is None else nomi
    letture = letture_del_catalogo() if letture is None else letture
    metrics = file_delle_misure() if metrics is None else metrics
    diari = diari_dello_scarico() if diari is None else diari
    validi = _modi_validi(modo)

    nuove: dict[str, list[tuple[str, float]]] = defaultdict(list)
    vecchie: dict[str, list[tuple[str, float]]] = defaultdict(list)

    per_run: dict[str, dict[str, list]] = defaultdict(dict)

    def tieni(riga: dict) -> None:
        chiave = _chiave(riga, nomi, letture)
        durata = riga.get("duration_s")
        if not chiave or not isinstance(durata, int | float):
            return
        if lavorate and not _ha_lavorato(riga, solo_riuscite=solo_riuscite):
            return
        ts = str(riga.get("ts") or "")
        if chiave.startswith("l0:"):
            nuove[chiave].append((ts, float(durata)))
            return
        modo_riga = riga.get("modo")
        if validi is not None and modo_riga is not None and modo_riga not in validi:
            return
        (vecchie if validi is not None and modo_riga is None else nuove)[chiave].append(
            (ts, float(durata))
        )
        if chiave.startswith("l1:") and riga.get("run_id"):
            stadio = letture.get(chiave.removeprefix("l1:"))
            if stadio:
                voce = per_run[stadio].setdefault(str(riga["run_id"]), [ts, 0.0])
                voce[0] = max(voce[0], ts)
                voce[1] += float(durata)

    for riga in _righe_delle_misure(metrics):
        if riga.get("caller") not in (None, "orchestrator"):
            continue
        tieni(riga)
    for riga in _righe_dei_diari(diari):
        tieni(riga)

    out: dict[str, Misura] = {}
    for chiave in set(nuove) | set(vecchie):
        n = sorted(nuove.get(chiave, []))
        if len(n) >= POCHE_MISURE or not vecchie.get(chiave):
            out[chiave] = _misura(n, "misure")
        else:
            out[chiave] = _misura(sorted([*vecchie[chiave], *n]), "vecchie")

    for stadio in set(letture.values()):
        runs = sorted((ts, s) for ts, s in per_run.get(stadio, {}).values())
        if len(runs) >= POCHE_MISURE:
            out[stadio] = _misura(runs, "misure")
            continue
        fonti = [out[f"l1:{f}"] for f, s in letture.items() if s == stadio and f"l1:{f}" in out]
        if fonti and stadio not in out:
            out[stadio] = Misura(
                secondi=round(sum(m.secondi or 0 for m in fonti), 1),
                misure=min(m.misure for m in fonti),
                ultima=max((m.ultima or "" for m in fonti), default=None) or None,
                massimo=sum(m.massimo or 0 for m in fonti),
                durate=(),
                da_dove="per_fonte",
            )
    return out


def durate_in_liste(
    misure: dict[str, Misura] | None = None, **come_durate
) -> dict[str, list[float]]:
    ""



    if misure is None:
        misure = durate_per_id(**come_durate)
    return {str(k): [float(x) for x in m.durate] for k, m in (misure or {}).items()}


def durate_per_previsione(**come_durate) -> dict[str, float]:
    ""
    nomi = come_durate.get("nomi")
    if nomi is None:
        nomi = nomi_del_catalogo()
        come_durate["nomi"] = nomi
    durate = durate_per_id(solo_riuscite=True, **come_durate)
    out = {k: m.secondi for k, m in durate.items() if m.secondi is not None}




    letture = come_durate.get("letture")
    runs = run_interi(
        metrics=come_durate.get("metrics"),
        diari=come_durate.get("diari"),
        nomi=nomi,
        letture=letture_del_catalogo() if letture is None else letture,
    )
    dai_run = misure_dei_run_interi(runs)
    out.update(
        {
            k: m.secondi
            for k, m in dai_run.items()
            if m.misure >= POCHE_MISURE and m.secondi is not None
        }
    )


    if "l0_download" in out:
        senza_falliti, _ = cifra_dello_scarico(
            durate, _corsie_dello_scarico(), intervallo_dei_run_interi(runs)
        )
        if senza_falliti is not None:
            out["l0_download"] = senza_falliti
    for nome, pid in nomi.items():
        if pid in out:
            out[nome] = out[pid]
    return out





def file_misure_modelli() -> Path:
    return _data_root() / "system" / "misure-modelli.jsonl"


def scrivi_misure_modelli(
    stadio: str,
    per_fonte: dict[str, dict],
    *,
    durata_s: float,
    attesa_s: float | None,
    fermo: str | None = None,
    run_id: str | None = None,
    percorso: Path | None = None,
) -> Path | None:
    ""


    campi = ("richieste", "fallite", "token_ingresso", "token_uscita", "caratteri_ingresso")
    fonti = {
        str(f): {c: int((v or {}).get(c) or 0) for c in campi} for f, v in (per_fonte or {}).items()
    }
    riga = {
        "schema": 1,
        "ts": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S"),
        "stadio": stadio,
        "run_id": run_id if run_id is not None else os.environ.get("SBK_RUN_ID"),
        "durata_s": round(float(durata_s), 1),
        "attesa_s": None if attesa_s is None else round(float(attesa_s), 1),
        "fermo": fermo,
        "fonti": fonti,
    }
    dove = percorso or file_misure_modelli()
    try:
        dove.parent.mkdir(parents=True, exist_ok=True)
        with dove.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(riga, ensure_ascii=False, separators=(",", ":")) + "\n")
        return dove
    except OSError:
        return None


def leggi_misure_modelli(percorso: Path | None = None) -> list[dict]:
    out = []
    for riga in _righe_delle_misure([percorso or file_misure_modelli()]):
        if riga.get("schema") == 1 and riga.get("stadio"):
            out.append(riga)
    return out


@dataclass(frozen=True)
class RitmoModello:
    ""

    attesa_s: float
    s_per_richiesta: float | None
    token_per_carattere: float | None
    misure: int
    da_dove: str


def ritmo_modello(stadio: str, righe: list[dict] | None = None) -> RitmoModello:
    righe = leggi_misure_modelli() if righe is None else righe
    sue = [r for r in righe if r.get("stadio") == stadio][-TENUTE:]
    per_richiesta, attese, token, caratteri = [], [], 0, 0
    for r in sue:
        fonti = (r.get("fonti") or {}).values()
        richieste = sum(int(f.get("richieste") or 0) for f in fonti)
        token += sum(int(f.get("token_ingresso") or 0) for f in fonti)
        caratteri += sum(int(f.get("caratteri_ingresso") or 0) for f in fonti)
        attesa = r.get("attesa_s")
        if isinstance(attesa, int | float):
            attese.append(float(attesa))
        if richieste and isinstance(r.get("durata_s"), int | float):
            per_richiesta.append(max(0.0, float(r["durata_s"]) - float(attesa or 0)) / richieste)
    rapporto = token / caratteri if token and caratteri else None
    if per_richiesta:
        return RitmoModello(
            attesa_s=statistics.median(attese) if attese else ATTESA_02_12_S,
            s_per_richiesta=round(statistics.median(per_richiesta), 3),
            token_per_carattere=rapporto,
            misure=len(per_richiesta),
            da_dove="misure",
        )
    costante = SECONDI_PER_RICHIESTA_02_12.get(stadio)
    return RitmoModello(
        attesa_s=ATTESA_02_12_S,
        s_per_richiesta=costante,
        token_per_carattere=rapporto,
        misure=1 if costante else 0,
        da_dove="02_12" if costante else "mai",
    )




CAMPI_CONTO = (
    "documenti",
    "fuori_pavimento",
    "senza_data",
    "letti",
    "da_leggere",
    "richieste",
    "caratteri_ingresso",
)


def leggi_conto(percorso: Path) -> dict | None:
    ""

    try:
        d = json.loads(Path(percorso).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("schema") != 1 or not d.get("stadio"):
        return None
    totale = d.get("totale")
    fonti = d.get("fonti")
    if not isinstance(totale, dict) or not isinstance(fonti, list):
        return None
    obbligatori = [c for c in CAMPI_CONTO if c != "senza_data"]
    if any(not isinstance(totale.get(c), int) for c in obbligatori):
        return None
    for f in fonti:
        if (
            not isinstance(f, dict)
            or not f.get("fonte")
            or any(not isinstance(f.get(c), int) for c in obbligatori)
        ):
            return None
    d.setdefault("pavimento", {})
    d.setdefault("incrementale_invariato", False)
    totale.setdefault("senza_data", 0)
    return d





def _corsie_dello_scarico() -> list[list[str]]:
    ""
    l0r = _giro_l0()
    corsie = _modulo("sb_corsie", TOOLS / "secondbrain" / "sb_corsie.py")
    if not l0r or not corsie:
        return []
    try:
        base, altre = corsie.corsie_del_piano(list(l0r.PIANO))
    except Exception:  # noqa: BLE001
        return []
    return [[p.nome for p in base], *([p.nome for p in ps] for ps in altre.values())]


def _abbonamento_libero() -> bool | None:
    xpr = _catena()
    try:
        return bool(xpr._abbonamento_disponibile()) if xpr else None
    except Exception:  # noqa: BLE001
        return None


def _tetto_per_run(xpr, pid: str) -> int | None:
    ""

    leggi = getattr(xpr, "tetto_per_run_s", None)
    if leggi is None:
        return None
    try:
        t = leggi(pid)
    except Exception:  # noqa: BLE001 - the estimate does not fall over because of a threshold
        return None
    return int(t) if isinstance(t, int | float) and t > 0 else None


def stima_prima(
    modo: str,
    *,
    conti: dict[str, dict] | None = None,
    abbonamento_libero: bool | None = None,
    adesso: datetime | None = None,
    corsie: list[list[str]] | None = None,
    catena=None,
    righe_modelli: list[dict] | None = None,
    **come_durate,
) -> dict:
    ""

    xpr = catena or _catena()
    adesso = adesso or datetime.now()
    conti = conti or {}
    come_durate.setdefault("nomi", nomi_del_catalogo(xpr))
    come_durate.setdefault("letture", letture_del_catalogo(xpr))
    durate = durate_per_id(solo_riuscite=True, modo=None if modo == "l0" else modo, **come_durate)




    dai_run: dict[str, Misura] = {}
    intervallo = None
    if modo in ("tutto", "ingest"):
        runs = run_interi(
            metrics=come_durate.get("metrics"),
            diari=come_durate.get("diari"),
            nomi=come_durate["nomi"],
            letture=come_durate["letture"],
        )
        dai_run = {
            k: m
            for k, m in misure_dei_run_interi(runs).items()
            if m.misure >= POCHE_MISURE and m.secondi is not None
        }
        intervallo = intervallo_dei_run_interi(runs)

    step: list[dict] = []
    fuori: list[dict] = []
    poco, mai = [], []
    almeno = False


    scarico = None
    if modo in ("tutto", "ingest", "l0"):
        corsie = _corsie_dello_scarico() if corsie is None else corsie


        dello_scarico = misure_dello_scarico(durate, diari=come_durate.get("diari"))
        dette = []
        for passi in corsie:
            s, senza, per_passo = 0.0, [], []
            for nome in passi:
                m = dello_scarico.get(f"l0:{nome}")
                if m and m.secondi is not None:
                    s += m.secondi
                else:
                    senza.append(nome)

                per_passo.append(
                    {
                        "passo": nome,
                        "s": m.secondi if m else None,
                        "misure": m.misure if m else 0,
                    }
                )
            dette.append(
                {
                    "passi": list(passi),
                    "s": round(s, 1),
                    "senza_misura": senza,
                    "per_passo": per_passo,
                }
            )
        copia = dello_scarico.get("l0:backup-kb")
        decide = max(range(len(dette)), key=lambda i: dette[i]["s"]) if dette else None
        s_scarico = (dette[decide]["s"] if dette else 0.0) + (
            copia.secondi if copia and copia.secondi else 0.0
        )

        misure_scarico = [p["misure"] for c in dette for p in c["per_passo"] if p["misure"]]
        senza = [n for c in dette for n in c["senza_misura"]]
        scarico = {
            "corsie": dette,
            "decide": decide,
            "copia_s": copia.secondi if copia else None,
        }
        intero = dai_run.get("l0_download")
        if intero is not None:

            scarico["corsie_s"] = round(s_scarico, 1) if dette else None







            senza_falliti, come = cifra_dello_scarico(durate, corsie, intervallo)
            scarico["senza_falliti_s"] = senza_falliti
            voce = {
                "id": "l0_download",
                "fase": "scarico",
                "s": senza_falliti if senza_falliti is not None else intero.secondi,
                "misure": intero.misure,
                "ultima": intero.ultima,
                "da_dove": come or "run_interi",
                "run_interi_s": intero.secondi,
            }
            if come == "senza_falliti_almeno":
                almeno = True
            if intervallo:
                voce["senza_falliti_min_s"] = intervallo.get("senza_falliti_min_s")
                voce["senza_falliti_max_s"] = intervallo.get("senza_falliti_max_s")


                voce["min_s"], voce["max_s"] = (
                    intervallo["scarico_min_s"],
                    intervallo["scarico_max_s"],
                )
                voce["falliti_max_s"] = intervallo.get("falliti_max_s")
            step.append(voce)
        else:

            if senza or not dette or not (copia and copia.secondi is not None):
                almeno = True
            step.append(
                {
                    "id": "l0_download",
                    "fase": "scarico",
                    "s": round(s_scarico, 1) if dette else None,
                    "misure": max(misure_scarico) if misure_scarico else 0,
                    "ultima": None,
                    "da_dove": "corsie" if dette else "mai",
                }
            )
            if not dette:
                mai.append("l0_download")


    modelli = None
    passi = [] if modo == "l0" or not xpr else list(xpr.perimetro(modo))
    ritmi = {}
    tot_modelli = defaultdict(int)
    pavimenti: dict[str, str | None] = {}
    s_modelli = 0.0
    for p in passi:
        if p.coi_modelli:
            conto = conti.get(p.id)
            fuori_regime = getattr(p, "fuori_dal_regime", "")
            if fuori_regime:
                documenti = (
                    conto["totale"]["da_leggere"] + conto["totale"]["fuori_pavimento"]
                    if conto
                    else None
                )
                fuori.append({"id": p.id, "motivo": "fuori_dal_regime", "documenti": documenti})
                continue
            if abbonamento_libero is None:
                abbonamento_libero = _abbonamento_libero()
            if abbonamento_libero is False:
                documenti = conto["totale"]["da_leggere"] if conto else None
                fuori.append({"id": p.id, "motivo": "senza_abbonamento", "documenti": documenti})
                continue
            if conto:
                ritmo = ritmi[p.id] = ritmo_modello(p.id, righe_modelli)
                t = conto["totale"]
                for c in CAMPI_CONTO:
                    tot_modelli[c] += int(t.get(c) or 0)
                pavimenti.update(conto.get("pavimento") or {})
                if ritmo.s_per_richiesta is None:
                    s, da_dove = None, "mai"
                elif t["richieste"] == 0:
                    s, da_dove = 0.0, ritmo.da_dove
                else:
                    s, da_dove = (
                        ritmo.attesa_s + t["richieste"] * ritmo.s_per_richiesta,
                        ritmo.da_dove,
                    )



                tetto = _tetto_per_run(xpr, p.id)
                senza_tetto = None
                if s is not None and tetto is not None and s > tetto:
                    senza_tetto, s = s, float(tetto)
                voce = {
                    "id": p.id,
                    "fase": p.fase,
                    "s": None if s is None else round(s, 1),
                    "misure": ritmo.misure,
                    "ultima": None,
                    "da_dove": da_dove,
                }
                if tetto is not None:
                    voce["tetto_per_run_s"] = tetto
                if senza_tetto is not None:
                    voce["al_tetto"] = True
                    voce["senza_tetto_s"] = round(senza_tetto, 1)


                if conto.get("almeno"):
                    voce["almeno"] = True
                    almeno = True
                step.append(voce)
                if s is None:
                    mai.append(p.id)
                    almeno = True
                else:
                    s_modelli += s
                    if ritmo.misure < POCHE_MISURE:
                        poco.append(p.id)
                continue

        m = dai_run.get(p.id) or durate.get(p.id) or Misura.mai()
        step.append(
            {
                "id": p.id,
                "fase": p.fase,
                "s": m.secondi,
                "misure": m.misure,
                "ultima": m.ultima,
                "da_dove": m.da_dove,
            }
        )
        if m.secondi is None:
            mai.append(p.id)
            almeno = True
        elif m.misure < POCHE_MISURE:
            poco.append(p.id)

    if tot_modelli or ritmi:
        rapporti = [r.token_per_carattere for r in ritmi.values() if r.token_per_carattere]
        token = (
            round(tot_modelli["caratteri_ingresso"] * statistics.mean(rapporti))
            if rapporti
            else None
        )
        modelli = {
            "documenti": tot_modelli["da_leggere"],
            "richieste": tot_modelli["richieste"],
            "caratteri": tot_modelli["caratteri_ingresso"],
            "token_ingresso": token,
            "s": round(s_modelli, 1),
            "punti_min": None if token is None else round(token / TOKEN_PER_PUNTO[1], 1),
            "punti_max": None if token is None else round(token / TOKEN_PER_PUNTO[0], 1),
            "misure": min((r.misure for r in ritmi.values()), default=0),
            "fuori_pavimento": tot_modelli["fuori_pavimento"],
            "senza_data": tot_modelli["senza_data"],
            "pavimento": pavimenti,
        }


    fasi: list[dict] = []
    for voce in step:
        if not fasi or fasi[-1]["id"] != voce["fase"]:
            fasi.append(
                {
                    "id": voce["fase"],
                    "s": 0.0,
                    "misure_min": None,
                    "run_misurati": 0,
                    "senza_misura": 0,
                    "step": [],
                }
            )
        f = fasi[-1]
        f["step"].append(voce["id"])
        if voce["s"] is None:
            f["senza_misura"] += 1
        else:
            f["s"] = round(f["s"] + voce["s"], 1)
        f["misure_min"] = (
            voce["misure"] if f["misure_min"] is None else min(f["misure_min"], voce["misure"])
        )


        f["run_misurati"] = max(f["run_misurati"], int(voce["misure"] or 0))

    totale = round(sum(v["s"] for v in step if v["s"] is not None), 1)
    return {
        "modo": modo,
        "quando": adesso.strftime("%Y-%m-%dT%H:%M:%S"),
        "totale_s": totale,
        "almeno": almeno,
        "fine": None
        if almeno
        else (adesso + timedelta(seconds=totale)).strftime("%Y-%m-%dT%H:%M:%S"),
        "fasi": fasi,
        "step": step,
        "scarico": scarico,
        "modelli": modelli,
        "poco_misurati": poco,
        "mai_misurati": mai,
        "fuori": fuori,
        "abbonamento_libero": abbonamento_libero,

        "ultimo_run": ultimo_run_intero(modo, come_durate.get("diari")),


        "run_interi": intervallo if dai_run.get("l0_download") is not None else None,
    }
