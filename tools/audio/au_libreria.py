""





































from __future__ import annotations

import datetime as _dt
import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from audio.au_scheda import COME_REGISTRATA_DA_QUADRO, RELATIVI, id_cattura, radice_dato


VERSIONI_NOTE = (1,)



DA_CONFERMA_RUOLO = "conferma del titolare"
DA_ETICHETTA = "etichetta su Plaud"


def da_conferma() -> str:
    ""
    from titolare import T

    return "conferma " + T.it.di


def e_conferma(da: str) -> bool:
    ""
    return bool(da) and da in (da_conferma(), DA_CONFERMA_RUOLO)




STESSO_GIRO_S = 600


SOGLIA_SIMILI = 0.70


AVVISI = (
    "manca_libreria",
    "libreria_illeggibile",
    "forma_nuova",
    "vecchia",
    "conti_non_tornano",
    "modelli_diversi",
    "impronte_mancanti",
    "manca_r4",
)

CAMPI_TESTA = (
    "c_e", "scritto", "modello", "versione", "forma_nota", "persone_in_libreria", "impronte_in_libreria",
    "letture_in_libreria", "persone", "impronte", "da_owner", "fuori", "tolti", "tolti_per_campione", "giro_r4",
    "vecchia", "persone_prime_r4", "controllo", "modelli", "senza_npz", "avvisi",
)
CAMPI_PERSONA = (
    "chiave", "stato", "perche", "campioni", "campioni_da_owner", "registrazioni", "secondi", "minuti", "interventi",
    "da_owner", "anche_voce_nota", "strumenti", "tolti", "impronte_tolte", "impronte_rimaste", "voci_tolte",
    "persona_id", "come_trovata", "nome_kb", "famiglia", "piu_schede", "schede_col_nome",
)
CAMPI_CAMPIONE = (
    "persona", "file_id", "cattura_id", "voci", "da", "da_owner", "fonte", "come_registrata", "data", "titolo",
    "secondi", "interventi", "modello", "modello_da", "npz",
)
CAMPI_TOLTO = ("persona", "file_id", "cattura_id", "voce", "perche", "famiglia")





FAMIGLIE_PERCHE = (
    ("somiglia alla voce ", "voce_owner"),
    ("calamita", "calamita"),
    ("audio della registrazione non in cache", "senza_audio"),
    ("nome di rubrica", "rubrica"),
)


def famiglia_perche(perche: str | None) -> str:
    ""
    p = " ".join((perche or "").lower().split())
    return next((f for inizio, f in FAMIGLIE_PERCHE if p.startswith(inizio)), "")



STATI_PERSONA = ("in_libreria", "fuori", "dalle_letture")

MODELLO_DA = ("npz", "libreria")

NPZ = ("c_e", "manca", "illeggibile")


def _rel(nome: str, ripiego: str) -> str:
    ""
    return RELATIVI.get(nome, ripiego)


def _percorso(radice: Path, nome: str, ripiego: str) -> Path:
    return radice / _rel(nome, ripiego)


def _chiave(nome: str | None) -> str:
    ""
    return " ".join((nome or "").lower().split())


def _quando(ts: float) -> str:
    return _dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def leggi(radice: Path | None = None) -> tuple[dict[str, Any] | None, list[str]]:
    ""
    radice = radice or radice_dato()
    p = _percorso(radice, "plaud_libreria", "plaud/quadro/libreria.json")
    if not p.exists():
        return None, ["manca_libreria"]
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, ["libreria_illeggibile"]
    if not isinstance(d, dict):
        return None, ["libreria_illeggibile"]
    avvisi = [] if d.get("versione") in VERSIONI_NOTE else ["forma_nuova"]
    return d, avvisi


def leggi_r4(radice: Path | None = None) -> dict[str, Any]:
    ""

    radice = radice or radice_dato()
    p = _percorso(radice, "plaud_r4", "plaud/quadro/segnali/r4.jsonl")
    out: dict[str, Any] = {
        "c_e": False,
        "giro": "",
        "mtime": None,
        "voci_note": set(),
        "prime": set(),
    }
    try:
        st = p.stat()
    except OSError:
        return out
    out.update(c_e=True, giro=_quando(st.st_mtime), mtime=st.st_mtime)
    with p.open(encoding="utf-8") as f:
        for linea in f:
            try:
                a = (json.loads(linea) or {}).get("attributo") or {}
            except ValueError:
                continue
            out["voci_note"].update(_chiave(n) for n in (a.get("voci_note") or {}))
            primo = (a.get("libreria") or {}).get("primo")
            if primo:
                out["prime"].add(_chiave(primo))
    return out


