""













from __future__ import annotations

import errno
import json
import os
import re
import socket
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path





EXIT_RETE = 69


ATTESE_RETE_S = (5, 15, 30, 60, 120, 300)





ATTESA_RETE_MAX_S = 30 * 60

_dormi = time.sleep
_ora = time.monotonic

_ERRNO_RETE = frozenset(
    {errno.EADDRNOTAVAIL, errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENETDOWN}
)
_TESTI_RETE = (
    "Unable to find the server",
    "nodename nor servname",
    "Name or service not known",
    "Temporary failure in name resolution",
    "Can't assign requested address",
    "Network is unreachable",
    "Network is down",
    "No route to host",
)


def e_errore_di_rete(exc: BaseException | None) -> bool:
    ""

    visti: set[int] = set()
    while exc is not None and id(exc) not in visti:
        visti.add(id(exc))
        if isinstance(exc, socket.gaierror) or type(exc).__name__ == "ServerNotFoundError":
            return True
        if isinstance(exc, OSError) and exc.errno in _ERRNO_RETE:
            return True
        testo = str(exc)
        if any(t in testo for t in _TESTI_RETE):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


class ReteAssente(Exception):
    ""


class AttesaRete:
    ""






    def __init__(
        self,
        nome: str,
        *,
        attese_s: tuple[float, ...] | None = None,
        tetto_s: float | None = None,
        dormi: Callable[[float], None] | None = None,
        ora: Callable[[], float] | None = None,
        scrivi: Callable[[str], None] | None = None,
    ):

        self.nome = nome
        self.attese_s = attese_s or ATTESE_RETE_S
        self.tetto_s = ATTESA_RETE_MAX_S if tetto_s is None else tetto_s
        self._dormi = dormi or _dormi
        self._ora = ora or _ora
        self._scrivi = scrivi or (lambda riga: print(riga, flush=True))
        self._lock = threading.Lock()
        self._inizio: float | None = None
        self.persa = False
        self.buchi = 0

    def chiama(self, fn: Callable[[], object]):
        k = 0
        while True:
            if self.persa:
                raise ReteAssente(f"{self.nome}: rete assente oltre {int(self.tetto_s)}s")
            try:
                risposta = fn()
            except ReteAssente:
                raise
            except Exception as e:
                if not e_errore_di_rete(e):
                    raise
                with self._lock:
                    adesso = self._ora()
                    if self._inizio is None:
                        self._inizio = adesso
                        self.buchi += 1
                        self._scrivi(
                            f"[{self.nome}] rete assente ({type(e).__name__}): mi fermo e riprovo lo stesso"
                            f" messaggio, per al massimo {int(self.tetto_s)}s"
                        )
                    passati = adesso - self._inizio
                    if passati >= self.tetto_s:
                        if not self.persa:
                            self.persa = True
                            self._scrivi(
                                f"[{self.nome}] network missing for {int(passati)}s, over the cap of"
                                f" {int(self.tetto_s)}s: I stop and save what I have"
                            )
                        raise ReteAssente(f"{self.nome}: rete assente da {int(passati)}s") from e
                    attesa = min(
                        self.attese_s[min(k, len(self.attese_s) - 1)], self.tetto_s - passati
                    )
                self._dormi(max(attesa, 0))
                k += 1
                continue
            if self._inizio is not None:
                with self._lock:
                    if self._inizio is not None:
                        self._scrivi(
                            f"[{self.nome}] network back after {int(self._ora() - self._inizio)}s, resuming"
                        )
                        self._inizio = None
            return risposta





def numero_pezzo(percorso: Path, prefisso: str) -> int | None:
    ""
    m = re.fullmatch(re.escape(prefisso) + r"(\d+)\.parquet", percorso.name)
    return int(m.group(1)) if m else None


def pezzi(cartella: Path, prefisso: str) -> list[Path]:
    ""

    trovati = [(numero_pezzo(p, prefisso), p) for p in cartella.glob(f"{prefisso}*.parquet")]
    return [p for n, p in sorted((n, p) for n, p in trovati if n is not None)]


def prossimo_numero(cartella: Path, prefisso: str) -> int:
    ""
    numeri = [numero_pezzo(p, prefisso) for p in pezzi(cartella, prefisso)]
    return max(numeri, default=0) + 1


