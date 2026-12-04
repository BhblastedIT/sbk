""

















from __future__ import annotations

import re
from collections.abc import Iterable


RITMO_PAROLE_S = 1.5

TETTO_BATTUTA_S = 60.0

_PAROLA = re.compile(r"\w+")


def secondi_battuta(distanza_s: float | None, testo: str) -> float:
    ""

    per_parole = len(_PAROLA.findall(testo or "")) / RITMO_PAROLE_S
    limite = min(per_parole, TETTO_BATTUTA_S)
    if distanza_s is None:
        return limite
    return max(0.0, min(distanza_s, limite))


def minuti_da_inizi(battute: Iterable[tuple[float, str, str]]) -> dict[str, float]:
    ""

    righe = sorted(
        ((float(t), i, v, x) for i, (t, v, x) in enumerate(battute)), key=lambda r: (r[0], r[1])
    )
    out: dict[str, float] = {}
    for j, (t, _i, voce, testo) in enumerate(righe):
        dopo = righe[j + 1][0] - t if j + 1 < len(righe) else None

        if dopo is not None and dopo <= 0:
            dopo = None
        out[voce] = out.get(voce, 0.0) + secondi_battuta(dopo, testo)
    return {v: in_minuti(s) for v, s in out.items()}


def in_minuti(secondi: float) -> float:
    ""

    if secondi <= 0:
        return 0.0
    return max(0.01, round(secondi / 60, 2))
