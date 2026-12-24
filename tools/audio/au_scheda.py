""
































































from __future__ import annotations

import dataclasses
import math
import os
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any









VERSIONE_SCHEDA = 4





RELATIVI: dict[str, str] = {

    "audio": "audio",
    "legami": "audio/legami.jsonl",
    "identita_owner": "audio/identita-owner.jsonl",
    "indice_dir": "audio/indice",
    "indice": "audio/indice/indice.sqlite",
    "cerca": "audio/indice/cerca.sqlite",
    "indice_lucchetto": "audio/indice/giro.lock",
    "indice_ultimo_lancio": "audio/indice/ultimo-lancio.json",


    "indice_rifiutato": "audio/indice/giro-rifiutato.json",
    "porta": "audio/porta",
    "porta_da_portare": "audio/porta/da-portare",
    "porta_file": "audio/porta/file",
    "porta_ingressi": "audio/porta/ingressi.jsonl",

    "plaud": "plaud",
    "plaud_quadro_dir": "plaud/quadro",
    "plaud_quadro": "plaud/quadro/quadro.json",
    "plaud_gemelli": "plaud/quadro/gemelli.jsonl",
    "plaud_libreria": "plaud/quadro/libreria.json",
    "plaud_domande": "plaud/quadro/domande.json",

    "plaud_lavoro": "plaud/quadro/lavoro.json",
    "plaud_letture": "plaud/quadro/letture-cieche.json",
    "plaud_conferme": "plaud/quadro/conferme-owner.jsonl",
    "plaud_proposte": "plaud/quadro/proposte.json",
    "plaud_temi": "plaud/quadro/temi.json",
    "plaud_r1_ultimo_giro": "plaud/quadro/cache/r1/ultimo-giro.json",
    "plaud_r4": "plaud/quadro/segnali/r4.jsonl",
    "plaud_coverage": "plaud/raw/_coverage.json",
    "plaud_file_index": "plaud/raw/_file_index.json",
    "plaud_elenco": "plaud/raw/_file_index.json",
    "plaud_lotti": "plaud/quadro/lotti.json",
    "plaud_audio": "plaud/audio",
    "plaud_raw": "plaud/raw",
    "plaud_riassunti": "plaud/riassunti",
    "plaud_embeddings": "plaud/embeddings",
    "plaud_interventi": "plaud/embeddings/interventi",
    "plaud_frammenti": "plaud/frammenti",

    "tactiq": "tactiq",
    "tactiq_raw": "tactiq/raw",
    "tactiq_meetings": "tactiq/processed/meetings.parquet",
    "tactiq_indice": "tactiq/raw/_meeting_index.json",
    "attio": "attio",
    "attio_registrazioni": "attio/call-recordings.parquet",
    "attio_riunioni": "attio/meetings.parquet",
    "gdrive": "gdrive",
    "gdrive_indice": "gdrive/gdrive-index.json",
    "voicememos": "voice-memos",
    "voicememos_trascrizioni": "voice-memos/transcripts",


    "voicememos_sistema": "voice-memos/sistema",
    "voicememos_elenco": "voice-memos/sistema/elenco.json",

    "voicememos_prove": "voice-memos/sistema/gemelli.json",

    "memo_sistema_traccia": "audio/indice/memo-sistema.json",

    "memo_lavoro": "audio/memo",

    "kb_episodi": "knowledge/episodes",
    "kb_persone": "knowledge/entities/person",

    "kb_alias": "knowledge/aliases.json",


    "scelte": "audio/indice/scelte.json",


    "catena_deposito": "audio/catena-deposito",

    "zona_trascrivi": "audio/trascrivi",
    "zona_trascritte": "audio/trascritte",


    "attio_audio": "attio/audio",
    "attio_audio_solo_qui": "attio/audio/solo-qui",

    "caselle_proprietario": "emails/accounts.json",


    "gdrive_memoria": "gdrive/processed/testi.sqlite",

    "emails": "emails",
}


def radice_dato() -> Path:
    ""
    return Path(os.environ.get("SBK_DATA") or Path.home() / ".sbk-data")


def percorso(nome: str, radice: Path | None = None) -> Path:
    ""
    return (radice or radice_dato()) / RELATIVI[nome]


class Percorsi:
    ""

    def __init__(self, radice: Path) -> None:
        self.radice = radice

    def __getattr__(self, nome: str) -> Path:
        if nome in RELATIVI:
            return self.radice / RELATIVI[nome]
        raise AttributeError(nome)

    def __repr__(self) -> str:
        return f"Percorsi({self.radice})"


