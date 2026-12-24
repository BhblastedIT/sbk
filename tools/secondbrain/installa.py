#!/usr/bin/env python3
""




































from __future__ import annotations

import argparse
import fcntl
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

QUI = Path(__file__).resolve().parent
ROOT = QUI.parents[1]
PACCHETTO = QUI / "app"
sys.path.insert(0, str(QUI))
import certificati  # noqa: E402
import sb_nome_app  # noqa: E402
import sb_personal  # noqa: E402
import sb_versioni  # noqa: E402
from sb_impronta import ICONA, contenuto_app  # noqa: E402
from sb_lingua import F, L  # noqa: E402


sys.path.append(str(QUI.parent))
import dati_propri  # noqa: E402




__doc__ = L(
    __doc__
    or "Compila l'app per macOS (Swift), la firma, ne fa il pacchetto e la installa in /Applications.",
    f"""Build the {sb_nome_app.SIGLA} macOS app (Swift), sign it, package it and install it in /Applications.

It can also update it in place or roll back to an archived version.

Checks, in order:
1. `swift build -c release`, and it refuses to go on if a source is newer than the binary (the proof that the binary
   contains the new code);
2. bundle in `app/.build/`: icon compiled by `actool` from the Icon Composer document, English as the app's base
   language with Italian among its languages, the commit it comes from;
3. stable signature with the Apple Development identity of the team, so the Mac permissions (folders, notifications)
   are not lost at every build as with the ad-hoc signature. If the identity is missing, or the signature does not
   succeed within 90 s, it falls back to the ad-hoc signature and says so;
4. if the app is open it does NOT close it: it stops and says so. `--chiudi` closes it like Cmd-Q, only when asked;
5. it replaces the installed app with a swap in one go: the new one is prepared outside the index, verified, swapped
   with the old one, and the old one goes to the `.noindex` archive.

The in-place update (`--aggiorna`): the app runs have their own keeper and do not depend on the window, so the app
closes, is replaced, reopens and picks them up again from the register. Background processes are counted before and
after; if a clean close is not enough within 60 s, only the app process is closed, by number, never by name; it
reopens with `open`. The app's update button launches exactly this.

Usage:
    python tools/secondbrain/installa.py              # build and install
    python tools/secondbrain/installa.py --solo-build
    python tools/secondbrain/installa.py --chiudi     # close the open app, then install
    python tools/secondbrain/installa.py --apri       # and then open it
    python tools/secondbrain/installa.py --aggiorna   # close, replace, reopen, count again
    python tools/secondbrain/installa.py --riordina-archivio   # archive only: out of sight, retention
""",
)





PERSONAL_LINK = PACCHETTO / "Sources" / "SecondBrain" / "Personal"


def cartella_app_personale() -> Path:
    ""
    return sb_personal.cartella() / "app"


def collega_personale() -> None:
    ""



    cartella = cartella_app_personale()
    ci_sono = cartella.is_dir() and any(cartella.rglob("*.swift"))
    if PERSONAL_LINK.is_symlink():
        if ci_sono and PERSONAL_LINK.resolve() == cartella.resolve():
            return
        PERSONAL_LINK.unlink()
    elif PERSONAL_LINK.exists():
        sys.exit(
            F(
                f"⛔ {PERSONAL_LINK} è una cartella vera, non un collegamento. Sposta i suoi file in {cartella} e "
                "rifai l'installazione.",
                f"⛔ {PERSONAL_LINK} is a real folder, not a link. Move its files to {cartella} and run the install again.",
            )
        )
    if ci_sono:
        PERSONAL_LINK.symlink_to(cartella, target_is_directory=True)
        print(
            L(f"✅ le tue sezioni personali: {cartella}", f"✅ your personal sections: {cartella}")
        )


BUNDLE_ID = "local.sbk.secondbrain"





NOME = sb_nome_app.SIGLA



NOME_VECCHIO = "SecondBrain"
NOMI_APP = (NOME, NOME_VECCHIO)














LINGUE_PACCHETTO = ("en", "it")
LINGUA_DI_BASE = "en"


def nome_mostrato() -> str | None:
    ""

    try:
        import sb_parole

        app = sb_parole.APP
        return f"{app['sigla']} {app['nome_esteso']}".strip() or None

    except Exception:  # noqa: BLE001
        return None


def scrivi_nome_mostrato(bundle: Path, info: dict) -> str | None:
    ""


    nome = nome_mostrato()
    if not nome or nome == info.get("CFBundleDisplayName"):
        return None

    for lingua in LINGUE_PACCHETTO:
        _aggiungi_traduzione(bundle, lingua, {"CFBundleDisplayName": nome})
    info["LSHasLocalizedDisplayName"] = True
    return nome


def motivi_permessi(lingua: str) -> dict[str, str]:
    ""


    if lingua == "en":
        return {

            "NSDownloadsFolderUsageDescription": f"{NOME} runs the pipeline, which reads the exports you download, "
            "for example WhatsApp chats.",
            "NSDocumentsFolderUsageDescription": f"{NOME} runs the pipeline, which reads documents from the "
            "sources you add.",
            "NSDesktopFolderUsageDescription": f"{NOME} runs the pipeline, which can read the files you leave on "
            "the desktop.",





            "NSMicrophoneUsageDescription": f"{NOME} records your voice answers on Inspiration items and the tasks "
            "you dictate. The audio is transcribed on this Mac and stays there.",
        }
    return {
        "NSDownloadsFolderUsageDescription": f"{NOME} lancia i run della pipeline, che leggono gli export che "
        "scarichi, per esempio le chat di WhatsApp.",
        "NSDocumentsFolderUsageDescription": f"{NOME} lancia i run della pipeline, che leggono i documenti "
        "delle fonti che porti tu.",
        "NSDesktopFolderUsageDescription": f"{NOME} lancia i run della pipeline, che possono leggere i file "
        "che appoggi sulla scrivania.",


        "NSMicrophoneUsageDescription": f"{NOME} registra le tue risposte a voce sugli spunti di Inspiration e le "
        "task che detti. L'audio si trascrive sul Mac e resta lì.",
    }


def _aggiungi_traduzione(bundle: Path, lingua: str, chiavi: dict[str, str]) -> None:
    ""
    file = bundle / "Contents" / "Resources" / f"{lingua}.lproj" / "InfoPlist.strings"
    file.parent.mkdir(parents=True, exist_ok=True)
    prima = plistlib.loads(file.read_bytes()) if file.exists() else {}
    file.write_bytes(plistlib.dumps({**prima, **chiavi}))


def scrivi_lingue(bundle: Path, info: dict) -> list[str]:
    ""

    for lingua in LINGUE_PACCHETTO:
        _aggiungi_traduzione(bundle, lingua, motivi_permessi(lingua))
    info["CFBundleDevelopmentRegion"] = LINGUA_DI_BASE
    info["CFBundleLocalizations"] = list(LINGUE_PACCHETTO)
    info.update(motivi_permessi(LINGUA_DI_BASE))
    return list(LINGUE_PACCHETTO)





PRODOTTO = "SecondBrain"


VERSIONE = "0.3"
DESTINAZIONE = Path("/Applications") / f"{NOME}.app"

DESTINAZIONE_VECCHIA = DESTINAZIONE.with_name(f"{NOME_VECCHIO}.app")




ARCHIVIO = sb_versioni.ARCHIVIO_VERSIONI
ARCHIVIO_VECCHIO = sb_versioni.ARCHIVIO_VECCHIO


IN_ARRIVO = sb_versioni.CARTELLA_APP / "in-arrivo.noindex"

PRECEDENTE_VECCHIA = DESTINAZIONE.with_name(f"{NOME_VECCHIO}-precedente.app")


RETENTION = 3
GIORNI_TENUTI = 3

LSREGISTER = "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"

MDIMPORT = "/usr/bin/mdimport"

RENAME_SWAP = 0x00000002



TEAM: str = dati_propri.carica("certificati", "TEAM_APPLE", "", facoltativa=True)
XCODE = "/Applications/Xcode.app/Contents/Developer"

CHIAVE_VERSIONE_FISSATA = "SBSaVersioneFissata"



SCHEMA_INDIRIZZO = sb_nome_app.SIGLA.lower()

