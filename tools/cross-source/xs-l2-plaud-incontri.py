#!/usr/bin/env python3
""





































from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import re
import sys
import uuid
from collections import Counter
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
_REPO = _TOOLS_DIR.parent
for p in (str(_TOOLS_DIR), str(_TOOLS_DIR / "cross-source"), str(_REPO)):
    if p not in sys.path:
        sys.path.insert(0, p)

import dati_propri  # noqa: E402
from episode_schema import (  # noqa: E402
    Participant,
    copie_episodio,
    episode_id_for,
    episode_to_dict,
    indice_episodi,
    make_episode,
    participant_to_dict,
    percorso_episodio,
    togli_i_doppioni,
    togli_le_altre_copie,
    unisci_il_quadro,
)
from knowledge_schema import Fact, FactSource  # noqa: E402

from sbk_config import DATA_ROOT, safe_write_json  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)

import titolare  # noqa: E402
from sb_lingua import F  # noqa: E402


_NOME_PROPRIETARIO = dati_propri.carica("sb_plaud", "NOME_OWNER", "") or F(
    "il proprietario", "the owner"
)

log = logging.getLogger("sbk-xs-l2-plaud-incontri")

PLAUD = DATA_ROOT / "plaud"
QUADRO = PLAUD / "quadro"
RAW = PLAUD / "raw"
EPISODES_DIR = DATA_ROOT / "knowledge" / "episodes"
PERSON_DIR = DATA_ROOT / "knowledge" / "entities" / "person"
FACTS_DIR = DATA_ROOT / "knowledge" / "facts"

NEL_KB = QUADRO / "nel-kb.json"


FORZA = {"owner": 0.95, "verifica": 0.9, "plaud": 0.85}

CORSIE_SICURE = frozenset({"owner", "verifica", "lettore", "modello"})
LIVELLI_SICURI = frozenset({"solido", "confermato"})
ETICHETTA_GENERICA = re.compile(r"^(speaker|voce|persona)\s*\d+$|@|^\W*$", re.I)

MINUTI_PERSONA = 0.5




VIA_DOMINANTE = "dominante_verificato"
VIA_TITOLARE = "impronta_titolare"


VIE_PER_RIGA = frozenset({VIA_DOMINANTE, VIA_TITOLARE})


def norm(s: str | None) -> str:
    from tools.plaud.pl_conferme import norm as _n

    return _n(s)





def da_riga_sicura(x: dict) -> bool:
    ""




    da = x.get("da")
    if da in CORSIE_SICURE or da == VIA_DOMINANTE:
        return True
    return da == VIA_TITOLARE and x.get("classe") == "owner"


def etichetta_della_rinomina(v: dict) -> bool:
    ""





    if "etichetta_nostra" in v:
        return v.get("etichetta_nostra") == "rinomina"
    return v.get("provenienza") == "noi"


