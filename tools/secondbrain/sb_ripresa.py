#!/usr/bin/env python3
""






























from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path



if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sb_lingua import Coppie, L, scegli  # noqa: E402


if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parents[1]))
import diario_giro  # noqa: E402



PAUSA_OGNI_S = 2.0


VIVO_SE_SEGNO_ENTRO_S = 15 * 60


def file_pausa(cartella: Path, run_id: str | None = None) -> Path:
    ""



    rid = run_id if run_id is not None else os.environ.get("SBK_RUN_ID", "")
    return cartella / (f"{rid}.pausa" if rid else "pausa")


def aspetta_se_in_pausa(
    cartella: Path,
    prima_di: str,
    scrivi: Callable[..., None],
    *,
    stop=None,
    ogni_s: float | None = None,
) -> bool:
    ""





    f = file_pausa(cartella)
    if not f.exists():
        return False
    ogni_s = PAUSA_OGNI_S if ogni_s is None else ogni_s
    esiti = cartella / "esiti.tsv"
    t0 = time.time()
    scrivi(esiti, "PAUSA", "paused", f"before {prima_di}")
    while f.exists():
        if stop is not None:
            if stop.wait(ogni_s):
                return True
        else:
            time.sleep(ogni_s)
    scrivi(esiti, "PAUSA", "resumed", f"before {prima_di}", f"{int(time.time() - t0)}s")
    return False





SUFFISSO_INTERROTTA = ".interrotta"


def copia_del_cervello(L0R, cartella: Path, copie: Path | None = None) -> bool:
    """Run L0R.backup_kb; if it is interrupted, mark what it left in the copies folder.

    The copies folder is L0R.COPIE_KB (<data root>/backups-knowledge) unless `copie` is given.
    """
    copie = copie or L0R.COPIE_KB

    suffisso_elenco = getattr(L0R, "SUFFISSO_ELENCO", "")
    interrotto = getattr(L0R, "DIARIO_INTERROTTO", "INTERRUPTED")
    t0 = time.time()
    try:
        return L0R.backup_kb(cartella)
    except BaseException:
        esiti = cartella / "esiti.tsv"
        trovate = (
            [*copie.glob("knowledge-*.tar.gz.parziale"), *copie.glob("knowledge-*.tar.gz")]
            if copie.exists()
            else []
        )
        for f in trovate:
            try:
                nuova = f.stat().st_mtime >= t0 - 1
            except OSError:
                continue
            if not nuova:
                continue
            if f.name.endswith(".parziale"):


                L0R._esito(esiti, "backup-kb", interrotto, f"half copy left in {f.name}")
            elif _copia_intera(f):

                L0R._esito(esiti, "backup-kb", "stopped after the copy", f"{f.name} whole")
            else:
                f.rename(f.with_name(f.name + SUFFISSO_INTERROTTA))
                L0R._esito(esiti, "backup-kb", interrotto, f.name + SUFFISSO_INTERROTTA)


                if suffisso_elenco:
                    elenco = f.with_name(f.name + suffisso_elenco)
                    if elenco.exists():
                        elenco.rename(f.with_name(f.name + SUFFISSO_INTERROTTA + suffisso_elenco))
        parziali = (
            copie.glob(f"knowledge-*.tar.gz{suffisso_elenco}.parziale")
            if suffisso_elenco and copie.exists()
            else []
        )
        for e in parziali:
            try:
                if e.stat().st_mtime >= t0 - 1:


                    L0R._esito(esiti, "backup-kb", "elenco a metà", e.name)
            except OSError:
                continue
        raise


def _copia_intera(f: Path) -> bool:
    ""
    try:
        return (
            subprocess.run(["gzip", "-t", str(f)], capture_output=True, timeout=300).returncode == 0
        )
    except (OSError, subprocess.SubprocessError):
        return False





