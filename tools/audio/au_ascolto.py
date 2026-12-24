#!/usr/bin/env python3
""































































from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audio import au_scheda as S  # noqa: E402
from audio import au_segni as G  # noqa: E402
from audio import au_trascrivi as TR  # noqa: E402




VERSIONE = 3

PEZZI = 10

PEZZO_S = 30.0

ATTESA_S = float(os.environ.get("SB_AUDIO_ASCOLTO_ATTESA_S") or 120)

FATTO = "ascolto.json"

LINGUE_DEL_TESTO = ("it", "en")

CONFRONTI = ("d_accordo", "testo_in_altra_lingua", "testo_misto", "non_si_sa")


MARGINE_S = 15.0

LETTERE_MINIME = 4

DISTINTE_PER_CONFRONTO = 5

TESTO_RICETTA = "trascrizione.txt"


CARTELLA_ASCOLTO = "ascolto"
TOLTI = "tolti"


@dataclass
class Pezzo:
    ""

    da_s: float
    a_s: float

    lingua: str = ""

    sicurezza: float | None = None

    voce_s: float | None = None

    parole: int = 0
    lingua_letta: str = ""

    esito: str = ""
    secondi: float | None = None
    picco_mb: float | None = None
    modello: str = ""




    sentite: frozenset[str] = field(default_factory=frozenset, repr=False, compare=False)

    def a_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("sentite", None)
        return d


@dataclass
class Ascolto:
    ""

    durata_s: float | None
    pezzi: list[Pezzo] = field(default_factory=list)

    lingua: str = ""

    lingue: dict[str, int] = field(default_factory=dict)

    cambi: list[list[Any]] = field(default_factory=list)

    fermato: str = ""

    secondi_muro: float = 0.0
    versione: int = VERSIONE

    tolti: int = 0

    def a_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["pezzi"] = [p.a_dict() for p in self.pezzi]
        return d





def scegli_pezzi(
    durata_s: float | None, pezzi: int = PEZZI, lungo: float = PEZZO_S, inizio_s: float = 0.0
) -> list[tuple[float, float]]:
    ""



    if not durata_s or durata_s <= 0 or pezzi <= 0 or lungo <= 0:
        return []
    if durata_s <= pezzi * lungo:
        out = []
        da = 0.0
        while da < durata_s - 1e-9:
            out.append((round(inizio_s + da, 3), round(inizio_s + min(durata_s, da + lungo), 3)))
            da += lungo
        return out
    if pezzi == 1:
        return [(round(inizio_s, 3), round(inizio_s + lungo, 3))]
    passo = (durata_s - lungo) / (pezzi - 1)
    return [
        (round(inizio_s + i * passo, 3), round(inizio_s + i * passo + lungo, 3))
        for i in range(pezzi)
    ]


def tratto_comune(
    durata_audio_s: float | None, durata_testo_s: float | None, scarto_s: float = 0.0
) -> tuple[float, float] | None:
    ""


    if not durata_audio_s or not durata_testo_s:
        return None
    da = max(0.0, -scarto_s)
    a = min(float(durata_audio_s), float(durata_testo_s) - scarto_s)
    return (round(da, 3), round(a, 3)) if a > da else None


def lingua_del_pezzo(esito: dict[str, Any], voce_minima_s: float) -> tuple[str, str]:
    ""

    e = str((esito or {}).get("esito") or "")
    if e != "ok":
        return "", e or "senza_esito"
    voce = esito.get("voce_s")
    if voce is not None and float(voce) == 0:
        return "", "senza_voce"
    if voce is not None and float(voce) < voce_minima_s:
        return "", "poca_voce"
    return str(esito.get("lingua") or ""), "ok"


def riassumi(pezzi: Iterable[Pezzo]) -> tuple[str, dict[str, int], list[list[Any]]]:
    ""
    con = [(i, p.lingua) for i, p in enumerate(pezzi) if p.lingua]
    conta = Counter(lg for _, lg in con)
    if not con:
        return "", {}, []
    ordine = {lg: k for k, (_, lg) in reversed(list(enumerate(con)))}
    vince = max(conta, key=lambda lg: (conta[lg], -ordine[lg]))
    cambi = [[i, prima, dopo] for (_, prima), (i, dopo) in zip(con, con[1:]) if prima != dopo]
    return vince, dict(sorted(conta.items())), cambi


