""


















from __future__ import annotations

import json
import os
import re
import tempfile
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path

SCHEMA = 1
STATI = ("chiuso", "morto", "fermo", "saltato")

NOME_FILE_SISTEMA = "rilettura-ultimo-esito.json"





MOTIVI_CHE_CONTINUANO = frozenset(
    {
        "invariato",
        "ripreso",
        "fuori_dal_singolo",
        "non_scelto",
        "riprende",
        "senza_abbonamento",
        "fonti_escluse",
        "fonti_ferme",
        "fuori_dal_regime",

        "fonte_non_chiusa",


        "perdita_rimessa",
    }
)

MOTIVI_CHE_RIPARTONO = frozenset(
    {"riprende", "senza_abbonamento", "fonte_non_chiusa", "perdita_rimessa"}
)

MOTIVI_DEL_FERMO = frozenset({"fermata_di_linea", "a_monte"})


MOTIVI_DEL_FERMO_PROPRIO = frozenset({"precondizione", "cancello_spesa"})



CANCELLO_PER_PERDITE = "uno stadio prima è stato rimesso"


_RE_PROBLEMA_RIMESSO = re.compile(r".+ (?:saltato|skipped) \(perdita_rimessa\)")
_PRIMA_NON_HA_CHIUSO = "prima non ha chiuso tutto: "



_PRIMA_NON_HA_CHIUSO_EN = "before did not close everything: "


@dataclass(frozen=True)
class EsitoStadio:
    ""

    id: str

    stato: str

    motivo: str = ""
    dettaglio: str = ""

    per_colpa_di: str = ""
    tentativi: int = 0
    tentativi_max: int = 0
    durata_s: float = 0.0

    critico: bool = False