def _blocco(diario: Path) -> list[list[str]]:
    ""

    try:
        righe = diario.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    campi = [r.split("\t") for r in righe if r.strip()]
    inizi = [i for i, c in enumerate(campi) if len(c) > 1 and c[1].startswith(diario_giro.INIZI)]
    return campi[inizi[-1] :] if inizi else campi


def _passo_chiuso(c: list[str], nome: str) -> bool:
    ""
    if len(c) < 3 or c[1] != nome:
        return False
    if c[2] in diario_giro.RIPRESI:
        return True
    return c[2].startswith(diario_giro.TENTATIVI) and len(c) > 3 and c[3] == "rc=0"


def _finale_chiuso(c: list[str], finale: str) -> bool:
    ""


    import sys

    tools = str(Path(__file__).resolve().parents[1])
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import esito_rilettura

    return esito_rilettura.riga_chiusa(c, finale)


def _cancello_per_perdite() -> str:
    ""

    import sys

    tools = str(Path(__file__).resolve().parents[1])
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import esito_rilettura

    return esito_rilettura.CANCELLO_PER_PERDITE


@dataclass
class Giro:
    ""

    cartella: Path
    trovato: bool = False
    testa: list[str] = field(default_factory=list)
    modo: str | None = None
    spesa: str | None = None

    chiusi: dict[str, str] = field(default_factory=dict)
    backup_chiuso: bool = False
    finale_chiuso: bool = False



    modelli_al_giro_dopo: bool = False
    fine: list[str] | None = None

    ultimo_segno_s: float | None = None

    @property
    def fermato(self) -> bool:
        return bool(self.fine) and len(self.fine) > 2 and self.fine[2] in diario_giro.FERMATI

    @property
    def senza_fine(self) -> bool:
        return self.fine is None

    def forse_vivo(self) -> bool:
        return self.senza_fine and (self.ultimo_segno_s or 0) < VIVO_SE_SEGNO_ENTRO_S

    def da_rifare(self, piano: Iterable) -> list:
        return [p for p in piano if p.nome not in self.chiusi]

    def non_chiusi(self, nomi: Iterable[str], finale: str | None) -> list[str]:
        ""
        fuori = [n for n in nomi if n not in self.chiusi]
        if finale:
            if not self.backup_chiuso and not self.finale_chiuso:
                fuori.append("backup-kb")
            if not self.finale_chiuso:
                fuori.append(finale)
        return fuori


def leggi_giro(cartella: Path, nomi: Iterable[str], finale: str | None = None) -> Giro:
    ""



    g = Giro(cartella=cartella)
    diario = cartella / "esiti.tsv"
    blocco = _blocco(diario)
    if not blocco:
        return g
    g.trovato = True
    g.testa = blocco[0]
    testa = "\t".join(blocco[0])
    if any(s in testa for s in diario_giro.SOLI_L0):
        g.modo = None
    elif any(s in testa for s in diario_giro.POI_TUTTO):
        g.modo = "tutto"
    else:
        g.modo = "ingest"
    finale = finale or g.modo
    nomi = list(nomi)
    for c in blocco:
        if len(c) < 2:
            continue
        if c[1] == "spesa" and len(c) > 3:
            g.spesa = c[3]
        for n in nomi:
            if n not in g.chiusi and _passo_chiuso(c, n):
                g.chiusi[n] = c[0]

        if c[1] == "backup-kb" and len(c) > 2 and "rc=0" in c[2:4]:
            g.backup_chiuso = True
        if finale and _finale_chiuso(c, finale):
            g.finale_chiuso = True
        if finale and c[1] == finale and c[2:4] == ["cancello chiuso", _cancello_per_perdite()]:
            g.modelli_al_giro_dopo = True
        if diario_giro.e_riga_di_fine(c):
            g.fine = c
    segni = [diario, *sorted((cartella / "log").glob("*.log"))]
    tempi = [p.stat().st_mtime for p in segni if p.exists()]
    g.ultimo_segno_s = time.time() - max(tempi) if tempi else None
    return g


