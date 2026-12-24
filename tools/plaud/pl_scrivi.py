#!/usr/bin/env python3
""









































from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools.plaud import pl_conferme as C  # noqa: E402
from tools.plaud import pl_verifica  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

DATA = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
QUADRO = DATA / "plaud" / "quadro"
PAUSA = 3.0
GENERICO = "generico"

RIGHE = "segnali/r4-righe.jsonl"

CHIAVE_TITOLARE = "titolare"

VIA_TITOLARE = "impronta_titolare"
VIA_DOMINANTE = "dominante_verificato"


def _leggi(nome: str, vuoto):
    p = QUADRO / nome
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else vuoto


def bello(nome: str) -> str:
    ""
    nome = " ".join(nome.split())
    return nome if nome != nome.lower() else " ".join(p[:1].upper() + p[1:] for p in nome.split())



_DA_PER_RIGA = (VIA_TITOLARE, VIA_DOMINANTE, "prova")


def etichetta_della_voce(v: dict) -> str | None:
    ""



    righe_nomi = v.get("righe_nomi")
    if not isinstance(righe_nomi, list) or not righe_nomi:
        return v.get("etichetta") or v.get("voce")
    fuori = [
        x
        for x in righe_nomi
        if isinstance(x, dict) and x.get("da") not in _DA_PER_RIGA and x.get("etichetta")
    ]
    if not fuori:
        return None
    return max(fuori, key=lambda x: x.get("minuti") or 0)["etichetta"]


def piano(
    q: dict,
    proposte: list[dict],
    conferme: dict,
    letture: dict,
    verificati: dict | None = None,
    dominanti: set | None = None,
) -> dict[str, list[dict]]:
    ""



    pr = {(v["file_id"], v["slot"]): v for v in proposte}
    verificati = verificati or {}
    dominanti = dominanti or set()
    out: dict[str, list[dict]] = {}
    for r in q.get("registrazioni") or []:
        fid = r["id"]
        if r.get("sostituita_da"):
            continue
        righe = []
        for v in r.get("voci") or []:
            slot = v.get("voce") or ""
            if not slot or slot == "?":
                continue
            etichetta = etichetta_della_voce(v)
            if etichetta is None:
                continue
            c = conferme.get((fid, slot))
            nome, perche = None, ""
            if c:
                if not c.get("nome") or c.get("voce_mista") or c.get("non_persona"):
                    continue
                nome, perche = c["nome"], "owner"
            elif v.get("classe") == GENERICO:
                p = pr.get((fid, slot)) or {}
                pn = (p.get("proposta") or {}).get("nome")
                quasi_pura = (fid, slot) in dominanti and verificati.get((fid, slot))
                if (p.get("tipo") in ("mista", "fondo") or p.get("non_persona")) and not quasi_pura:
                    continue
                if not pn and not verificati.get((fid, slot)):
                    continue
                ver = verificati.get((fid, slot))
                if p.get("lane") == "AUTO" and not quasi_pura:
                    nome, perche = pn, "modello"
                elif ver:
                    nome, perche = (
                        ver,
                        "verifica",
                    )
                else:
                    let = ((letture.get(fid) or {}).get("voci") or {}).get(slot) or {}
                    if (let.get("tipo") in ("persona", "owner") and let.get("certezza") == "sicuro"
                            and C.norm(let.get("nome")) == C.norm(pn)):
                        nome, perche = pn, "lettore"
            if not nome or C.non_persona(nome) or C.norm(nome) == C.norm(etichetta):
                continue
            esclusi = {C.norm(x) for x in (c or {}).get("non_e_tutti") or []}
            esclusi |= {
                C.norm(x)
                for (f, _), w in conferme.items()
                if f == fid
                for x in w.get("non_c_era_tutti") or []
            }
            if C.norm(nome) in esclusi:
                continue
            righe.append({"slot": slot, "da": etichetta, "a": bello(nome), "perche": perche,
                          "minuti": round(v.get("minuti") or 0, 1)})

        per_nome = defaultdict(list)
        for x in righe:
            per_nome[C.norm(x["a"])].append(x)
        tieni = []
        for xs in per_nome.values():
            owner = [x for x in xs if x["perche"] == "owner"]
            tieni += owner if owner else (xs if len(xs) == 1 else [])

        gia = {
            C.norm(v.get("etichetta"))
            for v in r.get("voci") or []
            if v.get("classe") in ("nome", "owner")
        }
        tieni = [x for x in tieni if x["perche"] == "owner" or C.norm(x["a"]) not in gia]
        if tieni:
            out[fid] = sorted(tieni, key=lambda x: x["slot"])
    return out