SEGNO_AGGIORNAMENTO = Path.home() / "Library" / "Caches" / BUNDLE_ID / "aggiornamento-in-corso"



SEGNO_AVVISI = (
    Path(os.environ.get("SBK_DATA_ROOT", str(Path.home() / ".sbk-data")))
    / "system"
    / "avvisi"
    / "secondbrain-consegna"
)


def _togli_segno_avvisi() -> None:
    ""
    if not _pid_app():
        SEGNO_AVVISI.unlink(missing_ok=True)



PREFISSI_DEL_PANNELLO: tuple[str, ...] = ()



def _ambiente_pulito() -> dict[str, str]:
    ""


    return {k: v for k, v in os.environ.items() if not k.startswith(PREFISSI_DEL_PANNELLO)}


def _corri(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)






_CERTIFICATI_DA_TACERE: set[str] = set()

CASA_A_SCHERMO = "~"

CERTIFICATO_A_SCHERMO = "<certificato>"

_DOPO_LA_CASA = r"(?![\w.@+-])"




_TIPI_DI_CERTIFICATO = (
    "Apple Development",
    "Apple Distribution",
    "Developer ID Application",
    "Mac Developer",
)
_FORMA_DEL_CERTIFICATO = re.compile(
    "(?:" + "|".join(map(re.escape, _TIPI_DI_CERTIFICATO)) + r'): [^"\n()]+? \([A-Z0-9]{10}\)'
)

_CODICE_DEL_CERTIFICATO = re.compile(r"[A-Z0-9]{10}")


def _case() -> list[str]:
    ""

    case = set()
    try:
        case.add(str(Path.home()))
    except (RuntimeError, KeyError, OSError):
        pass
    try:
        import pwd

        case.add(pwd.getpwuid(os.getuid()).pw_dir)
    except (ImportError, KeyError, OSError):
        pass
    return sorted({c.rstrip("/") for c in case if c.rstrip("/")}, key=len, reverse=True)


def _testo_a_schermo(testo: str) -> str:
    ""





    testo = str(testo)
    for nome in sorted(_CERTIFICATI_DA_TACERE, key=len, reverse=True):
        if not nome.strip():
            continue
        testo = testo.replace(nome, CERTIFICATO_A_SCHERMO)
        persona, _, codice = nome.partition(": ")[2].rpartition(" (")
        persona, codice = persona.strip(), codice.rstrip(")").strip()
        if " " in persona or "@" in persona:
            testo = testo.replace(persona, CERTIFICATO_A_SCHERMO)
        if _CODICE_DEL_CERTIFICATO.fullmatch(codice):
            testo = testo.replace(codice, CERTIFICATO_A_SCHERMO)
    testo = _FORMA_DEL_CERTIFICATO.sub(CERTIFICATO_A_SCHERMO, testo)
    for casa in _case():
        testo = re.sub(
            r"(?:/System/Volumes/Data)?" + re.escape(casa) + _DOPO_LA_CASA, CASA_A_SCHERMO, testo
        )
    return testo


def _percorso_a_schermo(percorso: Path) -> str:
    ""

    try:
        return str(Path(percorso).relative_to(ROOT))
    except ValueError:
        return _testo_a_schermo(str(percorso))


def compila() -> Path:
    binario = PACCHETTO / ".build" / "release" / PRODOTTO
    sorgenti = [*PACCHETTO.glob("Sources/**/*.swift"), PACCHETTO / "Package.swift"]
    for tentativo in (1, 2):
        r = _corri(["swift", "build", "-c", "release"], cwd=PACCHETTO, timeout=1800)
        if r.returncode != 0:

            print(_testo_a_schermo(r.stdout)[-3000:], _testo_a_schermo(r.stderr)[-3000:])
            sys.exit(F("⛔ build fallita", "⛔ build failed"))
        piu_nuovo = max(sorgenti, key=lambda p: p.stat().st_mtime)
        if piu_nuovo.stat().st_mtime <= binario.stat().st_mtime:
            return binario



        if tentativo == 1:
            binario.unlink(missing_ok=True)
    sys.exit(
        F(
            f"⛔ {piu_nuovo.name} e' piu' recente del binario: la build non contiene il codice nuovo",
            f"⛔ {piu_nuovo.name} is newer than the binary: the build does not contain the new code",
        )
    )


def _commit_app() -> str:
    ""

    commit = _corri(
        ["git", "log", "-1", "--format=%h", "--", "tools/secondbrain/app"], cwd=ROOT, timeout=30
    ).stdout.strip()
    sporco = _corri(
        ["git", "--no-optional-locks", "status", "--porcelain", "--", "tools/secondbrain/app"],
        cwd=ROOT,
        timeout=30,
    ).stdout.strip()
    return commit + ("+" if sporco else "")


def _identita_stabile() -> tuple[str, str] | None:
    ""






    i = certificati.scegli("Apple Development", team=TEAM)
    return (i.impronta, i.nome) if i else None



AVVISA = ROOT / "tools" / "util" / "sb-avvisa.py"


GIORNI_AVVISO_FIRMA_RIPIEGO = 30

_SCADENZE_DETTE: set[str] = set()


def _giorni_avviso_firma() -> tuple[int, str]:
    ""
    try:
        if str(ROOT / "tools") not in sys.path:
            sys.path.insert(0, str(ROOT / "tools"))
        import impostazioni_pipeline

        return int(impostazioni_pipeline.leggi()["firma"]["giorni_avviso"]), ""
    except Exception as e:  # noqa: BLE001
        return (
            GIORNI_AVVISO_FIRMA_RIPIEGO,
            L(
                f" (regolazioni non lette, {type(e).__name__}: soglia di ripiego {GIORNI_AVVISO_FIRMA_RIPIEGO} giorni)",
                f" (settings not read, {type(e).__name__}: fallback threshold {GIORNI_AVVISO_FIRMA_RIPIEGO} days)",
            ),
        )