def percorsi(radice: Path | None = None) -> Percorsi:
    return Percorsi(radice or radice_dato())


def cartella_canale(canale: str) -> str:
    ""

    if not canale or "/" in canale or canale.startswith("."):
        raise ValueError(f"invalid channel: {canale!r}")
    return canale


def cartella_audio(canale: str, solo_qui: bool = False) -> str:
    ""

    base = f"{cartella_canale(canale)}/audio"
    return f"{base}/solo-qui" if solo_qui else base







FONTI = (
    "plaud",
    "tactiq",
    "attio",
    "gdrive",
    "voicememos",
    "porta",
    "whatsapp",
    "slack",
    "email",
    "attivita",
)
FONTI_FASE2 = ("plaud", "tactiq", "attio", "gdrive", "voicememos", "porta")



CANALI: dict[str, tuple[str, ...]] = {
    "plaud": ("plaud",),
    "tactiq": ("tactiq",),
    "attio": (
        "attio",
    ),


    "gdrive": ("appunti_gemini", "registrazione_meet", "trascrizione_meet", "chat_meet"),
    "voicememos": ("voicememos",),
    "porta": ("file", "testo"),
    "whatsapp": ("trascritto", "database", "file"),
    "slack": ("clip", "huddle"),

    "email": ("verbale",),
    "attivita": ("dettato",),
}

_CANALI_FISSI: dict[str, tuple[str, ...]] = dict(CANALI)


def _campo(voce: Any, nome: str) -> str:
    ""
    v = voce.get(nome) if isinstance(voce, dict) else getattr(voce, nome, "")
    return str(v or "")


def _canali_attio_dall_elenco() -> tuple[str, ...]:
    ""

    try:
        from attio import at_spazi  # type: ignore[import-not-found]

        elenco = at_spazi.spazi()

    except Exception:  # noqa: BLE001
        return ()
    return tuple(c for s in elenco if (c := _campo(s, "cartella")))


def _canali_posta_dall_elenco() -> tuple[str, ...]:
    ""
    try:
        from audio import au_servizi  # type: ignore[import-not-found]

        return tuple(str(k) for k in au_servizi.chiavi() if k)

    except Exception:  # noqa: BLE001
        return ()


def _unisci(*parti: Iterable[str]) -> tuple[str, ...]:
    visti: list[str] = []
    for parte in parti:
        for x in parte:
            if x and x not in visti:
                visti.append(x)
    return tuple(visti)


def canali_di(fonte: str) -> tuple[str, ...]:
    ""


    base = _CANALI_FISSI.get(fonte, ())
    if fonte == "attio":
        return _unisci(base, _canali_attio_dall_elenco())
    if fonte == "email":
        return _unisci(base, _canali_posta_dall_elenco())
    return base


CANALI["attio"] = canali_di("attio")
CANALI["email"] = canali_di("email")


TIPI = ("riunione_online", "telefonata", "di_persona", "una_voce", "vocale", "non_so")


TIPO_GRADI = ("da_te", "letto_sicuro", "letto_forse")



COME_REGISTRATA = ("con_registratore", "con_app", "con_file_caricato", "con_esempio")

COME_REGISTRATA_DA_QUADRO = {
    "registratore": "con_registratore",
    "app": "con_app",
    "audio importato": "con_file_caricato",
    "esempio di Plaud": "con_esempio",
}



GRADI = (
    "da_te",
    "letto_sicuro",
    "piattaforma",
    "letto_forse",
    "proposto",
    "da_chiedere",
    "ipotesi",
    "non_so",
    "fondo",
)

GRADO_DA = ("owner", "verifica", "lettore", "modello", "piattaforma")



INIZIO_DA = ("fonte", "metadati", "nome_file", "data_file", "mail", "calendario", "a_mano")

INIZIO_DEBOLE = ("data_file",)


AUDIO = ("sul_mac", "nella_fonte", "mai")

TEMPI = ("inizio_e_fine", "solo_inizio", "ogni_tanto", "nessuno")

PRESENTI_DA = ("piattaforma", "calendario", "invitati", "chat", "owner")


STATO = ("presente", "sparita")






