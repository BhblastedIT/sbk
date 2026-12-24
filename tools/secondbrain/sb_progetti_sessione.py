#!/usr/bin/env python3
""






























from __future__ import annotations

import datetime
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
ROOT = QUI.parents[1]
if str(QUI) not in sys.path:
    sys.path.insert(0, str(QUI))

from sb_lingua import L  # noqa: E402
from sb_nomi_edizione import COMANDO_TERMINALE, TER  # noqa: E402



from sb_nomi_edizione import SIGLA as SIGLA_APP  # noqa: E402



COMANDO_CLI = os.environ.get("SB_AGENT_CLI") or COMANDO_TERMINALE or "agent-cli"


CODICE_MANCA, CODICE_NON_APRE = "terminale_manca", "terminale_non_apre"


ATTESA_S = 45

RIGHE_PER_CARTA = 12
TETTO = 20_000

TITOLO_MAX = 60
INIZIO = "[instructions from the card, start]"
FINE = "[instructions from the card, end]"


CARTELLA_SESSIONI = ("work", "progetti-sessioni")

CARTELLA_GESTI = ("cache", "gesti-sessione")


def _frasi() -> dict:
    ""

    return {
        "aperta": L(
            f"Ho aperto la sessione «{{titolo}}» {TER.it.dentro}, è legata al progetto.",
            f"I opened the session “{{titolo}}” in {TER.en.nome}, it is linked to the project.",
        ),
        "aperta_non_legata": L(
            f"Ho aperto la sessione «{{titolo}}» {TER.it.dentro}. {TER.it.Nome} non ha detto quale pannello è, quindi non l'ho legata al "
            "progetto.",
            f"I opened the session “{{titolo}}” in {TER.en.nome}. {TER.en.Nome} did not say which panel it is, so I did not link it to the "
            "project.",
        ),
        "aperta_legame_rifiutato": L(
            f"Ho aperto la sessione «{{titolo}}» {TER.it.dentro}, ma il legame col progetto non è stato scritto. {{perche}}",
            f"I opened the session “{{titolo}}” in {TER.en.nome}, but the link to the project was not written. {{perche}}",
        ),
        "vuote": L(
            "Scrivi che cosa deve fare la sessione.",
            "Write what the session should do.",
        ),
        CODICE_MANCA: L(
            f"Non trovo {TER.it.nome} su questo Mac, la sessione non è partita.",
            f"I can't find {TER.en.nome} on this Mac, the session did not start.",
        ),
        CODICE_NON_APRE: L(
            f"{TER.it.Nome} non ha aperto la sessione. Guarda {TER.it.su} prima di riprovare.",
            f"{TER.en.Nome} did not open the session. Check {TER.en.nome} before trying again.",
        ),
        "non_confermato": L(
            f"{TER.it.Nome} non ha confermato. La sessione potrebbe essere già partita, guarda {TER.it.su} prima di riprovare.",
            f"{TER.en.Nome} did not confirm. The session may have started already, check {TER.en.nome} before trying again.",
        ),
        "cartella": L(
            "Non riesco a preparare la cartella del contesto, la sessione non è partita.",
            "I can't prepare the context folder, the session did not start.",
        ),
        "chiuso": L(
            "Il progetto è chiuso. Riaprilo prima di aprirci una sessione.",
            "The project is closed. Reopen it before opening a session on it.",
        ),
        "in_corso": L(
            f"Sto ancora aprendo questa sessione. Guarda {TER.it.su} prima di riprovare.",
            f"I am still opening this session. Check {TER.en.nome} before trying again.",
        ),
    }





def _testo_riga(r) -> str:
    if isinstance(r, str):
        return r.strip()
    if not isinstance(r, dict):
        return ""
    testo = str(r.get("testo") or "").strip()
    nota = str(r.get("nota") or "").strip()
    return " · ".join(x for x in (testo, nota) if x)


def _codice(sch: dict) -> str:
    t = sch.get("testata") if isinstance(sch.get("testata"), dict) else {}
    c = t.get("codice") or sch.get("codice") or ""
    return str(c).strip()