def da_dove_si_riprende(vecchio: Giro, piano: list, finale: str) -> dict:
    ""
    rifare = vecchio.da_rifare(piano)


    rilettura = bool(rifare) or not (vecchio.finale_chiuso or vecchio.modelli_al_giro_dopo)
    return {
        "salta": [p.nome for p in piano if p.nome in vecchio.chiusi],
        "rifa": [p.nome for p in rifare],
        "copia": rilettura,
        "rilettura": rilettura,
        "niente_da_fare": not rifare and not rilettura,
    }






_RE_RUNNING = re.compile(r"RUNNING: (?P<nome>.+?)(?: \((?P<script>[^ )]+\.py)[^)]*\))?\s*$")
_RE_OK = re.compile(r"^\S+ INFO\s+OK in [\d.]+s")

# A skipped stage in the plan: "— SKIPPED (not chosen)" now, "— SALTATO (non_scelto)" in older logs.
_RE_SALTATO = re.compile(
    r"– (?P<nome>.+?)(?: \[(?:PAID|abbonamento)\].*?)? — (?:SKIPPED|SALTATO) \((?P<motivo>[^)]+)\)"
)
# Skip reasons that still count as closed: the English labels and the internal codes.
_SALTI_CHIUSI = (
    "not chosen",
    "resumed",
    "not in enabled_sources",
    "non_scelto",
    "ripreso",
    "non_elencata",
    "nothing to read yet",
    "niente_da_leggere",
)


def orchestratore_sa_riprendere(orchestratore: Path) -> bool:
    ""
    try:
        testo = orchestratore.read_text(encoding="utf-8", errors="replace")
        return "--resume-from" in testo or "--riprendi-da" in testo
    except OSError:
        return False


def orchestratore_sa_la_pausa(orchestratore: Path) -> bool:
    ""
    try:
        return "_aspetta_pausa" in orchestratore.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def punto_di_ripresa(log: Path, catena: list[tuple[str, str]]) -> str | None:
    ""








    try:
        testo = log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


    inizio, segno = max((testo.rfind(m), m) for m in ("── tentativo ", "── attempt "))
    blocco = testo[inizio + len(segno) :] if inizio >= 0 else testo
    if not any(x in blocco for x in ("=== L1 Complete", "=== Ripresa da ", "=== Resume from ")):
        return None
    import esito_rilettura



    innocui = esito_rilettura.MOTIVI_CHE_CONTINUANO - esito_rilettura.MOTIVI_CHE_RIPARTONO
    chiusi: set[str] = set()
    corrente = None
    for riga in blocco.splitlines():
        if m := _RE_RUNNING.search(riga):
            corrente = m["nome"].strip()
        elif corrente and _RE_OK.search(riga):
            chiusi.add(corrente)
            corrente = None
        elif (m := _RE_SALTATO.search(riga)) and (m["motivo"] in innocui or m["motivo"] in _SALTI_CHIUSI):
            chiusi.add(m["nome"].strip())
    return next((sid for sid, nome in catena if nome not in chiusi), None)













