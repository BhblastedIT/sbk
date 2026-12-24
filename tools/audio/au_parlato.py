""











































from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass



VERSIONE = 2

MIN_RARE = 15

LETTERE_RARA = 6

MAX_RIPETIZIONI = 8

FINESTRA_S = 900
PASSO_S = 5






SOGLIA_TERNE = 15
BASE_TERNE_MAX = 8

MAX_RIPETIZIONI_TERNA = 5

PASSO_TERNE_S = 30

_PAROLA = re.compile(r"[a-zàèéìòù]{4,}")
_PAROLA_TERNA = re.compile(r"[a-zàèéìòùäöüß]{3,}")


def parole_da_testo(testo: str | None) -> list[str]:
    ""
    return _PAROLA.findall((testo or "").lower())


def da_battute(battute: Iterable[tuple[float, str, str]]) -> list[tuple[float, str, str]]:
    ""
    fuori: list[tuple[float, str, str]] = []
    for t, voce, testo in battute:
        for w in parole_da_testo(testo):
            fuori.append((t, voce, w))
    return fuori


@dataclass(frozen=True)
class Prova:
    ""

    parole_rare: int
    scarto_s: float | None
    in_comune_s: float | None = None

    @property
    def passa(self) -> bool:
        return self.parole_rare >= MIN_RARE

    def a_dict(self) -> dict:
        return {
            "metodo": "parlato_comune",
            "versione": VERSIONE,
            "parole_rare": self.parole_rare,
            "scarto_s": self.scarto_s,
            "in_comune_s": self.in_comune_s,
        }


def parlato_comune(
    parole_a: Iterable[tuple[float, str, str]],
    parole_b: Iterable[tuple[float, str, str]],
    finestra: float | None = FINESTRA_S,
) -> Prova:
    ""




    per_parola: dict[str, list[float]] = defaultdict(list)
    tempi_b: list[float] = []
    for tt, _voce, w in parole_b:
        tempi_b.append(tt)
        if len(w) >= LETTERE_RARA:
            per_parola[w].append(tt)
    viste: set[tuple[float, str]] = set()
    tempi_a: list[float] = []
    scarti: Counter = Counter()
    for ta, _voce, w in parole_a:
        tempi_a.append(ta)
        if (ta, w) in viste:
            continue
        viste.add((ta, w))
        occorrenze = per_parola.get(w)
        if len(w) < LETTERE_RARA or not occorrenze or len(occorrenze) > MAX_RIPETIZIONI:
            continue
        for tt in occorrenze:
            d = tt - ta
            if finestra is None or abs(d) <= finestra:
                scarti[round(d / PASSO_S) * PASSO_S] += 1
    if not scarti:
        return Prova(0, None, None)
    scarto, n = max(
        (
            (k, scarti[k] + scarti.get(k - PASSO_S, 0) + scarti.get(k + PASSO_S, 0))
            for k in sorted(scarti)
        ),
        key=lambda x: x[1],
    )
    in_comune = None
    if tempi_a and tempi_b:
        a0, a1 = min(tempi_a) + scarto, max(tempi_a) + scarto
        b0, b1 = min(tempi_b), max(tempi_b)
        in_comune = max(0.0, min(a1, b1) - max(a0, b0))
    return Prova(n, float(scarto), in_comune)


def _terne(testo: str) -> set[tuple[str, str, str]]:
    w = _PAROLA_TERNA.findall((testo or "").lower())
    return set(zip(w, w[1:], w[2:]))


def _terne_verso(
    battute_a: list[tuple[float, str, str]], battute_b: list[tuple[float, str, str]]
) -> int:
    ""
    indice: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for t, _voce, testo in battute_b:
        for x in _terne(testo):
            indice[x].append(t)
    voti: Counter = Counter()
    for t, _voce, testo in battute_a:
        for x in _terne(testo):
            occorrenze = indice.get(x)
            if not occorrenze or len(occorrenze) > MAX_RIPETIZIONI_TERNA:
                continue
            for tb in occorrenze:
                voti[round((tb - t) / PASSO_TERNE_S)] += 1
    if not voti:
        return 0
    return max(voti[k] + voti.get(k - 1, 0) + voti.get(k + 1, 0) for k in voti)


def terne_comuni(
    battute_a: Iterable[tuple[float, str, str]], battute_b: Iterable[tuple[float, str, str]]
) -> int:
    ""




    a = [x for x in battute_a if (x[2] or "").strip()]
    b = [x for x in battute_b if (x[2] or "").strip()]
    if not a or not b:
        return -1
    return max(_terne_verso(a, b), _terne_verso(b, a))


def _terne_verso_scarto(
    battute_a: list[tuple[float, str, str]], battute_b: list[tuple[float, str, str]]
) -> tuple[int, float | None]:
    ""

    indice: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for t, _voce, testo in battute_b:
        for x in _terne(testo):
            indice[x].append(t)
    voti: Counter = Counter()
    differenze: dict[int, list[float]] = defaultdict(list)
    for t, _voce, testo in battute_a:
        for x in _terne(testo):
            occorrenze = indice.get(x)
            if not occorrenze or len(occorrenze) > MAX_RIPETIZIONI_TERNA:
                continue
            for tb in occorrenze:
                k = round((tb - t) / PASSO_TERNE_S)
                voti[k] += 1
                differenze[k].append(tb - t)
    if not voti:
        return 0, None
    k, n = max(
        ((k, voti[k] + voti.get(k - 1, 0) + voti.get(k + 1, 0)) for k in sorted(voti)),
        key=lambda x: x[1],
    )
    vicine = sorted(d for j in (k - 1, k, k + 1) for d in differenze.get(j, []))
    return n, float(vicine[len(vicine) // 2])


def terne_e_scarto(
    battute_a: Iterable[tuple[float, str, str]], battute_b: Iterable[tuple[float, str, str]]
) -> tuple[int, float | None]:
    ""



    a = [x for x in battute_a if (x[2] or "").strip()]
    b = [x for x in battute_b if (x[2] or "").strip()]
    if not a or not b:
        return -1, None
    na, sa = _terne_verso_scarto(a, b)
    nb, sb = _terne_verso_scarto(b, a)
    if nb > na:
        return nb, (-sb if sb is not None else None)
    return na, sa


def passa_tutto(parole_rare: int, terne: int | None) -> bool:
    ""


    del parole_rare
    return terne is not None and terne >= SOGLIA_TERNE


def si_sovrappongono(a0: float, a1: float, b0: float, b1: float) -> bool:
    ""

    if a1 < a0 or b1 < b0:
        return False
    return min(a1, b1) - max(a0, b0) >= max(60.0, 0.2 * min(a1 - a0, b1 - b0))