def ids_dei_pezzi(
    cartella: Path,
    prefisso: str,
    scrivi: Callable[[str], None] = print,
    da_parte: list[str] | None = None,
) -> set[str]:
    ""


    import pyarrow.parquet as pq

    visti: set[str] = set()
    for p in pezzi(cartella, prefisso):
        try:
            visti.update(pq.read_table(p, columns=["id"]).column("id").to_pylist())
        except Exception as e:  # noqa: BLE001
            nuovo = metti_da_parte(p)
            if da_parte is not None:
                da_parte.append(nuovo.name)
            scrivi(
                f"  pezzo illeggibile {p.name} ({type(e).__name__}): messo da parte come {nuovo.name},"
                " i suoi messaggi si riscaricano"
            )
    return visti





SUFFISSO_ILLEGGIBILE = ".illeggibile"


def metti_da_parte(percorso: Path) -> Path:
    ""


    nuovo = percorso.with_name(percorso.name + SUFFISSO_ILLEGGIBILE)
    n = 1
    while nuovo.exists():
        n += 1
        nuovo = percorso.with_name(f"{percorso.name}{SUFFISSO_ILLEGGIBILE}-{n}")
    os.replace(percorso, nuovo)
    return nuovo


def scrivi_parquet(df, percorso: Path, *, non_scende: list[str] | None = None) -> None:
    ""






    temporaneo = percorso.with_name(percorso.name + ".tmp")






    if getattr(df.index, "nlevels", 1) == 1 and df.index.name is None:
        import pandas as pd

        if not isinstance(df.index, pd.RangeIndex):
            df = df.reset_index(drop=True)
    df.to_parquet(temporaneo)



    from sbk_config import (
        MARCA_PORTA_CHIUSA,
        PortaChiusa,
        _segna_invariato,
        chiavi_perse,
        impostazione_scrittura,
        stesso_contenuto,
    )

    if (
        not impostazione_scrittura("riscrivi_uguali")
        and percorso.exists()
        and stesso_contenuto(temporaneo, percorso)
    ):
        temporaneo.unlink(missing_ok=True)
        _segna_invariato(percorso, riga=True)
        return
    if non_scende and percorso.exists():
        perse = chiavi_perse(percorso, temporaneo, non_scende)
        if perse is not None and perse[0]:
            temporaneo.unlink(missing_ok=True)
            raise PortaChiusa(
                f"{MARCA_PORTA_CHIUSA}: {percorso.name} would lose {perse[0]} rows out of {perse[1]} with a key "
                f"{list(non_scende)} that is not in the new file. I did not write, the file stayed as it was"
            )
    with open(temporaneo, "rb") as fh:
        os.fsync(fh.fileno())
    os.replace(temporaneo, percorso)









SOGLIA_ANOMALA_VOLTE = 3
SOGLIA_ANOMALA_IN_PIU = 5_000


FILE_DECISIONI = "caselle-anomale.json"

FILE_RIFERIMENTO = ".giro-posta.json"


_TITOLARE = "the owner"
IN_ATTESA = f"waiting for {_TITOLARE}"
RIAMMESSA = "riammessa"
LETTA = "riammessa e letta"


CHIAVI_RIFERIMENTO = ("con_spam", "senza_spam")


GRUPPO_CON_LETTURA = ""

COME_RIAMMETTERLA = (
    "The data on disk are not touched: while the mailbox is waiting, the reading keeps the rows of the previous reading"
)

COME_RIAMMETTERLA_OWNER = (
    f"mailbox of {_TITOLARE}: its reading (em-l1-enrich.py) does not skip it, the download only names it, at every run, "
    "until “stato”: “riammessa” is written here. At the download after that the reference moves to the numbers of that run and "
    "the entry becomes “riammessa e letta”. The data on disk are not touched"
)


def lettura_la_salta(cartella: Path) -> bool:
    ""
    return bool(GRUPPO_CON_LETTURA) and cartella.parent.name == GRUPPO_CON_LETTURA


def come_riammetterla(cartella: Path) -> str:
    return COME_RIAMMETTERLA if lettura_la_salta(cartella) else COME_RIAMMETTERLA_OWNER