def info_registrazioni(radice: Path | None = None) -> dict[str, dict[str, Any]]:
    ""
    radice = radice or radice_dato()
    p = _percorso(radice, "plaud_quadro", "plaud/quadro/quadro.json")
    try:
        q = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for r in q.get("registrazioni") or []:
        if isinstance(r, dict) and r.get("id"):
            out[r["id"]] = {
                "data": str(r.get("data") or (r.get("inizio") or "")[:10]),
                "titolo": r.get("titolo") or "",
                "come_registrata": COME_REGISTRATA_DA_QUADRO.get(r.get("tipo") or "", ""),
            }
    return out


def _conti_npz(radice: Path, file_ids: Iterable[str]) -> dict[str, dict[str, Any]]:
    ""
    import numpy as np

    cartella = _percorso(radice, "plaud_interventi", "plaud/embeddings/interventi")
    out: dict[str, dict[str, Any]] = {}
    for fid in sorted(set(file_ids)):
        p = cartella / f"{fid}.npz"
        if not p.exists():
            out[fid] = {"npz": "manca", "voci": {}, "modello": ""}
            continue
        try:
            with np.load(p, allow_pickle=False) as d:
                voci = d["speaker"].astype(str)
                dur = (d["end"] - d["start"]) / 1000.0
                modello = str(d["modello"]) if "modello" in d.files else ""
        except (OSError, ValueError, KeyError):

            out[fid] = {"npz": "illeggibile", "voci": {}, "modello": ""}
            continue
        per_voce: dict[str, dict[str, float]] = {}
        for v, s in zip(voci.tolist(), dur.tolist(), strict=True):
            x = per_voce.setdefault(v, {"secondi": 0.0, "interventi": 0})
            x["secondi"] += float(s)
            x["interventi"] += 1
        out[fid] = {"npz": "c_e", "voci": per_voce, "modello": modello}
    return out



CAMPI_TUA_VOCE = (
    "c_e", "regola", "registro_plaud", "registro_aggiornato", "registro_campioni", "voci_confermate",
    "registrazioni_confermate", "tolte_somiglianti",
)


def _nome_proprietario() -> str:
    ""
    try:
        import dati_propri
    except ImportError:
        return ""
    return " ".join(str(dati_propri.carica("sb_plaud", "OWNER", "") or "").lower().split())


