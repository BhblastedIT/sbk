#!/usr/bin/env python3
""




































from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]



if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sb_lingua import F  # noqa: E402

SORGENTI = RADICE / "tools" / "secondbrain" / "app" / "Sources" / "SecondBrain"


SCENE_SOLO_DA_SOLE = {"19"}




TETTO_GIRO_S = 1800

TETTO_MISURA_S = 900


SOGLIE_220 = {"dettaglio": 503, "senza": 824, "stretta": 503, "foglietti": 559}
SOGLIE_280 = {"dettaglio": 443, "senza": 764, "stretta": 443, "foglietti": 499}


SOGLIE_FISSE = {"colonna": 340}

RIGHE_ATTESE = ("generale", "pagine", "pagine-colonna")


PAGINE_DEL_DETTAGLIO = {"panoramica", "fonti", "pipeline", "ricerca"}

PAGINE_SENZA_DETTAGLIO = {
    "run",
    "spesa",
    "regole",
    "strumenti",
    "posta",
    "firme",
    "pagine",
    "registrazioni",
    "plaud",

    "generale",
}

PEZZI_DI_PIPELINE = ("fase-", "stadio-")
PEZZI_DI_RUN = {"scheda-run", "passi", "registro", "da-fuori", "passi-da-fuori", "recenti"}


@dataclass(frozen=True)
class Giro:
    ""

    larghezza: int
    pannello: str
    lingua: str
    scene: tuple[str, ...]
    barra: int | None = None

    @property
    def cartella(self) -> str:
        nome = f"{self.larghezza}-pannello{self.pannello}-{self.lingua}"
        return nome + (f"-barra{self.barra}" if self.barra else "")


@dataclass
class Esito:
    giro: Giro
    codice: int
    mancanti: list[str] = field(default_factory=list)
    attesi: int = 0





def scene_dal_sorgente(testo: str) -> list[str]:
    ""
    return re.findall(r'Scena\(nome:\s*"([^"]+)"', testo)


def fogli_dal_sorgente(testo: str) -> list[str]:
    ""
    return re.findall(r'"(\d+-foglio-[^"]+)"', testo)


def numero(nome: str) -> str:
    return nome.split("-", 1)[0]


def numeri_doppi(nomi: list[str]) -> list[str]:
    ""
    conti = Counter(numero(n) for n in nomi)
    return sorted((n for n, c in conti.items() if c > 1), key=lambda n: (len(n), n))


def blocchi_delle_scene(testo: str) -> dict[str, str]:
    ""
    pezzi = re.split(r'(?=Scena\(nome:\s*")', testo)
    blocchi: dict[str, str] = {}
    for p in pezzi[1:]:
        m = re.match(r'Scena\(nome:\s*"([^"]+)"', p)
        if m:
            fine = p.find("\n        ]")
            blocchi[m.group(1)] = p if fine < 0 else p[:fine]
    return blocchi


def sezioni_delle_scene(testo: str) -> dict[str, set[str]]:
    ""
    fuori: dict[str, set[str]] = {}
    for nome, corpo in blocchi_delle_scene(testo).items():
        sezioni = set(re.findall(r"\.sezione\s*=\s*\.(\w+)", corpo))
        sezioni |= set(re.findall(r"vaiA\(\s*\.(\w+)\s*\)", corpo))

        if re.search(r'\.ricerca\s*=\s*(?:L\.l\(\s*)?"[^"]+"', corpo):
            sezioni.add("ricerca")
        fuori[nome] = sezioni
    return fuori


def voci_della_barra(finestra: str) -> list[str]:
    ""

    c = re.search(r"static let cima:\s*\[Sezione\]\s*=\s*\[([^\]]*)\]", finestra)
    cima = re.findall(r"\.(\w+)", c.group(1)) if c else ["cose"]
    m = re.search(r"static let parti:\s*\[\[Sezione\]\]\s*=\s*\[(.*?)\n\s*\]", finestra, re.S)
    if not m:
        return cima
    return [*cima, *re.findall(r"\.(\w+)", m.group(1))]









def sorgenti_delle_estensioni() -> str:
    ""
    file = sorted(p for p in SORGENTI.rglob("*.swift") if p.parent != SORGENTI)
    return "\n".join(p.read_text() for p in file)


