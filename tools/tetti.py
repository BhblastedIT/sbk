""














from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


MARGINE = 3

ULTIME = 10

TETTO_GIORNO_S = 24 * 3600

MARGINE_FINO_A_S = 30 * 60


@dataclass(frozen=True)
class Tetto:
    ""






    secondi: int
    da: str
    misure: int
    piu_lunga_s: float | None
    base: str


def _s(x: float) -> str:
    ""
    return f"{int(round(x)):,}".replace(",", ".")


def _misure(n: int) -> str:
    ""
    return f"{n} misura" if n == 1 else f"{n} misure"


def regola(
    oggi_s: int,
    durate: Sequence[float],
    *,
    minimo_s: int | None = None,
    perche: str = "",
    fino_a_s: int | None = None,
    scadenza_s: float | None = None,
) -> Tetto:
    ""



    valide: list[float] = []
    for d in durate or ():
        try:
            v = float(d)
        except (TypeError, ValueError):
            continue
        if v >= 0:
            valide.append(v)
    ultime = valide[-ULTIME:]
    piu_lunga = max(ultime) if ultime else None
    n = len(ultime)

    candidati: list[tuple[int, str, str]] = [
        (
            int(oggi_s),
            "oggi",
            f"today's number, the longest of {_misure(n)} is {_s(piu_lunga)} s"
            if piu_lunga is not None
            else "today's number, no measure",
        )
    ]
    if fino_a_s:
        candidati.append(
            (
                int(fino_a_s) + MARGINE_FINO_A_S,
                "fino_a",
                f"stops on its own at {_s(fino_a_s)} s, plus half an hour to close",
            )
        )
    if piu_lunga is not None:
        calcolato = min(TETTO_GIORNO_S, int(round(MARGINE * piu_lunga)))
        tagliato = " (at most one day)" if MARGINE * piu_lunga > TETTO_GIORNO_S else ""
        candidati.append(
            (
                calcolato,
                "misure",
                f"{MARGINE} × {_s(piu_lunga)} s, la piu' lunga di {_misure(n)}{tagliato}",
            )
        )

    secondi, da, base = max(candidati, key=lambda c: c[0])
    if minimo_s and minimo_s >= secondi:
        secondi, da, base = int(minimo_s), "minimo", f"minimo dichiarato, {perche}".rstrip(", ")
    if scadenza_s is not None and scadenza_s < secondi:
        limite = max(int(scadenza_s), int(minimo_s or 0))
        if limite < secondi:
            secondi, da, base = (
                limite,
                "scadenza" if limite == int(scadenza_s) else "minimo",
                "the time left before the run deadline"
                if limite == int(scadenza_s)
                else f"minimo dichiarato, {perche}".rstrip(", "),
            )
    return Tetto(secondi=secondi, da=da, misure=n, piu_lunga_s=piu_lunga, base=base)


def fino_a(args: Sequence[str]) -> int | None:
    ""
    args = list(args or ())
    for i, a in enumerate(args[:-1]):
        if a == "--fino-a":
            try:
                return int(args[i + 1])
            except ValueError:
                return None
    return None
