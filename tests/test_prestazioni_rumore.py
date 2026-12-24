""









from __future__ import annotations

import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) in sys.path:
    sys.path.remove(str(TOOLS))
sys.path.insert(0, str(TOOLS))

import rumore  # noqa: E402

TESTI = [
    ("Click here to UNSUBSCRIBE from this list", True),
    ("To Opt-Out reply STOP", True),
    ("Manage your E-mail Preferences", True),
    ("Update Your Preferences at any time", True),
    ("You are receiving this NEWSLETTER because you signed up", True),
    ("View this email in your browser", True),
    ("If you no longer wish to receive these emails", True),
    ("Per DISISCRIVERTI clicca qui", True),
    ("Cancella la tua iscrizione", True),
    ("Se non vuoi più ricevere questa mail", True),
    ("SE NON VUOI PIÙ RICEVERE QUESTA MAIL", True),
    ("Non desideri piu ricevere?", True),
    ("Visualizzala nel browser", True),
    ("Darse de BAJA", True),
    ("Cancelar tu suscripción", True),
    ("Se DÉSABONNER", True),
    ("se désinscrire", True),
    ("Newsletter ABBESTELLEN", True),
    ("Uitschrijven", True),
    ("Descadastrar", True),
    ("Ciao, ci vediamo domani alle 10 per il contratto", False),
    ("Option out of scope", False),
    ("", False),
]


def _prima(s: str) -> bool:
    return bool(rumore.UNSUB_RE.search(s))


def test_l_espressione_non_ha_lettere_maiuscole():
    ""
    senza_escape = re.sub(r"\\.", "", rumore.UNSUB_RE.pattern)
    assert senza_escape == senza_escape.lower()
    assert rumore.UNSUB_RE.flags & re.IGNORECASE


def test_stessi_esiti_sui_casi_normali():
    for testo, atteso in TESTI:
        assert rumore.testo_di_disiscrizione(testo) == _prima(testo) == atteso, testo


def test_di_massa_e_tabella_usano_la_strada_nuova():
    assert rumore.di_massa(None, "Click to Unsubscribe") is True
    assert rumore.di_massa(None, "ciao") is False
    corpo_lungo = (
        "x" * 3500 + " UNSUBSCRIBE " + "y" * 7000
    )
    assert rumore.di_massa(None, corpo_lungo) is False
    assert rumore.di_massa(None, "y" * 9000 + " Unsubscribe") is True


def test_le_sole_lettere_che_differiscono_sono_le_tre_rare():
    ""

    lettere = {c for c in re.sub(r"\\.", "", rumore.UNSUB_RE.pattern) if c.isalpha()}
    diversi = set()
    for cp in range(0x10000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        ch = chr(cp)
        for lettera in lettere:
            if ch != lettera and re.fullmatch(re.escape(lettera), ch, re.IGNORECASE):
                if ch.lower() != lettera:
                    diversi.add(ch)
    assert diversi <= {"ſ", "ı", "İ"}, sorted(map(hex, map(ord, diversi)))

    assert _prima("unſubscribe") and not rumore.testo_di_disiscrizione("unſubscribe")
    assert _prima("unsubscrıbe") and not rumore.testo_di_disiscrizione("unsubscrıbe")


def test_stessi_esiti_su_testi_a_caso():
    rnd = random.Random(1219)
    frasi = [t for t, _ in TESTI]
    for _ in range(3000):
        pezzi = [rnd.choice(frasi) for _ in range(rnd.randint(0, 3))]
        testo = " ".join(pezzi)
        testo = "".join(c.upper() if rnd.random() < 0.3 else c for c in testo)
        assert rumore.testo_di_disiscrizione(testo) == _prima(testo), testo


def test_piu_veloce_della_strada_di_prima():
    ""
    rnd = random.Random(5)
    parole = [
        "contratto",
        "riunione",
        "Domani",
        "OFFERTA",
        "preventivo",
        "grazie",
        "Saluti",
        "progetto",
    ]
    testi = [" ".join(rnd.choice(parole) for _ in range(400)) for _ in range(1500)]
    t = time.perf_counter()
    a = [_prima(s) for s in testi]
    t_prima = time.perf_counter() - t
    t = time.perf_counter()
    b = [rumore.testo_di_disiscrizione(s) for s in testi]
    t_dopo = time.perf_counter() - t
    assert a == b
    assert t_dopo * 3 < t_prima, (t_prima, t_dopo)