def nomi_sicuri(
    voci_quadro: list[dict],
    owner: dict[str, dict],
    verificati: dict[str, str],
    scritte: dict[str, str],
    assenti: Iterable[str] = (),
) -> dict[str, list[tuple[str, str]]]:
    ""


















    from tools.plaud.pl_conferme import non_persona

    def valido(nome: str) -> bool:
        return bool(nome) and not (
            ETICHETTA_GENERICA.search(nome) or len(nome) < 3 or non_persona(nome)
        )

    non_c_era = {norm(x) for x in assenti or () if x}
    out: dict[str, list[tuple[str, str]]] = {}
    slots = {v.get("voce") for v in voci_quadro} | set(owner) | set(verificati)
    per_voce = {v.get("voce"): v for v in voci_quadro}
    etichette = {
        v.get("voce"): (v.get("etichetta") or "").strip()
        for v in voci_quadro
        if (scritte.get(v.get("voce")) in CORSIE_SICURE and etichetta_della_rinomina(v))
        or (v.get("livello") in LIVELLI_SICURI and v.get("livello") != "smentito")
    }
    for slot in sorted(s for s in slots if s):
        s = owner.get(slot) or {}
        if s.get("non_persona") or s.get("fondo"):
            continue
        negati = {norm(x) for x in s.get("non_e") or []} | non_c_era
        lista: list[tuple[str, str]] = []
        candidati = [
            (s.get("nome"), "owner"),
            (verificati.get(slot), "verifica"),
            (etichette.get(slot), "plaud"),
        ]
        for nome, da in [] if s.get("voce_mista") else candidati:
            nome = (nome or "").strip()
            if not valido(nome) or norm(nome) in negati:
                continue
            lista.append((nome, da))
            break
        nome_dal_titolare = norm(s.get("nome") or "")
        for x in (per_voce.get(slot) or {}).get("righe_nomi") or []:
            if not isinstance(x, dict) or x.get("classe") not in ("nome", "owner"):
                continue
            if not da_riga_sicura(x):
                continue
            if s.get("voce_mista") and x.get("da") not in VIE_PER_RIGA:
                continue
            minuti = x.get("minuti_da") if "minuti_da" in x else x.get("minuti")
            if (minuti or 0) < MINUTI_PERSONA:
                continue
            nome = (x.get("etichetta") or "").strip()
            if nome_dal_titolare and norm(nome) != nome_dal_titolare:
                continue
            if (
                not valido(nome)
                or norm(nome) in negati
                or norm(nome) in {norm(n) for n, _ in lista}
            ):
                continue
            lista.append((nome, "plaud"))
        if lista:
            out[slot] = lista
    return out







DOMINANZA = 5


def indice_persone() -> tuple[dict[str, list[tuple[str, int]]], dict[str, str]]:
    ""
    per_nome: dict[str, list[tuple[str, int]]] = {}
    nomi: dict[str, str] = {}
    for f in PERSON_DIR.iterdir():
        if not f.name.endswith(".json") or f.name.startswith("_"):
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        pid, nome = d.get("entity_id"), d.get("canonical_name") or ""
        fatti = d.get("facts") or []
        if any(
            x.get("attribute") == "identity.classe" and x.get("value") != "PERSONA" for x in fatti
        ):
            continue
        if pid and nome:
            nomi[pid] = nome
            per_nome.setdefault(norm(nome), []).append((pid, len(fatti)))
    return per_nome, nomi


def identita_di_owner() -> dict[str, str]:
    ""

    try:
        from audio import au_identita
    except ImportError:
        return {}
    try:
        return dict(au_identita.schede_per_nome())

    except Exception:  # noqa: BLE001
        log.warning(
            F(
                f"registro delle identità {titolare.T.it.di} non leggibile: lo stadio va avanti senza",
                "identity register not readable: the stage goes on without it",
            )
        )
        return {}


def alias_per_nome() -> dict[str, str]:
    ""
    from tools import knowledge_aliases

    visti: dict[str, set[str]] = {}
    for v in knowledge_aliases._load().get("aliases", {}).values():
        if v.get("entity_id", "").startswith("person_") and v.get("canonical"):
            visti.setdefault(norm(v["canonical"]), set()).add(v["entity_id"])
    return {n: next(iter(p)) for n, p in visti.items() if len(p) == 1}


def risolvi(
    nome: str,
    per_nome: dict[str, list[tuple[str, int]]],
    alias=None,
    alias_canonici: dict[str, str] | None = None,
    identita: dict[str, str] | None = None,
) -> str | None:
    ""


    if identita and norm(nome) in identita:
        return identita[norm(nome)]
    if alias is not None:
        hit = alias(nome)
        if hit and str(hit.get("entity_id") or "").startswith("person_"):
            return hit["entity_id"]
    if alias_canonici and norm(nome) in alias_canonici:
        return alias_canonici[norm(nome)]
    schede = sorted(per_nome.get(norm(nome)) or [], key=lambda x: -x[1])
    if len(schede) == 1:
        return schede[0][0]
    if len(schede) > 1 and schede[0][1] >= DOMINANZA * max(schede[1][1], 1):
        return schede[0][0]
    return None


def valore_incontro(data: str, titolo: str, dove: str) -> str:
    ""
    g = (
        f"{data[8:10]}/{data[5:7]}/{data[:4]}"
        if re.match(r"\d{4}-\d{2}-\d{2}", data or "")
        else (data or "")
    )
    titolo = re.sub(r"^\d{2}-\d{2}\s+", "", (titolo or "").strip())
    testo = (
        f"{g}, incontro registrato con Plaud «{titolo}»"
        if titolo
        else f"{g}, incontro registrato con Plaud"
    )
    return f"{testo}. {dove.strip()}" if dove and dove.strip() else testo





