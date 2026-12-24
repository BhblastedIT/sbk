""






















from __future__ import annotations

import gzip
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

API_BASE = "https://api-euc1.plaud.ai"
ELENCO = "/file-app/v4/recordings/all"
DETTAGLIO = "/file-app/v4/files/detail/{}"

PAGINA = 500

PAGINE_MAX = 1000
PREFISSI = ("of_", "f_")

TOKEN_SCADUTO = -419
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"


AUDIO = "AUDIO"
TRASCRIZIONE = "TRANSCRIPT"
RIFINITA = "POLISHED_TRANSCRIPT"
RIASSUNTO = "SUMMARY"
SCHEMA = "OUTLINE"





SCENE_UGUALI = (7, 101, 102, 1000)
SCENA_REGISTRATORE = 1

Get = Callable[[str], dict]


class ErroreV4(RuntimeError):
    ""


class ElencoRifiutato(ErroreV4):
    ""

    def __init__(self, status: Any, msg: Any):
        self.status = status
        self.msg = msg
        super().__init__(f"elenco 4.0 rifiutato: status={status} msg={msg!r}")





def id32(file_id_v4: str) -> str:
    ""
    for p in PREFISSI:
        if file_id_v4.startswith(p):
            return file_id_v4[len(p) :]
    raise ErroreV4(f"4.0 id without a known prefix: {file_id_v4[:12]!r}")


def mappa_id_v4(indice: list[dict] | None) -> dict[str, str]:
    ""
    return {
        str(x["id"]): x["file_id_v4"]
        for x in indice or []
        if isinstance(x, dict) and x.get("id") and x.get("file_id_v4")
    }


def leggi_indice(path: Path) -> list[dict]:
    ""
    try:
        dati = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return dati if isinstance(dati, list) else []


def id_v4(identificativo: str, mappa: dict[str, str] | None = None) -> str:
    ""

    if identificativo.startswith(PREFISSI):
        return identificativo
    return (mappa or {}).get(identificativo) or f"of_{identificativo}"


def scena_vecchia(scene_source: Any) -> int | None:
    ""
    if isinstance(scene_source, bool) or not isinstance(scene_source, int):
        return None
    return scene_source if scene_source in SCENE_UGUALI else SCENA_REGISTRATORE





def _path_elenco(cursore: str | None, pagina: int) -> str:
    q = {"page_size": pagina, "sort_by": "start_time", "sort_order": "desc"}
    if cursore:
        q["cursor"] = cursore
    return f"{ELENCO}?{urllib.parse.urlencode(q)}"


def elenco(
    get: Get,
    pagina: int = PAGINA,
    rinnova: Callable[[], None] | None = None,
    pagine_max: int = PAGINE_MAX,
) -> list[dict]:
    ""





    viste: dict[str, dict] = {}
    cursore: str | None = None
    cursori: set[str] = set()
    rinnovato = False
    for _ in range(pagine_max):
        path = _path_elenco(cursore, pagina)
        d = get(path)
        if d.get("status") == TOKEN_SCADUTO and rinnova and not rinnovato:
            rinnova()
            rinnovato = True
            d = get(path)
        if d.get("status") not in (0, None) or not isinstance(d.get("data"), dict):
            raise ElencoRifiutato(d.get("status"), d.get("msg"))
        voci = d["data"].get("items") or []
        nuove = [v for v in voci if v.get("file_id") not in viste]
        if voci and not nuove:
            raise ErroreV4(f"4.0 list: the page after {len(viste)} items repeats items already seen")
        for v in nuove:
            viste[v["file_id"]] = v
        cursore = d["data"].get("next_cursor")
        if not voci and cursore:
            raise ErroreV4(
                f"4.0 list: an empty page after {len(viste)} items still has a cursor"
            )
        if not cursore:
            break
        if cursore in cursori:
            raise ErroreV4(f"4.0 list: the cursor comes back the same after {len(viste)} items")
        cursori.add(cursore)
    else:
        raise ErroreV4(f"4.0 list: over {pagine_max} pages, the cursor does not end")
    per_id32: dict[str, str] = {}
    for fid in viste:
        k = id32(fid)
        if k in per_id32:
            raise ErroreV4(f"two 4.0 ids with the same id32: {per_id32[k][:12]}… and {fid[:12]}…")
        per_id32[k] = fid
    return list(viste.values())




