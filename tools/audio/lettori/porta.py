""















from __future__ import annotations

import datetime as dt
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from audio import au_parlato, au_porta
from audio import au_scheda as S
from audio.lettori import testo as T

DICHIARA: dict[str, Any] = {
    "fonte": "porta",
    "canali": ["file", "testo"],
    "sa_dare": {
        "inizio": True,
        "durata": True,
        "audio": "sul_mac",
        "testo": True,
        "tempi": "inizio_e_fine",
        "voci_separate": False,
        "nomi": "nessuno",
        "presenti": True,
        "riassunto": False,
        "link_fuori": False,
        "lingua": True,
    },
    "legge": [S.RELATIVI["porta_ingressi"], S.RELATIVI["porta_file"] + "/*"],
    "pesante": False,
}


def _sotto(radice: Path, rel: str) -> Path | None:
    ""
    if not rel:
        return None
    base = S.percorso("porta_file", radice).resolve()
    p = (radice / rel).resolve()
    return p if base in p.parents and p.is_file() else None


def _battute_trascrizione(p: Path) -> list[S.Battuta]:
    d = json.loads(p.read_text(encoding="utf-8"))
    out = []
    for b in (d.get("battute") or []) if isinstance(d, dict) else []:
        if isinstance(b, dict) and str(b.get("testo") or "").strip():
            out.append(
                S.Battuta(
                    voce=str(b.get("voce") or ""),
                    testo=str(b["testo"]).strip(),
                    da_s=b.get("da_s"),
                    a_s=b.get("a_s"),
                )
            )
    return out


def _cattura_e_voci(r: dict, radice: Path) -> tuple[S.Cattura, list[S.Voce]]:
    cid = r["id"]
    canale = r.get("canale") or "file"
    copia = _sotto(radice, r.get("copia", ""))
    if copia is None:
        raise FileNotFoundError("the file copy is not there")
    presenti = [
        S.Presente(nome=str(n), da="owner") for n in r.get("presenti") or [] if str(n).strip()
    ]
    tipo = r.get("tipo") if r.get("tipo") in S.TIPI else ""
    tipo_grado = "da_te" if tipo and tipo != "non_so" else ""
    if not tipo and canale == "file" and au_porta.vocale_whatsapp(r.get("nome_origine") or ""):


        tipo, tipo_grado = "vocale", "letto_forse"
    comune: dict[str, Any] = {
        "id": cid,
        "fonte": "porta",
        "canale": canale,
        "inizio": r.get("inizio") or "",
        "inizio_da": r.get("inizio_da") or "",
        "durata_s": r.get("durata_s"),
        "titolo": str(r.get("titolo") or Path(r.get("nome_origine") or "").stem),
        "titolo_da_owner": bool(r.get("titolo"))
        and r.get("titolo") != Path(r.get("nome_origine") or "").stem,
        "lingua": r.get("lingua") or "",
        "presenti": presenti,
        "tipo": tipo,
        "tipo_grado": tipo_grado,
        "impronta": "|".join(
            str(r.get(k) or "") for k in ("impronta", "trascrizione", "inizio", "testo_in")
        ),
    }
    if canale == "testo":
        letto = T.leggi(copia)
        voci = [
            S.Voce(
                cattura_id=cid,
                voce=v,
                nome="" if T.voce_generica(v) else v,
                grado="non_so" if T.voce_generica(v) else "piattaforma",
                grado_da="" if T.voce_generica(v) else "piattaforma",
            )
            for v in letto["voci"]
        ]
        c = S.Cattura(
            **comune,
            audio="mai",
            testo_in=copia.relative_to(radice).as_posix(),
            tempi=letto["tempi"],
            voci_separate=bool(letto["voci"]),
            n_voci=len(letto["voci"]) or None,
            stato_fonte="trascritta",
        )
        if c.durata_s is None:
            c.durata_s = letto["durata_s"]
        return c, voci
    testo_in = _sotto(radice, r.get("testo_in", "")) if r.get("trascrizione") == "pronta" else None
    c = S.Cattura(
        **comune,
        audio="sul_mac",
        audio_in=copia.relative_to(radice).as_posix(),
        testo_in=testo_in.relative_to(radice).as_posix() if testo_in else "",
        tempi="inizio_e_fine" if testo_in else "nessuno",
        voci_separate=False,
        stato_fonte="trascritta" if testo_in else "non_ancora_letta",
    )
    return c, []





def elenca(
    impronte_prima: dict[str, str] | None = None, *, radice: Path | None = None
) -> Iterator[S.Cattura | S.Voce | S.Esito]:
    ""

    rad = radice or S.radice_dato()
    prima = {k: v for k, v in (impronte_prima or {}).items() if k.startswith("porta:")}
    esito = S.Esito(fonte="porta")
    esito.doppioni = sum(1 for x in au_porta.righe(rad) if x.get("esito") == "gia_c_era")
    visti: set[str] = set()
    for cid, r in au_porta.stato_ingressi(rad).items():
        try:
            c, voci = _cattura_e_voci(r, rad)
        except (OSError, ValueError, UnicodeError) as e:
            esito.saltate.append(S.Saltata(chiave=cid, perche=str(e)[:200]))
            continue
        visti.add(c.id)
        if c.id not in prima:
            esito.nuove += 1
        elif prima[c.id] == c.impronta:
            esito.uguali += 1
        else:
            esito.cambiate += 1
        esito.records += 1
        yield c
        yield from voci
    esito.sparite = len(set(prima) - visti)
    yield esito


def testo(cattura_id: str, *, radice: Path | None = None) -> list[S.Battuta]:
    ""
    rad = radice or S.radice_dato()
    r = au_porta.stato_ingressi(rad).get(cattura_id)
    if not r:
        return []
    try:
        if (r.get("canale") or "file") == "testo":
            p = _sotto(rad, r.get("copia", ""))
            return T.leggi(p)["battute"] if p else []
        p = _sotto(rad, r.get("testo_in", ""))
        return _battute_trascrizione(p) if p and r.get("trascrizione") == "pronta" else []
    except (OSError, ValueError, UnicodeError):
        return []


def parole(cattura_id: str, *, radice: Path | None = None) -> list[tuple[float, str, str]]:
    ""
    rad = radice or S.radice_dato()
    r = au_porta.stato_ingressi(rad).get(cattura_id) or {}
    if not r.get("inizio") or r.get("inizio_da") in S.INIZIO_DEBOLE:
        return []
    battute = [b for b in testo(cattura_id, radice=rad) if b.da_s is not None]
    if not battute:
        return []
    t0 = dt.datetime.fromisoformat(r["inizio"]).timestamp()
    return au_parlato.da_battute((t0 + b.da_s, b.voce, b.testo) for b in battute)