def tua_voce(
    radice: Path | None = None,
    *,
    registrazioni: dict[str, dict[str, Any]] | None = None,
    tolti: Iterable[dict] | None = None,
    proprietario: str | None = None,
) -> dict[str, Any]:
    ""












    r = radice or radice_dato()
    owner = proprietario if proprietario is not None else _nome_proprietario()
    out: dict[str, Any] = dict.fromkeys(CAMPI_TUA_VOCE)
    out.update(c_e=False, regola="registro_plaud_e_conferme", registro_plaud=0, registro_campioni=0,
               voci_confermate=0, registrazioni_confermate=[], tolte_somiglianti=0)
    if tolti is not None:
        out["tolte_somiglianti"] = sum(1 for t in tolti if t.get("famiglia") == "voce_owner")
    if not owner:
        return out
    cognome = owner.split()[-1]
    try:
        reg = json.loads(
            _percorso(r, "plaud_registro_voci", "plaud/_speaker_registry.json").read_text(
                encoding="utf-8"
            )
        )
    except (OSError, ValueError):
        reg = {}
    ultimo = 0
    for s in reg.get("speakers") or [] if isinstance(reg, dict) else []:
        emb = s.get("embeddings") if isinstance(s, dict) else None
        if (
            isinstance(emb, dict)
            and emb.get("auto")
            and cognome in str(s.get("speaker_name") or "").lower()
        ):
            out["registro_plaud"] += 1
            conti = s.get("sample_counts") if isinstance(s.get("sample_counts"), dict) else {}
            out["registro_campioni"] += int(conti.get("auto") or 0)
            if isinstance(s.get("updated_at"), int | float):
                ultimo = max(ultimo, s["updated_at"])
    if ultimo:
        out["registro_aggiornato"] = _quando(ultimo / 1000 if ultimo > 1e11 else ultimo)
    try:
        from plaud import pl_conferme

        pv = pl_conferme.per_voce(
            p=_percorso(r, "plaud_conferme", "plaud/quadro/conferme-owner.jsonl")
        )

    except Exception:  # noqa: BLE001
        pv = {}
    per_file: dict[str, list[str]] = {}
    for v in pv.values():
        if " ".join(str(v.get("nome") or "").lower().split()) == owner and not v.get("voce_mista"):
            per_file.setdefault(v["file_id"], []).append(str(v["slot"]))
    regs = (
        registrazioni if registrazioni is not None else (info_registrazioni(r) if per_file else {})
    )
    for fid in sorted(
        per_file, key=lambda f: ((regs.get(f) or {}).get("data", ""), f), reverse=True
    ):
        info = regs.get(fid) or {}
        out["registrazioni_confermate"].append(
            {
                "file_id": fid,
                "cattura_id": id_cattura("plaud", fid),
                "voci": sorted(per_file[fid]),
                "data": info.get("data", ""),
                "titolo": info.get("titolo", ""),
                "come_registrata": info.get("come_registrata", ""),
            }
        )
    out["voci_confermate"] = sum(len(v) for v in per_file.values())
    out["c_e"] = bool(out["registro_plaud"] or out["registrazioni_confermate"])
    return out


