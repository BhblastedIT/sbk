""


































from __future__ import annotations

import importlib.util
import json
import os
import plistlib
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

QUI = Path(__file__).resolve().parent
RADICE = QUI.parents[2]
APP = RADICE / "tools" / "secondbrain" / "sb-app.py"
LINGUE = ("en", "it")
STATI = ("bene", "non-va")
FUSO = timezone(timedelta(hours=0))
ADESSO = datetime(2026, 12, 7, 22, 56, 36, tzinfo=FUSO)
GB = 1024**3


SERVIZI = (
    (
        "local.esempio.copie",
        "",
        {"StartCalendarInterval": {"Hour": 3, "Minute": 0}},
        "Makes the backup copies every night.",
        "Fa le copie di sicurezza ogni notte.",
    ),
    (
        "local.esempio.misura",
        "",
        {"StartInterval": 30},
        "Records memory pressure every 30 seconds.",
        "Registra la pressione della memoria ogni 30 secondi.",
    ),
    (
        "local.esempio.riepilogo",
        ".disabled-20261201",
        {"StartCalendarInterval": {"Hour": 8, "Minute": 0}},
        "A morning summary. Turned off on Dec 1.",
        "Un riepilogo del mattino. Spento l'1/12.",
    ),
)

PASSI = ("Step A", "Step B", "Step C")


class _Tempo:
    ""

    def __getattr__(self, nome):
        return getattr(time, nome)

    @staticmethod
    def time():
        return ADESSO.timestamp()


def _fisso(vero):
    ""

    class _Fisso(vero):
        @classmethod
        def now(cls, tz=None):
            base = cls.fromtimestamp(ADESSO.timestamp(), ADESSO.tzinfo)
            return base.astimezone(tz) if tz else base.replace(tzinfo=None)

    return _Fisso


def _sotto(percorso, radice: Path) -> None:
    if not Path(percorso).resolve().is_relative_to(radice.resolve()):
        raise SystemExit(f"stopped: {percorso} is not in the temporary folder {radice}")


def _locale(d: datetime) -> str:
    return d.astimezone(FUSO).strftime("%Y-%m-%dT%H:%M:%S")


def _regole(stato: str) -> dict:
    ""
    fisso = "non-va" if stato == "non-va" else "bene"
    it = json.loads((QUI / f"stato-mac-{fisso}.it.json").read_text(encoding="utf-8"))["regole"]
    en = json.loads((QUI / f"stato-mac-{fisso}.en.json").read_text(encoding="utf-8"))["regole"]
    nomi_en = {r["chiave"]: r["nome"] for r in en["striscia"]["regole"]}
    regole = []
    app = iter(("App A", "App B", "App C"))
    for r in it["striscia"]["regole"]:
        piene = [c for c in r.get("celle") or [] if c]
        ultima = piene[-1] if piene else 1
        esito = "da guardare" if ultima >= 3 else ("riparata" if ultima == 2 else "a posto")
        voce = {
            "chiave": r["chiave"],
            "nome": r["nome"],
            "nome_en": nomi_en.get(r["chiave"]),
            "perche": "lo controlla a ogni giro",
            "perche_en": "it checks it at every round",
            "esito": esito,
        }
        if esito == "da guardare" and r["chiave"].startswith("app-"):
            voce["restano"] = [
                {
                    "voce": f"/Applications/{next(app)}.app",
                    "perche": "va vista da te",
                    "perche_en": "it needs you to look",
                }
            ]
        regole.append(voce)
    return {
        "scritto": it["scritto"],
        "regole": regole,
        "da_guardare": sum(1 for r in regole if r["esito"] == "da guardare"),
    }


def _registro_regole(stato: str) -> str:
    ""
    if stato != "non-va":
        return ""
    riga = {
        "ora": (ADESSO - timedelta(days=1)).isoformat(timespec="seconds"),
        "cartella": str(Path.home() / "Esempio" / "copia-di-prova"),
        "cosa": "tolta da Spotlight",
        "per": "/Applications/App C.app",
    }
    return json.dumps(riga, ensure_ascii=False) + "\n"


def _misure(stato: str) -> list[dict]:
    ""
    quando = (ADESSO - timedelta(hours=1)).isoformat(timespec="seconds")

    def v(vid, nome, stato_voce="dato"):
        return {"id": vid, "nome": nome, "stato": stato_voce, "serve": "", "quando": quando}

    manca = "manca" if stato == "non-va" else "dato"
    return [
        {
            "responsabile": "App A",
            "quando": quando,
            "gruppi": [
                {
                    "id": "sistema",
                    "titolo": "sistema",
                    "voci": [
                        v("accessibilita", "Accessibility"),
                        v("schermo", "Screen Recording", manca),
                    ],
                },
                {"id": "disco", "titolo": "disco", "voci": [v("disco", "Full Disk Access")]},
            ],
        },
        {
            "responsabile": "App B",
            "quando": quando,
            "gruppi": [
                {
                    "id": "sistema",
                    "titolo": "sistema",
                    "voci": [v("accessibilita", "Accessibility")],
                }
            ],
        },
    ]