_FERMA: Coppie = {
    "scarico": (
        (
            "Gli scarichi in corso si interrompono e la prossima volta ripartono da capo. Quelli già finiti restano. "
            "Il cervello non viene toccato. Con Riprendi riparti da dove eri.",
            "The downloads in progress stop and next time they start over. Those already finished stay. The brain is not touched. With Resume you restart from where you were.",
        )
    ),
    "drive": (
        (
            "Drive tiene quello che ha già scaricato fino all'ultimo minuto. La prossima volta rifà l'elenco dei file "
            "e salta quelli che ha già.",
            "Drive keeps what it has already downloaded up to the last minute. Next time it redoes the file list and skips the ones it already has.",
        )
    ),
    "copia": (
        (
            "La copia di sicurezza si interrompe e quella a metà non vale, la metto da parte con un nome diverso. "
            "Il cervello non è stato toccato. Con Riprendi la copia si rifà.",
            "The safety copy stops and the half-done one is not valid, I set it aside under a different name. The brain was not touched. With Resume the copy is redone.",
        )
    ),
    "rilettura": (
        (
            "La rilettura si ferma dove si trova. Quello che ha già fatto resta, ma il cervello può restare aggiornato a "
            "metà finché non la rifai. Con Riprendi, se gli scarichi avevano chiuso tutti, la rilettura riparte dallo "
            "step dove si è fermata. Altrimenti rifà gli scarichi mancanti e poi la rilettura, che legge anche i dati "
            "nuovi.",
            "The re-read stops where it is. What it has already done stays, but the brain may stay half-updated until you redo it. With Resume, if the downloads had all closed, the re-read restarts from the step where it stopped. Otherwise it redoes the missing downloads and then the re-read, which also reads the new data.",
        )
    ),


    "pagato_invio": (
        (
            "Sta inviando i lotti a pagamento. Se lo fermi adesso, i lotti già partiti si pagano e la prossima volta si "
            "pagano di nuovo. Aspetta che i lotti risultino salvati, ci vuole poco.",
            "It is sending the paid batches. If you stop it now, the batches already sent are paid and next time "
            "they are paid again. Wait until the batches are saved, it takes a moment.",
        )
    ),
    "in_pausa": (
        (
            "In pausa non gira niente, quindi fermare non interrompe nessun passo. Con Riprendi riparti da qui.",
            "On pause nothing is running, so stopping does not interrupt any step. With Resume you restart from here.",
        )
    ),
    "pagato_attesa": (
        (
            "I lotti a pagamento sono già pagati e lavorano da Anthropic anche se fermi qui. Con Riprendi si raccolgono "
            "senza pagarli di nuovo. Prima però non scaricare niente, altrimenti le risposte possono finire sui documenti "
            "sbagliati.",
            "The paid batches are already paid and work on Anthropic even if you stop here. With Resume they are collected "
            "without paying again. But first do not download anything, otherwise the answers can end up on the wrong "
            "documents.",
        )
    ),
}
FERMA: dict[str, str] = scegli(_FERMA)

_PAUSA: Coppie = {
    "scarico": (
        (
            "Gli scarichi in corso finiscono, poi tutto si ferma. In pausa non gira niente e la memoria resta libera. "
            "Il Mac resta sveglio finché non continui o fermi.",
            "The downloads in progress finish, then everything stops. On pause nothing runs and memory stays free. The Mac stays awake until you continue or stop.",
        )
    ),
    "copia": (
        (
            "La copia di sicurezza finisce, poi la rilettura aspetta che tu continui. In pausa non gira niente.",
            "The safety copy finishes, then the re-read waits for you to continue. On pause nothing runs.",
        )
    ),
    "rilettura": (
        (
            "Durante la rilettura la pausa non c'è, perché la rilettura non sa fermarsi a metà e ripartire. "
            "Puoi aspettare che finisca oppure fermarla.",
            "During the re-read there is no pause, because the re-read cannot stop halfway and restart. You can wait for it to finish or stop it.",
        )
    ),

    "rilettura_con_gancio": (
        (
            "Lo stadio in corso finisce, poi la rilettura aspetta che tu continui. Uno stadio lungo può metterci "
            "parecchio a finire.",
            "The stage in progress finishes, then the re-read waits for you to continue. A long stage can take quite a while to finish.",
        )
    ),
    "pagato": (
        (
            "Durante l'estrazione a pagamento la pausa arriverebbe solo quando i lotti tornano, anche dopo ore. "
            "Se i lotti risultano salvati puoi fermare senza perdere niente.",
            "During paid extraction the pause would come only when the batches return, even after hours. "
            "If the batches are saved you can stop without losing anything.",
        )
    ),
    "non_full": (
        "La pausa c'è solo nei due full run. Questo run si può soltanto fermare.",
        "The pause exists only in the two full runs. This run can only be stopped.",
    ),
}
PAUSA: dict[str, str] = scegli(_PAUSA)


