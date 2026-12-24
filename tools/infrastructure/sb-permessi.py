#!/usr/bin/env python3
""




































from __future__ import annotations

import ctypes
import datetime
import json
import os
import plistlib
import re
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
CARTELLA = os.environ.get("SB_PERMESSI_DIR") or os.path.join(
    HOME, ".sbk-data", "system", "permessi"
)




_MOTORE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)


if os.path.dirname(_MOTORE) not in sys.path:
    sys.path.append(os.path.dirname(_MOTORE))
from sb_lingua import F


def _sigla_dell_edizione():
    ""

    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "sb_nome_app", os.path.join(_MOTORE, "sb_nome_app.py")
        )
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return str(modulo.SIGLA)

    except Exception:  # noqa: BLE001
        return "SB"



_SIGLA = _sigla_dell_edizione()


_ID = _SIGLA.lower()


AUTOMAZIONE = (
    (
        "com.google.Chrome",
        "Google Chrome",
        F(
            "Leggere le pagine di DocuSign, Tactiq e Plaud e ricollegare gli abbonamenti nel tuo Chrome.",
            "Read the DocuSign, Tactiq and Plaud pages in your Chrome.",
        ),
    ),
    (
        "com.apple.finder",
        "Finder",
        F("Aprire cartelle e file dagli script.", "Open folders and files from scripts."),
    ),



    (
        "local.sbk.secondbrain",
        _SIGLA,
        F(f"Chiudere {_SIGLA} quando la aggiorniamo.", f"Close {_SIGLA} when we update it."),
    ),
)

ESITI_AE = {0: "dato", -1743: "negato", -1744: "mai chiesto", -600: "non misurabile"}


PORTACHIAVI = (
    "sbk-slack",
    "sbk-gmail",
    "sbk-gcal",
    "sbk-gdrive",
    "sbk-attio",
    "sbk-clickup",
    "sbk-personio",
    "sbk-vercel",
    "sbk-cloudflare-global",
    "sbk-1password",
    "Claude Code-credentials",
    "Chrome Safe Storage",
    "Plaud Safe Storage",
)


