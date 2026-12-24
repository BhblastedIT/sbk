#!/usr/bin/env python3
"""Builds and switches on "SBK Promemoria", the helper that mirrors your tasks into Apple Reminders.

Usage:
    python3 -I tools/secondbrain/promemoria/costruisci.py build     # compile and sign ~/Library/Application Support/SBK Promemoria.noindex/SBK Promemoria.app
    python3 -I tools/secondbrain/promemoria/costruisci.py permesso  # open it once, so macOS asks you for Reminders access
    python3 -I tools/secondbrain/promemoria/costruisci.py agente    # write and load the com.sbk.promemoria LaunchAgent
    python3 -I tools/secondbrain/promemoria/costruisci.py stato     # is the agent loaded? last lines of its log
    python3 -I tools/secondbrain/promemoria/costruisci.py spegni    # unload the agent (the plist stays, renamed .spento)
    python3 -I tools/secondbrain/promemoria/costruisci.py riordina  # move an app left in ~/Applications to the place above and repoint the plists

build needs Xcode's command line tools and a "Developer ID Application" signing identity in your keychain. The
agent runs every two minutes at low priority and does something only when the engine and the list differ.
"""








from __future__ import annotations

import ctypes
import ctypes.util
import os
import plistlib
import subprocess
import sys
import tempfile
from pathlib import Path

QUI = Path(__file__).resolve().parent

sys.path.insert(0, str(QUI.parent))
import certificati  # noqa: E402
from sb_lingua import F  # noqa: E402

HOME = Path.home()



APP = (
    HOME
    / "Library"
    / "Application Support"
    / "SBK Promemoria.noindex"
    / "SBK Promemoria.app"
)

APP_DI_PRIMA = HOME / "Applications" / "SBK Promemoria.app"
LSREGISTER = "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
MDIMPORT = "/usr/bin/mdimport"
ESEGUIBILE = APP / "Contents" / "MacOS" / "sb-promemoria"
COLLEGAMENTO = HOME / ".local" / "bin" / "sb-promemoria"
ETICHETTA = "com.sbk.promemoria"
PLIST = HOME / "Library" / "LaunchAgents" / f"{ETICHETTA}.plist"


SUFFISSO_SPENTO = ".spento"
PLIST_SPENTO = PLIST.with_name(PLIST.name + SUFFISSO_SPENTO)
REGISTRO = (
    Path(os.environ.get("SBK_DATA_ROOT") or HOME / ".sbk-data").expanduser()
    / "logs"
    / "promemoria.log"
)
INTERVALLO = 120




ICONA = "SecondBrain"
ICONA_DOC = QUI.parent / "app" / f"{ICONA}.icon"

XCODE = "/Applications/Xcode.app/Contents/Developer"


def _identita() -> str:
    ""




    i = certificati.scegli("Developer ID Application")
    if not i:
        sys.exit(
            F(
                "nessuna identità «Developer ID Application» valida nel Portachiavi",
                "no valid “Developer ID Application” identity in the Keychain",
            )
        )
    print(
        F(
            f"firmo con il certificato {i.impronta[:12]}, che scade il {i.scadenza:%d/%m/%Y}",
            f"signing with the certificate {i.impronta[:12]}, which expires on {i.scadenza:%d/%m/%Y}",
        )
    )
    return i.impronta


def _info_con_icona(app: Path) -> dict:
    ""





    with open(QUI / "Info.plist", "rb") as fh:
        info = plistlib.load(fh)
    if not ICONA_DOC.exists():
        sys.exit(
            F(
                f"manca il documento dell'icona {ICONA_DOC}: senza, l'app uscirebbe senza icona",
                f"the icon document {ICONA_DOC} is missing: without it, the app would be built without an icon",
            )
        )
    risorse = app / "Contents" / "Resources"
    risorse.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="promemoria-icona-") as cartella:
        info.update(_compila_icona(risorse, Path(cartella) / "icona-partial.plist", info))
    return info


def _chiavi_edizione() -> dict:
    ""

    import sb_nome_app

    return {"SBRadice": str(QUI.parents[2]), "SBSigla": str(sb_nome_app.SIGLA)}


def _compila_icona(risorse: Path, parziale: Path, info: dict) -> dict:
    ""
    r = subprocess.run(
        [
            "xcrun",
            "actool",
            str(ICONA_DOC),
            "--compile",
            str(risorse),
            "--platform",
            "macosx",
            "--minimum-deployment-target",
            info["LSMinimumSystemVersion"],
            "--app-icon",
            ICONA,
            "--output-partial-info-plist",
            str(parziale),
            "--output-format",
            "human-readable-text",
            "--notices",
            "--warnings",
            "--errors",
        ],
        capture_output=True,
        text=True,
        timeout=300,
        env=dict(os.environ, DEVELOPER_DIR=XCODE),
    )
    if r.returncode != 0 or not parziale.exists():
        sys.exit(
            F(
                f"actool non ha compilato l'icona: {r.stdout[-2000:]} {r.stderr[-2000:]}",
                f"actool did not compile the icon: {r.stdout[-2000:]} {r.stderr[-2000:]}",
            )
        )
    with open(parziale, "rb") as fh:
        chiavi = plistlib.load(fh)
    if not chiavi.get("CFBundleIconFile") and not chiavi.get("CFBundleIconName"):
        sys.exit(
            F(
                f"actool non ha dato le chiavi dell'icona: {chiavi}",
                f"actool did not return the icon keys: {chiavi}",
            )
        )
    return chiavi