MANCANTI_MAX = 50

NON_TROVATA = (-1800311,)
TOLTA = "tolta"
CESTINATA = "cestinata"
PRESENTE = "presente"


def stato_di_una_mancante(get: Get, file_id_v4: str) -> str:
    ""


    d = get(DETTAGLIO.format(urllib.parse.quote(file_id_v4)))
    stato = d.get("status")
    if stato in NON_TROVATA:
        return TOLTA
    if stato not in (0, None) or not isinstance(d.get("data"), dict):
        raise ErroreV4(f"4.0 detail of {file_id_v4[:12]}…: status={stato} msg={d.get('msg')!r}")
    nodo = d["data"].get("node") or {}
    meta = d["data"].get("meta") or {}
    if nodo.get("trash_info") or meta.get("status") not in (1, None):
        return CESTINATA
    return PRESENTE


def controlla_mancanti(
    get: Get, ids_elenco: set[str], prima: dict[str, dict], mappa: dict[str, str] | None = None
) -> list[dict]:
    ""






    mancanti = sorted(
        k for k, v in prima.items() if k not in ids_elenco and not (v or {}).get("is_trash")
    )
    if not mancanti:
        return []
    if len(mancanti) > MANCANTI_MAX:
        raise ErroreV4(
            f"Plaud list incomplete: {len(mancanti)} recordings of the previous index are missing, over "
            f"{MANCANTI_MAX}: it is a truncated list, they are not checked one by one"
        )
    tolte, presenti = [], []
    for k in mancanti:
        come = stato_di_una_mancante(get, id_v4(k, mappa))
        (presenti if come == PRESENTE else tolte).append({"id": k, "come": come})
    if presenti:
        raise ErroreV4(
            f"Plaud list incomplete: {len(presenti)} recordings of the previous index are missing from the list but "
            f"Plaud still returns them (for example {presenti[0]['id'][:8]})"
        )
    return tolte


def trascritta(voce: dict) -> bool:
    ""
    return voce.get("file_transcription_status") == 1


def dettaglio(get: Get, file_id_v4: str) -> dict:
    ""
    d = get(DETTAGLIO.format(urllib.parse.quote(file_id_v4)))
    if d.get("status") not in (0, None) or not isinstance(d.get("data"), dict):
        raise ErroreV4(
            f"dettaglio 4.0 rifiutato per {file_id_v4[:12]}…: status={d.get('status')} msg={d.get('msg')!r}"
        )
    return d["data"]


def oggetto(dati: dict, tipo: str) -> dict | None:
    ""
    return next(
        (
            o
            for o in dati.get("objects") or []
            if isinstance(o, dict) and o.get("object_type") == tipo
        ),
        None,
    )





def scarica_url(url: str, timeout: int = 120, opener=urllib.request.urlopen) -> bytes:
    ""
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"}
    )
    with opener(req, timeout=timeout) as r:
        b = r.read()
        compresso = (getattr(r, "headers", None) or {}).get("Content-Encoding") == "gzip"
    if b[:2] == b"\x1f\x8b" or compresso:
        b = gzip.decompress(b)
    return b



FALLITA_SU_PLAUD = "fallita_su_plaud_"



SENZA_CODICE_V4 = -1


def trascrizione(
    dati: dict, scarica: Callable[[str], bytes] = scarica_url, trascritta_in_elenco: bool = True
) -> Any:
    ""




    o = oggetto(dati, TRASCRIZIONE)
    if o is None:
        if not trascritta_in_elenco:
            return {"_error": f"{FALLITA_SU_PLAUD}{SENZA_CODICE_V4}"}
        return {"_error": "no_transcript"}
    url = o.get("content_url")
    if not url:
        stato = o.get("task_status")
        if isinstance(stato, int) and stato < 0:
            return {"_error": f"{FALLITA_SU_PLAUD}{stato}"}
        return {"_error": "no_link"}
    grezzo = scarica(url).decode("utf-8", errors="replace")
    try:
        return json.loads(grezzo)
    except json.JSONDecodeError:
        return {"_raw": grezzo[:5000]}


