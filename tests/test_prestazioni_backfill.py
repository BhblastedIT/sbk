""










from __future__ import annotations

import importlib.util
import random
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
CS = TOOLS / "cross-source"
for _p in (str(TOOLS), str(CS)):
    if _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)


def _carica(nome: str, percorso: Path):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def eb():
    return _carica("rq_entity_bridge_prestazioni", CS / "rq_entity_bridge.py")


def _resolve_di_prima(eb, bridge: dict[str, str], identifier: str) -> str | None:
    ""
    if not identifier or not identifier.strip():
        return None
    identifier = identifier.strip()
    if identifier.startswith("__"):
        return None
    if identifier in bridge:
        return bridge[identifier]
    lower = identifier.lower()
    if lower in bridge:
        return bridge[lower]
    if "@" in identifier:
        email_norm = eb._normalize_email(identifier)
        if email_norm in bridge:
            return bridge[email_norm]
        return None
    name_norm = eb._normalize_name(identifier)
    if name_norm in bridge:
        return bridge[name_norm]
    id_parts = eb._name_parts(name_norm)
    if len(id_parts) >= 2:
        candidates = []
        for key, pid in bridge.items():
            if key.startswith("__"):
                continue
            if (
                "@" in key
                or key.startswith("p_")
                or key.startswith("person_")
                or key.startswith("pu_")
            ):
                continue
            key_parts = eb._name_parts(key)
            if len(key_parts) < 2:
                continue
            if id_parts.issubset(key_parts) or key_parts.issubset(id_parts):
                candidates.append((key, pid))
        unique_pids = {pid for _, pid in candidates}
        if len(unique_pids) == 1:
            return candidates[0][1]
    return None


def _ponte_a_mano() -> dict[str, str]:
    return {
        "__stats__": "{}",
        "__built_at__": "2026-12-19T00:00:00",
        "nomea nomeb cognomea": "p_1",
        "nomea cognomea": "p_1",
        "nomed cognomeb": "p_2",
        "nomed nomee cognomeb": "p_3",
        "nomef cognomec": "p_4",
        "cognomec": "p_5",
        "p_giulia cognomec cognomed": "p_6",
        "person_luca cognomed": "p_7",
        "pu_luca cognomed": "p_8",
        "nomee.cognomed@esempio.example": "p_9",
        "nomee cognomed": "p_10",
        "nomeg cognomee": "p_11",
        "nomeh  de  cognomef": "p_12",
        "p_10": "p_10",
    }


IDENTIFICATIVI = [
    "",
    "   ",
    "__stats__",
    "Nomea Nomeb Cognomea",
    "NOMEA COGNOMEA",
    "nomea nomeb nomec cognomea",
    "nomeb cognomea",
    "nomed cognomeb cognomec",
    "nomed nomee cognomeb cognomec",
    "nomee cognomeb",
    "nomed nomee",
    "Nomed",
    "nomef cognomec cognomed",
    "nomee cognomed cognomea",
    "Nomee.Cognomed@Esempio.example",
    "nessuno@esempio.example",
    "Nomég Cognomée",
    "de cognomef",
    "nomeh cognomef",
    "sconosciuto del tutto",
    "p_10",
]


def test_resolve_stessi_esiti_della_versione_di_prima_a_mano(eb):
    ponte = _ponte_a_mano()
    for x in IDENTIFICATIVI:
        assert eb.resolve(ponte, x) == _resolve_di_prima(eb, ponte, x), x

    assert eb.resolve(ponte, "nomea nomeb nomec cognomea") == "p_1"
    assert eb.resolve(ponte, "nomee cognomeb") == "p_3"
    assert eb.resolve(ponte, "nomed cognomeb cognomec") == "p_2"
    assert eb.resolve(ponte, "nomed nomee cognomeb cognomec") is None
    assert eb.resolve(ponte, "nomeh cognomef") == "p_12"