_RENAME_SWAP = 0x2


def _scambia(a: Path, b: Path) -> None:
    ""
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    if libc.renamex_np(os.fsencode(a), os.fsencode(b), ctypes.c_uint(_RENAME_SWAP)) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), f"{a} ⇄ {b}")


def precedente(app: Path) -> Path:
    ""

    return app.with_name(f".{app.stem} precedente")


def build(app: Path = APP, collega: bool = True) -> None:
    ""








    app.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=app.parent, prefix=".promemoria-in-costruzione-"
    ) as cartella:
        nuova = Path(cartella) / app.name
        _costruisci_in(nuova)
        if app.exists():
            _scambia(nuova, app)


            vecchia = precedente(app)
            if vecchia.exists():
                os.rename(vecchia, Path(cartella) / "piu-vecchia")
            os.rename(nuova, vecchia)
        else:
            os.rename(nuova, app)
    eseguibile = app / "Contents" / "MacOS" / ESEGUIBILE.name
    if collega:
        _collega(eseguibile)

    print(f"costruita e firmata: {app}")


def _costruisci_in(app: Path) -> None:
    ""
    eseguibile = app / "Contents" / "MacOS" / ESEGUIBILE.name
    eseguibile.parent.mkdir(parents=True, exist_ok=True)



    env = {k: v for k, v in os.environ.items() if k not in ("SDKROOT", "DEVELOPER_DIR")}
    sdk = subprocess.run(
        ["xcrun", "--sdk", "macosx", "--show-sdk-path"],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    ).stdout.strip()
    subprocess.run(
        [
            "xcrun",
            "swiftc",
            "-sdk",
            sdk,


            "-target",
            "arm64-apple-macos14.0",
            "-O",

            "-module-name",
            "SBPromemoria",
            str(QUI / "SBPromemoria.swift"),
            "-o",
            str(eseguibile),
            "-framework",
            "EventKit",
            "-Xlinker",
            "-sectcreate",
            "-Xlinker",
            "__TEXT",
            "-Xlinker",
            "__info_plist",
            "-Xlinker",
            str(QUI / "Info.plist"),
        ],
        check=True,
        env=env,
    )
    info = _info_con_icona(app)
    info.update(_chiavi_edizione())
    with open(app / "Contents" / "Info.plist", "wb") as fh:
        plistlib.dump(info, fh)
    subprocess.run(["codesign", "--force", "--sign", _identita(), str(app)], check=True)
    subprocess.run(["codesign", "--verify", "--strict", "--deep", str(app)], check=True)


def build_di_prova(cartella: str) -> None:
    ""

    dove = Path(cartella).expanduser().resolve()
    if dove.suffix != ".noindex":
        sys.exit(
            F(
                f"la cartella di prova deve finire in .noindex, così resta fuori dalla vista delle app: {dove}",
                f"the test folder must end in .noindex, so it stays hidden from the apps: {dove}",
            )
        )
    if dove == APP.parent.resolve() or "Applications" in dove.parts:
        sys.exit(
            F(
                f"non costruisco una prova al posto della Promemoria vera né in Applications: {dove}",
                f"I won't build a test copy in place of the real Promemoria app or in Applications: {dove}",
            )
        )
    build(dove / APP.name, collega=False)


def _collega(eseguibile: Path | None = None) -> None:
    ""
    eseguibile = eseguibile or ESEGUIBILE
    COLLEGAMENTO.parent.mkdir(parents=True, exist_ok=True)
    tmp = COLLEGAMENTO.with_name(COLLEGAMENTO.name + ".nuovo")
    if tmp.is_symlink() or tmp.exists():
        os.replace(tmp, COLLEGAMENTO.with_name(COLLEGAMENTO.name + ".vecchio"))
    os.symlink(eseguibile, tmp)
    os.replace(tmp, COLLEGAMENTO)


def _correggi_plist(plist: Path) -> bool:
    ""

    if not plist.exists():
        return False
    with open(plist, "rb") as fh:
        dati = plistlib.load(fh)
    prima, dopo = str(APP_DI_PRIMA), str(APP)
    argomenti = list(dati.get("ProgramArguments") or [])
    nuovi = [
        dopo + a[len(prima) :] if isinstance(a, str) and a.startswith(prima) else a
        for a in argomenti
    ]
    if nuovi == argomenti:
        return False
    dati["ProgramArguments"] = nuovi
    tmp = plist.with_name("." + plist.name + ".nuovo")
    with open(tmp, "wb") as fh:
        plistlib.dump(dati, fh)
    os.replace(tmp, plist)
    return True