def frase_in_pausa(
    fonti: list[str], dal: str, attivi: list[str] | None = None, *, invito: bool = True
) -> str:
    ""





    if attivi:
        verbo = L("finisce", "finishes") if len(attivi) == 1 else L("finiscono", "finish")
        return L(
            f"La pausa arriva quando {verbo} {_elenco(attivi)}.",
            f"The pause comes when {_elenco(attivi)} {verbo}.",
        )
    ora = dal.split(" ")[-1][:5] if dal else ""
    return (
        L(f"In pausa prima di {_elenco(fonti)}", f"Paused before {_elenco(fonti)}")
        + (L(f", dalle {ora}", f", from {ora}") if ora else "")
        + (L(". Continua quando vuoi.", ". Continue whenever you want.") if invito else ".")
    )


def frase_ripresa(
    salta: int,
    fonti: list[str],
    rilettura: bool,
    quando: str,
    ore: float | None,
    da_solo: bool = False,
) -> str:
    ""




    pezzi = [
        L(f"Riprende il run rimasto a metà {quando}.", f"Resumes the run left unfinished {quando}.")
        if da_solo
        else L(f"Riprende il run fermato {quando}.", f"Resumes the run stopped {quando}.")
    ]
    cosa = L("fonti", "sources")
    if salta and fonti:
        pezzi.append(
            L(
                f"Salta {salta} scarichi già chiusi e rifà quelli di {_elenco(fonti, cosa)}.",
                f"Skips {salta} already-closed downloads and redoes those of {_elenco(fonti, cosa)}.",
            )
        )
    elif salta:
        pezzi.append(
            L(f"Salta {salta} scarichi già chiusi.", f"Skips {salta} already-closed downloads.")
        )
    elif fonti:
        pezzi.append(
            L(
                f"Rifà gli scarichi di {_elenco(fonti, cosa)}.",
                f"Redoes the downloads of {_elenco(fonti, cosa)}.",
            )
        )
    if rilettura:
        pezzi.append(
            L(
                "Poi fa una copia nuova del cervello e rilegge.",
                "Then makes a new brain copy and re-reads.",
            )
        )
    if ore is not None and ore > 24:
        pezzi.append(
            L(
                "Gli scarichi che salta hanno più di un giorno, se vuoi dati freschi conviene un full run nuovo.",
                "The downloads it skips are more than a day old. For fresh data a new full run is better.",
            )
        )
    return " ".join(pezzi)


def _elenco(nomi: list[str], cosa: str = "") -> str:
    ""

    nomi = list(dict.fromkeys(nomi))
    if not nomi:
        return ""
    if len(nomi) <= 4:
        return nomi[0] if len(nomi) == 1 else ", ".join(nomi[:-1]) + L(" e ", " and ") + nomi[-1]
    primi, resto = ", ".join(nomi[:3]), len(nomi) - 3
    if cosa:
        return L(f"{primi} e altre {resto} {cosa}", f"{primi} and {resto} more {cosa}").rstrip()
    return L(f"{primi} e altre {resto} ancora", f"{primi} and {resto} more")






















RIPARTENZA_OGNI_S = 10 * 60

RIPARTENZA_TETTO = 3

RIPARTENZA_ENTRO_S = 24 * 3600


RIPARTENZA_PARTENZA_S = 15 * 60

ETICHETTA_RIPARTENZA = "full-run-ripartenza"

MOTIVO_SENZA_ABBONAMENTO = "senza_abbonamento"



MOTIVO_RIPRENDE = "riprende"
DETTAGLIO_GUASTI_ABBONAMENTO = "troppe chiamate al modello fallite di fila, riprova al giro dopo"





_CADUTI_LETTI: dict[tuple, bool] = {}

