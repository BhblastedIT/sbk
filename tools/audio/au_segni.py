""
















































from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any












VERSIONE = 7




PAROLE_MINIME = 80

PAROLE_PER_GIUDICARE = 300

QUOTA_INGLESE_MASSIMA = 0.35

DISTINTE_MINIME = 0.64

PEZZO_DISTINTE = 150

FINESTRA_S = 300

FINESTRE_DI_FILA = 2

PAROLE_PER_FINESTRA = 80



PASSO_FINESTRA_S = 60


PAROLE_STRANIERE_MINIME = 30


BATTUTE_DI_FILA = 2


QUOTA_INGLESE_CORTA = 0.32


PAROLE_AL_MINUTO_MASSIME = 85


PAROLE_PER_BATTUTA_MASSIME = 7



QUOTA_INGLESE_VELOCE = 0.22



PAROLE_PER_BATTUTA_VELOCE = 5.2




QUOTA_LINGUA_MINIMA = 0.10

RAPPORTO_LINGUA = 2

QUOTA_NESSUNA_LINGUA = 0.06

PAROLE_COMUNI_IT = frozenset(
    "che non di la il per è un una sono con ma come anche questo quindi però abbiamo cosa perché più poi nel della delle gli lo "
    "le si ci ho ha hai c'è fare sì allora cioè".split()
)
PAROLE_COMUNI_EN = frozenset(
    "the and is to of that it you we this for have with are but not so what they was be on in do can will just like know "
    "i'm it's that's about there your".split()
)



PAROLE_COMUNI_ES = frozenset(
    "que el los las y es en por para pero muy esta eso esto bueno entonces hay yo porque pues cuando donde todo nada algo "
    "ahora tiene puede hacer creo vamos tenemos estamos tengo ellos".split()
)



QUOTA_SPAGNOLA_MASSIMA = 0.20

PAROLA = re.compile(r"[a-zàèéìòù']+")


FONTI_CON_SEGNO = ("tactiq",)


GIUDIZI = ("sbagliata", "in_parte", "forse", "misto", "sano", "sano_corto", "non_giudicabile")

SEGNO_DEL_GIUDIZIO = {"sbagliata": "sbagliata", "in_parte": "in_parte", "forse": "forse"}

LINGUA_LETTA = {"it": "it", "en": "en", "mista": "misto", "nessuna": "altra", "poco": ""}


@dataclass
class Segni:
    ""

    giudizio: str = ""
    segno: str = ""
    lingua_letta: str = ""
    parole: int = 0
    quota_inglese: float | None = None
    quota_italiana: float | None = None
    distinte: float | None = None



    finestre: list[list[float]] = field(default_factory=list)


    finestre_tolte: list[list[float]] = field(default_factory=list)
    versione: int = VERSIONE

    def a_scheda(self) -> dict[str, Any]:
        return {
            "lingua_letta": self.lingua_letta,
            "segno_testo": self.segno,
            "segni_testo": {
                "giudizio": self.giudizio,
                "parole": self.parole,
                "quota_inglese": self.quota_inglese,
                "quota_italiana": self.quota_italiana,
                "distinte": self.distinte,
                "finestre": [list(f) for f in self.finestre],
                "finestre_tolte": [list(f) for f in self.finestre_tolte],
            },
            "versione_segni": self.versione,
        }





def parole_di(testo: str) -> list[str]:
    ""
    return PAROLA.findall((testo or "").lower())


def _conta(parole: list[str]) -> tuple[int, int, int]:
    return (
        len(parole),
        sum(1 for w in parole if w in PAROLE_COMUNI_IT),
        sum(1 for w in parole if w in PAROLE_COMUNI_EN),
    )


def _lingua(n: int, it: int, en: int) -> str:
    ""
    if n < PAROLE_MINIME:
        return "poco"
    q_it, q_en = it / n, en / n
    if q_it >= QUOTA_LINGUA_MINIMA and q_it > RAPPORTO_LINGUA * q_en:
        return "it"
    if q_en >= QUOTA_LINGUA_MINIMA and q_en > RAPPORTO_LINGUA * q_it:
        return "en"
    if q_it < QUOTA_NESSUNA_LINGUA and q_en < QUOTA_NESSUNA_LINGUA:
        return "nessuna"
    return "mista"


def lingua_letta(parole: list[str]) -> str:
    ""
    return LINGUA_LETTA[_lingua(*_conta(parole))]


def distinte_medie(parole: list[str]) -> float | None:
    ""

    passo = PEZZO_DISTINTE
    pezzi = [parole[i : i + passo] for i in range(0, len(parole) - passo + 1, passo)]
    if not pezzi:
        return None
    return sum(len(set(p)) / passo for p in pezzi) / len(pezzi)


