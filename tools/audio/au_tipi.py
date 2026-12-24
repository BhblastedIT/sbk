""














































from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from audio import au_scheda as S


PERCHE = (
    "detto_da_te",
    "piattaforma_online",
    "appunti_meet",
    "gemello_online",
    "huddle",
    "verbale",
    "vocale",
    "dalla_fonte",
    "voce_al_telefono",
    "una_voce",
    "nome_del_file",
    "memo",
    "file_caricato",
    "nessun_indizio",
)


GEMELLI_ONLINE = ("Tactiq", "Google Meet", "Gemini")


@dataclass(frozen=True)
class Tipo:
    tipo: str
    grado: str = ""
    perche: str = ""

    def a_dict(self) -> dict[str, str]:
        return {"tipo": self.tipo, "tipo_grado": self.grado, "perche": self.perche}


NON_SO = Tipo("non_so", "", "nessun_indizio")



PARLATE = ("trascritta",)

QUOTA_TELEFONO = 0.25

MINUTI_VOCE = 0.5


def quota_al_telefono(plaud: Iterable[S.Cattura], voci: Mapping[str, Iterable[S.Voce]]) -> float:
    ""

    tutti = telefono = 0.0
    for c in plaud:
        for v in voci.get(c.id) or []:
            m = v.minuti or 0.0
            tutti += m
            if "telefono" in v.segni:
                telefono += m
    return telefono / tutti if tutti else 0.0


def _voci_che_parlano(c: S.Cattura, voci: Mapping[str, Iterable[S.Voce]]) -> int:
    ""


    vv = list(voci.get(c.id) or [])
    if not vv:
        return c.n_voci if c.n_voci is not None else 0
    if all(v.minuti is None for v in vv):
        return sum(S.quante_persone_in_voce(v) for v in vv)
    return sum(S.quante_persone_in_voce(v) for v in vv if (v.minuti or 0) >= MINUTI_VOCE)


def _sicuro(tipo: str, perche: str) -> Tipo:
    return Tipo(tipo, "letto_sicuro", perche)


def tipo_conversazione(
    catture: Iterable[S.Cattura],
    voci_per_cattura: Mapping[str, Iterable[S.Voce]] | None = None,
    detto_da_owner: str = "",
) -> Tipo:
    ""

    elenco = list(catture)
    voci = voci_per_cattura or {}
    if detto_da_owner in S.TIPI:
        return Tipo(detto_da_owner, "" if detto_da_owner == "non_so" else "da_te", "detto_da_te")
    for c in elenco:
        if c.tipo_grado == "da_te" and c.tipo in S.TIPI:
            return Tipo(c.tipo, "" if c.tipo == "non_so" else "da_te", "detto_da_te")

    regole_sicure = (
        (
            lambda c: c.fonte == "tactiq" and c.tipo == "riunione_online",
            "riunione_online",
            "piattaforma_online",
        ),
        (lambda c: c.fonte == "gdrive", "riunione_online", "appunti_meet"),
        (
            lambda c: c.fonte == "plaud"
            and any(f in GEMELLI_ONLINE for f in (c.plaud or {}).get("gemelli") or []),
            "riunione_online",
            "gemello_online",
        ),
        (lambda c: c.fonte == "slack" and c.canale == "huddle", "riunione_online", "huddle"),
        (lambda c: c.fonte == "email", "riunione_online", "verbale"),
        (
            lambda c: c.fonte == "whatsapp" or (c.fonte == "slack" and c.canale == "clip"),
            "vocale",
            "vocale",
        ),
    )
    for vale, tipo, perche in regole_sicure:
        if any(vale(c) for c in elenco):
            return _sicuro(tipo, perche)
    for c in elenco:
        if c.tipo_grado == "letto_sicuro" and c.tipo in S.TIPI and c.tipo != "non_so":
            return _sicuro(c.tipo, "dalla_fonte")


    plaud = [c for c in elenco if c.fonte == "plaud" and c.stato_fonte in PARLATE]
    if quota_al_telefono(plaud, voci) >= QUOTA_TELEFONO:
        return Tipo("telefonata", "letto_forse", "voce_al_telefono")
    parlanti = [_voci_che_parlano(c, voci) for c in plaud]
    if parlanti and max(parlanti) == 1:
        return Tipo("una_voce", "letto_forse", "una_voce")


    for c in elenco:
        if c.tipo_grado == "letto_forse" and c.tipo in S.TIPI and c.tipo != "non_so":
            return Tipo(
                c.tipo, "letto_forse", "nome_del_file" if c.fonte == "porta" else "dalla_fonte"
            )



    if any(c.fonte == "voicememos" for c in elenco):
        return Tipo("una_voce", "letto_forse", "memo")
    if any(c.come_registrata == "con_file_caricato" for c in elenco):
        return Tipo("non_so", "", "file_caricato")
    return NON_SO


def tipo_di(
    catture: Iterable[S.Cattura],
    voci_per_cattura: Mapping[str, Iterable[S.Voce]] | None = None,
    detto_da_owner: str = "",
) -> tuple[str, str]:
    ""

    t = tipo_conversazione(catture, voci_per_cattura, detto_da_owner)
    return t.tipo, t.grado


def tipo_cattura(c: S.Cattura, voci: Iterable[S.Voce] = ()) -> Tipo:
    ""
    return tipo_conversazione([c], {c.id: list(voci)})


def applica(
    conv: S.Conversazione,
    catture: Iterable[S.Cattura],
    voci_per_cattura: Mapping[str, Iterable[S.Voce]] | None = None,
    detto_da_owner: str = "",
) -> Tipo:
    ""
    t = tipo_conversazione(catture, voci_per_cattura, detto_da_owner)
    conv.tipo, conv.tipo_grado = t.tipo, t.grado
    return t