STATI_RIPARTENZA = (
    "spenta",
    "niente",
    "aspetta",
    "lanciata",
    "in_corso",
    "finita",
    "tetto",
    "scaduta",
    "fermata",
)


def stadi_in_attesa(cartella: Path, modo: str = "tutto") -> list[str]:
    ""



    import sys

    tools = str(Path(__file__).resolve().parents[1])
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import esito_rilettura as ER

    log = Path(cartella) / "log" / f"{modo}.log"
    esito = ER.leggi(ER.percorso_accanto(log))
    if esito is None:
        return []


    caduti = [
        s.id
        for s in esito.saltati
        if s.motivo == MOTIVO_RIPRENDE and s.dettaglio == DETTAGLIO_GUASTI_ABBONAMENTO
    ]
    per_accesso = set(caduti) if caduti and caduto_per_accesso(log) else set()
    return list(
        dict.fromkeys(
            s.id
            for s in esito.saltati
            if s.motivo == MOTIVO_SENZA_ABBONAMENTO or s.id in per_accesso
        )
    )


def caduto_per_accesso(log: Path) -> bool:
    ""





    try:
        st = log.stat()
    except OSError:
        return False
    chiave = (str(log), st.st_mtime_ns, st.st_size)
    if chiave not in _CADUTI_LETTI:
        _CADUTI_LETTI.clear()
        _CADUTI_LETTI[chiave] = _leggi_caduta(log)
    return _CADUTI_LETTI[chiave]


def _leggi_caduta(log: Path) -> bool:
    import sys

    cs = str(Path(__file__).resolve().parents[1] / "cross-source")
    if cs not in sys.path:
        sys.path.insert(0, cs)
    try:
        import xs_abbonamento as XAB

        marca_guasti, marca_accesso, di_accesso = (
            XAB.MARCA_GUASTI,
            XAB.MARCA_ACCESSO,
            XAB.guasto_di_accesso,
        )

    except Exception:  # noqa: BLE001
        return False

    trovate = 0
    try:
        with log.open(encoding="utf-8", errors="replace") as f:
            for riga in f:
                if marca_guasti not in riga:
                    continue
                trovate += 1
                if marca_accesso not in riga and not di_accesso(riga):
                    return False
    except OSError:
        return False
    return trovate > 0


def _iso(t: float) -> str:
    from datetime import datetime

    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds")


def _epoca(iso) -> float | None:
    from datetime import datetime

    if not iso or not isinstance(iso, str):
        return None
    try:
        d = datetime.fromisoformat(iso)
    except ValueError:
        return None
    return (d if d.tzinfo else d.astimezone()).timestamp()


def _leggi_memoria(file_stato: Path | None) -> dict:
    import json

    if file_stato is None:
        return {}
    try:
        d = json.loads(Path(file_stato).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _scrivi_memoria(file_stato: Path | None, d: dict) -> None:
    ""
    import json
    import tempfile

    if file_stato is None:
        return
    file_stato = Path(file_stato)
    file_stato.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{file_stato.name}.", dir=file_stato.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        os.replace(tmp, file_stato)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def guarda_ripartenza(
    *,
    acceso: bool,
    origine: Path | None,
    fine_origine: str | None,
    run_vivo: bool,
    file_stato: Path | None,
    libero: Callable[[str], bool],
    memoria_ok: Callable[[], bool],
    lancia: Callable[[Path], dict],
    adesso: float | None = None,
    stadi_di: Callable[[Path], list[str]] = stadi_in_attesa,
    chi_ha_fermato: Callable[[str | None], str] | None = None,
) -> dict:
    ""














    dato = adesso
    adesso = time.time() if adesso is None else adesso
    out: dict = {
        "acceso": bool(acceso),
        "stato": "spenta",
        "stadi": [],
        "tentativi": 0,
        "tetto": RIPARTENZA_TETTO,
        "ogni_s": RIPARTENZA_OGNI_S,
        "prossimo_sguardo": None,
        "ultimo_lancio": None,
        "perche": "",
    }
    if not acceso:
        return _con_frase(out)
    if origine is None:
        out["stato"] = "niente"
        return _con_frase(out)



    with _uno_sguardo_alla_volta(file_stato):
        return _guarda_dentro(
            out,
            origine=origine,
            fine_origine=fine_origine,
            run_vivo=run_vivo,
            file_stato=file_stato,
            libero=libero,
            memoria_ok=memoria_ok,
            lancia=lancia,

            adesso=time.time() if dato is None else dato,
            stadi_di=stadi_di,
            chi_ha_fermato=chi_ha_fermato,
        )



