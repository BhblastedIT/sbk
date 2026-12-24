""













from __future__ import annotations

import json
import random
import time
from collections.abc import Callable, Sequence
from typing import TypeVar

T = TypeVar("T")


ATTESE_S: tuple[float, ...] = (5, 15, 45, 90, 180)

MOTIVI_DI_RITMO = frozenset({"rateLimitExceeded", "userRateLimitExceeded"})

PAROLA_NON_ENTRA = "non_entra"


def stato_http(e: BaseException) -> int:
    ""
    try:
        return int(getattr(getattr(e, "resp", None), "status", 0) or 0)
    except (TypeError, ValueError):
        return 0


def _motivi_dal_corpo(contenuto: object) -> list[str]:
    if isinstance(contenuto, bytes):
        contenuto = contenuto.decode("utf-8", errors="replace")
    if not isinstance(contenuto, str) or not contenuto.strip():
        return []
    try:
        dati = json.loads(contenuto)
    except ValueError:
        return []
    errore = dati.get("error") if isinstance(dati, dict) else None
    if not isinstance(errore, dict):
        return []
    out: list[str] = []
    for chiave in ("errors", "details"):
        for voce in errore.get(chiave) or []:
            if isinstance(voce, dict) and isinstance(voce.get("reason"), str):
                out.append(voce["reason"])
    return out


def motivo(e: BaseException) -> str:
    ""



    dettagli = getattr(e, "error_details", None)
    if isinstance(dettagli, list):
        for voce in dettagli:
            if isinstance(voce, dict) and isinstance(voce.get("reason"), str) and voce["reason"]:
                return voce["reason"]
    motivi = _motivi_dal_corpo(getattr(e, "content", None))
    return next((m for m in motivi if m), "")


def di_rete(e: BaseException) -> bool:
    ""
    try:
        import posta_giro
    except ImportError:
        return False
    return bool(posta_giro.e_errore_di_rete(e))


def di_ritmo(e: BaseException) -> bool:
    ""
    st = stato_http(e)
    return st == 429 or (st == 403 and motivo(e) in MOTIVI_DI_RITMO)


def non_entra(e: BaseException) -> bool:
    ""

    nome = type(e).__name__
    if nome == "RefreshError":
        return True
    testo = f"{nome} {getattr(e, 'args', '')}"
    if "invalid_grant" in testo or "unauthorized_client" in testo:
        return True
    st = stato_http(e)
    return st == 401 or (st == 403 and not di_ritmo(e))


def da_ripetere(e: BaseException) -> bool:
    ""
    st = stato_http(e)
    return st == 429 or 500 <= st < 600 or di_ritmo(e) or di_rete(e)


def parola_errore(e: BaseException) -> str:
    ""

    st = stato_http(e)
    if st:
        m = motivo(e)
        return f"http_{st}_{m}" if m else f"http_{st}"
    if di_rete(e):
        return "rete"
    if non_entra(e):
        return PAROLA_NON_ENTRA
    return type(e).__name__


def con_tentativi(
    fn: Callable[[], T],
    *,
    attese: Sequence[float] = ATTESE_S,
    dormi: Callable[[float], None] = time.sleep,
    da_ripetere: Callable[[BaseException], bool] = da_ripetere,
    sobbalzo: Callable[[], float] = lambda: random.uniform(0, 1),
    avvisa: Callable[[str], None] | None = None,
) -> T:
    ""

    for i, attesa in enumerate((*attese, None)):
        try:
            return fn()

        except Exception as e:  # noqa: BLE001
            if attesa is None or not da_ripetere(e):
                raise
            if avvisa is not None:
                avvisa(
                    f"Google ha risposto {parola_errore(e)}, riprovo fra {attesa} s (tentativo {i + 2})"
                )
            dormi(float(attesa) + max(0.0, float(sobbalzo())))
    raise AssertionError("unreachable")  # pragma: no cover