def righe(
    radice: Path | None = None,
    *,
    registrazioni: dict[str, dict[str, Any]] | None = None,
    identita: Any = None,
    con_npz: bool = True,
) -> dict[str, Any]:
    ""






    radice = radice or radice_dato()
    doc, avvisi = leggi(radice)
    r4 = leggi_r4(radice)
    if not r4["c_e"]:
        avvisi.append("manca_r4")
    testa: dict[str, Any] = dict.fromkeys(CAMPI_TESTA)
    testa.update(
        c_e=doc is not None, avvisi=avvisi, giro_r4=r4["giro"], persone_prime_r4=len(r4["prime"])
    )
    vuoto = {"testa": testa, "persone": [], "campioni": [], "tolti": []}
    if doc is None:
        vuoto["tua_voce"] = tua_voce(radice, registrazioni=registrazioni, tolti=[])
        return vuoto

    p_lib = _percorso(radice, "plaud_libreria", "plaud/quadro/libreria.json")
    mtime_lib = p_lib.stat().st_mtime
    vecchia = r4["mtime"] is not None and r4["mtime"] - mtime_lib > STESSO_GIRO_S
    if vecchia:
        avvisi.append("vecchia")

    persone_doc = doc.get("persone") if isinstance(doc.get("persone"), dict) else {}
    letture_doc = doc.get("dalle_letture") if isinstance(doc.get("dalle_letture"), dict) else {}
    fuori_doc = [f for f in doc.get("fuori") or [] if isinstance(f, dict) and f.get("nome")]
    tolti_doc = doc.get("campioni_tolti")
    tolti_per_campione = isinstance(tolti_doc, list)
    tolti_doc = [t for t in tolti_doc or [] if isinstance(t, dict) and t.get("file_id")]

    def _campioni_di(el: Any) -> list[dict]:
        return (
            [c for c in el or [] if isinstance(c, dict) and c.get("file_id")]
            if isinstance(el, list)
            else []
        )

    tutti = [(n, c, "in_libreria") for n, el in persone_doc.items() for c in _campioni_di(el)]
    tutti += [(n, c, "dalle_letture") for n, el in letture_doc.items() for c in _campioni_di(el)]
    regs = registrazioni if registrazioni is not None else info_registrazioni(radice)
    npz = _conti_npz(radice, (c["file_id"] for _, c, _ in tutti)) if con_npz else {}

    campioni: list[dict] = []
    modelli: Counter = Counter()
    senza_npz = 0
    for nome, c, _stato in tutti:
        fid = c["file_id"]
        voci = [str(v) for v in c.get("voci") or []]
        info = regs.get(fid) or {}
        n = npz.get(fid)
        secondi = interventi = None
        modello, modello_da, stato_npz = doc.get("modello") or "", "libreria", None
        if n is not None:
            stato_npz = n["npz"]
            if stato_npz == "c_e":
                secondi = round(sum(n["voci"].get(v, {}).get("secondi", 0.0) for v in voci), 1)
                interventi = sum(n["voci"].get(v, {}).get("interventi", 0) for v in voci)
                if n["modello"]:
                    modello, modello_da = n["modello"], "npz"
                modelli[modello] += 1
            else:
                senza_npz += 1
        campioni.append(
            {
                "persona": nome,
                "file_id": fid,
                "cattura_id": id_cattura("plaud", fid),
                "voci": voci,
                "da": c.get("da") or "",
                "da_owner": e_conferma(c.get("da") or ""),
                "fonte": "plaud",
                "come_registrata": info.get("come_registrata", ""),
                "data": info.get("data", ""),
                "titolo": info.get("titolo", ""),
                "secondi": secondi,
                "interventi": interventi,
                "modello": modello,
                "modello_da": modello_da,
                "npz": stato_npz,
            }
        )
    if senza_npz:
        avvisi.append("impronte_mancanti")
    if len([m for m in modelli if m]) > 1 or (modelli and doc.get("modello") not in modelli):
        avvisi.append("modelli_diversi")

    tolti = [
        {
            "persona": t.get("nome") or "",
            "file_id": t["file_id"],
            "cattura_id": id_cattura("plaud", t["file_id"]),
            "voce": t.get("voce") or "",
            "perche": t.get("perche") or "",
            "famiglia": famiglia_perche(t.get("perche")),
        }
        for t in tolti_doc
    ]
    tolti_per_nome = Counter(_chiave(t["persona"]) for t in tolti)

    per_persona: dict[tuple[str, str], list[dict]] = {}
    for (nome, _c, stato), riga in zip(tutti, campioni, strict=True):
        per_persona.setdefault((nome, stato), []).append(riga)

    def _risolvi(nome: str) -> dict:
        ""
        if identita is None:
            return {}
        try:
            r = dict(identita.risolvi(nome) or {})

        except Exception:  # noqa: BLE001
            return {}
        try:
            r["_schede"] = int(identita.schede_col_nome(nome))

        except Exception:  # noqa: BLE001
            r["_schede"] = None
        return r

    def _schede(r: dict) -> dict:
        return {"piu_schede": r.get("come") == "piu_schede", "schede_col_nome": r.get("_schede")}

    persone: list[dict] = []
    for (nome, stato), cs in per_persona.items():
        con_sec = [c["secondi"] for c in cs if c["secondi"] is not None]
        con_int = [c["interventi"] for c in cs if c["interventi"] is not None]
        secondi = round(sum(con_sec), 1) if con_sec else None
        r = _risolvi(nome)
        persone.append(
            {
                "chiave": nome,
                "stato": stato,
                "perche": "",
                "campioni": len(cs),
                "campioni_da_owner": sum(c["da_owner"] for c in cs),
                "registrazioni": len({c["file_id"] for c in cs}),
                "secondi": secondi,
                "minuti": None if secondi is None else round(secondi / 60, 1),
                "interventi": sum(con_int) if con_int else None,
                "da_owner": any(c["da_owner"] for c in cs),
                "anche_voce_nota": _chiave(nome) in r4["voci_note"],
                "strumenti": sorted({c["fonte"] for c in cs}),
                "tolti": tolti_per_nome.get(_chiave(nome), 0),
                "impronte_tolte": None,
                "impronte_rimaste": None,
                "voci_tolte": None,
                "persona_id": r.get("persona_id") or "",
                "come_trovata": r.get("come") or "",
                "nome_kb": r.get("nome_kb") or "",
                "famiglia": "",
                **_schede(r),
            }
        )
    for f in fuori_doc:
        r = _risolvi(f["nome"])
        persone.append(
            {
                "chiave": f["nome"],
                "stato": "fuori",
                "perche": f.get("perche") or "",
                "campioni": 0,
                "campioni_da_owner": 0,
                "registrazioni": 0,
                "secondi": None,
                "minuti": None,
                "interventi": None,
                "da_owner": False,
                "anche_voce_nota": _chiave(f["nome"]) in r4["voci_note"],
                "strumenti": [],
                "tolti": tolti_per_nome.get(_chiave(f["nome"]), 0),
                "impronte_tolte": f.get("impronte_tolte"),
                "impronte_rimaste": f.get("impronte_rimaste"),
                "voci_tolte": f.get("voci_tolte"),
                "persona_id": r.get("persona_id") or "",
                "come_trovata": r.get("come") or "",
                "nome_kb": r.get("nome_kb") or "",
                "famiglia": famiglia_perche(f.get("perche")),
                **_schede(r),
            }
        )

    in_lib = [p for p in persone if p["stato"] == "in_libreria"]
    n_imp = sum(p["campioni"] for p in in_lib)
    torna = (
        doc.get("persone_in_libreria") == len(in_lib) and doc.get("impronte_in_libreria") == n_imp
    )
    if not torna:
        avvisi.append("conti_non_tornano")
    testa.update(
        scritto=doc.get("scritto") or _quando(mtime_lib),
        modello=doc.get("modello") or "",
        versione=doc.get("versione"),
        forma_nota=doc.get("versione") in VERSIONI_NOTE,
        persone_in_libreria=doc.get("persone_in_libreria"),
        impronte_in_libreria=doc.get("impronte_in_libreria"),
        letture_in_libreria=doc.get("letture_in_libreria"),
        persone=len(in_lib),
        impronte=n_imp,
        da_owner=sum(p["da_owner"] for p in in_lib),
        fuori=len(fuori_doc),
        tolti=len(tolti),
        tolti_per_campione=tolti_per_campione,
        vecchia=vecchia,
        controllo="torna" if torna else "non_torna",
        modelli=dict(modelli),
        senza_npz=senza_npz,
    )
    return {
        "testa": testa,
        "persone": persone,
        "campioni": campioni,
        "tolti": tolti,
        "tua_voce": tua_voce(radice, registrazioni=regs, tolti=tolti),
    }