def test_resolve_stessi_esiti_su_ponti_a_caso(eb):
    rnd = random.Random(1912)
    parole = [f"n{i}" for i in range(40)]
    for giro in range(30):
        ponte: dict[str, str] = {"__stats__": "{}"}
        for _ in range(rnd.randint(20, 300)):
            k = " ".join(rnd.sample(parole, rnd.randint(1, 4)))
            pref = rnd.choice(["", "", "", "", "p_", "pu_", "person_"])
            ponte[pref + k] = f"p_{rnd.randint(0, 25)}"
        domande = [" ".join(rnd.sample(parole, rnd.randint(1, 5))) for _ in range(200)]
        domande += [k.upper() for k in list(ponte)[:20]]
        for x in domande:
            assert eb.resolve(ponte, x) == _resolve_di_prima(eb, ponte, x), (giro, x)


def test_l_indice_si_rifa_quando_il_ponte_cambia(eb):
    ponte = _ponte_a_mano()
    assert eb.resolve(ponte, "nomei cognomeg cognomed") is None

    ponte["nomei cognomeg"] = "p_20"
    assert eb.resolve(ponte, "nomei cognomeg cognomed") == "p_20"

    altro = {k.replace("nomei", "nomel"): v for k, v in ponte.items()}
    assert len(altro) == len(ponte)
    assert eb.resolve(altro, "nomei cognomeg cognomed") is None
    assert eb.resolve(altro, "nomel cognomeg cognomed") == "p_20"


def test_resolve_non_scorre_piu_tutto_il_ponte(eb):
    ""
    rnd = random.Random(7)
    ponte = {
        f"nome{rnd.randint(0, 10**6)} cognome{rnd.randint(0, 10**6)}": f"p_{i}"
        for i in range(20_000)
    }
    domande = [f"altro{i} sconosciuto{i}" for i in range(100)]
    t = time.perf_counter()
    prima = [_resolve_di_prima(eb, ponte, x) for x in domande]
    t_prima = time.perf_counter() - t
    eb.resolve(ponte, "riscalda indice")
    t = time.perf_counter()
    dopo = [eb.resolve(ponte, x) for x in domande]
    t_dopo = time.perf_counter() - t
    assert prima == dopo
    assert t_dopo * 20 < t_prima, (t_prima, t_dopo)





@pytest.fixture
def bl(monkeypatch):
    mod = _carica("rq_scoring_blocklist_prestazioni", CS / "rq_scoring_blocklist.py")
    rumore = mod._rumore()
    assert Path(rumore.__file__).resolve().parent == TOOLS.resolve()
    tipi = {
        "a@studio.example": "rapporto",
        "info@fornitore.example": "rapporto-altra-fonte",
        "news@negozio.example": "newsletter-commerciale",
        "bot@servizio.example": "notifica-servizio",
        "x@altro.example": "sconosciuto",
    }
    monkeypatch.setattr(rumore, "tipi_mittenti", lambda percorso=None: tipi)
    return mod


INDIRIZZI = [
    "a@studio.example",
    "A@Studio.example ",
    "info@fornitore.example",
    "news@negozio.example",
    "bot@servizio.example",
    "x@altro.example",
    "billing@azienda.example",
    "qualcuno@noreply.github.com",
    "chi@mailchimp.com",
    "GitHub",
    "Tuzzo 2",
    "Persona Vera",
    "",
]
LISTA = {
    "email_prefixes": ["billing@"],
    "email_suffixes": ["@noreply.github.com"],
    "name_blocklist": ["GitHub"],
    "domain_blocklist": ["mailchimp.com"],
    "name_patterns": ["tuzzo"],
}


def test_is_blocked_stessi_esiti_e_il_modulo_si_cerca_una_volta(bl, monkeypatch):
    nuovi = [bl.is_blocked(x, LISTA) for x in INDIRIZZI]
    bl._rumore.cache_clear()
    for _ in range(200):
        for x in INDIRIZZI:
            bl.is_blocked(x, LISTA)
    info = bl._rumore.cache_info()
    assert info.misses == 1 and info.hits > 200, info

    monkeypatch.setattr(bl, "_rumore", bl._rumore.__wrapped__)
    prima = [bl.is_blocked(x, LISTA) for x in INDIRIZZI]
    assert nuovi == prima
    assert nuovi == [
        False,
        False,
        False,
        True,
        True,
        False,
        True,
        True,
        True,
        True,
        True,
        False,
        False,
    ]