def scene_delle_estensioni(testo: str) -> list[tuple[str, str]]:
    ""
    return re.findall(r'ScenaDiEstensione\(\s*nome:\s*"([^"]+)",\s*dopo:\s*"([^"]+)"', testo)


def con_le_scene_delle_estensioni(scene: list[str], aggiunte: list[tuple[str, str]]) -> list[str]:
    ""

    fuori = list(scene)
    resto = [(n, d) for n, d in aggiunte if n not in fuori]
    while resto:
        messe = [(n, d) for n, d in resto if d in fuori]
        if not messe:
            fuori += [n for n, _d in resto]
            break
        for n, d in messe:
            fuori.insert(fuori.index(d) + 1, n)
        resto = [x for x in resto if x not in messe]
    return fuori


def sezioni_delle_scene_di_estensione(testo: str) -> dict[str, set[str]]:
    ""
    fuori: dict[str, set[str]] = {}
    for p in re.split(r"(?=ScenaDiEstensione\(\s*nome:\s*\")", testo)[1:]:
        m = re.match(r'ScenaDiEstensione\(\s*nome:\s*"([^"]+)"', p)
        if not m:
            continue

        fine = re.search(r"\n[ \t]*\][ \t]*\n", p)
        p = p[: fine.start()] if fine else p
        sezioni = set(re.findall(r"\.sezione\s*=\s*\.(\w+)", p))
        sezioni |= set(re.findall(r"vaiA\(\s*\.(\w+)\s*\)", p))
        fuori[m.group(1)] = sezioni
    return fuori


def con_le_voci_delle_estensioni(voci: list[str], testo: str) -> list[str]:
    ""
    fuori = list(voci)
    for p in re.split(r"(?=SchedaSezione\()", testo)[1:]:
        sezione = re.search(r"sezione:\s*\.(\w+)", p)
        posto = re.search(r"barra:\s*PostoInBarra\(\s*parte:\s*\d+\s*,\s*prima:\s*\.(\w+)", p)
        if not sezione or not posto or sezione.group(1) in fuori:
            continue
        prima = posto.group(1)
        fuori.insert(fuori.index(prima) if prima in fuori else len(fuori), sezione.group(1))
    return fuori


def foglietti_di_data(store: str) -> list[str]:
    ""
    m = re.search(r"static let motore:\s*\[Sezione\]\s*=\s*\[([^\]]*)\]", store)
    return re.findall(r"\.(\w+)", m.group(1)) if m else []


def copertura(
    sezioni: dict[str, set[str]], voci: list[str], foglietti: list[str]
) -> dict[str, list[str]]:
    ""

    fuori: dict[str, list[str]] = {}
    for v in voci:
        chiavi = {v} | (set(foglietti) if v == "dati" else set())
        fuori[f"barra:{v}"] = [n for n, s in sezioni.items() if s & chiavi]
    for f in foglietti:
        fuori[f"foglietto:{f}"] = [n for n, s in sezioni.items() if f in s]
    return fuori




PANNELLI_IMPOSTAZIONI = {
    "cose": "32-impostazioni",
    "inspiration": "35-impostazioni-inspiration",
    "avanzate": "42-impostazioni-avanzate",
    "generali": "44-impostazioni-generali",
}


def copertura_impostazioni(scene: list[str]) -> dict[str, list[str]]:
    ""
    return {
        f"impostazioni:{k}": [s for s in scene if s == v] for k, v in PANNELLI_IMPOSTAZIONI.items()
    }


def scrivi_copertura(cop: dict[str, list[str]]) -> str:
    return "".join(f"{k}\t{', '.join(v) if v else F('MANCA', 'MISSING')}\n" for k, v in cop.items())





def matrice(
    scene: list[str], larghezze: list[int], pannelli: list[str], lingue: list[str]
) -> list[Giro]:
    ""
    return [Giro(w, p, lg, tuple(scene)) for w in larghezze for p in pannelli for lg in lingue]


def file_attesi(giro: Giro) -> list[str]:
    ""
    return [f"{giro.cartella}/{s}-{a}.png" for s in giro.scene for a in ("scuro", "chiaro")]