def voci_simili(
    radice: Path | None = None,
    *,
    persone: Iterable[str] | None = None,
    soglia: float = SOGLIA_SIMILI,
) -> list[dict[str, Any]]:
    ""




    import numpy as np

    radice = radice or radice_dato()
    doc, _ = leggi(radice)
    if doc is None:
        return []
    voluti = None if persone is None else set(persone)
    modello = doc.get("modello") or ""
    cartella = _percorso(radice, "plaud_interventi", "plaud/embeddings/interventi")
    per_file: dict[str, list[tuple[str, list[str]]]] = {}
    for nome, el in (doc.get("persone") or {}).items():
        if voluti is not None and nome not in voluti:
            continue
        for c in el or []:
            if isinstance(c, dict) and c.get("file_id"):
                per_file.setdefault(c["file_id"], []).append(
                    (nome, [str(v) for v in c.get("voci") or []])
                )
    somme: dict[str, Any] = {}
    for fid in sorted(per_file):
        p = cartella / f"{fid}.npz"
        try:
            with np.load(p, allow_pickle=False) as d:
                if "modello" in d.files and modello and str(d["modello"]) != modello:
                    continue
                voci = d["speaker"].astype(str)
                wes = np.asarray(d["wes"], dtype=np.float64)
        except (OSError, ValueError, KeyError):
            continue
        for nome, vs in per_file[fid]:
            m = np.isin(voci, vs)
            if m.any():
                s = wes[m].sum(axis=0)
                somme[nome] = somme.get(nome, 0) + s
    nomi = sorted(somme)
    if len(nomi) < 2:
        return []
    M = np.stack([somme[n] / (np.linalg.norm(somme[n]) + 1e-9) for n in nomi])
    C = M @ M.T
    out = []
    for i in range(len(nomi)):
        for j in range(i + 1, len(nomi)):
            if C[i, j] >= soglia:
                out.append({"a": nomi[i], "b": nomi[j], "coseno": round(float(C[i, j]), 3)})
    return sorted(out, key=lambda x: -x["coseno"])