def _battute(battute: Iterable[Any]) -> list[tuple[float | None, str]]:
    out: list[tuple[float | None, str]] = []
    for b in battute:
        if isinstance(b, dict):
            out.append((b.get("da_s"), str(b.get("testo") or "")))
        elif isinstance(b, tuple | list):
            out.append((b[0], str(b[1] or "")))
        else:
            out.append((getattr(b, "da_s", None), str(getattr(b, "testo", "") or "")))
    return out


def confronta(
    pezzi: Iterable[Pezzo], battute: Iterable[Any], scarto_s: float = 0.0
) -> list[dict[str, Any]]:
    ""
















    righe = [(float(t), testo) for t, testo in _battute(battute) if t is not None]
    mezza = G.FINESTRA_S / 2
    out = []
    for i, p in enumerate(pezzi):
        centro = (p.da_s + p.a_s) / 2 + scarto_s
        parole = [
            w
            for t, testo in righe
            if centro - mezza <= t < centro + mezza
            for w in G.parole_di(testo)
        ]
        letta = G.lingua_letta(parole)
        t0, t1 = p.da_s + scarto_s - MARGINE_S, p.a_s + scarto_s + MARGINE_S
        distinte = {
            w
            for t, testo in righe
            if t0 <= t < t1
            for w in G.parole_di(testo)
            if len(w) >= LETTERE_MINIME
        }
        sentite = getattr(p, "sentite", None) or frozenset()
        in_comune = (
            round(len(distinte & sentite) / len(distinte), 2)
            if sentite and len(distinte) >= DISTINTE_PER_CONFRONTO
            else None
        )
        if not p.lingua or p.lingua not in LINGUE_DEL_TESTO or not letta:
            esito = "non_si_sa"
        elif letta == p.lingua:
            esito = "d_accordo"
        elif letta in LINGUE_DEL_TESTO:
            esito = "testo_in_altra_lingua"
        else:
            esito = "testo_misto"
        out.append(
            {
                "pezzo": i,
                "da_s": p.da_s,
                "a_s": p.a_s,
                "testo_da_s": round(centro - mezza, 1),
                "testo_a_s": round(centro + mezza, 1),
                "parlata": p.lingua,
                "letta": letta,
                "parole_testo": len(parole),
                "esito": esito,
                "distinte_testo": len(distinte),
                "in_comune": in_comune,
            }
        )
    return out





def motore_ricetta(
    ricetta: Any, attesa_s: float = ATTESA_S
) -> Callable[[Path, Path], dict[str, Any]]:
    ""


    if hasattr(ricetta, "LINGUA_OWNER"):
        ricetta.LINGUA_OWNER = "auto"

    def motore(taglio: Path, cartella: Path) -> dict[str, Any]:
        wav, err = ricetta.wav_di(taglio, cartella)
        if not wav:
            return {"esito": f"audio error {str(err)[:200]}"}
        return ricetta.whisper(wav, cartella, attesa_s)

    return motore