def carica() -> dict[str, list[dict]]:
    return piano(
        _leggi("quadro.json", {}),
        (_leggi("proposte.json", {}) or {}).get("voci") or [],
        C.per_voce(p=QUADRO / "conferme-owner.jsonl"),
        _leggi("letture-cieche.json", {}),
        pl_verifica.nomi_verificati(),
        pl_verifica.dominanti_verificati(),
    )


def leggi_righe(p: Path | None = None) -> list[dict]:
    ""
    p = p or QUADRO / RIGHE
    if not p.exists():
        return []
    out = []
    for riga in p.read_text(encoding="utf-8").splitlines():
        if not riga.strip():
            continue
        try:
            v = json.loads(riga)
        except ValueError:
            continue
        if isinstance(v, dict) and v.get("file_id") and v.get("slot"):
            out.append(v)
    return out


def piano_righe(
    proposte: list[dict],
    conferme: dict,
    nome_titolare: str,
    verificati: dict | None = None,
    alias: dict | None = None,
    e_titolare: Callable[[str], bool] | None = None,
) -> dict[str, list[dict]]:
    ""

















    del e_titolare
    verificati = verificati or {}
    alias = alias or {}
    out: dict[str, list[dict]] = {}

    def normale(nome: str | None) -> str:
        n = C.norm(nome)
        return alias.get(n, n)

    titolare_n = normale(nome_titolare)
    for v in proposte:
        fid, slot = v.get("file_id"), v.get("slot")
        if not fid or not slot:
            continue
        c = conferme.get((fid, slot)) or {}
        if c.get("nome") or c.get("non_persona"):
            continue
        esclusi = {C.norm(x) for x in c.get("non_e_tutti") or []}
        esclusi |= {
            C.norm(x)
            for (f, _), w in conferme.items()
            if f == fid
            for x in w.get("non_c_era_tutti") or []
        }
        for r in v.get("righe") or []:
            chiave = r.get("nome")
            if not chiave:
                continue
            via = r.get("via")
            ver = verificati.get((fid, slot))
            if chiave == CHIAVE_TITOLARE:
                if not nome_titolare or via not in (VIA_TITOLARE, VIA_DOMINANTE):
                    continue
                if via == VIA_DOMINANTE and not (ver and normale(ver) == titolare_n):
                    continue
                nome = bello(nome_titolare)
            else:
                if not ver or via != VIA_DOMINANTE or normale(ver) != chiave:
                    continue
                nome = bello(ver)
            if C.non_persona(nome) or C.norm(nome) in esclusi:
                continue
            if C.norm(nome) == C.norm(r.get("speaker_ora")):
                continue
            out.setdefault(fid, []).append(
                {
                    "slot": slot,
                    "start_time": r.get("start"),
                    "end_time": r.get("end"),
                    "segment_uid": r.get("segment_uid"),
                    "speaker_ora": r.get("speaker_ora"),
                    "nome": nome,
                    "chiave": chiave,
                    "perche": via or "",
                    "regola": v.get("regola") or "",
                }
            )
    return out


def senza_le_voci_per_riga(
    p: dict[str, list[dict]], righe: dict[str, list[dict]]
) -> dict[str, list[dict]]:
    ""
    per_riga = {(fid, x["slot"]) for fid, xs in righe.items() for x in xs}
    out = {}
    for fid, xs in p.items():
        tieni = [x for x in xs if (fid, x["slot"]) not in per_riga]
        if tieni:
            out[fid] = tieni
    return out


def carica_righe() -> dict[str, list[dict]]:
    from tools import dati_propri


    nome = dati_propri.carica("sb_plaud", "NOME_OWNER", "")


    alias = dati_propri.carica("r4_voce", "LIB_ALIAS", {})
    return piano_righe(
        leggi_righe(),
        C.per_voce(p=QUADRO / "conferme-owner.jsonl"),
        nome,
        pl_verifica.nomi_verificati(),
        alias,
    )


def _rinnova_wt() -> None:
    from tools.plaud import pl_auth_refresh



    pl_auth_refresh.save_wt(
        pl_auth_refresh.refresh_wt(pl_auth_refresh.build_context(pl_auth_refresh.load_store_py()))[
            "found"
        ]
    )