STATO_FONTE = (
    "trascritta",
    "non_ancora_letta",
    "fallita",
    "vuota",
    "sostituita",
    "solo_appunti",
    "solo_riassunto",
    "solo_avviso",
    "solo_chat",
)



STATI_SENZA_RUOLO = ("solo_chat",)





SEGNO_TESTO = ("sbagliata", "in_parte", "forse")



CON_TE = ("si", "no")


FONTI_SOLO_TUE = ("plaud", "tactiq", "voicememos", "porta")

RISPOSTA_INVITO = ("accepted", "tentative", "declined", "pending")

TESTO_FATTO_DA = ("zona",)





STATI_NOMI_CATTURA = (
    "nomi_nessuno",
    "nomi_in_parte",
    "nomi_in_lettura",
    "nomi_letta",
    "nomi_confermata",
    "nomi_pezzi_brevi",
    "nomi_da_piattaforma",
    "nomi_una_voce",
    "nomi_chiusa",
)

STATI_NOMI_DA_RIGA_PLAUD = {
    "da fare": "nomi_nessuno",
    "in parte": "nomi_in_parte",
    "in lettura": "nomi_in_lettura",
    "letta": "nomi_letta",
    "confermata": "nomi_confermata",
    "solo pezzi brevi": "nomi_pezzi_brevi",
}

STATI_NOMI = ("tutti", "da_finire", "nessuno", "non_serve")



STATO_NOMI_DA_CATTURA = {
    "nomi_chiusa": "tutti",
    "nomi_confermata": "da_finire",
    "nomi_letta": "da_finire",
    "nomi_in_parte": "da_finire",
    "nomi_in_lettura": "da_finire",
    "nomi_nessuno": "nessuno",
    "nomi_pezzi_brevi": "non_serve",
    "nomi_da_piattaforma": "non_serve",
    "nomi_una_voce": "non_serve",
}



DA_VEDERE = ("voci_senza_nome", "domande_aperte", "forse_la_stessa", "senza_data")

SEGNI_VOCE = ("mista", "fondo", "telefono", "ha_la_tua_voce")


LEGAME = ("sola", "trovato", "a_mano", "pezzi")



MOTIVO_ANCHE_IN = ("trovato", "a_mano", "contiene", "dentro")




PAROLA_ANCHE_IN = ("contiene", "dentro", "stesso", "ultimi", "primi", "orari")





MOTIVO_CANDIDATO = (
    "stessa_ora",
    "stessa_ora_titolo_simile",
    "parlato_in_parte",
    "testo_tactiq_lingua",
    "testo_corto",
    "titolo_stesso_giorno",
    "nomi_nel_tempo",
)

RUOLO = ("principale", "membro")
MOTIVO_MEMBRO = ("trovato", "a_mano", "pezzi")






MOTIVO_TESTO = (
    "testo_attio",
    "testo_attio_testa",
    "testo_attio_coda",
    "testo_attio_mezzo",
    "testo_tactiq",
    "testo_plaud_lingua",
    "testo_plaud_piu_parole",
    "testo_plaud_solo",
    "pezzi_plaud",
    "pezzo_segnato",
    "testo_di_owner",
    "testo_altro",

    "testo_altro_lingua",
)


MOTIVO_VOCI = ("voci_parlato", "voci_di_owner")


MOTIVO_AUDIO = ("audio_da", "audio_di_owner")

SCELTO_DA = ("regola", "owner")

MOTIVO_PEZZO = ("partenza", "testa", "coda", "mezzo")

DA_CONFERMARE_RUOLI = ("non_allineata", "correzione_plaud_tactiq", "pezzo_segnato", "unite_turni")


DURATA_DA = ("parlato", "catture")



COME_ALLINEATA = ("parlato", "turni", "ora_scritta", "senza_parole", "partenza")



RIGHE_TEMPO = (
    "anche_prima",
    "anche_dopo",
    "cominciato_dopo",
    "fermato_prima",
    "silenzio_fine",
    "orario_spostato",


    "silenzio_inizio",
)



STATI_STRUMENTO = (
    "da_sole",
    "a_mano",
    "da_collegare",
    "a_parte",
    "chiuse",
    "inventari",
    "file_aggiunti",

    "dalla_app",
)


SA_DARE = (
    "inizio",
    "durata",
    "audio",
    "testo",
    "tempi",
    "voci_separate",
    "nomi",
    "presenti",
    "riassunto",
    "link_fuori",
    "lingua",
)

