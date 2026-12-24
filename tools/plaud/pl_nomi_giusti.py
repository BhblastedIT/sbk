""

















from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402


_CARTELLA_TOOLS = str(Path(__file__).resolve().parents[1])
if _CARTELLA_TOOLS not in sys.path:
    sys.path.append(_CARTELLA_TOOLS)
import dati_propri  # noqa: E402

DATA = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
QUADRO = DATA / "plaud" / "quadro"
ORG = DATA / "knowledge" / "entities" / "organization"
USCITA = "nomi-giusti.json"





TIPO = "storpiatura"




def _casa() -> tuple[str, ...]:
    ""

    valore = dati_propri.carica("pl_nomi_giusti", "CASA", [], facoltativa=True)
    if not isinstance(valore, list | tuple):
        return ()
    return tuple(x for x in valore if isinstance(x, str) and x)


CASA: tuple[str, ...] = _casa()


def varianti() -> dict[str, str]:
    ""
    from tools import knowledge_aliases as KA

    return {v.get("forma") or k: v["canonical"] for k, v in sorted(KA.voci(TIPO).items())}


def scheda_kb(giusto: str, cartella: Path = ORG) -> str | None:
    ""
    trovate = []
    for f in sorted(cartella.glob("*.json")):
        try:
            n = json.loads(f.read_text(encoding="utf-8")).get("canonical_name") or ""
        except (OSError, ValueError):
            continue
        n = re.sub(r"\s*\(.*", "", n).strip().lower()
        if n == giusto.lower() or n.startswith(giusto.lower() + " "):
            trovate.append((not f.stem.startswith("organization_"), n != giusto.lower(), f.stem))
    return min(trovate)[2] if trovate else None


def aggiungi(visto: str, giusto: str, fonte: str, cartella: Path = ORG) -> str:
    ""
    from tools import knowledge_aliases as KA

    eid = scheda_kb(giusto, cartella)
    if not eid:
        raise SystemExit(
            f"«{giusto}» has no card among the KB organizations: first the card, then the misspelling"
        )
    KA.add(visto, giusto, eid, fonte, tipo=TIPO, forma=visto)
    return eid


def nomi_kb(cartella: Path = ORG) -> set[str]:
    ""
    out: set[str] = set()
    for f in cartella.glob("*.json"):
        try:
            n = json.loads(f.read_text(encoding="utf-8")).get("canonical_name") or ""
        except (OSError, ValueError):
            continue
        out.add(re.sub(r"\s*\(.*", "", n).strip().lower())
    return out


def documento(kb: set[str], viste: dict[str, str] | None = None) -> dict:
    viste = varianti() if viste is None else viste
    giuste = sorted(set(viste.values()))
    return {
        "come": "Misspellings seen in titles and topics, with the right form. Corrected only on screen, never Plaud's data.",
        "varianti": dict(sorted(viste.items())),

        "fuori_kb": [
            g
            for g in giuste
            if not any(n == g.lower() or n.startswith(g.lower() + " ") for n in kb)
        ],
    }


def correggi(testo: str | None, varianti: dict[str, str]) -> str:
    ""
    t = testo or ""
    for sbagliato, giusto in varianti.items():
        t = re.sub(rf"\b{re.escape(sbagliato)}\b", giusto, t, flags=re.IGNORECASE)
    return t


def _distanza(a: str, b: str) -> int:
    a, b = a.lower(), b.lower()
    d = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, cb in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (ca != cb))
    return d[-1]


def candidati(testi: list[str], viste: dict[str, str] | None = None) -> list[tuple[str, str, int]]:
    ""
    note = {k.lower() for k in (varianti() if viste is None else viste)}
    c: Counter = Counter()
    for t in testi:
        for w in re.findall(r"\b[A-Z][A-Za-z]{4,}\b", t or ""):
            if w.lower() in note or w in CASA:
                continue
            for m in CASA:
                if 0 < _distanza(w, m) <= (1 if len(m) <= 6 else 2):
                    c[(w, m)] += 1
    return [(w, m, n) for (w, m), n in c.most_common()]


def _testi() -> list[str]:
    q = json.loads((QUADRO / "quadro.json").read_text(encoding="utf-8"))
    out = [r.get("titolo") or "" for r in q.get("registrazioni") or []]
    try:
        out += [
            t.get("tema") or ""
            for t in json.loads((QUADRO / "temi.json").read_text(encoding="utf-8")).get("temi")
            or []
        ]
    except (OSError, ValueError):
        pass
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "Names spelled right in recording titles and topics, checked against the knowledge base.",
        )
    )
    ap.add_argument(
        "--candidati", action="store_true", help="the new misspellings to look at, does not write"
    )
    ap.add_argument(
        "--aggiungi",
        nargs=2,
        metavar=("VISTA", "GIUSTA"),
        help="puts a reviewed misspelling in the KB",
    )
    ap.add_argument("--fonte", default="", help="with --aggiungi: where it was seen")
    a = ap.parse_args(argv)
    if a.aggiungi:
        eid = aggiungi(
            a.aggiungi[0],
            a.aggiungi[1],
            a.fonte
            or F(
                "storpiatura vista nei titoli e nei temi Plaud",
                "misspelling seen in Plaud titles and topics",
            ),
        )
        print(f"in the KB: «{a.aggiungi[0]}» → {a.aggiungi[1]} ({eid})")
        return 0
    if a.candidati:
        for w, m, n in candidati(_testi()):
            print(F(f"{n:4}  {w:20} forse {m}", f"{n:4}  {w:20} maybe {m}"))
        return 0
    doc = documento(nomi_kb())
    dest = QUADRO / USCITA
    tmp = dest.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(dest)
    print(
        F(
            f"pl_nomi_giusti: {len(doc['varianti'])} storpiature; fuori dalla base di conoscenza {doc['fuori_kb'] or 'nessuno'}",
            f"pl_nomi_giusti: {len(doc['varianti'])} misspellings; outside the knowledge base {doc['fuori_kb'] or 'none'}",
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