def _per_slot(cambi: list[dict], righe: list[dict]) -> dict[str, dict]:
    ""


    per_chiave = {(r["slot"], r["start_time"], r["end_time"]): r for r in righe}
    out: dict[str, dict] = {}
    for c in cambi:
        r = per_chiave.get((c["slot"], c["start_time"], c["end_time"])) or {}
        s = out.setdefault(
            c["slot"],
            {
                "nome": r.get("chiave"),
                "perche": r.get("perche"),
                "regola": r.get("regola"),
                "righe": [],
            },
        )
        riga = {k: c.get(k) for k in ("start_time", "end_time", "segment_uid", "prima", "dopo")}
        if r.get("chiave") != s["nome"]:
            riga["nome"] = r.get("chiave")
        if r.get("perche") != s["perche"]:
            riga["perche"] = r.get("perche")
        s["righe"].append(riga)
    return out


def scrittura_nuova_fatta(storia: list) -> bool:
    ""


    fatte = {
        (w.get("file_id"), w.get("voce_ts"))
        for w in storia
        if isinstance(w, dict) and w.get("kind") == "esito" and w.get("esito") == "fatto"
    }
    return any(
        isinstance(w, dict)
        and w.get("kind") in ("rename", "segment_relabel")
        and "esito" in w
        and (w["esito"] == "fatto" or (w.get("file_id"), w.get("ts")) in fatte)
        for w in storia
    )


def scritture_nuove_fatte(storia: list) -> list[dict]:
    ""

    from tools.plaud import pl_write_history

    fatte = {
        (w.get("file_id"), w.get("voce_ts"))
        for w in storia
        if isinstance(w, dict) and w.get("kind") == "esito" and w.get("esito") == "fatto"
    }
    disfatte = pl_write_history.scritture_disfatte(storia)
    return [
        w
        for w in storia
        if isinstance(w, dict)
        and w.get("kind") in ("rename", "segment_relabel")
        and "esito" in w
        and (w["esito"] == "fatto" or (w.get("file_id"), w.get("ts")) in fatte)
        and (w.get("file_id"), w.get("ts")) not in disfatte
    ]



PRIMA, DA_RILEGGERE, APERTA = "prima", "da_rileggere", "aperta"


def stato_prima_scrittura(storia: list) -> tuple[str, dict | None]:
    ""







    from tools.plaud import pl_write_history

    fatte = scritture_nuove_fatte(storia)
    rilette = {
        (w.get("file_id"), w.get("voce_ts"))
        for w in storia
        if isinstance(w, dict) and w.get("kind") == pl_write_history.KIND_RILETTA
    }
    if any((w.get("file_id"), w.get("ts")) in rilette for w in fatte):
        return APERTA, None
    if fatte:
        return DA_RILEGGERE, fatte[0]
    return PRIMA, None


def comando_riletta(file_id: str) -> str:
    ""
    return f"uv run python tools/plaud/pl_scrivi.py --riletta {file_id}"




ASPETTA_PERSONA = F("aspetta una persona:", "waiting for a person:")


_MESI_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def nome_della_registrazione(file_id: str) -> str:
    ""


    try:
        regs = _leggi("quadro.json", {}).get("registrazioni") or []

    except (OSError, ValueError, AttributeError):
        regs = []
    r = next((x for x in regs if isinstance(x, dict) and x.get("id") == file_id), {})
    titolo = " ".join(str(r.get("titolo") or "").split())
    if titolo:
        return F("«{t}»", "“{t}”").format(t=titolo)
    giorno = str(r.get("inizio") or "")[:10].split("-")
    if len(giorno) == 3 and all(p.isdigit() for p in giorno) and 1 <= int(giorno[1]) <= 12:
        a, m, g = giorno
        return F("una registrazione del {g}/{m}/{a}", "a recording from {me} {g}, {a}").format(
            g=int(g), m=m, a=a, me=_MESI_EN[int(m) - 1]
        )
    return F("una registrazione", "a recording")


def riga_aspetta_persona(file_id: str) -> str:
    ""


    frase = F(
        "la prima scrittura dei nomi su Plaud, fatta su {reg}, va riletta su Plaud, e il giro dopo scrive le altre "
        "quando la rilettura è segnata con `{cmd}`",
        "the first write of names on Plaud, done on {reg}, needs a reread on Plaud, and the next run writes the "
        "others once the reread is marked with `{cmd}`",
    ).format(reg=nome_della_registrazione(file_id), cmd=comando_riletta(file_id))
    return f"{ASPETTA_PERSONA} {frase}"