NOMI_FONTE = ("lavoro_dei_nomi", "piattaforma", "nessuno")




@dataclass
class Presente:
    ""

    nome: str = ""
    persona_id: str = ""
    da: str = "piattaforma"
    email: str = ""


    risposta: str = ""
    organizza: bool = False


@dataclass
class Voce:
    ""

    cattura_id: str
    voce: str
    minuti: float | None = None
    nome: str = ""
    persona_id: str = ""
    grado: str = "non_so"
    grado_da: str = ""
    segni: list[str] = field(default_factory=list)
    domanda: str = ""


    domanda_a_vista: bool = False






    nomi_righe: list[dict] = field(default_factory=list)


@dataclass
class Cattura:
    ""

    id: str
    fonte: str
    canale: str = ""

    record_kb: str = ""
    chiave_gemelli: str = ""

    come_registrata: str = ""
    tipo: str = ""
    tipo_grado: str = ""
    inizio: str = ""
    inizio_da: str = ""
    durata_s: float | None = None
    titolo: str = ""
    titolo_da_owner: bool = False
    lingua: str = ""

    audio: str = "mai"
    audio_in: str = ""
    testo_in: str = ""
    tempi: str = "nessuno"
    voci_separate: bool = False
    n_voci: int | None = None
    presenti: list[Presente] = field(default_factory=list)
    riassunto_in: str = ""
    tema: str = ""
    link_fuori: str = ""

    episodio_kb: str = ""
    episodio_esiste: bool | None = None

    plaud: dict[str, Any] = field(default_factory=dict)



    domande_a_vista: int = 0

    stato_nomi: str = ""
    stato_fonte: str = "trascritta"
    stato: str = "presente"
    impronta: str = ""
    visto_il: str = ""





    lingua_letta: str = ""
    segno_testo: str = ""
    segni_testo: dict[str, Any] = field(default_factory=dict)
    versione_segni: int = 0


    minuti_parlati: int | None = None
    parlato_da_s: float | None = None
    parlato_a_s: float | None = None



    con_te: str = ""
    nella_fonte_fino_al: str = ""
    testo_fatto_da: str = ""


    visto_da: list[str] = field(default_factory=list)
    di_altri: bool = False
    id_documento: str = ""


@dataclass
class PersonaConv:
    ""

    persona_id: str = ""
    nome: str = ""
    grado: str = "non_so"


@dataclass
class Candidato:
    ""

    cattura: str
    motivo: str = ""
    punteggio: float | None = None


@dataclass
class AncheIn:
    ""

    conversazione: str
    motivo: str = ""
    in_comune_s: float | None = None

    parola: str = ""


@dataclass
class Pezzo:
    ""



    cattura: str
    da_s: float | None = None
    a_s: float | None = None
    motivo: str = ""
    segnato: bool = False


@dataclass
class Allineamento:
    ""


    cattura: str
    verso: str = ""
    scarto_s: float | None = None
    come: str = ""


@dataclass
class RigaTempo:
    ""


    cattura: str
    chiave: str = ""
    secondi: float | None = None


@dataclass
class Conversazione:
    ""



    id: str

    principale: str
    catture: list[str] = field(default_factory=list)
    legame: str = "sola"
    titolo: str = ""
    titolo_da: str = ""
    inizio: str = ""
    inizio_da: str = ""
    durata_s: float | None = None
    tipo: str = "non_so"
    tipo_grado: str = ""
    lingua: str = ""
    fonti: list[str] = field(default_factory=list)
    persone: list[PersonaConv] = field(default_factory=list)
    audio: str = "mai"
    stato_nomi: str = ""
    da_vedere: list[str] = field(default_factory=list)
    candidati: list[Candidato] = field(default_factory=list)
    anche_in: list[AncheIn] = field(default_factory=list)
    episodi_kb: list[str] = field(default_factory=list)







    testo_da: str = ""
    testo_pezzi: list[Pezzo] = field(default_factory=list)
    testo_motivo: str = ""
    testo_scelto_da: str = ""
    voci_motivo: str = ""
    audio_da: str = ""
    audio_motivo: str = ""
    audio_scelto_da: str = ""
    durata_parlato_s: float | None = None
    durata_da: str = ""
    ruoli_da_confermare: list[str] = field(default_factory=list)
    versione_ruoli: int = 0

    allineamenti: list[Allineamento] = field(default_factory=list)
    righe_tempo: list[RigaTempo] = field(default_factory=list)


    con_te: str = ""