def riordina() -> None:
    ""









    if not APP_DI_PRIMA.exists():
        print(
            F(
                f"niente da spostare, {APP_DI_PRIMA} non c'è",
                f"nothing to move, {APP_DI_PRIMA} isn't there",
            )
        )
    else:
        if APP.exists():
            sys.exit(
                F(
                    f"c'è già {APP}, non sposto sopra",
                    f"{APP} is already there, I won't overwrite it",
                )
            )
        APP.parent.mkdir(parents=True, exist_ok=True)
        os.rename(APP_DI_PRIMA, APP)
        subprocess.run([LSREGISTER, "-u", str(APP_DI_PRIMA)], capture_output=True)


        try:
            subprocess.run([MDIMPORT, str(APP)], capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass
        _collega()
        print(
            F(
                f"spostata in {APP}; il collegamento {COLLEGAMENTO} punta lì",
                f"moved to {APP}; the link {COLLEGAMENTO} points there",
            )
        )
    if not APP.exists():
        return
    if _correggi_plist(PLIST_SPENTO):
        print(
            F(
                f"il plist spento {PLIST_SPENTO.name} ora punta a {ESEGUIBILE}, e resta spento",
                f"the disabled plist {PLIST_SPENTO.name} now points to {ESEGUIBILE}, and stays disabled",
            )
        )
    if _correggi_plist(PLIST):
        print(
            F(
                f"il plist {PLIST.name} ora punta a {ESEGUIBILE}: launchd lo rilegge solo quando si ricarica, "
                "con `costruisci.py agente`",
                f"the plist {PLIST.name} now points to {ESEGUIBILE}: launchd reads it again only when it is "
                "reloaded, with `costruisci.py agente`",
            )
        )


def permesso() -> None:
    ""
    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["open", "-W", "-g", "-a", str(APP), "--args", "allinea"])
    print(
        F(
            f"giro col permesso finito (uscita di open {r.returncode}); registro {REGISTRO}",
            f"permission run finished (open exit code {r.returncode}); log {REGISTRO}",
        )
    )


def agente() -> None:
    if not ESEGUIBILE.exists():
        sys.exit(
            F(f"manca {ESEGUIBILE}: prima `build`", f"{ESEGUIBILE} is missing: run `build` first")
        )
    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    dati = {
        "Label": ETICHETTA,
        "ProgramArguments": [str(ESEGUIBILE), "allinea"],
        "StartInterval": INTERVALLO,
        "RunAtLoad": True,
        "ProcessType": "Background",
        "LowPriorityIO": True,
        "Nice": 10,
        "StandardOutPath": str(REGISTRO),
        "StandardErrorPath": str(REGISTRO),
        # The clone this helper belongs to: SBPromemoria.swift runs tools/secondbrain/sb_promemoria.py from there.
        "EnvironmentVariables": {"SB_RADICE": str(QUI.parents[2])},
    }
    with open(PLIST, "wb") as fh:
        plistlib.dump(dati, fh)
    dominio = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{dominio}/{ETICHETTA}"], capture_output=True)
    subprocess.run(["launchctl", "bootstrap", dominio, str(PLIST)], check=True)
    print(
        F(
            f"agente {ETICHETTA} caricato, ogni {INTERVALLO} s; registro {REGISTRO}",
            f"agent {ETICHETTA} loaded, every {INTERVALLO} s; log {REGISTRO}",
        )
    )


def stato() -> None:
    r = subprocess.run(
        ["launchctl", "print", f"gui/{os.getuid()}/{ETICHETTA}"], capture_output=True, text=True
    )
    vivo = r.returncode == 0
    righe = [
        x.strip()
        for x in r.stdout.splitlines()
        if x.strip().startswith(("state =", "runs =", "last exit code"))
    ]
    print(f"agent {ETICHETTA}: {'loaded' if vivo else 'not loaded'} {' · '.join(righe)}")
    if REGISTRO.exists():
        righe_reg = REGISTRO.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        print("".join(righe_reg[-8:]), end="")


def spegni() -> None:
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{ETICHETTA}"], capture_output=True)
    if PLIST.exists():
        os.replace(PLIST, PLIST.with_name(PLIST.name + SUFFISSO_SPENTO))
    print(
        F(
            f"agente {ETICHETTA} spento (plist rinominato in {SUFFISSO_SPENTO})",
            f"agent {ETICHETTA} turned off (plist renamed to {SUFFISSO_SPENTO})",
        )
    )


if __name__ == "__main__":
    comandi = {
        "build": build,
        "permesso": permesso,
        "agente": agente,
        "stato": stato,
        "spegni": spegni,
        "riordina": riordina,
    }
    verbo = sys.argv[1] if len(sys.argv) > 1 else ""
    if verbo in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    if verbo == "build" and len(sys.argv) == 4 and sys.argv[2] == "--in":
        build_di_prova(sys.argv[3])
        sys.exit(0)
    if verbo not in comandi:
        print(__doc__)
        sys.exit(2)
    comandi[verbo]()