def _nome(sch: dict) -> str:
    t = sch.get("testata") if isinstance(sch.get("testata"), dict) else {}
    return str(t.get("nome") or sch.get("nome") or "").strip()


def titolo_di(sch: dict) -> str:
    ""
    nome = re.sub(r"\s+", " ", _nome(sch)) or str(sch.get("id") or "")
    codice = _codice(sch)
    t = f"{codice} · {nome}" if codice else nome
    return t if len(t) <= TITOLO_MAX else t[: TITOLO_MAX - 1].rstrip() + "…"


def comandi_per_aggiornare(rif: str) -> list[str]:
    ""

    motore = "uv run --no-sync python tools/secondbrain/sb_progetti.py"
    return [
        L(
            f'Per dire che questa sessione lavora sul progetto: `{motore} lavoro {rif} --perche "<perché>"`.',
            f'To say that this session works on the project: `{motore} lavoro {rif} --perche "<why>"`.',
        ),
        L(
            f"A ogni passo fatto: `{motore} passo {rif} ...` (le opzioni con `{motore} passo --help`).",
            f"At every step done: `{motore} passo {rif} ...` (options with `{motore} passo --help`).",
        ),
        L(
            f"La scheda intera, quando serve rileggerla: `{motore} scheda {rif}`.",
            f"The whole card, when you need to read it again: `{motore} scheda {rif}`.",
        ),
    ]


def testo_contesto(sch: dict) -> str:
    ""


    nome = _nome(sch)
    codice = _codice(sch)
    pid = str(sch.get("id") or "")
    rif = codice or pid
    t = sch.get("testata") if isinstance(sch.get("testata"), dict) else {}
    righe = [
        L(f"# Progetto «{nome}»", f"# Project “{nome}”") + (f" ({codice})" if codice else ""),
        "",
        L(
            f"Scritto dal motore dei progetti di {SIGLA_APP}. Id del progetto {pid}"
            + (f", letto alle {sch.get('letto_alle')}." if sch.get("letto_alle") else "."),
            f"Written by the {SIGLA_APP} project engine. Project id {pid}"
            + (f", read at {sch.get('letto_alle')}." if sch.get("letto_alle") else "."),
        ),
    ]
    stato = t.get("stato") if isinstance(t.get("stato"), dict) else {}
    if stato.get("parola"):
        righe.append(L("Stato", "Status") + f" · {stato['parola']}")
    adesso = t.get("adesso")
    if isinstance(adesso, dict):
        adesso = adesso.get("testo") or adesso.get("cosa")
    if isinstance(adesso, str) and adesso.strip():
        righe.append(L("Adesso", "Now") + f" · {adesso.strip()}")
    for sz in sch.get("sezioni") or []:
        if not isinstance(sz, dict):
            continue
        carte = [c for c in sz.get("carte") or [] if isinstance(c, dict)]
        blocco = []
        for c in carte:
            testi = [x for x in (_testo_riga(r) for r in c.get("righe") or []) if x]
            if not testi:
                continue
            blocco.append(f"### {str(c.get('titolo') or '').strip()}")
            blocco += [f"- {x}" for x in testi[:RIGHE_PER_CARTA]]
            if len(testi) > RIGHE_PER_CARTA:
                blocco.append(
                    L(
                        f"- e altre {len(testi) - RIGHE_PER_CARTA} righe nella scheda",
                        f"- and {len(testi) - RIGHE_PER_CARTA} more lines in the card",
                    )
                )
        if blocco:
            righe += ["", f"## {str(sz.get('titolo') or '').strip()}", *blocco]
    storia = [x for x in (_testo_riga(r) for r in (sch.get("storia") or [])[:5]) if x]
    if storia:
        righe += ["", L("## Le ultime cose", "## The latest things"), *[f"- {x}" for x in storia]]
    righe += [
        "",
        L("## Come tieni aggiornato il progetto", "## How you keep the project up to date"),
        *[f"- {x}" for x in comandi_per_aggiornare(rif)],
    ]
    testo = "\n".join(righe).strip() + "\n"
    if len(testo) > TETTO:
        testo = testo[:TETTO] + L("\n[il resto è nella scheda]\n", "\n[the rest is in the card]\n")
    return testo