@dataclass(frozen=True)
class EsitoRilettura:
    ""

    schema: int
    modo: str
    exit_code: int

    intestazione: str
    inizio: str
    fine: str

    stadi: tuple[EsitoStadio, ...]
    fonti_non_chiuse: tuple[str, ...] = ()
    fonti_escluse_dai_modelli: dict[str, str] = field(default_factory=dict)
    comuni_dei_modelli: tuple[str, ...] = ()
    coda_leggibile: bool = True
    soglia_ferma_tutto: bool = False
    pid: int | None = None
    scadenza: str | None = None

    livelli: tuple[dict, ...] = ()

    dal_file: bool = True

    spariti: tuple[str, ...] = ()


    aspetta_una_persona: tuple[dict, ...] = ()



    def _con(self, stato: str) -> tuple[EsitoStadio, ...]:
        return tuple(s for s in self.stadi if s.stato == stato)

    @property
    def eseguiti(self) -> tuple[str, ...]:
        return tuple(s.id for s in self._con("chiuso"))

    @property
    def morti(self) -> tuple[str, ...]:
        return tuple(s.id for s in self._con("morto"))

    @property
    def fermi(self) -> tuple[EsitoStadio, ...]:
        return self._con("fermo")

    @property
    def saltati(self) -> tuple[EsitoStadio, ...]:
        return self._con("saltato")

    @property
    def precondizione_falsa(self) -> str:
        ""
        return next((s.id for s in self.saltati if s.motivo == "precondizione"), "")

    @property
    def continua(self) -> tuple[str, ...]:
        ""
        return tuple(s.id for s in self.saltati if s.motivo in MOTIVI_CHE_RIPARTONO)

    @property
    def fermati_prima_di_partire(self) -> tuple[str, ...]:
        ""
        return tuple(s.id for s in self.saltati if s.motivo in MOTIVI_DEL_FERMO_PROPRIO)

    @property
    def solo_cancello(self) -> bool:
        ""


        if self.morti or self.fermi or self.spariti:
            return False
        gravi = [s for s in self.saltati if s.motivo not in MOTIVI_CHE_CONTINUANO]
        return bool(gravi) and all(s.motivo == "cancello_spesa" for s in gravi)

    @property
    def cancello_per_perdite(self) -> bool:
        ""


        if not self.solo_cancello:
            return False
        problemi = [
            p.strip()
            for s in self.saltati
            if s.motivo == "cancello_spesa"
            for p in s.dettaglio.removeprefix(_PRIMA_NON_HA_CHIUSO)
            .removeprefix(_PRIMA_NON_HA_CHIUSO_EN)
            .split("; ")
        ]
        return bool(problemi) and all(_RE_PROBLEMA_RIMESSO.fullmatch(p) for p in problemi)

    @property
    def riparte_al_giro_dopo(self) -> tuple[str, ...]:
        ""

        stadi = [
            *self.morti,
            *(s.id for s in self.fermi),
            *self.continua,
            *self.fermati_prima_di_partire,
        ]
        fonti = [
            f"fonte:{f}"
            for f in dict.fromkeys([*self.fonti_non_chiuse, *self.fonti_escluse_dai_modelli])
        ]
        return tuple(dict.fromkeys([*stadi, *fonti]))

    @property
    def chiusi(self) -> frozenset[str]:
        ""

        innocui = MOTIVI_CHE_CONTINUANO - MOTIVI_CHE_RIPARTONO
        return frozenset(
            s.id
            for s in self.stadi
            if s.stato == "chiuso" or (s.stato == "saltato" and s.motivo in innocui)
        )

    @property
    def linea(self) -> str:
        ""

        morti = self._con("morto")
        if any(s.critico for s in morti) or (self.soglia_ferma_tutto and (morti or self.fermi)):
            return "ferma_tutta"
        if self.fermi:
            return "ferma_per_dipendenza"
        return "corre"

    def verdetto(self) -> str:
        ""






        if not self.coda_leggibile:
            return "non_verificabile"
        if self.exit_code == 0:
            return "chiuso"
        if self.exit_code != 2 or self.morti or self.fermi or self.spariti:
            return "non_chiuso"
        if any(s.motivo not in MOTIVI_CHE_CONTINUANO for s in self.saltati):
            return "non_chiuso"
        return "chiuso_continua"

    def chiuso(self) -> bool:
        return self.verdetto() in ("chiuso", "chiuso_continua")

    def come_dizionario(self) -> dict:
        ""
        d = asdict(self)
        d.pop("dal_file", None)
        d["stadi"] = [asdict(s) for s in self.stadi]
        d["fonti_non_chiuse"] = list(self.fonti_non_chiuse)
        d["comuni_dei_modelli"] = list(self.comuni_dei_modelli)
        d["livelli"] = [dict(x) for x in self.livelli]
        d["spariti"] = list(self.spariti)
        d["aspetta_una_persona"] = [dict(x) for x in self.aspetta_una_persona]
        d["continua"] = list(self.continua)
        d["calcolati"] = {
            "verdetto": self.verdetto(),
            "linea": self.linea,
            "morti": list(self.morti),
            "fermi": [s.id for s in self.fermi],
            "riparte_al_giro_dopo": list(self.riparte_al_giro_dopo),
            "chiusi": sorted(self.chiusi),
        }
        return d





def percorso_accanto(log: Path) -> Path:
    ""
    log = Path(log)
    return log.with_name(log.stem + ".esito.json")


