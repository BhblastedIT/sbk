""

































from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

QUI = Path(__file__).resolve().parent
RADICE = QUI.parents[2]
LINGUE = ("en", "it")
STATI = ("elenco", "vuoto")

FUSO = timezone(timedelta(hours=0))
ADESSO = datetime(2026, 12, 9, 9, 30, tzinfo=FUSO)
PRINCIPALE = "account-a"


if str(QUI.parent) not in sys.path:
    sys.path.insert(0, str(QUI.parent))
import sb_nome_app  # noqa: E402


FISSO = f"/private/tmp/{sb_nome_app.SIGLA.lower()}-banco-pagine"
INDIRIZZO = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")


ORGANIZZAZIONI = {
    "organizations": [
        {"slug": "org-a", "names": ["Org A"], "repos": []},
        {"slug": "org-b", "names": ["Org B"], "repos": []},
        {"slug": "org-c", "names": ["Org C"], "repos": ["org-c-sito"]},
    ]
}


DOMINIO = {"en": "example.invalid", "it": "esempio.invalid"}


NOMI_ACCOUNT = {"account": {PRINCIPALE: {"it": "Studio A", "en": "Studio A"}}}



_POSTI_SEMPRE = ("BASE", "REGISTRO", "ERRORI")
_POSTI_SE_CI_SONO = ("SNAPSHOT", "NOMI", "SCELTE", "NOMI_POSTI", "ORGANIZZAZIONI")


def _vietati(sb_pagine) -> list[str]:
    ""





    nomi = {Path.home().name}
    if hasattr(sb_pagine, "SNAPSHOT"):
        nomi.add(sb_pagine.ACCOUNT_PRINCIPALE)
    partenza = getattr(sb_pagine, "NOMI_PARTENZA", None) or {}
    nomi |= {
        n
        for slug, nomi_org in (partenza.get("organizzazioni") or {}).items()
        if slug != "personal"
        for n in [slug, *nomi_org.values()]
    }

    nomi |= {
        n
        for sigla, nomi_acct in (partenza.get("account") or {}).items()
        for n in [sigla, *nomi_acct.values()]
    }
    return sorted(n for n in nomi if n)


def _snapshot(lingua: str) -> dict:
    d = DOMINIO[lingua]
    return {
        "accounts": [
            {"id": "account-a", "email": f"account.a@{d}", "label": "Account A"},
            {"id": "account-b", "email": f"account.b@{d}", "label": "Account B"},
        ]
    }



PAGINE = (
    (
        "p01",
        "Price list with three tiers",
        "Listino con tre fasce",
        "The tiers and what changes on renewal",
        "Le fasce e cosa cambia al rinnovo",
        "account-a",
        0.1,
        "org-a/alpha",
        True,
        1,
    ),
    (
        "p02",
        "Comparison of four suppliers",
        "Confronto fra quattro fornitori",
        "Prices, times and quality",
        "Prezzi, tempi e qualità",
        "account-a",
        0.2,
        "org-a/alpha",
        True,
        1,
    ),
    (
        "p03",
        "January calendar",
        "Calendario di gennaio",
        "Twelve dates in four weeks",
        "Dodici date in quattro settimane",
        "account-a",
        1.0,
        "org-a/beta",
        True,
        2,
    ),
    (
        "p04",
        "Map of the partner shops",
        "Mappa dei negozi partner",
        "",
        "",
        "account-b",
        2.0,
        "org-b/gamma",
        False,
        3,
    ),
    (
        "p05",
        "November survey",
        "Sondaggio di novembre",
        "Answers split by city",
        "Risposte divise per città",
        "account-a",
        4.0,
        "org-b/delta",
        True,
        4,
    ),
    (
        "p06",
        "Frequent questions",
        "Domande frequenti",
        "The twenty most common, with answers",
        "Le venti più comuni, con le risposte",
        "account-a",
        4.1,
        "org-b/delta",
        True,
        4,
    ),
    (
        "p07",
        "New site draft, product page",
        "Bozza del sito nuovo, pagina prodotti",
        "The grid and the product card",
        "La griglia e la scheda",
        "account-a",
        9.0,
        "org-c/epsilon",
        True,
        5,
    ),
    (
        "p08",
        "Seasonal newsletter",
        "Newsletter di stagione",
        "",
        "",
        None,
        12.0,
        "org-c/zeta",
        True,
        6,
    ),
    (
        "p09",
        "Quarter expenses",
        "Spese del trimestre",
        "Bills and maintenance",
        "Bollette e manutenzione",
        "account-a",
        15.0,
        "org-a/eta",
        True,
        7,
    ),
    (
        "p10",
        "Three spring routes",
        "Tre giri di primavera",
        "Five days each, with costs",
        "Cinque giorni l'uno, coi costi",
        "account-a",
        18.0,
        "org-a/theta",
        True,
        8,
    ),
    (
        "p11",
        "Account loan check",
        "Controllo del prestito di un account",
        "",
        "",
        "account-a",
        20.0,
        "passaggio",
        True,
        9,
    ),
    (
        "p12",
        "Loose session notes",
        "Appunti sparsi di una sessione",
        "Notes without a project",
        "Note senza progetto",
        "account-a",
        26.0,
        "passaggio",
        True,
        10,
    ),
    (
        "p13",
        "October sales",
        "Vendite di ottobre",
        "By product and channel",
        "Per prodotto e per canale",
        "account-a",
        40.0,
        "org-a/iota",
        True,
        11,
    ),
    (
        "p14",
        "Deck for a new partner",
        "Presentazione per un nuovo socio",
        "Twelve views on history and numbers",
        "Dodici viste su storia e numeri",
        "account-b",
        70.0,
        "org-b/kappa",
        False,
        12,
    ),
    (
        "p15",
        "Warehouse stock",
        "Inventario del magazzino",
        "",
        "",
        "account-a",
        120.0,
        "org-c/lambda",
        True,
        13,
    ),
)

