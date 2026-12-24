""















































































from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import secrets
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

try:
    from . import au_scheda as S
except ImportError:  # pragma: no cover
    import au_scheda as S  # type: ignore[no-redef]

TIPI_RIGA = ("trovato", "unite", "separate", "principale", "ritira", "smentito", "testo", "audio")
DI_OWNER = ("unite", "separate", "principale", "ritira", "testo", "audio")

SCELTE_DI_OWNER = ("principale", "testo", "audio")

DELLA_MACCHINA = ("trovato", "smentito")

METODO_COPIA = "stesso_testo"


METODO_COPIA_PLAUD = "copie_plaud"


METODO_STESSO_FILE = "stesso_file"

METODO_STESSO_DOCUMENTO = "stesso_documento"
METODI_COPIA = (METODO_COPIA, METODO_COPIA_PLAUD, METODO_STESSO_FILE, METODO_STESSO_DOCUMENTO)

METODO_TURNI = "turni"

METODO_TITOLO_E_GIORNO = "titolo_e_giorno"



METODO_STESSA_RIUNIONE = "stessa_riunione"

METODI_SENZA_PAROLE = (*METODI_COPIA, METODO_TURNI, METODO_TITOLO_E_GIORNO, METODO_STESSA_RIUNIONE)

METODI_NON_PARLATO = (METODO_TITOLO_E_GIORNO, METODO_STESSA_RIUNIONE)


METODI_TESTO_SENZA_TEMPO = (METODO_TITOLO_E_GIORNO, METODO_STESSA_RIUNIONE)





METODI_UNIONE_REGISTRAZIONE = (METODO_TURNI, METODO_TITOLO_E_GIORNO, METODO_STESSA_RIUNIONE)

VERSIONE_CON_TERNE = 2




COPERTA_DA_UNA = 0.70
DA = ("abbinatore", "owner")
VIA = ("giro", "app", "terminale")


class RigaNonValida(ValueError):
    ""


def _adesso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _nuovo_id(quando: str) -> str:
    d = dt.datetime.fromisoformat(quando)
    return f"l-{d:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"


def coppia(a: str, b: str) -> tuple[str, str]:
    ""
    return (a, b) if a <= b else (b, a)


def percorso_legami(radice: Path | None = None) -> Path:
    return S.percorso("legami", radice)





def nuova_riga(
    tipo: str,
    *,
    da: str,
    via: str,
    a: str = "",
    b: str = "",
    prova: dict | None = None,
    rif: str = "",
    conversazione: str = "",
    cattura: str = "",
    quando: str | None = None,
    pezzi: bool = False,
) -> dict:
    ""

    if tipo not in TIPI_RIGA:
        raise RigaNonValida("tipo_sconosciuto")
    if da not in DA or via not in VIA:
        raise RigaNonValida("da_o_via_sconosciuti")
    if tipo in DI_OWNER and da != "owner":
        raise RigaNonValida("riga_solo_di_owner")
    if tipo in DELLA_MACCHINA and da != "abbinatore":
        raise RigaNonValida("trovato_solo_dall_abbinatore")
    quando = quando or _adesso()
    riga: dict = {"id": _nuovo_id(quando), "tipo": tipo}
    if tipo in ("trovato", "unite", "separate"):
        if not a or not b or a == b:
            raise RigaNonValida("coppia_non_valida")
        riga |= {"a": a, "b": b}
    if tipo == "trovato":
        if not prova:
            raise RigaNonValida("trovato_senza_prova")
        riga["prova"] = prova
    if tipo in SCELTE_DI_OWNER:
        if not conversazione or not cattura:
            raise RigaNonValida("principale_senza_cattura")
        riga |= {"conversazione": S.id_conversazione(conversazione), "cattura": cattura}
        if tipo == "testo":
            riga["pezzi"] = bool(pezzi)
    if tipo in ("ritira", "smentito"):
        if not rif:
            raise RigaNonValida("ritira_senza_riga")
        riga["rif"] = rif
    if tipo == "smentito" and prova:
        riga["prova"] = prova
    riga |= {"da": da, "via": via, "quando": quando}
    return riga