def _leggi(p: Path, vuoto):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vuoto


def file_grezzi() -> dict[str, str]:
    ""
    out = {}
    for t in RAW.glob("*.txt"):
        if t.name.startswith(("_", ".")):
            continue
        with open(t, encoding="utf-8", errors="replace") as fp:
            for _ in range(6):
                riga = fp.readline()
                if riga.startswith("# ID:"):
                    out.setdefault(riga[5:].strip(), t.stem)
                    break
    return out


def data_della_registrazione(r: dict) -> str:
    ""
    return str(r.get("data") or (r.get("inizio") or "")[:10])


def date_delle_registrazioni() -> dict[str, str]:
    ""




    grezzi = file_grezzi() if RAW.is_dir() else {}
    out: dict[str, str] = {}
    for r in _leggi(QUADRO / "quadro.json", {}).get("registrazioni") or []:
        fid = r.get("id")
        data = data_della_registrazione(r)
        if fid and data[:4].isdigit():
            out.setdefault(grezzi.get(fid) or fid, data)
    return out


def dove_va_l_episodio(
    eid: str, data: str, indice: dict[str, list[str]]
) -> tuple[Path, Path | None]:
    ""


    path = percorso_episodio(eid, data or None, EPISODES_DIR, indice)
    if path.exists():
        return path, path
    altre = [p for p in copie_episodio(eid, EPISODES_DIR, indice) if p != path]
    return path, (altre[0] if altre else None)


