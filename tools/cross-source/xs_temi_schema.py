""





























from __future__ import annotations

import hashlib
import json
import os
import re
import time
from collections.abc import Iterable
from pathlib import Path

SCHEMA = 1

CARTELLA = "l3/temi"
DEPOSITO = "l3/temi-deposito"
RISPOSTE = "l3/temi-risposte"
SEGNALIBRO = "l1-checkpoints/l3-temi-riunioni.json"
TABELLA = "l3/nlp/meeting-themes.parquet"

STRADE = ("corta", "intera", "finestre", "riassunto")
UNITA = ("secondi", "battute")
TIPI = ("lavoro", "personale")
CONFIDENZE = ("alta", "media", "bassa")

SOGLIA_EREDE = 0.5

NESSUNO = "nessuno"

NOME_MASSIMO = 180

CHIAVI_FILE = (
    "schema",
    "conversazione",
    "catture",
    "episodi_kb",
    "data",
    "durata_s",
    "fonte_testo",
    "unita_confini",
    "impronta_testo",
    "versione_prompt",
    "modello",
    "letto_il",
    "strada",
    "copertura",
    "con_te",
    "voci",
    "temi",
    "fuori_tema",
)

CAMPI_SVUOTATI_SE_DELICATO = (
    "riassunto",
    "chi_ne_parla",
    "decisioni",
    "impegni",
    "domande_aperte",
    "entita",
)


def radice() -> Path:
    ""
    return Path(os.environ.get("SBK_DATA_ROOT") or str(Path.home() / ".sbk-data"))


def percorso(relativo: str, base: Path | None = None) -> Path:
    return (base or radice()) / relativo





def nome_file(conversazione: str) -> str:
    ""

    s = str(conversazione).replace(":", "_").replace("/", "~").replace("\x00", "")
    if len(s.encode("utf-8")) > NOME_MASSIMO:
        coda = hashlib.sha256(str(conversazione).encode("utf-8")).hexdigest()[:16]
        s = s.encode("utf-8")[: NOME_MASSIMO - 17].decode("utf-8", "ignore") + "-" + coda
    return s + ".json"


def percorso_file(conversazione: str, base: Path | None = None) -> Path:
    return percorso(CARTELLA, base) / nome_file(conversazione)





def _numero(x) -> float | None:
    if isinstance(x, bool):
        return None
    if isinstance(x, int | float):
        return float(x)
    return None


def unita_delle_battute(battute: list[dict]) -> str:
    ""
    if battute and all(_numero(b.get("da_s")) is not None for b in battute):
        return "secondi"
    return "battute"


def ora_testo(secondi: float) -> str:
    ""
    s = int(round(max(0.0, secondi)))
    return (
        f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"
        if s >= 3600
        else f"{s // 60:02d}:{s % 60:02d}"
    )


def secondi_da_ora(valore) -> float | None:
    ""
    n = _numero(valore)
    if n is not None:
        return n
    if not isinstance(valore, str):
        return None
    s = valore.strip().strip("[]").lstrip("#")
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    m = re.fullmatch(r"(?:(\d+):)?(\d{1,3}):(\d{2})", s)
    if not m:
        return None
    ore = int(m.group(1) or 0)
    return float(ore * 3600 + int(m.group(2)) * 60 + int(m.group(3)))


def etichette(battute: list[dict]) -> list[str]:
    ""

    ordine: dict[str, int] = {}
    for b in battute:
        ordine.setdefault(str(b.get("cattura") or ""), len(ordine) + 1)
    piu = len(ordine) > 1
    out = []
    for b in battute:
        voce = str(b.get("voce") or "").strip()
        if piu and voce:
            voce = f"{voce} ({ordine[str(b.get('cattura') or '')]})"
        out.append(voce)
    return out


def voci_delle_etichette(battute: list[dict]) -> list[dict]:
    ""




    out: list[dict] = []
    viste: set[str] = set()
    for b, et in zip(battute, etichette(battute), strict=True):
        if not et or et in viste:
            continue
        viste.add(et)
        out.append(
            {
                "etichetta": et,
                "cattura": str(b.get("cattura") or ""),
                "voce": str(b.get("voce") or "").strip(),
            }
        )
    return out


def normalizza_voci(v) -> list[dict]:
    ""
    out: list[dict] = []
    for x in v if isinstance(v, list) else []:
        if not isinstance(x, dict):
            continue
        riga = {
            "etichetta": _testo(x.get("etichetta"), 120),
            "cattura": _testo(x.get("cattura"), 1000),
            "voce": _testo(x.get("voce"), 80),
        }
        if riga["etichetta"] and riga["voce"]:
            out.append(riga)
    return out