@dataclass
class Campione:
    ""

    persona: str
    file_id: str
    voci: list[str] = field(default_factory=list)
    da: str = ""


@dataclass
class Battuta:
    ""

    voce: str
    testo: str
    da_s: float | None = None
    a_s: float | None = None


    nome: str = ""


@dataclass
class Saltata:
    chiave: str
    perche: str


@dataclass
class Esito:
    ""


    fonte: str
    ok: bool = True
    records: int = 0
    degraded: bool = False
    errors: list[str] = field(default_factory=list)
    detail: str = ""
    nuove: int = 0
    cambiate: int = 0
    uguali: int = 0
    sparite: int = 0
    doppioni: int = 0
    saltate: list[Saltata] = field(default_factory=list)


_SCHEDE = {
    c.__name__: c
    for c in (
        Presente,
        Voce,
        Cattura,
        PersonaConv,
        Candidato,
        AncheIn,
        Pezzo,
        Allineamento,
        RigaTempo,
        Conversazione,
        Campione,
        Battuta,
        Saltata,
        Esito,
    )
}

_ANNIDATI = {
    ("Cattura", "presenti"): Presente,
    ("Conversazione", "persone"): PersonaConv,
    ("Conversazione", "candidati"): Candidato,
    ("Conversazione", "anche_in"): AncheIn,
    ("Conversazione", "testo_pezzi"): Pezzo,
    ("Conversazione", "allineamenti"): Allineamento,
    ("Conversazione", "righe_tempo"): RigaTempo,
    ("Esito", "saltate"): Saltata,
}


def a_dict(scheda: Any) -> dict[str, Any]:
    ""
    return dataclasses.asdict(scheda)


def da_dict(classe: type, d: dict[str, Any]) -> Any:
    ""

    nomi = {f.name for f in dataclasses.fields(classe)}
    argomenti = {}
    for k, v in d.items():
        if k not in nomi:
            continue
        sotto = _ANNIDATI.get((classe.__name__, k))
        if sotto is not None and isinstance(v, list):
            v = [da_dict(sotto, x) if isinstance(x, dict) else x for x in v]
        argomenti[k] = v
    return classe(**argomenti)





def id_cattura(fonte: str, id_nella_fonte: str) -> str:
    ""

    if not fonte or not id_nella_fonte:
        raise ValueError("source and id are both needed")
    return f"{fonte}:{id_nella_fonte}"


def fonte_di(cattura_id: str) -> str:
    ""

    prefisso = cattura_id.split(":", 1)[0]
    if prefisso.startswith("attio-"):
        return "attio"
    return prefisso


def id_conversazione(principale: str) -> str:
    ""
    return principale if principale.startswith("c:") else f"c:{principale}"


def cattura_di(conversazione_id: str) -> str:
    ""
    return conversazione_id[2:] if conversazione_id.startswith("c:") else conversazione_id


def impronta_file(p: Path) -> str:
    ""
    try:
        s = p.stat()
    except OSError:
        return ""
    return f"{s.st_mtime_ns}:{s.st_size}"






_ORDINE_PRINCIPALE = ("plaud", "attio", "tactiq", "gdrive", "voicememos", "porta")

_ORDINE_TITOLO = ("tactiq", "attio", "gdrive", "plaud", "voicememos", "porta")


def _rango(ordine: tuple[str, ...], fonte: str) -> int:
    return ordine.index(fonte) if fonte in ordine else len(ordine)


def con_ruolo(catture: Iterable[Cattura]) -> list[Cattura]:
    ""

    elenco = list(catture)
    altre = [c for c in elenco if c.stato_fonte not in STATI_SENZA_RUOLO]
    return altre or elenco


def principale_fra(catture: Iterable[Cattura]) -> Cattura:
    ""




    elenco = list(catture)
    if not elenco:
        raise ValueError("no capture")
    elenco = con_ruolo(elenco)
    vive = [c for c in elenco if c.stato_fonte != "sostituita"]
    elenco = vive or elenco
    piene = [c for c in elenco if c.stato_fonte not in ("vuota", "fallita")]
    elenco = piene or elenco
    return min(
        elenco, key=lambda c: (_rango(_ORDINE_PRINCIPALE, c.fonte), -(c.durata_s or 0), c.id)
    )