def _guasti(stato: str) -> list[dict]:
    ""
    perche = [("budget", 2), ("budget", 5)] if stato == "non-va" else [("budget", 2)]
    if stato == "non-va":
        perche += [("budget", 3), ("pressione", 1)]
    fuori = []
    for i, (cosa, giorni) in enumerate(perche):
        quando = (ADESSO - timedelta(days=giorni, hours=i)).astimezone(UTC_)
        fuori.append(
            {
                "error_type": "memory_kill",
                "error_message": "oltre il budget" if cosa == "budget" else "pressione critica",
                "timestamp": quando.strftime("%Y-%m-%dT%H:%M:%S+00:00"),
                "source": PASSI[i % len(PASSI)],
            }
        )
    return fuori


UTC_ = timezone.utc  # noqa: UP017 -- the same form as the rest of the bench


def _righe_lavori(stato: str) -> list[dict]:
    ""
    ieri = (ADESSO - timedelta(days=1)).replace(hour=3, minute=0)
    copie = {"key": "local.esempio.copie", "outcome": "ok", "last_run": _locale(ieri)}
    if stato == "non-va":
        copie = {**copie, "outcome": "failed", "detail": "exit 1"}
    misura = {
        "key": "local.esempio.misura",
        "outcome": "ok",
        "last_run": _locale(ADESSO - timedelta(minutes=1)),
    }
    if stato == "non-va":
        misura = {**misura, "punctuality": "stale", "last_run": _locale(ADESSO - timedelta(days=2))}
    return [copie, misura]


def figlio(lingua: str, stato: str, radice: Path) -> int:  # noqa: PLR0915
    base = radice / f"{stato}-{lingua}"
    cartelle = {
        "SBK_DATA_ROOT": base / "dati",
        "SBK_DATA": base / "dati",
        "SBK_PRIVATE_DIR": base / "propri",
        "SBK_JOBS_ROOT": base / "jobs",
        "SB_INBOX_ZERO_DIR": base / "inbox-zero",
        "SB_ATTIVITA_DIR": base / "attivita",
        "SB_REGOLE_MAC_DIR": base / "regole-mac",
        "SB_PERMESSI_DIR": base / "permessi",
        "SBK_LAUNCH_AGENTS": base / "LaunchAgents",
    }
    for c in cartelle.values():
        c.mkdir(parents=True, exist_ok=True)
    os.environ.update({k: str(v) for k, v in cartelle.items()})
    os.environ.update(
        {
            "SB_LINGUA": lingua,
            "TZ": "UTC",
            "SB_TELEMETRIA_MEMORIA": str(base / "nessuna-telemetria"),
            "SB_DOMANDA_SESSIONI": str(base / "nessuna-domanda"),
            "SB_PERMESSI_NON_MISURARE": "1",
            "SB_AVVISI_SECCO": "1",
            "SB_LAVORI_SECCO": "1",
            "SB_RIPARTENZA_SECCA": "1",
            "SB_DIARI_CHIUSI": "1",
        }
    )

    os.environ.pop("SB_LAUNCHCTL_MUTO", None)
    time.tzset()

    spec = importlib.util.spec_from_file_location("sb_app_banco_strumenti", APP)
    app = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_banco_strumenti"] = app
    spec.loader.exec_module(app)
    import pipeline_dlq
    import sbk_resources as R

    _sotto(app.__file__, RADICE)
    _sotto(app.DATA_ROOT, radice)
    _sotto(app.REGOLE_MAC_DIR, radice)

    mod = app._permessi_modulo()
    _sotto(mod.CARTELLA, radice)
    vietati = sorted(
        {Path.home().name, *app.AUTOMATISMI, *app._FAMIGLIE_NOSTRE, *getattr(mod, "APP_DI_OWNER", ())}

        - {"", app.P.APP_IT["sigla"]}
    )


    app.time = _Tempo()
    app.datetime = _fisso(app.datetime)

    pct = 0.78 if stato == "non-va" else 0.16
    R.SOLA_LETTURA = True
    R.pressure = lambda: R.Pressure(
        seg_ratio=pct,
        seg_total=int(pct * 1000),
        seg_limit=1000,
        free_bytes=4 * GB,
        compressed_bytes=int((61.4 if stato == "non-va" else 9.2) * GB),
        available_bytes=(9 if stato == "non-va" else 40) * GB,
    )
    R.budget = lambda **_k: SimpleNamespace(job_bytes=(4 if stato == "non-va" else 12) * GB)
    R.shared_state = lambda: SimpleNamespace(n_leases=2 if stato == "non-va" else 1, pool_frac=0.55)
    R.total_ram_bytes = lambda: 64 * GB
    pipeline_dlq.get_all_failures = lambda include_resolved=True: _guasti(stato)

    agenti = Path(os.environ["SBK_LAUNCH_AGENTS"])
    _sotto(agenti, radice)
    accesi = []
    for etichetta, suffisso, quando_parte, frase_en, frase_it in SERVIZI:
        (agenti / f"{etichetta}.plist{suffisso}").write_bytes(
            plistlib.dumps({"Label": etichetta, **quando_parte})
        )
        if not suffisso:
            accesi.append(etichetta)
    app._FAMIGLIE_NOSTRE = ("local.esempio.",)
    app.AUTOMATISMI = {s[0]: (s[3] if lingua == "en" else s[4]) for s in SERVIZI}
    gira = "local.esempio.misura"
    lista = "PID\tStatus\tLabel\n" + "".join(
        f"{'321' if e == gira and stato == 'bene' else '-'}\t{'1' if stato == 'non-va' and e != gira else '0'}\t{e}\n"
        for e in accesi
    )

    def run_finto(cmd, *a, **k):
        if list(cmd) == ["launchctl", "list"]:
            return SimpleNamespace(stdout=lista, stderr="", returncode=0)
        raise OSError(f"stopped: the bench does not launch {cmd!r}")

    app.subprocess = SimpleNamespace(
        run=run_finto,
        SubprocessError=subprocess.SubprocessError,
        TimeoutExpired=subprocess.TimeoutExpired,
    )
    app._carica_cache = lambda: ({}, "")
    app._salva_cache = lambda *_a: None
    app._righe_registro = lambda _c: _righe_lavori(stato)

    cartella = Path(mod.CARTELLA)
    for m in _misure(stato):
        (cartella / f"{mod._chiave_file(m['responsabile'])}.json").write_text(
            json.dumps(m, ensure_ascii=False), encoding="utf-8"
        )

    def niente_misura(*_a, **_k):
        raise SystemExit("stopped: the bench does not measure and does not write the permissions")

    mod.misura = niente_misura
    mod.scrivi = niente_misura
    mod.responsabile = lambda: (0, "Banco", None)
    mod.APP_DI_OWNER = ("App A", "App B")
    app._permessi_modulo = lambda: mod

    regole = Path(app.REGOLE_MAC_DIR)
    (regole / "stato.json").write_text(
        json.dumps(_regole(stato), ensure_ascii=False), encoding="utf-8"
    )
    (regole / "registro.jsonl").write_text(_registro_regole(stato), encoding="utf-8")

    d = app.cmd_strumenti()
    (radice / f"uscita-{stato}-{lingua}.json").write_text(
        json.dumps({"vietati": vietati, "dato": d}, ensure_ascii=False), encoding="utf-8"
    )
    return 0