def estensione(o: dict) -> str:
    ""
    url = o.get("content_url") or ""
    nome = urllib.parse.unquote(url.split("?")[0].rsplit("/", 1)[-1])
    m = re.search(r"\.([A-Za-z0-9]{2,5})$", nome)
    if m:
        return "." + m.group(1).lower()
    return {"audio/ogg": ".ogg", "audio/opus": ".opus", "audio/mpeg": ".mp3"}.get(
        o.get("mime_type") or "", ""
    )


def audio(dati: dict) -> dict | None:
    ""

    o = oggetto(dati, AUDIO)
    if not o or not o.get("content_url"):
        return None
    durata = (dati.get("meta") or {}).get("duration")
    return {
        "url": o["content_url"],
        "mime": o.get("mime_type"),
        "byte": o.get("object_size"),
        "estensione": estensione(o),
        "durata_s": durata / 1000 if isinstance(durata, int | float) else None,
    }





def wt() -> str:
    ""


    from tools.plaud import pl_auth_refresh as par
    from tools.plaud.pl_wt_auth import TokenKind, decode_jwt_payload, select_token

    def scade(tok: str | None) -> float:
        try:
            return float(decode_jwt_payload(tok).get("exp") or 0) if tok else 0.0
        except Exception:  # noqa: BLE001 - unreadable token: it loses the comparison
            return 0.0

    salvato = par.load_saved_wt()
    try:
        dallo_store = select_token(par.load_store_py(), TokenKind.WT)
    except Exception:  # noqa: BLE001 - unreadable store: the saved one stays
        dallo_store = None
    scelto = dallo_store if scade(dallo_store) > scade(salvato) else salvato
    if scelto and scade(scelto) > time.time():
        return scelto
    return rinnova_wt()


def rinnova_wt() -> str:
    ""
    from tools.plaud import pl_auth_refresh as par

    r = par.refresh_wt(par.build_context(par.load_store_py()))
    par.save_wt(r["found"])
    return r["found"]["WT"]


class Plaud4:
    ""



    def __init__(
        self, token: str | None = None, base: str = API_BASE, pausa: float = 0.0, opener=None
    ):
        self._token = token
        self.base = base.rstrip("/")
        self.pausa = pausa
        self._opener = opener or urllib.request.urlopen
        self._mappa: dict[str, str] | None = None

    @property
    def token(self) -> str:
        if not self._token:
            self._token = wt()
        return self._token

    def get(self, path: str, timeout: int = 60) -> dict:
        ""
        if self.pausa:
            time.sleep(self.pausa)
        req = urllib.request.Request(
            self.base + path,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json",
                "Accept-Encoding": "gzip",
                "User-Agent": USER_AGENT,
                "app-platform": "desktop",
            },
        )
        try:
            with self._opener(req, timeout=timeout) as r:
                b = r.read()
        except urllib.error.HTTPError as e:
            if e.code == 401:
                return {"status": TOKEN_SCADUTO, "msg": "http 401"}
            raise
        if b[:2] == b"\x1f\x8b":
            b = gzip.decompress(b)
        return json.loads(b)

    def _get_rinnovando(self, path: str) -> dict:
        d = self.get(path)
        if d.get("status") == TOKEN_SCADUTO:
            self.rinnova()
            d = self.get(path)
        return d

    def rinnova(self) -> None:
        self._token = rinnova_wt()

    def elenco(self) -> list[dict]:
        return elenco(self.get, rinnova=self.rinnova)

    def dettaglio(self, identificativo: str) -> dict:
        return dettaglio(self._get_rinnovando, id_v4(identificativo, self.mappa()))

    def mappa(self) -> dict[str, str]:
        ""
        if self._mappa is None:
            try:
                from tools.sbk_config import PLAUD_DIR
            except ImportError:
                from sbk_config import PLAUD_DIR
            self._mappa = mappa_id_v4(leggi_indice(PLAUD_DIR / "_file_index.json"))
        return self._mappa

    def audio(self, identificativo: str) -> dict | None:
        ""

        return audio(self.dettaglio(identificativo))

    def trascrizione(self, identificativo: str) -> Any:
        return trascrizione(
            self.dettaglio(identificativo), scarica=lambda u: scarica_url(u, opener=self._opener)
        )