def anomala(ora: int, prima: int | None) -> bool:
    ""
    if not prima or prima <= 0:
        return False
    return ora >= SOGLIA_ANOMALA_VOLTE * prima and ora - prima >= SOGLIA_ANOMALA_IN_PIU


def _adesso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _scrivi_json(percorso: Path, dati: dict) -> None:
    temporaneo = percorso.with_name(percorso.name + ".tmp")
    temporaneo.write_text(json.dumps(dati, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporaneo, percorso)


def file_decisioni(cartella: Path) -> Path:
    return cartella.parent / FILE_DECISIONI


def leggi_decisioni(cartella: Path) -> dict | None:
    ""

    p = file_decisioni(cartella)
    if not p.exists():
        return {}
    try:
        dati = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return dati if isinstance(dati, dict) else None


def voce_decisione(cartella: Path) -> dict:
    ""
    voce = (leggi_decisioni(cartella) or {}).get(cartella.name)
    return voce if isinstance(voce, dict) else {}


def stato(cartella: Path) -> str | None:
    ""
    return voce_decisione(cartella).get("stato")


def aggiorna_decisione(
    cartella: Path, *, fase: str | None = None, ora: int | None = None, prima: int | None = None,
    stato_nuovo: str | None = None, scrivi: Callable[[str], None] = print,
) -> dict | None:
    ""


    dati = leggi_decisioni(cartella)
    if dati is None:
        scrivi(
            f"  {file_decisioni(cartella)} unreadable: I do not overwrite it, the decision is not recorded"
        )
        return None
    voce = dati.get(cartella.name)
    voce = dict(voce) if isinstance(voce, dict) else {}
    precedente = voce.get("stato")
    if stato_nuovo:
        voce["stato"] = stato_nuovo
        voce[f"{stato_nuovo.replace(' ', '_')}_il"] = _adesso()
    elif precedente != RIAMMESSA:
        voce["stato"] = IN_ATTESA
    if voce.get("stato") in (RIAMMESSA, LETTA) and stato_nuovo:



        voce["riferimento_da_spostare"] = list(CHIAVI_RIFERIMENTO)
    elif voce.get("stato") == IN_ATTESA:
        voce.pop("riferimento_da_spostare", None)
    if fase is not None:
        numeri = dict(voce.get(fase) or {})

        if "ora" not in numeri or precedente == LETTA:
            numeri = {"ora": ora, "prima": prima, "visto_il": _adesso()}
        numeri["ultimo"] = ora
        numeri["ultimo_il"] = _adesso()
        voce[fase] = numeri
    voce["come_riammetterla"] = come_riammetterla(cartella)
    dati[cartella.name] = voce
    _scrivi_json(file_decisioni(cartella), dati)
    return voce


def riferimento(cartella: Path, chiave: str) -> int | None:
    ""
    p = cartella / FILE_RIFERIMENTO
    try:
        n = json.loads(p.read_text(encoding="utf-8")).get(chiave, {}).get("server")
    except (OSError, ValueError, AttributeError):
        return None
    return n if isinstance(n, int) else None


def salva_riferimento(cartella: Path, chiave: str, n: int) -> None:
    p = cartella / FILE_RIFERIMENTO
    try:
        dati = json.loads(p.read_text(encoding="utf-8"))
        dati = dati if isinstance(dati, dict) else {}
    except (OSError, ValueError):
        dati = {}
    dati[chiave] = {"server": n, "il": _adesso()}
    _scrivi_json(p, dati)


def _riferimento_spostato(cartella: Path, chiave: str) -> None:
    ""

    dati = leggi_decisioni(cartella)
    if dati is None or not isinstance(dati.get(cartella.name), dict):
        return
    voce = dict(dati[cartella.name])
    resta = [c for c in voce.get("riferimento_da_spostare") or [] if c != chiave]
    if lettura_la_salta(cartella):
        if resta:
            voce["riferimento_da_spostare"] = resta
        else:
            voce.pop("riferimento_da_spostare", None)
    else:
        voce.pop("riferimento_da_spostare", None)
        if voce.get("stato") == RIAMMESSA:
            voce["stato"] = LETTA
            voce[f"{LETTA.replace(' ', '_')}_il"] = _adesso()
    dati[cartella.name] = voce
    _scrivi_json(file_decisioni(cartella), dati)


def _numeri_delle_fasi(voce: dict) -> str:
    ""

    parti = []
    for fase, come in (
        ("dallo scarico", "{ora} on the server against {prima} of the previous run"),
        ("dalla lettura", "{ora} righe su disco contro {prima} della lettura di prima"),
    ):
        n = voce.get(fase.split()[-1])
        if isinstance(n, dict) and n.get("ora") is not None:
            quando = str(n.get("visto_il") or "")[:10]
            numeri = come.format(ora=n.get("ora"), prima=n.get("prima"))
            parti.append(f"{fase} del {quando}, {numeri}")
    return (" " + "; ".join(parti)) if parti else ""


def descrivi_anomala(a: dict) -> str:
    ""
    descrizione = a.get("descrizione") or f"{a['server']} contro {a['prima']}"
    return f"{a['casella']} ({descrizione})"


def controlla_elenco(
    cartella: Path, chiave: str, server: int, su_disco: int, scrivi: Callable[[str], None] = print
) -> dict | None:
    ""






    prima = riferimento(cartella, chiave)
    base = prima if prima is not None else su_disco
    voce = voce_decisione(cartella)
    st = voce.get("stato")
    if st == RIAMMESSA or chiave in (voce.get("riferimento_da_spostare") or []):
        salva_riferimento(cartella, chiave, server)
        _riferimento_spostato(cartella, chiave)
        return None
    if anomala(server, base):
        voce = (
            aggiorna_decisione(cartella, fase="scarico", ora=server, prima=base, scrivi=scrivi)
            or {}
        )
        primi = voce.get("scarico") or {}
        dal = str(primi.get("visto_il") or _adesso())
        descrizione = f"{server} contro {base}"
        primo, primo_prima = primi.get("ora"), primi.get("prima")
        if primo is not None and (primo, primo_prima) != (server, base):
            descrizione += f", anomalous since {dal[:10]}: {primo} against {primo_prima}"
        if st == IN_ATTESA:
            descrizione += f", {IN_ATTESA}"
        prima_volta = (primi.get("ora", server), primi.get("prima", base))
    elif st == IN_ATTESA:
        descrizione = IN_ATTESA + _numeri_delle_fasi(voce)
        dal = min(
            (
                str(n.get("visto_il") or "")
                for n in (voce.get("scarico"), voce.get("lettura"))
                if isinstance(n, dict) and n.get("visto_il")
            ),
            default="",
        )
        prima_volta = (None, None)
    else:
        salva_riferimento(cartella, chiave, server)
        return None
    scrivi(
        f"[{cartella.name}] casella anomala, {descrizione}"
        f" · I download it anyway in pieces, the decisions in {file_decisioni(cartella)}"
    )
    return {
        "casella": cartella.name,
        "server": server,
        "prima": base,
        "dal": dal,
        "prima_volta": prima_volta,
        "descrizione": descrizione,
    }


def righe_parquet(percorso: Path) -> int:
    ""
    import pyarrow.parquet as pq

    return pq.ParquetFile(percorso).metadata.num_rows


def righe_senza_testo(percorso: Path) -> tuple[int, int]:
    ""

    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    f = pq.ParquetFile(percorso)
    nomi = set(f.schema_arrow.names)
    ha_testo, ha_etichette = "body_text" in nomi, "labels" in nomi
    if not ha_testo and not ha_etichette:
        return f.metadata.num_rows, 0
    colonne = [c for c, c_e in (("body_text", ha_testo), ("labels", ha_etichette)) if c_e]
    fuori, spam = 0, 0
    for lotto in f.iter_batches(columns=colonne, batch_size=20_000):
        n = lotto.num_rows
        if ha_testo:
            nullo = pc.is_null(lotto.column("body_text"))
        else:
            nullo = pa.array([True] * n)
        if ha_etichette:
            etichette = pc.cast(lotto.column("labels"), pa.string())
            e_spam = pc.fill_null(pc.match_substring(etichette, "SPAM"), False)
        else:
            e_spam = pa.array([False] * n)
        senza = pc.sum(pc.cast(nullo, pa.int64())).as_py() or 0
        senza_spam = pc.sum(pc.cast(pc.and_(nullo, e_spam), pa.int64())).as_py() or 0
        fuori += senza - senza_spam
        spam += senza_spam
    return fuori, spam