def riga_in_attesa(storia: list | None = None) -> str | None:
    ""

    from tools.plaud import pl_write_history

    regola, w = stato_prima_scrittura(pl_write_history.load_history() if storia is None else storia)
    if regola != DA_RILEGGERE or not w:
        return None
    return riga_aspetta_persona(str(w.get("file_id") or ""))


def segna_riletta(file_id: str) -> tuple[int, str]:
    ""


    from tools.plaud import pl_write_history

    storia = pl_write_history.load_history()
    fatte = [w for w in scritture_nuove_fatte(storia) if w.get("file_id") == file_id]
    if not fatte:
        return 1, (
            f"Su {file_id} non c'è una scrittura col codice di oggi finita «fatto» e non disfatta: niente da segnare "
            "come riletto. Il giro resta com'è."
        )
    w = fatte[-1]
    gia = any(
        isinstance(v, dict)
        and v.get("kind") == pl_write_history.KIND_RILETTA
        and v.get("file_id") == file_id
        and v.get("voce_ts") == w.get("ts")
        for v in storia
    )
    if gia:
        return 0, f"The write of {w.get('ts')} on {file_id} is already marked as reread."
    pl_write_history.record_riletta(file_id, w["ts"])
    return 0, (
        f"Segnata come riletta la scrittura del {w.get('ts')} su {file_id}: il prossimo giro scrive tutte le "
        "registrazioni."
    )


def righe_scritte_per_riga(storia: list) -> dict[tuple, tuple]:
    ""


    from tools.plaud import pl_write_history

    disfatte = pl_write_history.scritture_disfatte(storia)
    out: dict[tuple, list] = defaultdict(list)
    for w in storia:
        if not isinstance(w, dict) or w.get("kind") != "segment_relabel":
            continue
        if (w.get("file_id"), w.get("ts")) in disfatte:
            continue
        per_slot = w.get("righe_per_slot")
        if not isinstance(per_slot, dict):
            continue
        for slot, blocco in per_slot.items():
            for r in (blocco.get("righe") or []) if isinstance(blocco, dict) else []:
                if isinstance(r, dict):
                    out[(w.get("file_id"), slot)].append((r.get("start_time"), r.get("end_time")))
    return {k: tuple(v) for k, v in out.items()}