def _spagnole(parole: list[str]) -> int:
    ""
    return sum(1 for w in parole if w in PAROLE_COMUNI_ES)


def _scatta(n: int, en: int, distinte: float | None, es: int = 0) -> bool:
    ""


    return (
        n > 0
        and en / n < QUOTA_INGLESE_MASSIMA
        and es / n < QUOTA_SPAGNOLA_MASSIMA
        and (distinte is None or distinte > DISTINTE_MINIME)
    )


def _battute(battute: Iterable[Any]) -> list[tuple[float | None, str]]:
    ""
    out: list[tuple[float | None, str]] = []
    for b in battute:
        if isinstance(b, dict):
            out.append((b.get("da_s"), str(b.get("testo") or "")))
        elif isinstance(b, tuple | list):
            out.append((b[0], str(b[1] or "")))
        else:
            out.append((getattr(b, "da_s", None), str(getattr(b, "testo", "") or "")))
    return out


def _righe(battute: Iterable[Any]) -> list[tuple[float, list[str]]]:
    ""
    return [(float(t), parole_di(testo)) for t, testo in _battute(battute) if t is not None]


def finestre_sospette(battute: Iterable[Any]) -> list[list[float]]:
    ""





    return _corse_al_primo_passo(_righe(battute))[1]


def _corse_al_primo_passo(
    righe: list[tuple[float, list[str]]],
) -> tuple[int | None, list[list[float]]]:
    ""
    for passo in range(0, FINESTRA_S, PASSO_FINESTRA_S):
        trovate = _finestre_da(righe, passo)
        if trovate:
            return passo, trovate
    return None, []


def _straniera(parole: list[str]) -> bool | None:
    ""

    if any(w in PAROLE_COMUNI_IT for w in parole):
        return False
    if any(w in PAROLE_COMUNI_EN or w in PAROLE_COMUNI_ES for w in parole):
        return True
    return None


def _finta_corta(parole: int, inglesi: int, passo: float | None, battute: int) -> bool:
    ""





    if inglesi / parole >= QUOTA_INGLESE_CORTA:
        return False
    if passo is not None and passo > PAROLE_AL_MINUTO_MASSIME:
        return False
    return not (battute and parole / battute > PAROLE_PER_BATTUTA_MASSIME)


@dataclass
class _Straniera:
    ""

    parole: list[str] = field(default_factory=list)
    tratti: list[list[float]] = field(default_factory=list)
    battute: int = 0


    passo: float | None = None


def _parte_straniera(
    righe: list[tuple[float, list[str]]], i0: int, i1: int, fine: float
) -> _Straniera:
    ""





    s = _Straniera()
    corsa: list[int] = []
    prima: list[int] = []
    conti = [0.0, 0.0]

    def chiudi() -> None:
        piena = prima + corsa
        while corsa and _straniera(righe[corsa[-1]][1]) is not True:
            corsa.pop()
        if len(corsa) < BATTUTE_DI_FILA:

            return
        da, ultimo = righe[corsa[0]][0], righe[corsa[-1]][0]
        j = piena[-1] + 1
        if j < len(righe):
            a = min(righe[j][0], fine)
        else:
            a = min(fine, ultimo + (ultimo - da) / (len(corsa) - 1))
        inizio = righe[piena[0]][0]
        s.tratti.append([inizio, max(a, inizio)])
        s.parole.extend(w for i in corsa for w in righe[i][1])
        s.battute += sum(1 for i in corsa if righe[i][1])
        conti[0] += sum(len(righe[i][1]) for i in corsa[:-1])
        conti[1] += ultimo - da

    for i in range(i0, i1):
        lato = _straniera(righe[i][1])
        if lato is False:
            chiudi()
            corsa, prima = [], []
        elif lato is True or corsa:
            corsa.append(i)
        else:
            prima.append(i)
    chiudi()
    s.passo = conti[0] / conti[1] * 60 if conti[1] > 0 else None
    return s


