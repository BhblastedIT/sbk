""



















from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from audio import au_scheda as S

ESTENSIONI = (".srt", ".vtt", ".txt")

_RX_CUE = re.compile(
    r"^\s*((?:\d+:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?)\s*-->\s*((?:\d+:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?)"
)
_RX_VOCE_VTT = re.compile(r"<v(?:\.[^ >]+)?\s+([^>]+)>")
_RX_TAG = re.compile(r"</?[^>]+>")

_RX_NOME = re.compile(r"^([A-ZÀ-Ý][^:\n]{0,39}):\s+(.+)$")

_RX_ORA_TXT = re.compile(r"^\s*[\[(]?((?:\d+:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?)[\])]?\s*[-–:]?\s*")

_RX_GENERICA = re.compile(
    r"^(speaker|relatore|parlante|oratore|persona|voce|voice|spk)[\s_-]*\d+$", re.I
)


def secondi(t: str) -> float | None:
    ""
    pezzi = t.strip().replace(",", ".").split(":")
    try:
        valori = [float(x) for x in pezzi]
    except ValueError:
        return None
    s = 0.0
    for v in valori:
        s = s * 60 + v
    return s


def voce_generica(nome: str) -> bool:
    ""
    return bool(_RX_GENERICA.match(nome.strip()))


def _chi(testo: str) -> tuple[str, str]:
    ""
    m = _RX_NOME.match(testo.strip())
    if m and not re.match(r"^\d", m.group(1)):
        return m.group(1).strip(), m.group(2).strip()
    return "", testo.strip()


def _cues(txt: str) -> list[S.Battuta]:
    ""
    out: list[S.Battuta] = []
    for blocco in re.split(r"\n\s*\n", txt.replace("\r\n", "\n").replace("\r", "\n")):
        righe = [r for r in blocco.split("\n") if r.strip()]
        i = next((k for k, r in enumerate(righe) if _RX_CUE.match(r)), None)
        if i is None:
            continue
        m = _RX_CUE.match(righe[i])
        corpo = " ".join(righe[i + 1 :]).strip()
        if not corpo:
            continue
        voce = ""
        if mv := _RX_VOCE_VTT.search(corpo):
            voce = mv.group(1).strip()
        corpo = " ".join(_RX_TAG.sub("", corpo).split())
        if not voce:
            voce, corpo = _chi(corpo)
        if corpo:
            out.append(
                S.Battuta(voce=voce, testo=corpo, da_s=secondi(m.group(1)), a_s=secondi(m.group(2)))
            )
    return out



VOLTE_NOME_TXT = 2


def _righe_txt(txt: str) -> list[S.Battuta]:
    ""





    out: list[S.Battuta] = []
    col_orario: list[bool] = []
    ora: float | None = None
    blocco = False
    for riga in txt.replace("\r\n", "\n").split("\n"):
        r = riga.strip()
        if not r:
            continue
        orario_qui = blocco
        if m := _RX_ORA_TXT.match(r):
            t = secondi(m.group(1))
            resto = r[m.end() :].strip()
            if t is not None:
                ora = t
                orario_qui = True
            r = resto

            blocco = not r and t is not None
            if not r:
                continue
        voce, frase = _chi(r)
        if not frase:
            continue
        if not voce and out and out[-1].da_s == ora and out[-1].voce:

            out[-1].testo = f"{out[-1].testo} {frase}"
            continue
        out.append(S.Battuta(voce=voce, testo=frase, da_s=ora))
        col_orario.append(orario_qui)
    volte: dict[str, int] = {}
    for b in out:
        if b.voce:
            volte[b.voce] = volte.get(b.voce, 0) + 1
    for b, orario in zip(out, col_orario, strict=True):
        if b.voce and not orario and not voce_generica(b.voce) and volte[b.voce] < VOLTE_NOME_TXT:
            b.testo, b.voce = f"{b.voce}: {b.testo}", ""

    for k, b in enumerate(out):
        if b.da_s is None:
            continue
        dopo = next((x.da_s for x in out[k + 1 :] if x.da_s is not None and x.da_s > b.da_s), None)
        b.a_s = dopo
    return out


def leggi_testo(txt: str, estensione: str) -> dict[str, Any]:
    ""
    est = estensione.lower()
    if est not in ESTENSIONI:
        raise ValueError(f"format not read: {estensione!r}")
    battute = _cues(txt) if est in (".srt", ".vtt") else _righe_txt(txt)
    con_tempo = [b for b in battute if b.da_s is not None]
    if est in (".srt", ".vtt") and con_tempo:
        tempi = "inizio_e_fine"
    elif con_tempo:
        tempi = "ogni_tanto" if len(con_tempo) < len(battute) else "solo_inizio"
    else:
        tempi = "nessuno"
    voci = list(dict.fromkeys(b.voce for b in battute if b.voce))
    fine = max((b.a_s or b.da_s or 0.0 for b in con_tempo), default=None)
    return {
        "battute": battute,
        "voci": voci,
        "voci_con_nome": [v for v in voci if not voce_generica(v)],
        "tempi": tempi,
        "durata_s": fine if fine else None,
    }


def leggi(p: Path) -> dict[str, Any]:
    ""
    return leggi_testo(p.read_text(encoding="utf-8-sig", errors="replace"), p.suffix)


def testo_normalizzato(txt: str) -> str:
    ""

    return " ".join(txt.replace("﻿", "").lower().split())
