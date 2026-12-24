""




























from __future__ import annotations

import contextlib
import fcntl
import json
import os
import threading
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

VERSIONE = 1

VARIABILE = "SBK_DA_RIPRENDERE"

RIPRESI_MAX = 500

CHIAVI_CONTESTO = frozenset({"account", "dopo", "giro"})


@dataclass(frozen=True)
class Voce:
    fonte: str
    tipo: str
    chiave: str

    passo: str = ""
    contesto: dict[str, str] = field(default_factory=dict)
    errore: str = ""
    tentativi: int = 1
    primo: str = ""
    ultimo: str = ""


def _ora() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def cartella() -> Path:
    v = os.environ.get(VARIABILE, "").strip()
    if v:
        return Path(v)
    from sbk_config import DATA_ROOT

    return DATA_ROOT / "system" / "da-riprendere"


def percorso(fonte: str) -> Path:
    if not fonte or "/" in fonte or fonte.startswith("."):
        raise ValueError(f"invalid source: {fonte!r}")
    return cartella() / f"{fonte}.json"


def _vuoto(fonte: str) -> dict:
    return {"versione": VERSIONE, "fonte": fonte, "scritto_il": "", "voci": [], "ripresi": []}


def _carica(fonte: str) -> dict:
    ""
    p = percorso(fonte)
    try:
        dati = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return _vuoto(fonte)
    except (OSError, ValueError):
        dati = None
    if not isinstance(dati, dict) or not isinstance(dati.get("voci"), list):
        try:
            p.rename(p.with_name(f"{p.name}.rotto-{datetime.now():%Y%m%d-%H%M%S}"))
        except OSError:
            pass
        return _vuoto(fonte)
    dati.setdefault("ripresi", [])
    return dati