def scrivi(
    p: dict[str, list[dict]], massimo: int | None = None, righe: dict[str, list[dict]] | None = None
) -> dict:
    ""











    from tools.plaud import pl_write, pl_write_history

    storia = pl_write_history.load_history()
    regola, da_rileggere = stato_prima_scrittura(storia)
    prima_volta = regola == PRIMA
    escluse = righe_scritte_per_riga(storia)
    if righe is not None:
        p = senza_le_voci_per_riga(p, righe)
    righe = righe or {}
    fatte, voci, niente, errore, n_righe, fermate, con_avviso = 0, 0, 0, None, 0, 0, 0

    fermo: tuple[str, str] | None = None
    fids = sorted(set(p) | set(righe))
    if regola == DA_RILEGGERE and fids:
        fid_r = (da_rileggere or {}).get("file_id") or ""
        print(
            f"La prima scrittura col codice di oggi (registrazione {fid_r}, scritta il {(da_rileggere or {}).get('ts')})"
            " non è ancora segnata come riletta: non scrivo altro. Rileggila su Plaud, poi dai "
            f"`{comando_riletta(fid_r)}` e il giro dopo scrive le altre.",
            flush=True,
        )

        print(riga_aspetta_persona(fid_r), flush=True)
        return {
            "registrazioni_scritte": 0,
            "voci_scritte": 0,
            "senza_slot_su_plaud": 0,
            "errore": None,
            "con_avviso": 0,
            "da_rileggere": fid_r,
            "in_attesa_della_rilettura": True,
        }
    _rinnova_wt()
    titoli = {
        r["id"]: r.get("titolo") for r in (_leggi("quadro.json", {}).get("registrazioni") or [])
    }
    scritte: list[str] = []
    if prima_volta and fids:
        massimo = 1 if massimo is None else min(massimo, 1)
        print(
            "Prima scrittura col codice di oggi: scrivo una registrazione sola. La rilegge una persona su Plaud; il giro"
            " intero parte solo dopo `pl_scrivi.py --riletta <registrazione>`.",
            flush=True,
        )
    for i, fid in enumerate(fids):
        if massimo is not None and fatte >= massimo:
            break
        scritta = False
        for corsia in ("voce", "righe"):
            xs = (p if corsia == "voce" else righe).get(fid)
            if not xs:
                continue
            stato: dict = {}
            if corsia == "voce":
                ops = [
                    pl_write.RenameOp(
                        speaker_id=x["slot"],
                        new_name=x["a"],
                        etichetta_prima=x["da"],
                        righe_escluse=escluse.get((fid, x["slot"]), ()),
                    )
                    for x in xs
                ]

                def prima(info, xs=xs, stato=stato):
                    e = pl_write_history.record_write(
                        fid,
                        {
                            x["slot"]: {"old": x["da"], "new": x["a"], "perche": x["perche"]}
                            for x in xs
                        },
                        info["fonti"],
                        note_title=titoli.get(fid),
                        copia_grezzo=info.get("copia_grezzo"),
                        copia_rifinito=info.get("copia_rifinito"),
                        esito="in_corso",
                    )
                    stato["ts"] = e["ts"]

                def esegui(prima=prima, ops=ops):
                    return pl_write.do_apply_both(fid, ops, apply=True, prima=prima)
            else:

                def prima(info, xs=xs, stato=stato):
                    e = pl_write_history.record_rows(
                        fid,
                        _per_slot(info.get("cambi") or [], xs),
                        info["fonti"],
                        copia_grezzo=info.get("copia_grezzo"),
                        copia_rifinito=info.get("copia_rifinito"),
                    )
                    stato["ts"] = e["ts"]
                    stato["n"] = len(info.get("cambi") or [])

                def esegui(prima=prima, xs=xs):
                    piano = [
                        {
                            k: x[k]
                            for k in (
                                "slot",
                                "start_time",
                                "end_time",
                                "segment_uid",
                                "speaker_ora",
                                "nome",
                            )
                        }
                        for x in xs
                    ]
                    return pl_write.do_relabel_rows(fid, piano, apply=True, prima=prima)

            try:
                fatto = esegui() or {}
            except pl_write.RigheNonValide as e:


                if "ts" in stato:
                    pl_write_history.record_esito(
                        fid, stato["ts"], "errore", dettaglio=str(e)[:300]
                    )
                fermate += 1
                print(
                    f"{fid[:8]} line by line: plan that doesn't hold on Plaud, skipped ({str(e)[:200]})",
                    flush=True,
                )
                continue
            except pl_write.WriteError as e:
                if "ts" in stato:
                    pl_write_history.record_esito(
                        fid, stato["ts"], "errore", dettaglio=str(e)[:300]
                    )
                if "abort-zero-match" in str(e) and "ts" not in stato:
                    niente += 1

                    if corsia == "voce" and "scritte per riga" in str(e):
                        print(
                            f"{fid[:8]} niente da rinominare: voci tutte scritte per riga, lasciate",
                            flush=True,
                        )
                    elif corsia == "voce":
                        print(
                            f"{fid[:8]} without a slot on Plaud: "
                            + ", ".join(f"{x['slot']} (da «{x['da']}»)" for x in xs),
                            flush=True,
                        )
                    else:
                        print(f"{fid[:8]} line by line: nothing to change on Plaud", flush=True)
                    continue
                errore = f"{fid[:8]}: {e}"
                fermo = pl_write.plaud_fermo(e)
                break
            except Exception as e:  # noqa: BLE001 - the network dropping after the history: outcome and a clean end
                detto = f"{type(e).__name__}: {e}"
                if "ts" in stato:
                    pl_write_history.record_esito(fid, stato["ts"], "errore", dettaglio=detto[:300])
                errore = f"{fid[:8]}: {detto}"
                fermo = pl_write.plaud_fermo(e)
                break
            avviso = (
                pl_write.avvisi_in_parole(fatto.get("avvisi") or {})
                if isinstance(fatto, dict)
                else ""
            )
            pl_write_history.record_esito(
                fid, stato["ts"], "fatto", dettaglio=f"avviso: {avviso}" if avviso else None
            )
            if avviso:
                con_avviso += 1
                print(f"{fid[:8]} avviso: {avviso}", flush=True)
            scritta = True
            if corsia == "voce":
                voci += len(xs)
                print(
                    f"{fid[:8]} "
                    + ", ".join(f"{x['slot']} → {x['a']} ({x['perche']})" for x in xs),
                    flush=True,
                )
            else:
                n_righe += stato.get("n", 0)
                print(f"{fid[:8]} line by line: {stato.get('n', 0)} lines", flush=True)
        if errore:
            break
        if not scritta:
            continue
        fatte += 1
        scritte.append(fid)
        if i < len(fids) - 1:
            time.sleep(PAUSA)
    esito = {
        "registrazioni_scritte": fatte,
        "voci_scritte": voci,
        "senza_slot_su_plaud": niente,
        "errore": errore,
        "con_avviso": con_avviso,
    }
    if fermo:
        esito["plaud_non_risponde"] = list(fermo)
    if prima_volta and fids:
        esito["prima_scrittura"] = True
        if scritte and not errore:
            esito["da_rileggere"] = scritte[0]
            print(
                f"To reread on Plaud: the recording {scritte[0]}. When you've reread it, "
                f"`{comando_riletta(scritte[0])}` opens the full run.",
                flush=True,
            )

            print(riga_aspetta_persona(scritte[0]), flush=True)
    if righe:
        esito["righe_scritte"] = n_righe
        esito["righe_fermate"] = fermate
    return esito