def titolo_fra(catture: Iterable[Cattura]) -> tuple[str, str]:
    ""


    elenco = list(catture)
    con_titolo = [c for c in con_ruolo(elenco) if (c.titolo or "").strip()] or [
        c for c in elenco if (c.titolo or "").strip()
    ]
    if not con_titolo:
        return "", ""
    di_owner = [c for c in con_titolo if c.titolo_da_owner]
    if di_owner:
        c = min(di_owner, key=lambda c: c.id)
        return c.titolo, "owner"
    c = min(con_titolo, key=lambda c: (_rango(_ORDINE_TITOLO, c.fonte), c.id))
    return c.titolo, c.id


def inizio_fra(catture: Iterable[Cattura]) -> tuple[str, str]:
    ""


    import datetime as _dt

    elenco = list(catture)
    prime = con_ruolo(elenco)
    if prime is not elenco and any(c.inizio for c in prime):
        catture = prime
    else:
        catture = elenco

    def _quando(c: Cattura) -> _dt.datetime | None:
        try:
            d = _dt.datetime.fromisoformat(c.inizio)
        except (TypeError, ValueError):
            return None
        return d if d.tzinfo else d.replace(tzinfo=_dt.UTC)

    con_ora = [(q, c) for c in catture if c.inizio and (q := _quando(c)) is not None]
    forti = [(q, c) for q, c in con_ora if c.inizio_da not in INIZIO_DEBOLE]
    scelta = forti or con_ora
    if not scelta:
        return "", ""
    _, c = min(scelta, key=lambda x: (x[0], x[1].id))
    return c.inizio, c.inizio_da


def grado_migliore(*gradi: str) -> str:
    ""
    noti = [g for g in gradi if g in GRADI]
    if not noti:
        return "non_so"
    return min(noti, key=GRADI.index)




MINUTI_PERSONA_RIGA = 0.5


def chiave_nome(nome: str) -> str:
    ""
    import unicodedata

    n = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode()
    return " ".join(n.replace(".", " ").replace("_", " ").lower().split())


def stessa_persona(a: str | None, b: str | None) -> bool:
    ""


    x, y = chiave_nome(a or "").split(), chiave_nome(b or "").split()
    if not x or not y:
        return False
    if set(x) <= set(y) or set(y) <= set(x):
        return True
    return len(x) > 1 and len(y) > 1 and (x[0], x[-1]) == (y[0], y[-1])


def _minuti_di(x: Any) -> float:
    ""

    if not isinstance(x, int | float) or isinstance(x, bool):
        return 0.0
    m = float(x)
    return m if math.isfinite(m) and m > 0 else 0.0





GRADI_SICURI_RIGA = ("da_te", "letto_sicuro")


def persone_di_righe(nomi_righe: Iterable[Any]) -> tuple[list[dict], float]:
    ""






    per: dict[tuple[str, bool], dict] = {}
    senza = 0.0
    for x in nomi_righe or []:
        if not isinstance(x, dict):
            continue
        minuti = _minuti_di(x.get("minuti"))
        nome = x.get("nome") if isinstance(x.get("nome"), str) else ""
        nome = nome.strip()
        if not nome:
            senza += minuti
            continue
        k = (chiave_nome(nome), str(x.get("grado") or "") in GRADI_SICURI_RIGA)
        p = per.get(k)
        if p is None:
            per[k] = {"nome": nome, "minuti": minuti, "grado": str(x.get("grado") or "non_so"),
                      "da": str(x.get("da") or "")}
        else:
            p["minuti"] += minuti
            p["grado"] = grado_migliore(p["grado"], str(x.get("grado") or ""))
    persone = sorted(
        (p for p in per.values() if p["minuti"] >= MINUTI_PERSONA_RIGA),
        key=lambda p: (-p["minuti"], p["nome"]),
    )
    for p in persone:
        p["minuti"] = round(p["minuti"], 1)
    return persone, round(senza, 1)



GRADI_SENZA_NOME = ("non_so", "ipotesi", "da_chiedere")


def voce_senza_nome(grado: str, minuti: float | None, nomi_righe: Iterable[Any] = ()) -> bool:
    ""

    if grado == "fondo":
        return False
    if grado in GRADI_SENZA_NOME and (minuti or 0) >= MINUTI_PERSONA_RIGA:
        return True
    return persone_di_righe(nomi_righe)[1] >= MINUTI_PERSONA_RIGA