def mancanti(cartella: Path, giro: Giro) -> list[str]:
    fuori = []
    for rel in file_attesi(giro):
        f = cartella / rel
        if not f.is_file() or f.stat().st_size == 0:
            fuori.append(rel)
    return fuori


def ambiente_del_giro(giro: Giro, selezione: str | None) -> dict[str, str]:
    env = {
        "SB_SCENE": ",".join(giro.scene),
        "SB_LARGHEZZA": str(giro.larghezza),
        "SB_ISPETTORE": giro.pannello,
        "SB_LINGUA": giro.lingua,
    }
    if giro.pannello == "1" and selezione:
        env["SB_SELEZIONE"] = selezione
    if giro.barra:
        env["SB_BARRA_LATERALE"] = str(giro.barra)
    return env


def ambiente_del_banco(stato: Path | None, lingua: str) -> dict[str, str]:
    ""


    if not stato:
        return {}
    import json  # noqa: PLC0415

    try:
        d = json.loads(Path(str(stato).replace("{lingua}", lingua)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    amb = d.get("banco_ambiente") if isinstance(d, dict) else None
    if not isinstance(amb, dict):
        return {}
    return {str(k): str(v) for k, v in amb.items() if isinstance(v, str | int)}




def _sigla() -> str:
    ""
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "sb_nome_app", RADICE / "tools" / "secondbrain" / "sb_nome_app.py"
        )
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return str(modulo.SIGLA)

    except Exception:  # noqa: BLE001
        return "SB"





PREFISSO_BANCO = f"/private/tmp/{_sigla().lower()}-banco-"


def crea_cartelle_del_banco(amb: dict[str, str]) -> list[str]:
    ""


    import os  # noqa: PLC0415

    fatte = []
    for v in amb.values():
        if not v.startswith(PREFISSO_BANCO) or os.path.normpath(v) != v.rstrip("/"):
            continue
        p = Path(v)
        if p.suffix or p.exists():
            continue
        try:
            p.mkdir(parents=True, exist_ok=True)
        except OSError:
            continue
        fatte.append(v)
    return fatte


def comando(
    binario: Path, uscita: Path, stato: Path | None, radice: Path, lingua: str = ""
) -> list[str]:
    ""

    cmd = [str(binario), "--istantanea", str(uscita)]
    if stato:
        cmd += ["--stato", str(stato).replace("{lingua}", lingua)]

    return [*cmd, "-radice", str(radice)]





def leggi_misure(testo: str) -> dict[str, int]:
    ""
    fuori: dict[str, int] = {}
    for riga in testo.splitlines():
        m = re.fullmatch(r"([A-Za-z0-9_\-]+)\t(\d+)", riga.strip())
        if m:
            fuori[m.group(1)] = int(m.group(2))
    return fuori


def classe(nome: str) -> str | None:
    ""
    if nome in PAGINE_DEL_DETTAGLIO or nome.startswith(PEZZI_DI_PIPELINE):
        return "dettaglio"
    if nome in PAGINE_SENZA_DETTAGLIO or nome in PEZZI_DI_RUN or nome == "modelli-testa":
        return "senza"

    if nome.startswith(("modelli-riga-", "modelli-stretta-")):
        return "stretta"
    if nome == "foglietti":
        return "foglietti"
    if nome == "pagine-colonna":
        return "colonna"
    return None


def controlla(misure: dict[str, int], soglie: dict[str, int] = SOGLIE_220) -> list[str]:
    ""
    fuori = []
    for nome, w in misure.items():
        c = classe(nome)
        limite = soglie.get(c, SOGLIE_FISSE.get(c)) if c else None
        if limite is not None and w > limite:
            fuori.append(F(f"{nome} {w} oltre {limite} ({c})", f"{nome} {w} over {limite} ({c})"))
    return fuori


def righe_mancanti(misure: dict[str, int]) -> list[str]:
    ""
    return [n for n in RIGHE_ATTESE if n not in misure]


def pagine_cieche(misure: dict[str, int]) -> list[str]:
    ""
    pagine = PAGINE_DEL_DETTAGLIO | PAGINE_SENZA_DETTAGLIO
    return sorted(n for n, w in misure.items() if n in pagine and w == 380)



LARGHEZZA_PROVA_SFORO = 900


def misura_cieca(misure: dict[str, int]) -> str | None:
    ""

    w = misure.get("prova-sforo")
    if w is None:
        return F(
            "misura cieca: manca la riga prova-sforo",
            "blind measurement: the prova-sforo row is missing",
        )
    if w < LARGHEZZA_PROVA_SFORO:
        return F(
            f"misura cieca: la pagina di prova larga {LARGHEZZA_PROVA_SFORO} risponde {w}",
            f"blind measurement: the {LARGHEZZA_PROVA_SFORO}-point-wide test page reports {w}",
        )
    return None





def memoria_ferma() -> str | None:
    ""
    sys.path.insert(0, str(RADICE / "tools"))
    import sbk_resources as r  # noqa: PLC0415

    p = r.pressure()
    livello = r.level_for(p.seg_ratio)
    return livello if livello in ("G3-cedere", "G4-terminare") else None





def esegui(cmd: list[str], env_in_piu: dict[str, str], tetto: int) -> tuple[int, str, str]:
    env = {**os.environ, **env_in_piu}
    try:
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=tetto, check=False)
    except subprocess.TimeoutExpired:
        return 124, "", F(f"scaduto dopo {tetto} s", f"timed out after {tetto} s")
    return r.returncode, r.stdout, r.stderr