def _sentite_dal_file(f: Path) -> frozenset[str]:
    ""
    try:
        return frozenset(G.parole_di(f.read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return frozenset()


def _voce_minima(ricetta: Any) -> float:
    ""
    try:
        return float(getattr(getattr(ricetta, "sc", None), "VOCE_MINIMA_S", 0) or 0)
    except (TypeError, ValueError):
        return 0.0


def ascolta(
    audio: Path,
    durata_s: float | None = None,
    *,
    cartella: Path,
    ricetta: Any = None,
    motore: Callable[[Path, Path], dict[str, Any]] | None = None,
    taglia_pezzo: Callable[[Path, Path, float, float | None], Path] = TR.taglia,
    pezzi: int = PEZZI,
    lungo: float = PEZZO_S,
    voce_minima_s: float | None = None,
    tratto: tuple[float, float] | None = None,
    togli: bool = False,
) -> Ascolto:
    ""






    t0 = time.monotonic()
    if motore is None or durata_s is None:
        ricetta = ricetta if ricetta is not None else TR.carica_ricetta()
    if voce_minima_s is None:
        voce_minima_s = _voce_minima(ricetta)
    if durata_s is None:
        try:
            durata_s = ricetta.durata(audio)

        except Exception:  # noqa: BLE001
            durata_s = None
    if motore is None:
        motore = motore_ricetta(ricetta)
    fuori = Ascolto(durata_s=durata_s)
    if tratto is not None:
        da0 = max(0.0, float(tratto[0]))
        a0 = min(float(durata_s), float(tratto[1])) if durata_s else float(tratto[1])
        piano = scegli_pezzi(a0 - da0, pezzi, lungo, da0) if a0 > da0 else []
    else:
        piano = scegli_pezzi(durata_s, pezzi, lungo)
    for i, (da, a) in enumerate(piano):


        pd = cartella / f"pezzo-{round(da * 1000):09d}-{round(a * 1000):09d}"
        fatto = pd / FATTO
        if fatto.is_file():
            try:
                gia = Pezzo(**json.loads(fatto.read_text(encoding="utf-8")))
            except (OSError, ValueError, TypeError):
                gia = None

            if gia is not None and (gia.da_s, gia.a_s) == (da, a):
                gia.sentite = _sentite_dal_file(pd / TESTO_RICETTA)
                fuori.pezzi.append(gia)
                continue
        try:
            taglio = taglia_pezzo(audio, pd, da, a - da)
            esito = motore(taglio, pd)

        except Exception as e:  # noqa: BLE001
            esito = {"esito": f"errore {type(e).__name__}"}
        lingua, stato = lingua_del_pezzo(esito, voce_minima_s)
        parole = G.parole_di(str((esito or {}).get("testo") or ""))
        p = Pezzo(
            da_s=da,
            a_s=a,
            lingua=lingua,
            sicurezza=esito.get("sicurezza_lingua"),
            voce_s=esito.get("voce_s"),
            parole=len(parole),
            lingua_letta=G.lingua_letta(parole),
            esito=stato,
            secondi=esito.get("secondi"),
            picco_mb=esito.get("picco_mb"),
            modello=str(esito.get("modello") or ""),
            sentite=frozenset(parole),
        )
        fuori.pezzi.append(p)
        if stato.startswith("rimandata"):
            fuori.fermato = "rimandata"
            break
        pd.mkdir(parents=True, exist_ok=True)
        fatto.write_text(json.dumps(p.a_dict(), ensure_ascii=False) + "\n", encoding="utf-8")
    fuori.lingua, fuori.lingue, fuori.cambi = riassumi(fuori.pezzi)
    if togli and not fuori.fermato:
        fuori.tolti = sum(
            togli_lavoro(cartella, cartella / f"pezzo-{round(da * 1000):09d}-{round(a * 1000):09d}")
            for da, a in piano
        )
    fuori.secondi_muro = round(time.monotonic() - t0, 1)
    return fuori


def togli_lavoro(cartella: Path, pezzo: Path) -> int:
    ""



    try:
        da_spostare = sorted(f for f in pezzo.iterdir() if f.name != FATTO)
    except OSError:
        return 0
    if not da_spostare:
        return 0
    dove = cartella / TOLTI / pezzo.name
    n = 2
    while dove.exists():
        dove = cartella / TOLTI / f"{pezzo.name}-{n}"
        n += 1
    dove.mkdir(parents=True)
    for f in da_spostare:
        os.replace(f, dove / f.name)
    return len(da_spostare)


def cartella_lavoro(cattura_id: str, radice: Path | None = None) -> Path:
    ""




    _, sep, chiave = cattura_id.partition(":")
    if not sep or not TR.CHIAVE_CHIAMATA.fullmatch(chiave or ""):
        raise ValueError(f"not a capture id: {cattura_id!r}")
    return S.percorso("zona_trascrivi", radice or S.radice_dato()) / CARTELLA_ASCOLTO / chiave


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description="listens to scattered pieces of an audio and tells the language of each"
    )
    ap.add_argument("audio", type=Path)
    dove = ap.add_mutually_exclusive_group(required=True)
    dove.add_argument(
        "--cartella",
        type=Path,
        help="dove scrivere i pezzi (unico posto in cui scrive)",
    )
    dove.add_argument(
        "--cattura",
        help="the id of the capture to judge: the pieces go in audio/trascrivi/ascolto/<chiave>/ (level 4)",
    )
    ap.add_argument(
        "--togli",
        action="store_true",
        help="once listening is done, moves cuts, wav and whisper text to tolti/: only ascolto.json remains",
    )
    ap.add_argument("--durata", type=float, default=None, help="la durata in secondi, se si sa")
    ap.add_argument(
        "--da", type=float, default=None, help="start of the stretch to listen to, in seconds"
    )
    ap.add_argument(
        "--a", type=float, default=None, help="end of the stretch to listen to, in seconds"
    )
    a = ap.parse_args(argv)
    tratto = (a.da or 0.0, a.a) if a.a is not None else None
    try:
        cartella = a.cartella if a.cartella is not None else cartella_lavoro(a.cattura)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    ascolto = ascolta(a.audio, a.durata, cartella=cartella, tratto=tratto, togli=a.togli)
    print(json.dumps(ascolto.a_dict(), ensure_ascii=False))
    return 75 if ascolto.fermato else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