def quante_persone_in_voce(v: Voce) -> int:
    ""

    if not v.nomi_righe:
        return 1
    persone, senza = persone_di_righe(v.nomi_righe)

    nomi = {chiave_nome(p["nome"]) for p in persone}
    return max(1, len(nomi) + (1 if senza >= MINUTI_PERSONA_RIGA else 0))


def stato_nomi_da_cattura(stati: Iterable[str]) -> str:
    ""



    quattro = [STATO_NOMI_DA_CATTURA[s] for s in stati if s in STATO_NOMI_DA_CATTURA]
    if not quattro:
        return ""
    lavoro = [s for s in quattro if s != "non_serve"]
    if not lavoro:
        return "non_serve"
    if all(s == "tutti" for s in lavoro):
        return "tutti"
    if all(s == "nessuno" for s in lavoro):
        return "nessuno"
    return "da_finire"


def controlla_dichiara(d: dict[str, Any]) -> list[str]:
    ""
    sbagli = []
    if d.get("fonte") not in FONTI:
        sbagli.append(f"unknown source: {d.get('fonte')!r}")
    for c in d.get("canali") or []:
        if c not in canali_di(d.get("fonte", "")):
            sbagli.append(f"unknown channel: {c!r}")
    sa = d.get("sa_dare")
    if not isinstance(sa, dict):
        sbagli.append("`sa_dare` is missing")
    else:
        for k in sa:
            if k not in SA_DARE:
                sbagli.append(f"`sa_dare` has an unknown key: {k!r}")
        if "audio" in sa and sa["audio"] not in AUDIO:
            sbagli.append(f"unknown audio: {sa['audio']!r}")
        if "tempi" in sa and sa["tempi"] not in TEMPI:
            sbagli.append(f"unknown tempi: {sa['tempi']!r}")
        if "nomi" in sa and sa["nomi"] not in NOMI_FONTE:
            sbagli.append(f"unknown nomi: {sa['nomi']!r}")
    if not isinstance(d.get("legge"), list):
        sbagli.append("`legge` is missing")
    for p in d.get("legge") or []:
        if str(p).startswith("/") or str(p).startswith("~"):
            sbagli.append(f"`legge` wants paths relative to the data root: {p!r}")
    return sbagli