def scrivi(percorso: Path, esito: EsitoRilettura) -> None:
    ""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    testo = json.dumps(esito.come_dizionario(), ensure_ascii=False, indent=1)
    fd, tmp = tempfile.mkstemp(prefix=f".{percorso.name}.", dir=percorso.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(testo + "\n")
        os.replace(tmp, percorso)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _stadio(d: dict) -> EsitoStadio | None:
    if not isinstance(d, dict) or not d.get("id") or d.get("stato") not in STATI:
        return None
    return EsitoStadio(
        id=str(d["id"]),
        stato=str(d["stato"]),
        motivo=str(d.get("motivo") or ""),
        dettaglio=str(d.get("dettaglio") or ""),
        per_colpa_di=str(d.get("per_colpa_di") or ""),
        tentativi=int(d.get("tentativi") or 0),
        tentativi_max=int(d.get("tentativi_max") or 0),
        durata_s=float(d.get("durata_s") or 0.0),
        critico=bool(d.get("critico")),
    )


def da_dizionario(d: dict) -> EsitoRilettura | None:
    ""
    if not isinstance(d, dict):
        return None
    schema = d.get("schema")
    if not isinstance(schema, int) or schema < 1 or schema > SCHEMA:
        return None
    try:
        stadi = tuple(s for s in map(_stadio, d.get("stadi") or []) if s is not None)
        escluse = d.get("fonti_escluse_dai_modelli") or {}
        return EsitoRilettura(
            schema=schema,
            modo=str(d.get("modo") or ""),
            exit_code=int(d["exit_code"]),
            intestazione=str(d.get("intestazione") or ""),
            inizio=str(d.get("inizio") or ""),
            fine=str(d.get("fine") or ""),
            stadi=stadi,
            fonti_non_chiuse=tuple(str(x) for x in d.get("fonti_non_chiuse") or []),
            fonti_escluse_dai_modelli={str(k): str(v) for k, v in escluse.items()}
            if isinstance(escluse, dict)
            else {},
            comuni_dei_modelli=tuple(str(x) for x in d.get("comuni_dei_modelli") or []),
            coda_leggibile=bool(d.get("coda_leggibile", True)),
            soglia_ferma_tutto=bool(d.get("soglia_ferma_tutto")),
            pid=int(d["pid"]) if isinstance(d.get("pid"), int) else None,
            scadenza=str(d["scadenza"]) if d.get("scadenza") else None,
            livelli=tuple(x for x in d.get("livelli") or [] if isinstance(x, dict)),
            dal_file=True,
            spariti=tuple(str(x) for x in d.get("spariti") or []),
            aspetta_una_persona=tuple(
                {"stadio": str(x.get("stadio") or ""), "testo": str(x.get("testo") or "")}
                for x in d.get("aspetta_una_persona") or []
                if isinstance(x, dict)
            ),
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def leggi(percorso: Path) -> EsitoRilettura | None:
    ""
    try:
        d = json.loads(Path(percorso).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return da_dizionario(d)






_RE_ESITO = re.compile(r"(?:Esito|Outcome): (?P<frase>.*?)(?: \(exit (?P<rc>-?\d+)\))?\s*$")
_ETICHETTE_ESITO = ("Esito:", "Outcome:")

_RE_FONTI_NON_CHIUSE = re.compile(
    r"(?:fonti non chiuse|sources not closed): (.*?)"
    r"(?:, saltati:|, skipped:|, avvisi:|, warnings:| \(exit|$)"
)

_RE_SALTO = re.compile(r"(\w+) \((\w+)\)")
_RE_MORTI = re.compile(r"(?:morti|dead): (.*?) \(\d+/\d+ (?:eseguiti|run)\)")
_RE_SPARITI = re.compile(
    r"(?:stadi spariti senza essere dichiarati|stages vanished without being declared): (.*?)"
    r"(?:, (?:fonti non chiuse|sources not closed):|$)"
)

_NON_VERIFICABILE = ("ESITO NON VERIFICABILE", "OUTCOME NOT VERIFIABLE")
_FALLITA = ("FALLITA", "FAILED")
_INCOMPLETA = ("INCOMPLETA", "INCOMPLETE")
_SALTATI = ("saltati:", "skipped:")
_AVVISI = (", avvisi:", ", warnings:")


def _c_e(testo: str, forme: tuple[str, ...]) -> bool:
    return any(f in testo for f in forme)


def _lista(testo: str) -> list[str]:
    return [x.strip() for x in testo.split(",") if x.strip()]


def da_frase(frase: str) -> dict:
    ""




    m = _RE_ESITO.search(frase) if _c_e(frase, _ETICHETTE_ESITO) else None
    testo = m["frase"] if m else frase.strip()
    rc: int | None = int(m["rc"]) if m and m["rc"] is not None else None
    if rc is None:
        if _c_e(testo, _NON_VERIFICABILE) or _c_e(testo, _FALLITA):
            rc = 1
        elif _c_e(testo, _INCOMPLETA):
            rc = 2
        elif "Pipeline Complete" in testo:
            rc = 0
    fonti = _RE_FONTI_NON_CHIUSE.search(testo)
    saltati: list[tuple[str, str]] = []
    etichetta = next((s for s in _SALTATI if s in testo), None)
    if etichetta:
        coda = testo.split(etichetta, 1)[1]
        for a in _AVVISI:
            coda = coda.split(a, 1)[0]
        saltati = _RE_SALTO.findall(coda)
        if not saltati and coda.strip():


            saltati = [(x.split()[0], "") for x in _lista(coda) if x.split()]
    morti = _RE_MORTI.search(testo)
    spariti = _RE_SPARITI.search(testo)
    return {
        "rc": rc,
        "morti": _lista(morti.group(1)) if morti else [],
        "saltati": saltati,
        "spariti": _lista(spariti.group(1)) if spariti else [],
        "fonti_non_chiuse": _lista(fonti.group(1)) if fonti else [],
        "precondizione": next((i for i, mot in saltati if mot == "precondizione"), ""),
        "non_verificabile": _c_e(testo, _NON_VERIFICABILE),
    }


def _testo_da(log: Path, inizio_byte: int) -> str:
    ""

    try:
        return Path(log).read_bytes()[inizio_byte:].decode("utf-8", errors="replace")
    except OSError:
        return ""


def da_log(log: Path, inizio_byte: int = 0, modo: str = "") -> EsitoRilettura | None:
    ""



    righe = [r for r in _testo_da(log, inizio_byte).splitlines() if _c_e(r, _ETICHETTE_ESITO)]
    if not righe:
        return None
    f = da_frase(righe[-1])
    rc = f["rc"] if f["rc"] is not None else 1
    stadi = [EsitoStadio(i, "morto") for i in f["morti"]]
    for i, motivo in f["saltati"]:
        stato = "fermo" if motivo in MOTIVI_DEL_FERMO else "saltato"
        stadi.append(EsitoStadio(i, stato, motivo=motivo))
    frase = _RE_ESITO.search(righe[-1])
    return EsitoRilettura(
        schema=SCHEMA,
        modo=modo,
        exit_code=rc,
        intestazione=frase["frase"] if frase else righe[-1],
        inizio="",
        fine="",
        stadi=tuple(stadi),
        fonti_non_chiuse=tuple(f["fonti_non_chiuse"]),
        coda_leggibile=not f["non_verificabile"],
        dal_file=False,
        spariti=tuple(f["spariti"]),
    )


def del_tentativo(
    log: Path,
    inizio_byte: int = 0,
    file_esito: Path | None = None,
    *,
    non_prima_di: float | None = None,
    modo: str = "",
) -> EsitoRilettura | None:
    ""




    f = Path(file_esito) if file_esito is not None else percorso_accanto(log)
    try:
        fresco = non_prima_di is None or f.stat().st_mtime >= non_prima_di - 1
    except OSError:
        fresco = False
    if fresco and (esito := leggi(f)) is not None:
        return esito
    return da_log(log, inizio_byte, modo)





PREFISSO_COLONNA = "esito="


def colonna(esito: EsitoRilettura | None) -> str:
    ""
    return PREFISSO_COLONNA + (esito.verdetto() if esito else "non_verificabile")


def riga_chiusa(campi: list[str], finale: str) -> bool:
    ""





    if len(campi) < 4 or campi[1] != finale or not campi[2].startswith(("tent.", "attempt.")):
        return False
    for c in campi[4:]:
        if c.startswith(PREFISSO_COLONNA):
            return c[len(PREFISSO_COLONNA) :] in ("chiuso", "chiuso_continua")
    rc = campi[3].removeprefix("rc=")
    return rc == "0" or (rc == "2" and not (len(campi) > 5 and campi[5]))










def ingest_chiuso(
    log: Path, inizio: int, file_esito: Path | None = None, *, non_prima_di: float | None = None
) -> bool:
    ""

    esito = del_tentativo(log, inizio, file_esito, non_prima_di=non_prima_di)
    return esito is not None and esito.chiuso()


def fonti_non_chiuse(
    log: Path, inizio: int, file_esito: Path | None = None, *, non_prima_di: float | None = None
) -> str:
    ""
    esito = del_tentativo(log, inizio, file_esito, non_prima_di=non_prima_di)
    return ", ".join(esito.fonti_non_chiuse) if esito else ""


def precondizione_falsa(
    log: Path, inizio: int, file_esito: Path | None = None, *, non_prima_di: float | None = None
) -> str:
    ""
    esito = del_tentativo(log, inizio, file_esito, non_prima_di=non_prima_di)
    return esito.precondizione_falsa if esito else ""


def elenco(ids: Iterable[str]) -> str:
    return ", ".join(ids)