SCELTE = {
    "p13": {"fissata": True, "tag": ["Tag A"]},
    "p01": {"tag": ["Tag A", "Tag B", "Tag C"]},
    "p05": {"tag": ["Tag A"]},
    "p07": {"tag": ["Tag B"]},
    "p12": {"nascosta": True},
    "p08": {"nascosta": True},
}


def _iso(d: datetime) -> str:
    return d.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sotto(percorso, radice: Path) -> None:
    if not Path(percorso).resolve().is_relative_to(radice.resolve()):
        raise SystemExit(f"stopped: {percorso} is not in the temporary folder {radice}")


def _registro(lingua: str) -> tuple[list[dict], dict[str, str]]:
    ""
    en = lingua == "en"
    righe, copie = [], {}
    for pid, t_en, t_it, d_en, d_it, acct, giorni, posto, copia, conv in PAGINE:
        quando = _iso(ADESSO - timedelta(days=giorni))
        titolo = t_en if en else t_it
        if posto == "passaggio":
            principale = f"/private/tmp/sessione-finta/{pid}.html"
        else:
            principale = f"/home/demo/.sbk-data/work/{posto}/{pid}.html"
        riga = {
            "id": pid,
            "url": f"https://claude.ai/artifact/finto-{pid}",
            "titolo": titolo,
            "descrizione": d_en if en else d_it,
            "account": acct,
            "certezza": "certo" if acct else "non_noto",
            "come": "letto dalla sessione nel momento della pubblicazione" if acct else "",
            "progetto": "prova" if pid == "p11" else "",
            "conversazione": f"{'Conversation' if en else 'Conversazione'} {conv}",
            "sessione": f"s{conv}",
            "ultima": quando,
            "prima": quando,
            "n_versioni": 1,
            "versioni": [
                {
                    "n": 1,
                    "vid": f"{pid}-1",
                    "quando": quando,
                    "sessione": f"s{conv}",
                    "cwd": None,
                    "principale": principale,
                    "files": {},
                }
            ],
            "solo_galleria": False,
            "prova": pid == "p11",
        }
        if copia:
            riga["copia"] = f"{pid}/pagina.html"
            copie[riga["copia"]] = (
                "<html><body style='font-family:sans-serif;padding:40px'>"
                f"<h1>{titolo}</h1><p>{riga['descrizione']}</p></body></html>"
            )
        righe.append(riga)
    return righe, copie


class _Orologio:
    ""

    def __init__(self, vero):
        fisso = ADESSO

        class _Fisso(vero.datetime):
            @classmethod
            def now(cls, tz=None):
                base = cls.fromtimestamp(fisso.timestamp(), fisso.tzinfo)
                return base.astimezone(tz) if tz else base.replace(tzinfo=None)

        self.datetime = _Fisso
        self._vero = vero

    def __getattr__(self, nome):
        return getattr(self._vero, nome)