def accoda(righe: list[dict], path: Path | None = None) -> None:
    ""
    p = path or percorso_legami()
    p.parent.mkdir(parents=True, exist_ok=True)
    dati = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in righe).encode()
    while True:
        fd = os.open(p, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                if os.fstat(fd).st_ino != os.stat(p).st_ino:
                    continue
            except FileNotFoundError:
                continue
            fine = os.fstat(fd).st_size
            if fine and os.pread(fd, 1, fine - 1) != b"\n":
                dati = b"\n" + dati
            resto = memoryview(dati)
            while resto:
                resto = resto[os.write(fd, resto) :]
            os.fsync(fd)
            return
        finally:
            os.close(fd)


def scrivi(riga: dict, path: Path | None = None) -> dict:
    ""
    p = path or percorso_legami()
    accoda([riga], p)
    righe, _ = leggi(p)
    return {
        "ok": True,
        "registrata": any(r.get("id") == riga["id"] for r in righe),
        "id": riga["id"],
        "riga": riga,
    }





def leggi(path: Path | None = None, da_byte: int = 0) -> tuple[list[dict], int]:
    ""

    p = path or percorso_legami()
    try:
        with p.open("rb") as f:
            f.seek(da_byte)
            dati = f.read()
    except FileNotFoundError:
        return [], 0
    fine = da_byte + len(dati)

    if dati and not dati.endswith(b"\n"):
        taglio = dati.rfind(b"\n") + 1
        fine = da_byte + taglio
        dati = dati[:taglio]
    righe = []
    for testo in dati.decode("utf-8", errors="replace").splitlines():
        if not testo.strip():
            continue
        try:
            r = json.loads(testo)
        except json.JSONDecodeError:
            continue
        if isinstance(r, dict) and r.get("tipo") in TIPI_RIGA and r.get("id"):
            righe.append(r)
    return righe, fine


def ritirate(righe: Iterable[dict]) -> set[str]:
    ""
    elenco = list(righe)
    di_owner = {r["id"] for r in elenco if r.get("da") == "owner" and r.get("tipo") != "ritira"}
    return {
        r.get("rif", "") for r in elenco if r.get("tipo") == "ritira" and r.get("rif") in di_owner
    }


def smentiti(righe: Iterable[dict]) -> set[str]:
    ""
    elenco = list(righe)
    trovati = {r["id"] for r in elenco if r.get("tipo") == "trovato"}
    return {
        r.get("rif", "") for r in elenco if r.get("tipo") == "smentito" and r.get("rif") in trovati
    }


@dataclass
class Decisione:
    ""

    tipo: str
    riga: dict
    parole_rare: int = 0


def decisioni(righe: Iterable[dict]) -> dict[tuple[str, str], Decisione]:
    ""
    elenco = list(righe)
    via = ritirate(elenco)
    no = smentiti(elenco)
    fuori: dict[tuple[str, str], Decisione] = {}
    di_owner: dict[tuple[str, str], dict] = {}
    for r in elenco:
        if (
            r.get("tipo") not in ("trovato", "unite", "separate")
            or not r.get("a")
            or not r.get("b")
        ):
            continue
        k = coppia(r["a"], r["b"])
        if r["tipo"] == "trovato":
            if r["id"] in no:
                continue
            n = int((r.get("prova") or {}).get("parole_rare") or 0)
            prima = fuori.get(k)
            if prima is None or (prima.tipo == "trovato" and n > prima.parole_rare):
                fuori[k] = Decisione("trovato", r, n)
        elif r["id"] not in via:
            di_owner[k] = r
    for k, r in di_owner.items():
        n = fuori[k].parole_rare if k in fuori else 0
        fuori[k] = Decisione(r["tipo"], r, n)
    return fuori


def ha_righe(righe: Iterable[dict], a: str, b: str) -> bool:
    ""
    k = coppia(a, b)
    return any(
        r.get("a") and r.get("b") and coppia(r["a"], r["b"]) == k
        for r in righe
        if r.get("tipo") in ("trovato", "unite", "separate")
    )


def scelte_di_owner(righe: Iterable[dict], tipo: str = "principale") -> dict[str, dict]:
    ""

    if tipo not in SCELTE_DI_OWNER:
        raise ValueError(tipo)
    elenco = list(righe)
    via = ritirate(elenco)
    fuori: dict[str, dict] = {}
    for r in elenco:
        if r.get("tipo") == tipo and r["id"] not in via and r.get("cattura"):
            fuori[r["cattura"]] = r
    return fuori


def principali_di_owner(righe: Iterable[dict]) -> dict[str, dict]:
    ""

    return scelte_di_owner(righe, "principale")


def da_riprovare(riga: dict) -> bool:
    ""


    if riga.get("tipo") != "trovato":
        return False
    prova = riga.get("prova") or {}
    if prova.get("metodo") in METODI_SENZA_PAROLE:
        return False
    return int(prova.get("versione") or 0) < VERSIONE_CON_TERNE


def nominate(righe: Iterable[dict]) -> set[str]:
    ""
    fuori: set[str] = set()
    for r in righe:
        for k in ("a", "b", "cattura"):
            if r.get(k):
                fuori.add(r[k])
    return fuori





@dataclass
class Gruppo:
    principale: (
        str
    )
    membri: dict[str, tuple[str, str]] = field(
        default_factory=dict
    )
    legame: str = "sola"


    scelta: str = ""


    testo_scelto: str = ""
    audio_scelto: str = ""

    @property
    def catture(self) -> list[str]:
        return sorted(self.membri)

    @property
    def voci_da(self) -> str:
        ""
        return self.scelta or self.principale


@dataclass
class Anche:
    cattura: str


    principale_del_gruppo: str
    motivo: str
    in_comune_s: float | None
    legame_id: str


def gruppi(
    catture: Iterable[str],
    righe: Iterable[dict],
    *,
    principale: Callable[[list[str]], str],
    pezzi: dict[str, list[str]] | None = None,
    si_toccano: Callable[[str, str], bool] | None = None,
    non_valide: Iterable[tuple[str, str]] | None = None,
    copertura: Callable[[str, list[str]], float] | None = None,
    online: Callable[[str], bool] | None = None,
    persone: Callable[[str], set[str]] | None = None,
    gruppi_provati: bool = False,
    bocciate: Iterable[tuple[str, str]] | None = None,
    senza_parlato: Callable[[str], bool] | None = None,
) -> tuple[list[Gruppo], list[Anche]]:
    ""


















    tutte = set(catture)

    def _testo(x: str) -> bool:
        return senza_parlato is not None and bool(senza_parlato(x))

    elenco = list(righe)
    decise = decisioni(elenco)
    scelte_voci = principali_di_owner(elenco)
    scelte_testo = scelte_di_owner(elenco, "testo")
    scelte_audio = scelte_di_owner(elenco, "audio")
    posizione = {r.get("id"): i for i, r in enumerate(elenco)}
    separate = {k for k, d in decise.items() if d.tipo == "separate"}
    escluse = {coppia(*k) for k in (non_valide or ())}


    valide = [
        (k, d)
        for k, d in decise.items()
        if d.tipo in ("unite", "trovato")
        and k[0] in tutte
        and k[1] in tutte
        and not (d.tipo == "trovato" and k in escluse)
    ]
    legate = {k for k, _ in valide}

    def _tocca(x: str, y: str) -> bool:
        ""
        if coppia(x, y) in legate:
            return True
        return True if si_toccano is None else bool(si_toccano(x, y))

    gruppo_di: dict[str, Gruppo] = {}
    famiglia: dict[str, str] = {}


    for originale, figli in sorted((pezzi or {}).items()):
        dentro = [x for x in [originale, *figli] if x in tutte and x not in gruppo_di]
        if len(dentro) < 2:
            continue
        g = Gruppo(principale="", membri=dict.fromkeys(dentro, ("pezzi", "")), legame="pezzi")
        g.principale = principale(sorted(g.membri))
        for x in dentro:
            gruppo_di[x] = g
            famiglia[x] = originale



    lid_di = {k: d.riga.get("id", "") for k, d in valide}
    copie = sorted(
        k
        for k, d in valide
        if d.tipo == "trovato" and (d.riga.get("prova") or {}).get("metodo") in METODI_COPIA
    )
    for a, b in copie:
        ga, gb = gruppo_di.get(a), gruppo_di.get(b)
        if ga is not None and ga is gb:
            continue
        m = ("trovato", lid_di[(a, b)])
        if ga is None and gb is None:
            g = Gruppo(principale="", membri={a: m, b: m})
            famiglia[a] = famiglia[b] = a
        elif ga is None or gb is None:
            g, nuova, vecchia = (gb, a, b) if ga is None else (ga, b, a)
            g.membri[nuova] = m
            famiglia[nuova] = famiglia.get(vecchia, vecchia)
        else:
            g = ga
            for x, mm in gb.membri.items():
                g.membri[x] = mm
                famiglia[x] = famiglia.get(a, a)
        g.principale = principale(sorted(g.membri))
        for x in g.membri:
            gruppo_di[x] = g
    gia_fatte = set(copie)

    def _unita(x: str) -> str:
        return famiglia.get(x, x)

    def _nel_tempo(x: str) -> bool:
        ""

        return x not in famiglia and not _testo(x)


    soci: dict[str, set[str]] = {}
    for (a, b), d in valide:
        if d.tipo != "trovato" or _unita(a) == _unita(b):
            continue
        if (d.riga.get("prova") or {}).get("metodo") in METODI_NON_PARLATO:
            continue
        soci.setdefault(_unita(a), set()).add(b)
        soci.setdefault(_unita(b), set()).add(a)
    contenitori: set[str] = set()
    for u, ss in soci.items():
        el = sorted(ss)
        if any(
            _unita(x) != _unita(y) and not _tocca(x, y)
            for i, x in enumerate(el)
            for y in el[i + 1 :]
        ):
            contenitori.add(u)

    chiamate: set[str] = {u for u in contenitori if online is not None and online(u)}
    contenitori -= chiamate

    def _persone_di(xs: Iterable[str]) -> set[str]:
        fuori: set[str] = set()
        if persone is not None:
            for x in xs:
                fuori |= set(persone(x) or ())
        return fuori

    def _guardia(dentro: Iterable[str], g_chiamata: Iterable[str]) -> bool:
        ""
        pd = _persone_di(dentro)
        return not pd or bool(pd & _persone_di(g_chiamata))

    def _con_la_chiamata(x: str, membri: Iterable[str]) -> bool:
        ""

        return all(
            _tocca(x, y)
            for y in membri
            if _nel_tempo(y) and online is not None and online(y) and y != x
        )




    valide.sort(key=lambda kd: (0 if kd[1].tipo == "trovato" else 1, -kd[1].parole_rare, kd[0]))

    grezze: list[tuple[str, str, str, float | None, str]] = []

    def _divisi(g1: Gruppo, g2: Gruppo) -> bool:
        return any(coppia(x, y) in separate for x in g1.membri for y in g2.membri)

    def _compatibile(libera: str, g: Gruppo) -> bool:


        return all(_tocca(libera, x) for x in g.membri if _nel_tempo(x))




    smentite = smentiti(elenco)
    per_unione: dict[tuple[str, str], str] = {}
    for r in elenco:
        m_r = (r.get("prova") or {}).get("metodo")
        if (
            r.get("tipo") == "trovato"
            and r.get("a")
            and r.get("b")
            and r.get("id") not in smentite
            and m_r in METODI_UNIONE_REGISTRAZIONE
        ):
            per_unione.setdefault(coppia(r["a"], r["b"]), m_r)


    col_parlato = {
        k
        for k, d in valide
        if d.tipo == "trovato"
        and (d.riga.get("prova") or {}).get("metodo") not in METODI_NON_PARLATO
    }

    def _da_toccare(g: Gruppo) -> list[str]:
        ""



        return [
            x
            for x in g.membri
            if _nel_tempo(x) and (x == g.principale or coppia(x, g.principale) not in col_parlato)
        ]

    for (a, b), d in valide:
        if (a, b) in gia_fatte:
            continue
        motivo = "a_mano" if d.tipo == "unite" else "trovato"
        metodo = (d.riga.get("prova") or {}).get("metodo") if d.tipo == "trovato" else ""
        if d.tipo == "trovato" and (a, b) in per_unione:
            metodo = per_unione[
                (a, b)
            ]
        lid = d.riga.get("id", "")
        in_comune = (d.riga.get("prova") or {}).get("in_comune_s")


        if d.tipo == "trovato" and (_unita(a) in contenitori) != (_unita(b) in contenitori):
            lunga, dentro = (a, b) if _unita(a) in contenitori else (b, a)
            grezze.append((lunga, dentro, "contiene", in_comune, lid))
            grezze.append((dentro, lunga, "dentro", in_comune, lid))
            continue
        ga, gb = gruppo_di.get(a), gruppo_di.get(b)

        ca, cb = _unita(a) in chiamate, _unita(b) in chiamate
        via_chiamata = d.tipo == "trovato" and ca != cb
        chiamata, dentro_x = (a, b) if ca else (b, a)
        if ga is None and gb is None:
            if via_chiamata and not _guardia([dentro_x], [chiamata]):
                grezze.append((chiamata, dentro_x, "contiene", in_comune, lid))
                grezze.append((dentro_x, chiamata, "dentro", in_comune, lid))
                continue
            g = Gruppo(principale="", membri={a: (motivo, lid), b: (motivo, lid)})
            g.principale = principale(sorted(g.membri))
            gruppo_di[a] = gruppo_di[b] = g
            continue
        if ga is not None and gb is not None:
            if ga is gb:
                continue
            if d.tipo == "unite" and not _divisi(ga, gb):
                for x, m in gb.membri.items():
                    ga.membri[x] = m
                    gruppo_di[x] = ga
                ga.principale = principale(sorted(ga.membri))
                ga.legame = "a_mano"
                continue
            if via_chiamata:
                gc, go = gruppo_di[chiamata], gruppo_di[dentro_x]
                if not _guardia(go.membri, gc.membri):
                    grezze.append((chiamata, dentro_x, "contiene", in_comune, lid))
                    grezze.append((dentro_x, chiamata, "dentro", in_comune, lid))
                    continue
                if (
                    not _divisi(gc, go)
                    and not any(_unita(x) in contenitori for x in go.membri)
                    and all(_con_la_chiamata(x, gc.membri) for x in go.membri if _nel_tempo(x))
                ):
                    for x, m in go.membri.items():
                        gc.membri[x] = m
                        gruppo_di[x] = gc
                    gc.principale = principale(sorted(gc.membri))
                    continue

            if (
                metodo in METODI_UNIONE_REGISTRAZIONE
                and not _divisi(ga, gb)
                and not any(_unita(x) in contenitori for x in [*ga.membri, *gb.membri])
                and (

                    all(_tocca(x, y) for x in _da_toccare(ga) for y in _da_toccare(gb))
                    or (
                        metodo in METODI_TESTO_SENZA_TEMPO
                        and (all(map(_testo, ga.membri)) or all(map(_testo, gb.membri)))
                    )
                )
            ):
                for x, m in gb.membri.items():
                    ga.membri[x] = m
                    gruppo_di[x] = ga
                ga.principale = principale(sorted(ga.membri))
                continue
            grezze.append((b, a, motivo, in_comune, lid))
            grezze.append((a, b, motivo, in_comune, lid))
            continue

        libera, g = (a, gb) if ga is None else (b, ga)
        altra = b if libera == a else a
        if via_chiamata:
            if libera == dentro_x:

                if not _guardia([libera], g.membri):
                    grezze.append((altra, libera, "contiene", in_comune, lid))
                    grezze.append((libera, altra, "dentro", in_comune, lid))
                    continue
                entra = _con_la_chiamata(libera, g.membri)
            else:

                if not _guardia(g.membri, [libera]):
                    grezze.append((libera, altra, "contiene", in_comune, lid))
                    grezze.append((altra, libera, "dentro", in_comune, lid))
                    continue
                entra = _compatibile(libera, g)
            if entra and not any(coppia(libera, x) in separate for x in g.membri):
                g.membri[libera] = (motivo, lid)
                gruppo_di[libera] = g
                g.principale = principale(sorted(g.membri))
                continue


        verso_principale = altra == g.principale or altra in famiglia
        registrazione_intera = metodo in METODI_UNIONE_REGISTRAZIONE and (
            all(_tocca(libera, x) for x in _da_toccare(g))
            or (metodo in METODI_TESTO_SENZA_TEMPO and _testo(libera))
        )
        if (
            d.tipo == "unite"
            or (verso_principale and _compatibile(libera, g))
            or registrazione_intera
        ):
            if any(coppia(libera, x) in separate for x in g.membri):
                continue
            g.membri[libera] = (motivo, lid)
            gruppo_di[libera] = g
            g.principale = principale(sorted(g.membri))
        else:
            grezze.append((libera, altra, motivo, in_comune, lid))






    if copertura is not None and contenitori:
        forza = {k: d.parole_rare for k, d in valide}

        def _reg(x: str) -> tuple[tuple[str, int | str], list[str]]:
            gx = gruppo_di.get(x)
            return (("g", id(gx)), sorted(gx.membri)) if gx is not None else (("c", x), [x])

        proposte = []
        for u in sorted(x for x in tutte if _unita(x) in contenitori):
            ku, mu = _reg(u)
            mete: dict[tuple[str, int | str], list[str]] = {}
            for (a, b), d in valide:
                if d.tipo != "trovato" or u not in (a, b):
                    continue
                s = b if a == u else a
                ks, ms = _reg(s)
                if ks != ku and _unita(s) not in contenitori:
                    mete.setdefault(ks, ms)
            for ks, ms in mete.items():
                q = copertura(u, ms)
                if q >= COPERTA_DA_UNA:
                    proposte.append((q, u, ku, mu, ks, ms))
        prese: set[tuple[str, int | str]] = set()
        for _q, u, ku, mu, ks, ms in sorted(proposte, key=lambda p: (-p[0], p[1])):
            if ku in prese or ks in prese or any(coppia(x, y) in separate for x in mu for y in ms):
                continue
            prese |= {ku, ks}
            legato = max(
                (x for x in ms if coppia(u, x) in forza),
                key=lambda x: (forza[coppia(u, x)], x),
                default="",
            )
            m = ("trovato", lid_di.get(coppia(u, legato), "")) if legato else ("trovato", "")
            g = gruppo_di.get(ms[0])
            if g is None:
                g = Gruppo(principale="", membri={ms[0]: m})
                gruppo_di[ms[0]] = g
            gu = gruppo_di.get(u)
            for x in mu:
                g.membri[x] = gu.membri[x] if gu is not None else m
                gruppo_di[x] = g
            g.principale = principale(sorted(g.membri))




    if gruppi_provati:
        no = smentiti(elenco)
        bocc = {coppia(*k) for k in (bocciate or ())} | {
            coppia(r["a"], r["b"])
            for r in elenco
            if r.get("tipo") == "trovato" and r.get("id") in no and r.get("a") and r.get("b")
        }
        provate = {k for k, d in valide if d.tipo == "trovato"}



        bocc -= provate

        def _reg_di(x: str) -> Gruppo:
            g = gruppo_di.get(x)
            if g is None:
                g = Gruppo(principale=x, membri={x: ("", "")}, legame="sola")
            return g

        cambiato = True
        while cambiato:
            cambiato = False
            for (a, b), d in valide:
                if d.tipo != "trovato":
                    continue
                ga, gb = _reg_di(a), _reg_di(b)
                if ga is gb or ga.principale == gb.principale:
                    continue
                if coppia(ga.principale, gb.principale) not in provate:
                    continue
                if any(_unita(x) in contenitori for x in [*ga.membri, *gb.membri]):
                    continue
                if _divisi(ga, gb) or any(
                    coppia(x, y) in bocc for x in ga.membri for y in gb.membri
                ):
                    continue
                if not all(
                    _tocca(x, y)
                    for x in ga.membri
                    if _nel_tempo(x)
                    for y in gb.membri
                    if _nel_tempo(y)
                ):
                    continue
                lid_p = lid_di.get(coppia(ga.principale, gb.principale), "")
                for x, m in gb.membri.items():
                    ga.membri[x] = m if m != ("", "") else ("trovato", lid_p)
                if ga.membri.get(ga.principale) == ("", ""):
                    ga.membri[ga.principale] = ("trovato", lid_p)
                ga.principale = principale(sorted(ga.membri))
                for x in ga.membri:
                    gruppo_di[x] = ga
                cambiato = True


    fuori: list[Gruppo] = []
    visti: set[int] = set()
    for c in sorted(tutte):
        g = gruppo_di.get(c)
        if g is None:
            fuori.append(Gruppo(principale=c, membri={c: ("", "")}, legame="sola"))
            continue
        if id(g) in visti:
            continue
        visti.add(id(g))
        motivi = {m for m, _ in g.membri.values()}
        if g.legame == "a_mano" or "a_mano" in motivi:
            g.legame = "a_mano"
        elif "trovato" in motivi:
            g.legame = "trovato"
        else:
            g.legame = "pezzi"
        for nome, scelte_tipo in (
            ("scelta", scelte_voci),
            ("testo_scelto", scelte_testo),
            ("audio_scelto", scelte_audio),
        ):
            scelte = [x for x in g.membri if x in scelte_tipo]
            if scelte:
                setattr(
                    g,
                    nome,
                    max(scelte, key=lambda x, s=scelte_tipo: posizione.get(s[x].get("id"), -1)),
                )
        fuori.append(g)


    def _principale_di(x: str) -> str:
        g = gruppo_di.get(x)
        return g.principale if g is not None else x

    anche: list[Anche] = []
    viste: set[tuple[str, str]] = set()
    for cattura, verso, motivo, in_comune, lid in grezze:
        pv = _principale_di(verso)
        if pv == _principale_di(cattura) or (cattura, pv) in viste:
            continue
        viste.add((cattura, pv))
        anche.append(Anche(cattura, pv, motivo, in_comune, lid))
    return fuori, anche





def unisci(a: str, b: str, *, via: str = "app", path: Path | None = None) -> dict:
    ""
    return scrivi(nuova_riga("unite", a=a, b=b, da="owner", via=via), path)


def stacca(
    cattura: str, altre: Iterable[str], *, via: str = "app", path: Path | None = None
) -> dict:
    ""
    altre = [x for x in altre if x and x != cattura]
    if not altre:
        raise RigaNonValida("niente_da_staccare")
    quando = _adesso()
    righe = [
        nuova_riga("separate", a=cattura, b=x, da="owner", via=via, quando=quando) for x in altre
    ]
    p = path or percorso_legami()
    accoda(righe, p)
    lette, _ = leggi(p)
    ids = {r.get("id") for r in lette}
    return {
        "ok": True,
        "registrata": all(r["id"] in ids for r in righe),
        "id": [r["id"] for r in righe],
        "righe": righe,
    }


def scegli_principale(
    conversazione: str, cattura: str, *, via: str = "app", path: Path | None = None
) -> dict:
    return scrivi(
        nuova_riga("principale", conversazione=conversazione, cattura=cattura, da="owner", via=via),
        path,
    )


def scegli_testo(
    conversazione: str, cattura: str, *, via: str = "app", path: Path | None = None
) -> dict:
    ""
    return scrivi(
        nuova_riga("testo", conversazione=conversazione, cattura=cattura, da="owner", via=via),
        path,
    )


def scegli_audio(
    conversazione: str, cattura: str, *, via: str = "app", path: Path | None = None
) -> dict:
    ""
    return scrivi(
        nuova_riga("audio", conversazione=conversazione, cattura=cattura, da="owner", via=via),
        path,
    )


def annulla(rif: str, *, via: str = "app", path: Path | None = None) -> dict:
    ""
    p = path or percorso_legami()
    righe, _ = leggi(p)
    bersaglio = next((r for r in righe if r.get("id") == rif), None)
    if bersaglio is None:
        raise RigaNonValida("riga_non_trovata")
    if bersaglio.get("da") != "owner" or bersaglio.get("tipo") == "ritira":
        raise RigaNonValida("si_annulla_solo_una_scelta_di_owner")
    if rif in ritirate(righe):
        raise RigaNonValida("gia_annullata")
    return scrivi(nuova_riga("ritira", rif=rif, da="owner", via=via), p)