def _avvisa(
    titolo: str,
    testo: str,
    titolo_en: str = "",
    testo_en: str = "",
    chiave: str = "installatore-firma",
    non_prima_di_ore: float | None = None,
) -> None:
    ""





    if not AVVISA.exists():
        print(
            L(
                "   il comando degli avvisi non c'è ancora: lo dice solo questa uscita",
                "   the notice command is not there yet: only this output says it",
            )
        )
        return
    try:
        subprocess.run(
            [
                "/usr/bin/python3",
                "-I",
                str(AVVISA),
                "--titolo",
                titolo,
                "--testo",
                testo,
                "--da",
                "Installatore",
                "--sottotitolo",
                "Installatore",
                "--sottotitolo-en",
                "Installer",
                "--titolo-en",
                titolo_en,
                "--testo-en",
                testo_en,
                "--gruppo",
                "app",
                "--chiave",
                chiave,
                *(
                    ["--non-prima-di", str(non_prima_di_ore)]
                    if non_prima_di_ore is not None
                    else []
                ),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            env=_ambiente_pulito(),
        )
    except Exception:  # noqa: BLE001
        pass


def _controlla_scadenza_firma(app: Path) -> None:
    ""


    try:
        i = certificati.firma_dell_app(app)
        if not i or i.impronta in _SCADENZE_DETTE:
            return
        _SCADENZE_DETTE.add(i.impronta)
        soglia, nota = _giorni_avviso_firma()
        giorni = i.giorni()
        quando = i.scadenza.astimezone().strftime("%d/%m/%Y")
        if giorni > soglia:
            print(
                L(
                    f"🔏 il certificato che firma {NOME} scade il {quando}, fra {giorni} giorni{nota}",
                    f"🔏 the certificate that signs {NOME} expires on {quando}, in {giorni} days{nota}",
                )
            )
            return




        ultima_settimana, una_volta_ore = 7, 24 * 365 * 10
        stadio = (
            "scaduta" if giorni < 0 else ("settimana" if giorni <= ultima_settimana else "vicina")
        )
        if stadio == "settimana":
            titolo = F(
                "La firma dell'app scade entro una settimana",
                "The app signature expires within a week",
            )
            testo = F(
                f"Il certificato che la firma scade il {quando}. Dopo, l'app non si aggiorna più da sola "
                "finché nel Portachiavi non c'è quello nuovo.",
                f"The certificate that signs it expires on {quando}. After that, the app no longer updates "
                "by itself until the new one is in Keychain.",
            )
            titolo_en = "The app signature expires within a week"
            testo_en = (
                f"The certificate that signs it expires on {quando}. After that, the app no longer updates "
                "by itself until the new one is in Keychain."
            )
        elif stadio == "vicina":
            titolo = F("La firma dell'app sta per scadere", "The app signature is about to expire")
            testo = F(
                f"Il certificato che la firma scade il {quando}. Dopo, l'app non si aggiorna più da sola "
                "finché nel Portachiavi non c'è quello nuovo.",
                f"The certificate that signs it expires on {quando}. After that, the app no longer updates "
                "by itself until the new one is in Keychain.",
            )
            titolo_en = "The app signature is about to expire"
            testo_en = (
                f"The certificate that signs it expires on {quando}. After that, the app no longer updates "
                "by itself until the new one is in Keychain."
            )
        else:
            titolo = F("La firma dell'app è scaduta", "The app signature has expired")
            testo = F(
                f"Il certificato che la firma è scaduto il {quando}. L'app non si aggiorna più da sola "
                "finché nel Portachiavi non c'è quello nuovo.",
                f"The certificate that signs it expired on {quando}. The app no longer updates by itself "
                "until the new one is in Keychain.",
            )
            titolo_en = "The app signature has expired"
            testo_en = (
                f"The certificate that signs it expired on {quando}. The app no longer updates by itself "
                "until the new one is in Keychain."
            )
        print(f"⚠️ {titolo}. {testo}{nota}")
        _avvisa(
            titolo,
            testo,
            titolo_en,
            testo_en,
            chiave=f"installatore-firma-{stadio}",
            non_prima_di_ore=una_volta_ore,
        )
    except Exception as e:  # noqa: BLE001
        print(
            L(
                f"⚠️ la scadenza della firma non si legge: {type(e).__name__}",
                f"⚠️ the signature expiry cannot be read: {type(e).__name__}",
            )
        )




SOLO_FIRMA_STABILE = False


def firma(bundle: Path) -> str:
    ""
    identita = _identita_stabile()
    if identita:


        impronta = identita[0]


        if (identita[1] or "").strip():
            _CERTIFICATI_DA_TACERE.add(identita[1])
        try:
            r = _corri(
                ["codesign", "--force", "--sign", impronta, "--timestamp=none", str(bundle)],
                timeout=90,
            )
            if r.returncode == 0:

                return (
                    F(
                        f"firma stabile (team {TEAM})",
                        f"stable signature (team {TEAM})",
                    )
                    if TEAM
                    else F("firma stabile", "stable signature")
                )

            motivo = _testo_a_schermo(r.stderr).strip()[-300:]
        except subprocess.TimeoutExpired:
            motivo = F(
                "codesign non ha risposto in 90 s (forse aspetta il Portachiavi)",
                "codesign did not respond in 90 s (maybe waiting for the Keychain)",
            )
        if SOLO_FIRMA_STABILE:
            sys.exit(
                F(
                    f"⛔ firma stabile non riuscita, la versione di prima resta: {motivo}",
                    f"⛔ stable signature failed, the previous version stays: {motivo}",
                )
            )
        print(
            L(
                f"⚠️ firma stabile non riuscita, uso la firma ad hoc: {motivo}",
                f"⚠️ stable signature failed, using the ad-hoc signature: {motivo}",
            )
        )
    else:
        if SOLO_FIRMA_STABILE:
            sys.exit(
                F(
                    f"⛔ nessuna identita' Apple Development del team {TEAM}, la versione di prima resta",
                    f"⛔ no Apple Development identity for team {TEAM}, the previous version stays",
                )
                if TEAM
                else F(
                    "⛔ nessun team Apple Developer impostato, la versione di prima resta",
                    "⛔ no Apple Developer team set, the previous version stays",
                )
            )
        print(
            L(
                f"⚠️ nessuna identita' Apple Development del team {TEAM}: uso la firma ad hoc",
                f"⚠️ no Apple Development identity for team {TEAM}: using the ad-hoc signature",
            )
            if TEAM
            else L(
                "⚠️ nessun team Apple Developer impostato: uso la firma ad hoc",
                "⚠️ no Apple Developer team set: using the ad-hoc signature",
            )
        )
    r = _corri(["codesign", "--force", "--sign", "-", str(bundle)], timeout=90)
    if r.returncode != 0:
        sys.exit(
            F(
                f"⛔ firma fallita: {_testo_a_schermo(r.stderr)}",
                f"⛔ signature failed: {_testo_a_schermo(r.stderr)}",
            )
        )
    return sb_versioni.FIRMA_AD_HOC


def impacchetta(binario: Path, versione: str | None = None) -> tuple[Path, str]:
    bundle = PACCHETTO / ".build" / f"{NOME}.app"
    if bundle.exists():
        shutil.rmtree(bundle)


    vecchio = PACCHETTO / ".build" / f"{NOME_VECCHIO}.app"
    if vecchio.exists():
        shutil.rmtree(vecchio)
    (bundle / "Contents" / "MacOS").mkdir(parents=True)
    (bundle / "Contents" / "Resources").mkdir()
    shutil.copy2(binario, bundle / "Contents" / "MacOS" / NOME)
    info = {
        "CFBundleName": NOME,
        "CFBundleDisplayName": NOME,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleExecutable": NOME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": versione or sb_versioni.corrente(),
        "CFBundleVersion": time.strftime("%Y%m%d%H%M"),

        "LSMinimumSystemVersion": "26.0",




        "CFBundleDevelopmentRegion": LINGUA_DI_BASE,
        "CFBundleLocalizations": list(LINGUE_PACCHETTO),
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
        "LSApplicationCategoryType": "public.app-category.productivity",


        CHIAVE_VERSIONE_FISSATA: True,
        "SBCommitApp": _commit_app(),
        # The clone this app is built from: the app runs its engine when no folder was chosen yet.
        "SBRadice": str(ROOT),

        "SBContenutoApp": contenuto_app(PACCHETTO),


        **motivi_permessi(LINGUA_DI_BASE),



        "CFBundleURLTypes": [
            {
                "CFBundleURLName": f"{BUNDLE_ID}.sezione",
                "CFBundleURLSchemes": [SCHEMA_INDIRIZZO],
            }
        ],
    }

    icona_doc = PACCHETTO / f"{ICONA}.icon"
    if icona_doc.exists():

        parziale = PACCHETTO / ".build" / "icona-partial.plist"
        r = _corri(
            [
                "xcrun",
                "actool",
                str(icona_doc),
                "--compile",
                str(bundle / "Contents" / "Resources"),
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
            timeout=300,
            env=dict(os.environ, DEVELOPER_DIR=XCODE),
        )
        if r.returncode != 0 or not parziale.exists():

            sys.exit(
                F(
                    f"⛔ actool non ha compilato l'icona: {_testo_a_schermo(r.stdout)[-2000:]} "
                    f"{_testo_a_schermo(r.stderr)[-2000:]}",
                    f"⛔ actool did not compile the icon: {_testo_a_schermo(r.stdout)[-2000:]} "
                    f"{_testo_a_schermo(r.stderr)[-2000:]}",
                )
            )
        info.update(plistlib.loads(parziale.read_bytes()))

    scrivi_lingue(bundle, info)

    scrivi_nome_mostrato(bundle, info)
    with (bundle / "Contents" / "Info.plist").open("wb") as f:
        plistlib.dump(info, f)
    come = firma(bundle)
    r = _corri(["codesign", "--verify", "--strict", str(bundle)])
    if r.returncode != 0:
        sys.exit(
            F(
                f"⛔ la firma non si verifica: {_testo_a_schermo(r.stderr)}",
                f"⛔ the signature does not verify: {_testo_a_schermo(r.stderr)}",
            )
        )
    _controlla_scadenza_firma(bundle)
    return bundle, come


def _aperta() -> bool:


    return bool(_pid_app())


def _davanti() -> bool:
    ""

    try:
        asn = _corri(["lsappinfo", "front"], timeout=10).stdout.strip()
        if not asn:
            return False
        info = _corri(["lsappinfo", "info", "-only", "bundleid", asn], timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return f'"{BUNDLE_ID}"' in info


def chiudi(forza_chiusura: bool) -> bool:
    if not _aperta():
        return False
    if not forza_chiusura:
        sys.exit(
            F(
                f"⛔ {NOME} e' aperta e non la chiudo io. Chiudila tu (⌘Q) e rilancia, "
                "oppure rilancia con --chiudi.",
                f"⛔ {NOME} is open and I won't close it. Close it yourself (⌘Q) and run again, "
                "or run again with --chiudi.",
            )
        )
    _corri(["osascript", "-e", f'tell application id "{BUNDLE_ID}" to quit'])
    for _ in range(40):
        if not _aperta():
            return True
        time.sleep(0.5)
    sys.exit(
        F(
            f"⛔ {NOME} non si chiude (forse sta chiedendo cosa fare di un run vivo): rispondi e rilancia",
            f"⛔ {NOME} does not close (maybe it is asking what to do with a live run): answer and run again",
        )
    )


def _eseguibili_installati() -> dict[str, str]:
    ""




    out: dict[str, str] = {}
    for app in (DESTINAZIONE, DESTINAZIONE_VECCHIA):
        nomi = {app.stem, str(_info(app).get("CFBundleExecutable") or "")} - {""}
        for nome in nomi:
            out[str(app / "Contents" / "MacOS" / nome)] = nome
    return out


def _installata() -> Path:
    ""

    if not DESTINAZIONE.exists() and DESTINAZIONE_VECCHIA.exists():
        return DESTINAZIONE_VECCHIA
    return DESTINAZIONE


def _pid_app() -> list[int]:
    ""

    percorsi = _eseguibili_installati()
    pid = []
    for nome in sorted(set(percorsi.values())):
        r = _corri(["pgrep", "-x", nome])
        for riga in r.stdout.split():
            comm = _corri(["ps", "-o", "comm=", "-p", riga]).stdout.strip()
            if comm in percorsi and int(riga) not in pid:
                pid.append(int(riga))
    return pid


def _in_sottofondo() -> dict[int, str]:
    ""


    r = _corri([sys.executable, str(QUI / "sb-app.py"), "stato"], cwd=ROOT, timeout=120)
    try:
        stato = json.loads(r.stdout)
    except ValueError:
        return {}
    vivi: dict[int, str] = {}
    marcati = [
        r
        for r in [stato.get("run_app") or {}, *(stato.get("scarichi_soli") or [])]
        if r.get("run_id")
    ]
    marcati = [r for r in marcati if r.get("vivo", True)]
    if marcati:
        import importlib.util

        spec = importlib.util.spec_from_file_location("sb_run_aggiorna", QUI / "sb-run.py")
        custode = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(custode)
        tabella = custode._tabella()
        for run in marcati:
            marca = f"SBK_RUN_ID={run['run_id']}".encode()
            for pid in tabella:
                if custode.marcato(pid, marca):
                    vivi[pid] = L(
                        f"run dell'app {run.get('nome') or run['run_id']}",
                        f"app run {run.get('nome') or run['run_id']}",
                    )
    for pr in (stato.get("da_fuori") or {}).get("processi", []):
        vivi[int(pr["pid"])] = pr.get("script", "pipeline")
    return vivi


def _vivo(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _riapri(davanti: bool) -> None:
    ""



    _segna_registro()
    app = _installata()
    _corri(
        ["open", str(app)] if davanti else ["open", "-g", str(app)],
        env=_ambiente_pulito(),
    )
    for _ in range(40):
        if _pid_app():
            break
        time.sleep(0.5)







APP_ERA_APERTA = "aperta"

_GUARDIA_ATTIVA = False

GUARDIA_ATTESA_S = 3600


def _segno_dice_aperta() -> bool | None:
    ""
    try:
        return SEGNO_AGGIORNAMENTO.read_text().split()[-1:] == [APP_ERA_APERTA]
    except OSError:
        return None




SEGNO_VALIDO_S = 600


def _avvio_del_mac() -> float:
    ""
    try:
        r = subprocess.run(
            ["sysctl", "-n", "kern.boottime"], capture_output=True, text=True, timeout=10
        )
        m = re.search(r"sec = (\d+)", r.stdout)
        return float(m.group(1)) if m else 0.0
    except (OSError, subprocess.SubprocessError):
        return 0.0


def _segno_giovane() -> bool:
    ""

    try:
        quando = SEGNO_AGGIORNAMENTO.stat().st_mtime
    except OSError:
        return False
    return quando >= _avvio_del_mac() and time.time() - quando <= SEGNO_VALIDO_S


def _vivo_davvero(pid: int) -> bool:
    ""

    if not _vivo(pid):
        return False
    try:
        r = subprocess.run(
            ["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, timeout=10
        )
    except (OSError, subprocess.SubprocessError):
        return True
    return not r.stdout.strip().startswith("Z")


def _avvia_guardia() -> None:
    ""
    if not _GUARDIA_ATTIVA:
        return
    try:
        subprocess.Popen(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--guardia-riapertura",
                str(os.getpid()),
            ],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            env=_ambiente_pulito(),
        )
    except OSError as e:
        print(
            L(
                f"⚠️ non riesco a seguire l'aggiornamento da fuori ({e}). Se si ferma a metà, {NOME} resta chiusa "
                "finché non la riapri",
                f"⚠️ I cannot follow the update from outside ({e}). If it stops halfway, {NOME} stays closed "
                "until you reopen it",
            )
        )


def _guardia(pid: int, attesa: float = GUARDIA_ATTESA_S, passo: float = 1.0) -> int:
    ""



    fine = time.monotonic() + attesa
    while _vivo_davvero(pid) and time.monotonic() < fine:
        time.sleep(passo)
    if _vivo_davvero(pid) or _segno_dice_aperta() is None:
        return 0
    try:
        fd = os.open(LUCCHETTO_AGGIORNAMENTO, os.O_CREAT | os.O_RDWR, 0o644)
    except OSError:
        return 0
    try:


        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= fine:
                    return 0
                time.sleep(passo)


        if _segno_dice_aperta() and _segno_giovane() and not _pid_app():
            print(
                L(
                    f"↩️  l'aggiornamento si è fermato a metà e {NOME} era chiusa, la riapro",
                    f"↩️  the update stopped halfway and {NOME} was closed, I reopen it",
                )
            )
            _riapri(False)
        SEGNO_AGGIORNAMENTO.unlink(missing_ok=True)

        _segna_registro()
        _rileggi_in_sospeso()
        _pulisci_registro()
    finally:
        os.close(fd)
    return 0


def _dopo_un_giro_morto(argv: list[str]) -> bool:
    ""








    aperta_prima = _segno_dice_aperta()
    if aperta_prima is None:
        return False
    if not _segno_giovane():
        SEGNO_AGGIORNAMENTO.unlink(missing_ok=True)
        return False
    if not _chiede_aggiorna(argv) and not _valore_torna_a(argv):
        return False
    SEGNO_AGGIORNAMENTO.unlink(missing_ok=True)
    if aperta_prima and not _pid_app():
        print(
            L(
                f"ℹ️  l'aggiornamento di prima si è fermato a metà e ha lasciato {NOME} chiusa, la riapro alla fine",
                f"ℹ️  the previous update stopped halfway and left {NOME} closed, I reopen it at the end",
            )
        )
        return True
    return False


def aggiorna(bundle: Path, dopo_installa=None) -> int:
    ""
    prima = _in_sottofondo()
    print(
        L(
            f"in sottofondo prima: {len(prima)} ({', '.join(f'{p} {n}' for p, n in prima.items()) or 'niente'})",
            f"in the background before: {len(prima)} ({', '.join(f'{p} {n}' for p, n in prima.items()) or 'nothing'})",
        )
    )
    aperta = _pid_app()
    davanti = bool(aperta) and _davanti()
    SEGNO_AGGIORNAMENTO.parent.mkdir(parents=True, exist_ok=True)


    SEGNO_AGGIORNAMENTO.write_text(
        time.strftime("%Y-%m-%dT%H:%M:%S") + (f" {APP_ERA_APERTA}" if aperta else "")
    )
    if aperta:
        _avvia_guardia()
    try:
        if aperta:
            try:
                _corri(
                    ["osascript", "-e", f'tell application id "{BUNDLE_ID}" to quit'], timeout=30
                )
            except subprocess.TimeoutExpired:


                print(
                    L(
                        "⚠️ l'app non ha risposto alla richiesta di chiusura entro 30 s, aspetto ancora",
                        "⚠️ the app did not answer the close request within 30 s, I keep waiting",
                    )
                )
            for _ in range(120):
                if not _pid_app():
                    break
                time.sleep(0.5)
            for pid in _pid_app():

                print(
                    L(
                        f"⚠️ l'app non si e' chiusa in 60 s, chiudo il processo {pid}",
                        f"⚠️ the app did not close in 60 s, I close process {pid}",
                    )
                )
                os.kill(pid, 15)
                time.sleep(5)
                if _vivo(pid):
                    os.kill(pid, 9)
        installa(bundle)
        print(L(f"✅ installata in {DESTINAZIONE}", f"✅ installed in {DESTINAZIONE}"))
        if dopo_installa:
            dopo_installa()
    finally:
        SEGNO_AGGIORNAMENTO.unlink(missing_ok=True)

        if aperta and not _pid_app():
            _riapri(davanti)

        _rileggi_in_sospeso()
    persi = {p: n for p, n in prima.items() if not _vivo(p)}

    if aperta:
        print(
            L(
                f"✅ riaperta{'' if davanti else ' dietro'}: {'si' if _pid_app() else 'NO'}",
                f"✅ reopened{'' if davanti else ' behind'}: {'yes' if _pid_app() else 'NO'}",
            )
        )
    else:
        print(L("✅ non era aperta, resta chiusa", "✅ it was not open, it stays closed"))
    print(
        L(
            f"in sottofondo dopo: {len(prima) - len(persi)} su {len(prima)}",
            f"in the background after: {len(prima) - len(persi)} of {len(prima)}",
        )
        + (
            L(
                f", non piu' vivi: {', '.join(f'{p} {n}' for p, n in persi.items())}",
                f", no longer alive: {', '.join(f'{p} {n}' for p, n in persi.items())}",
            )
            if persi
            else ""
        )
    )
    return 0 if (not aperta or _pid_app()) else 1


def _togli_dal_registro(app: Path) -> None:
    ""

    try:
        _corri([LSREGISTER, "-u", str(app)], timeout=60)
    except (OSError, subprocess.SubprocessError):
        pass








REGISTRO_PAUSA_S = 3.0
_REGISTRO_DA_RIVEDERE = False


def _segna_registro() -> None:
    ""
    global _REGISTRO_DA_RIVEDERE
    _REGISTRO_DA_RIVEDERE = True


def _copie_registrate(bundle_id: str = BUNDLE_ID) -> list[Path]:
    ""

    try:
        import ctypes
        import ctypes.util

        cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
        cs = ctypes.CDLL("/System/Library/Frameworks/CoreServices.framework/CoreServices")
        vp = ctypes.c_void_p
        cf.CFStringCreateWithCString.restype = vp
        cf.CFStringCreateWithCString.argtypes = [vp, ctypes.c_char_p, ctypes.c_uint32]
        cf.CFArrayGetCount.restype = ctypes.c_long
        cf.CFArrayGetCount.argtypes = [vp]
        cf.CFArrayGetValueAtIndex.restype = vp
        cf.CFArrayGetValueAtIndex.argtypes = [vp, ctypes.c_long]
        cf.CFURLCopyFileSystemPath.restype = vp
        cf.CFURLCopyFileSystemPath.argtypes = [vp, ctypes.c_int]
        cf.CFStringGetCString.restype = ctypes.c_bool
        cf.CFStringGetCString.argtypes = [vp, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
        cf.CFRelease.argtypes = [vp]
        cs.LSCopyApplicationURLsForBundleIdentifier.restype = vp
        cs.LSCopyApplicationURLsForBundleIdentifier.argtypes = [vp, vp]
        nome = cf.CFStringCreateWithCString(None, bundle_id.encode(), 0x08000100)
        arr = cs.LSCopyApplicationURLsForBundleIdentifier(nome, None)
        cf.CFRelease(nome)
        if not arr:
            return []
        out = []
        for i in range(cf.CFArrayGetCount(arr)):
            p = cf.CFURLCopyFileSystemPath(cf.CFArrayGetValueAtIndex(arr, i), 0)
            buf = ctypes.create_string_buffer(4096)
            cf.CFStringGetCString(p, buf, 4096, 0x08000100)
            cf.CFRelease(p)
            out.append(Path(buf.value.decode()))
        cf.CFRelease(arr)
        return out
    except Exception:  # noqa: BLE001
        return []


def _pulisci_registro(pausa: float | None = None) -> list[Path]:
    ""

    global _REGISTRO_DA_RIVEDERE
    if not _REGISTRO_DA_RIVEDERE:
        return []
    _REGISTRO_DA_RIVEDERE = False
    time.sleep(REGISTRO_PAUSA_S if pausa is None else pausa)
    area = str(sb_versioni.CARTELLA_APP) + "/"
    tolte = []
    for copia in _copie_registrate():
        if copia in (DESTINAZIONE, DESTINAZIONE_VECCHIA) or not str(copia).startswith(area):
            continue
        _togli_dal_registro(copia)
        tolte.append(copia)
    if tolte:
        quante = (
            L("una copia d'archivio", "one archive copy")
            if len(tolte) == 1
            else L(f"{len(tolte)} copie d'archivio", f"{len(tolte)} archive copies")
        )
        print(
            L(
                f"🧹 tolte dal registro delle app {quante}, che macOS aveva registrato di nuovo",
                f"🧹 removed from the app register {quante}, which macOS had registered again",
            )
        )
    return tolte




_DA_RILEGGERE: list[Path] = []


def _rileggi_spotlight(app: Path) -> None:
    ""



    if app not in _DA_RILEGGERE:
        _DA_RILEGGERE.append(app)


    try:
        _file_da_rileggere().parent.mkdir(parents=True, exist_ok=True)
        with open(_file_da_rileggere(), "a", encoding="utf-8") as fh:
            fh.write(f"{app}\n")
    except OSError:
        pass


def _file_da_rileggere() -> Path:
    ""
    return ARCHIVIO.parent / "da-rileggere.txt"


def _rileggi_in_sospeso() -> None:
    ""


    try:
        for riga in _file_da_rileggere().read_text(encoding="utf-8").splitlines():
            if riga.strip() and Path(riga.strip()) not in _DA_RILEGGERE:
                _DA_RILEGGERE.append(Path(riga.strip()))
    except OSError:
        pass
    while _DA_RILEGGERE:
        app = _DA_RILEGGERE.pop(0)
        if not app.exists():
            continue
        try:
            _corri([MDIMPORT, str(app)], timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        _file_da_rileggere().unlink(missing_ok=True)
    except OSError:
        pass


def _info(app: Path) -> dict:
    try:
        with open(app / "Contents" / "Info.plist", "rb") as fh:
            return plistlib.load(fh)
    except (OSError, ValueError):
        return {}


def _app_in(cartella: Path) -> list[Path]:
    ""

    return [cartella / f"{n}.app" for n in NOMI_APP if (cartella / f"{n}.app").exists()]


def _versione_vera(info: dict) -> str:
    ""

    e = sb_versioni.trova_per_impronta(str(info.get("SBContenutoApp") or ""))
    return str((e or {}).get("versione") or info.get("CFBundleShortVersionString") or "0")


def _quando_archiviata(cartella: Path) -> str:
    ""
    build = cartella.name.split("+", 1)[1] if "+" in cartella.name else ""
    if re.fullmatch(r"\d{12}", build):
        return build
    try:
        return time.strftime("%Y%m%d%H%M", time.localtime(cartella.stat().st_mtime))
    except OSError:
        return "000000000000"


def _da_tenere(cartelle: list[Path]) -> set[Path]:
    ""

    ordinate = sorted(cartelle, key=_quando_archiviata, reverse=True)
    tenere = set(ordinate[:RETENTION])
    giorni: list[str] = []
    for c in ordinate:
        giorno = _quando_archiviata(c)[:8]
        if giorno not in giorni:
            giorni.append(giorno)
            if len(giorni) <= GIORNI_TENUTI:
                tenere.add(c)
    return tenere


def _conserva() -> list[str]:
    ""

    try:
        cartelle = [p for p in ARCHIVIO.iterdir() if p.is_dir()]
    except OSError:
        return []
    tenere = _da_tenere(cartelle)
    tolte = []
    for c in cartelle:
        if c not in tenere:
            for app in _app_in(c):
                _togli_dal_registro(app)
            shutil.rmtree(c, ignore_errors=True)
            tolte.append(c.name)
    return tolte


def _migra_archivio_vecchio() -> list[str]:
    ""


    spostate = []
    try:
        vecchie = [p for p in ARCHIVIO_VECCHIO.iterdir() if p.is_dir()]
    except OSError:
        return spostate
    for c in vecchie:
        dest = ARCHIVIO / c.name
        if dest.exists():
            continue
        try:
            ARCHIVIO.mkdir(parents=True, exist_ok=True)
            os.rename(c, dest)
        except OSError:
            continue
        _segna_registro()
        for app in _app_in(dest):
            _togli_dal_registro(c / app.name)
            _togli_dal_registro(app)
            _rileggi_spotlight(app)
        spostate.append(c.name)
    try:
        ARCHIVIO_VECCHIO.rmdir()
    except OSError:
        pass
    return spostate


def _archivia(vecchia: Path) -> None:
    ""




    try:
        info = _info(vecchia)
        ver = _versione_vera(info)
        build = str(info.get("CFBundleVersion") or "")
        nome = f"{ver}+{build}" if build else ver
        dest = ARCHIVIO / nome / f"{NOME}.app"
        if dest.parent.exists():

            _togli_dal_registro(dest)
            shutil.rmtree(dest.parent)
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.rename(vecchia, dest)
        _segna_registro()
        _togli_dal_registro(dest)

        _rileggi_spotlight(dest)
        _conserva()
    except Exception:
        shutil.rmtree(vecchia, ignore_errors=True)


def _scambia(a: Path, b: Path) -> None:
    ""

    import ctypes

    libc = ctypes.CDLL("libc.dylib", use_errno=True)
    libc.renamex_np.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    libc.renamex_np.restype = ctypes.c_int
    if libc.renamex_np(os.fsencode(a), os.fsencode(b), RENAME_SWAP) != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err), str(b))


def _passaggio_al_nome_nuovo() -> bool:
    ""







    if not DESTINAZIONE_VECCHIA.exists():
        return False
    rinominata = False
    if DESTINAZIONE.exists():
        _archivia(DESTINAZIONE_VECCHIA)
    else:

        os.rename(DESTINAZIONE_VECCHIA, DESTINAZIONE)
        print(
            L(
                f"↪️  {DESTINAZIONE_VECCHIA.name} diventa {DESTINAZIONE.name}, la copia di prima va in archivio",
                f"↪️  {DESTINAZIONE_VECCHIA.name} becomes {DESTINAZIONE.name}, the previous copy goes to the archive",
            )
        )
        rinominata = True

    _togli_dal_registro(DESTINAZIONE_VECCHIA)
    return rinominata


def _torna_al_nome_di_prima(rinominata: bool) -> None:
    ""

    if rinominata and DESTINAZIONE.exists() and not DESTINAZIONE_VECCHIA.exists():
        try:
            os.rename(DESTINAZIONE, DESTINAZIONE_VECCHIA)
        except OSError:
            pass






MAI_INSTALLATA = "copia-nuova-inode"






FIRMA_ROVINATA = (
    "sealed resource",
    "not signed at all",
    "code or signature have been modified",
    "invalid info.plist",
    "no such file",
    "resource envelope is obsolete",
    "main executable failed strict validation",
)


def _firma_rovinata(errore: str) -> bool:
    e = errore.lower()
    return any(f in e for f in FIRMA_ROVINATA)


def _da_archiviare(app: Path) -> bool:
    ""
    r = _corri(["codesign", "--verify", "--strict", str(app)])
    if r.returncode == 0:
        return True
    if _firma_rovinata(r.stderr):
        return False
    print(
        L(
            f"ℹ️  la firma di una versione di prima non regge ({_testo_a_schermo(r.stderr).strip()[-160:]}), "
            "la archivio lo stesso",
            f"ℹ️  the signature of a previous version does not hold ({_testo_a_schermo(r.stderr).strip()[-160:]}), "
            "I archive it anyway",
        )
    )
    return True


def _inode(p: Path) -> int:
    try:
        return os.stat(p).st_ino
    except OSError:
        return 0


def _segna_mai_installata(nuova: Path) -> None:
    ""

    try:
        (IN_ARRIVO / MAI_INSTALLATA).write_text(str(_inode(nuova)))
    except OSError:
        pass


def _inode_mai_installata() -> int:
    try:
        return int((IN_ARRIVO / MAI_INSTALLATA).read_text().strip() or 0)
    except (OSError, ValueError):
        return 0


def installa(bundle: Path) -> None:
    ""



    _togli_segno_avvisi()
    _migra_archivio_vecchio()
    if PRECEDENTE_VECCHIA.exists():

        _archivia(PRECEDENTE_VECCHIA)
    if IN_ARRIVO.exists():




        mai_installata = _inode_mai_installata()
        for rimasta in _app_in(IN_ARRIVO):
            if mai_installata and _inode(rimasta) == mai_installata:


                print(
                    L(
                        "ℹ️  c'era una copia preparata e mai installata, la tolgo e non la archivio",
                        "ℹ️  there was a copy prepared and never installed, I remove it and do not archive it",
                    )
                )
                continue
            if _da_archiviare(rimasta):
                _archivia(rimasta)
        shutil.rmtree(IN_ARRIVO)
    IN_ARRIVO.mkdir(parents=True)
    nuova = IN_ARRIVO / f"{NOME}.app"
    try:
        shutil.copytree(bundle, nuova, symlinks=True)
        r = _corri(["codesign", "--verify", "--strict", str(nuova)])
        if r.returncode != 0:
            raise RuntimeError(r.stderr)
        _segna_mai_installata(nuova)
    except Exception as e:  # noqa: BLE001
        shutil.rmtree(IN_ARRIVO, ignore_errors=True)
        sys.exit(
            F(
                f"⛔ installazione fallita, resta la versione di prima: {_testo_a_schermo(e)}",
                f"⛔ installation failed, the previous version stays: {_testo_a_schermo(e)}",
            )
        )

    try:
        rinominata = _passaggio_al_nome_nuovo()
    except OSError as e:
        shutil.rmtree(IN_ARRIVO, ignore_errors=True)
        sys.exit(
            F(
                f"⛔ installazione fallita, resta la versione di prima: {DESTINAZIONE_VECCHIA.name} non diventa "
                f"{DESTINAZIONE.name} ({e})",
                f"⛔ installation failed, the previous version stays: {DESTINAZIONE_VECCHIA.name} does not become "
                f"{DESTINAZIONE.name} ({e})",
            )
        )
    if DESTINAZIONE.exists():
        try:
            _scambia(nuova, DESTINAZIONE)
        except OSError as e:
            shutil.rmtree(IN_ARRIVO, ignore_errors=True)
            _torna_al_nome_di_prima(rinominata)
            sys.exit(
                F(
                    f"⛔ installazione fallita, resta la versione di prima: lo scambio non è riuscito ({e})",
                    f"⛔ installation failed, the previous version stays: the swap did not succeed ({e})",
                )
            )
        r = _corri(["codesign", "--verify", "--strict", str(DESTINAZIONE)])
        if r.returncode != 0:

            try:
                _scambia(nuova, DESTINAZIONE)
            except OSError as e:


                sys.exit(
                    F(
                        f"⛔ installazione fallita e lo scambio all'indietro non è riuscito ({e}): la versione di prima "
                        f"è in {IN_ARRIVO}, la prossima installazione la mette in archivio",
                        f"⛔ installation failed and the swap back did not succeed ({e}): the previous version "
                        f"is in {IN_ARRIVO}, the next installation puts it in the archive",
                    )
                )
            shutil.rmtree(IN_ARRIVO, ignore_errors=True)
            _torna_al_nome_di_prima(rinominata)
            sys.exit(
                F(
                    f"⛔ installazione fallita, rimessa la versione di prima: {_testo_a_schermo(r.stderr)}",
                    f"⛔ installation failed, the previous version is back: {_testo_a_schermo(r.stderr)}",
                )
            )




        if _da_archiviare(nuova):
            _archivia(nuova)
        else:
            print(
                L(
                    "ℹ️  la versione di prima ha la firma rovinata, non la archivio",
                    "ℹ️  the previous version has a broken signature, I do not archive it",
                )
            )
    else:
        os.rename(nuova, DESTINAZIONE)
    shutil.rmtree(IN_ARRIVO, ignore_errors=True)

    os.utime(DESTINAZIONE)
    _ricorda_radice()

    _controlla_scadenza_firma(DESTINAZIONE)


def _ricorda_radice() -> None:
    """Record this clone as the app's repo folder (its "radice" setting), so the app runs the engine it was built with."""
    try:
        r = _corri(["defaults", "write", BUNDLE_ID, "radice", "-string", str(ROOT)], timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"⚠️ could not record the repo folder in the app settings ({e}): choose it in the app")
        return
    if r.returncode == 0:
        print(f"✅ app settings: repo folder {ROOT}")
    else:
        print(f"⚠️ could not record the repo folder in the app settings ({r.stderr.strip()}): choose it in the app")


def _copie_archiviate() -> list[tuple[str, Path]]:
    ""
    out = []
    for d in sb_versioni.cartelle_archiviate():
        for app in _app_in(d):
            out.append((_versione_vera(_info(app)), app))
    return out


def _bundle_archiviato(versione: str) -> Path | None:
    ""





    impronte = {
        e.get("contenuto")
        for e in sb_versioni.storia()
        if e.get("versione") == versione and e.get("contenuto")
    }
    per_impronta, per_nome = [], []
    copie = [(c, app) for c in sb_versioni.cartelle_archiviate() for app in _app_in(c)]
    for d, app in copie:
        info = _info(app)
        contenuto = str(info.get("SBContenutoApp") or "")
        if contenuto in impronte:
            per_impronta.append((_quando_archiviata(d), app))
        elif not sb_versioni.trova_per_impronta(contenuto) and (
            d.name.split("+", 1)[0] == versione or d.name == versione
        ):
            per_nome.append((_quando_archiviata(d), app))
    cand = per_impronta or per_nome
    return max(cand)[1] if cand else None


def torna_a(versione: str) -> int:
    ""





    _migra_archivio_vecchio()
    app = _bundle_archiviato(versione)
    if not app:
        from titolare import T

        disp = ", ".join(sorted({v for v, _ in _copie_archiviate()})) or F("nessuna", "none")
        sys.exit(
            F(
                f"⛔ versione {versione} non in archivio (disponibili: {disp}). Il ripiego e' ricompilare "
                f"dal commit di quell'entry in un worktree staccato, lo decide {T.it.nome}.",
                f"⛔ version {versione} is not in the archive (available: {disp}). The fallback is to rebuild "
                f"from that entry's commit in a detached worktree; {T.en.nome} decides.",
            )
        )
    print(L(f"↩️  torno a {versione}: {app}", f"↩️  going back to {versione}: {app}"))
    contenuto = str(_info(app).get("SBContenutoApp") or "")
    if _conosce_versione_fissata(app):


        return aggiorna(app, dopo_installa=lambda: _fissa_versione(versione, contenuto))


    print(
        L(
            f"ℹ️  la {versione} è di prima della versione fissata: l'aggiornamento da solo resta acceso, "
            f"e al primo momento libero {NOME} torna alla versione di adesso",
            f"ℹ️  {versione} predates the pinned version: automatic update stays on, "
            f"and at the first free moment {NOME} goes back to the current version",
        )
    )
    return aggiorna(app, dopo_installa=_sblocca_versione)


def _registra(rilascio: dict | None, firma: str) -> None:
    ""


    if not rilascio:
        return
    try:




        info = _info(DESTINAZIONE)
        commit_app = str(info.get("SBCommitApp") or "")
        sb_versioni.aggiungi_rilascio(
            versione=rilascio["prossima"],
            commit=commit_app.rstrip("+") or rilascio["commit"],
            contenuto=str(info.get("SBContenutoApp") or "") or contenuto_app(PACCHETTO),
            firma=firma,
            canale="swift",
            novita=rilascio["novita"],
            sporco=commit_app.endswith("+"),
            modifiche=sb_versioni.MODIFICHE,
        )
        print(
            L(
                f"✅ versione {rilascio['prossima']} registrata nella storia delle versioni",
                f"✅ version {rilascio['prossima']} recorded in the version history",
            )
        )
    except Exception as e:  # noqa: BLE001
        print(
            L(
                f"⚠️ versione non registrata nella storia delle versioni: {e}",
                f"⚠️ version not recorded in the version history: {e}",
            )
        )



ESITO_AGGIORNAMENTO = SEGNO_AGGIORNAMENTO.with_name("aggiornamento-esito.json")
LUCCHETTO_AGGIORNAMENTO = SEGNO_AGGIORNAMENTO.with_name("aggiornamento.lock")



VERSIONE_FISSATA = SEGNO_AGGIORNAMENTO.with_name("versione-fissata.json")


def _conosce_versione_fissata(app: Path) -> bool:
    ""
    return _info(app).get(CHIAVE_VERSIONE_FISSATA) is True


def _versione_fissata() -> str:
    try:
        return str(json.loads(VERSIONE_FISSATA.read_text()).get("versione") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def _fissa_versione(versione: str, contenuto: str) -> None:
    try:
        VERSIONE_FISSATA.parent.mkdir(parents=True, exist_ok=True)
        tmp = VERSIONE_FISSATA.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "versione": versione,
                    "contenuto": contenuto,
                    "quando": time.strftime("%Y-%m-%dT%H:%M:%S"),
                },
                ensure_ascii=False,
            )
        )
        os.replace(tmp, VERSIONE_FISSATA)
        print(
            L(
                f"📌 {NOME} resta sulla {versione} finché non premi «Aggiorna adesso» nell'app",
                f"📌 {NOME} stays on {versione} until you press “Update now” in the app",
            )
        )
    except OSError as e:
        print(
            L(
                f"⚠️ il segno della versione fissata non si scrive: {e}",
                f"⚠️ the pinned-version mark cannot be written: {e}",
            )
        )


def _sblocca_versione() -> None:
    VERSIONE_FISSATA.unlink(missing_ok=True)


#: the in-place update and the rollback by their English names (what the app passes), and by the older Italian names
OPZIONI_AGGIORNA = ("--update", "--aggiorna")
OPZIONI_TORNA_A = ("--roll-back-to", "--torna-a")


def _chiede_aggiorna(argv: list[str]) -> bool:
    """True when the command line asks for the in-place update, under either name."""
    return any(a in OPZIONI_AGGIORNA for a in argv)


def _valore_torna_a(argv: list[str]) -> str:
    ""
    for i, a in enumerate(argv):
        for nome in OPZIONI_TORNA_A:
            if a == nome and i + 1 < len(argv):
                return argv[i + 1]
            if a.startswith(nome + "="):
                return a.split("=", 1)[1]
    return ""


def _scrivi_esito(
    riuscito: bool, errore: str = "", contenuto: str | None = None, secondo_dopo: bool = False
) -> None:
    ""






    adesso = time.time()
    if secondo_dopo:
        adesso = float(int(adesso) + 1)
    try:
        ESITO_AGGIORNAMENTO.parent.mkdir(parents=True, exist_ok=True)
        tmp = ESITO_AGGIORNAMENTO.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "contenuto": contenuto_app(PACCHETTO) if contenuto is None else contenuto,
                    "riuscito": riuscito,
                    "errore": errore[-600:],
                    "quando": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(adesso)),
                },
                ensure_ascii=False,
            )
        )
        os.replace(tmp, ESITO_AGGIORNAMENTO)
    except OSError:
        pass