@contextlib.contextmanager
def _lucchetto(fonte: str) -> Iterator[None]:
    ""



    p = percorso(fonte)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p.parent, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _salva(fonte: str, dati: dict) -> None:
    p = percorso(fonte)
    p.parent.mkdir(parents=True, exist_ok=True)
    dati["versione"] = VERSIONE
    dati["fonte"] = fonte
    dati["scritto_il"] = _ora()

    tmp = p.with_name(f"{p.name}.{os.getpid()}-{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _voce(d: dict, fonte: str) -> Voce | None:
    if not isinstance(d, dict) or not d.get("tipo") or not d.get("chiave"):
        return None
    contesto = d.get("contesto") if isinstance(d.get("contesto"), dict) else {}
    return Voce(
        fonte=str(d.get("fonte") or fonte),
        tipo=str(d["tipo"]),
        chiave=str(d["chiave"]),
        passo=str(d.get("passo") or ""),
        contesto={str(k): str(v) for k, v in contesto.items()},
        errore=str(d.get("errore") or ""),
        tentativi=int(d.get("tentativi") or 1),
        primo=str(d.get("primo") or ""),
        ultimo=str(d.get("ultimo") or ""),
    )


def leggi(fonte: str, *, passo: str | None = None) -> list[Voce]:
    ""
    voci = [v for d in _carica(fonte)["voci"] if (v := _voce(d, fonte))]
    return [v for v in voci if passo is None or v.passo == passo]


def aggiungi(fonte: str, voci: Iterable[Voce]) -> None:
    ""

    voci = list(voci)
    if not voci:
        return
    with _lucchetto(fonte):
        _aggiungi(fonte, voci)


def _aggiungi(fonte: str, voci: list[Voce]) -> None:
    dati = _carica(fonte)
    ora = _ora()
    per_chiave = {(v.passo, v.tipo, v.chiave): v for d in dati["voci"] if (v := _voce(d, fonte))}
    for v in voci:
        fuori = set(v.contesto) - CHIAVI_CONTESTO
        if fuori:
            raise ValueError(f"context keys not allowed: {sorted(fuori)}")
        k = (v.passo, v.tipo, v.chiave)
        prima = per_chiave.get(k)
        per_chiave[k] = Voce(
            fonte=fonte,
            tipo=v.tipo,
            chiave=v.chiave,
            passo=v.passo,
            contesto={**(prima.contesto if prima else {}), **v.contesto},
            errore=v.errore or (prima.errore if prima else ""),
            tentativi=(prima.tentativi + 1) if prima else max(1, v.tentativi),
            primo=(prima.primo if prima else "") or v.primo or ora,
            ultimo=v.ultimo or ora,
        )
    dati["voci"] = [asdict(v) for v in per_chiave.values()]
    _salva(fonte, dati)


def chiudi(fonte: str, fatte: Iterable[tuple[str, str]], *, passo: str = "") -> int:
    ""
    fatte = {(str(t), str(c)) for t, c in fatte}
    if not fatte:
        return 0
    with _lucchetto(fonte):
        return _chiudi(fonte, fatte, passo=passo)


def _chiudi(fonte: str, fatte: set[tuple[str, str]], *, passo: str) -> int:
    dati = _carica(fonte)
    ora = _ora()
    tenute, chiuse = [], []
    for d in dati["voci"]:
        v = _voce(d, fonte)
        if v is None:
            continue
        if v.passo == passo and (v.tipo, v.chiave) in fatte:
            chiuse.append({"tipo": v.tipo, "chiave": v.chiave, "passo": v.passo, "il": ora})
        else:
            tenute.append(asdict(v))
    if not chiuse:
        return 0
    dati["voci"] = tenute
    dati["ripresi"] = (list(dati.get("ripresi") or []) + chiuse)[-RIPRESI_MAX:]
    _salva(fonte, dati)
    return len(chiuse)


def togli(
    fonte: str, chiavi: Iterable[tuple[str, str]], *, passo: str = "", perche: str = ""
) -> int:
    ""


    chiavi = {(str(t), str(c)) for t, c in chiavi}
    if not chiavi:
        return 0
    with _lucchetto(fonte):
        dati = _carica(fonte)
        ora = _ora()
        tenute, tolte = [], []
        for d in dati["voci"]:
            v = _voce(d, fonte)
            if v is None:
                continue
            if v.passo == passo and (v.tipo, v.chiave) in chiavi:
                tolte.append(
                    {
                        "tipo": v.tipo,
                        "chiave": v.chiave,
                        "passo": v.passo,
                        "il": ora,
                        "tentativi": v.tentativi,
                        "primo": v.primo,
                        "perche": perche,
                    }
                )
            else:
                tenute.append(asdict(v))
        if not tolte:
            return 0
        dati["voci"] = tenute
        dati["tolte"] = (list(dati.get("tolte") or []) + tolte)[-RIPRESI_MAX:]
        _salva(fonte, dati)
        return len(tolte)


def riassunto(fonte: str, *, passo: str | None = None) -> dict:
    ""
    voci = leggi(fonte, passo=passo)
    return {
        "voci": len(voci),
        "per_tipo": dict(Counter(v.tipo for v in voci)),
        "per_errore": dict(Counter(v.errore or "altro" for v in voci)),
        "piu_vecchia": min((v.primo for v in voci if v.primo), default=""),
        "tentativi_max": max((v.tentativi for v in voci), default=0),
    }


def _parti(conti: Counter) -> str:
    return " · ".join(f"{n} {tipo}" for tipo, n in sorted(conti.items()))


def ripresi_dal(fonte: str, *, passo: str, non_prima_di: float | None) -> Counter:
    ""
    out: Counter = Counter()
    for r in _carica(fonte).get("ripresi") or []:
        if not isinstance(r, dict) or r.get("passo", "") != passo:
            continue
        if non_prima_di is not None:
            try:
                if datetime.fromisoformat(str(r.get("il"))).timestamp() < non_prima_di:
                    continue
            except ValueError:
                continue
        out[str(r.get("tipo") or "elemento")] += 1
    return out




RISCARICO_INTERO_AL_GIORNO = "cambiati e intero una volta al giorno"

RIGA_FONTE_FERMA = "fonte-ferma"


def righe_fonte_ferma(conto: dict | None) -> list[str]:
    ""









    import conto_lavoro

    out = []
    for f in (conto or {}).get("ferme") or []:
        if isinstance(f, dict) and all(
            isinstance(f.get(k), str) and f.get(k) for k in ("tipo", "nome", "perche")
        ):
            voce = {k: f[k] for k in ("tipo", "nome", "perche")}
            if isinstance(f.get("id"), str) and conto_lavoro._RE_ID_TECNICO.match(f["id"]):
                voce["id"] = f["id"]
            voce = conto_lavoro.voce_senza_nomi(voce)
            out.append(json.dumps(voce, ensure_ascii=False, sort_keys=True))
    return out


def conto_senza_nomi(conto: dict) -> dict:
    ""

    import conto_lavoro

    ferme = conto.get("ferme")
    if not isinstance(ferme, list):
        return conto
    return {
        **conto,
        "ferme": [conto_lavoro.voce_senza_nomi(f) if isinstance(f, dict) else f for f in ferme],
    }


def riga_del_riscarico(conto: dict | None, riscarico: str) -> str:
    ""


    if not riscarico:
        return ""
    if conto is None:
        return "senza conto: il passo non scrive il conto del lavoro"
    n = conto.get("richiesti_di_nuovo")
    unita = conto.get("unita") or "elemento"
    if not isinstance(n, int):
        return "not counted: the step's count does not say how many already present it asked for again"
    giorni, tetto = conto.get("giorni_chiesti"), conto.get("tetto_giorni")
    if isinstance(giorni, int) and isinstance(tetto, int) and giorni > tetto:



        return (
            f"FUORI REGOLA: {n} {unita} gia' presenti chiesti di nuovo in {giorni} giorni, oltre il tetto di {tetto} "
            f"giorni della finestra allargata ({riscarico})"
        )
    if n == 0:
        return "nessun elemento gia' presente chiesto di nuovo"


    margine = conto.get("nel_margine")
    margine = min(margine, n) if isinstance(margine, int) and margine > 0 else 0
    fuori = n - margine
    nel_margine = (
        f"{margine} {unita} gia' presenti chiesti di nuovo nel margine del giro del cambiato, voluto per non perdere "
        "un cambio al confine"
    )
    if riscarico == RISCARICO_INTERO_AL_GIORNO:



        if conto.get("giro_intero") is True:
            return f"{n} {unita} gia' presenti chiesti di nuovo nel giro intero del giorno, come la sorgente dichiara"
        if not fuori:
            return nel_margine
        return f"FUORI REGOLA: {fuori} {unita} gia' presenti chiesti di nuovo fuori dal giro intero del giorno"
    if riscarico == "mai":
        return f"FUORI REGOLA: {n} {unita} gia' presenti chiesti di nuovo, e la sorgente dichiara «{riscarico}»"
    if riscarico == "cambiati":
        if not fuori:
            return nel_margine
        return f"FUORI REGOLA: {fuori} {unita} gia' presenti chiesti di nuovo, e la sorgente dichiara «{riscarico}»"
    return f"{n} {unita} gia' presenti chiesti di nuovo, come la sorgente dichiara ({riscarico})"


def dopo_il_passo(
    esiti: Path,
    nome: str,
    fonte: str,
    *,
    file_conto: Path | None = None,
    non_prima_di: float | None = None,
    ora: Callable[[], datetime] = datetime.now,
    riscarico: str = "",
) -> list[str]:
    ""










    righe: list[tuple[str, str]] = []
    try:
        if file_conto is not None:
            import conto_lavoro

            conto = conto_lavoro.leggi(Path(file_conto), non_prima_di=non_prima_di)
            if conto is not None:
                righe.append(
                    (
                        "lavoro",
                        json.dumps(conto_senza_nomi(conto), ensure_ascii=False, sort_keys=True),
                    )
                )
            if riga := riga_del_riscarico(conto, riscarico):
                righe.append(("riscarico", riga))
            righe.extend((RIGA_FONTE_FERMA, v) for v in righe_fonte_ferma(conto))
        if fonte:
            rimaste = Counter(v.tipo for v in leggi(fonte, passo=nome))
            if rimaste:
                righe.append(("da riprendere", _parti(rimaste)))
            riprese = ripresi_dal(fonte, passo=nome, non_prima_di=non_prima_di)
            if riprese:
                righe.append(("ripresi", _parti(riprese)))
        if righe:
            quando = ora().strftime("%d/%m %H:%M:%S")
            with Path(esiti).open("a", encoding="utf-8") as f:
                for genere, valore in righe:
                    f.write("\t".join((quando, nome, genere, valore)) + "\n")
    except (OSError, ValueError):
        return []
    return [g for g, _ in righe]