def primo_messaggio(sch: dict, file: Path, istruzioni: str) -> str:
    ""

    pulite = (istruzioni or "").replace(INIZIO, "").replace(FINE, "").strip()
    nome = _nome(sch)
    return L(
        f"Sei una sessione aperta dalla scheda del progetto «{nome}» in {SIGLA_APP}, già legata al progetto. Leggi per primo il "
        f"file {file}, che il motore dei progetti ha scritto col contesto del progetto. Poi fai quello che chiede la "
        f"persona qui sotto. Mentre lavori tieni aggiornato il progetto coi comandi scritti in fondo a quel file.\n\n"
        f"{INIZIO}\n{pulite}\n{FINE}",
        f"You are a session opened from the card of the project “{nome}” in {SIGLA_APP}, already linked to the project. First "
        f"read the file {file}, which the project engine wrote with the project's context. Then do what the person asks "
        f"below. While you work, keep the project up to date with the commands at the end of that file.\n\n"
        f"{INIZIO}\n{pulite}\n{FINE}",
    )





def _slug(testo: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (testo or "").lower()).strip("-")
    return s[:40] or "progetto"


def _dentro_un_repo(c: Path) -> bool:
    ""
    for x in (c, *c.parents):
        if (x / ".git").exists():
            return True
    return False


def _cartella_legata(comandi, pid: str) -> Path | None:
    ""

    try:
        SP = comandi._motore()
        p = SP.proiezione(SP.eventi()).get(pid) or {}

    except Exception:  # noqa: BLE001
        return None
    trovate = []
    for k in p.get("chiavi") or []:
        if isinstance(k, str) and k.startswith("cartella:") and k not in (p.get("negate") or ()):
            c = Path(k.split(":", 1)[1]).expanduser()

            if c.is_dir() and not _dentro_un_repo(c):
                trovate.append(c)
    return sorted(trovate, key=lambda c: c.name)[-1] if trovate else None


def _cartella_nuova(cosa: str) -> Path:
    ""

    finta = os.environ.get("SB_PROGETTI_SESSIONI")
    nome = f"{datetime.date.today():%Y-%m-%d}-{cosa}"
    if finta:
        p = Path(finta) / nome
        p.mkdir(parents=True, exist_ok=True)
        return p
    if nome:

        import sb_personal  # noqa: PLC0415

        p = sb_personal.radice_dati().joinpath(*CARTELLA_SESSIONI, nome)
    p.mkdir(parents=True, exist_ok=True)
    return p


def comando_claude(cartella: Path, titolo: str, messaggio: str) -> str:
    ""

    impostazioni = json.dumps({"permissions": {"additionalDirectories": [str(cartella)]}})
    parti = ["--settings", impostazioni, "-n", titolo, messaggio]
    return f"cd {shlex.quote(str(ROOT))} && command claude " + " ".join(
        shlex.quote(p) for p in parti
    )