def mappa_delle_voci(d: dict) -> dict[str, tuple[str, str]] | None:
    ""


    voci = normalizza_voci(d.get("voci"))
    if voci:
        return {x["etichetta"]: (x["cattura"], x["voce"]) for x in voci}
    catture = [c for c in d.get("catture") or [] if isinstance(c, str) and c]
    if len(catture) != 1:
        return None
    return {
        str(p.get("voce") or ""): (catture[0], str(p.get("voce") or ""))
        for t in d.get("temi") or []
        for p in t.get("chi_ne_parla") or []
        if isinstance(p, dict) and str(p.get("voce") or "").strip()
    }


def base_dei_tempi(battute: list[dict]) -> float:
    ""
    tempi = [t for t in (_numero(b.get("da_s")) for b in battute) if t is not None]
    return min(0.0, min(tempi)) if tempi else 0.0


def righe_con_etichette(battute: list[dict]) -> list[str]:
    ""


    unita = unita_delle_battute(battute)
    base = base_dei_tempi(battute)
    out = []
    for i, (b, et) in enumerate(zip(battute, etichette(battute), strict=True), start=1):
        testo = " ".join(str(b.get("testo") or "").split())
        quando = f"[{ora_testo(float(b['da_s']) - base)}]" if unita == "secondi" else f"[#{i}]"
        out.append(f"{quando} {et}: {testo}" if et else f"{quando} {testo}")
    return out