def figlio(lingua: str, stato: str, radice: Path) -> int:
    base = radice / f"{stato}-{lingua}"
    pagine = base / "pagine"
    (pagine / "scelte").mkdir(parents=True)
    (base / "propri").mkdir()
    os.environ.update(
        {
            "SB_LINGUA": lingua,
            "TZ": "UTC",
            "SB_PAGINE_BASE": str(pagine),
            "SB_PAGINE_SCELTE": str(pagine / "scelte"),
            "SB_PAGINE_NOMI": str(base / "nomi-stato.json"),
            "SB_PAGINE_SNAPSHOT": str(base / "snapshot.json"),
            "SB_PAGINE_ORGANIZZAZIONI": str(base / "organizzazioni.json"),
            "SBK_DATA_ROOT": str(base / "dati"),
            "SBK_PRIVATE_DIR": str(base / "propri"),
        }
    )
    time.tzset()
    sys.path.insert(0, str(RADICE / "tools" / "secondbrain"))
    import datetime as _dt

    import sb_pagine

    _sotto(sb_pagine.__file__, RADICE)



    posti = {n: getattr(sb_pagine, n, "") for n in (*_POSTI_SEMPRE, *_POSTI_SE_CI_SONO)}
    mancano = [n for n in _POSTI_SEMPRE if not posti[n]]
    if mancano:
        raise SystemExit(f"stopped: the pages engine has no {', '.join(mancano)}")
    for p in posti.values():
        if p:
            _sotto(p, radice)

    finti = {
        "NOMI": "{}",
        "SNAPSHOT": json.dumps(_snapshot(lingua)),
        "ORGANIZZAZIONI": json.dumps(ORGANIZZAZIONI),



        "NOMI_POSTI": json.dumps(NOMI_ACCOUNT),
    }
    for nome, testo in finti.items():
        if posti[nome]:
            Path(posti[nome]).write_text(testo, encoding="utf-8")
    righe, copie = _registro(lingua) if stato == "elenco" else ([], {})
    Path(sb_pagine.REGISTRO).write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in righe), encoding="utf-8"
    )
    for nome, html in copie.items():
        copia = Path(sb_pagine.BASE) / nome
        _sotto(copia, radice)
        copia.parent.mkdir(parents=True, exist_ok=True)
        copia.write_text(html, encoding="utf-8")
    scelte = SCELTE if stato == "elenco" else {}
    quando = ADESSO.isoformat(timespec="seconds")
    if posti["SCELTE"]:
        Path(posti["SCELTE"]).write_text(
            json.dumps(
                {
                    "schema": 1,
                    "aggiornato": quando,
                    "pagine": {
                        k: {
                            **v,
                            **({"fissata_il": quando} if v.get("fissata") else {}),
                            **({"nascosta_il": quando} if v.get("nascosta") else {}),
                        }
                        for k, v in scelte.items()
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    un_ora_prima = (ADESSO - timedelta(hours=1)).timestamp()
    os.utime(sb_pagine.REGISTRO, (un_ora_prima, un_ora_prima))
    vietati = _vietati(sb_pagine)

    def niente_rilettura(*_a, **_k):
        raise SystemExit("stopped: the page reread would read the transcripts")

    sb_pagine.ricostruisci_in_sottofondo = niente_rilettura
    sb_pagine.ricostruisci = niente_rilettura
    sb_pagine.ACCOUNT_PRINCIPALE = PRINCIPALE
    sb_pagine.datetime = _Orologio(_dt)
    d = sb_pagine.per_app(rileggi=False)
    testo = json.dumps(d, ensure_ascii=False)
    for vero in {str(radice), str(radice.resolve())}:
        testo = testo.replace(vero + f"/{stato}-{lingua}", FISSO).replace(vero, FISSO)


    for nome in vietati:
        if nome != Path.home().name:
            testo = re.sub(rf"\b{re.escape(nome)}\b", "Account A", testo, flags=re.I)
    (radice / f"uscita-{stato}-{lingua}.json").write_text(
        json.dumps({"vietati": vietati, "dato": json.loads(testo)}, ensure_ascii=False),
        encoding="utf-8",
    )
    return 0


def controlla(testo: str, vietati: list[str]) -> list[str]:
    fuori = sorted({a for a in INDIRIZZO.findall(testo) if not a.endswith(".invalid")})
    if str(Path.home()) in testo:
        fuori.append("la casa")
    basso = testo.lower()
    return fuori + [v for v in vietati if v and re.search(rf"\b{re.escape(v.lower())}\b", basso)]


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--figlio":
        return figlio(sys.argv[2], sys.argv[3], Path(sys.argv[4]))
    uscita = Path(sys.argv[1]) if len(sys.argv) > 1 else QUI
    fatti: dict[str, dict] = {}
    errori = []
    with tempfile.TemporaryDirectory(prefix="banco-pagine-") as t:
        for stato in STATI:
            for lingua in LINGUE:
                r = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(Path(__file__).resolve()),
                        "--figlio",
                        lingua,
                        stato,
                        t,
                    ],
                    capture_output=True,
                    text=True,
                    timeout=600,
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                    check=False,
                )
                if r.returncode != 0:
                    print(r.stdout[-2000:], r.stderr[-3000:])
                    raise SystemExit(
                        f"the pages engine in {lingua} ({stato}) did not answer ({r.returncode})"
                    )
                risposta = json.loads(
                    (Path(t) / f"uscita-{stato}-{lingua}.json").read_text(encoding="utf-8")
                )
                nome = f"pagine-{stato}.{lingua}.json"
                d = risposta["dato"]
                resto = controlla(json.dumps(d, ensure_ascii=False), risposta["vietati"])
                if not d.get("ok"):
                    resto.append("ok falso")
                print(nome, "pagine", len(d.get("pagine") or []), "rimasti:", resto or "nessuno")
                if resto:
                    errori.append(nome)
                fatti[nome] = d
    if errori:
        print("nothing written: addresses or names are left in", ", ".join(errori))
        return 1
    uscita.mkdir(parents=True, exist_ok=True)
    for nome, d in fatti.items():
        (uscita / nome).write_text(
            json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
        )
    print("scritti", len(fatti), "file in", uscita)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