def _crea_pannello(titolo: str, comando: str) -> tuple[str, dict | None]:
    ""

    try:
        r = subprocess.run(
            [
                COMANDO_CLI,
                "terminal",
                "create",
                "--worktree",
                f"path:{ROOT}",
                "--title",
                titolo,
                "--command",
                comando,
                "--json",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=ATTESA_S,
        )
    except subprocess.TimeoutExpired:
        return "incerto", None
    except (OSError, subprocess.SubprocessError):
        return "manca", None
    try:
        d = json.loads(r.stdout or "")
    except ValueError:
        d = None
    if not isinstance(d, dict):
        return ("incerto" if r.returncode == 0 else "no"), None
    if d.get("ok") is False or d.get("error"):
        return "no", None
    d = d.get("result", d) if isinstance(d.get("result", d), dict) else d
    t = d.get("terminal") if isinstance(d.get("terminal"), dict) else d
    if r.returncode != 0 or not str(t.get("handle") or ""):
        return "incerto", None
    return "ok", t


def _foglia_di(t: dict) -> str:
    ""


    foglia = str(t.get("leafId") or "")
    if foglia:
        return foglia
    chiave = str(t.get("paneKey") or "")
    if ":" in chiave:
        return chiave.split(":", 1)[1]
    return ""





def _comandi(comandi):
    if comandi is not None:
        return comandi

    import sb_progetti_comandi  # noqa: PLC0415

    return sb_progetti_comandi


def contesto(chiave: str, *, comandi=None) -> dict:
    ""
    C = _comandi(comandi)
    sch = C.scheda(chiave)
    if not sch.get("ok"):
        return sch
    return {
        "ok": True,
        "id": sch.get("id"),
        "titolo": titolo_di(sch),
        "testo": testo_contesto(sch),
    }


def _chiuso(sch: dict) -> bool:
    t = sch.get("testata") if isinstance(sch.get("testata"), dict) else {}
    st = t.get("stato") if isinstance(t.get("stato"), dict) else {}


    return str(st.get("chiave") or "").startswith("chiuso")


def _cartella_gesti(comandi) -> Path:
    ""

    return Path(comandi._motore().cartella_dati()).joinpath(*CARTELLA_GESTI)


def _file_gesto(cartella: Path, gesto: str) -> Path:
    nome = re.sub(r"[^A-Za-z0-9_-]+", "-", str(gesto))[:80].strip("-") or "gesto"
    return cartella / f"{nome}.json"


def _prendi_gesto(cartella: Path, gesto: str) -> dict | None:
    ""


    cartella.mkdir(parents=True, exist_ok=True)
    f = _file_gesto(cartella, gesto)
    try:
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = None
        esito = d.get("esito") if isinstance(d, dict) else None
        return esito if isinstance(esito, dict) else {}
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"gesto": str(gesto), "dal": f"{datetime.datetime.now():%Y-%m-%dT%H:%M:%S}"}, fh)
    return None


def _segna_esito(cartella: Path, gesto: str, esito: dict) -> None:
    f = _file_gesto(cartella, gesto)
    tmp = f.with_suffix(".tmp")
    try:
        tmp.write_text(
            json.dumps({"gesto": str(gesto), "esito": esito}, ensure_ascii=False), "utf-8"
        )
        os.replace(tmp, f)
    except OSError:
        pass


def _gesto_nel_registro(C, gesto: str, pid: str, titolo: str, F: dict) -> dict | None:
    ""

    try:
        ev = C._motore().eventi()

    except Exception:  # noqa: BLE001
        return None
    for e in ev:
        if e.get("gesto") != gesto or e.get("tipo") != "lega" or e.get("id") != pid:
            continue
        foglie = [
            k.split(":", 1)[1]
            for k in (e.get("campi") or {}).get("chiavi") or []
            if str(k).startswith("pannello:")
        ]
        if foglie:
            frase = F["aperta"].format(titolo=titolo)
            return {
                "ok": True,
                "id": pid,
                "titolo": titolo,
                "terminale": None,
                "pannello": foglie[0],
                "file": None,
                "legato": True,
                "annulla": None,
                "frase": frase,
                "esito": frase,
            }
    return None


def apri(chiave: str, istruzioni: str, *, gesto: str | None = None, comandi=None) -> dict:
    ""






    F = _frasi()
    C = _comandi(comandi)
    if not (istruzioni or "").strip():
        return {"ok": False, "errore": F["vuote"], "codice": "istruzioni_vuote"}
    sch = C.scheda(chiave)
    if not sch.get("ok"):
        return sch
    if _chiuso(sch):
        return {"ok": False, "errore": F["chiuso"], "codice": "chiuso"}
    pid = str(sch.get("id") or "")
    titolo = titolo_di(sch)
    if not gesto:
        return _apri(C, sch, pid, titolo, istruzioni, None, F)
    try:
        gesti = _cartella_gesti(C)
        prima = _prendi_gesto(gesti, gesto)

    except Exception:  # noqa: BLE001
        gesti, prima = None, None
    if prima:
        return dict(prima, gia_fatto=True)
    if prima is not None:
        return {"ok": False, "errore": F["in_corso"], "codice": "in_corso", "aperto": None}
    out = _gesto_nel_registro(C, gesto, pid, titolo, F)
    if out is not None:
        out["gia_fatto"] = True
    else:
        out = _apri(C, sch, pid, titolo, istruzioni, gesto, F)
    if gesti is not None:
        _segna_esito(gesti, gesto, out)
    return out