def impronta_testo(battute: list[dict]) -> str:
    ""
    h = hashlib.sha256()
    for r in righe_con_etichette(battute):
        h.update(r.encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()





def _testo(v, quanto: int = 2000) -> str:
    return (
        " ".join(str(v).split())[:quanto]
        if isinstance(v, str | int | float) and not isinstance(v, bool)
        else ""
    )


def _confidenza_parola(v) -> str:
    v = str(v or "").strip().lower()
    return v if v in CONFIDENZE else "media"


def _confidenza_numero(v) -> float:
    n = _numero(v)
    if n is None:
        try:
            n = float(str(v))
        except (TypeError, ValueError):
            return 0.0
    return round(min(1.0, max(0.0, n)), 3)


def normalizza_intervalli(v) -> list[list[float]]:
    ""
    coppie = []
    for x in v if isinstance(v, list) else []:
        if not isinstance(x, list | tuple) or len(x) != 2:
            continue
        a, b = secondi_da_ora(x[0]), secondi_da_ora(x[1])
        if a is None or b is None:
            continue
        a, b = (a, b) if a <= b else (b, a)
        coppie.append([round(a, 3), round(b, 3)])
    coppie.sort()
    unite: list[list[float]] = []
    for a, b in coppie:
        if unite and a <= unite[-1][1]:
            unite[-1][1] = max(unite[-1][1], b)
        else:
            unite.append([a, b])
    return unite


def _lista_di(v, campi: dict) -> list[dict]:
    out = []
    for x in v if isinstance(v, list) else []:
        if not isinstance(x, dict):
            continue
        out.append({k: f(x.get(k)) for k, f in campi.items()})
    return out


def _opzionale_testo(v) -> str | None:
    t = _testo(v, 40)
    return t or None


def normalizza_impegno(x: dict) -> dict:
    out = {
        "impegno_id": _testo(x.get("impegno_id"), 40),
        "chi": _testo(x.get("chi"), 120),
        "che_cosa": _testo(x.get("che_cosa"), 600),
        "a_chi": _testo(x.get("a_chi"), 120),
        "entro": _opzionale_testo(x.get("entro")),
        "minuto_s": secondi_da_ora(x.get("minuto_s")),
        "confidenza": _confidenza_parola(x.get("confidenza")),
    }


    if x.get("fuori_dal_tema") is True:
        out["fuori_dal_tema"] = True
    return out


def minuto_nel_tema(minuto, intervalli: list[list[float]], tolleranza: float = 0.0) -> bool:
    ""

    m = secondi_da_ora(minuto)
    if m is None or not intervalli:
        return True
    return any(a - tolleranza <= m <= b + tolleranza for a, b in intervalli)


def togli_intervalli_corti(intervalli: list[list[float]], minimo: float) -> list[list[float]]:
    ""


    pieni = [[a, b] for a, b in intervalli if b > a]
    lunghi = [[a, b] for a, b in pieni if b - a >= minimo]
    return lunghi or pieni


def normalizza_tema(d: dict) -> dict:
    ""
    d = d if isinstance(d, dict) else {}
    tipo = str(d.get("tipo") or "").strip().lower()
    superato = d.get("superato_da")
    tema = {
        "tema_id": _testo(d.get("tema_id"), 40),
        "ordine": int(_numero(d.get("ordine")) or 0),
        "titolo": _testo(d.get("titolo"), 120),
        "tipo": tipo if tipo in TIPI else "lavoro",
        "delicato": bool(d.get("delicato") is True),
        "intervalli": normalizza_intervalli(d.get("intervalli")),
        "riassunto": _testo(d.get("riassunto"), 1500),
        "chi_ne_parla": _lista_di(
            d.get("chi_ne_parla"),
            {
                "voce": lambda v: _testo(v, 80),
                "nome": lambda v: _testo(v, 120),
                "persona_id": lambda v: _testo(v, 80),
                "peso": _confidenza_numero,
            },
        ),
        "decisioni": _lista_di(
            d.get("decisioni"),
            {
                "testo": lambda v: _testo(v, 600),
                "chi": lambda v: _testo(v, 120),
                "confidenza": _confidenza_parola,
            },
        ),
        "impegni": [normalizza_impegno(x) for x in d.get("impegni") or [] if isinstance(x, dict)],
        "domande_aperte": _lista_di(
            d.get("domande_aperte"),
            {"testo": lambda v: _testo(v, 600), "chi_la_pone": lambda v: _testo(v, 120)},
        ),
        "entita": _lista_di(
            d.get("entita"),
            {
                "nome": lambda v: _testo(v, 160),
                "tipo": lambda v: _testo(v, 40),
                "entity_id": lambda v: _testo(v, 80),
            },
        ),
        "confidenza": _confidenza_numero(d.get("confidenza")),
        "superato_da": _testo(superato, 40) if superato else None,
    }
    return regola_delicato(tema)


def regola_delicato(tema: dict) -> dict:
    ""

    if tema.get("delicato"):
        tema["tipo"] = "personale"
        for k in CAMPI_SVUOTATI_SE_DELICATO:
            tema[k] = "" if k == "riassunto" else []
    return tema


def normalizza_file(d: dict) -> dict:
    ""
    d = d if isinstance(d, dict) else {}
    strada = str(d.get("strada") or "")
    unita = str(d.get("unita_confini") or "")
    out = {
        "schema": SCHEMA,
        "conversazione": _testo(d.get("conversazione"), 1000),
        "catture": [str(x) for x in d.get("catture") or [] if isinstance(x, str)],
        "episodi_kb": [str(x) for x in d.get("episodi_kb") or [] if isinstance(x, str)],
        "data": _testo(d.get("data"), 10),
        "durata_s": _numero(d.get("durata_s")) or 0.0,
        "fonte_testo": _testo(d.get("fonte_testo"), 40),
        "unita_confini": unita if unita in UNITA else "secondi",
        "impronta_testo": _testo(d.get("impronta_testo"), 64),
        "versione_prompt": int(_numero(d.get("versione_prompt")) or 0),
        "modello": _testo(d.get("modello"), 80),
        "letto_il": _testo(d.get("letto_il"), 40),
        "strada": strada if strada in STRADE else "intera",
        "copertura": _confidenza_numero(d.get("copertura")),
        "con_te": bool(d.get("con_te") is True),
        "voci": normalizza_voci(d.get("voci")),
        "temi": [normalizza_tema(t) for t in d.get("temi") or [] if isinstance(t, dict)],
        "fuori_tema": [
            {
                "da": secondi_da_ora(x.get("da")),
                "a": secondi_da_ora(x.get("a")),
                "perche": _testo(x.get("perche"), 200),
            }
            for x in d.get("fuori_tema") or []
            if isinstance(x, dict)
        ],
    }
    return out





def _sha(*parti) -> str:
    return hashlib.sha256("|".join(str(p) for p in parti).encode("utf-8")).hexdigest()


def nuovo_tema_id(conversazione: str, impronta: str, ordine: int, tema: dict) -> str:
    ""

    iv = tema.get("intervalli") or []
    primo = iv[0][0] if iv else ""
    return "tm_" + _sha(conversazione, impronta, ordine, primo, tema.get("titolo") or "")[:16]


def _chiave_impegno(x: dict) -> str:
    return re.sub(r"\W+", " ", str(x.get("che_cosa") or "").lower()).strip()


def nuovo_impegno_id(tema_id: str, impegno: dict) -> str:
    return (
        "im_"
        + _sha(
            tema_id, _chiave_impegno(impegno), impegno.get("chi") or "", impegno.get("minuto_s")
        )[:16]
    )


def _lunghezza(iv: list[list[float]]) -> float:
    return sum(max(0.0, b - a) for a, b in iv)


def sovrapposizione(a: list[list[float]], b: list[list[float]]) -> float:
    ""
    tot = 0.0
    for x0, x1 in a:
        for y0, y1 in b:
            tot += max(0.0, min(x1, y1) - max(x0, y0))
    return tot


def _titolo_norm(t: str) -> str:
    return re.sub(r"\W+", " ", str(t or "").lower()).strip()


def conserva_id(
    conversazione: str,
    impronta: str,
    nuovi: list[dict],
    vecchi: list[dict] | None,
    *,
    stessa_unita: bool = True,
) -> list[dict]:
    ""







    vecchi = [normalizza_tema(v) for v in vecchi or []]
    vivi = [v for v in vecchi if not v.get("superato_da") and v.get("tema_id")]
    gia_superati = [v for v in vecchi if v.get("superato_da")]
    coppie = []
    if stessa_unita:
        for i, n in enumerate(nuovi):
            for j, v in enumerate(vivi):
                iv_n, iv_v = n.get("intervalli") or [], v.get("intervalli") or []
                if iv_n and iv_v:
                    comune = sovrapposizione(iv_n, iv_v)
                    corto = min(_lunghezza(iv_n), _lunghezza(iv_v))
                    if corto > 0 and comune > SOGLIA_EREDE * corto:
                        coppie.append((comune, -i, -j, i, j))
                elif (
                    not iv_n
                    and not iv_v
                    and _titolo_norm(n.get("titolo")) == _titolo_norm(v.get("titolo"))
                ):
                    coppie.append((1.0, -i, -j, i, j))
    coppie.sort(reverse=True)
    erede_di: dict[int, int] = {}
    presi: set[int] = set()
    for _c, _a, _b, i, j in coppie:
        if i in erede_di or j in presi:
            continue
        erede_di[i] = j
        presi.add(j)
    out: list[dict] = []
    for i, n in enumerate(nuovi):
        n = dict(n)
        n["superato_da"] = None
        if i in erede_di:
            v = vivi[erede_di[i]]
            n["tema_id"] = v["tema_id"]
            per_testo = {_chiave_impegno(x): x.get("impegno_id") for x in v.get("impegni") or []}
        else:
            n["tema_id"] = nuovo_tema_id(conversazione, impronta, n.get("ordine") or i + 1, n)
            per_testo = {}
        visti: set[str] = set()
        impegni = []
        for x in n.get("impegni") or []:
            x = dict(x)
            vecchio_id = per_testo.get(_chiave_impegno(x))
            x["impegno_id"] = vecchio_id or nuovo_impegno_id(n["tema_id"], x)
            if x["impegno_id"] in visti:
                continue
            visti.add(x["impegno_id"])
            impegni.append(x)
        n["impegni"] = impegni
        out.append(n)
    for j, v in enumerate(vivi):
        if j in presi:
            continue
        v = dict(v)
        migliore, quanto = NESSUNO, 0.0
        if stessa_unita:
            for n in out:
                c = sovrapposizione(n.get("intervalli") or [], v.get("intervalli") or [])
                if c > quanto:
                    migliore, quanto = n["tema_id"], c
        v["superato_da"] = migliore
        out.append(v)
    out.extend(gia_superati)
    return out





def leggi_file(conversazione: str, base: Path | None = None) -> dict | None:
    ""
    p = percorso_file(conversazione, base)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return normalizza_file(d) if isinstance(d, dict) else None


def testo_json(d: dict) -> str:
    return json.dumps(normalizza_file(d), ensure_ascii=False, indent=1) + "\n"


def _scrivi_atomico(p: Path, testo: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    nuovo = p.with_name(p.name + ".nuovo")
    with open(nuovo, "w", encoding="utf-8") as fh:
        fh.write(testo)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(nuovo, p)


def scrivi_file(d: dict, base: Path | None = None) -> tuple[Path, bool]:
    ""

    p = percorso_file(d["conversazione"], base)
    testo = testo_json(d)
    try:
        prima = p.read_text(encoding="utf-8")
    except OSError:
        prima = None
    if prima == testo:
        return p, False
    if prima is not None:
        cartella = percorso(DEPOSITO, base) / p.stem
        cartella.mkdir(parents=True, exist_ok=True)
        ora = time.strftime("%Y%m%d-%H%M%S")
        dove = cartella / f"{ora}.json"
        n = 1
        while dove.exists():
            n += 1
            dove = cartella / f"{ora}-{n}.json"
        _scrivi_atomico(dove, prima)
    _scrivi_atomico(p, testo)
    return p, True


def tutti_i_file(base: Path | None = None) -> Iterable[dict]:
    cartella = percorso(CARTELLA, base)
    if not cartella.exists():
        return
    for p in sorted(cartella.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict):
            yield normalizza_file(d)





COLONNE_TABELLA = (
    "conversazione",
    "tema_id",
    "ordine",
    "titolo",
    "tipo",
    "delicato",
    "da",
    "a",
    "intervalli",
    "riassunto",
    "chi_ne_parla",
    "decisioni",
    "impegni",
    "n_impegni",
    "domande_aperte",
    "entita",
    "confidenza",
    "data",
    "durata_s",
    "fonte_testo",
    "unita_confini",
    "strada",
    "con_te",
    "catture",
    "episodi_kb",
    "impronta_testo",
    "versione_prompt",
    "modello",
    "letto_il",
)


def righe_della_tabella(files: Iterable[dict]) -> list[dict]:
    ""
    righe = []
    for f in files:
        for t in f.get("temi") or []:
            if t.get("superato_da"):
                continue
            iv = t.get("intervalli") or []
            righe.append(
                {
                    "conversazione": f["conversazione"],
                    "tema_id": t["tema_id"],
                    "ordine": int(t.get("ordine") or 0),
                    "titolo": t.get("titolo") or "",
                    "tipo": t.get("tipo") or "",
                    "delicato": bool(t.get("delicato")),
                    "da": float(iv[0][0]) if iv else None,
                    "a": float(iv[-1][1]) if iv else None,
                    "intervalli": json.dumps(iv),
                    "riassunto": t.get("riassunto") or "",
                    "chi_ne_parla": json.dumps(t.get("chi_ne_parla") or [], ensure_ascii=False),
                    "decisioni": json.dumps(t.get("decisioni") or [], ensure_ascii=False),
                    "impegni": json.dumps(t.get("impegni") or [], ensure_ascii=False),
                    "n_impegni": len(t.get("impegni") or []),
                    "domande_aperte": json.dumps(t.get("domande_aperte") or [], ensure_ascii=False),
                    "entita": json.dumps(t.get("entita") or [], ensure_ascii=False),
                    "confidenza": float(t.get("confidenza") or 0.0),
                    "data": f.get("data") or "",
                    "durata_s": float(f.get("durata_s") or 0.0),
                    "fonte_testo": f.get("fonte_testo") or "",
                    "unita_confini": f.get("unita_confini") or "",
                    "strada": f.get("strada") or "",
                    "con_te": bool(f.get("con_te")),
                    "catture": json.dumps(f.get("catture") or [], ensure_ascii=False),
                    "episodi_kb": json.dumps(f.get("episodi_kb") or [], ensure_ascii=False),
                    "impronta_testo": f.get("impronta_testo") or "",
                    "versione_prompt": int(f.get("versione_prompt") or 0),
                    "modello": f.get("modello") or "",
                    "letto_il": f.get("letto_il") or "",
                }
            )
    righe.sort(key=lambda r: (r["conversazione"], r["ordine"], r["tema_id"]))
    return righe


def appiattisci(base: Path | None = None) -> tuple[Path, int]:
    ""
    import pyarrow as pa
    import pyarrow.parquet as pq

    righe = righe_della_tabella(tutti_i_file(base))
    schema = pa.schema(
        [
            (
                c,
                pa.bool_()
                if c in ("delicato", "con_te")
                else pa.int64()
                if c in ("ordine", "n_impegni", "versione_prompt")
                else pa.float64()
                if c in ("da", "a", "confidenza", "durata_s")
                else pa.string(),
            )
            for c in COLONNE_TABELLA
        ]
    )
    tabella = pa.Table.from_pylist(
        [{c: r[c] for c in COLONNE_TABELLA} for r in righe], schema=schema
    )
    p = percorso(TABELLA, base)
    p.parent.mkdir(parents=True, exist_ok=True)
    nuovo = p.with_name(p.name + ".nuovo")
    pq.write_table(tabella, nuovo)
    os.replace(nuovo, p)
    return p, len(righe)
