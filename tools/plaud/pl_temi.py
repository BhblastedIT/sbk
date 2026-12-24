""





















from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import titolare  # noqa: E402

DATA = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
QUADRO = DATA / "plaud" / "quadro"

LOTTI = DATA / "work" / "sbk" / "plaud-speaker"
USCITA = "temi.json"
STATO = "not verified"


class SorgenteMancante(Exception):
    ""


def _json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _tema(lettura) -> str:
    t = lettura.get("dove_e_cosa") if isinstance(lettura, dict) else None
    return " ".join(t.split()) if isinstance(t, str) else ""


def _ordine(p: Path) -> tuple[int, str]:
    return (len(p.parts), str(p))


def letture_sparse(cartella: Path) -> tuple[dict[str, list[tuple[Path, dict]]], list[str]]:
    ""

    per_id: dict[str, list[tuple[Path, dict]]] = {}
    illeggibili: list[str] = []
    for p in sorted(cartella.rglob("letture/*.json"), key=_ordine):
        if any(x.endswith("-lavoro") for x in p.relative_to(cartella).parts):
            continue
        try:
            o = _json(p)
        except (OSError, ValueError):
            illeggibili.append(str(p))
            continue
        if isinstance(o, dict) and isinstance(o.get("id"), str):
            per_id.setdefault(o["id"], []).append((p, o))
    return per_id, illeggibili


def raccogli(quadro: dict, unite: dict, cartella: Path) -> dict:
    ""
    regs = {r["id"]: r for r in quadro.get("registrazioni") or []}
    sparse, illeggibili = letture_sparse(cartella)
    scelte: dict[str, tuple[Path, dict]] = {}
    mancanti: list[str] = []
    senza: list[str] = []
    for fid, riga in unite.items():
        sorgente = (riga or {}).get("sorgente") if isinstance(riga, dict) else None
        if not sorgente:
            mancanti.append(f"{fid}: no source")
            continue
        p = Path(sorgente)
        p = p if p.is_absolute() else DATA / p
        try:
            o = _json(p)
        except (OSError, ValueError):
            mancanti.append(f"{fid}: {p}")
            continue
        if isinstance(o, dict) and o.get("id") not in (None, fid):
            mancanti.append(f"{fid}: {p} talks about {o.get('id')}")
        elif _tema(o):
            scelte[fid] = (p, o)
        else:
            senza.append(fid)
    if mancanti:
        raise SorgenteMancante("; ".join(sorted(mancanti)))
    fuori_quadro: list[str] = []
    for fid, trovate in sparse.items():
        if fid in scelte:
            continue
        con_tema = [x for x in trovate if _tema(x[1])]
        if not con_tema:
            if fid not in senza and fid in regs:
                senza.append(fid)
        elif fid not in regs and fid not in unite:
            fuori_quadro.append(fid)
        else:
            scelte[fid] = con_tema[0]
            if fid in senza:
                senza.remove(fid)
    temi = []
    for fid, (p, o) in scelte.items():
        r = regs.get(fid) or {}
        temi.append(
            {
                "id": fid,
                "data": r.get("data") or "",
                "titolo": r.get("titolo") or "",
                "minuti": r.get("durata_min"),
                "tema": _tema(o),
                "persone": [x for x in o.get("persone_presenti") or [] if isinstance(x, str) and x],
                "fuori_kb": (not r.get("fatti_kb")) if r else None,
                "unita": fid in unite,
                "sorgente": str(p),
                "stato": STATO,
            }
        )
    temi.sort(key=lambda t: (t["data"], t["id"]))
    return {
        "come": "Una riga per registrazione letta. Il tema e le persone li ha scritti il lettore del lotto e nessuno li ha "
        f"confermati. Niente da qui entra nella base di conoscenza finché {titolare.T.it.nome} non decide.",
        "totali": {
            "temi": len(temi),
            "fuori_kb": sum(1 for t in temi if t["fuori_kb"]),
            "minuti_fuori_kb": round(sum(t["minuti"] or 0 for t in temi if t["fuori_kb"])),
            "da_letture_unite": sum(1 for t in temi if t["unita"]),
            "lette_senza_tema": len(senza),
        },
        "lette_senza_tema": sorted(senza),
        "fuori_dal_quadro": sorted(fuori_quadro),
        "illeggibili": illeggibili,
        "temi": temi,
    }


def scrivi(dati: dict, dove: Path) -> bool:
    ""
    testo = json.dumps(dati, ensure_ascii=False, indent=1) + "\n"
    if dove.exists() and dove.read_text(encoding="utf-8") == testo:
        return False
    tmp = dove.with_name(dove.name + f".tmp{os.getpid()}")
    tmp.write_text(testo, encoding="utf-8")
    os.replace(tmp, dove)
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="The topics of the read recordings, in temi.json")
    ap.add_argument("--prova", action="store_true", help="prints the counts and does not write")
    a = ap.parse_args(argv)
    try:
        dati = raccogli(_json(QUADRO / "quadro.json"), _json(QUADRO / "letture-cieche.json"), LOTTI)
    except SorgenteMancante as e:
        print(f"Writing nothing, these merged readings do not open: {e}", file=sys.stderr)
        return 1
    t = dati["totali"]
    print(
        f"{t['temi']} topics, {t['da_letture_unite']} from merged readings, {t['fuori_kb']} outside the knowledge base "
        f"({t['minuti_fuori_kb']} minutes), {t['lette_senza_tema']} read without a topic"
    )
    for nome in ("fuori_dal_quadro", "illeggibili"):
        if dati[nome]:
            print(f"{nome}: {len(dati[nome])}: {', '.join(dati[nome][:5])}")
    if a.prova:
        return 0
    dove = QUADRO / USCITA
    print(("scritto " if scrivi(dati, dove) else "already the same ") + str(dove))
    return 0


if __name__ == "__main__":
    sys.exit(main())
