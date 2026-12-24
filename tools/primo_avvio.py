#!/usr/bin/env python3
""




























from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dati_propri  # noqa: E402
import primo_avvio_domande as R  # noqa: E402


_MOTORE = str(Path(__file__).resolve().parent / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
import sb_personal  # noqa: E402
from sb_lingua import Coppie, L, t  # noqa: E402


_RE_CASELLA = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s.]+$")

_RE_DOMINIO = re.compile(
    r"^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)

_RE_SEGNAPOSTO = re.compile(r"\{([a-z_]+)(\*)?(?:\|([a-z]+))?\}")
_FILTRI = ("min", "primo")


class Fermo(Exception):
    ""





def _testo_buono(v: object) -> bool:
    return isinstance(v, str) and bool(v.strip()) and not any(c in v for c in "\n\r\t\x00")


def _vuota(v: object) -> bool:
    return (
        v is None
        or (isinstance(v, str) and not v.strip())

        or (isinstance(v, (list, dict)) and not v)  # noqa: UP038
    )


def normalizza(id_: str, forma: str, v: object) -> tuple[object, str]:
    ""

    sbagliata = L(
        f"la risposta a «{id_}» non ha la forma «{forma}»",
        f"the answer to “{id_}” is not in the form “{forma}”",
    )
    if forma in ("testo", "voce-di-caselle"):
        return (v.strip(), "") if _testo_buono(v) else (None, sbagliata)
    if forma in ("elenco", "elenco-caselle", "elenco-domini"):
        if not isinstance(v, list) or not all(_testo_buono(x) for x in v):
            return None, sbagliata
        pezzi = [x.strip() for x in v]
        if forma == "elenco-caselle":
            pezzi = [x.lower() for x in pezzi]
            if not all(_RE_CASELLA.match(x) for x in pezzi):
                return None, sbagliata
        if forma == "elenco-domini":
            pezzi = [x.lower().lstrip("@") for x in pezzi]
            if not all(_RE_DOMINIO.match(x) for x in pezzi):
                return None, sbagliata
        return list(dict.fromkeys(pezzi)), ""
    if forma == "caselle":
        if not isinstance(v, dict) or not all(
            _testo_buono(k) and _testo_buono(x) for k, x in v.items()
        ):
            return None, sbagliata
        pulite = {k.strip(): x.strip() for k, x in v.items()}
        if not all(_RE_CASELLA.match(x) for x in pulite.values()):
            return None, sbagliata
        return pulite, ""
    return None, sbagliata


def _filtra(valore: object, filtro: str | None) -> object:
    if filtro is None:
        return valore
    if filtro == "min":
        return valore.lower() if isinstance(valore, str) else valore
    if filtro == "primo":
        if isinstance(valore, dict):
            return next(iter(valore), "")
        return valore.split()[0] if isinstance(valore, str) and valore.split() else ""
    raise ValueError(filtro)


def _pezzi(modello: str, risposte: dict) -> list | None:
    ""

    trovati = list(_RE_SEGNAPOSTO.finditer(modello))
    if not trovati:
        return [modello]
    if len(trovati) == 1 and trovati[0].group(0) == modello:
        nome, stella, filtro = trovati[0].groups()
        v = risposte.get(nome)
        if _vuota(v):
            return None
        if stella:
            voci = (
                list(v.values()) if isinstance(v, dict) else list(v) if isinstance(v, list) else [v]
            )
            return [_filtra(x, filtro) for x in voci]
        return [_filtra(v, filtro)]

    fuori = modello
    for m in reversed(trovati):
        nome, stella, filtro = m.groups()
        v = risposte.get(nome)
        if stella or _vuota(v):
            return None
        v = _filtra(v, filtro)
        if not isinstance(v, str) or not v:
            return None
        fuori = fuori[: m.start()] + v + fuori[m.end() :]
    return [fuori]


def rendi(voce: R.Voce, risposte: dict) -> object:
    ""
    m = voce.modello
    if isinstance(m, str):
        pezzi = _pezzi(m, risposte)
        if not pezzi:
            return None
        v = pezzi[0]
        return None if _vuota(v) else v
    usciti: list = []
    for pezzo in m:
        for x in _pezzi(pezzo, risposte) or []:
            if isinstance(x, str) and x and x not in usciti:
                usciti.append(x)
    if not usciti:
        return None
    if voce.unisci:
        forma, separatore = voce.unisci
        return separatore.join(forma.format(x) for x in usciti)
    return usciti


def completa(
    risposte: dict, gia_date: frozenset[str] | set[str] = frozenset()
) -> tuple[dict, list[str]]:
    ""






    errori: list[str] = []
    ignote = sorted(set(risposte) - {d.id for d in R.DOMANDE})
    if ignote:
        errori.append(
            L("domande che il registro non ha: ", "questions the registry does not have: ")
            + ", ".join(ignote)
        )
    pulite: dict = {}
    sbagliate: set[str] = set()
    for d in R.DOMANDE:
        if d.id in risposte:
            grezza = risposte[d.id]
            if _vuota(grezza):
                continue
            v, errore = normalizza(d.id, d.forma, grezza)
            if errore:
                errori.append(errore)
                sbagliate.add(d.id)
                continue
            pulite[d.id] = v
        elif d.predefinito:
            v = (_pezzi(d.predefinito, pulite) or [None])[0]
            if not _vuota(v):
                pulite[d.id] = v
    for d in R.DOMANDE:
        if d.obbligatoria and d.id not in pulite and d.id not in sbagliate and d.id not in gia_date:
            errori.append(L(f"manca la risposta a «{d.id}»", f"the answer to “{d.id}” is missing"))
    caselle = pulite.get("caselle") or {}
    if (
        "principale" in pulite
        and "caselle" not in pulite
        and "caselle" not in sbagliate
        and "caselle" in gia_date
    ):
        errori.append(
            L(
                "per cambiare «principale» riscrivi anche le caselle",
                "to change “principale” write the addresses again too",
            )
        )
    elif "principale" in pulite and pulite["principale"] not in caselle:
        errori.append(
            L(
                "la risposta a «principale» non e' il nome breve di una delle caselle",
                "the answer to “principale” is not the label of one of the addresses",
            )
        )
    if caselle:
        pulite["casella_principale"] = caselle.get(
            pulite.get("principale", ""), next(iter(caselle.values()))
        )
    return pulite, errori


def valori_per_file(risposte: dict) -> dict[str, dict]:
    ""
    per_file: dict[str, dict] = {}
    for voce in R.voci():
        if voce.nel_codice:
            continue
        v = rendi(voce, risposte)
        if v is None:
            continue
        per_file.setdefault(voce.modulo, {})[R.chiave_vera(voce.chiave)] = v
    return per_file





def _spazi(testo: str, i: int) -> int:
    while i < len(testo) and testo[i] in " \t\r\n":
        i += 1
    return i


def membri(testo: str) -> tuple[int, list[tuple[str, int, int]], int]:
    ""

    dec = json.JSONDecoder()
    i = _spazi(testo, 0)
    if i >= len(testo) or testo[i] != "{":
        raise Fermo(L("non e' un oggetto JSON", "it is not a JSON object"))
    apre = i
    i = _spazi(testo, i + 1)
    out: list[tuple[str, int, int]] = []
    if i < len(testo) and testo[i] == "}":
        chiude = i
    else:
        while True:
            chiave, j = dec.raw_decode(testo, i)
            if not isinstance(chiave, str):
                raise Fermo(L("una chiave non e' una stringa", "a key is not a string"))
            j = _spazi(testo, j)
            if j >= len(testo) or testo[j] != ":":
                raise Fermo(L("manca un due punti", "a colon is missing"))
            j = _spazi(testo, j + 1)
            _valore, fine = dec.raw_decode(testo, j)
            out.append((chiave, j, fine))
            k = _spazi(testo, fine)
            if k < len(testo) and testo[k] == ",":
                i = _spazi(testo, k + 1)
                continue
            if k < len(testo) and testo[k] == "}":
                chiude = k
                break
            raise Fermo(L("l'oggetto non si chiude", "the object is not closed"))
    if testo[chiude + 1 :].strip():
        raise Fermo(L("c'e' altro dopo l'oggetto", "there is more after the object"))
    nomi = [c for c, _a, _b in out]
    if len(nomi) != len(set(nomi)):
        raise Fermo(L("una chiave doppia", "a key appears twice"))
    return apre, out, chiude


def _json(v: object) -> str:
    return json.dumps(v, ensure_ascii=False)


def ritocca(testo: str, sostituite: dict, nuove: dict) -> str:
    ""


    prima = json.loads(testo)
    apre, out, chiude = membri(testo)
    modifiche: list[tuple[int, int, str]] = [
        (a, b, _json(sostituite[c])) for c, a, b in out if c in sostituite
    ]
    if nuove:
        pezzi = [f"{_json(k)}: {_json(v)}" for k, v in nuove.items()]
        a_capo = re.search(r"\n([ \t]*)\"", testo[apre:])
        if out:
            dopo = out[-1][2]
            if a_capo:
                rientro = a_capo.group(1)
                aggiunta = "".join(f",\n{rientro}{p}" for p in pezzi)
            else:
                aggiunta = "".join(f", {p}" for p in pezzi)
            modifiche.append((dopo, dopo, aggiunta))
        else:
            corpo = "\n" + ",\n".join("  " + p for p in pezzi) + "\n"
            modifiche.append((apre + 1, chiude, corpo))
    nuovo = testo
    for a, b, s in sorted(modifiche, key=lambda x: x[0], reverse=True):
        nuovo = nuovo[:a] + s + nuovo[b:]
    dopo_d = json.loads(nuovo)
    atteso = list(prima) + list(nuove)
    if list(dopo_d) != atteso:
        raise Fermo(
            L(
                "il ritocco cambierebbe l'ordine delle chiavi",
                "the edit would change the order of the keys",
            )
        )
    for k in prima:
        if dopo_d[k] != (sostituite[k] if k in sostituite else prima[k]):
            raise Fermo(
                L(
                    "il ritocco cambierebbe un valore che non doveva toccare",
                    "the edit would change a value it must not touch",
                )
            )
    for k, v in nuove.items():
        if dopo_d[k] != v:
            raise Fermo(
                L("il ritocco non da' il valore voluto", "the edit does not give the wanted value")
            )
    return nuovo


def scrivi_al_posto(p: Path, testo: str, modo: int) -> None:
    ""
    fd, tmp = tempfile.mkstemp(prefix=f".{p.stem}-", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(testo)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, modo)
        os.replace(tmp, p)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def piano(cartella: Path, per_file: dict[str, dict], sostituisci: bool) -> list[dict]:
    ""

    out = []
    for modulo in sorted(per_file):
        voluti = per_file[modulo]
        p = cartella / (modulo + ".json")
        voce = {
            "file": p.name,
            "percorso": p,
            "nuove": [],
            "uguali": [],
            "diverse": [],
            "sostituite": [],
        }
        if p.is_symlink() or (p.exists() and not p.is_file()):
            raise Fermo(
                p.name
                + L(
                    ": non e' un file regolare, non lo tocco",
                    ": not a regular file, not touching it",
                )
            )
        if not p.exists():
            voce.update(esiste=False, nuove=list(voluti), modo=0o600)
            voce["testo"] = json.dumps(voluti, ensure_ascii=False, indent=2) + "\n"
            out.append(voce)
            continue
        testo = p.read_text(encoding="utf-8")
        try:
            d = json.loads(testo)
            membri(testo)
        except ValueError as e:
            raise Fermo(
                p.name
                + L(": non si legge (", ": cannot be read (")
                + type(e).__name__
                + L("), non lo tocco", "), not touching it")
            ) from None
        except Fermo as e:
            raise Fermo(p.name + ": " + str(e) + L(", non lo tocco", ", not touching it")) from None
        if not isinstance(d, dict):
            raise Fermo(
                p.name + L(": non e' un oggetto, non lo tocco", ": not an object, not touching it")
            )
        nuove = {k: v for k, v in voluti.items() if k not in d}
        diverse = [k for k, v in voluti.items() if k in d and d[k] != v]
        sostituite = {k: voluti[k] for k in diverse} if sostituisci else {}
        voce.update(
            esiste=True,
            nuove=list(nuove),
            uguali=[k for k, v in voluti.items() if k in d and d[k] == v],
            diverse=[k for k in diverse if k not in sostituite],
            sostituite=list(sostituite),
            modo=stat.S_IMODE(p.stat().st_mode),
        )
        voce["testo"] = ritocca(testo, sostituite, nuove) if (nuove or sostituite) else None
        out.append(voce)
    return out


def _elenco(nomi: list) -> str:
    return ", ".join(nomi) if nomi else "-"


def racconta(voci_piano: list[dict], a_secco: bool) -> None:
    ""
    for v in voci_piano:
        if not v["esiste"]:
            print(
                v["file"]
                + L(": nuovo, permessi 600, chiavi ", ": new, permissions 600, keys ")
                + str(len(v["nuove"]))
                + " ("
                + _elenco(v["nuove"])
                + ")"
            )
            continue
        righe = [
            v["file"] + L(": c'e', permessi ", ": exists, permissions ") + oct(v["modo"])[2:],
            L("  da aggiungere in fondo: ", "  to add at the end: ") + _elenco(v["nuove"]),
            L("  gia' uguali: ", "  already the same: ") + _elenco(v["uguali"]),
        ]
        if v["sostituite"]:
            righe.append(
                L("  valore cambiato (--sostituisci): ", "  value replaced (--sostituisci): ")
                + _elenco(v["sostituite"])
            )
        if v["diverse"]:
            righe.append(
                L(
                    "  diverse, lasciate come sono (le cambia solo --sostituisci): ",
                    "  different, left as they are (only --sostituisci changes them): ",
                )
                + _elenco(v["diverse"])
            )
        print("\n".join(righe))
    da_scrivere = sum(1 for v in voci_piano if v["testo"] is not None)
    if a_secco:
        print(
            L(
                f"a secco: {da_scrivere} file da scrivere, non scrivo",
                f"dry run: {da_scrivere} files to write, not writing",
            )
        )


def scrivi(cartella: Path, voci_piano: list[dict]) -> int:
    ""
    if not cartella.is_dir():
        cartella.mkdir(mode=0o700, parents=True)
    n = 0
    for v in voci_piano:
        if v["testo"] is None:
            continue
        scrivi_al_posto(v["percorso"], v["testo"], v["modo"])
        n += 1
        riletto = json.loads(v["percorso"].read_text(encoding="utf-8"))
        ok = all(k in riletto for k in v["nuove"] + v["sostituite"])
        print(v["file"] + L(": scritto, riletto: ", ": written, read back: ") + str(ok))
    return n



def _scrittura_negata(cartella: Path) -> str:
    return ""








_ROTTO = object()




STATI_MANCANTI = ("illeggibile", "manca")


def stati_controllo(cartella: Path) -> list[dict]:
    ""

    facoltative = dati_propri.facoltative()
    letti: dict[str, object] = {}
    out: list[dict] = []
    for d in R.DOMANDE:
        for voce in d.riempie:
            chiave = R.chiave_vera(voce.chiave)
            if voce.modulo not in letti:
                p = cartella / (voce.modulo + ".json")
                try:
                    letti[voce.modulo] = (
                        json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
                    )
                except (OSError, ValueError):
                    letti[voce.modulo] = _ROTTO
            d_file = letti[voce.modulo]
            if d_file is _ROTTO:
                stato = "illeggibile"
            elif isinstance(d_file, dict) and chiave in d_file:
                stato = "ok"
            elif voce.nel_codice:
                stato = "nel_codice"
            elif chiave in facoltative.get(voce.modulo, set()):
                stato = "facoltativa"
            else:
                stato = "manca"
            out.append(
                {
                    "domanda": d.id,
                    "file": voce.modulo + ".json",
                    "chiave": chiave,
                    "famiglia": voce.famiglia,
                    "stato": stato,
                }
            )
    return out


def domande_gia_date(cartella: Path) -> set[str]:
    ""
    per_domanda: dict[str, list[str]] = {}
    for v in stati_controllo(cartella):
        per_domanda.setdefault(v["domanda"], []).append(v["stato"])
    return {
        d
        for d, stati in per_domanda.items()
        if "ok" in stati and not any(s in STATI_MANCANTI for s in stati)
    }


def controlla(cartella: Path) -> int:
    ""
    print(L("cartella: ", "folder: ") + str(cartella))
    mancano = 0
    conti = {"identita": 0, "derivata": 0}
    for v in stati_controllo(cartella):
        conti[v["famiglia"]] += 1
        if v["stato"] in STATI_MANCANTI:
            mancano += 1
        stato = {
            "illeggibile": L("file ILLEGGIBILE", "file UNREADABLE"),
            "ok": "ok",
            "nel_codice": L("la ricava il codice", "the code derives it"),
            "facoltativa": L("facoltativa, non scritta", "optional, not written"),
            "manca": L("MANCA", "MISSING"),
        }[v["stato"]]
        famiglia = (
            L("identita", "identity") if v["famiglia"] == "identita" else L("derivata", "derived")
        )
        print(f"{v['domanda']}\t{v['file']}\t{v['chiave']}\t{famiglia}\t{stato}")
    print(
        L(
            f"voci del registro: {conti['identita'] + conti['derivata']} (identita {conti['identita']}, derivate "
            f"{conti['derivata']}); mancano: {mancano}",
            f"registry entries: {conti['identita'] + conti['derivata']} (identity {conti['identita']}, derived "
            f"{conti['derivata']}); missing: {mancano}",
        )
    )
    return 1 if mancano else 0





def _leggi_riga(prompt: str) -> str:
    try:
        return input(prompt)
    except EOFError:
        raise Fermo(
            L(
                "risposte finite prima delle domande: non scrivo niente",
                "input ended before the questions did: writing nothing",
            )
        ) from None


def _dalla_riga(forma: str, riga: str) -> object:
    ""

    if forma in ("testo", "voce-di-caselle"):
        return riga
    pezzi = [p.strip() for p in riga.split(",") if p.strip()]
    if forma == "caselle":
        out = {}
        for p in pezzi:
            nome, _, indirizzo = p.partition("=")
            out[nome.strip()] = indirizzo.strip()
        return out
    return pezzi




FORMATI_DELLA_RIGA: Coppie = {
    "caselle": (
        "come lavoro=nome@example.com, separate da virgole",
        "like work=name@example.com, separated by commas",
    ),
}


def chiedi(gia_date: frozenset[str] | set[str] = frozenset()) -> dict:
    ""


    print(
        L(
            "Il primo avvio: poche domande su di te. Le risposte restano sul tuo computer, nel tuo posto personale.",
            "First run: a few questions about you. Your answers stay on your computer, in your personal folder.",
        )
    )
    risposte: dict = {}
    for d in R.DOMANDE:
        nota = ""
        if d.predefinito:
            nota = (
                L(" [Invio: ", " [Enter: ")
                + t(R.PREDEFINITI, d.id)
                + L("; - per lasciarla vuota]", "; - to leave it empty]")
            )
        elif d.obbligatoria and d.id in gia_date:
            nota = L(
                " [Invio: resta quella gia' scritta]", " [Enter: keep the one already written]"
            )
        elif not d.obbligatoria:
            nota = L(" [Invio per saltare]", " [Enter to skip]")
        serve = d.obbligatoria and d.id not in gia_date
        if d.forma in FORMATI_DELLA_RIGA:
            print(d.testo)
            domanda = "  " + t(FORMATI_DELLA_RIGA, d.forma) + nota + ": "
        else:
            domanda = d.testo + nota + ": "
        for _tentativo in range(3):
            riga = _leggi_riga(domanda).strip()
            if not riga:
                if serve:
                    print(L("  questa serve", "  this one is needed"))
                    continue
                break
            if riga == "-":
                risposte[d.id] = None
                break
            v = _dalla_riga(d.forma, riga)
            _pulita, errore = normalizza(d.id, d.forma, v)
            if errore:
                print("  " + errore)
                continue
            risposte[d.id] = v
            break
        else:
            raise Fermo(
                L(
                    f"nessuna risposta buona a «{d.id}»: non scrivo niente",
                    f"no valid answer to “{d.id}”: writing nothing",
                )
            )
    return risposte


def domande_json() -> str:
    ""

    return json.dumps(
        [
            {
                "id": d.id,
                "testo": d.testo,
                "forma": d.forma,
                "obbligatoria": d.obbligatoria,
                "predefinito": t(R.PREDEFINITI, d.id) if d.predefinito else None,
                "chiavi": len(d.riempie),
            }
            for d in R.DOMANDE
        ],
        ensure_ascii=False,
        indent=2,
    )





def esegui(argv: list[str]) -> int:
    ""
    ap = argparse.ArgumentParser(
        description=L(
            "il primo avvio: chiede chi sei e scrive le risposte nel tuo posto personale",
            "first run: asks who you are and writes your answers to your personal folder",
        )
    )
    ap.add_argument(
        "--da",
        help=L(
            "le risposte da un file JSON, senza domande",
            "the answers from a JSON file, no questions",
        ),
    )
    ap.add_argument(
        "--a-secco",
        action="store_true",
        help=L(
            "dice che cosa scriverebbe e non scrive", "says what it would write, writes nothing"
        ),
    )
    ap.add_argument(
        "--controlla",
        action="store_true",
        help=L("quali chiavi mancano, solo nomi", "which keys are missing, names only"),
    )
    ap.add_argument(
        "--sostituisci",
        action="store_true",
        help=L(
            "cambia anche le chiavi che hanno gia' un altro valore",
            "also change keys that already hold another value",
        ),
    )
    ap.add_argument(
        "--domande",
        action="store_true",
        help=L("le domande in JSON, per l'app", "the questions as JSON, for the app"),
    )
    a = ap.parse_args(argv)
    cartella = dati_propri.cartella()
    if a.domande:
        print(domande_json())
        return 0
    if a.controlla:
        return controlla(cartella)
    try:
        if a.da:
            try:
                grezze = json.loads(Path(a.da).read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                print(
                    L("il file delle risposte non si legge (", "the answers file cannot be read (")
                    + type(e).__name__
                    + ")",
                    file=sys.stderr,
                )
                return 2
            if not isinstance(grezze, dict):
                print(
                    L(
                        "il file delle risposte non e' un oggetto JSON",
                        "the answers file is not a JSON object",
                    ),
                    file=sys.stderr,
                )
                return 2
        else:
            grezze = chiedi(domande_gia_date(cartella))
        risposte, errori = completa(grezze, domande_gia_date(cartella))
        if errori:
            for e in errori:
                print(e, file=sys.stderr)
            return 2
        print(L("cartella: ", "folder: ") + str(cartella))
        voci_piano = piano(cartella, valori_per_file(risposte), a.sostituisci)
        racconta(voci_piano, a.a_secco)
        if a.a_secco:
            return 1 if any(v["diverse"] for v in voci_piano) else 0
        negata = _scrittura_negata(cartella)
        if negata:
            raise Fermo(negata)
        if not a.da:

            domanda = L("Scrivo questi file? (s/n) ", "Write these files? (y/n) ")
            risposta = _leggi_riga(domanda).strip().lower()
            if risposta not in ("s", "si", "sì", "y", "yes"):
                print(L("non scrivo niente", "writing nothing"))
                return 0
        n = scrivi(cartella, voci_piano)
        print(L(f"file scritti: {n}", f"files written: {n}"))
        return 1 if any(v["diverse"] for v in voci_piano) else 0
    except Fermo as e:
        print(L("fermo: ", "stopped: ") + str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(esegui(sys.argv[1:]))