def _contenuto_copia(versione: str) -> str:
    app = _bundle_archiviato(versione)
    return str(_info(app).get("SBContenutoApp") or "") if app else ""


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "-h" in argv or "--help" in argv:
        return _main()
    da_solo = _chiede_aggiorna(argv)
    if da_solo:
        global SOLO_FIRMA_STABILE
        SOLO_FIRMA_STABILE = True



    LUCCHETTO_AGGIORNAMENTO.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(LUCCHETTO_AGGIORNAMENTO, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            if da_solo:
                print(
                    L(
                        "⏸️ un altro aggiornamento è già in corso",
                        "⏸️ another update is already running",
                    )
                )
                return 0
            print(
                L(
                    f"⏳ un altro installatore di {NOME} sta lavorando, aspetto che finisca",
                    f"⏳ another {NOME} installer is working, I wait for it to finish",
                )
            )
            fcntl.flock(fd, fcntl.LOCK_EX)
        riapri = _dopo_un_giro_morto(argv)
        try:
            return _col_lucchetto(argv, da_solo)
        finally:

            if riapri and not _pid_app():
                _riapri(False)
                print(
                    L(
                        f"✅ {NOME} riaperta dietro, l'aggiornamento di prima l'aveva lasciata chiusa",
                        f"✅ {NOME} reopened behind, the previous update had left it closed",
                    )
                    if _pid_app()
                    else L(f"⚠️ {NOME} non si è riaperta", f"⚠️ {NOME} did not reopen")
                )
    finally:
        os.close(fd)


def _col_lucchetto(argv: list[str], da_solo: bool) -> int:
    if da_solo and VERSIONE_FISSATA.exists():

        if _conosce_versione_fissata(_installata()):
            print(
                L(
                    f"📌 {NOME} resta sulla versione a cui sei tornato e non si aggiorna da sola. "
                    "Si aggiorna con «Aggiorna adesso» nell'app",
                    f"📌 {NOME} stays on the version you went back to and does not update by itself. "
                    "It updates with “Update now” in the app",
                )
            )
            return 0



        ver = _versione_fissata()
        frase = (
            F(
                f"Sei tornato alla {ver} e {NOME} resta su quella.",
                f"You went back to {ver} and {NOME} stays on it.",
            )
            if ver
            else F(
                f"Sei tornato a una versione di prima e {NOME} resta su quella.",
                f"You went back to a previous version and {NOME} stays on it.",
            )
        )
        frase += F(" Per aggiornarla chiedilo a una sessione.", " To update it, ask a session.")
        print(
            L(
                f"📌 {frase} (l'app installata non conosce la versione fissata: scritto l'esito per lei)",
                f"📌 {frase} (the installed app does not know the pinned version: outcome written for it)",
            )
        )
        _scrivi_esito(False, frase, secondo_dopo=True)
        return 0
    torna = _valore_torna_a(argv)
    if not (da_solo or torna):
        return _main()
    contenuto = _contenuto_copia(torna) if torna else None
    try:
        esito = _main()
    except SystemExit as e:
        if e.code not in (0, None):
            _scrivi_esito(False, str(e.code), contenuto)
        raise
    except Exception as e:  # noqa: BLE001
        _scrivi_esito(False, f"{type(e).__name__}: {e}", contenuto)
        raise
    _scrivi_esito(
        esito == 0, "" if esito == 0 else F(f"uscita {esito}", f"exit {esito}"), contenuto
    )
    return esito


def _main() -> int:


    from titolare import T

    ap = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    ap.add_argument(
        "--build-only",
        dest="solo_build",
        action="store_true",
        help="build and package the app, do not install it",
    )
    ap.add_argument(
        "--close",
        dest="chiudi",
        action="store_true",
        help=L(
            f"chiude {NOME} se e' aperta (solo se lo chiede {T.it.nome})",
            f"closes {NOME} if it is open (only when {T.en.nome} asks)",
        ),
    )
    ap.add_argument(
        "--open", dest="apri", action="store_true", help="opens the app after installing it"
    )
    ap.add_argument(
        "--update",
        dest="aggiorna",
        action="store_true",


        help=(
            L(f"come {sb_nome_app.TERMINALE}: ", f"like {sb_nome_app.TERMINALE}: ")
            if getattr(sb_nome_app, "TERMINALE", "")
            else ""
        )
        + L(
            "chiude l'app senza domande, la sostituisce, la riapre; i run in sottofondo continuano",
            "closes the app without questions, replaces it, reopens it; the background runs go on",
        ),
    )
    ap.add_argument(
        "--roll-back-to",
        dest="torna_a",
        metavar="VERSION",
        help=L(
            "rollback: reinstalla una versione archiviata, senza ricompilare",
            "rollback: reinstall an archived version, without rebuilding",
        ),
    )
    ap.add_argument(
        "--riordina-archivio",
        action="store_true",
        help=L(
            "sposta le copie dell'archivio di prima in quello fuori dalla vista delle app e applica la conservazione; "
            "non compila e non tocca l'app",
            "moves the copies of the old archive into the one out of the apps' sight and applies retention; "
            "it does not build and does not touch the app",
        ),
    )
    # Older Italian names, kept as hidden aliases.
    ap.add_argument("--solo-build", dest="solo_build", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--chiudi", dest="chiudi", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--apri", dest="apri", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--aggiorna", dest="aggiorna", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--torna-a", dest="torna_a", metavar="VERSION", help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.riordina_archivio:
        spostate = _migra_archivio_vecchio()
        tolte = _conserva()
        _rileggi_in_sospeso()
        print(L(f"✅ archivio in {ARCHIVIO}", f"✅ archive in {ARCHIVIO}"))
        print(
            L(
                f"   spostate dall'archivio di prima: {', '.join(spostate) or 'nessuna'}",
                f"   moved from the old archive: {', '.join(spostate) or 'none'}",
            )
        )
        print(
            L(
                f"   tolte per la conservazione: {', '.join(tolte) or 'nessuna'}",
                f"   removed for retention: {', '.join(tolte) or 'none'}",
            )
        )
        return 0

    if args.torna_a:
        return torna_a(args.torna_a)



    rilascio = None if args.solo_build else sb_versioni.proponi_bump()
    versione = rilascio["prossima"] if rilascio else None
    collega_personale()
    binario = compila()
    bundle, come = impacchetta(binario, versione)

    print(
        f"✅ bundle {_percorso_a_schermo(bundle)}"
        + (f" {versione}" if versione else "")
        + f", {come}"
    )
    if args.solo_build:
        return 0

    def dopo_installa() -> None:


        _registra(rilascio, come)
        _sblocca_versione()

    if args.aggiorna:
        return aggiorna(bundle, dopo_installa=dopo_installa)
    era_davanti = _aperta() and _davanti()
    era_aperta = chiudi(args.chiudi)
    try:
        installa(bundle)
        print(L(f"✅ installata in {DESTINAZIONE}", f"✅ installed in {DESTINAZIONE}"))
        dopo_installa()
    finally:


        if (args.apri or era_aperta) and not _pid_app():
            _riapri(args.apri or era_davanti)
            print(
                L("✅ aperta", "✅ open")
                if _pid_app()
                else L("⚠️ non si è riaperta", "⚠️ it did not reopen")
            )
        _rileggi_in_sospeso()
    return 0


PERMESSI_TOOL = Path(__file__).resolve().parents[2] / "tools" / "infrastructure" / "sb-permessi.py"


def _misura_permessi():
    ""





    try:
        subprocess.run(
            ["/usr/bin/python3", "-I", str(PERMESSI_TOOL), "misura"],
            capture_output=True,
            text=True,
            timeout=120,
            env=_ambiente_pulito(),
        )
    except Exception:  # noqa: BLE001
        pass
    try:
        _misura_app_da_rifare()
    except Exception:  # noqa: BLE001
        pass



PERMESSI_DIR = Path(
    os.environ.get("SB_PERMESSI_DIR")
    or Path(os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data") / "system" / "permessi"
)


def _misura_app_da_rifare() -> None:
    ""







    try:
        os.utime(PERMESSI_DIR / f"{NOME.lower()}.json", (0, 0))
    except OSError:
        pass


def _comando(argv: list[str]) -> int:
    ""




    if len(argv) == 2 and argv[0] == "--guardia-riapertura":
        return _guardia(int(argv[1]))
    try:
        try:
            esito = main(argv)
        finally:

            _rileggi_in_sospeso()
        _misura_permessi()
    finally:


        _pulisci_registro()
    return int(esito or 0)


if __name__ == "__main__":
    _GUARDIA_ATTIVA = True
    sys.exit(_comando(sys.argv[1:]))