def scene_scelte(arg: str | None, tutte: list[str]) -> list[str]:
    if arg:
        voluti = [x.strip() for x in arg.split(",") if x.strip()]
        return [s for s in tutte if numero(s) in voluti or s in voluti]
    return [s for s in tutte if numero(s) not in SCENE_SOLO_DA_SOLE]


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0912, PLR0915
    ap = argparse.ArgumentParser(
        description=F(
            f"La matrice delle istantanee di {_sigla()} (si lancia a mano)",
            f"The snapshot matrix of {_sigla()} (launched by hand)",
        )
    )
    ap.add_argument(
        "--binario",
        type=Path,
        required=True,
        help=F(
            "il binario SecondBrain della copia da fotografare",
            "the SecondBrain binary of the copy to photograph",
        ),
    )
    ap.add_argument(
        "--cartella",
        type=Path,
        required=True,
        help=F(
            "dove vanno foto, misure, copertura e diario dei giri; fuori dal repo",
            "where photos, measurements, coverage and the diary of the rounds go; outside the repo",
        ),
    )
    ap.add_argument(
        "--stato",
        type=Path,
        help=F(
            "il file dello stato da mostrare ({lingua} diventa la lingua del giro); senza, il binario chiede lo "
            "stato al motore della copia in sola lettura",
            "the state file to show ({lingua} becomes the language of the round); without it, the binary asks the "
            "engine of the copy for the state, read-only",
        ),
    )
    ap.add_argument(
        "--radice",
        type=Path,
        default=RADICE,
        help=F(
            "la radice del repo del motore che il binario usa (di partenza, quella di questo file)",
            "the root of the engine repo the binary uses (by default, the one of this file)",
        ),
    )
    ap.add_argument(
        "--scene",
        help=F(
            "numeri o nomi delle scene separati da virgola; senza, tutte tranne quelle che si fanno solo da sole",
            "scene numbers or names separated by commas; without it, all except the ones that run only on their own",
        ),
    )
    ap.add_argument(
        "--larghezze",
        default="1100,1250",
        help=F("le larghezze della finestra, in punti", "the window widths, in points"),
    )
    ap.add_argument(
        "--pannello",
        default="0,1",
        help=F("pannello di destra chiuso (0) e aperto (1)", "right panel closed (0) and open (1)"),
    )
    ap.add_argument(
        "--lingue", default="it,en", help=F("le lingue dei giri", "the languages of the rounds")
    )
    ap.add_argument(
        "--selezione",
        default="stadio:l0_download",
        help=F(
            "che cosa mostra il pannello di destra quando e' aperto",
            "what the right panel shows when it is open",
        ),
    )
    ap.add_argument(
        "--soglie",
        action="store_true",
        help=F(
            "una larghezza minima sopra la sua soglia, o la misura cieca, fanno uscire 1",
            "a minimum width above its threshold, or the blind measurement, make it exit 1",
        ),
    )
    ap.add_argument(
        "--senza-misura",
        action="store_true",
        help=F(
            "solo le foto, senza la misura delle larghezze",
            "only the photos, without measuring the widths",
        ),
    )
    ap.add_argument(
        "--peggiore",
        action="store_true",
        help=F(
            "un giro in più nel caso peggiore: 1100 punti, pannello aperto, inglese, barra laterale a 280",
            "one more round in the worst case: 1100 points, panel open, English, sidebar at 280",
        ),
    )
    ap.add_argument(
        "--confronto",
        action="store_true",
        help=F(
            "un giro in più per lingua a 1512 punti col pannello chiuso",
            "one more round per language at 1512 points with the panel closed",
        ),
    )


    ap.add_argument(
        "--fogli",
        action="store_true",
        help=F(
            "anche i fogli del banco, oltre alle scene", "also the bench sheets, besides the scenes"
        ),
    )
    a = ap.parse_args(argv)

    if not a.binario.is_file():
        print(
            F(f"il binario non c'è: {a.binario}", f"the binary is not there: {a.binario}"),
            file=sys.stderr,
        )
        return 2
    cartella = a.cartella.resolve()
    if cartella == RADICE or RADICE in cartella.parents:
        print(
            F(
                "la cartella delle foto sta fuori dal repo",
                "the photo folder must be outside the repo",
            ),
            file=sys.stderr,
        )
        return 2
    cartella.mkdir(parents=True, exist_ok=True)

    main_swift = (SORGENTI / "main.swift").read_text()
    estensioni = sorgenti_delle_estensioni()
    tutte = con_le_scene_delle_estensioni(
        scene_dal_sorgente(main_swift), scene_delle_estensioni(estensioni)
    )
    doppi = numeri_doppi(tutte + fogli_dal_sorgente(main_swift))
    if doppi:
        print(
            F(
                f"numeri di scena usati due volte: {', '.join(doppi)}",
                f"scene numbers used twice: {', '.join(doppi)}",
            ),
            file=sys.stderr,
        )
        return 1
    scene = scene_scelte(a.scene, tutte)
    if a.fogli:
        voluti = {x.strip() for x in (a.scene or "").split(",") if x.strip()}
        fogli = list(dict.fromkeys(fogli_dal_sorgente(main_swift)))
        scene += [f for f in fogli if not voluti or numero(f) in voluti or f in voluti]
    if not scene:
        print(F("nessuna scena scelta", "no scene chosen"), file=sys.stderr)
        return 2

    sezioni = sezioni_delle_scene(main_swift)
    sezioni.update(sezioni_delle_scene_di_estensione(estensioni))
    cop = copertura(
        {s: sezioni.get(s, set()) for s in scene},
        con_le_voci_delle_estensioni(
            voci_della_barra((SORGENTI / "Finestra.swift").read_text()), estensioni
        ),
        foglietti_di_data((SORGENTI / "Store.swift").read_text()),
    )
    cop.update(copertura_impostazioni(scene))
    (cartella / "copertura.txt").write_text(scrivi_copertura(cop))
    senza = [k for k, v in cop.items() if not v]

    larghezze = [int(x) for x in a.larghezze.split(",")]
    giri = matrice(scene, larghezze, a.pannello.split(","), a.lingue.split(","))
    if a.peggiore:
        giri.append(Giro(1100, "1", "en", tuple(scene), barra=280))
    if a.confronto:
        giri += [Giro(1512, "0", lg, tuple(scene)) for lg in a.lingue.split(",")]

    diario = []
    esiti: list[Esito] = []
    for g in giri:
        livello = memoria_ferma()
        if livello:
            print(
                F(
                    f"memoria a {livello}: mi fermo prima del giro {g.cartella}, si riprova dopo",
                    f"memory at {livello}: stopping before round {g.cartella}, try again later",
                ),
                file=sys.stderr,
            )
            return 75
        uscita = cartella / g.cartella
        banco = ambiente_del_banco(a.stato, g.lingua)
        crea_cartelle_del_banco(banco)
        rc, _out, err = esegui(
            comando(a.binario, uscita, a.stato, a.radice, g.lingua),
            {**banco, **ambiente_del_giro(g, a.selezione)},
            TETTO_GIRO_S,
        )
        e = Esito(g, rc, mancanti(cartella, g), len(file_attesi(g)))
        esiti.append(e)
        riga = F(
            f"{g.cartella}\tuscita {rc}\t{e.attesi - len(e.mancanti)} di {e.attesi} file",
            f"{g.cartella}\texit {rc}\t{e.attesi - len(e.mancanti)} of {e.attesi} files",
        )
        print(riga, flush=True)
        diario.append(riga + "".join(F(f"\n  manca {m}", f"\n  missing {m}") for m in e.mancanti))
        if rc != 0:
            diario.append(
                "  " + err.strip().splitlines()[-1]
                if err.strip()
                else F("  (niente sullo standard error)", "  (nothing on standard error)")
            )

    oltre: list[str] = []
    guaste: list[str] = []
    if not a.senza_misura:
        for lg in a.lingue.split(","):
            if memoria_ferma():
                print(
                    F(
                        "memoria alta: la misura non parte, si riprova dopo",
                        "memory high: the measure does not start, try again later",
                    ),
                    file=sys.stderr,
                )
                return 75
            banco = ambiente_del_banco(a.stato, lg)
            crea_cartelle_del_banco(banco)
            rc, _out, err = esegui(
                comando(a.binario, cartella / f"misura-{lg}", a.stato, a.radice, lg),
                {**banco, "SB_MISURA": "1", "SB_LINGUA": lg},
                TETTO_MISURA_S,
            )
            (cartella / f"misure-{lg}.txt").write_text(err)
            mis = leggi_misure(err)
            if rc != 0 or not mis:
                guaste.append(
                    F(
                        f"misura {lg}: uscita {rc}, {len(mis)} righe",
                        f"measure {lg}: exit {rc}, {len(mis)} rows",
                    )
                )
                continue
            cieca = misura_cieca(mis)
            if cieca and a.soglie:
                guaste.append(f"{lg} {cieca}")
            elif cieca:
                print(f"{lg} {cieca}")

            for r in righe_mancanti(mis):
                print(
                    F(
                        f"{lg}: manca la riga {r}, quella pagina non ha soglia",
                        f"{lg}: the row {r} is missing, that page has no threshold",
                    )
                )
            for r in controlla(mis):
                oltre.append(f"{lg} {r}")
            for r in controlla(mis, SOGLIE_280):
                print(F(f"{lg} con la barra a 280: {r}", f"{lg} with the sidebar at 280: {r}"))
            ciechi = pagine_cieche(mis)
            if ciechi:
                print(
                    F(
                        f"{lg}: {len(ciechi)} pagine rispondono 380, la misura non le vede ({', '.join(ciechi)})",
                        f"{lg}: {len(ciechi)} pages answer 380, the measure does not see them ({', '.join(ciechi)})",
                    )
                )

    giri_ok = sum(1 for e in esiti if e.codice == 0)
    file_ok = sum(e.attesi - len(e.mancanti) for e in esiti)
    file_tot = sum(e.attesi for e in esiti)
    for r in guaste:
        print(F(f"GUASTA {r}", f"BROKEN {r}"))
    for r in oltre:
        print(F(f"OLTRE {r}", f"OVER {r}"))
    if senza:
        print(
            F(
                f"copertura: {len(senza)} voci senza scena ({', '.join(senza)})",
                f"coverage: {len(senza)} entries without a scene ({', '.join(senza)})",
            )
        )
    fine = F(
        f"{giri_ok} di {len(esiti)} giri, {file_ok} di {file_tot} file",
        f"{giri_ok} of {len(esiti)} rounds, {file_ok} of {file_tot} files",
    )
    print(fine)
    (cartella / "giri.txt").write_text(
        "\n".join(
            [
                *diario,
                *(F(f"GUASTA {r}", f"BROKEN {r}") for r in guaste),
                *(F(f"OLTRE {r}", f"OVER {r}") for r in oltre),
                fine,
            ]
        )
        + "\n"
    )
    verde = (
        giri_ok == len(esiti) and file_ok == file_tot and not guaste and (not a.soglie or not oltre)
    )
    return 0 if verde else 1


if __name__ == "__main__":
    sys.exit(main())
