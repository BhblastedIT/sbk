#!/usr/bin/env python3
""







































from __future__ import annotations

import contextlib
import glob
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
from datetime import UTC, datetime

QUI = os.path.dirname(os.path.abspath(__file__))
if QUI not in sys.path:
    sys.path.insert(0, QUI)





from sb_lingua import F  # noqa: E402
from sb_lingua import lingua as lingua_app


FORMATO = 1
FILE_CACHE = f"indice-ricerca-v{FORMATO}.json"
FILE_FIRMA = f"indice-ricerca-v{FORMATO}.firma.json"



FRAMMENTO = 400

PAROLA_MIN = 3


CAMPI_FUORI = frozenset(
    {
        "nome",
        "padre",
        "riservato",
        "fuori_campione",
        "chiusura",
        "in_pausa",
        "chiusura_rifiutata",
        "area",
        "tipo",
        "fase",
        "modo",
        "sequenza",
        "peso_nel_programma",
        "priorita",
        "misura",
        "chiusura_letta",
        "aperte",
        "altri_link",
        "alias",
        "parole_chiave",
        "codice",
        "codici_passati",
    }
)

CHIAVI_FUORI = frozenset(
    {
        "data",
        "iso",
        "fonte",
        "fonti",
        "letto_il",
        "provenienza",
        "precisione",
        "fuso",
        "prova",
        "peso",
        "quota",
        "stato",
        "url",
        "link",
        "percorso",
        "id",
        "da",
        "quando",
    }
)
_LINK = re.compile(r"https?://\S+|(?:~|/Users|/private|/tmp|/Volumes)/\S*")
_DATA_IN_TESTA = re.compile(r"^\d{4}-\d{2}-\d{2}[-_ ]*")
_PAROLA = re.compile(r"[^\W_]+", re.UNICODE)



NOMI_VOCI_IN_PIU = {
    "it": {"decisioni": "decisioni", "output": "output", "scadenze": "scadenze"},
    "en": {"decisioni": "decisions", "output": "output", "scadenze": "deadlines"},
}

_ARTICOLO = re.compile(r"^(?:(?:il|lo|la|i|gli|le|the)\s+|l['’])", re.IGNORECASE)


FORZA = {"forte": 1.0, "debole": 0.6}





def _motore():

    import sb_progetti as SP  # noqa: PLC0415

    return SP


def _confronto():
    ""
    try:
        import sb_progetti_ricerca as R  # noqa: PLC0415

        return R

    except Exception:  # noqa: BLE001
        return None


_ESTENSIONI: list | None = None


def _estensioni() -> list:
    ""

    global _ESTENSIONI
    if _ESTENSIONI is not None:
        return _ESTENSIONI
    out = []
    propri = {os.path.abspath(__file__), os.path.join(QUI, "sb_progetti_ricerca.py")}
    for percorso in sorted(glob.glob(os.path.join(QUI, "sb_progetti_ricerca_*.py"))):
        if os.path.abspath(percorso) in propri:
            continue
        nome = os.path.splitext(os.path.basename(percorso))[0]
        try:
            spec = importlib.util.spec_from_file_location(nome, percorso)
            m = importlib.util.module_from_spec(spec)
            with contextlib.redirect_stdout(sys.stderr):
                spec.loader.exec_module(m)
            out.append(m)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            sys.stderr.write(
                F(
                    f"ricerca: modulo {nome} non caricato ({type(e).__name__})\n",
                    f"search: module {nome} not loaded ({type(e).__name__})\n",
                )
            )
    _ESTENSIONI = out
    return out


def _da_estensioni(funzione: str, *args, unisci=None):
    ""
    risultati = []
    for m in _estensioni():
        f = getattr(m, funzione, None)
        if f is None:
            continue
        try:
            risultati.append(f(*args))

        except Exception as e:  # noqa: BLE001
            sys.stderr.write(
                F(
                    f"ricerca: {funzione} non riuscita ({type(e).__name__})\n",
                    f"search: {funzione} failed ({type(e).__name__})\n",
                )
            )
    return unisci(risultati) if unisci else risultati





