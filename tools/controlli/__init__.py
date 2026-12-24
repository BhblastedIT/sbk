""











from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass, field


NOTE: tuple[str, ...] = (
    "niente_di_nuovo",
    "nuovi",
    "primo_giro",
    "aspetta_run",
    "rilettura",
    "occupata",
    "memoria",
    "cursore_scaduto",
    "accesso_scaduto",
    "limite",
    "rete",
    "errore",
    "spenti",
)

NON_CONTANO: frozenset[str] = frozenset(
    {"aspetta_run", "rilettura", "occupata", "memoria", "rete", "spenti"}
)

FALLITE: frozenset[str] = frozenset({"accesso_scaduto", "limite", "errore"})


@dataclass(frozen=True)
class Esito:
    ""



    nota: str
    nuovi: int = 0
    cursore: dict = field(default_factory=dict)
    argomenti: dict = field(default_factory=dict)
    passi: tuple[str, ...] = ()
    conti: dict = field(default_factory=dict)
    errore: str = ""

    def __post_init__(self) -> None:
        if self.nota not in NOTE:
            raise ValueError(f"unknown note: {self.nota!r}")


Controllo = Callable[..., Esito]

TIPI: dict[str, Controllo] = {}


def _firma(f: Callable) -> str:
    return f"{getattr(f, '__module__', '')}.{getattr(f, '__qualname__', '')}:{inspect.signature(f)}"


def registra_tipo(nome: str, funzione: Controllo) -> None:
    ""

    if not nome:
        raise ValueError("check type without a name")
    prima = TIPI.get(nome)
    if prima is not None and _firma(prima) != _firma(funzione):
        raise ValueError(f"the check type {nome!r} is already declared with another function")
    TIPI[nome] = funzione


_MOTIVI_DI_RITMO = frozenset({"rateLimitExceeded", "userRateLimitExceeded", "ratelimited"})
_ERRORI_DI_RETE = frozenset(
    {"ServerNotFoundError", "URLError", "RemoteDisconnected", "ConnectTimeout"}
)


def stato_http(e: BaseException) -> int | None:
    ""
    resp = getattr(e, "resp", None)
    for v in (getattr(resp, "status", None), getattr(e, "status", None), getattr(e, "code", None)):
        try:
            if v is not None:
                return int(v)
        except (TypeError, ValueError):
            continue
    return None


def motivo(e: BaseException) -> str:
    ""
    m = getattr(e, "motivo", "") or ""
    if m:
        return str(m)
    for d in getattr(e, "error_details", None) or []:
        if isinstance(d, dict) and d.get("reason"):
            return str(d["reason"])
    return ""


def nota_di_errore(e: BaseException) -> str:
    ""
    if isinstance(e, ConnectionError | TimeoutError) or type(e).__name__ in _ERRORI_DI_RETE:
        return "rete"
    codice, perche = stato_http(e), motivo(e)
    if codice == 429 or perche in _MOTIVI_DI_RITMO:
        return "limite"
    if codice in (401, 403) or perche in (
        "invalid_auth",
        "token_expired",
        "not_authed",
        "token_revoked",
    ):
        return "accesso_scaduto"
    return "errore"


def impronta(nome: str) -> str:
    ""
    import hashlib

    return hashlib.sha1(nome.encode("utf-8")).hexdigest()[:12]


def peggiore(note: list[str]) -> str:
    ""
    for n in ("accesso_scaduto", "limite", "errore", "rete"):
        if n in note:
            return n
    return "errore"


def carica_tipi() -> dict[str, Controllo]:
    ""
    from controlli import calendario, slack  # noqa: F401



    return TIPI