def _apri(C, sch: dict, pid: str, titolo: str, istruzioni: str, gesto: str | None, F: dict) -> dict:
    ""
    try:

        cartella = (
            None if os.environ.get("SB_PROGETTI_SESSIONI") else _cartella_legata(C, pid)
        ) or _cartella_nuova("sessione-" + _slug(_codice(sch) or _nome(sch)))
        file = cartella / f"contesto-sessione-{datetime.datetime.now():%Y%m%d-%H%M%S}.md"
        file.write_text(testo_contesto(sch), encoding="utf-8")
    except (OSError, subprocess.SubprocessError):
        return {"ok": False, "errore": F["cartella"], "codice": "cartella"}
    comando = comando_claude(cartella, titolo, primo_messaggio(sch, file, istruzioni))
    esito, t = _crea_pannello(titolo, comando)
    if esito != "ok":
        chiave_frase = {"manca": CODICE_MANCA, "incerto": "non_confermato"}.get(
            esito, CODICE_NON_APRE
        )
        return {
            "ok": False,
            "errore": F[chiave_frase],
            "codice": chiave_frase,
            "aperto": None if esito == "incerto" else False,
            "file": str(file),
        }
    handle = str(t.get("handle") or "")
    foglia = _foglia_di(t)
    out = {
        "ok": True,
        "id": pid,
        "titolo": titolo,
        "terminale": handle,
        "pannello": foglia or None,
        "file": str(file),
        "legato": False,
        "annulla": None,
    }
    if not foglia:
        out["frase"] = out["esito"] = F["aperta_non_legata"].format(titolo=titolo)
        return out
    argomenti = [pid, f"pannello:{foglia}"]
    if gesto:
        argomenti += ["--gesto", gesto]
    r = C.gesto("lega", argomenti)
    if r.get("ok"):
        out.update(legato=True, annulla=r.get("annulla"), frase=F["aperta"].format(titolo=titolo))
        if r.get("esito"):
            out["esito_legame"] = r["esito"]
    else:
        out["frase"] = (
            F["aperta_legame_rifiutato"]
            .format(titolo=titolo, perche=str(r.get("errore") or ""))
            .strip()
        )
        out["legame_rifiutato"] = r.get("codice")
    out["esito"] = out["frase"]
    return out



_OPZIONI = {"--istruzioni", "--gesto", "--via", "--annulla-di"}


def verbo(args: list[str], *, comandi=None) -> dict | None:
    ""


    if not args or args[0] not in ("contesto", "sessione"):
        return None
    pos: list[str] = []
    op: dict = {}
    i = 1
    while i < len(args):
        a = args[i]
        if a in _OPZIONI:
            if i + 1 >= len(args):
                return {"ok": False, "codice": "uso", "errore": "uso"}
            op[a] = args[i + 1]
            i += 2
            continue
        if a.startswith("--"):
            return {"ok": False, "codice": "uso", "errore": "uso"}
        pos.append(a)
        i += 1
    if len(pos) != 1:
        return {"ok": False, "codice": "uso", "errore": "uso"}
    if args[0] == "contesto":
        return contesto(pos[0], comandi=comandi)
    out = apri(pos[0], op.get("--istruzioni", ""), gesto=op.get("--gesto"), comandi=comandi)
    if not out.get("ok"):
        out.setdefault("esito", out.get("errore"))
    return out