def _ora():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _padre_e_percorso(pid):
    ""
    r = subprocess.run(
        ["/bin/ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True, timeout=5
    )
    riga = r.stdout.strip()
    if not riga:
        return 0, ""
    padre, _, percorso = riga.partition(" ")
    try:
        return int(padre), percorso.strip()
    except ValueError:
        return 0, ""







APP_DI_OWNER = (_SIGLA,)

_AGENTI = _SIGLA






ID_APP = {_SIGLA: _ID}



BUNDLE_APP = {_ID: "local.sbk.secondbrain"}









SERVE_A = {
    _ID: {
        "avvisi": "si",
        "microfono": "si",
        "ae:local.sbk.secondbrain": "si",
        "ae:com.google.Chrome": "no",
        "ae:com.apple.systemevents": "no",
        "ae:com.apple.finder": "no",
        "accessibilita": "no",
        "schermo": "no",
        "input": "no",
        "eventi": "no",
        "disco": "scelta",
        "portachiavi": "si",
        "portachiavi-servizi": "si",
    },
    "chrome": {"chrome-js": "si", "chrome-js:": "scelta"},
}
SERVE_A_ALTRO = {_ID: "si", "chrome": "si"}


def serve_a(app_id, voce_id):
    ""
    tabella = SERVE_A.get(app_id, {})
    if voce_id in tabella:
        return tabella[voce_id]
    if voce_id.startswith("chrome-js:") and "chrome-js:" in tabella:
        return tabella["chrome-js:"]
    return SERVE_A_ALTRO.get(app_id, "si")



STATI_MANCA = ("manca", "negato", "mai chiesto")


def mancano_per_app(m, app_id):
    ""
    return [v for v in mancano(m) if serve_a(app_id, v.get("id") or "") == "si"]







PANNELLO_FORMA = "x-apple.systempreferences:com.apple.preference.security?"
PANNELLO_SECONDA = "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?"
PANNELLO_RIPIEGO = PANNELLO_FORMA + "Privacy"
PANNELLO_NOTIFICHE = "x-apple.systempreferences:com.apple.Notifications-Settings.extension"


def _pannello_privacy(ancora, chiave, piu):
    return {
        "url": PANNELLO_FORMA + ancora,
        "url_seconda": PANNELLO_SECONDA + ancora,
        "url_ripiego": PANNELLO_RIPIEGO,
        "chiave": chiave,
        "piu": piu,
        "certezza": "da-provare",
    }


PANNELLI = {
    "accessibilita": _pannello_privacy("Privacy_Accessibility", "accessibilita", True),

    "eventi": _pannello_privacy("Privacy_Accessibility", "eventi", True),
    "schermo": _pannello_privacy("Privacy_ScreenCapture", "schermo", True),
    "input": _pannello_privacy("Privacy_ListenEvent", "input", True),
    "automazione": _pannello_privacy("Privacy_Automation", "automazione", False),
    "microfono": _pannello_privacy("Privacy_Microphone", "microfono", False),

    "disco": _pannello_privacy("Privacy_AllFiles", "disco", False),
    "avvisi": {
        "url": PANNELLO_NOTIFICHE + "?id=" + BUNDLE_APP[_ID],
        "url_seconda": None,
        "url_ripiego": PANNELLO_NOTIFICHE,
        "chiave": "avvisi",
        "piu": False,
        "certezza": "da-provare",
    },
}


def pannello(voce_id):
    ""
    if voce_id.startswith("ae:"):
        return dict(PANNELLI["automazione"])
    p = PANNELLI.get(voce_id)
    return dict(p) if p else None



DA_RIAPRIRE = ("schermo", "input")

RICHIESTA = "richiesta.json"

ETA_SE_SERVE = 300


def _identita_app(percorso_app):
    ""
    try:
        with open(os.path.join(percorso_app, "Contents", "Info.plist"), "rb") as fh:
            return plistlib.load(fh).get("CFBundleIdentifier", "") or ""
    except (OSError, plistlib.InvalidFileException, ValueError):
        return ""


def _app_antenata():
    ""



    pid = os.getpid()
    for _ in range(40):
        padre, percorso = _padre_e_percorso(pid)
        if (
            pid != os.getpid()
            and ".app/Contents/" in percorso
            and "/Xcode.app/Contents/Developer/" not in percorso
        ):
            app = percorso.split(".app/", 1)[0]
            return pid, os.path.basename(app), app + ".app"
        if padre <= 1:
            return None
        pid = padre
    return None


def _responsabile_e_come():
    ""












    antenata = _app_antenata()
    if antenata and antenata[1] != _AGENTI:
        return antenata + ("antenato",)
    pid, nome, percorso = _responsabile_di_sistema()
    return pid, nome, percorso, "sistema"


def responsabile():
    ""
    return _responsabile_e_come()[:3]


def _responsabile_di_sistema():
    try:
        libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        fn = libc.responsibility_get_pid_responsible_for_pid
        fn.argtypes = [ctypes.c_int]
        fn.restype = ctypes.c_int
        pid = fn(os.getpid())
    except (OSError, AttributeError):
        return None, "sconosciuto", ""
    r = subprocess.run(["/bin/ps", "-o", "comm=", "-p", str(pid)], capture_output=True, text=True)
    percorso = r.stdout.strip()
    if ".app/" in percorso:

        interna = percorso.rsplit(".app/", 1)[0]
        nome = os.path.basename(interna)
    else:
        nome = os.path.basename(percorso) or "sconosciuto"
    return pid, nome, percorso


def _chiave_file(nome):
    return "".join(c if c.isalnum() else "-" for c in nome.lower()).strip("-") or "sconosciuto"





def _pid_app_aperta(bid):
    ""


    try:
        r = subprocess.run(
            ["/usr/bin/lsappinfo", "find", f"bundleid={bid}"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        asn = r.stdout.split()[0].rstrip(":") if r.returncode == 0 and r.stdout.strip() else ""
        if not asn.startswith("ASN:"):
            return None
        q = subprocess.run(
            ["/usr/bin/lsappinfo", "info", "-only", "pid", asn],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"pid\s*=\s*(\d+)", q.stdout)
    return int(m.group(1)) if m else None


def automazione():
    try:
        cs = ctypes.CDLL("/System/Library/Frameworks/CoreServices.framework/CoreServices")
    except OSError:
        return [
            {"id": f"ae:{b}", "nome": n, "stato": "non misurabile", "serve": s}
            for b, n, s in AUTOMAZIONE
        ]

    class AEDesc(ctypes.Structure):
        _fields_ = [("descriptorType", ctypes.c_uint32), ("dataHandle", ctypes.c_void_p)]

    def fourcc(s):
        return int.from_bytes(s.encode("ascii"), "big")

    cs.AECreateDesc.argtypes = [
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_long,
        ctypes.POINTER(AEDesc),
    ]
    cs.AECreateDesc.restype = ctypes.c_int16
    cs.AEDisposeDesc.argtypes = [ctypes.POINTER(AEDesc)]
    cs.AEDeterminePermissionToAutomateTarget.argtypes = [
        ctypes.POINTER(AEDesc),
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_ubyte,
    ]
    cs.AEDeterminePermissionToAutomateTarget.restype = ctypes.c_int32
    out = []
    for bid, nome, serve in AUTOMAZIONE:
        desc = AEDesc()
        pid = _pid_app_aperta(bid)
        if pid:



            numero = ctypes.c_int32(pid)
            errore = cs.AECreateDesc(fourcc("kpid"), ctypes.byref(numero), 4, ctypes.byref(desc))
        else:
            raw = bid.encode("utf-8")
            buf = ctypes.create_string_buffer(raw, len(raw))
            errore = cs.AECreateDesc(
                fourcc("bund"), ctypes.cast(buf, ctypes.c_void_p), len(raw), ctypes.byref(desc)
            )
        if errore:
            esito = "non misurabile"
        else:

            st = cs.AEDeterminePermissionToAutomateTarget(
                ctypes.byref(desc), fourcc("****"), fourcc("****"), 0
            )
            cs.AEDisposeDesc(ctypes.byref(desc))
            esito = ESITI_AE.get(st, f"esito {st}")
        out.append({"id": f"ae:{bid}", "nome": nome, "stato": esito, "serve": serve})
    return out


def preventivi():
    ""
    voci = (
        (
            "ApplicationServices",
            "AXIsProcessTrusted",
            "accessibilita",
            F("Accessibilità", "Accessibility"),
            F(
                "Fare clic e premere tasti nelle app (ricollegamento abbonamenti, Computer Use).",
                "Click and press keys in apps (Computer Use).",
            ),
        ),
        (
            "CoreGraphics",
            "CGPreflightScreenCaptureAccess",
            "schermo",
            F("Registrazione schermo", "Screen recording"),
            F(
                "Fotografare lo schermo per le prove a video e le istantanee.",
                "Take pictures of the screen for the on-screen checks and the snapshots.",
            ),
        ),
        (
            "CoreGraphics",
            "CGPreflightListenEventAccess",
            "input",
            F("Monitoraggio input", "Input monitoring"),
            F(
                "Sentire tastiera e mouse (scorciatoie, osascript con System Events).",
                "Listen to keyboard and mouse (shortcuts, osascript with System Events).",
            ),
        ),
        (
            "CoreGraphics",
            "CGPreflightPostEventAccess",
            "eventi",
            F("Invio eventi", "Posting events"),
            F(
                "Mandare tasti e clic finti alle altre app.",
                "Send simulated keys and clicks to other apps.",
            ),
        ),
    )
    out = []
    for lib, fn, vid, nome, serve in voci:
        try:
            f = getattr(ctypes.CDLL(f"/System/Library/Frameworks/{lib}.framework/{lib}"), fn)
            f.restype = ctypes.c_bool
            f.argtypes = []
            stato = "dato" if f() else "manca"
        except (OSError, AttributeError):
            stato = "non misurabile"
        out.append({"id": vid, "nome": nome, "stato": stato, "serve": serve})
    return out


def disco_completo():
    ""

    prova = os.path.join(HOME, "Library", "Mail")
    try:
        os.listdir(prova)
        stato = "dato"
    except PermissionError:
        stato = "non dato"
    except FileNotFoundError:
        stato = "non misurabile"
    return {
        "id": "disco",
        "nome": F("Accesso completo al disco", "Full disk access"),
        "stato": stato,
        "serve": F(
            "Leggere Mail, Messaggi, Safari e le cartelle protette. Oggi nessuno script lo usa: è una tua scelta.",
            "Read Mail, Messages, Safari and the protected folders. No script uses it today: it is your choice.",
        ),
        "scelta": True,
    }


def chrome_javascript():
    ""
    base = os.path.join(HOME, "Library", "Application Support", "Google", "Chrome")
    try:
        with open(os.path.join(base, "Local State")) as fh:
            cache = (json.load(fh).get("profile") or {}).get("info_cache") or {}
    except (OSError, ValueError):
        return []
    out = []
    for d in sorted(cache):
        p = os.path.join(base, d, "Preferences")
        try:
            with open(p) as fh:
                prefs = json.load(fh)
        except (OSError, ValueError):
            continue

        acceso = bool(
            (prefs.get("browser") or {}).get("allow_javascript_apple_events")
            or ((prefs.get("account_values") or {}).get("browser") or {}).get(
                "allow_javascript_apple_events"
            )
        )
        nome = (cache.get(d) or {}).get("name") or d

        if sum(1 for x in cache.values() if (x or {}).get("name") == nome) > 1:
            nome = f"{nome}, {d}"
        out.append(
            {
                "id": f"chrome-js:{d}",
                "nome": F(f"Chrome, profilo «{nome}»", f"Chrome, profile “{nome}”"),
                "stato": "dato" if acceso else "manca",
                "serve": F(
                    "Leggere le schede di DocuSign, Tactiq e Plaud aperte in questo profilo.",
                    "Read the DocuSign, Tactiq and Plaud tabs open in this profile.",
                ),
                "profilo": d,
                "scelta": True,
            }
        )
    if out:

        accesi = [v["nome"] for v in out if v["stato"] == "dato"]
        out.insert(
            0,
            {
                "id": "chrome-js",
                "nome": F("Chrome, almeno un profilo", "Chrome, at least one profile"),
                "stato": "dato" if accesi else "manca",
                "serve": F(
                    "Senza, gli scarichi di DocuSign, Tactiq e Plaud non leggono le pagine e il ricollegamento degli abbonamenti si ferma.",
                    "Without it, the DocuSign, Tactiq and Plaud downloads cannot read the pages.",
                ),
            },
        )
    return out


def portachiavi():
    r = subprocess.run(
        ["/usr/bin/security", "show-keychain-info", "login.keychain-db"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    voci = [
        {
            "id": "portachiavi",
            "nome": F("Portachiavi sbloccato", "Keychain unlocked"),
            "stato": "dato" if r.returncode == 0 else "manca",
            "serve": F(
                "Leggere le chiavi dei servizi senza chiederti la password.",
                "Read the service keys without asking you for the password.",
            ),
        }
    ]
    mancanti = []
    for s in PORTACHIAVI:

        q = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-s", s],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if q.returncode != 0:
            mancanti.append(s)
    voci.append(
        {
            "id": "portachiavi-servizi",
            "nome": F("Chiavi dei servizi nel Portachiavi", "Service keys in the Keychain"),
            "stato": "dato" if not mancanti else "manca",
            "serve": F(
                f"{len(PORTACHIAVI) - len(mancanti)} su {len(PORTACHIAVI)} ci sono.",
                f"{len(PORTACHIAVI) - len(mancanti)} of {len(PORTACHIAVI)} are there.",
            )
            + (
                F(f" Mancano {', '.join(mancanti)}.", f" Missing: {', '.join(mancanti)}.")
                if mancanti
                else ""
            ),
        }
    )
    return voci



GRUPPI = ("automazione", "sistema", "chrome", "disco", "portachiavi")
TITOLI_GRUPPI = {
    "automazione": F("Controllare le altre app", "Control other apps"),
    "sistema": F("Schermo, tastiera e clic", "Screen, keyboard and clicks"),
    "chrome": F("JavaScript da eventi Apple in Chrome", "JavaScript from Apple Events in Chrome"),
    "disco": F("File", "Files"),
    "portachiavi": F("Portachiavi", "Keychain"),
}


def gruppo_di(voce_id):
    ""
    if voce_id.startswith("ae:"):
        return "automazione"
    if voce_id in ("accessibilita", "schermo", "input", "eventi"):
        return "sistema"
    if voce_id == "chrome-js" or voce_id.startswith("chrome-js:"):
        return "chrome"
    if voce_id == "disco":
        return "disco"
    if voce_id in ("portachiavi", "portachiavi-servizi"):
        return "portachiavi"
    return None


def misura(solo=None):
    ""


    pid, nome, percorso, come = _responsabile_e_come()
    voglio = None if not solo else {gruppo_di(v) for v in solo} - {None}

    def serve(g):
        return voglio is None or g in voglio

    auto = automazione() if serve("automazione") else []
    if nome != _AGENTI:



        for v in auto:
            if v["stato"] == "mai chiesto":
                v["stato"] = "non misurabile da qui"
    gruppi = [
        {"id": "automazione", "titolo": TITOLI_GRUPPI["automazione"], "voci": auto},
        {
            "id": "sistema",
            "titolo": TITOLI_GRUPPI["sistema"],
            "voci": preventivi() if serve("sistema") else [],
        },
        {
            "id": "chrome",
            "titolo": TITOLI_GRUPPI["chrome"],
            "voci": chrome_javascript() if serve("chrome") else [],
        },
        {
            "id": "disco",
            "titolo": TITOLI_GRUPPI["disco"],
            "voci": [disco_completo()] if serve("disco") else [],
        },
        {
            "id": "portachiavi",
            "titolo": TITOLI_GRUPPI["portachiavi"],
            "voci": portachiavi() if serve("portachiavi") else [],
        },
    ]
    ora = _ora()
    if solo:
        chiesti = set(solo)
        for g in gruppi:
            g["voci"] = [
                v
                for v in g["voci"]
                if v.get("id") in chiesti
                or ("chrome-js" in chiesti and str(v.get("id", "")).startswith("chrome-js:"))
            ]
        gruppi = [g for g in gruppi if g["id"] in voglio]

    for g in gruppi:
        for v in g["voci"]:
            v["quando"] = ora
    m = {
        "responsabile": nome,
        "percorso": percorso,
        "pid": pid,
        "come": come,
        "quando": ora,
        "gruppi": gruppi,
    }
    if solo:
        m["solo"] = sorted(set(solo))
    return m


def _secondi(quando):
    try:
        return datetime.datetime.fromisoformat(quando or "").timestamp()
    except (TypeError, ValueError):
        return None


def _avvio_app(app_id):
    ""
    bid = BUNDLE_APP.get(app_id or "")
    pid = _pid_app_aperta(bid) if bid else None
    if not pid:
        return None
    try:
        r = subprocess.run(
            ["/bin/ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=5
        )
        return datetime.datetime.strptime(r.stdout.strip(), "%a %b %d %H:%M:%S %Y").timestamp()
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def _gruppi_sani(m):
    ""
    gruppi = (m or {}).get("gruppi") if isinstance(m, dict) else None
    if not isinstance(gruppi, list):
        return []
    out = []
    for g in gruppi:
        if not isinstance(g, dict):
            continue
        voci = g.get("voci")
        out.append(
            dict(g, voci=[v for v in voci if isinstance(v, dict)] if isinstance(voci, list) else [])
        )
    return out


def unisci(nuova, vecchia, avvio=None):
    ""








    vecchie = {}


    gruppi_vecchi = _gruppi_sani(vecchia)
    for g in gruppi_vecchi:
        for v in g["voci"]:
            vecchie[v.get("id")] = (v, vecchia.get("quando"))
    tempo_avvio = []

    def avvio_app():
        if not tempo_avvio:
            tempo_avvio.append(avvio() if avvio else None)
        return tempo_avvio[0]

    nuove = [v for g in nuova.get("gruppi") or [] for v in g.get("voci") or []]
    for v in nuove:
        vid = v.get("id")
        old, quando_file = vecchie.get(vid, (None, None))
        if old is not None:
            v["prima"] = {"stato": old.get("stato"), "quando": old.get("quando") or quando_file}
        if v.get("stato") in STATI_MANCA:
            v["ultima_manca"] = v["quando"]
        elif old is not None and old.get("ultima_manca"):
            v["ultima_manca"] = old["ultima_manca"]
        elif old is not None and old.get("stato") in STATI_MANCA:
            v["ultima_manca"] = old.get("quando") or quando_file
        if v.get("stato") == "dato" and old is not None:
            if old.get("stato") in STATI_MANCA:
                v["dato_il"] = v["quando"]
            elif old.get("dato_il") and old.get("stato") == "dato":
                v["dato_il"] = old["dato_il"]
        riaprire = False
        if vid in DA_RIAPRIRE and v.get("stato") == "dato" and v.get("ultima_manca"):
            partita = avvio_app()
            mancava = _secondi(v["ultima_manca"])
            riaprire = partita is not None and mancava is not None and partita <= mancava
        v["da_riaprire"] = riaprire
    if not nuova.get("solo") or not vecchia:
        return nuova

    out = {k: v for k, v in vecchia.items() if k != "gruppi"}
    for k in ("responsabile", "percorso", "pid", "come"):
        out[k] = nuova.get(k)
    out["quando"] = vecchia.get("quando") or nuova["quando"]
    out["ultima"] = nuova["quando"]
    per_id = {v["id"]: v for v in nuove}
    gruppi = {g.get("id"): dict(g) for g in gruppi_vecchi}
    for g in nuova.get("gruppi") or []:
        gid = g["id"]
        if gid not in gruppi:
            gruppi[gid] = {
                "id": gid,
                "titolo": g.get("titolo") or TITOLI_GRUPPI.get(gid, gid),
                "voci": [],
            }
        voci = [per_id.pop(v.get("id"), v) for v in gruppi[gid].get("voci") or []]
        voci += [v for v in g.get("voci") or [] if v["id"] in per_id]
        gruppi[gid]["voci"] = voci
    ordine = {gid: i for i, gid in enumerate(GRUPPI)}
    out["gruppi"] = sorted(gruppi.values(), key=lambda g: ordine.get(g.get("id"), len(GRUPPI)))
    return out


def percorso_misura(responsabile_nome):
    return os.path.join(CARTELLA, _chiave_file(responsabile_nome) + ".json")


def _leggi_file(p):
    try:
        with open(p, encoding="utf-8") as fh:
            m = json.load(fh)
        return m if isinstance(m, dict) else None
    except (OSError, ValueError):
        return None


def scrivi(m):
    ""
    os.makedirs(CARTELLA, exist_ok=True)
    p = percorso_misura(m["responsabile"])
    app_id = ID_APP.get(m["responsabile"])
    m = unisci(m, _leggi_file(p), lambda: _avvio_app(app_id))
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(m, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, p)
    return p





def _richieste():
    ""


    r = _leggi_file(os.path.join(CARTELLA, RICHIESTA)) or {}
    per_app = r.get("richieste")
    if isinstance(per_app, dict):
        return {k: v for k, v in per_app.items() if isinstance(v, dict)}
    if isinstance(r.get("app"), str):
        return {r["app"]: r}
    return {}


def _scrivi_richieste(per_app):
    os.makedirs(CARTELLA, exist_ok=True)
    p = os.path.join(CARTELLA, RICHIESTA)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"richieste": per_app}, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def scrivi_richiesta(app_id, voci, quando, da=_ID):
    ""

    per_app = _richieste()
    per_app[app_id] = {"app": app_id, "voci": list(voci), "quando": quando, "da": da}
    _scrivi_richieste(per_app)


def richiesta_aperta(app_id):
    ""
    r = _richieste().get(app_id)
    if not r or r.get("chiusa"):
        return None
    return r


def chiudi_richiesta(app_id, quando):
    ""

    per_app = _richieste()
    r = per_app.get(app_id)
    if not r or r.get("chiusa"):
        return False
    r["chiusa"] = quando
    r["chiusa_da"] = app_id
    _scrivi_richieste(per_app)
    return True


def _lucchetto():
    ""
    import fcntl

    os.makedirs(CARTELLA, exist_ok=True)

    fh = open(os.path.join(CARTELLA, ".misura.lock"), "w")  # noqa: SIM115
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


def leggi():
    out = []
    try:
        nomi = sorted(os.listdir(CARTELLA))
    except OSError:
        return out
    for f in nomi:
        if not f.endswith(".json"):
            continue
        try:
            with open(os.path.join(CARTELLA, f), encoding="utf-8") as fh:
                out.append(json.load(fh))
        except (OSError, ValueError):
            continue
    return out


def mancano(m):
    ""
    return [
        v
        for g in m.get("gruppi") or []
        for v in g.get("voci") or []
        if v.get("stato") in ("manca", "negato", "mai chiesto") and not v.get("scelta")
    ]


def _valore(argv, opzione):
    ""
    if opzione in argv:
        i = argv.index(opzione)
        if i + 1 < len(argv):
            return argv[i + 1]
    return None


def _misura_guidata(argv):
    ""

    solo_testo = _valore(argv, "--solo")
    se_serve = "--se-serve" in argv
    if solo_testo is None and not se_serve:
        return None
    solo = [s.strip() for s in (solo_testo or "").split(",") if s.strip()] or None
    if solo and any(gruppo_di(s) is None for s in solo):
        sconosciute = [s for s in solo if gruppo_di(s) is None]
        print(
            F(
                f"voci che lo strumento non misura: {', '.join(sconosciute)}",
                f"items the tool does not measure: {', '.join(sconosciute)}",
            )
        )
        return 2
    _p, nome, _x, _c = _responsabile_e_come()
    if nome not in APP_DI_OWNER:
        from titolare import T

        print(
            F(
                f"permessi di {nome}: non è un'app {T.it.di}, la misura non si scrive",
                f"permissions of {nome}: not one of {T.en.di} apps, the measurement is not written",
            )
        )
        return 0
    app_id = ID_APP[nome]
    p = percorso_misura(nome)
    lucchetto = None
    if se_serve:
        lucchetto = _lucchetto()
        if lucchetto is None:
            print(F("una misura è già in corso", "a measurement is already running"))
            return 0
        richiesta = richiesta_aperta(app_id)
        try:
            eta_max = int(_valore(argv, "--eta") or ETA_SE_SERVE)
        except ValueError:
            eta_max = ETA_SE_SERVE
        try:
            eta = time.time() - os.stat(p).st_mtime
        except OSError:
            eta = None
        if richiesta is not None:
            voci = [v for v in richiesta.get("voci") or [] if gruppo_di(str(v))]
            solo = voci or None
        elif eta is not None and eta < eta_max:
            print(
                F(
                    f"la misura di {nome} ha {int(eta)} secondi: non serve rifarla",
                    f"the measurement of {nome} is {int(eta)} seconds old: no need to redo it",
                )
            )
            return 0
    if solo and _leggi_file(p) is None:

        solo = None
    m = misura(solo)
    p = scrivi(m)
    chiudi_richiesta(app_id, m["quando"])
    if lucchetto is not None:
        lucchetto.close()
    if "--json" in argv:
        print(json.dumps(_leggi_file(p), ensure_ascii=False, indent=1))
        return 0
    quali = ", ".join(m.get("solo") or []) or F("tutte le voci", "all items")
    print(
        F(
            f"permessi di {nome}, {quali}, scritti in {p}",
            f"permissions of {nome}, {quali}, written to {p}",
        )
    )
    return 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "misura"
    if cmd == "misura":
        guidata = _misura_guidata(argv)
        if guidata is not None:
            return guidata
        m = misura()
        if m["responsabile"] not in APP_DI_OWNER:

            if "--json" in argv:
                print(json.dumps(m, ensure_ascii=False, indent=1))
                return 0

            avviso = F(
                f"permessi di {m['responsabile']}: non è un'app di questa edizione, la misura non si scrive",
                f"permissions of {m['responsabile']}: not an app of this edition, the measurement is not written",
            )
            print(avviso)
            return 0
        p = scrivi(m)

        chiudi_richiesta(ID_APP.get(m["responsabile"]), m["quando"])
        if "--json" in argv:
            print(json.dumps(m, ensure_ascii=False, indent=1))
            return 0
        print(
            F(
                f"permessi di {m['responsabile']} (pid {m['pid']}), scritti in {p}",
                f"permissions of {m['responsabile']} (pid {m['pid']}), written to {p}",
            )
        )
        for g in m["gruppi"]:
            for v in g["voci"]:
                print(f"  {v['stato']:<15} {v['nome']}")
        man = mancano(m)
        print(
            F(f"mancano {len(man)}", f"missing {len(man)}")
            + (": " + ", ".join(v["nome"] for v in man) if man else "")
        )
        return 0
    if cmd == "leggi":
        print(json.dumps(leggi(), ensure_ascii=False, indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
