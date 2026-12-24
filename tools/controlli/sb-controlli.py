#!/usr/bin/env python3
""










from __future__ import annotations

import argparse
import json
import signal
import sys
from datetime import datetime
from pathlib import Path



sys.path[0] = str(Path(__file__).resolve().parents[1])

import sorgenti  # noqa: E402
from controlli import giro as G  # noqa: E402
from controlli import stato  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F


DESCRIZIONE = F(
    "I controlli automatici delle fonti (SCELTE P5): un giro, lo stato, il tocco dell'app.",
    "The automatic checks of the sources: a round, the state, the app's tap.",
)


def stato_breve(adesso: datetime | None = None) -> dict:
    adesso = adesso or datetime.now()
    imp = G.impostazioni()
    schede = [stato.scheda(sid, imp, adesso) for sid in sorgenti.con_controllo()]
    return {
        "acceso": bool(imp.get("acceso")),
        "sveglia": stato.sveglia(schede, imp, adesso),
        "fonti": schede,
        "giri": G.ultimi_giri(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=DESCRIZIONE,
        epilog=(
            "Starts off: with controlli.acceso set to no (tools/impostazioni_pipeline.py) the giro and tocca verbs do nothing. "
            "Exits: 0 done (even when off), 1 something is wrong, 69 without network, 75 not now, 130 stopped."
        ),
    )
    sub = ap.add_subparsers(dest="verbo", required=True)
    _una = "only this source (id of the register, one of those with a check)"
    g = sub.add_parser(
        "giro",
        help="a round now, in this process: the sources whose turn it is, in a row, and the download of those with something new",
    )
    g.add_argument("--una", default=None, help=_una)
    g.add_argument(
        "--a-secco",
        action="store_true",
        help="asks each service whether there is something new and says so, without downloading and without writing the state",
    )
    g.add_argument("--json", action="store_true", help="the result of the round in JSON")
    s = sub.add_parser(
        "stato", help="the sources with a check, the alarm and the last rounds; read only"
    )
    s.add_argument("--json", action="store_true", help="lo stato in JSON")
    sub.add_parser(
        "tocca",
        help="what the app does: if it is a source's turn and nothing prevents it, starts a detached round",
    )
    la = sub.add_parser("lancia", help="a detached round under the keeper, if one is not already running")
    la.add_argument("--una", default=None, help=_una)

    for voce in sub._choices_actions:
        sub.choices[voce.dest].description = sub.choices[voce.dest].description or voce.help
    a = ap.parse_args(argv)
    if a.verbo == "giro":
        if a.una is not None and a.una not in sorgenti.con_controllo():
            ap.error(f"{a.una}: no check for this source")
        signal.signal(signal.SIGTERM, lambda _s, _f: (_ for _ in ()).throw(KeyboardInterrupt()))
        try:
            r = G.giro(una=a.una, a_secco=a.a_secco)
        except KeyboardInterrupt:
            return 130
        if a.json:
            print(json.dumps(r, ensure_ascii=False))
        else:
            if r.get("nota"):
                print(f"round not done: {r['nota']}")
            for f in r["fonti"]:
                print(
                    f"{f['fonte']}: {f['nota']} · nuovi {f['nuovi']} · scarico {f['rc_scarico']} · lettura {f['rc_lettura']}"
                )
        return int(r["rc"])
    if a.verbo == "stato":
        d = stato_breve()
        if a.json:
            print(json.dumps(d, ensure_ascii=False))
        else:
            print(f"controlli {'accesi' if d['acceso'] else 'spenti'} · sveglia {d['sveglia']}")
            for f in d["fonti"]:
                print(
                    f"{f['fonte']}: {f['stato']} · ultimo {f.get('ultimo_giro')} · prossimo {f.get('prossimo')}"
                )
        return 0
    if a.verbo == "tocca":
        print(json.dumps(G.tocca(), ensure_ascii=False))
        return 0
    if a.verbo == "lancia":
        print(json.dumps(G.lancia(una=a.una), ensure_ascii=False))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
