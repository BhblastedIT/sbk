""






































































from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO, REPO / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from tools import titolare as _titolare  # noqa: E402
from tools.plaud import pl_letture as L  # noqa: E402
from tools.plaud import pl_write as W  # noqa: E402
from tools.plaud.pl_letture import EXIT_BUSY, Fermo, Occupato  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

PASSI = (
    "scarica",
    "quadro",
    "segnali",
    "prepara",
    "audio",
    "giudizio",
    "pronto",
    "chiudi",
    "rigenera",
)

FERMATA = "pronto"


PICCO_VOCI = 3.3 * 1024**3
PLAUD = REPO / "tools" / "plaud"





def _py(*a) -> list[str]:
    return [sys.executable, *map(str, a)]


def _segnali() -> list[tuple[str, list[str]]]:
    return [
        (f"{x}", _py(PLAUD / "regole" / f"{x}.py"))
        for x in ("r1_fonti", "r2_testo", "r3_incroci", "stile_owner")
    ]


def _giudizio() -> list[tuple[str, list[str]]]:
    return [
        ("giudizio", _py(PLAUD / "regole" / "giudizio.py")),
        ("lavoro", _py(PLAUD / "pl_lavoro.py")),

        ("domande", _py(PLAUD / "pl_domande.py")),

        ("temi", _py(PLAUD / "pl_temi.py")),

        ("contesto", _py(PLAUD / "pl_contesto.py")),

        ("nomi-giusti", _py(PLAUD / "pl_nomi_giusti.py")),
    ]


def comandi(passo: str, ids: list[str], con_voci: bool = False) -> list[tuple[str, list[str]]]:
    ""
    if passo == "scarica":
        return [
            ("scarica", _py(PLAUD / "pl-l0-download.py", "--direct", "--no-trascrivi")),

            ("note-owner", _py(PLAUD / "pl_note_owner.py")),

            ("riassunti", _py(PLAUD / "pl_riassunti.py")),
        ]
    if passo == "quadro":
        return [("quadro", _py(PLAUD / "pl_quadro.py"))]
    if passo == "segnali":
        return _segnali()
    if passo == "audio":
        return [("voci", _py(PLAUD / "regole" / "r4_voce.py", "--scarica", *ids))]
    if passo == "giudizio":
        return _giudizio()
    if passo == "rigenera":
        voci = [("voci", _py(PLAUD / "regole" / "r4_voce.py"))] if con_voci else []
        return [("quadro", _py(PLAUD / "pl_quadro.py")), *_segnali(), *voci, *_giudizio(),
                ("banco", _py(PLAUD / "regole" / "banco.py", "--argento", "--storia")),

                ("lavoro-dopo-banco", _py(PLAUD / "pl_lavoro.py")),
                ("pagina", _py(PLAUD / "pl_quadro_pagina.py")),

                ("plaud", _py(PLAUD / "pl_scrivi.py", "--applica")),


                ("pulisci", _py(PLAUD / "regole" / "r4_voce.py", "--pulisci", "--applica"))]
    return []





INDICE_AUDIO = REPO / "tools" / "audio" / "au-indice.py"