def _cartella_cache(SP=None) -> str:
    SP = SP or _motore()
    return os.path.join(SP.cartella_dati(), "cache")


def _file_task() -> str:
    ""

    A = sys.modules.get("sb_attivita")
    if A is not None and getattr(A, "CARTELLA", None):
        return os.path.join(str(A.CARTELLA), "eventi.jsonl")
    base = os.environ.get("SB_ATTIVITA_DIR") or os.path.join(
        os.path.expanduser("~"), ".sbk-data", "attivita"
    )
    return os.path.join(base, "eventi.jsonl")





def _stat(percorso: str) -> str:
    try:
        s = os.stat(percorso)
    except OSError:
        return f"{percorso} -"
    return f"{percorso} {s.st_size}:{s.st_mtime_ns}"


def _entita_dell_ultima(SP) -> list[str]:
    ""
    try:
        with open(os.path.join(_cartella_cache(SP), FILE_FIRMA), encoding="utf-8") as f:
            d = json.load(f)
        xs = d.get("entita") if isinstance(d, dict) else None
        return [str(x) for x in xs] if isinstance(xs, list) else []
    except (OSError, ValueError):
        return []


def firma(entita: list[str] | None = None) -> str:
    ""


    SP = _motore()
    if entita is None:
        entita = _entita_dell_ultima(SP)
    parti = [
        f"formato {FORMATO}",
        _stat(SP._file()),
        _stat(SP._registro_pagine()),
        _stat(_file_task()),
    ]
    for f in sorted(glob.glob(os.path.join(QUI, "sb_progetti*.py"))):

        if os.path.basename(f) in ("sb_progetti_comandi.py", "sb_progetti_parole.py"):
            continue
        parti.append(_stat(f))

    parti.append(_stat(os.path.join(QUI, "sb_progetti_parole.py")))
    for k in sorted(os.environ):
        if k.startswith(("SB_PROGETTI_DIR", "SB_PAGINE", "SB_ATTIVITA", "SB_KB", "SB_DATI_PROPRI")):
            parti.append(f"{k}={os.environ[k]}")
    for xs in _da_estensioni("firma_parti", list(entita)):
        if isinstance(xs, list):
            parti.extend(str(x) for x in xs)

    return hashlib.sha1("\n".join(parti).encode("utf-8")).hexdigest()[:20]  # noqa: S324





def _testi(v, prof: int = 0) -> list[str]:
    ""
    if prof > 6:
        return []
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        return [t for x in v for t in _testi(x, prof + 1)]
    if isinstance(v, dict):
        out = []
        for k, x in v.items():
            if k in CHIAVI_FUORI:
                continue
            out += _testi(x, prof + 1)
        return out
    return []


def _pulito(s: str) -> str:
    return " ".join(_LINK.sub(" ", s or "").split())


def _chiave_parola(w: str) -> str:
    R = _confronto()
    return R.piega(w) if R else w.casefold()


