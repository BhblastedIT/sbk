#!/usr/bin/env python3


""





















import argparse
import glob
import json
import os
import sys
from collections import Counter

STORE = os.path.expanduser("~/.sbk-data/knowledge/entities")

_TITOLARE = "the owner"


def non_provato(fact):
    src = fact.get("source") or {}
    return src.get("source_type") == "manual_input" and not src.get("evidence_quote")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", help="filtra per canonical_name (match parziale, case-insensitive)")
    ap.add_argument("--attributo", help="filtra per attributo (match parziale)")
    ap.add_argument(
        "--tipo", default="person", help="person, org, deal, commitment (default person)"
    )
    ap.add_argument("--max", type=int, default=40, help="quanti fatti stampare (default 40)")
    a = ap.parse_args()

    percorsi = sorted(glob.glob(f"{STORE}/{a.tipo}/*.json"))
    if not percorsi:
        sys.exit(f"no entity of type '{a.tipo}' in {STORE}")

    tot_fatti = tot_sospetti = 0
    trovati = []
    for p in percorsi:
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        nome = d.get("canonical_name", "")
        if a.nome and a.nome.lower() not in nome.lower():
            continue
        fatti = d.get("facts") or []
        tot_fatti += len(fatti)
        for f in fatti:
            if not non_provato(f):
                continue
            attr = f.get("attribute", "")
            if a.attributo and a.attributo.lower() not in attr.lower():
                continue
            tot_sospetti += 1
            trovati.append((nome, f, os.path.basename(p)))

    print(f"read {len(percorsi)} files of type '{a.tipo}' · {tot_fatti} facts")
    print(f"⚠️  {tot_sospetti} facts are manual_input WITHOUT evidence\n")
    if not trovati:
        print("no unproven fact with these filters.")
        return

    per_data = Counter(str(f.get("created_at", ""))[:16] for _, f, _ in trovati)
    print("when they were injected (blocks in a single instant are the signal):")
    for quando, n in per_data.most_common(8):
        print(f"  {n:5d}  {quando}")

    print(f"\nprimi {min(a.max, len(trovati))} fatti:\n")
    for nome, f, file_ in trovati[: a.max]:
        conf = f.get("confidence")
        print(f"[{f.get('fact_id', '')[:8]}] {nome} · {f.get('attribute', '')} · conf={conf}")
        print(f"    {str(f.get('value', ''))[:150]}")
        print(f"    file: {file_}")

    print("\n👉 A fact in here is NOT a fact: it is the opinion of whoever injected it,")
    print("   with the confidence of verified data. Check at the source before quoting it.")
    print(
        f"   ⛔ The cleanup is a mass mutation: dry-run, sample and OK from {_TITOLARE} before touching anything."
    )


if __name__ == "__main__":
    main()