def _giudicate(
    righe: list[tuple[float, list[str]]], passo: int
) -> list[tuple[int, bool, list[list[float]]]]:
    ""










    ordinate = sorted(righe, key=lambda r: r[0])
    per_finestra: dict[int, list[int]] = {}
    for i, (t, _) in enumerate(ordinate):
        per_finestra.setdefault(int((t + passo) // FINESTRA_S), []).append(i)
    giudicate: list[tuple[int, bool, list[list[float]]]] = []
    for k in sorted(per_finestra):
        indici = per_finestra[k]
        p = [w for i in indici for w in ordinate[i][1]]
        n, it, en = _conta(p)
        if n < PAROLE_PER_FINESTRA:
            continue
        finestra = _secondi(k, passo)
        st = _parte_straniera(ordinate, indici[0], indici[-1] + 1, finestra[1])
        intera = _lingua(n, it, en) in ("en", "mista") and _scatta(
            n, en, distinte_medie(p), _spagnole(p)
        )
        sospetta = intera
        if len(st.parole) >= PAROLE_STRANIERE_MINIME:
            n_s, _, en_s = _conta(st.parole)
            es_s = _spagnole(st.parole)
            finta = (en_s + es_s) / n_s >= QUOTA_NESSUNA_LINGUA and _scatta(
                n_s, en_s, distinte_medie(st.parole), es_s
            )







            straniere_q = (en_s + es_s) / n_s
            brevissime = bool(st.battute) and n_s / st.battute <= PAROLE_PER_BATTUTA_VELOCE
            segni = (
                finta
                and finestra[0] == 0.0
                and (
                    n_s >= PAROLE_PER_GIUDICARE
                    or (straniere_q < QUOTA_INGLESE_CORTA and brevissime)
                    or straniere_q < QUOTA_INGLESE_VELOCE
                )
            )
            if finta and n_s < PAROLE_PER_GIUDICARE:
                finta = _finta_corta(n_s, en_s, st.passo, st.battute)




            vera = st.passo is not None and st.passo > PAROLE_AL_MINUTO_MASSIME and not segni
            sospetta = finta or (intera and not vera)

        tratti = st.tratti or [finestra]
        giudicate.append((k, sospetta, tratti if sospetta else []))
    return giudicate


def _tratti(
    righe: list[tuple[float, list[str]]], passo: int | None, finestre: list[list[float]]
) -> list[list[float]]:
    ""

    if passo is None or not finestre:
        return []
    per_finestra = {
        tuple(_secondi(k, passo)): tratti
        for k, sospetta, tratti in _giudicate(righe, passo)
        if sospetta
    }
    tutti = [t for f in finestre for t in per_finestra.get(tuple(f), [f])]




    for altro in range(0, FINESTRA_S, PASSO_FINESTRA_S):
        for k, sospetta, tratti in _giudicate(righe, altro):
            fin = _secondi(k, altro)
            if sospetta:
                tutti += [t for t in tratti if t != fin]
    tutti.sort()
    uniti: list[list[float]] = []
    for a, b in tutti:
        if uniti and a <= uniti[-1][1]:
            uniti[-1][1] = max(uniti[-1][1], b)
        else:
            uniti.append([a, b])
    return uniti


def _corse(giudicate: list[tuple[int, bool, list[list[float]]]]) -> list[list[int]]:
    ""
    corse: list[list[int]] = []
    corsa: list[int] = []
    for k, sospetta, _ in giudicate:
        if sospetta:
            corsa.append(k)
            continue
        if corsa:
            corse.append(corsa)
        corsa = []
    if corsa:
        corse.append(corsa)
    return corse


def _secondi(k: int, passo: int) -> list[float]:
    ""
    return [max(0.0, float(k * FINESTRA_S - passo)), float((k + 1) * FINESTRA_S - passo)]


def _finestre_da(righe: list[tuple[float, list[str]]], passo: int) -> list[list[float]]:
    ""
    return [
        _secondi(k, passo)
        for c in _corse(_giudicate(righe, passo))
        if len(c) >= FINESTRE_DI_FILA
        for k in c
    ]


def _finestre_sole(
    righe: list[tuple[float, list[str]]], passo_delle_corse: int | None
) -> tuple[int | None, list[list[float]]]:
    ""











    passi = (
        [passo_delle_corse]
        if passo_delle_corse is not None
        else list(range(0, FINESTRA_S, PASSO_FINESTRA_S))
    )
    for passo in passi:
        giudicate = _giudicate(righe, passo)
        sole = [
            _secondi(k, passo) for c in _corse(giudicate) if len(c) < FINESTRE_DI_FILA for k in c
        ]
        if not sole:
            continue
        sospette = [_secondi(k, passo) for k, sospetta, _ in giudicate if sospetta]
        attorno = [
            w for t, parole in righe if not any(a <= t < b for a, b in sospette) for w in parole
        ]
        if _lingua(*_conta(attorno)) == "it":
            return passo, sole
    return None, []


def _parole_nelle_finestre(
    righe: list[tuple[float | None, str]], finestre: list[list[float]], dentro: bool
) -> list[str]:
    return [
        w
        for t, testo in righe
        if t is not None and any(a <= float(t) < b for a, b in finestre) == dentro
        for w in parole_di(testo)
    ]


def _fuori_dalle_finestre(
    righe: list[tuple[float | None, str]], finestre: list[list[float]]
) -> list[str]:
    ""
    return _parole_nelle_finestre(righe, finestre, False)


def _dentro_le_finestre(
    righe: list[tuple[float | None, str]], finestre: list[list[float]]
) -> list[str]:
    ""
    return _parole_nelle_finestre(righe, finestre, True)


def _inglese_vero(parole: list[str]) -> bool:
    ""






    if len(parole) < PAROLE_PER_GIUDICARE:
        return False
    n, it, en = _conta(parole)
    return _lingua(n, it, en) == "en" and not _scatta(n, en, distinte_medie(parole))


def giudica(fonte: str, battute: Iterable[Any]) -> Segni:
    ""

    righe = _battute(battute)
    parole = [w for _, testo in righe for w in parole_di(testo)]
    n, it, en = _conta(parole)
    distinte = distinte_medie(parole)
    lt = _lingua(n, it, en)
    s = Segni(
        lingua_letta=LINGUA_LETTA[lt],
        parole=n,
        quota_inglese=round(en / n, 4) if n else None,
        quota_italiana=round(it / n, 4) if n else None,
        distinte=round(distinte, 4) if distinte is not None else None,
    )
    if fonte not in FONTI_CON_SEGNO:
        return s
    if n < PAROLE_MINIME:
        s.giudizio = "non_giudicabile"
        return s
    es = _spagnole(parole)



    verso_straniero = lt == "en" or (lt in ("mista", "nessuna") and en + es >= it)


    scatta = verso_straniero and _scatta(n, en, distinte, es)
    if n < PAROLE_PER_GIUDICARE:

        s.giudizio = "forse" if scatta else "sano_corto"
        s.segno = SEGNO_DEL_GIUDIZIO.get(s.giudizio, "")
        return s
    col_tempo = _righe(righe)
    passo, s.finestre = _corse_al_primo_passo(col_tempo)
    if (
        s.finestre
        and not scatta
        and _inglese_vero(_fuori_dalle_finestre(righe, s.finestre))
        and _lingua(*_conta(_dentro_le_finestre(righe, s.finestre))) == "en"
    ):

        s.finestre_tolte, s.finestre = s.finestre, []
    if not scatta:

        passo_sole, sole = _finestre_sole(col_tempo, passo)
        passo = passo if passo is not None else passo_sole

        s.finestre = _tratti(col_tempo, passo, sorted(s.finestre + sole))
    if scatta:
        s.giudizio = "sbagliata"
    elif s.finestre:
        s.giudizio = "in_parte"
    elif lt in ("mista", "nessuna"):
        s.giudizio = "misto"
    else:
        s.giudizio = "sano"
    s.segno = SEGNO_DEL_GIUDIZIO.get(s.giudizio, "")
    return s





def _au_ruoli() -> Any:
    try:
        from . import au_ruoli  # type: ignore[attr-defined]
    except ImportError:
        import au_ruoli  # type: ignore[no-redef]
    return au_ruoli


def parlato(battute: Iterable[Any]) -> tuple[int | None, float | None, float | None]:
    ""


    righe = []
    for b in battute:
        if isinstance(b, dict):
            righe.append((b.get("da_s"), b.get("a_s"), str(b.get("testo") or "")))
        elif isinstance(b, tuple | list):
            righe.append((b[0], b[1] if len(b) > 2 else None, str(b[-1] or "")))
        else:
            righe.append(
                (
                    getattr(b, "da_s", None),
                    getattr(b, "a_s", None),
                    str(getattr(b, "testo", "") or ""),
                )
            )
    con_tempo = [r for r in righe if r[0] is not None]
    if not con_tempo:
        return None, None, None
    R = _au_ruoli()
    passi = R.passi_da_battute(con_tempo, 0.0)
    estremi = R.parlato_estremi(passi)
    da_s, a_s = estremi if estremi else (None, None)
    return R.minuti_parlati(passi), da_s, a_s


def costanti() -> dict[str, Any]:
    ""

    out: dict[str, Any] = {}
    for nome, v in globals().items():
        if not nome.isupper() or nome.startswith("_"):
            continue
        if isinstance(v, re.Pattern):
            v = v.pattern
        elif isinstance(v, frozenset | set):
            v = sorted(v)
        elif isinstance(v, dict):
            v = dict(sorted(v.items()))
        out[nome] = v
    return out