def _ridotto(testo: str) -> list[str]:
    ""

    testo = _pulito(testo)
    if len(testo) <= FRAMMENTO:
        return [testo] if testo else []
    taglio = testo.rfind(" ", 0, FRAMMENTO)
    testa = testo[: taglio if taglio > FRAMMENTO // 2 else FRAMMENTO]
    viste = {_chiave_parola(w) for w in _PAROLA.findall(testa)}
    resto = []
    for w in _PAROLA.findall(testo[len(testa) :]):
        k = _chiave_parola(w)
        if len(k) < PAROLA_MIN or k in viste:
            continue
        viste.add(k)
        resto.append(w)
    return [testa] + ([" ".join(resto)] if resto else [])


def _cartella_leggibile(chiave: str) -> str | None:
    ""
    tipo, _, val = chiave.partition(":")
    if tipo not in ("cartella", "coppia") or not val:
        return None
    pezzi = [p for p in val.rstrip("/").split("/") if p]
    if not pezzi:
        return None
    ultimi = [_DATA_IN_TESTA.sub("", p) for p in pezzi[-2:]]
    testo = " ".join(p.replace("-", " ").replace("_", " ") for p in ultimi if p)
    return " ".join(testo.split()) or None





def nomi_di_prima(ev: list[dict]) -> dict[str, list[str]]:
    ""

    out: dict[str, list[str]] = {}
    for e in ev:
        pid, c = e.get("id"), e.get("campi") or {}
        if not pid:
            continue
        nomi = []
        if e.get("tipo") == "nasce" and c.get("nome"):
            nomi.append(str(c["nome"]))
        elif (
            e.get("tipo") == "dice" and isinstance(c.get("nome"), dict) and c["nome"].get("valore")
        ):
            nomi.append(str(c["nome"]["valore"]))
        for n in nomi:
            lista = out.setdefault(pid, [])
            if n not in lista:
                lista.append(n)
    return out


def _pagine() -> dict[str, dict]:
    ""
    SP = _motore()
    out: dict[str, dict] = {}
    try:
        with open(SP._registro_pagine(), encoding="utf-8") as f:
            righe = f.read().splitlines()
    except OSError:
        return out
    for r in righe:
        try:
            d = json.loads(r)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        pid = d.get("id") or SP._norm_url(d.get("url", ""))
        if pid:
            out[pid] = {
                "titolo": str(d.get("titolo") or ""),
                "descrizione": str(d.get("descrizione") or ""),
            }
    return out


def _task() -> tuple[dict[str, list[str]], dict[str, str]]:
    ""

    SP = _motore()
    per_progetto: dict[str, list[str]] = {}
    per_id: dict[str, str] = {}
    try:
        import sb_attivita as A  # noqa: PLC0415

        task = A._carica(A._eventi())

    except Exception:  # noqa: BLE001
        return per_progetto, per_id
    cache_aree: dict = {}
    for tid, t in task.items():
        if not isinstance(t, dict) or t.get("eliminata") or not t.get("titolo"):
            continue
        if SP._personale(A, t.get("area"), cache_aree):
            continue
        titolo = str(t["titolo"])
        per_id[tid] = titolo
        if t.get("progetto"):
            per_progetto.setdefault(str(t["progetto"]), []).append(titolo)
    return per_progetto, per_id


def _collegati(p: dict, ev_per_id: dict[str, list[dict]]) -> list[dict]:
    ""

    grezzi = p.get("collegati")
    if grezzi is None:
        vivi: dict[str, dict] = {}
        for e in ev_per_id.get(p["id"], []):
            c = e.get("campi") or {}
            verso = c.get("verso")
            if not isinstance(verso, str):
                continue
            if e.get("tipo") == "collega":
                vivi[verso] = c
            elif e.get("tipo") == "scollega":
                vivi.pop(verso, None)
        grezzi = list(vivi.values())
    if isinstance(grezzi, dict):
        grezzi = [
            dict(v, verso=v.get("verso", k)) if isinstance(v, dict) else {"verso": k}
            for k, v in grezzi.items()
        ]
    out = []
    for c in grezzi if isinstance(grezzi, list) else []:
        if not isinstance(c, dict) or not isinstance(c.get("verso"), str):
            continue
        forza = c.get("forza")
        if isinstance(forza, str):
            forza = FORZA.get(forza, FORZA["debole"])
        elif not isinstance(forza, int | float):
            forza = FORZA["debole"]
        ancora = c.get("ancora") if isinstance(c.get("ancora"), dict) else {}
        out.append({"verso": c["verso"], "forza": float(forza), "ancora": ancora})
    return out


def nomi_voci(chiavi) -> dict[str, dict[str, str]]:
    ""



    fonti: dict[str, dict] = {}
    try:

        import sb_progetti_parole as W  # noqa: PLC0415

        fonti = {"it": dict(W._IT.get("campi") or {}), "en": dict(W._EN.get("campi") or {})}

    except Exception:  # noqa: BLE001
        fonti = {}
    out: dict[str, dict[str, str]] = {}
    for lingua in ("it", "en"):
        tab: dict[str, str] = {}
        for k in sorted({str(x) for x in chiavi if x}):
            piano = k.replace("_", " ")
            nome = (fonti.get(lingua) or {}).get(k) or NOMI_VOCI_IN_PIU[lingua].get(k) or piano
            tab[k] = _ARTICOLO.sub("", str(nome)).strip() or piano
        out[lingua] = tab
    return out


def leggibili(risultati: list[dict], nomi: dict, lingua: str | None = None) -> list[dict]:
    ""
    lingua = lingua or lingua_app()
    tab = (nomi or {}).get(lingua) or (nomi or {}).get("it") or {}
    for r in risultati:
        pr = r.get("perche") or {}
        if pr.get("campo") == "campo" and pr.get("dove"):
            pr["dove"] = tab.get(pr["dove"]) or str(pr["dove"]).replace("_", " ")
    return risultati


def _lista_di(v) -> list[str]:
    ""
    if isinstance(v, dict) and "valore" in v:
        v = v.get("valore")
    return [t for t in _testi(v) if isinstance(t, str) and t.strip()]


def _unisci_sinonimi(risultati: list) -> dict:
    forti: list = []
    vicini: dict = {}
    for r in risultati:
        if not isinstance(r, dict):
            continue
        for g in r.get("forti") or []:
            if isinstance(g, list) and len(g) > 1:
                forti.append([str(x) for x in g])
        for k, xs in (r.get("vicini") or {}).items():
            if isinstance(xs, list):
                vicini.setdefault(str(k), []).extend(str(x) for x in xs)
    return {"forti": forti, "vicini": vicini}


def _unisci_entita(risultati: list) -> dict:
    out: dict = {}
    for r in risultati:
        if isinstance(r, dict):
            out.update({k: v for k, v in r.items() if isinstance(v, dict)})
    return out





def costruisci(ev: list[dict] | None = None, P: dict | None = None) -> dict:
    ""
    SP = _motore()
    inizio = time.time()
    if ev is None:
        ev = SP.eventi()
    if P is None:
        P = SP.proiezione(ev)
    riservati = {pid for pid in P if SP._riservato_su(P, pid)}
    prima = nomi_di_prima(ev)
    ev_per_id: dict[str, list[dict]] = {}
    for e in ev:
        if e.get("tipo") in ("collega", "scollega") and e.get("id"):
            ev_per_id.setdefault(e["id"], []).append(e)
    pagine = _pagine()
    task_per_progetto, task_per_id = _task()
    collegati = {pid: _collegati(p, ev_per_id) for pid, p in P.items() if pid not in riservati}
    ids_entita = sorted(
        {
            c["verso"].partition(":")[2]
            for cs in collegati.values()
            for c in cs
            if c["verso"].startswith("entita:") and c["verso"].partition(":")[2]
        }
    )
    entita = (
        _da_estensioni("nomi_entita", list(ids_entita), unisci=_unisci_entita) if ids_entita else {}
    )
    progetti: list[dict] = []
    legami: list[dict] = []
    per_campo: dict[str, int] = {}
    chiavi_voci: set[str] = set()
    for pid, p in P.items():
        if pid in riservati:
            continue
        voci: list[dict] = []

        def metti(f: str, t, e=None, voci=voci) -> None:
            t = " ".join(str(t or "").split())
            if not t:
                return
            v = {"f": f, "t": t}
            if e and e != t:
                v["e"] = str(e)[:120]
            voci.append(v)
            per_campo[f] = per_campo.get(f, 0) + 1

        nome = str(p.get("nome") or "")
        metti("nome", nome)
        for n in prima.get(pid, []):
            if n != nome:
                metti("nome_passato", n)
        codice = p.get("codice")
        if codice:
            metti("codice", codice)
        for c in p.get("codici_passati") or []:
            if c and c != codice:
                metti("codice", c)


        if p.get("vecchio_id") not in (None, ""):
            metti("numero_prima", str(p["vecchio_id"]))
        for strato in ("S", "L"):
            for k in ("alias", "parole_chiave"):
                for a in _lista_di((p.get(strato) or {}).get(k)):
                    metti("alias", a)
        for strato in ("S", "L"):
            for k, v in (p.get(strato) or {}).items():
                if k in CAMPI_FUORI:
                    continue
                testo = " . ".join(_lista_di(v))
                for pezzo in _ridotto(testo):
                    metti("campo", pezzo, k)
                    chiavi_voci.add(k)
        negate = p.get("negate") or set()
        for k in p.get("chiavi") or []:
            if k in negate:
                continue
            tipo, _, val = k.partition(":")
            if tipo == "pagina" and val in pagine:
                pg = pagine[val]
                testo = " . ".join(x for x in (pg["titolo"], _pulito(pg["descrizione"])) if x)
                metti("pagina", testo, pg["titolo"] or val)
            elif tipo in ("cartella", "coppia"):
                leggibile = _cartella_leggibile(k)
                if leggibile:
                    metti("cartella", leggibile)
            elif tipo == "task" and val in task_per_id:
                metti("task", task_per_id[val])
        for titolo in task_per_progetto.get(pid, []):
            metti("task", titolo)
        for c in collegati.get(pid, []):
            tipo, _, val = c["verso"].partition(":")
            if tipo == "entita" and val:
                scheda = entita.get(val) or {}
                nome_e = scheda.get("nome") or c["ancora"].get("nome")
                if not nome_e:
                    continue
                alias_e = [a for a in (scheda.get("alias") or []) if isinstance(a, str)]
                metti("entita", " . ".join([str(nome_e), *alias_e]), nome_e)
            elif tipo == "progetto" and val in P and val not in riservati and val != pid:
                legami.append({"da": pid, "a": val, "forza": c["forza"]})

        viste: set = set()
        uniche = []
        for v in voci:
            k = (v["f"], v["t"])
            if k not in viste:
                viste.add(k)
                uniche.append(v)
        riga = {
            "id": pid,
            "nome": nome,
            "a_vista": bool(SP._visibile(p)),
            "stato": SP.stato_s(p),
            "voci": uniche,
        }
        if codice:
            riga["codice"] = codice
        if p.get("padre") and p["padre"] not in riservati:
            riga["padre"] = p["padre"]
        progetti.append(riga)
    sinonimi = _da_estensioni("sinonimi_in_piu", unisci=_unisci_sinonimi)
    R = _confronto()
    out = {
        "versione": FORMATO,
        "firma": firma(ids_entita),
        "fatto_il": datetime.now(UTC).isoformat(timespec="seconds"),
        "progetti": progetti,
        "legami": legami,
        "nomi_voci": nomi_voci(chiavi_voci),
        "sinonimi_forti": sinonimi["forti"],
        "sinonimi_vicini": sinonimi["vicini"],
        "entita_lette": ids_entita,
        "conti": {
            "progetti": len(progetti),
            "riservati_tolti": len(riservati),
            "voci": sum(len(p["voci"]) for p in progetti),
            "per_campo": dict(sorted(per_campo.items())),
            "entita_legate": len(ids_entita),
            "entita_trovate": len(entita),
            "legami_fra_progetti": len(legami),
            "secondi": round(time.time() - inizio, 3),
        },
    }
    if R is not None and hasattr(R, "tabelle"):
        with contextlib.suppress(Exception):
            out["tabelle"] = R.tabelle()
    return out





def _scrivi_atomico(percorso: str, testo: str) -> None:
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    tmp = f"{percorso}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(testo)
        os.replace(tmp, percorso)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise



ULTIMO = {"rifatto": False, "secondi": 0.0}


def indice(rifai: bool = False, ev: list[dict] | None = None, P: dict | None = None) -> dict:
    ""

    SP = _motore()
    inizio = time.time()
    f = os.path.join(_cartella_cache(SP), FILE_CACHE)
    attuale = firma()
    if not rifai:
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, dict) and d.get("firma") == attuale and d.get("versione") == FORMATO:
                ULTIMO.update(rifatto=False, secondi=round(time.time() - inizio, 3))
                return d
        except (OSError, ValueError):
            pass
    d = costruisci(ev, P)
    try:
        _scrivi_atomico(f, json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        _scrivi_atomico(
            os.path.join(_cartella_cache(SP), FILE_FIRMA),
            json.dumps(
                {"firma": d["firma"], "entita": d.get("entita_lette", [])}, ensure_ascii=False
            ),
        )
    except OSError as e:
        sys.stderr.write(
            F(
                f"ricerca: indice non scritto nella cache ({type(e).__name__})\n",
                f"search: index not written to the cache ({type(e).__name__})\n",
            )
        )
    ULTIMO.update(rifatto=True, secondi=round(time.time() - inizio, 3))
    return d


def indice_firma() -> str | None:
    ""
    try:
        return firma()

    except Exception:  # noqa: BLE001
        return None


_INDICE_PRONTO: dict = {}


def cerca(testo: str, quanti: int | None = 20, rifai: bool = False) -> dict:
    ""

    R = _confronto()
    d = indice(rifai=rifai)
    if R is None:
        return {
            "testo": testo,
            "firma": d.get("firma"),
            "risultati": [],
            "errore": "confronto_mancante",
        }
    ind = _INDICE_PRONTO.get(d.get("firma"))
    if ind is None:
        ind = R.Indice(d)
        _INDICE_PRONTO.clear()
        _INDICE_PRONTO[d.get("firma")] = ind

    risultati = leggibili(ind.cerca(testo, quanti), d.get("nomi_voci") or {})
    return {
        "testo": testo,
        "firma": d.get("firma"),
        "quanti": len(risultati),
        "risultati": risultati,
    }


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("firma", "indice", "cerca"):




        print(
            F(
                (__doc__ or "").partition("Uso da riga di comando")[2]
                or "Uso da riga di comando (le prove e le sessioni; l'app passa dal motore):\n"
                "    uv run --no-sync python tools/secondbrain/sb_progetti_ricerca_indice.py firma\n"
                "    uv run --no-sync python tools/secondbrain/sb_progetti_ricerca_indice.py indice [--rifai] [--conti]\n"
                '    uv run --no-sync python tools/secondbrain/sb_progetti_ricerca_indice.py cerca "<parole>" [--quanti N]\n',
                "Command-line use (tests and sessions; the app goes through the engine):\n"
                "    uv run --no-sync python tools/secondbrain/sb_progetti_ricerca_indice.py firma\n"
                "    uv run --no-sync python tools/secondbrain/sb_progetti_ricerca_indice.py indice [--rifai] [--conti]\n"
                '    uv run --no-sync python tools/secondbrain/sb_progetti_ricerca_indice.py cerca "<words>" [--quanti N]\n',
            )
        )
        return 2
    verbo, resto = argv[0], argv[1:]
    if verbo == "firma":
        print(json.dumps({"firma": indice_firma()}))
        return 0
    if verbo == "indice":
        d = indice(rifai="--rifai" in resto)
        if "--conti" in resto:
            testo = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
            print(
                json.dumps(
                    {
                        "firma": d["firma"],
                        "rifatto": ULTIMO["rifatto"],
                        "secondi": ULTIMO["secondi"],
                        "byte": len(testo.encode("utf-8")),
                        **d["conti"],
                    },
                    ensure_ascii=False,
                )
            )
        else:
            print(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        return 0
    quanti = 20
    if "--quanti" in resto:
        i = resto.index("--quanti")
        quanti = int(resto[i + 1])
        resto = resto[:i] + resto[i + 2 :]
    print(json.dumps(cerca(" ".join(resto), quanti), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
