""









































from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

try:
    from . import au_parlato as P
    from . import au_scheda as S
except ImportError:  # pragma: no cover
    import au_parlato as P  # type: ignore[no-redef]
    import au_scheda as S  # type: ignore[no-redef]




VERSIONE = 3




ORDINE_TESTO = ("attio", "tactiq", "plaud", "gdrive", "voicememos", "porta")

ORDINE_VOCI = ("plaud", "attio", "tactiq", "gdrive", "voicememos", "porta")

FONTI_ONLINE = ("attio", "tactiq", "gdrive")

REGISTRATORI = ("plaud", "voicememos", "porta")

STATI_SENZA_PARLATO = ("solo_appunti", "solo_riassunto", "solo_avviso")

PASSO_S = 10

BATTUTA_MAX_S = 60

PAROLE_MINUTO = 5

PEZZO_MIN_MINUTI = 2

QUOTA_PARLATO_VOCI = 0.5

SOGLIA_PLAUD_TACTIQ = 1.10
PAROLE_IN_PIU_MIN = 100
PEZZO_COMUNI_MIN = 3

RARE_CON_TERNE_MIN = 5

ALLINEAMENTI_BUONI = ("parlato", "turni")

TURNI_PICCO = 2.0
TURNI_VOTI = 10
TURNI_PASSO_S = 2
TURNI_FINESTRA_S = 2400

TURNI_LONTANO_S = 30

TURNI_SCARTO_MAX_S = 900
TURNI_SCARTO_MAX_ATTIO_S = 2700

ORA_QUOTA_MIN = 0.5
PERSONE_COMUNI_MIN = 1

GRADI_SICURI = ("letto_sicuro", "piattaforma", "da_te")

SEGNI_PER_TURNI = ("sbagliata", "in_parte", "forse")

SEGNI_DOPO = ("sbagliata", "forse")





SEGNI_DOPO_I_SANI = ("in_parte",)

SILENZIO_RIGA_S = 300

COPERTURA_PAROLA = 0.9


SENZA_PARLATO_ENTRO_S = 3600
SENZA_PARLATO_PERSONA_ENTRO_S = 1800
RIASSUNTO_FINITA_DA_S = 43200

NOMI_NEL_TEMPO_PICCO = 1.2
NOMI_NEL_TEMPO_VOTI = 20

SERVIZI_AVVISO_PER_TITOLO = ("gemini", "meet")
SERVIZI_MAI_PER_TITOLO = ("tactiq",)


DA_CONFERMARE = S.DA_CONFERMARE_RUOLI

_PAROLA = re.compile(r"[^\W\d_]+")

_SILENZIO_INIZIO = "silenzio_inizio"

_FUORI_IMPRONTA = ("VERSIONE", "DA_CONFERMARE")


def impronta_soglie() -> str:
    ""

    valori = sorted(
        (k, repr(v))
        for k, v in globals().items()
        if k.isupper()
        and not k.startswith("_")
        and k not in _FUORI_IMPRONTA
        and isinstance(v, int | float | str | tuple)
    )
    return hashlib.sha1(repr(valori).encode()).hexdigest()[:16]


def _rango(ordine: tuple[str, ...], fonte: str) -> int:
    return ordine.index(fonte) if fonte in ordine else len(ordine)