_OROLOGIO_S = 60





_ATTESA_SGUARDO_S = 10.0


def _ultimo_finito(lanci: list[dict], origine: Path) -> Path:
    ""
    for x in reversed(lanci):
        c = x.get("cartella")
        if c and leggi_giro(Path(c), [], "tutto").fine:
            return Path(c)
    return origine


def segna_lancio_a_mano(
    file_stato: Path | None,
    cartella: str | Path | None,
    run_id: str | None,
    stadi: list[str],
    adesso: float | None = None,
    da: str | Path | None = None,
) -> bool:
    ""




    if file_stato is None or not cartella:
        return False
    with _uno_sguardo_alla_volta(file_stato):
        mem = _leggi_memoria(file_stato)
        if not mem.get("origine"):
            return False
        lanci = [x for x in mem.get("lanci") or [] if isinstance(x, dict)]
        if any(x.get("cartella") == str(cartella) for x in lanci):
            return False


        della_catena = {str(Path(mem["origine"]).resolve())} | {
            str(Path(x["cartella"]).resolve()) for x in lanci if x.get("cartella")
        }
        if da is None or str(Path(da).resolve()) not in della_catena:
            return False
        mem["lanci"] = [
            *lanci,
            {
                "quando": _iso(time.time() if adesso is None else adesso),
                "cartella": str(cartella),
                "run_id": run_id,
                "stadi": list(stadi),
                "a_mano": True,
            },
        ]
        _scrivi_memoria(file_stato, mem)
    return True


class _uno_sguardo_alla_volta:
    ""


    def __init__(self, file_stato: Path | None):
        self.file_stato = file_stato
        self.fh = None

    def __enter__(self):
        if self.file_stato is None:
            return self
        import fcntl

        try:
            p = Path(self.file_stato)
            p.parent.mkdir(parents=True, exist_ok=True)

            self.fh = open(p.with_name(p.name + ".lock"), "a")  # noqa: SIM115
        except OSError:
            self.fh = None
            return self
        fine = time.monotonic() + _ATTESA_SGUARDO_S
        while True:
            try:
                fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except BlockingIOError:
                if time.monotonic() >= fine:
                    return self
                time.sleep(0.05)

    def __exit__(self, *_):
        if self.fh is not None:
            self.fh.close()
        return False