def riassunto(p: dict[str, list[dict]], righe: dict[str, list[dict]] | None = None) -> dict:
    xs = [x for v in p.values() for x in v]
    out = {
        "registrazioni": len(p),
        "voci": len(xs),
        "perche": dict(Counter(x["perche"] for x in xs)),
        "minuti": round(sum(x["minuti"] for x in xs)),
    }
    if righe is not None:
        rr = [x for v in righe.values() for x in v]
        out["per_riga"] = {
            "registrazioni": len(righe),
            "voci": len({(fid, x["slot"]) for fid, v in righe.items() for x in v}),
            "righe": len(rr),
            "perche": dict(Counter(x["perche"] for x in rr)),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "Speaker names written on Plaud too, as part of the run.",
        )
    )
    ap.add_argument("--applica", action="store_true", help="scrive davvero su Plaud")
    ap.add_argument("--massimo", type=int, help="at most this many recordings in this round")
    ap.add_argument("--mostra", type=int, default=0, help="prints the first N rows of the plan")
    ap.add_argument(
        "--righe",
        action="store_true",
        help="also the line-by-line names from the overview's line-by-line proposals (off in the run)",
    )
    ap.add_argument(
        "--riletta",
        metavar="FILE_ID",
        help="says that the first write on this recording was reread on Plaud: opens the full run",
    )
    ap.add_argument("--dalla-catena", action="store_true",
                    help="launched by the Plaud run in the chain: if Plaud doesn't answer it says so in one line and exits "
                         "75 (the write is redone at the next run)")
    a = ap.parse_args(argv)
    if a.riletta:
        codice, frase = segna_riletta(a.riletta)
        print(frase)
        return codice
    p = carica()
    per_riga = carica_righe() if a.righe else None
    if per_riga is not None:
        p = senza_le_voci_per_riga(p, per_riga)
    print(json.dumps(riassunto(p, per_riga), ensure_ascii=False))
    for fid, righe in sorted(p.items())[: a.mostra]:
        for x in righe:
            print(
                f"  {fid[:8]} {x['slot']:<14} {x['da']!r} → {x['a']!r} ({x['perche']}, {x['minuti']} min)"
            )
    if not a.applica:
        return 0
    from tools.plaud import pl_write

    try:
        esito = scrivi(p, a.massimo, per_riga)


    except Exception as e:
        fermo = pl_write.plaud_fermo(e) if a.dalla_catena else None
        if fermo is None:
            raise
        print(json.dumps({"errore": f"{type(e).__name__}: {e}"[:300], "plaud_non_risponde": list(fermo)},
                         ensure_ascii=False))
        print(pl_write.riga_plaud_fermo(*fermo), flush=True)
        return pl_write.USCITA_PLAUD_FERMO
    print(json.dumps(esito, ensure_ascii=False))


    if a.dalla_catena and esito["errore"] and esito.get("plaud_non_risponde"):
        print(pl_write.riga_plaud_fermo(*esito["plaud_non_risponde"]), flush=True)
        return pl_write.USCITA_PLAUD_FERMO
    return 1 if esito["errore"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