def controlla(testo: str, vietati: list[str]) -> list[str]:
    fuori = ["la casa"] if str(Path.home()) in testo else []
    basso = testo.lower()
    return fuori + [
        v for v in vietati if v and re.search(rf"(?<![\w.]){re.escape(v.lower())}", basso)
    ]


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--figlio":
        return figlio(sys.argv[2], sys.argv[3], Path(sys.argv[4]))
    uscita = Path(sys.argv[1]) if len(sys.argv) > 1 else QUI
    fatti: dict[str, dict] = {}
    errori = []
    with tempfile.TemporaryDirectory(prefix="banco-strumenti-") as t:
        for stato in STATI:
            for lingua in LINGUE:
                r = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(Path(__file__).resolve()),
                        "--figlio",
                        lingua,
                        stato,
                        t,
                    ],
                    capture_output=True,
                    text=True,
                    timeout=600,
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                    check=False,
                )
                if r.returncode != 0:
                    print(r.stdout[-2000:], r.stderr[-3000:])
                    raise SystemExit(
                        f"the strumenti verb in {lingua} ({stato}) did not answer ({r.returncode})"
                    )
                risposta = json.loads(
                    (Path(t) / f"uscita-{stato}-{lingua}.json").read_text(encoding="utf-8")
                )
                nome = f"strumenti-{stato}.{lingua}.json"
                d = risposta["dato"]
                resto = controlla(json.dumps(d, ensure_ascii=False), risposta["vietati"])
                if not d.get("ok"):
                    resto.append("ok falso")
                print(nome, "rimasti:", resto or "nessuno")
                if resto:
                    errori.append(nome)
                fatti[nome] = d
    if errori:
        print("nothing written: names are left in", ", ".join(errori))
        return 1
    uscita.mkdir(parents=True, exist_ok=True)
    for nome, d in fatti.items():
        (uscita / nome).write_text(
            json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
        )
    print("scritti", len(fatti), "file in", uscita)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