def indice_audio(popen=subprocess.Popen) -> bool:
    ""



    if not INDICE_AUDIO.exists():
        return False
    popen(
        [sys.executable, "-B", str(INDICE_AUDIO)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return True


def serve_posto(passo: str, con_voci: bool) -> bool:
    return passo == "audio" or (passo == "rigenera" and con_voci)


def _antenati(salti: int = 4) -> list[int]:
    ""

    import sbk_resources as sr

    return sr.antenati(salti)


def posto_del_padre() -> float:
    ""



    try:
        import sbk_resources as sr

        return sr.posto_del_padre(_antenati())

    except Exception:  # noqa: BLE001
        return 0.0


@contextlib.contextmanager
def posto(nome: str, tranquillo: bool = False, padre: bool = False):
    ""



    from sbk_resources import SEG_OK, Lease, pressure, total_ram_bytes

    serve = max(0.01, PICCO_VOCI * 1.25 / total_ram_bytes())
    if padre:
        gia = posto_del_padre()
        if gia >= serve:
            yield "the stage's slot"
            return
        serve = max(0.01, serve - gia)
    lz = Lease(nome, need_frac=serve)
    if lz.acquire():
        pass
    elif tranquillo and pressure().seg_ratio < SEG_OK:
        lz.registra(lz.need_frac)
    else:
        yield None
        return
    try:
        yield lz
    finally:
        lz.release()





def adesso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def leggi_stato(lotto: Path | None) -> dict:
    d = L.leggi_json(lotto / "giro.json", None) if lotto else None
    return d or {"lotto": lotto.name if lotto else "", "passi": {}}


def salva_stato(lotto: Path, s: dict) -> None:
    L.scrivi_json(lotto / "giro.json", s)


def a_posto(s: dict, passo: str) -> bool:
    return s["passi"].get(passo, {}).get("stato") in ("fatto", "saltato")


def da_fare(s: dict, da: str | None, solo: str | None, fino: str | None = None) -> list[str]:
    ""
    if solo:
        return [solo]
    if da:
        k = PASSI.index(da)
    else:
        k = next((i for i, p in enumerate(PASSI) if not a_posto(s, p)), len(PASSI))
    f = PASSI.index(FERMATA)
    passi = list(PASSI[k : f + 1] if k <= f else PASSI[k:])
    return [p for p in passi if not fino or PASSI.index(p) <= PASSI.index(fino)]





def scegli(n: int) -> list[list[str]]:
    ""
    r = subprocess.run(
        _py(PLAUD / "pl_lavoro.py", "lotto", "--n", n), capture_output=True, text=True, cwd=REPO
    )
    if r.returncode:
        raise Fermo(f"pl_lavoro lotto exited {r.returncode}: {r.stderr.strip()[-400:]}")
    righe = [x.split("\t") for x in r.stdout.splitlines() if x.strip()]
    return [x for x in righe if len(x[0]) == 32]


def controlla_ids(nome: str, ids: list[str]) -> bool:
    ""
    q = L.leggi_json(L.quadro() / "quadro.json", {}) or {}
    nel_quadro = {r["id"] for r in q.get("registrazioni") or []}
    fuori = [i for i in ids if i not in nel_quadro]
    if fuori:
        raise Fermo(f"ids the quadro does not have: {fuori}")
    lette = [i for i in ids if i in (L.leggi_json(L.quadro() / "letture-cieche.json", {}) or {})]
    if lette:
        raise Fermo(f"ids already read: {lette}")
    registrato = False
    for lt in L.leggi_json(L.quadro() / "lotti.json", []) or []:
        if lt["nome"] == nome:
            if set(lt["ids"]) != set(ids):
                raise Fermo(f"batch {nome} is already registered with other ids")
            registrato = True
        else:
            doppi = [i for i in ids if i in set(lt["ids"])]
            if doppi:
                raise Fermo(f"ids already in {lt['nome']}: {doppi}")
    return registrato


def registra(nome: str, ids: list[str]) -> Path | None:
    ""
    if controlla_ids(nome, ids):
        return None
    p = L.quadro() / "lotti.json"
    lotti = L.leggi_json(p, []) or []
    copia = L.copia_datata(p, L.quadro() / "lotti-storico") if p.exists() else None
    lotti.append({"nome": nome, "giorno": dt.date.today().isoformat(), "ids": ids})
    L.scrivi_json(p, lotti)
    return copia


def prepara(lotto: Path, n: int, note: Path | None, quanti: int) -> dict:
    if any((lotto / "letture").glob("*.json")):
        raise Fermo(
            f"in {lotto / 'letture'} there are already readings: the batch has started, I am not preparing it again"
        )
    esito: dict = {}
    if not (lotto / "ids.txt").exists():
        righe = scegli(n)
        if not righe:
            raise Fermo("pl_lavoro has no recordings to propose")
        if len(righe) != n:
            esito["chieste_e_avute"] = [n, len(righe)]
            print(f"chieste {n} registrazioni, pl_lavoro ne ha date {len(righe)}")
        controlla_ids(lotto.name, [x[0] for x in righe])
        L.scrivi(lotto / "scelta.tsv", "\n".join("\t".join(x) for x in righe) + "\n")
        L.scrivi(lotto / "ids.txt", "\n".join(x[0] for x in righe) + "\n")
    ids = L.ids_del_lotto(lotto)
    controlla_ids(lotto.name, ids)
    raw = L.trascrizioni()
    senza = [i for i in ids if i not in raw]
    if senza:
        raise Fermo(
            f"without a transcription, nobody can read them: {senza}. They must be removed from {lotto / 'ids.txt'}"
        )
    esito["persone"] = L.persone(lotto, note)
    L.istruzioni(lotto)
    esito["pacchetti"] = L.pacchetti(lotto)
    esito["lettori"] = {k: x["minuti"] for k, x in L.lettori(lotto, quanti).items()}
    (lotto / "letture").mkdir(exist_ok=True)
    copia = registra(lotto.name, ids)
    esito["registrato"] = {
        "registrazioni": len(ids),
        "copia_di_prima": str(copia) if copia else "was already registered",
    }
    print(json.dumps(esito, ensure_ascii=False, indent=1))
    return esito


def pronto(lotto: Path, catena: bool = False) -> dict:
    ""

    ids = L.ids_del_lotto(lotto)
    pac = sorted((lotto / "pacchetti").glob("*.md"))
    ass = L.leggi_json(lotto / "lettori.json", {}) or {}
    dati_a_chi = [p for x in ass.values() for p in x["pacchetti"]]
    manca = []
    if len(pac) != len(ids):
        manca.append(f"pacchetti {len(pac)} su {len(ids)}")
    if sorted(dati_a_chi) != [p.stem for p in pac]:
        manca.append("lettori.json does not cover the packages once each")
    for f in (L.FILE_ISTRUZIONI, L.FILE_PERSONE):
        if not (lotto / f).exists():
            manca.append(f)
    if not any(
        lt["nome"] == lotto.name for lt in L.leggi_json(L.quadro() / "lotti.json", []) or []
    ):
        manca.append("the batch is not in lotti.json")
    if manca:
        raise Fermo("not ready: " + "; ".join(manca))

    from tools.plaud.pl_voice_clips import audio_in_cache

    audio = sum(audio_in_cache(i, L.dati() / "plaud" / "audio", minimo=-1) is not None for i in ids)
    print(
        f"\n{lotto.name}: {len(ids)} recordings, {sum(x['minuti'] for x in ass.values())} minutes, {len(ass)} readers, audio of {audio}"
    )
    print(f"instructions for everyone: {lotto / L.FILE_ISTRUZIONI}")
    for k, x in ass.items():
        print(f"  {k} ({x['minuti']} minuti): {' '.join(x['pacchetti'])}")
    if catena:
        print(f"attese: {len(ids)} file in {lotto / 'letture'}")
    else:
        print(f"expected: {len(ids)} files in {lotto / 'letture'}; they are counted with")
        print(f"  uv run python tools/plaud/pl_letture.py verifica --lotto {lotto}")
        print(f"a letture verdi: uv run python tools/plaud/pl_giro.py --lotto {lotto} --da chiudi")
    return {"registrazioni": len(ids), "lettori": len(ass), "con_audio": audio}


def segnaposto(lotto: Path) -> list[Path]:
    ""


    rif = lotto / "lettori.json"
    da = rif.stat().st_mtime if rif.exists() else 0
    out = []
    for f in [*lotto.parent.iterdir(), *lotto.rglob("*")]:
        if f.is_dir() and "placeholder" in f.name.lower():
            out += [x for x in f.rglob("*") if x.is_file()] or [f]
            continue
        if not f.is_file() or f == rif or f.suffix == ".log" or f.stat().st_mtime < da:
            continue
        if "placeholder" in f.name.lower() or f.suffix == ".tmp" or f.stat().st_size <= 2:
            out.append(f)
    return sorted(set(out))


def chiudi(lotto: Path) -> dict:
    for f in segnaposto(lotto):
        print(
            F(
                f"file segnaposto lasciato da un lettore (si toglie solo col sì {_titolare.T.it.di}):",
                "placeholder file left by a reader (it goes away only with your yes):",
            ),
            f,
        )
    v = L.verifica(lotto)
    L.racconta_verifica(v)
    if not v["verde"]:
        raise Fermo("the readings are not all green: nothing was merged")
    L.normalizza(lotto)
    u = L.unisci(lotto)
    for x in u["fuori_dal_quadro"]:
        print("NOT merged, the quadro no longer has it:", x)
    t = L.confronta(lotto)["testata"]
    print(
        json.dumps(
            {"unione": {k: x for k, x in u.items() if k != "differenze"}, "confronto": t},
            ensure_ascii=False,
            indent=1,
        )
    )
    return {"unione": u, "confronto": t}








PATCH_PRECOMMIT = Path.home() / ".cache" / "pre-commit"
FINESTRA_FRESCA_S = 20 * 60
ATTESA_MASSIMA_S = 45 * 60


def finestra_commit_aperta(adesso_s: float | None = None) -> bool:
    ""
    import time

    t = adesso_s if adesso_s is not None else time.time()
    try:
        fresche = [
            x for x in PATCH_PRECOMMIT.glob("patch*") if t - x.stat().st_mtime < FINESTRA_FRESCA_S
        ]
    except OSError:
        return False
    if not fresche:
        return False


    r = subprocess.run(["pgrep", "-f", "(^|/)pre-commit( |$)"], capture_output=True, text=True)
    return bool(r.stdout.strip())



ATTESA_CATENA_S = 2 * 60


def finestra_commit_aperta_catena(adesso_s: float | None = None) -> bool:
    ""

    import time

    t = adesso_s if adesso_s is not None else time.time()
    try:
        fresche = [
            x for x in PATCH_PRECOMMIT.glob("patch*") if t - x.stat().st_mtime < FINESTRA_FRESCA_S
        ]
    except OSError:
        return False
    for x in fresche:
        try:
            pid = int(x.name.rsplit("-", 1)[1])
        except (IndexError, ValueError):
            continue
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            continue
        except (PermissionError, OverflowError):
            pass
        return True
    return False


class Rimandato(Exception):
    ""


def dalla_copia_ferma() -> bool:
    ""


    try:
        import copia_ferma

        return bool(copia_ferma.marca_vera(__file__))

    except Exception:  # noqa: BLE001
        return False


def aspetta_albero(log: Path, catena: bool = False) -> None:
    import time



    if catena and dalla_copia_ferma():
        return
    inizio = time.time()
    detto = False
    aperta = finestra_commit_aperta_catena if catena else finestra_commit_aperta
    while aperta():
        if catena and time.time() - inizio >= ATTESA_CATENA_S:
            raise Rimandato(
                F("commit di un'altra sessione in corso", "another session is committing")
            )
        if not detto:
            with log.open("a", encoding="utf-8") as fh:
                fh.write(
                    f"\n# {adesso()} another session is committing: waiting for the code to be back as it was\n"
                )
            print("    waiting: another session is committing and the code is at the last commit")
            detto = True
        if time.time() - inizio > ATTESA_MASSIMA_S:
            raise Fermo(
                "another session's commit has kept the code at the last commit for too long; try again later"
            )
        time.sleep(15)




ASPETTA_PERSONA = ("aspetta una persona:", "waiting for a person:")
PREFISSO_PERSONA = F("aspetta una persona:", "waiting for a person:")

_DETTE: list[str] = []

_FERMO: list[str | None] = [None]


_SCRITTURA = {"partita": False, "riuscita": False}

COSA_RIMANDATA = {
    "voci": F("voci (Plaud non risponde)", "voices (Plaud is not responding)"),
    "plaud": F("scrittura dei nomi su Plaud (Plaud non risponde)",
               "writing names on Plaud (Plaud is not responding)"),
}



PERSONA_VERSIONE = F(
    "Plaud è passato alla versione 4.0: scarico e voci vanno già sulla strada nuova, la scrittura dei nomi su Plaud è "
    "ancora sulla vecchia e resta ferma finché una persona non la porta e la riprova",
    "Plaud moved to version 4.0: download and voices already use the new route, writing names on Plaud still uses "
    "the old one and stays stopped until a person moves it and tries it again",
)

PERSONA_VERSIONE_VOCI = F(
    "Plaud rifiuta l'account anche sulla strada nuova (versione 4.0) quando si chiede l'audio: il nostro client va "
    "riguardato, e fino ad allora le voci restano ferme",
    "Plaud rejects the account on the new route too (version 4.0) when asked for the audio: our client needs a "
    "look, and until then the voices stay stopped",
)


def _per_la_catena(passo: str, nome: str, argv: list[str]) -> list[str]:
    ""

    if (passo, nome) in (("audio", "voci"), ("rigenera", "plaud")):
        return [*argv, "--dalla-catena"]
    return argv


def di_a_una_persona(frase: str) -> None:
    ""
    riga = f"{PREFISSO_PERSONA} {frase}".strip()
    if riga not in _DETTE:
        _DETTE.append(riga)
        print(riga, flush=True)


def _righe_per_una_persona(testo: str) -> list[str]:
    ""
    out = []
    for r in testo.splitlines():
        r = r.strip()
        if r.lower().startswith(ASPETTA_PERSONA):
            out.append(r)
    return out


def lancia(argv: list[str], log: Path, fd: int | None = None, catena: bool = False) -> int:
    ""


    aspetta_albero(log, catena)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(f"\n$ {' '.join(argv)[:300]}\n")
        fh.flush()
        inizio = fh.tell()
        r = subprocess.run(argv, cwd=REPO, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                           pass_fds=(fd,) if fd is not None else (), env={**os.environ, "PYTHONUNBUFFERED": "1"})
    with log.open(encoding="utf-8", errors="replace") as fh:
        fh.seek(inizio)
        tutto = fh.read()
    persona = _righe_per_una_persona(tutto)

    _FERMO[:] = [W.tipo_plaud_fermo(tutto)]
    coda = "\n".join(x for x in tutto[-600:].strip().splitlines() if x.strip() not in persona)
    if coda.strip():
        print("   ", coda.strip().replace("\n", "\n    "))
    for x in persona:
        if x not in _DETTE:
            _DETTE.append(x)
            print(x, flush=True)
    return r.returncode


def fai_passo(
    passo: str, lotto: Path, s: dict, a: argparse.Namespace, rifai: bool, fd: int | None
) -> int:
    prima = s["passi"].get(passo, {})
    fatti = {} if rifai or prima.get("stato") == "fatto" else {
        k: x for k, x in (prima.get("comandi") or {}).items() if x.get("uscita") == 0
    }
    x: dict = {"stato": "in corso", "inizio": adesso(), "comandi": dict(fatti)}
    s["passi"][passo] = x
    salva_stato(lotto, s)
    print(f"== {passo} {adesso()[11:19]}")
    rc, errore = 0, None
    catena = bool(getattr(a, "dalla_catena", False))
    voci_rimandate = False
    try:
        if passo == "prepara":
            x["esito"] = prepara(lotto, a.n, a.note, a.lettori)
        elif passo == "pronto":
            x["esito"] = pronto(lotto, catena)
        elif passo == "chiudi":
            x["esito"] = chiudi(lotto)
        else:
            ids = L.ids_del_lotto(lotto) if passo == "audio" else []
            for nome, argv in comandi(passo, ids, a.con_voci):
                if nome in fatti:
                    print(f"  {nome}: already done at {fatti[nome]['fine'][11:19]}, restarting after it")
                    continue
                print(f"  {nome}")
                ini = adesso()
                if catena:
                    argv = _per_la_catena(passo, nome, argv)
                _FERMO[:] = [None]
                rc = lancia(argv, lotto / "giro.log", fd, catena)
                x["comandi"][nome] = {"inizio": ini, "fine": adesso(), "uscita": rc}
                if catena and passo == "rigenera" and nome == "plaud":
                    _SCRITTURA["partita"], _SCRITTURA["riuscita"] = True, rc == 0


                tipo = _FERMO[0] if catena and rc == W.USCITA_PLAUD_FERMO else None
                if tipo and (passo, nome) in (("audio", "voci"), ("rigenera", "plaud")):
                    x["comandi"][nome]["plaud_non_risponde"] = tipo
                    x["plaud_non_risponde"] = tipo
                    rc = 0
                    if nome == "voci":
                        voci_rimandate = True
                        salva_stato(lotto, s)
                        break
                    s["scrittura_su_plaud"] = "rimandata"
                salva_stato(lotto, s)
                if rc:
                    errore = f"«{nome}» exited {rc}"
                    break
    except Fermo as e:
        rc, errore = 1, str(e)
    except Rimandato as e:

        x["stato"], x["fine"], x["rimandato"] = "rimandato", adesso(), str(e)
        salva_stato(lotto, s)
        raise


    if passo == "rigenera" and not rc and not catena:
        indice_audio()
    if voci_rimandate:

        x["stato"], x["fine"], x["perche"] = "rimandato", adesso(), "plaud"
        salva_stato(lotto, s)
        return 0
    x["stato"] = "fallito" if rc else "fatto"
    x["fine"], x["uscita"] = adesso(), rc
    if errore:
        x["errore"] = errore
        print(f"fermo al passo «{passo}»: {errore}", file=sys.stderr)
        print(
            f"restart from here with the same command, or from the start of the step with --da {passo}",
            file=sys.stderr,
        )
    salva_stato(lotto, s)
    return EXIT_BUSY if rc == EXIT_BUSY else (1 if rc else 0)


def piano(lotto: Path | None, s: dict, passi: list[str], a: argparse.Namespace) -> None:
    ""
    print(f"run {lotto or '<batch folder, with --lotto>'} · test, writes nothing")
    ids: list[str] = []
    if lotto and (lotto / "ids.txt").exists():
        ids = L.ids_del_lotto(lotto)
    for p in PASSI:
        st = s["passi"].get(p, {}).get("stato", "da fare")
        print(f"{'→' if p in passi else ' '} {p:<9} {st}")
        if p == "prepara":
            print(f"      {'ids.txt c’è già, ' + str(len(ids)) if ids else f'pl_lavoro.py lotto --n {a.n}'} registrazioni; persone, "
                  f"instructions, packages, {a.lettori} readers; registers in lotti.json with a dated copy")
        elif p == "pronto":
            print("      summary for whoever launches the readers, then stops")
        elif p == "chiudi":
            print("      check, normalize, merge (with a dated copy), compare")
        for nome, argv in comandi(p, ["<the batch ids>"], a.con_voci):
            c = " ".join(argv[1:]).replace(str(REPO) + "/", "")
            print(
                f"      {nome}: {c}"
                + (
                    "  [inside a memory slot]"
                    if serve_posto(p, a.con_voci) and nome == "voci"
                    else ""
                )
            )







RIMANDATO = F("rimandato al giro dopo:", "postponed to the next run:")
_NUMERO = re.compile(r"lotto-(\d+)$")


def cartella_lotti() -> Path:
    ""
    return L.dati() / "plaud" / "lotti"




PREPARAZIONE = ".prima-del-lotto"


def _numero(nome: str) -> int:
    m = _NUMERO.search(nome)
    return int(m.group(1)) if m else 0


def _registrati() -> list[str]:
    return [
        str(lt["nome"])
        for lt in L.leggi_json(L.quadro() / "lotti.json", []) or []
        if lt.get("nome")
    ]


def _stato_di(s: dict, passo: str) -> str:
    return str(s["passi"].get(passo, {}).get("stato") or "")


def lotti_della_catena() -> list[Path]:
    ""

    base = cartella_lotti()
    if not base.is_dir():
        return []
    reg = set(_registrati())
    return sorted(
        (p for p in base.iterdir() if p.is_dir() and p.name in reg),
        key=lambda p: (p.name[:10], _numero(p.name)),
    )


def lotto_aperto() -> Path | None:
    ""
    return next(
        (p for p in lotti_della_catena() if _stato_di(leggi_stato(p), "chiudi") != "fatto"), None
    )


def lotto_da_chiudere() -> Path | None:
    ""
    return next(
        (p for p in lotti_della_catena() if _stato_di(leggi_stato(p), "rigenera") != "fatto"), None
    )


def lotto_nuovo() -> Path:
    ""

    n = 1 + max((_numero(x) for x in _registrati()), default=0)
    return cartella_lotti() / f"{dt.date.today().isoformat()}-lotto-{n}"


def _passo_della_catena(
    p: str, lotto: Path, s: dict, a: argparse.Namespace, rifai: bool, fd: int, avvisi: list[str]
) -> int:
    ""

    if not serve_posto(p, a.con_voci):
        rc = fai_passo(p, lotto, s, a, rifai, fd)
        _di_plaud_fermo(s["passi"].get(p) or {}, avvisi)
        return rc
    with posto(f"pl_giro:{p}", True, padre=True) as lz:
        if lz is None:
            s["passi"][p] = {"stato": "rimandato", "quando": adesso(), "perche": "memoria"}
            salva_stato(lotto, s)
            print(f"there is no room in memory for “{p}” right now: I postpone it to the next run")
            avvisi.append(F("voci (memoria)", "voices (memory)"))
            return 0
        rc = fai_passo(p, lotto, s, a, rifai, fd)
        _di_plaud_fermo(s["passi"].get(p) or {}, avvisi)
        return rc


def _di_plaud_fermo(x: dict, avvisi: list[str]) -> None:
    ""

    for nome, c in (x.get("comandi") or {}).items():
        tipo = c.get("plaud_non_risponde") if isinstance(c, dict) else None
        if not tipo or c.get("uscita") != W.USCITA_PLAUD_FERMO:
            continue
        cosa = COSA_RIMANDATA.get(nome)
        if cosa and cosa not in avvisi:
            avvisi.append(cosa)
        if tipo == W.VERSIONE:
            di_a_una_persona(PERSONA_VERSIONE_VOCI if nome == "voci" else PERSONA_VERSIONE)


def _catena_prepara(a: argparse.Namespace, fd: int, avvisi: list[str]) -> int:
    ""

    lotto = lotto_aperto()
    if lotto is not None:
        s = leggi_stato(lotto)
        print(
            f"batch {lotto.name} is waiting for the readings: I do not open another one, I redo overview, signals and judgement"
        )
        passi = ["quadro", "segnali"]
        passi += ["audio"] if _stato_di(s, "audio") != "fatto" else []
        passi += ["giudizio"] + (["pronto"] if _stato_di(s, "pronto") != "fatto" else [])
        for p in passi:
            rc = _passo_della_catena(p, lotto, s, a, p != "audio", fd, avvisi)
            if rc:
                return rc
        return 0
    nuovo = lotto_nuovo()




    lotto = nuovo if nuovo.is_dir() else cartella_lotti() / PREPARAZIONE
    lotto.mkdir(parents=True, exist_ok=True)
    if lotto.name == PREPARAZIONE:
        (lotto / "giro.log").write_text("", encoding="utf-8")
    s = {"lotto": lotto.name, "passi": {}, "dalla_catena": True}
    s["passi"]["scarica"] = {"stato": "saltato", "quando": adesso(), "perche": "the run did the download"}
    salva_stato(lotto, s)
    saltati: set[str] = set()
    for p in ("quadro", "segnali", "prepara", "audio", "giudizio", "pronto"):
        if p in saltati:
            continue
        if p == "prepara" and not (lotto / "ids.txt").exists() and not scegli(a.n):
            print("no new recording to read: skipping prepare and audio")
            saltati = {"audio", "pronto"}
            for q in ("prepara", *saltati):
                s["passi"][q] = {"stato": "saltato", "quando": adesso(), "perche": "no new recording"}
            s["senza_registrazioni"] = True
            salva_stato(lotto, s)
            continue
        if p == "prepara" and lotto.name == PREPARAZIONE:
            lotto.rename(nuovo)
            lotto = nuovo
            s["lotto"] = lotto.name
            salva_stato(lotto, s)
        rc = _passo_della_catena(p, lotto, s, a, True, fd, avvisi)
        if rc:
            return rc
    return 0


def _catena_chiudi(a: argparse.Namespace) -> int:
    ""

    rc = _chiudi_un_lotto(a)
    return rc if rc else _scrittura_rimandata()


def _scrittura_rimandata() -> int:
    ""




    lotti = [
        p for p in lotti_della_catena() if leggi_stato(p).get("scrittura_su_plaud") == "rimandata"
    ]
    if not lotti:
        return 0
    if _SCRITTURA["partita"] and not _SCRITTURA["riuscita"]:
        return 0
    if not _SCRITTURA["partita"]:
        argv = next((v for n, v in comandi("rigenera", []) if n == "plaud"), None)
        if argv is None:
            return 0
        with L.blocco("pl_giro writing on Plaud from the chain") as fd:
            print(F("== scrittura dei nomi su Plaud rimandata da un run prima",
                    "== writing names on Plaud, postponed from an earlier run"))
            _FERMO[:] = [None]
            rc = lancia(_per_la_catena("rigenera", "plaud", argv), lotti[-1] / "giro.log", fd, True)
        tipo = _FERMO[0] if rc == W.USCITA_PLAUD_FERMO else None
        if tipo:
            print(RIMANDATO, COSA_RIMANDATA["plaud"])
            if tipo == W.VERSIONE:
                di_a_una_persona(PERSONA_VERSIONE)
            return 0
        if rc:
            print(f"stopped: the postponed writing of the names on Plaud exited {rc}", file=sys.stderr)
            return 1
    for p in lotti:
        s = leggi_stato(p)
        s["scrittura_su_plaud"] = "rifatta"
        s["scrittura_rifatta_il"] = adesso()
        salva_stato(p, s)
    return 0


def _chiudi_un_lotto(a: argparse.Namespace) -> int:
    ""

    lotto = lotto_da_chiudere()
    if lotto is None:
        print("no batch of the chain to close")
        return 0
    s = leggi_stato(lotto)
    if _stato_di(s, "pronto") != "fatto":
        print(f"batch {lotto.name} is not ready yet: the run before the models prepares it")
        return 0


    if _stato_di(s, "chiudi") != "fatto" and _stato_di(s, "audio") not in ("fatto", "saltato"):
        print(RIMANDATO, F("il lotto {nome} aspetta le voci", "batch {nome} is waiting for the voices").format(nome=lotto.name))
        return 0
    if _stato_di(s, "chiudi") != "fatto":
        v = L.verifica(lotto)
        if v["mancano"] and not v["male"] and not v["estranee"]:
            print(f"il lotto {lotto.name} aspetta {len(v['mancano'])} letture")
            return 0
    avvisi: list[str] = []
    with L.blocco(f"pl_giro {lotto.name} from the chain") as fd:
        s = leggi_stato(lotto)
        for p in ("chiudi", "rigenera"):
            if _stato_di(s, p) == "fatto":
                continue
            rc = _passo_della_catena(p, lotto, s, a, False, fd, avvisi)
            if rc:
                return rc
    for x in avvisi:
        print(RIMANDATO, x)
    return 0


def giro_della_catena(a: argparse.Namespace) -> int:
    ""

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    _DETTE.clear()
    _FERMO[:] = [None]
    _SCRITTURA.update(partita=False, riuscita=False)



    if not L.quadro().is_dir():
        print(F("niente da fare: non c'è la cartella del quadro di Plaud", "nothing to do: there is no Plaud board folder"))
        if a.da != "chiudi" and any((L.dati() / "plaud" / "raw").glob("*.txt")):
            di_a_una_persona(
                F("c'è lo scarico di Plaud ma non il suo quadro: lo crea il primo giro a mano, `{c}`",
                  "the Plaud download is there but not its board: the first manual run creates it, `{c}`")
                .format(c="uv run python tools/plaud/pl_quadro.py")
            )
        return 0
    rc = _giro_della_catena(a)
    if rc == 0 and a.da == "chiudi":
        _rilettura_su_plaud()
    if rc == 0 and a.da != "chiudi":
        try:
            _lotti_a_mano_aperti()

        except Exception as e:  # noqa: BLE001
            print(f"the batches opened by hand cannot be counted ({type(e).__name__})", file=sys.stderr)
    return rc


def _rilettura_su_plaud() -> None:
    ""


    try:
        from tools.plaud import pl_scrivi

        riga = pl_scrivi.riga_in_attesa()

    except Exception as e:  # noqa: BLE001
        print(f"the rule of the first write cannot be read ({type(e).__name__})", file=sys.stderr)
        return
    if riga and riga not in _DETTE:
        _DETTE.append(riga)
        print(riga, flush=True)


def _lotti_a_mano_aperti() -> None:
    ""


    lette = L.leggi_json(L.quadro() / "letture-cieche.json", {}) or {}
    try:
        from tools.plaud import pl_conferme

        confermate = pl_conferme.con_risposta(p=L.quadro() / "conferme-owner.jsonl")

    except Exception:  # noqa: BLE001
        confermate = set()
    base = cartella_lotti()
    for lt in L.leggi_json(L.quadro() / "lotti.json", []) or []:
        nome = str(lt.get("nome") or "") if isinstance(lt, dict) else ""
        if not nome or (base / nome).is_dir():
            continue
        aspettano = [i for i in lt.get("ids") or [] if i not in lette and i not in confermate]
        if aspettano:

            quante = (
                F("una registrazione resta partita e non letta",
                  "one recording stays started and unread")
                if len(aspettano) == 1
                else F("{n} registrazioni restano partite e non lette",
                       "{n} recordings stay started and unread").format(n=len(aspettano))
            )
            di_a_una_persona(
                F("il lotto {nome} è stato aperto a mano e la catena non lo vede, quindi {quante} finché non si "
                  "chiude a mano con `{c}`",
                  "batch {nome} was opened by hand and the chain does not see it, so {quante} until it is closed by "
                  "hand with `{c}`")
                .format(nome=nome, quante=quante,
                        c=F("uv run python tools/plaud/pl_giro.py --lotto <cartella del lotto> --da chiudi",
                            "uv run python tools/plaud/pl_giro.py --lotto <batch folder> --da chiudi"))
            )


def _giro_della_catena(a: argparse.Namespace) -> int:
    try:
        if a.da == "chiudi":
            return _catena_chiudi(a)
        avvisi: list[str] = []
        with L.blocco("pl_giro from the chain") as fd:
            rc = _catena_prepara(a, fd, avvisi)
        for x in avvisi:
            print(RIMANDATO, x)
        return rc
    except Occupato as e:
        print(e)
        print(RIMANDATO, F("giro di Plaud a mano in corso", "manual Plaud run in progress"))
        return 0
    except Rimandato as e:
        print(RIMANDATO, e)
        return 0
    except Fermo as e:
        print(f"fermo: {e}", file=sys.stderr)
        return 1


def piano_della_catena(a: argparse.Namespace) -> None:
    ""
    if a.da == "chiudi":
        lotto = lotto_da_chiudere()
        print(
            f"from the chain, close · test: {'no batch to close' if lotto is None else lotto}"
        )
        return
    lotto = lotto_aperto()
    if lotto is not None:
        print(f"from the chain, until ready · test: batch {lotto} is waiting for the readings, overview, signals and judgement are redone")
    else:
        print(f"from the chain, until ready · test: new batch {lotto_nuovo()} (if there are recordings to read)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            __doc__,
            "The run of a Plaud batch in a single command, in steps that restart from where they stopped.",
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--lotto",
        type=Path,
        help="the batch folder (the folder name is the batch name)",
    )
    ap.add_argument("--da", choices=PASSI, help="restarts from this step, redoing it from the beginning")
    ap.add_argument("--solo", choices=PASSI, help="does only this step")
    ap.add_argument("--fino", choices=PASSI, help="stops after this step")
    ap.add_argument("--prova", action="store_true", help="prints the plan and does not write")
    ap.add_argument(
        "--n", type=int, default=50, help="how many recordings, if the batch still has to be chosen (50)"
    )
    ap.add_argument(
        "--lettori", type=int, default=10, help="fra quanti lettori dividere i pacchetti (10)"
    )
    ap.add_argument(
        "--note", type=Path, help="le note a mano sulle persone (vedi pl_letture.py persone)"
    )
    ap.add_argument("--con-voci", action="store_true", help="«rigenera» also redoes the voices")
    ap.add_argument("--a-mac-tranquillo", action="store_true",
                    help="for the audio, if the memory budget has no room, pressure under 50%% is enough")
    ap.add_argument("--dalla-catena", action="store_true",
                    help="launched by a stage of the chain, with “--fino pronto” or with “--da chiudi”: the batch is "
                         "chosen on its own in plaud/lotti/, no download, no separate index; it postpones with exit 0")
    a = ap.parse_args(argv)
    if a.solo and (a.da or a.fino):
        ap.error("--solo goes without --da and without --fino")
    if a.dalla_catena:
        if a.lotto or a.solo:
            ap.error("--dalla-catena chooses the batch on its own: use it without --lotto and without --solo")
        if (a.fino, a.da) not in (("pronto", None), (None, "chiudi")):
            ap.error(
                "--dalla-catena goes with “--fino pronto” (before the models) or with “--da chiudi” (after)"
            )
        if a.prova:
            piano_della_catena(a)
            return 0
        return giro_della_catena(a)
    lotto = a.lotto.expanduser().resolve() if a.lotto else None
    try:
        s = leggi_stato(lotto)
        passi = da_fare(s, a.da, a.solo, a.fino)
        if a.prova:
            piano(lotto, s, passi, a)
            return 0
        if lotto is None:
            ap.error("--lotto FOLDER is needed (or --prova)")
        if not lotto.parent.is_dir():
            raise Fermo(f"the folder {lotto.parent} is not there")
        if not passi:
            tutti = all(a_posto(s, p) for p in PASSI)
            print(
                f"{lotto.name}: "
                + (
                    "the run is over, all the steps are done"
                    if tutti
                    else "nothing to do among these steps"
                )
            )
            return 0
        signal.signal(
            signal.SIGTERM, lambda *_: sys.exit(143)
        )
        with L.blocco(f"pl_giro {lotto.name}") as fd:
            s = leggi_stato(lotto)
            passi = da_fare(s, a.da, a.solo, a.fino)
            prima = (
                [p for p in PASSI[: PASSI.index(passi[0])] if not a_posto(s, p)] if passi else []
            )
            if prima and not a.solo:
                print("steps this round skips:", ", ".join(prima))
                for p in prima:
                    s["passi"][p] = {"stato": "saltato", "quando": adesso()}
            for p in passi:

                rifai = bool(a.solo or a.da)
                if serve_posto(p, a.con_voci):
                    with posto(f"pl_giro:{p}", a.a_mac_tranquillo) as lz:
                        if lz is None:
                            print(f"there is no room in memory for “{p}” right now, I am not starting. Run the same command again, or with "
                                  "--a-mac-tranquillo if the pressure is low", file=sys.stderr)
                            return EXIT_BUSY
                        rc = fai_passo(p, lotto, s, a, rifai, fd)
                else:
                    rc = fai_passo(p, lotto, s, a, rifai, fd)
                if rc:
                    return rc
        print(f"== fine {adesso()[11:19]}")
    except Occupato as e:
        print(e, file=sys.stderr)
        return EXIT_BUSY
    except Fermo as e:
        print(f"fermo: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