def valida(scheda: Any) -> list[str]:
    ""
    s: list[str] = []

    def _in(nome: str, valore: str, ammessi: tuple[str, ...], vuoto_ok: bool = True) -> None:
        if (vuoto_ok and not valore) or valore in ammessi:
            return
        s.append(f"{nome}: {valore!r} is not among {ammessi}")

    if isinstance(scheda, Cattura):
        if ":" not in scheda.id:
            s.append(f"id without a source: {scheda.id!r}")
        _in("fonte", scheda.fonte, FONTI, vuoto_ok=False)
        if scheda.canale and scheda.canale not in canali_di(scheda.fonte):
            s.append(f"canale: {scheda.canale!r} is not a channel of {scheda.fonte}")
        _in("come_registrata", scheda.come_registrata, COME_REGISTRATA)
        _in("tipo", scheda.tipo, TIPI)
        _in("tipo_grado", scheda.tipo_grado, TIPO_GRADI)
        _in("inizio_da", scheda.inizio_da, INIZIO_DA)
        if scheda.inizio and not scheda.inizio_da:
            s.append("inizio without inizio_da")
        _in("audio", scheda.audio, AUDIO, vuoto_ok=False)
        _in("tempi", scheda.tempi, TEMPI, vuoto_ok=False)
        for p in scheda.presenti:
            _in("presenti.da", p.da, PRESENTI_DA, vuoto_ok=False)
        _in("stato_nomi", scheda.stato_nomi, STATI_NOMI_CATTURA)
        _in("stato_fonte", scheda.stato_fonte, STATO_FONTE, vuoto_ok=False)
        _in("stato", scheda.stato, STATO, vuoto_ok=False)
        for nome in ("audio_in", "testo_in", "riassunto_in"):
            v = getattr(scheda, nome)
            if v and (v.startswith("/") or v.startswith("~")):
                s.append(f"{nome} wants a path relative to the data root: {v!r}")

        _in("segno_testo", scheda.segno_testo, SEGNO_TESTO)
        _in("con_te", scheda.con_te, CON_TE)
        _in("testo_fatto_da", scheda.testo_fatto_da, TESTO_FATTO_DA)
        for p in scheda.presenti:
            if isinstance(p, Presente):
                _in("presenti.risposta", p.risposta, RISPOSTA_INVITO)
        if scheda.minuti_parlati is not None and scheda.minuti_parlati < 0:
            s.append(f"negative minuti_parlati: {scheda.minuti_parlati!r}")
        if scheda.segno_testo and not scheda.versione_segni:
            s.append("segno_testo without versione_segni")
    elif isinstance(scheda, Voce):
        _in("grado", scheda.grado, GRADI, vuoto_ok=False)
        _in("grado_da", scheda.grado_da, GRADO_DA)
        for g in scheda.segni:
            _in("segni", g, SEGNI_VOCE, vuoto_ok=False)

        for x in scheda.nomi_righe or []:
            if not isinstance(x, dict):
                s.append(f"nomi_righe: {x!r} is not a dictionary")
                continue
            _in("nomi_righe.grado", str(x.get("grado") or ""), GRADI, vuoto_ok=False)
            for k in ("nome", "da", "etichetta"):
                if not isinstance(x.get(k, ""), str):
                    s.append(f"nomi_righe.{k}: {x.get(k)!r} is not a text")
            m = x.get("minuti")
            if m is not None and (
                not isinstance(m, int | float)
                or isinstance(m, bool)
                or not math.isfinite(m)
                or m < 0
            ):
                s.append(f"nomi_righe.minuti: {m!r} is not a number of minutes")
    elif isinstance(scheda, Conversazione):
        if not scheda.id.startswith("c:"):
            s.append(f"recording id without c: {scheda.id!r}")
        if scheda.principale not in scheda.catture:
            s.append("the principale is not among the captures")
        _in("legame", scheda.legame, LEGAME, vuoto_ok=False)
        for a in scheda.anche_in:
            _in("anche_in.motivo", a.motivo, MOTIVO_ANCHE_IN)
        for k in scheda.candidati:
            _in("candidati.motivo", k.motivo, MOTIVO_CANDIDATO)
        _in("tipo", scheda.tipo, TIPI, vuoto_ok=False)
        if scheda.tipo == "non_so" and scheda.tipo_grado:
            s.append("«non_so» has no grade")
        _in("tipo_grado", scheda.tipo_grado, TIPO_GRADI)
        _in("audio", scheda.audio, AUDIO, vuoto_ok=False)
        _in("stato_nomi", scheda.stato_nomi, STATI_NOMI)
        for k in scheda.da_vedere:
            _in("da_vedere", k, DA_VEDERE, vuoto_ok=False)
        for p in scheda.persone:
            _in("persone.grado", p.grado, GRADI, vuoto_ok=False)

        for a in scheda.anche_in:
            _in("anche_in.parola", a.parola, PAROLA_ANCHE_IN)
        for nome in ("testo_da", "audio_da"):
            v = getattr(scheda, nome)
            if v and v not in scheda.catture:
                s.append(f"{nome} is not among the captures: {v!r}")
        _in("testo_motivo", scheda.testo_motivo, MOTIVO_TESTO)
        _in("testo_scelto_da", scheda.testo_scelto_da, SCELTO_DA)
        _in("voci_motivo", scheda.voci_motivo, MOTIVO_VOCI)
        _in("audio_motivo", scheda.audio_motivo, MOTIVO_AUDIO)
        _in("audio_scelto_da", scheda.audio_scelto_da, SCELTO_DA)
        _in("durata_da", scheda.durata_da, DURATA_DA)
        for k in scheda.ruoli_da_confermare:
            _in("ruoli_da_confermare", k, DA_CONFERMARE_RUOLI, vuoto_ok=False)
        for pz in scheda.testo_pezzi:
            if pz.cattura not in scheda.catture:
                s.append(f"piece from a capture that is not part of the recording: {pz.cattura!r}")
            _in("testo_pezzi.motivo", pz.motivo, MOTIVO_PEZZO)
        for al in scheda.allineamenti:
            _in("allineamenti.come", al.come, COME_ALLINEATA)
        for r in scheda.righe_tempo:
            _in("righe_tempo.chiave", r.chiave, RIGHE_TEMPO, vuoto_ok=False)
        _in("con_te", scheda.con_te, CON_TE)
        if (
            (scheda.testo_da or scheda.testo_pezzi)
            and not scheda.versione_ruoli
            and scheda.testo_scelto_da != "owner"
        ):
            s.append("roles written without versione_ruoli")
    return s