def scritte_da_noi() -> dict[str, dict[str, str]]:
    ""







    from tools.plaud.pl_write_history import rinomine_di_voce, scritture_valide

    out: dict[str, dict[str, str]] = {}
    try:
        righe = (PLAUD / "write_history.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    voci = []
    for riga in righe:
        try:
            voci.append(json.loads(riga))
        except ValueError:
            continue
    for _, r in scritture_valide(voci):
        if not r.get("file_id"):
            continue
        for slot, o in rinomine_di_voce(r).items():
            out.setdefault(r["file_id"], {})[slot] = str(o.get("perche") or "")
    return out


def dove_e_cosa_unita(let: dict) -> str:
    ""


    frase = str(let.get("dove_e_cosa") or "").strip() if isinstance(let, dict) else ""
    return frase or dove_e_cosa(let.get("sorgente") if isinstance(let, dict) else None)


def dove_e_cosa(sorgente: str | None) -> str:
    ""
    if not sorgente:
        return ""
    d = _leggi(Path(sorgente), {})
    return str(d.get("dove_e_cosa") or "").strip() if isinstance(d, dict) else ""


def _write_profiles():
    spec = importlib.util.spec_from_file_location(
        "xs_l2_knowledge_extract", Path(__file__).parent / "xs-l2-knowledge-extract.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_knowledge_extract"] = mod
    spec.loader.exec_module(mod)
    return mod.write_profiles





FORZA_RITIRATA = 0.3


def da_rettificare(
    fatto: dict, coppie_sicure: dict[tuple[str, str], str], pid: str
) -> float | None:
    ""





    src = fatto.get("source") or {}
    sf = str(src.get("source_file") or "")
    if fatto.get("attribute") != "relationship.meeting" or not sf.startswith("plaud/quadro/voci"):
        return None
    da = coppie_sicure.get((src.get("record_id"), pid))
    nuova = FORZA.get(da, FORZA["plaud"]) if da else FORZA_RITIRATA
    if da and (fatto.get("confidence") or 0) > nuova:
        return None
    return None if fatto.get("confidence") == nuova else nuova


def rettifica(coppie_sicure: dict[tuple[str, str], str], apply: bool) -> Counter:
    ""

    conta = Counter()
    for f in PERSON_DIR.iterdir():
        if not f.name.endswith(".json") or f.name.startswith("_"):
            continue
        testo = f.read_text(encoding="utf-8")
        if "plaud/quadro/voci" not in testo:
            continue
        d = json.loads(testo)
        cambiati = 0
        for fatto in d.get("facts") or []:
            nuova = da_rettificare(fatto, coppie_sicure, d.get("entity_id"))
            if nuova is None:
                continue
            conta["fatti_abbassati" if nuova == FORZA_RITIRATA else "fatti_rialzati"] += 1
            fatto["confidence"] = nuova
            cambiati += 1
        if cambiati and apply:
            safe_write_json(f, d, indent=1, ensure_ascii=False)

            fp = FACTS_DIR / "person" / f"{d.get('entity_id')}.jsonl"
            if fp.exists():
                tmp = fp.with_suffix(".tmp")
                tmp.write_text(
                    "".join(json.dumps(x, default=str) + "\n" for x in d.get("facts") or [])
                )
                tmp.replace(fp)
    return conta





def run(apply: bool) -> dict:
    from tools import knowledge_aliases
    from tools.plaud import pl_conferme as C
    from tools.plaud import pl_verifica as V

    quadro = _leggi(QUADRO / "quadro.json", {}).get("registrazioni") or []
    letture = _leggi(QUADRO / "letture-cieche.json", {})
    stato = C.stato()
    st = stato["voci"]


    assenti = stato.get("assenti") or {}
    owner_per: dict[str, dict[str, dict]] = {}
    for (fid, slot), v in st.items():
        owner_per.setdefault(fid, {})[slot] = v
    ver_per: dict[str, dict[str, str]] = {}
    for (fid, slot), n in V.nomi_verificati().items():
        ver_per.setdefault(fid, {})[slot] = n
    scritte = scritte_da_noi()
    per_nome, nomi_kb = indice_persone()
    grezzi = file_grezzi()
    canonici = alias_per_nome()
    identita = identita_di_owner()



    schede_titolare = {
        risolvi(_NOME_PROPRIETARIO, per_nome, knowledge_aliases.canonical, canonici, risposte)
        for risposte in (None, identita)
    } - {None}

    indice = indice_episodi(EPISODES_DIR)

    conta = Counter()
    coppie_sicure: dict[tuple[str, str], str] = {}

    nel_kb: dict[str, dict] = {}
    non_risolti: Counter = Counter()
    fatti: list[Fact] = []
    adesso = datetime.now(UTC).isoformat()
    for r in quadro:
        fid = r.get("id")

        if not fid or r.get("sostituita_da"):
            continue
        let = letture.get(fid) or {}
        nomi = nomi_sicuri(
            r.get("voci") or [],
            owner_per.get(fid, {}),
            ver_per.get(fid, {}),
            scritte.get(fid, {}),
            assenti.get(fid) or {},
        )
        presenti: dict[str, str] = {}
        for nome, da in (x for lista in nomi.values() for x in lista):
            pid = risolvi(nome, per_nome, knowledge_aliases.canonical, canonici, identita)
            if not pid:
                non_risolti[nome] += 1
                continue
            if pid not in presenti or FORZA[da] > FORZA[presenti[pid]]:
                presenti[pid] = da
        altri = {p: d for p, d in presenti.items() if p not in schede_titolare}
        coppie_sicure.update({(fid, p): da for p, da in altri.items()})
        data = data_della_registrazione(r)
        dove = dove_e_cosa_unita(let)
        record = grezzi.get(fid) or fid
        eid = episode_id_for("plaud", record)


        path, sorgente = dove_va_l_episodio(eid, data, indice)
        parti = [Participant(p, nomi_kb.get(p, ""), "spoke", True) for p in sorted(presenti)]
        ep = _leggi(sorgente, None) if sorgente is not None else None
        if sorgente is not None and ep is None:
            conta["episodi_illeggibili"] += 1
            continue
        if ep is not None and sorgente != path:

            if not ep.get("occurred_at") and data:
                ep["occurred_at"] = data
            conta["episodi_spostati"] += 1
            if apply:
                path.parent.mkdir(parents=True, exist_ok=True)
                safe_write_json(path, ep, indent=1, ensure_ascii=False)
                togli_le_altre_copie(eid, path, EPISODES_DIR, indice)
        if ep is not None and sorgente == path:


            if apply:
                conta["doppioni_tolti"] += len(togli_i_doppioni(eid, path, EPISODES_DIR, indice))
            elif len(copie_episodio(eid, EPISODES_DIR, indice)) > 1:
                conta["doppioni_tolti"] += 1
        if ep is not None and ep.get("source_file") != "plaud/quadro":





            if unisci_il_quadro(
                ep, [participant_to_dict(p) for p in parti], dove, r.get("titolo") or ""
            ):
                conta["episodi_aggiornati"] += 1
                if apply:
                    safe_write_json(path, ep, indent=1, ensure_ascii=False)
        if ep is not None and ep.get("source_file") == "plaud/quadro":


            nuovi_p = [participant_to_dict(x) for x in parti]
            if nuovi_p != ep.get("participants") or (
                dove and dove not in (ep.get("subjects") or [])
            ):
                ep["participants"] = nuovi_p
                if dove and dove not in (ep.get("subjects") or []):
                    ep.setdefault("subjects", []).append(dove)
                conta["episodi_rifatti"] += 1
                if apply:
                    safe_write_json(path, ep, indent=1, ensure_ascii=False)
        if ep is not None or dove:
            nel_kb[fid] = {"episodio": True, "incontri_sicuri": len(altri)}
        if not altri:
            conta["senza_altri_nomi_sicuri"] += 1
            if ep is None and dove:


                nuovo = make_episode(
                    "plaud",
                    record,
                    source_file="plaud/quadro",
                    occurred_at=data or None,
                    title=r.get("titolo") or "",
                )
                nuovo.participants = parti
                nuovo.subjects = [dove]
                conta["episodi_solo_tema"] += 1
                if apply:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    safe_write_json(path, episode_to_dict(nuovo), indent=1, ensure_ascii=False)
            continue
        conta["registrazioni"] += 1
        if ep is None:
            ep = make_episode(
                "plaud",
                record,
                source_file="plaud/quadro",
                occurred_at=data or None,
                title=r.get("titolo") or "",
            )
            ep.participants = parti
            ep.subjects = [dove] if dove else []
            conta["episodi_nuovi"] += 1
            if apply:
                path.parent.mkdir(parents=True, exist_ok=True)
                safe_write_json(path, episode_to_dict(ep), indent=1, ensure_ascii=False)
        valore = valore_incontro(data, r.get("titolo") or "", dove)
        for pid, da in altri.items():
            fatti.append(
                Fact(
                    fact_id=str(uuid.uuid4()),
                    entity_id=pid,
                    entity_type="person",
                    attribute="relationship.meeting",
                    value=valore,
                    confidence=FORZA[da],
                    valid_from=data or None,
                    valid_to=None,
                    created_at=adesso,
                    expired_at=None,
                    source=FactSource(
                        source_type="plaud",
                        source_file=f"plaud/quadro/voci ({da})",
                        record_id=fid,
                        extracted_at=adesso,
                    ),
                    superseded_by=None,
                )
            )
            conta[f"fatti_da_{da}"] += 1
    conta["fatti"] = len(fatti)
    conta["persone"] = len({f.entity_id for f in fatti})
    if apply and fatti:
        stats = _write_profiles()(fatti, dry_run=False)
        log.info("written to the KB: %s", {k: v for k, v in stats.items() if not isinstance(v, dict)})
    conta.update(rettifica(coppie_sicure, apply))
    if apply:
        tmp = NEL_KB.with_suffix(".tmp")
        tmp.write_text(json.dumps(nel_kb, ensure_ascii=False))
        tmp.replace(NEL_KB)
    per_persona = Counter(nomi_kb.get(f.entity_id, f.entity_id) for f in fatti)
    return {
        **conta,
        "nomi_non_risolti": len(non_risolti),
        "piu_frequenti_non_risolti": non_risolti.most_common(12),
        "persone_con_piu_incontri": per_persona.most_common(15),
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "xs-l2-plaud-incontri — Plaud recordings into the knowledge base, free: who was there and what was talked about.",
        )
    )
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S"
    )
    r = run(a.apply)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if not a.apply:
        print("dry run, nothing written: --apply to write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