def _guarda_dentro(
    out: dict,
    *,
    origine: Path,
    fine_origine: str | None,
    run_vivo: bool,
    file_stato: Path | None,
    libero: Callable[[str], bool],
    memoria_ok: Callable[[], bool],
    lancia: Callable[[Path], dict],
    adesso: float,
    stadi_di: Callable[[Path], list[str]],
    chi_ha_fermato: Callable[[str | None], str] | None = None,
) -> dict:
    ""
    mem = _leggi_memoria(file_stato)
    if mem.get("origine") != str(origine):
        mem = {"origine": str(origine), "lanci": [], "ultimo_sguardo": None}
    lanci = [x for x in mem.get("lanci") or [] if isinstance(x, dict)]
    out["tentativi"] = len(lanci)
    out["ultimo_lancio"] = lanci[-1].get("quando") if lanci else None
    ultimo = Path(lanci[-1]["cartella"]) if lanci and lanci[-1].get("cartella") else None
    if ultimo is not None:
        g = leggi_giro(ultimo, [], "tutto")
        lanciato = _epoca(lanci[-1].get("quando")) or 0
        if run_vivo and g.senza_fine:
            out["stato"] = "in_corso"
            return _con_frase(out)


        if g.senza_fine and -_OROLOGIO_S <= adesso - lanciato < RIPARTENZA_PARTENZA_S:
            out["stato"] = "in_corso"
            return _con_frase(out)
        if g.fermato:
            out["stato"] = "fermata"


            if chi_ha_fermato is not None:
                try:
                    out["fermata_da"] = chi_ha_fermato(lanci[-1].get("run_id"))

                except Exception:  # noqa: BLE001
                    out["fermata_da"] = "richiesta"
            return _con_frase(out)




        da = ultimo if g.fine else _ultimo_finito(lanci[:-1], origine)
        attesa = stadi_di(da)
        if g.fine and not attesa:
            out["stato"] = "finita"
            return _con_frase(out)
    else:
        da = origine
        attesa = stadi_di(origine)
    out["stadi"] = attesa
    if not attesa:
        out["stato"] = "niente"
        return _con_frase(out)
    fine = _epoca(fine_origine)
    if fine is not None and adesso - fine > RIPARTENZA_ENTRO_S:
        out["stato"] = "scaduta"
        return _con_frase(out)
    if len(lanci) >= RIPARTENZA_TETTO:
        out["stato"] = "tetto"
        return _con_frase(out)
    out["stato"] = "aspetta"
    visto = _epoca(mem.get("ultimo_sguardo"))
    if run_vivo:
        out["perche"] = "run_vivo"
        return _con_frase(out)


    if visto is not None and -_OROLOGIO_S <= adesso - visto < RIPARTENZA_OGNI_S:
        out["prossimo_sguardo"] = _iso(visto + RIPARTENZA_OGNI_S)
        out["perche"] = "abbonamento"
        return _con_frase(out)
    mem["ultimo_sguardo"] = _iso(adesso)
    out["prossimo_sguardo"] = _iso(adesso + RIPARTENZA_OGNI_S)
    try:
        if not memoria_ok():
            out["perche"] = "memoria"
        elif not libero(attesa[0]):
            out["perche"] = "abbonamento"
        else:
            r = lancia(da) or {}
            if r.get("ok"):
                mem["lanci"] = [
                    *lanci,
                    {
                        "quando": _iso(adesso),
                        "cartella": r.get("cartella"),
                        "run_id": r.get("run_id"),
                        "stadi": attesa,
                    },
                ]
                out.update(
                    stato="lanciata", tentativi=len(mem["lanci"]), ultimo_lancio=_iso(adesso)
                )
                out["prossimo_sguardo"] = None
            else:
                out["perche"] = "lancio"
                out["errore"] = str(r.get("errore") or "")
    finally:
        _scrivi_memoria(file_stato, mem)
    return _con_frase(out)


def _con_frase(out: dict) -> dict:
    ""
    try:
        import sb_parole as P

        parole = P.RIPARTENZA
    except (ImportError, AttributeError):
        out["frase"] = ""
        return out
    stato = out["stato"]
    chiave = f"aspetta_{out.get('perche')}" if stato == "aspetta" else stato


    if stato == "fermata" and out.get("fermata_da") == "app":
        chiave = "fermata_app"
    resta = max(0, RIPARTENZA_TETTO - int(out.get("tentativi") or 0))
    if resta == 1 and f"{chiave}_1" in parole:
        chiave = f"{chiave}_1"
    testo = parole.get(chiave) or parole.get(stato) or ""
    ora = ""
    quando = out.get("ultimo_lancio") or ""
    if quando:
        ora = quando[11:16]
    out["frase"] = testo.format(n=resta, tetto=RIPARTENZA_TETTO, ora=ora)
    return out