def passi_da_battute(
    battute: Iterable[tuple[float | None, float | None, str]], base_s: float
) -> dict[int, float]:
    ""



    con_tempo = [b for b in battute if b[0] is not None]
    passi: Counter = Counter()
    for i, (da, a, testo) in enumerate(con_tempo):
        w = len(_PAROLA.findall(testo or ""))
        if not w:
            continue
        a0 = base_s + float(da)  # type: ignore[arg-type]
        if a is not None and float(a) > float(da):  # type: ignore[arg-type]
            a1 = base_s + float(a)
        else:
            nxt = (
                base_s + float(con_tempo[i + 1][0])  # type: ignore[arg-type]
                if i + 1 < len(con_tempo)
                else a0 + BATTUTA_MAX_S
            )
            a1 = min(max(nxt, a0 + 1), a0 + max(3.0, w / 1.5), a0 + BATTUTA_MAX_S)
        k0, k1 = int(a0 // PASSO_S), int(a1 // PASSO_S)
        span = max(1, k1 - k0 + 1)
        for k in range(k0, k1 + 1):
            passi[k] += w / span
    return dict(passi)


def minuti_di(passi: dict[int, float], scarto_s: float = 0.0) -> dict[int, float]:
    ""

    fuori: Counter = Counter()
    for k, v in passi.items():
        fuori[int(((k * PASSO_S) - scarto_s) // 60)] += v
    return dict(fuori)


def minuti_parlati(passi: dict[int, float]) -> int:
    ""
    return sum(1 for v in minuti_di(passi).values() if v >= PAROLE_MINUTO)


def parlato_estremi(passi: dict[int, float]) -> tuple[float, float] | None:
    ""
    ks = sorted(k for k, v in passi.items() if v > 0)
    if not ks:
        return None
    return float(ks[0] * PASSO_S), float((ks[-1] + 1) * PASSO_S)


def scarto_parlato(
    parole_a: list[tuple[float, str, str]],
    parole_b: list[tuple[float, str, str]],
    battute_a: list[tuple[float, str, str]],
    battute_b: list[tuple[float, str, str]],
) -> tuple[float, str]:
    ""



    if not parole_a or not parole_b:
        return 0.0, "senza_parole"
    pr = P.parlato_comune(parole_a, parole_b, finestra=None)
    if pr.scarto_s is None:
        return 0.0, "ora_scritta"
    if pr.parole_rare >= P.MIN_RARE:
        return float(pr.scarto_s), "parlato"
    if (
        pr.parole_rare >= RARE_CON_TERNE_MIN
        and P.terne_comuni(battute_a, battute_b) >= P.SOGLIA_TERNE
    ):
        return float(pr.scarto_s), "parlato"
    return 0.0, "ora_scritta"





@dataclass
class Segnali:
    ""

    id: str
    fonte: str
    stato_fonte: str = "trascritta"
    audio: str = "mai"
    durata_s: float | None = None
    inizio_s: float | None = None
    passi: dict[int, float] = field(default_factory=dict)

    segno: str = ""

    tratti_segnati: list[tuple[float, float]] = field(default_factory=list)





PezzoTesto = S.Pezzo


@dataclass
class Ruoli:
    ""

    testo_da: str = ""
    testo_pezzi: list[S.Pezzo] = field(default_factory=list)
    testo_motivo: str = ""
    testo_scelto_da: str = ""
    voci_da: str = ""
    voci_motivo: str = ""
    audio_da: str = ""
    audio_motivo: str = ""
    audio_scelto_da: str = ""
    durata_parlato_s: float | None = None
    durata_da: str = ""
    ruoli_da_confermare: list[str] = field(default_factory=list)

    allineamenti: list[S.Allineamento] = field(default_factory=list)
    righe_tempo: list[S.RigaTempo] = field(default_factory=list)
    versione_ruoli: int = VERSIONE

    @property
    def sicura(self) -> bool:
        return not self.ruoli_da_confermare


def _segnato_in(c: Segnali, m: int, scarto: float) -> bool:
    if c.segno in SEGNI_DOPO:
        return True
    if c.segno != "in_parte":
        return False
    t = m * 60 + scarto
    return any(a <= t < b for a, b in c.tratti_segnati)


def _corse(scelta: dict[int, str]) -> list[tuple[str, list[int]]]:
    ""
    fuori: list[tuple[str, list[int]]] = []
    for m in sorted(scelta):
        c = scelta[m]
        if fuori and fuori[-1][0] == c and fuori[-1][1][-1] == m - 1:
            fuori[-1][1].append(m)
        else:
            fuori.append((c, [m]))
    return fuori


def ruoli(
    catture: list[Segnali],
    allinea: Callable[[str, str], tuple[float | None, str]],
    *,
    scelta_voci: str = "",
    scelta_testo: str = "",
    scelta_audio: str = "",
    unite_turni: bool = False,
) -> Ruoli:
    ""



    fuori = Ruoli(versione_ruoli=VERSIONE)
    if not catture:
        return fuori
    per_id = {c.id: c for c in catture}
    vive = [c for c in catture if c.stato_fonte != "sostituita"] or list(catture)
    mp = {c.id: minuti_parlati(c.passi) for c in catture}
    con_testo = [c for c in vive if mp[c.id] > 0 and c.stato_fonte not in STATI_SENZA_PARLATO]


    if scelta_voci in per_id:
        fuori.voci_da, fuori.voci_motivo = scelta_voci, "voci_di_owner"
    else:
        mx = max((mp[c.id] for c in vive), default=0)
        piene = [c for c in vive if c.stato_fonte not in ("vuota", "fallita")] or vive
        ok = [c for c in piene if mp[c.id] >= QUOTA_PARLATO_VOCI * mx]
        scelta = min(
            ok or piene,
            key=lambda c: (_rango(ORDINE_VOCI, c.fonte), -mp[c.id], -(c.durata_s or 0), c.id),
        )
        fuori.voci_da = scelta.id
        vecchia = min(piene, key=lambda c: (_rango(ORDINE_VOCI, c.fonte), -(c.durata_s or 0), c.id))
        if vecchia.id != scelta.id and vecchia.fonte == "plaud" and vecchia not in ok:
            fuori.voci_motivo = "voci_parlato"


    if scelta_audio in per_id:
        fuori.audio_da, fuori.audio_motivo, fuori.audio_scelto_da = (
            scelta_audio,
            "audio_di_owner",
            "owner",
        )
    else:
        con_audio = [c for c in vive if c.audio in ("sul_mac", "nella_fonte")]
        if con_audio:



            fuori.audio_da = min(
                con_audio,
                key=lambda c: (
                    c.audio != "sul_mac" and c.fonte in FONTI_ONLINE,
                    -mp[c.id],
                    c.audio != "sul_mac",
                    c.id,
                ),
            ).id
            fuori.audio_scelto_da = "regola"

            if fuori.audio_da != fuori.voci_da:
                fuori.audio_motivo = "audio_da"

    if unite_turni:
        fuori.ruoli_da_confermare.append("unite_turni")


    di_owner = scelta_testo in per_id
    if di_owner:
        fuori.testo_scelto_da = "owner"
        fuori.testo_motivo = "testo_di_owner"
        if per_id[scelta_testo] not in con_testo:

            fuori.testo_da = scelta_testo
            fuori.durata_parlato_s, fuori.durata_da = durata_parlato(vive, {})
            fuori.righe_tempo = righe_tempo(vive, {})
            return fuori
    if not con_testo:
        fuori.durata_parlato_s, fuori.durata_da = durata_parlato(vive, {})
        fuori.righe_tempo = righe_tempo(vive, {})
        return fuori

    ordinate = sorted(
        con_testo,
        key=lambda c: (
            not (di_owner and c.id == scelta_testo),

            2 if c.segno in SEGNI_DOPO else 1 if c.segno in SEGNI_DOPO_I_SANI else 0,
            _rango(ORDINE_TESTO, c.fonte),
            -mp[c.id],
            c.id,
        ),
    )
    rif = ordinate[0]
    mins: dict[str, dict[int, float]] = {}
    come: dict[str, str] = {}
    scarti: dict[str, float] = {}
    for c in con_testo:
        if c.id == rif.id:
            mins[c.id], come[c.id], scarti[c.id] = minuti_di(c.passi, 0.0), "partenza", 0.0
            continue
        sc, cm = allinea(rif.id, c.id)
        sc = float(sc or 0.0)
        mins[c.id], come[c.id], scarti[c.id] = minuti_di(c.passi, sc), cm, sc
    finti: dict[str, set[int]] = {
        c.id: {m for m in mins[c.id] if _segnato_in(c, m, scarti[c.id])} for c in con_testo
    }
    tutti = sorted(set().union(*[set(v) for v in mins.values()]))

    usabili = [
        c for c in ordinate if c.id == rif.id or (not di_owner and come[c.id] in ALLINEAMENTI_BUONI)
    ]
    on = [c for c in usabili if c.fonte in FONTI_ONLINE]
    pm_arco = [m for c in (on or [rif]) for m, v in mins[c.id].items() if v >= PAROLE_MINUTO]
    s0, s1 = (min(pm_arco), max(pm_arco) + 1) if pm_arco else (None, None)

    def _w(cid: str, m: int) -> float:
        return mins[cid].get(m, 0.0)


    base = rif
    corretta = False
    if not di_owner and rif.fonte == "tactiq":
        for c in usabili:
            if c.fonte != "plaud" or c.id == rif.id:
                continue
            comuni = [
                m for m in tutti if _w(rif.id, m) >= PAROLE_MINUTO and _w(c.id, m) >= PAROLE_MINUTO
            ]
            pb = sum(_w(rif.id, m) for m in comuni)
            pc = sum(_w(c.id, m) for m in comuni)

            if (
                len(comuni) >= PEZZO_COMUNI_MIN
                and pb
                and pc / pb >= SOGLIA_PLAUD_TACTIQ
                and pc - pb >= PAROLE_IN_PIU_MIN
            ):
                base, corretta = c, True
                break

    fuori_arco = lambda m: s0 is not None and not (s0 <= m < s1)  # noqa: E731
    scelta_min: dict[int, str] = {}
    for m in tutti:
        if fuori_arco(m) and on and base.fonte in REGISTRATORI:
            continue
        b = _w(base.id, m)
        if b >= 1 and m not in finti[base.id]:
            scelta_min[m] = base.id
            continue
        cand = [c for c in usabili if c.id != base.id and _w(c.id, m) >= PAROLE_MINUTO]
        if fuori_arco(m):
            cand = [c for c in cand if c.fonte not in REGISTRATORI]
        cand.sort(key=lambda c: (m in finti[c.id], _rango(ORDINE_TESTO, c.fonte), c.id))
        if cand and not (m in finti[cand[0].id] and b >= 1):
            scelta_min[m] = cand[0].id
        elif b >= 1:
            scelta_min[m] = base.id

    for c, ms in _corse(scelta_min):
        if c != base.id and len(ms) < PEZZO_MIN_MINUTI:
            for q in ms:
                if _w(base.id, q) >= 1:
                    scelta_min[q] = base.id
                else:
                    del scelta_min[q]


    pieni_b = [m for m, v in mins[base.id].items() if v >= PAROLE_MINUTO]
    primo_b, ultimo_b = (min(pieni_b), max(pieni_b)) if pieni_b else (None, None)
    zero = (base.inizio_s if base.inizio_s is not None else 0.0) - scarti[base.id]
    if base.inizio_s is None and scelta_min:
        zero = min(scelta_min) * 60.0
    pezzi: list[PezzoTesto] = []
    for c, ms in _corse(scelta_min):
        if c == base.id:
            motivo = "partenza"
        elif primo_b is None or ms[0] < primo_b:
            motivo = "testa"
        elif ms[0] > ultimo_b:  # type: ignore[operator]
            motivo = "coda"
        else:
            motivo = "mezzo"
        segnato = any(m in finti[c] for m in ms)
        da, a = ms[0] * 60.0 - zero, (ms[-1] + 1) * 60.0 - zero
        prima = pezzi[-1] if pezzi else None



        if prima is not None and prima.cattura == c == base.id:
            prima.a_s, prima.segnato = (
                a,
                prima.segnato or segnato,
            )
        else:
            pezzi.append(PezzoTesto(c, da, a, motivo, segnato))

    fuori.testo_da = base.id
    fuori.testo_pezzi = pezzi
    if not di_owner:
        fuori.testo_scelto_da = "regola"
        fuori.testo_motivo = _motivo_testo(base, con_testo, pezzi, per_id, corretta)

        if len(con_testo) > 1:
            if corretta:
                fuori.ruoli_da_confermare.append("correzione_plaud_tactiq")
            if any(c.id != rif.id and come[c.id] not in ALLINEAMENTI_BUONI for c in con_testo):
                fuori.ruoli_da_confermare.append("non_allineata")
            if any(m in finti[c] for m, c in scelta_min.items()):
                fuori.ruoli_da_confermare.append("pezzo_segnato")

    fuori.allineamenti = [
        S.Allineamento(
            cattura=cid,
            verso=base.id,
            scarto_s=round(scarti[base.id] - scarti[cid], 1),
            come="parlato" if cid == rif.id else come[cid],
        )
        for cid in sorted(scarti)
        if cid != base.id
    ]
    sc_durata = {
        cid: s for cid, s in scarti.items() if come[cid] in ALLINEAMENTI_BUONI or cid == rif.id
    }
    fuori.durata_parlato_s, fuori.durata_da = durata_parlato(vive, sc_durata)
    fuori.righe_tempo = righe_tempo(vive, sc_durata)
    fuori.ruoli_da_confermare = [k for k in DA_CONFERMARE if k in fuori.ruoli_da_confermare]
    return fuori


def _motivo_testo(
    base: Segnali,
    con_testo: list[Segnali],
    pezzi: list[PezzoTesto],
    per_id: dict[str, Segnali],
    corretta: bool,
) -> str:
    ""

    if len(con_testo) < 2:
        return ""
    if base.fonte == "attio":
        dove: Counter = Counter()
        for p in pezzi:
            if p.motivo != "partenza" and per_id[p.cattura].fonte == "tactiq":
                dove[p.motivo] += round((p.a_s - p.da_s) / 60)
        if dove:
            return f"testo_attio_{max(sorted(dove), key=lambda k: dove[k])}"
        return "testo_attio"
    if base.fonte == "tactiq":
        return "testo_tactiq"
    if base.fonte == "plaud":
        if corretta:
            return "testo_plaud_piu_parole"
        if any(
            c.fonte == "tactiq" and c.segno in (*SEGNI_DOPO, *SEGNI_DOPO_I_SANI) for c in con_testo
        ):
            return "testo_plaud_lingua"
        return "testo_plaud_solo"


    if any(c.fonte == "tactiq" and c.segno in (*SEGNI_DOPO, *SEGNI_DOPO_I_SANI) for c in con_testo):
        return "testo_altro_lingua"
    return "testo_altro"





def durata_parlato(
    catture: Iterable[Segnali], scarti: dict[str, float]
) -> tuple[float | None, str]:
    ""


    elenco = list(catture)
    if len(elenco) == 1:
        c = elenco[0]
        return (c.durata_s, "catture") if c.durata_s else (None, "")
    estremi: list[tuple[float, float]] = []
    con_parole = False
    for c in elenco:
        e = parlato_estremi(c.passi)
        if e is not None:
            sc = scarti.get(c.id, 0.0)
            estremi.append((e[0] - sc, e[1] - sc))
            con_parole = True
        elif c.inizio_s is not None and c.durata_s:
            estremi.append((c.inizio_s, c.inizio_s + c.durata_s))
    if not estremi:
        return None, ""
    return (
        max(f for _, f in estremi) - min(i for i, _ in estremi),
        "parlato" if con_parole else "catture",
    )


def righe_tempo(catture: Iterable[Segnali], scarti: dict[str, float]) -> list[S.RigaTempo]:
    ""







    elenco = list(catture)
    parlato: dict[str, tuple[float, float]] = {}
    for c in elenco:
        e = parlato_estremi(c.passi)
        if e is not None:
            sc = scarti.get(c.id, 0.0)
            parlato[c.id] = (e[0] - sc, e[1] - sc)
    fonte = {c.id: c.fonte for c in elenco}
    online = [v for k, v in parlato.items() if fonte[k] in FONTI_ONLINE]
    fuori: list[S.RigaTempo] = []
    for c in elenco:
        e = parlato_estremi(c.passi)
        if e is None:
            continue
        x0, x1 = parlato[c.id]
        if len(parlato) > 1:
            altre_online = [v for k, v in parlato.items() if fonte[k] in FONTI_ONLINE and k != c.id]

            arco = altre_online if c.fonte in FONTI_ONLINE else online
            if not arco:
                arco = [v for k, v in parlato.items() if k != c.id]
            a0, a1 = min(a for a, _ in arco), max(b for _, b in arco)
            if c.fonte in REGISTRATORI and online:
                if a0 - x0 > SILENZIO_RIGA_S:
                    fuori.append(S.RigaTempo(c.id, "anche_prima", round(a0 - x0, 1)))
                if x1 - a1 > SILENZIO_RIGA_S:
                    fuori.append(S.RigaTempo(c.id, "anche_dopo", round(x1 - a1, 1)))
            if x0 - a0 > SILENZIO_RIGA_S:
                fuori.append(S.RigaTempo(c.id, "cominciato_dopo", round(x0 - a0, 1)))
            if a1 - x1 > SILENZIO_RIGA_S:
                fuori.append(S.RigaTempo(c.id, "fermato_prima", round(a1 - x1, 1)))


        if (
            _SILENZIO_INIZIO in S.RIGHE_TEMPO
            and c.inizio_s is not None
            and e[0] - c.inizio_s > SILENZIO_RIGA_S
        ):
            fuori.append(S.RigaTempo(c.id, _SILENZIO_INIZIO, round(e[0] - c.inizio_s, 1)))
        if (
            c.inizio_s is not None
            and c.durata_s
            and c.inizio_s + c.durata_s - e[1] > SILENZIO_RIGA_S
        ):
            fuori.append(
                S.RigaTempo(c.id, "silenzio_fine", round(c.inizio_s + c.durata_s - e[1], 1))
            )
    return fuori


def parola_copre(questa: tuple[float, float], altra: tuple[float, float]) -> tuple[str, float]:
    ""


    a0, a1 = questa
    b0, b1 = altra
    comune = max(0.0, min(a1, b1) - max(a0, b0))
    qa = comune / (a1 - a0) if a1 > a0 else 0.0
    qb = comune / (b1 - b0) if b1 > b0 else 0.0
    if qa >= COPERTURA_PAROLA and qb >= COPERTURA_PAROLA:
        return "stesso", comune
    if qb >= COPERTURA_PAROLA:
        return "contiene", comune
    if qa >= COPERTURA_PAROLA:
        return "dentro", comune
    if comune <= 0:
        return "orari", 0.0
    return ("ultimi" if b0 > a0 else "primi"), comune





def nome_norma(s: str) -> str:
    ""
    s = unicodedata.normalize("NFKD", (s or "").strip().lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    t = re.findall(r"[a-z]+", s)
    return t[0] if t else ""


def turni_da_battute(
    battute: Iterable[tuple[float, str, str]],
    nome_di: dict[str, str] | None = None,
    voce_e_nome: bool = True,
) -> list[tuple[float, str]]:
    ""


    nome_di = nome_di or {}
    fuori: list[tuple[float, str]] = []
    prima = None
    for t, voce, testo in sorted(battute):
        if not (testo or "").strip():
            continue
        chi = nome_norma(nome_di.get(voce, voce if voce_e_nome else ""))
        if chi != prima:
            fuori.append((t, chi))
            prima = chi
    return fuori


@dataclass(frozen=True)
class Turni:
    scarto_s: float | None
    voti: int = 0
    picco: float = 0.0


def allinea_turni(ta: list[tuple[float, str]], tb: list[tuple[float, str]]) -> Turni:
    ""



    voti: Counter = Counter()
    per_chi: dict[str, list[float]] = {}
    for t, c in tb:
        per_chi.setdefault(c, []).append(t)
    for t, c in ta:
        if not c:
            continue
        for u in per_chi.get(c, ()):
            d = u - t
            if abs(d) <= TURNI_FINESTRA_S:
                voti[round(d / TURNI_PASSO_S)] += 1
    if not voti:
        return Turni(None, 0, 0.0)
    somma = {k: voti[k] + voti.get(k - 1, 0) + voti.get(k + 1, 0) for k in voti}
    k, v = max(somma.items(), key=lambda z: z[1])
    secondo = max(
        (s for kk, s in somma.items() if abs(kk - k) * TURNI_PASSO_S > TURNI_LONTANO_S), default=0
    )
    return Turni(float(k * TURNI_PASSO_S), int(v), round(v / max(1, secondo), 2))


def turni_reggono(t: Turni) -> bool:
    return t.scarto_s is not None and t.picco >= TURNI_PICCO and t.voti >= TURNI_VOTI


def quota_ora(ia: tuple[float, float] | None, ib: tuple[float, float] | None) -> float:
    ""

    if not ia or not ib:
        return 0.0
    comune = max(0.0, min(ia[1], ib[1]) - max(ia[0], ib[0]))
    corta = min(ia[1] - ia[0], ib[1] - ib[0])
    return min(1.0, comune / corta) if corta > 0 else 0.0


def persone_sicure(persone: Iterable[tuple[str, str, str]], owner: str = "") -> set[str]:
    ""

    owner = (owner or "").strip().lower()
    fuori: set[str] = set()
    for pid, nome, grado in persone:
        if grado not in GRADI_SICURI:
            continue
        n = (nome or "").strip().lower()
        if not n or n == owner or n in ("tu", "you"):
            continue
        fuori.add(pid or nome_norma(n))
    return fuori


def prova_tactiq_segnato(
    *, segno: str, quota: float, persone_comuni: int, turni: Turni, fonte_altra: str
) -> tuple[str, dict]:
    ""





    if segno not in SEGNI_PER_TURNI or quota < ORA_QUOTA_MIN:
        return "", {}
    tetto = TURNI_SCARTO_MAX_ATTIO_S if fonte_altra == "attio" else TURNI_SCARTO_MAX_S
    reggono = turni_reggono(turni) and abs(turni.scarto_s or 0.0) <= tetto
    persone = persone_comuni >= PERSONE_COMUNI_MIN
    prova = {
        "metodo": "turni",
        "versione": VERSIONE,
        "parole_rare": 0,
        "scarto_s": turni.scarto_s,
        "in_comune_s": None,
        "picco": turni.picco,
        "voti": turni.voti,
        "persone_comuni": persone_comuni,
        "segno_tactiq": segno,
        "quota_ora": round(quota, 2),
    }
    if reggono and persone:
        return "unite", prova
    if reggono or persone:
        return "forse", prova
    return "", prova


def forse_nomi_nel_tempo(t: Turni) -> bool:
    ""
    return (
        t.scarto_s is not None and t.picco >= NOMI_NEL_TEMPO_PICCO and t.voti >= NOMI_NEL_TEMPO_VOTI
    )


def forse_testo_corto(
    *, parole: int, quota: float, persone_comuni: int, altra_online: bool
) -> bool:
    ""


    try:
        from . import au_segni as SG
    except ImportError:  # pragma: no cover
        import au_segni as SG  # type: ignore[no-redef]
    return (
        parole < SG.PAROLE_PER_GIUDICARE
        and quota >= ORA_QUOTA_MIN
        and persone_comuni >= PERSONE_COMUNI_MIN
        and altra_online
    )





def titolo_pulito(t: str) -> str:
    ""

    t = (t or "").lower().strip()
    t = re.sub(r"\d{1,2}[/.\-]\d{1,2}([/.\-]\d{2,4})?", "", t)
    t = re.sub(r"#\d+", "", t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class SenzaParlato:
    ""



    id: str
    tipo: str
    titolo: str = ""
    inizio_s: float | None = None
    giorno: str = ""
    servizio: str = ""
    id_documento: str = ""
    persone: set[str] = field(default_factory=set)


@dataclass
class Trovata:
    ""

    cattura: str
    registrazione: str
    titolo: str = ""
    inizio_s: float | None = None
    fine_s: float | None = None
    giorno: str = ""
    id_documento: str = ""
    persone: set[str] = field(default_factory=set)


@dataclass
class Decisione:
    esito: str
    cattura: str
    metodo: str = ""
    motivo: str = (
        ""
    )


def decidi_senza_parlato(
    testo: SenzaParlato,
    trovate: Iterable[Trovata],
    *,
    titolo_simile: Callable[[str, str], bool],
) -> list[Decisione]:
    ""


    elenco = [t for t in trovate if t.cattura != testo.id]

    if testo.id_documento:
        for t in elenco:
            if t.id_documento and t.id_documento == testo.id_documento:
                return [Decisione("unite", t.cattura, "stesso_documento")]

    def _vicina(t: Trovata, entro: float) -> bool:
        return (
            testo.inizio_s is not None
            and t.inizio_s is not None
            and abs(t.inizio_s - testo.inizio_s) <= entro
        )

    def _stesso_giorno(t: Trovata) -> bool:
        return bool(testo.giorno) and t.giorno == testo.giorno

    def _tempo(t: Trovata) -> bool:
        if testo.tipo == "appunti":
            return _vicina(t, SENZA_PARLATO_ENTRO_S)
        if not _stesso_giorno(t):
            return False
        if testo.tipo == "riassunto":
            if testo.inizio_s is None or t.inizio_s is None or t.inizio_s > testo.inizio_s:
                return False
            fine = t.fine_s if t.fine_s is not None else t.inizio_s
            return testo.inizio_s - fine <= RIASSUNTO_FINITA_DA_S
        return True

    mai_titolo = testo.tipo == "avviso" and testo.servizio in SERVIZI_MAI_PER_TITOLO
    if mai_titolo:
        return []

    tp = titolo_pulito(testo.titolo)
    esatte = [t for t in elenco if tp and titolo_pulito(t.titolo) == tp and _tempo(t)]
    regs = sorted({t.registrazione for t in esatte})
    unisce_titolo = testo.tipo != "avviso" or testo.servizio in SERVIZI_AVVISO_PER_TITOLO
    if len(regs) == 1 and unisce_titolo:
        migliore = min(
            esatte,
            key=lambda t: (
                abs((t.inizio_s or 0.0) - (testo.inizio_s or 0.0)),
                t.cattura,
            ),
        )
        return [Decisione("unite", migliore.cattura, "titolo_e_giorno")]
    forse: dict[str, Decisione] = {}
    for t in sorted(esatte, key=lambda t: t.cattura):
        forse.setdefault(
            t.registrazione, Decisione("forse", t.cattura, motivo="titolo_stesso_giorno")
        )

    for t in sorted(elenco, key=lambda t: t.cattura):
        if t.registrazione in forse:
            continue
        simile = bool(testo.titolo and t.titolo) and titolo_simile(testo.titolo, t.titolo)
        if testo.tipo == "appunti":
            if simile and _vicina(t, SENZA_PARLATO_ENTRO_S):
                forse[t.registrazione] = Decisione(
                    "forse", t.cattura, motivo="stessa_ora_titolo_simile"
                )
            elif testo.persone & t.persone and _vicina(t, SENZA_PARLATO_PERSONA_ENTRO_S):
                forse[t.registrazione] = Decisione("forse", t.cattura, motivo="stessa_ora")
        elif simile and _stesso_giorno(t) and testo.tipo != "avviso":

            forse[t.registrazione] = Decisione("forse", t.cattura, motivo="titolo_stesso_giorno")
    return [forse[k] for k in sorted(forse)]
