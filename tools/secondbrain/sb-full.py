#!/usr/bin/env python3
"""Full run started from the SBK app: download every source in parallel lanes, then run the pipeline in ingest or complete mode, with logs in a run folder."""




















































from __future__ import annotations

import argparse
import importlib.util
import os
import re
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT =Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
for _p in (TOOLS, TOOLS / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import copia_ferma  # noqa: E402
import impostazioni_pipeline as IMP  # noqa: E402



if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sb_lingua import F  # noqa: E402



PY = copia_ferma.py_del_run()

RILETTURA = "tools/cross-source/xs-pipeline-run.py"

ORCHESTRATORE = TOOLS / "cross-source" / "xs-pipeline-run.py"



TETTO_S = {"ingest": 24 * 3600, "tutto": 36 * 3600}

# "l3_x (not chosen)" in the outcome line; older logs wrote the internal code, "l3_x (non_scelto)".
_RE_SALTO = re.compile(r"(\w+) \(([^)]+)\)")
_SOLO_NON_SCELTI = {"not chosen", "non_scelto"}


def _carica(nome: str, percorso: Path):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod



CORSIE = _carica("sb_corsie", Path(__file__).with_name("sb_corsie.py"))

RIPRESA = sys.modules.get("sb_ripresa") or _carica(
    "sb_ripresa", Path(__file__).with_name("sb_ripresa.py")
)


def _carica_giro():
    ""
    return CORSIE.carica_giro()





TENTATIVI_RILETTURA = 3


ATTESA_FRA_TENTATIVI_S = 60
ATTESA_DOPO_75_S = 120



FILE_SCHEDE_SPARITE = "schede-sparite.tsv"

SCHEDE_NEL_DIARIO = 20


def schede_sparite(L0R, cartella: Path) -> list[str]:
    ""






    esiti = cartella / "esiti.tsv"
    tar = getattr(L0R, "ULTIMA_COPIA", None)
    if tar is None:
        return []
    elenco = L0R.leggi_elenco(tar)
    if elenco is None:
        L0R._esito(
            esiti,
            "schede-sparite",
            "non controllate",
            f"la copia {tar.name} non ha l'elenco dei file",
        )
        return []
    radice = L0R.DATA_ROOT / "knowledge"
    entita = radice / "entities"

    def _e_scheda(rel: str) -> bool:
        return (
            rel.startswith("knowledge/entities/")
            and rel.endswith(".json")
            and "/.backup/" not in rel
        )

    nel_tar = {r.split("\t", 1)[0] for r in elenco.decode("utf-8").splitlines()}
    nel_tar = {r for r in nel_tar if _e_scheda(r)}
    adesso: set[str] = set()
    for dove, _dirs, files in os.walk(entita):
        for nome in files:
            rel = os.path.relpath(os.path.join(dove, nome), radice.parent)
            if _e_scheda(rel):
                adesso.add(rel)
    sparite = sorted(nel_tar - adesso)
    if not sparite:
        L0R._esito(esiti, "schede-sparite", "nessuna", f"rispetto a {tar.name}")
        return []
    ids = [Path(r).stem for r in sparite]
    file = cartella / FILE_SCHEDE_SPARITE
    file.write_text("".join(f"{Path(r).stem}\t{r}\n" for r in sparite), encoding="utf-8")
    nominate = " · ".join(ids[:SCHEDE_NEL_DIARIO]) + (" …" if len(ids) > SCHEDE_NEL_DIARIO else "")
    L0R._esito(
        esiti,
        "schede-sparite",
        f"{len(ids)} schede",
        nominate,
        f"elenco intero in {file.name}",
        f"to put one back: uv run python tools/util/sb-kb-ripara.py --entita <id> --da {tar} --apply",
    )
    return ids




GUARDIA_SPENTA = "guardia spenta"


def controlla_schede_sparite(L0R, cartella: Path) -> list[str]:
    ""



    try:
        return schede_sparite(L0R, cartella)

    except Exception as e:  # noqa: BLE001
        try:
            L0R._esito(
                cartella / "esiti.tsv",
                "schede-sparite",
                "non controllate",
                f"{GUARDIA_SPENTA}: {type(e).__name__}: {e}",
            )
        except Exception as e2:  # noqa: BLE001
            print(
                F(
                    f"schede sparite non controllate ({e}), riga del diario non scritta ({e2})",
                    f"vanished cards not checked ({e}), diary line not written ({e2})",
                ),
                file=sys.stderr,
            )
        return []


def _chiuso(log: Path, inizio: int) -> bool:
    ""





    testo = log.read_bytes()[inizio:].decode("utf-8", errors="replace")
    # The runner writes English; "Esito:/INCOMPLETA/spariti/saltati:/avvisi:" are older logs.
    esiti = [r for r in testo.splitlines() if "Outcome:" in r or "Esito:" in r]
    if not esiti:
        return False
    ultima = esiti[-1]
    if not any(x in ultima for x in ("INCOMPLETE", "INCOMPLETA")) or any(
        x in ultima for x in ("vanished", "spariti")
    ):
        return False
    chiave = next((x for x in ("skipped:", "saltati:") if x in ultima), None)
    if chiave is None:
        return True
    salti = ultima.split(chiave, 1)[1].split(", warnings:", 1)[0].split(", avvisi:", 1)[0]
    motivi = {motivo for _id, motivo in _RE_SALTO.findall(salti)}
    return bool(motivi) and motivi <= _SOLO_NON_SCELTI


def _una_volta(nome: str, cmd: list[str], timeout_s: int, cartella: Path, L0R) -> bool:
    ""
    log = cartella / "log" / f"{nome}.log"
    esiti = cartella / "esiti.tsv"
    t0 = time.time()
    inizio = log.stat().st_size if log.exists() else 0
    with log.open("a", encoding="utf-8") as f:
        f.write(L0R.tentativo_testa(1, cmd))
        f.flush()
        rc = L0R._lancia(cmd, f, timeout_s)
    nota = ""
    if rc == 2 and not _chiuso(log, inizio):
        nota = (
            "rc 2 but the outcome is not only warnings or unchosen steps (stages vanished or seriously skipped)"
        )
        if "(cancello_spesa)" in log.read_bytes()[inizio:].decode("utf-8", errors="replace"):

            nota = "paid steps stopped: before did not close everything"
    L0R._esito(esiti, nome, L0R.tentativo_campo(1), f"rc={rc}", f"{int(time.time() - t0)}s", nota)
    if rc == 2 and (ferme := L0R.fonti_non_chiuse(log, inizio)):
        L0R._esito(esiti, nome, "sources not closed", ferme)
    if rc in (0, 2) and not nota:
        return True
    L0R._esito(esiti, nome, "NOT CLOSED AFTER 1 ATTEMPT")
    return False


def _sa(opzione: str) -> bool:
    ""
    try:
        return opzione in ORCHESTRATORE.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def _senza(cmd: list[str], opzione: str) -> list[str]:
    ""
    out, salta = [], False
    for t in cmd:
        if salta:
            salta = False
            continue
        if t == opzione:
            salta = True
            continue
        out.append(t)
    return out


def _rileggi(modo: str, cmd: list[str], cartella: Path, L0R) -> tuple[bool, object]:
    ""












    import esito_rilettura as ER

    log = cartella / "log" / f"{modo}.log"
    file_esito = ER.percorso_accanto(log)
    copia_prima = log.with_name(f"{modo}.chiusi-da.json")
    esiti = cartella / "esiti.tsv"
    tetto = TETTO_S[modo]
    esito = None
    for tentativo in range(1, TENTATIVI_RILETTURA + 1):
        comando = list(cmd)
        if tentativo > 1:
            if esito is not None and esito.dal_file and _sa("--chiusi-da"):
                ER.scrivi(copia_prima, esito)
                comando = _senza(comando, "--riprendi-da") + ["--chiusi-da", str(copia_prima)]
                L0R._esito(esiti, modo, "ripresa", f"attempt.{tentativo} from the broken branches")
            else:
                try:
                    stadio = _ripresa_automatica(modo)(log)

                except Exception as e:  # noqa: BLE001
                    stadio = None
                    L0R._esito(esiti, modo, "ripresa non calcolata", f"{type(e).__name__}: {e}")
                if stadio:
                    comando = _senza(comando, "--riprendi-da") + ["--riprendi-da", stadio]
                    L0R._esito(esiti, modo, "ripresa", f"attempt.{tentativo} from {stadio}")
        t0 = time.time()
        if _sa("--scadenza"):
            scadenza = datetime.fromtimestamp(t0 + tetto).isoformat(timespec="seconds")
            comando += ["--scadenza", scadenza]
        inizio = log.stat().st_size if log.exists() else 0
        os.environ["SBK_ESITO_FILE"] = str(file_esito)
        try:
            with log.open("a", encoding="utf-8") as f:
                f.write(L0R.tentativo_testa(tentativo, comando))
                f.flush()
                rc = L0R._lancia(comando, f, tetto)
        finally:
            os.environ.pop("SBK_ESITO_FILE", None)
        esito = ER.del_tentativo(log, inizio, file_esito, non_prima_di=t0 - 1, modo=modo)
        chiusa = esito.chiuso() if esito is not None else rc == 0
        nota = ""
        if not chiusa and rc == 2:
            nota = (
                "rc 2 ma l'esito non e' solo avvisi o step che riprendono (stadi spariti o fermi)"
            )
            if esito is not None and any(s.motivo == "cancello_spesa" for s in esito.saltati):

                from titolare import T

                nota = F(
                    f"stadi coi modelli fermi: prima non ha chiuso tutto (decisione 21 {T.it.di})",
                    "model steps stopped: the run before did not close everything",
                )
        L0R._esito(
            esiti,
            modo,
            L0R.tentativo_campo(tentativo),
            f"rc={rc}",
            f"{int(time.time() - t0)}s",
            nota,
            ER.colonna(esito),
        )
        if esito is not None and esito.fonti_non_chiuse:
            L0R._esito(esiti, modo, "sources not closed", ER.elenco(esito.fonti_non_chiuse))
        if chiusa:
            return True, esito
        if esito is not None and (fermo := esito.precondizione_falsa):
            L0R._esito(esiti, modo, "precondizione falsa", fermo, "non si riprova")
            L0R._esito(esiti, modo, _non_chiuso_dopo(tentativo))
            return False, esito
        if esito is not None and esito.solo_cancello:





            perche = (
                ER.CANCELLO_PER_PERDITE
                if esito.cancello_per_perdite
                else "prima non ha chiuso tutto"
            )
            L0R._esito(esiti, modo, "cancello chiuso", perche, "non si riprova")
            L0R._esito(esiti, modo, _non_chiuso_dopo(tentativo))
            return False, esito
        if tentativo < TENTATIVI_RILETTURA:
            time.sleep(ATTESA_DOPO_75_S if rc == 75 else ATTESA_FRA_TENTATIVI_S)
    L0R._esito(esiti, modo, _non_chiuso_dopo(TENTATIVI_RILETTURA))
    return False, esito


def _campi_della_stima(modo: str) -> list[str]:
    ""


    try:
        import stima_run

        s = stima_run.stima_prima(modo)

    except Exception as e:  # noqa: BLE001
        return ["non calcolata", f"{type(e).__name__}: {e}"]
    campi = [f"{int(s.get('totale_s') or 0)}s"]
    if s.get("almeno"):
        campi.append("almeno")
    elif s.get("fine"):
        campi.append(f"fine {s['fine']}")
    return campi


def _non_chiuso_dopo(n: int) -> str:
    return f"NOT CLOSED AFTER {n} ATTEMPT{'' if n == 1 else 'S'}"


def _al_giro_dopo(esito) -> list[str]:
    ""

    if esito is None:
        return []
    campi = []
    if esito.fonti_non_chiuse:
        campi.append("fonti al giro dopo: " + ", ".join(esito.fonti_non_chiuse))

    step = list(dict.fromkeys([*esito.continua, *esito.fermati_prima_di_partire]))
    if step:
        campi.append("step al giro dopo: " + ", ".join(step))
    return campi


def _stadi_dopo_la_l1(modo: str) -> list[tuple[str, str]]:
    ""
    xpr = _carica("xs_pipeline_run_ripresa", ORCHESTRATORE)
    return [(p.id, p.nome) for p in xpr.perimetro(modo) if p.strato != "L1"]


def _ripresa_automatica(modo: str):
    ""





    def _stadio(log: Path) -> str | None:
        if not RIPRESA.orchestratore_sa_riprendere(ORCHESTRATORE):
            return None
        return RIPRESA.punto_di_ripresa(log, _stadi_dopo_la_l1(modo))

    return _stadio


def _in_ordine_di_catena(stadi: list[str]) -> list[str]:
    ""

    try:
        ordine = [sid for sid, _ in _stadi_dopo_la_l1("tutto")]

    except Exception:  # noqa: BLE001
        return list(stadi)
    return sorted(stadi, key=lambda s: ordine.index(s) if s in ordine else len(ordine))


def _ripartenza_impossibile(origine: Path, attesa: list[str]) -> tuple[int, str, str] | None:
    ""
    if not attesa:
        return (
            0,
            "nothing to redo",
            f"nel run {origine.name} nessuno step aspettava un abbonamento",
        )
    if not RIPRESA.orchestratore_sa_riprendere(ORCHESTRATORE):
        return 2, "NON LANCIATA", "la catena non sa ripartire da uno step (--riprendi-da)"
    return None


def main() -> int:


    ap = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    ap.add_argument(
        "--dir",
        type=Path,
        required=True,
        help=F("cartella del run: diario e log dei passi", "run folder: diary and step logs"),
    )
    ap.add_argument(
        "--modo",
        choices=("ingest", "tutto"),
        help=F(
            "tutto: il Full run, coi modelli sugli abbonamenti; ingest: la rilettura senza modelli",
            "tutto: the Full run, with the models on the subscriptions; ingest: the re-read without models",
        ),
    )
    ap.add_argument(
        "--solo-scarico",
        action="store_true",
        help=F(
            "solo lo scarico, senza copia del cervello e rilettura",
            "download only, without brain copy and re-read",
        ),
    )
    ap.add_argument(
        "--solo",
        default="",
        help=F(
            "con --solo-scarico: le fonti, id del registro separati da virgola",
            "with --solo-scarico: the sources, registry ids comma-separated",
        ),
    )
    # SBK pays the model steps with the installer's key: the complete full run needs the confirmation of the spend
    ap.add_argument("--consenti-spesa", action="store_true")
    ap.add_argument(
        "--in-fila",
        action="store_true",
        help=F("scarico uno alla volta, senza corsie", "download one at a time, without lanes"),
    )
    ap.add_argument(
        "--riprendi",
        type=Path,
        help=F(
            "cartella di un full run fermato o non chiuso: si saltano i passi dello scarico che aveva chiuso",
            "folder of a full run that was stopped or did not close: the download steps it had closed are skipped",
        ),
    )



    ap.add_argument(
        "--dopo-abbonamento",
        type=Path,
        help=F(
            "cartella di un full run i cui step coi modelli hanno aspettato un abbonamento: si riparte da loro, "
            "senza scarico",
            "folder of a full run whose model steps waited for a subscription: it restarts from them, "
            "without download",
        ),
    )
    args = ap.parse_args()
    if args.dopo_abbonamento and (
        args.modo != "tutto" or args.riprendi or args.solo_scarico or args.solo
    ):
        print(
            F(
                "⛔ --dopo-abbonamento vale solo con --modo tutto, senza --riprendi e senza scarico",
                "⛔ --dopo-abbonamento only works with --modo tutto, without --riprendi and without download",
            )
        )
        return 2
    if bool(args.modo) == args.solo_scarico:
        print(
            F(
                "⛔ serve --modo ingest|tutto oppure --solo-scarico, uno dei due",
                "⛔ use exactly one of --modo ingest|tutto and --solo-scarico",
            )
        )
        return 2
    if args.solo and not args.solo_scarico:
        print(
            F(
                "⛔ --solo vale solo con --solo-scarico: un full run scarica tutte le fonti",
                "⛔ --solo only applies with --solo-scarico: a full run downloads all sources",
            )
        )
        return 2
    if args.solo_scarico and args.riprendi:
        print(
            F(
                "⛔ uno scarico non si riprende: si rilancia, e i file già presi si saltano da soli",
                "⛔ a download can't be resumed: run it again, and files already fetched are skipped automatically",
            )
        )
        return 2
    if args.modo == "tutto" and not args.consenti_spesa:
        print(
            "⛔ the complete full run spends: needs --consenti-spesa (the app passes it after your confirmation)"
        )
        return 2

    L0R = _carica_giro()
    mancanti = L0R.controlla_copertura()
    if mancanti:
        print(
            F(
                f"⛔ sorgenti vive fuori dal giro e non dichiarate manuali: {', '.join(mancanti)}",
                f"⛔ live sources outside the run and not declared manual: {', '.join(mancanti)}",
            )
        )
        return 2


    signal.signal(signal.SIGTERM, lambda _s, _f: (_ for _ in ()).throw(KeyboardInterrupt()))

    cartella = args.dir


    piano = L0R.piano_in_vigore()
    if args.solo:
        solo = {s.strip() for s in args.solo.split(",") if s.strip()}
        ignote = solo - {p.sorgente for p in piano}
        if ignote:
            print(
                F(
                    f"⛔ fonti non nel giro: {', '.join(sorted(ignote))}",
                    f"⛔ sources not in the run: {', '.join(sorted(ignote))}",
                )
            )
            return 2
        piano = [p for p in piano if p.sorgente in solo]



    attesa: list[str] = []
    if args.dopo_abbonamento:
        piano = []
        attesa = _in_ordine_di_catena(RIPRESA.stadi_in_attesa(args.dopo_abbonamento))
    nomi = [p.nome for p in piano]
    vecchio = None
    if args.riprendi:


        vecchio = RIPRESA.leggi_giro(args.riprendi, nomi, args.modo)
        if not vecchio.trovato:
            print(
                F(
                    f"⛔ non trovo il diario del run da riprendere: {args.riprendi / 'esiti.tsv'}",
                    f"⛔ cannot find the diary of the run to resume: {args.riprendi / 'esiti.tsv'}",
                )
            )
            return 2
        if vecchio.forse_vivo():
            print(
                F(
                    f"⛔ il run da riprendere ha scritto {int(vecchio.ultimo_segno_s or 0)} s fa e non ha la riga di fine: "
                    "forse gira ancora. Fermalo, oppure riprova fra qualche minuto.",
                    f"⛔ the run to resume wrote {int(vecchio.ultimo_segno_s or 0)} s ago and has no end line: "
                    "maybe it is still running. Stop it, or try again in a few minutes.",
                )
            )
            return 75
    (cartella / "log").mkdir(parents=True, exist_ok=True)
    esiti = cartella / "esiti.tsv"
    riprende = [f"resumes {args.riprendi.name}"] if vecchio else []
    if args.dopo_abbonamento:
        riprende = [f"riparte {args.dopo_abbonamento.name} per l'abbonamento"]

    dopo = (
        L0R.DIARIO_SOLO_L0
        if args.solo_scarico
        else (L0R.DIARIO_POI_TUTTO if args.modo == "tutto" else L0R.DIARIO_POI_INGEST)
    )
    L0R._esito(esiti, L0R.DIARIO_INIZIO, f"{len(piano)} steps", dopo, *riprende)

    if riga_codice := copia_ferma.riga_del_diario():
        L0R._esito(esiti, "impostazioni", *riga_codice)
    if any(p.sorgente == "gdrive" for p in piano):
        L0R._esito(esiti, "impostazioni", "drive", IMP.frase("drive"))


    if avviso := IMP.avviso_del_file():
        L0R._esito(esiti, "impostazioni", "file", avviso)
    if not args.solo_scarico:
        L0R._esito(esiti, "impostazioni", "guardiano", IMP.frase("guardiano"))
        if args.modo == "tutto":

            L0R._esito(esiti, "impostazioni", "modelli", IMP.frase("modelli"))
        if not args.dopo_abbonamento:

            L0R._esito(esiti, "stima", *_campi_della_stima(args.modo))
    if not args.dopo_abbonamento:
        for sid, perche in L0R.MANUALI.items():
            L0R._esito(esiti, f"manuale:{sid}", "outside the run", perche)
    if args.modo == "tutto":
        L0R._esito(esiti, "spesa", "chosen steps", os.environ.get("SBK_SPESA_STADI", "all"))
    if args.dopo_abbonamento:
        fermo = _ripartenza_impossibile(args.dopo_abbonamento, attesa)
        if fermo is not None:
            L0R._esito(esiti, "ripartenza", *fermo[1:])
            L0R._esito(esiti, L0R.DIARIO_FINE, "not closed: " + ("none" if fermo[0] == 0 else "tutto"))
            print(F(f"diario: {esiti}", f"diary: {esiti}"))
            return fermo[0]
        L0R._esito(
            esiti,
            "ripartenza",
            f"reread from {attesa[0]}",
            "aspettavano un abbonamento: " + ", ".join(attesa),
        )

    da_fare = piano
    if vecchio:


        for p in piano:
            if p.nome in vecchio.chiusi:
                L0R._esito(
                    esiti,
                    p.nome,
                    L0R.DIARIO_RIPRESO,
                    f"closed in run {args.riprendi.name}, {vecchio.chiusi[p.nome]}",
                )
        da_fare = vecchio.da_rifare(piano)
        if not da_fare and vecchio.finale_chiuso:
            L0R._esito(
                esiti,
                "ripresa",
                "nothing to redo",
                f"run {args.riprendi.name} had closed everything",
            )
            L0R._esito(esiti, L0R.DIARIO_FINE, "not closed: none")
            print(F(f"diario: {esiti}", f"diary: {esiti}"))
            return 0

    non_chiusi: list[str] = []
    esito_finale = None
    try:
        if args.in_fila:
            L0R._esito(esiti, "corsie", "spente", "download one at a time (--in-fila)")
            for p in da_fare:
                RIPRESA.aspetta_se_in_pausa(cartella, p.nome, L0R._esito)
                if not L0R.esegui(p.nome, [*PY, *p.args], p.timeout_s, cartella):
                    non_chiusi.append(p.nome)
        elif da_fare:
            non_chiusi += CORSIE.scarica(
                L0R, cartella, da_fare, py=PY, cwd=ROOT, ammetti=CORSIE.ammetti_lease_o_pressione
            )
        if args.solo_scarico:
            L0R._esito(
                esiti,
                L0R.DIARIO_FINE,
                "not closed: " + (", ".join(non_chiusi) or "none"),
                *CORSIE.campi_fine_saltati(L0R, esiti),
            )
            RIPRESA.file_pausa(cartella).unlink(missing_ok=True)
            print(F(f"diario: {esiti}", f"diary: {esiti}"))
            return 1 if non_chiusi else 0

        RIPRESA.aspetta_se_in_pausa(cartella, "backup-kb", L0R._esito)

        with CORSIE.fonti_ferme(L0R, cartella):

            if not RIPRESA.copia_del_cervello(L0R, cartella):
                non_chiusi.append("backup-kb")
                L0R._esito(esiti, args.modo, "NOT LAUNCHED: KB backup failed")
            else:

                RIPRESA.aspetta_se_in_pausa(cartella, args.modo, L0R._esito)
                os.environ["SBK_L1_SEQUENZIALE"] = "1"
                rilettura = [*PY, RILETTURA, f"--{args.modo}"]
                if non_chiusi:


                    rilettura += ["--scarico-non-chiuso", ",".join(non_chiusi)]


                if (
                    vecchio
                    and not da_fare
                    and vecchio.modo == args.modo
                    and not vecchio.finale_chiuso
                    and RIPRESA.orchestratore_sa_riprendere(ORCHESTRATORE)
                ):
                    stadio = RIPRESA.punto_di_ripresa(
                        args.riprendi / "log" / f"{args.modo}.log", _stadi_dopo_la_l1(args.modo)
                    )
                    if stadio:
                        rilettura += ["--riprendi-da", stadio]
                        L0R._esito(esiti, "ripresa", f"reread from {stadio}", "L1 had closed")
                if attesa:


                    rilettura += ["--riprendi-da", attesa[0]]

                if args.modo == "tutto":
                    # SBK pays the model steps with the installer's key: one attempt, with the confirmation
                    ok = _una_volta(
                        "tutto", [*rilettura, "--consenti-spesa"], TETTO_S["tutto"], cartella, L0R
                    )
                else:
                    ok, esito_finale = _rileggi(args.modo, rilettura, cartella, L0R)
                if not ok:
                    non_chiusi.append(args.modo)


                controlla_schede_sparite(L0R, cartella)
    except KeyboardInterrupt:

        signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)


        giro = RIPRESA.leggi_giro(cartella, nomi, args.modo)
        rimasti = giro.non_chiusi(nomi, args.modo)
        L0R._esito(
            esiti,
            L0R.DIARIO_FINE,
            L0R.DIARIO_FERMATO,
            "not closed: " + (", ".join(rimasti) or "none"),
        )

        RIPRESA.file_pausa(cartella).unlink(missing_ok=True)
        print(F(f"diario: {esiti}", f"diary: {esiti}"))
        return 130

    L0R._esito(
        esiti,
        L0R.DIARIO_FINE,
        "not closed: " + (", ".join(non_chiusi) or "none"),
        *_al_giro_dopo(esito_finale),

        *CORSIE.campi_fine_saltati(L0R, esiti),
    )
    RIPRESA.file_pausa(cartella).unlink(missing_ok=True)
    print(F(f"diario: {esiti}", f"diary: {esiti}"))
    return 1 if non_chiusi else 0


if __name__ == "__main__":


    copia_ferma.rilancia(__file__, sys.argv[1:])
    sys.exit(main())
