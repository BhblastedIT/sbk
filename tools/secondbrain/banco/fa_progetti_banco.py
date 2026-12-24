""


















from __future__ import annotations

import itertools
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

QUI = Path(__file__).resolve().parent
CODICE = QUI.parent
LINGUE = ("en", "it")
ADESSO = "2026-12-09T09:30:00+00:00"


if str(CODICE) not in sys.path:
    sys.path.insert(0, str(CODICE))
import sb_nome_app  # noqa: E402

FISSO = f"/private/tmp/{sb_nome_app.SIGLA.lower()}-banco-progetti"


def _detta(frase: str, giorno: str = "2026-12-08") -> str:
    ""




    return f"«{frase}» la persona, {giorno}"


def _lavoro(T: Path, org: str, prog: str, cosa: str) -> str:
    p = T / ".sbk-data" / "work" / org / prog / f"2026-12-01-{cosa}"
    p.mkdir(parents=True, exist_ok=True)
    return str(p)


def _sessioni(T: Path, cartelle: dict) -> list[dict]:
    ""


    return [
        {
            "sid": "aaaa0001-0000-0000-0000-000000000001",
            "nome": "Sito nuovo, testi",
            "viva": True,
            "stato": "idle",
            "chiavi": [
                "sessione:aaaa0001-0000-0000-0000-000000000001",
                f"cartella:{cartelle['sito']}",
            ],
            "turno": {
                "quando": "2026-12-09T08:40:00+00:00",
                "testo": "I've prepared the two versions of the pricing page. Which one do you keep?",
                "fine": True,
            },
            "ultimo_umano": "2026-12-08T18:10:00+00:00",
            "ultima": "2026-12-09T08:40:00+00:00",
            "prima": "2026-12-05T10:00:00+00:00",
        },
        {
            "sid": "aaaa0002-0000-0000-0000-000000000002",
            "nome": "Magazzino, import",
            "viva": True,
            "stato": "busy",
            "stato_dal": "2026-12-09T09:10:00+00:00",
            "chiavi": [
                "sessione:aaaa0002-0000-0000-0000-000000000002",
                f"cartella:{cartelle['magazzino']}",
            ],
            "turno": None,
            "ultimo_umano": "2026-12-09T09:05:00+00:00",
            "ultima": "2026-12-09T09:25:00+00:00",
            "prima": "2026-12-07T09:00:00+00:00",
        },
        {
            "sid": "aaaa0003-0000-0000-0000-000000000003",
            "nome": "Piattaforma, base",
            "viva": False,
            "stato": "chiusa",
            "chiavi": [
                "sessione:aaaa0003-0000-0000-0000-000000000003",
                f"cartella:{cartelle['base']}",
            ],
            "turno": None,
            "ultimo_umano": "2026-12-06T11:00:00+00:00",
            "ultima": "2026-12-06T12:30:00+00:00",
            "prima": "2026-12-04T09:00:00+00:00",
        },
        {


            "sid": "aaaa0004-0000-0000-0000-000000000004",
            "nome": None,
            "viva": True,
            "stato": "idle",
            "chiavi": [
                "sessione:aaaa0004-0000-0000-0000-000000000004",
                f"cartella:{cartelle['accessi']}",
            ],
            "turno": {
                "quando": "2026-12-09T07:50:00+00:00",
                "testo": "Email sign-in works on the test. Shall I turn it on for everyone?",
                "fine": True,
            },
            "ultimo_umano": "2026-12-08T16:00:00+00:00",
            "ultima": "2026-12-09T07:50:00+00:00",
            "prima": "2026-12-08T15:00:00+00:00",
        },
        {


            "sid": "aaaa0005-0000-0000-0000-000000000005",
            "nome": "Shared folder",
            "viva": True,
            "stato": "idle",
            "chiavi": [
                "sessione:aaaa0005-0000-0000-0000-000000000005",
                f"cartella:{cartelle['sciolta']}",
            ],
            "turno": {
                "quando": "2026-12-09T09:05:00+00:00",
                "testo": "I've tidied up the files in the shared folder. Which name do we keep for the contracts folder?",
                "fine": True,
            },
            "ultimo_umano": "2026-12-08T19:00:00+00:00",
            "ultima": "2026-12-09T09:05:00+00:00",
            "prima": "2026-12-08T18:30:00+00:00",
        },
        {


            "sid": "aaaa0006-0000-0000-0000-000000000006",
            "nome": "A private session",
            "viva": True,
            "stato": "idle",
            "chiavi": [
                "sessione:aaaa0006-0000-0000-0000-000000000006",
                f"cartella:{cartelle['riservata-1']}",
                f"cartella:{cartelle['riservata-2']}",
            ],
            "turno": {
                "quando": "2026-12-09T08:50:00+00:00",
                "testo": "I've read the two drafts. Which of the two do I send?",
                "fine": True,
            },
            "ultimo_umano": "2026-12-08T19:00:00+00:00",
            "ultima": "2026-12-09T08:50:00+00:00",
            "prima": "2026-12-08T18:30:00+00:00",
        },
    ]


def registro(SP, T: Path) -> dict:
    ""
    li = "2026-12-08T17:00:00+00:00"
    cartelle = {
        "sito": _lavoro(T, "org-a", "sito", "sito-nuovo"),
        "magazzino": _lavoro(T, "org-a", "magazzino", "import"),
        "base": _lavoro(T, "org-b", "piattaforma", "base"),
        "accessi": _lavoro(T, "org-b", "piattaforma", "accessi"),

        "sciolta": _lavoro(T, "org-c", "varie", "cartella-condivisa"),

        "riservata-1": _lavoro(T, "org-d", "uno", "riservata"),
        "riservata-2": _lavoro(T, "org-e", "due", "riservata"),
    }
    ids = {}

    def nasce(nome, padre=None, area=None, cartella=None):
        pid = SP.cmd_nasce(nome, padre, [], "la persona")["id"]
        if area:
            SP.cmd_dice(pid, "area", json.dumps(area), "banco", None, "la persona")
        if cartella:
            SP.cmd_lega(pid, f"cartella:{cartella}", False, False, "la persona")
        ids[nome] = pid
        return pid

    def leggi(pid, campo, valore):
        SP.cmd_leggi(pid, campo, json.dumps(valore, ensure_ascii=False), ["banco"], li, "agente")

    sito = nasce("Sito nuovo", area="Org A", cartella=cartelle["sito"])
    SP.cmd_dice(
        sito,
        "dove_si_arriva",
        json.dumps("The new site online, bringing in real requests every week."),

        _detta("the new site online"),
        None,
        "la persona",
    )
    leggi(sito, "fase", "in corso")
    leggi(
        sito,
        "tappe",
        [
            {"nome": "Page copy", "peso": "grande", "quota": "1", "stato": "fatta"},
            {"nome": "Pricing page", "peso": "media", "quota": "1/2", "stato": "in corso"},
            {"nome": "Request form", "peso": "media", "quota": "0", "stato": "da fare"},
            {
                "nome": "Your go-ahead to go live",
                "peso": "piccola",
                "quota": "0",
                "stato": "da fare",
            },
        ],
    )
    leggi(
        sito,
        "scopo",
        {"testo": "A site that explains what we do and brings in requests.", "parole_owner": []},
    )
    leggi(
        sito,
        "output_atteso",
        [
            {"cosa": "Dodici pagine online"},
            {"cosa": "A request form that lands in the inbox"},

            {"cosa": "The pricing page in two versions"},
            {"cosa": "The studio photos"},
        ],
    )

    leggi(
        sito,
        "obiettivo",
        {
            "testo": "The site online with the twelve pages and the form bringing in at least one request a week.",
            "proposto": True,
        },
    )
    leggi(
        sito,
        "quando_chiuso",
        {
            "criteri": [
                {
                    "testo": "The twelve pages are online",
                    "prova": "the address opens",
                    "chi_accetta": "Persona A",
                },
                {
                    "testo": "The first request arrives in the inbox from the form",
                    "prova": "la mail",
                    "chi_accetta": "Persona A",
                },
            ],
            "proposto": True,
        },
    )
    leggi(
        sito,
        "persone",
        {
            "sponsor": "Persona A",
            "chi_decide": "Persona A",
            "chi_gestisce": ["sessione «Sito nuovo, testi»"],
        },
    )
    leggi(
        sito,
        "rischi",
        [{"rischio": "Copy not ready in time", "strada": "start with the main pages"}],
    )
    leggi(
        sito,
        "analisi",
        {
            "fatta": True,
            "domande": [{"domanda": f"domanda {i}", "risposta": True} for i in range(1, 9)],
        },
    )

    mag = nasce("Warehouse app", area="Org A", cartella=cartelle["magazzino"])
    leggi(mag, "fase", "in corso")
    leggi(
        mag,
        "tappe",
        [
            {
                "nome": "Item import",
                "peso": "grande",
                "quota": "1/2",
                "stato": "in corso",
            },
            {"nome": "Etichette", "peso": "piccola", "quota": "0", "stato": "da fare"},
        ],
    )

    piano = nasce("Piano commerciale", area="Org B")
    leggi(piano, "fase", "analisi iniziale")
    leggi(piano, "modo", "alla scoperta")
    leggi(
        piano,
        "analisi",
        {
            "fatta": False,
            "domande": [{"domanda": f"domanda {i}", "risposta": i <= 5} for i in range(1, 9)],
        },
    )

    pf = nasce("Piattaforma", area="Org B")
    leggi(pf, "tipo", "programma")
    leggi(pf, "fase", "in corso")
    base = nasce("La base", padre=pf, cartella=cartelle["base"])
    leggi(
        base, "tappe", [{"nome": "Repo e regole", "peso": "grande", "quota": "1", "stato": "fatta"}]
    )
    acc = nasce("Logins", padre=pf, cartella=cartelle["accessi"])
    leggi(
        acc,
        "tappe",
        [{"nome": "Email sign-in", "peso": "media", "quota": "1/2", "stato": "in corso"}],
    )
    leggi(acc, "fase", "in corso")
    leggi(base, "fase", "chiuso")
    pas = nasce("The customer handover", padre=pf)
    leggi(pas, "fase", "immaginato")


    leggi(
        pf,
        "tappe",
        [
            {
                "nome": "The customer handover",
                "peso": "media",
                "quota": "1/4",
                "stato": "in corso",
            }
        ],
    )

    leggi(pf, "sequenza", [{"da": base, "a": acc}, {"da": acc, "a": pas}, {"da": base, "a": pas}])



    fatture = nasce("This year's invoices", area="Org A")
    leggi(fatture, "fase", "in corso")
    leggi(fatture, "misura", {"fatti": 147, "su": 210, "da": "invoice sheet"})
    amm = nasce("Amministrazione", area="Org B")
    leggi(amm, "fase", "in corso")
    leggi(
        amm,
        "tappe",
        [
            {"nome": "Fatture recuperate", "peso": "grande", "quota": "1", "stato": "fatta"},
            {
                "nome": "Invoices through New accounting",
                "peso": "media",
                "quota": "0",
                "stato": "in corso",
            },
            {"nome": "Month-end close", "peso": "media", "quota": "0", "stato": "da fare"},
        ],
    )
    cont = nasce("New accounting", padre=amm)
    leggi(cont, "fase", "in corso")
    leggi(
        cont,
        "tappe",
        [{"nome": "Prima fattura via API", "peso": "grande", "quota": "1/2", "stato": "in corso"}],
    )
    festa = nasce("Year-end party", area="Org A")
    leggi(festa, "fase", "in corso")


    nota = nasce("Notes archive", area="Org B")
    leggi(nota, "fase", "immaginato")



    for n, chiave in ((1, "riservata-1"), (2, "riservata-2")):
        pid = f"r00000000{n}"
        SP._scrivi(
            [SP.evento("nasce", pid, {"nome": f"Riservato {n}", "riservato": True}, "la persona")]
        )
        SP.cmd_lega(pid, f"cartella:{cartelle[chiave]}", False, False, "la persona")


    fuori = nasce("Supplier price list", area="Org A")
    SP.cmd_dice(fuori, "fuori_campione", "true", "banco", None, "la persona")
    return {"ids": ids, "cartelle": cartelle}








QUOTE = [("1/2", "0"), ("1", "1/4"), ("1/4", "0"), ("1", "1/2")]
SCALA = [
    (
        "Org A",
        "Schede prodotto",
        "tocca",
        1,
        {"adesso": "Choose the photos for the first ten cards"},
    ),
    ("Org B", "Logo nuovo", "fermo", 16, {}),
    (
        "Org C",
        "Newsletter mensile",
        "fermo",
        14,
        {"tappe": [("Email template", "media", "1"), ("Prima uscita", "media", "0")]},
    ),
    ("Org C", "Video per i social", "tocca", 2, {"adesso": "Say which of the three edits to keep"}),
    ("Org D", "Supplier contracts", "altri", 1, {}),
    ("Org D", "Invoice archive", "fermo", 20, {}),
    ("Org D", "Year-end inventory", "fermo", 10, {}),
    (
        "Org E",
        "Corso interno",
        "finito",
        2,
        {
            "proposta": "fatto",
            "tappe": [("Lezioni registrate", "grande", "1"), ("Prova finale", "media", "1")],
        },
    ),
    (
        "Org E",
        "Team handbook",
        "finito",
        3,
        {"proposta": "superato", "superato_da": "Corso interno"},
    ),
    (
        "Org E",
        "Onboarding guide",
        "finito",
        2,
        {"proposta": "superato", "superato_testo": "the group's shared guide"},
    ),
    (
        "Org F",
        "Negozio online",
        "tocca",
        0,
        {
            "adesso": "Approve the prices of the first collection",
            "link": True,
            "tappe": [
                ("Catalogo caricato", "grande", "1"),
                ("Pagamenti", "media", "1/2"),
                ("Spedizioni", "media", "0"),
            ],
        },
    ),
    ("Org F", "Spring campaign", "finito", 3, {"proposta": "annullato"}),
    ("Org F", "January trade fair", "fermo", 12, {}),
    (
        "Org G",
        "Catalogo stampato",
        "tappe",
        1,
        {"tappe": [("Impaginato", "grande", "1"), ("Stampa", "media", "1")]},
    ),
    ("Org H", "Market research", "pausa", 4, {}),
    (
        "Org H",
        "Report trimestrale",
        "tocca",
        1,
        {"adesso": "Go over the third-quarter numbers again"},
    ),
    ("Org H", "Sondaggio clienti", "fermo", 18, {}),
    ("Org I", "Evento clienti", "finito", 2, {"proposta": "finito-prima"}),
    ("Org I", "Biglietti da visita", "fermo", 25, {}),
    ("Org I", "Site translations", "fermo", 9, {}),
    ("Org I", "Studio photos", "fermo", 11, {}),
    ("Org A", "Price labels", "fermo", 15, {}),
    ("Org C", "Podcast of the month", "fermo", 22, {}),
    ("Org G", "Group website", "fermo", 13, {}),
    ("Org H", "Sales course", "fermo", 19, {}),
    ("Org B", "Supplier map", "tocca", 3, {"adesso": "Dire quali fornitori restano"}),
    ("Org E", "Shift calendar", "tocca", 1, {"adesso": "Approve the January shifts"}),
]


PROGRAMMA = ("Org G", "Gestionale nuovo")
FIGLI = [
    ("Process analysis", "vivo", 1, "1"),
    ("Anagrafica clienti", "tocca", 0, "1/2"),
    ("Ordini e consegne", "vivo", 2, "1/4"),
    ("Warehouse in the management system", "mai", None, "0"),
    ("Fatturazione", "mai", None, "0"),
    ("Numbers dashboard", "mai", None, "0"),
    ("Staff access", "mai", None, "0"),
    ("Old data migration", "mai", None, "0"),

    ("Staff training", "mai", None, None),
]



DA_COLLEGARE = [
    ("sessione", "Course prices", 1, "sessione:Corso interno"),
    ("sessione", "Video edit", 0, "sessione:Video per i social"),
    ("sessione", "Contract drafts", 2, "sessione:Supplier contracts"),
    ("cartella", "org-f/negozio/2026-12-08-foto", 1, "coppia:Negozio online"),
    ("pagina", "Winter price list", 2, "coppia:Negozio online"),
    ("sessione", "Inbox clean-up", 1, None),
    ("sessione", "Ideas for the new year", 3, None),
    ("sessione", "Trying a model", 4, None),
    ("pagina", "Release calendar", 2, None),
    ("pagina", "Presentazione al cliente", 5, None),
    ("cartella", "org-z/varie/2026-12-07-appunti", 2, None),
    ("richiesta", "Prepare the quote for the second shop", 1, None),
]


def _giorni_prima(giorni: float) -> str:
    ""
    return datetime.fromtimestamp(
        datetime.fromisoformat(ADESSO).timestamp() - giorni * 86_400,
        tz=datetime.fromisoformat(ADESSO).tzinfo,
    ).isoformat(timespec="seconds")


def scala(SP, T: Path, ids: dict, cartelle: dict) -> dict:
    ""


    li = "2026-12-08T17:00:00+00:00"
    ev: list[dict] = []
    oggetti: list[dict] = []
    attese: list[dict] = []
    candidati: list[dict] = []
    sessioni: list[dict] = []

    def leggi(pid, campo, valore):
        SP.cmd_leggi(pid, campo, json.dumps(valore, ensure_ascii=False), ["banco"], li, "agente")

    def nasce(nome, area=None, padre=None, vecchio=False):
        cart = _lavoro(T, "org-" + (area or "g").split()[-1].lower(), _slug(nome), "lavoro")
        if vecchio:
            os.environ["SB_PROGETTI_ORA"] = _giorni_prima(30)
        pid = SP.cmd_nasce(nome, padre, [], "la persona")["id"]
        if area:
            SP.cmd_dice(pid, "area", json.dumps(area), "banco", None, "la persona")
        SP.cmd_lega(pid, f"cartella:{cart}", False, False, "la persona")
        os.environ["SB_PROGETTI_ORA"] = ADESSO
        ids[nome] = pid
        cartelle[nome] = cart
        return pid, cart

    def fatto(cart, giorni, cosa):
        ev.append(
            {
                "quando": _giorni_prima(giorni),
                "cosa": cosa,
                "fonte": "cartelle di lavoro",
                "tipo": "cartella",
                "chiavi": [f"cartella:{cart}"],
            }
        )

    def tappe(pid, voci):
        leggi(
            pid,
            "tappe",
            [
                {
                    "nome": n,
                    "peso": p,
                    "quota": q,
                    "stato": "fatta" if q == "1" else "da fare" if q == "0" else "in corso",
                }
                for n, p, q in voci
            ],
        )

    for area, nome, genere, giorni, extra in SCALA:
        pid, cart = nasce(nome, area, vecchio=genere == "fermo")
        leggi(pid, "fase", "in corso" if genere != "fermo" else "to-do")
        if giorni is not None:
            fatto(cart, giorni, f"file nuovo in «{nome.lower()}»")
        tappe(
            pid,
            extra.get("tappe")
            or [
                (
                    "Prima parte",
                    "media",
                    "1" if genere in ("finito", "tappe") else QUOTE[giorni % 4][0],
                ),
                (
                    "Seconda parte",
                    "media",
                    "1" if genere in ("finito", "tappe") else QUOTE[giorni % 4][1],
                ),
            ],
        )
        if extra.get("adesso"):
            leggi(pid, "adesso", [{"cosa": extra["adesso"], "chi": "te"}])
        elif genere == "fermo" and nome in (
            "Newsletter mensile",
            "Invoice archive",
            "Sondaggio clienti",
        ):


            leggi(pid, "adesso", [{"cosa": f"Decidere se «{nome}» riparte", "chi": "te"}])
        elif genere == "finito":
            leggi(pid, "adesso", [{"cosa": "Confirm that it's finished", "chi": "te"}])
        if genere == "finito":
            ch = {
                "proposta": extra["proposta"],
                "residuo": "niente",
                "prova": "On 7 Dec, “this is closed, let's move on”",
            }
            if extra.get("superato_da"):
                ch["superato_da"] = ids[extra["superato_da"]]
            if extra.get("superato_testo"):
                ch["superato_da"] = extra["superato_testo"]
            leggi(pid, "chiusura_letta", ch)
        if genere == "altri":
            attese.append(
                {
                    "dal": _giorni_prima(1),
                    "che_cosa": "The supplier has to send the signed contract",
                    "chi": "the supplier",
                    "fonte": "posta",
                    "chiavi": [f"cartella:{cart}"],
                    "tipo": "domanda",
                }
            )
        if genere == "pausa":

            SP.cmd_dice(
                pid,
                "scadenze",
                json.dumps(
                    [
                        {
                            "tipo": "scadenza",
                            "data": _giorni_prima(8),
                            "cosa": "research delivery",
                        }
                    ],
                    ensure_ascii=False,
                ),
                "banco",
                None,
                "la persona",
            )
            os.environ["SB_PROGETTI_ORA"] = _giorni_prima(6)
            SP.cmd_pausa(pid, True, "la persona")
            os.environ["SB_PROGETTI_ORA"] = ADESSO
        if extra.get("link"):
            oggetti.append(
                {
                    "tipo": "pagina",
                    "titolo": "Winter catalogue",
                    "dove": "https://esempio.invalid/catalogo",
                    "chiavi": [f"cartella:{cart}"],
                    "prima": _giorni_prima(6),
                    "ultima": _giorni_prima(0.2),
                    "versioni": 4,
                }
            )
            oggetti.append(
                {
                    "tipo": "pagina",
                    "titolo": "Collection prices",
                    "dove": "https://esempio.invalid/prezzi",
                    "chiavi": [f"cartella:{cart}"],
                    "prima": _giorni_prima(3),
                    "ultima": _giorni_prima(1),
                    "versioni": 2,
                }
            )
            oggetti.append(
                {
                    "tipo": "cartella",
                    "titolo": "2026-12-01-lavoro",
                    "dove": cart,
                    "chiavi": [f"cartella:{cart}"],
                    "ultima": _giorni_prima(0.2),
                }
            )



    sito = cartelle["sito"]
    oggetti.append(
        {
            "tipo": "pagina",
            "titolo": "Home page draft",
            "dove": "https://esempio.invalid/home",
            "chiavi": [f"cartella:{sito}"],
            "prima": _giorni_prima(5),
            "ultima": _giorni_prima(0.3),
            "versioni": 6,
        }
    )
    oggetti.append(
        {
            "tipo": "pagina",
            "titolo": "Pricing page, two versions",
            "dove": "https://esempio.invalid/prezzi-sito",
            "chiavi": [f"cartella:{sito}"],
            "prima": _giorni_prima(2),
            "ultima": _giorni_prima(0.5),
            "versioni": 2,
        }
    )
    oggetti.append(
        {
            "tipo": "cartella",
            "titolo": "2026-12-01-sito-nuovo",
            "dove": sito,
            "chiavi": [f"cartella:{sito}"],
            "ultima": _giorni_prima(0.3),
        }
    )


    area, nome = PROGRAMMA
    pg, cpg = nasce(nome, area)
    leggi(pg, "tipo", "programma")
    leggi(pg, "fase", "in corso")

    leggi(
        pg,
        "scopo",
        "One management system for customers, orders and warehouse, instead of today's three sheets.",
    )
    fatto(cpg, 0.5, "programme plan updated")


    leggi(
        pg,
        "tappe",
        [
            {
                "nome": "Staff training",
                "peso": "piccola",
                "quota": "1/2",
                "stato": "in corso",
            }
        ],
    )
    prima = None
    sequenza = []
    for n, genere, giorni, quota in FIGLI:
        f, cf = nasce(n, padre=pg, vecchio=genere == "mai")
        leggi(f, "fase", "in to-do" if genere == "mai" else "in corso")
        if quota is not None:
            tappe(f, [("Lavoro", "media", quota)])
        if giorni is not None:
            fatto(cf, giorni, f"file nuovo in «{n.lower()}»")
        if genere == "tocca":
            leggi(
                f, "adesso", [{"cosa": "Say which customer fields are really needed", "chi": "te"}]
            )

            sid = "eeee0001-0000-0000-0000-000000000001"
            sessioni.append(
                {
                    "sid": sid,
                    "nome": "Customer fields",
                    "viva": True,
                    "stato": "idle",
                    "chiavi": [f"sessione:{sid}", f"cartella:{cf}"],
                    "turno": {
                        "quando": _giorni_prima(0.2),
                        "testo": "I've lined up the customer fields. Do we also keep the tax code?",
                        "fine": True,
                    },
                    "ultimo_umano": _giorni_prima(1),
                    "ultima": _giorni_prima(0.2),
                    "prima": _giorni_prima(1.5),
                }
            )
        if n == "Ordini e consegne":

            sid = "eeee0002-0000-0000-0000-000000000002"
            sessioni.append(
                {
                    "sid": sid,
                    "nome": "Monday deliveries",
                    "viva": True,
                    "stato": "idle",
                    "chiavi": [f"sessione:{sid}", f"cartella:{cf}"],
                    "turno": {
                        "quando": _giorni_prima(0.4),
                        "testo": "I've split the deliveries by area. Do we keep them on Monday or move them to Tuesday?",
                        "fine": True,
                    },
                    "ultimo_umano": _giorni_prima(1),
                    "ultima": _giorni_prima(0.4),
                    "prima": _giorni_prima(2),
                }
            )
        if prima:
            sequenza.append({"da": prima, "a": f})
        prima = f
    leggi(pg, "sequenza", sequenza)




    for area, nome in (
        ("Org C", "Spare parts price list"),
        ("Org E", "Warehouse handbook"),
        ("Org H", "Photo album"),
    ):
        pid, _ = nasce(nome, area, vecchio=True)
        leggi(pid, "fase", "to-do")
        os.environ["SB_PROGETTI_ORA"] = _giorni_prima(29)
        SP.cmd_dice(pid, "fuori_campione", "true", "banco", None, "la persona")
        os.environ["SB_PROGETTI_ORA"] = _giorni_prima(10)
        SP.cmd_dice(pid, "fuori_campione", "false", "banco", None, "la persona")
        os.environ["SB_PROGETTI_ORA"] = ADESSO

    for i, (genere, nome, giorni, proposta) in enumerate(DA_COLLEGARE, start=1):
        quando = _giorni_prima(giorni + 0.1)
        if genere == "sessione":
            sid = f"cccc{i:04d}-0000-0000-0000-{i:012d}"
            k = [f"sessione:{sid}"]
            if proposta and proposta.startswith("sessione:"):
                SP.cmd_lega(ids[proposta.split(":", 1)[1]], k[0], True, False, "agente")
            sessioni.append(
                {
                    "sid": sid,
                    "nome": nome,
                    "viva": False,
                    "stato": "chiusa",
                    "chiavi": k,
                    "turno": None,
                    "ultimo_umano": quando,
                    "ultima": quando,
                    "prima": quando,
                }
            )
            candidati.append(
                {
                    "tipo": "sessione con nome dato da te",
                    "nome": nome,
                    "quando": quando,
                    "prova": sid,
                    "chiavi": k,
                    "sempre": True,
                }
            )
            continue
        if genere == "pagina":
            k = [f"pagina:banco-{i}"]
            tipo = "pagina nuova"
            prova = f"https://esempio.invalid/pagina-{i}"
        elif genere == "cartella":
            org, prog, dat = nome.split("/")
            k = [f"cartella:{_lavoro(T, org, prog, dat.split('-', 3)[-1])}"]
            tipo = "cartella con HANDOFF"
            prova = "HANDOFF.md"
        else:
            k = [f"richiesta:{i}"]
            tipo = "richiesta nuova nel registro"
            prova = f"{i}"
        if proposta and proposta.startswith("coppia:"):
            coppia = "coppia:banco/" + _slug(proposta.split(":", 1)[1])
            k = k + [coppia]
        candidati.append(
            {"tipo": tipo, "nome": nome, "quando": quando, "prova": prova, "chiavi": k}
        )


    for i, (nome, testo) in enumerate(
        (
            ("Photo order", "I've renamed the photos by date. Do I keep the duplicates too?"),
            (
                "Form test",
                "The form sends the test email. Shall I put it on the old site too?",
            ),
        ),
        start=1,
    ):
        sid = f"dddd{i:04d}-0000-0000-0000-{i:012d}"
        cart = _lavoro(T, "org-y", f"sciolta-{i}", "lavoro")
        sessioni.append(
            {
                "sid": sid,
                "nome": nome,
                "viva": True,
                "stato": "idle",
                "chiavi": [f"sessione:{sid}", f"cartella:{cart}"],
                "turno": {"quando": _giorni_prima(0.3 + i / 10), "testo": testo, "fine": True},
                "ultimo_umano": _giorni_prima(1),
                "ultima": _giorni_prima(0.3 + i / 10),
                "prima": _giorni_prima(1.2),
            }
        )
    for i, testo in enumerate(
        (
            "Send the updated price list to the reseller",
            "Reply to a quote request",
        ),
        start=1,
    ):
        attese.append(
            {
                "dal": _giorni_prima(1 + i),
                "che_cosa": f"R-{i}, {testo}",
                "chi": "te",
                "fonte": f"registro delle richieste R-{i}",
                "chiavi": [],
                "tipo": "domanda",
            }
        )


    if "Piano commerciale" in ids:
        attese.append(
            {
                "dal": _giorni_prima(3),
                "che_cosa": "R9, Piano commerciale, how we caught up, who follows the new customers, where "
                "the price list stands, the weekly summary, who needs to be contacted",
                "chi": "te",
                "fonte": "registro delle richieste R9",
                "chiavi": ["richiesta:R9"],
                "tipo": "domanda",
            }
        )
        SP._scrivi(
            [
                SP.evento(
                    "lega",
                    ids["Piano commerciale"],
                    {"chiavi": ["richiesta:R9"], "forti": ["richiesta:R9"]},
                    "agente",
                )
            ]
        )

    SP._scrivi(
        [
            SP.evento(
                "lega",
                ids["Negozio online"],
                {"chiavi": ["coppia:banco/" + _slug("Negozio online")], "forti": []},
                "agente",
            )
        ]
    )
    return {
        "eventi": ev,
        "oggetti": oggetti,
        "attese": attese,
        "candidati": candidati,
        "sessioni": sessioni,
    }


def _slug(s: str) -> str:
    out = "".join(c if c.isalnum() else "-" for c in s.lower())
    return "-".join(x for x in out.split("-") if x)


def _task_e_sessione(SP, T: Path, sito: str, piattaforma: str, ids: dict | None = None) -> None:
    ""

    SP.cmd_lega(sito, "sessione:aaaa0001-0000-0000-0000-000000000001", False, False, "la persona")


    SP.cmd_lega(sito, "repo:esempio/sito-nuovo", False, False, "la persona")
    SP.cmd_lega(piattaforma, "repo:esempio/piattaforma", False, False, "la persona")

    chiusura = {
        "proposta": "superato",
        "superato_da": piattaforma,
        "residuo": "the request form",
        "prova": "On 8 Dec, “we'll rebuild the site inside the platform”",
    }
    SP.cmd_leggi(
        sito,
        "chiusura_letta",
        json.dumps(chiusura, ensure_ascii=False),
        ["banco"],
        "2026-12-08T17:00:00+00:00",
        "agente",
    )
    righe = [
        (
            "t1",
            "crea",
            {"titolo": "Pricing page copy", "progetto": sito, "priorita": "2"},
            "2026-12-08T10:00:00+00:00",
        ),
        (
            "t2",
            "crea",
            {"titolo": "Home page photos", "progetto": sito},
            "2026-12-08T10:01:00+00:00",
        ),
        (
            "t3",
            "crea",
            {"titolo": "About page draft", "progetto": sito},
            "2026-12-08T10:02:00+00:00",
        ),
        ("t3", "cambia", {"stato": "fatta"}, "2026-12-08T16:00:00+00:00"),
    ]


    for i, (nome, titolo, quando) in enumerate(
        (
            ("Negozio online", "Collection photos", "2026-12-08T11:00:00+00:00"),
            ("Negozio online", "Shipping copy", "2026-12-08T11:05:00+00:00"),
            ("Report trimestrale", "Cost table", "2026-12-08T12:00:00+00:00"),
            ("January trade fair", "Prenotare lo stand", "2026-11-26T10:00:00+00:00"),
            ("January trade fair", "Materiali da stampare", "2026-11-26T10:05:00+00:00"),
            ("Anagrafica clienti", "Field list", "2026-12-09T08:00:00+00:00"),
        ),
        start=4,
    ):
        if nome in (ids or {}):
            righe.append((f"t{i}", "crea", {"titolo": titolo, "progetto": ids[nome]}, quando))


    if "Report trimestrale" in (ids or {}):
        righe.append(
            (
                "t6",
                "cambia",
                {"stato": "s-aspetta-te", "priorita": "1"},
                "2026-12-08T15:00:00+00:00",
            )
        )


    if "Anagrafica clienti" in (ids or {}):
        righe.append(
            (

                "t15",
                "crea",
                {
                    "titolo": "The customer form doesn't save",
                    "progetto": ids["Anagrafica clienti"],
                    "priorita": 0,
                },
                "2026-12-09T08:30:00+00:00",
            )
        )


    if "Report trimestrale" in (ids or {}):
        righe.append(
            (
                "t16",
                "crea",
                {
                    "titolo": "The quarter's numbers sheet is wrong",
                    "progetto": ids["Report trimestrale"],
                    "priorita": 0,
                },
                "2026-12-09T08:35:00+00:00",
            )
        )


    for i, (titolo, area, priorita) in enumerate(
        (
            ("Quote for printing the catalogues", "Clienti", 1),
            ("Call back the label supplier", "Clienti", 2),
            ("Review the support contract", "Clienti", 0),
            ("Order the meeting room chairs", "Ufficio", 2),
            ("Site domain renewal", "Ufficio", 1),
            ("New photos for the online shop", "Studio", 2),
            ("Ideas for the January newsletter", None, 3),
        ),
        start=20,
    ):
        campi = {"titolo": titolo, "priorita": priorita}
        if area:
            campi["area"] = area
        righe.append((f"t{i}", "crea", campi, f"2026-12-09T09:{i:02d}:00+00:00"))
    (T / "attivita").mkdir(exist_ok=True)
    testo = "".join(
        json.dumps(
            {
                "t": q,
                "ms": int(datetime.fromisoformat(q).timestamp() * 1000) + i,
                "id": tid,
                "tipo": tipo,
                "da": "banco",
                "campi": c,
            }
        )
        + "\n"
        for i, (tid, tipo, c, q) in enumerate(righe)
    )
    (T / "attivita" / "eventi.jsonl").write_text(testo, encoding="utf-8")


def _priorita(SP, ids: dict) -> None:
    ""


    li = "2026-12-08T17:00:00+00:00"



    for nome, livello in (
        ("Sito nuovo", 1),
        ("Report trimestrale", 2),
        ("Gestionale nuovo", 1),
        ("Anagrafica clienti", 0),
        ("Process analysis", 3),
        ("Corso interno", 3),
    ):
        if nome in ids:
            SP.cmd_dice(
                ids[nome],
                "priorita",
                str(livello),

                _detta(f"mettilo P{livello}"),
                "2026-12-08T09:00:00+00:00",
                "la persona",
            )
    for nome, proposta in (
        ("Piattaforma", {"livello": 1, "perche": "The customer expects the base by the end of the month."}),
        ("Negozio online", {"livello": 2, "perche": "La collezione nuova esce a gennaio."}),
        ("January trade fair", {"livello": 3, "perche": "The stand can still be booked in January."}),

        ("Report trimestrale", {"livello": 1, "perche": "The quarter deadline is close."}),

        ("Ordini e consegne", {"livello": 2, "perche": "Monday deliveries are already done by hand."}),
        (
            "Warehouse in the management system",
            {"livello": 1, "perche": "The warehouse is the sheet that breaks most often."},
        ),
    ):
        if nome in ids:
            SP.cmd_leggi(
                ids[nome],
                "priorita",
                json.dumps(proposta, ensure_ascii=False),
                ["banco"],
                li,
                "agente",
            )

    if "January trade fair" in ids:
        SP.cmd_leggi(
            ids["January trade fair"],
            "tappe",
            json.dumps(
                [
                    {"nome": "Prenotare lo stand", "peso": "media", "stato": "in corso"},
                    {"nome": "Stand materials", "peso": "media", "stato": "in corso"},
                    {"nome": "Inviti ai clienti", "peso": "piccola", "stato": "da fare"},
                ],
                ensure_ascii=False,
            ),
            ["banco"],
            li,
            "agente",
        )


def _caso_ricerca(SP, ids: dict) -> None:
    ""






    li = "2026-12-08T17:00:00+00:00"
    pid = SP.cmd_nasce("Term sheet Alex Demo", None, [], "la persona")["id"]
    SP.cmd_dice(pid, "area", json.dumps("Org B"), "banco", None, "la persona")
    scopo = {
        "testo": "Chiudere l'acquisizione della catena Acme con un term sheet firmato.",
        "parole_owner": [],
    }
    SP.cmd_leggi(pid, "scopo", json.dumps(scopo, ensure_ascii=False), ["banco"], li, "agente")
    if "alias" in getattr(SP, "CAMPI_PRIMA_LETTURA", ()):
        SP.cmd_leggi(pid, "alias", json.dumps(["Acme"]), ["banco"], li, "agente")
    ids["Term sheet Alex Demo"] = pid


def _indice(uscita: Path, T: Path) -> None:
    ""

    try:
        import sb_progetti_ricerca_indice as RI  # noqa: PLC0415
    except ImportError:
        print("progetti-indice: the engine has no search, no index")
        return
    testo = json.dumps(RI.indice(rifai=True), ensure_ascii=False, allow_nan=False).replace(
        str(T), FISSO
    )
    if os.path.expanduser("~") in testo:
        raise SystemExit("a home path is left in progetti-indice.json")
    (uscita / "progetti-indice.json").write_text(testo + "\n", encoding="utf-8")
    print("progetti-indice.json")


def fai(uscita: Path) -> None:
    T = Path(tempfile.mkdtemp(prefix=f"{sb_nome_app.SIGLA.lower()}-banco-progetti-"))
    os.environ.update(
        {
            "SB_PROGETTI_DIR": str(T / "dato"),
            "SB_PROGETTI_ORA": ADESSO,
            "SB_PROGETTI_SENZA_MODULI": "1",
            "SB_PAGINE_BASE": str(T / "pagine"),
            "SB_ATTIVITA_DIR": str(T / "attivita"),

            "TZ": "UTC",
        }
    )
    time.tzset()
    (T / "pagine").mkdir()
    (T / "pagine" / "registro.jsonl").write_text("", encoding="utf-8")
    sys.path.insert(0, str(CODICE))
    import sb_progetti as SP  # noqa: PLC0415
    import sb_progetti_comandi as C  # noqa: PLC0415


    numeri = itertools.count(1)

    class _Uuid:
        @staticmethod
        def uuid4():
            class _U:

                hex = f"b{next(numeri):09d}" + "0" * 22

            return _U()

    SP.uuid = _Uuid
    r = registro(SP, T)

    extra = scala(SP, T, r["ids"], r["cartelle"])
    _task_e_sessione(SP, T, r["ids"]["Sito nuovo"], r["ids"]["Piattaforma"], r["ids"])
    _priorita(SP, r["ids"])
    _caso_ricerca(SP, r["ids"])
    vera = SP.raccogli

    def raccogli(ctx):
        s = vera(ctx)
        s["sessioni"] = (
            list(s.get("sessioni") or []) + _sessioni(T, r["cartelle"]) + extra["sessioni"]
        )
        for k in ("eventi", "oggetti", "attese", "candidati"):
            s[k] = list(s.get(k) or []) + extra[k]
        return s

    SP.raccogli = raccogli
    for lingua in LINGUE:
        os.environ["SB_LINGUA"] = lingua
        elenco = C.elenco()
        scheda = C.scheda(r["ids"]["Sito nuovo"])

        programma = C.scheda(r["ids"]["Gestionale nuovo"])
        fuori = C.scheda(r["ids"]["Supplier price list"])

        righe_elenco = [p for a in elenco.get("aree") or [] for p in a.get("progetti") or []]
        primo = next(
            (p for p in righe_elenco if p.get("aspetta_te")),
            righe_elenco[0] if righe_elenco else None,
        )
        aggiungi = C.aggiungi(primo["id"] if primo else None)
        for nome, dati in (
            ("elenco", elenco),
            ("scheda", scheda),
            ("programma", programma),
            ("fuori", fuori),
            ("aggiungi", aggiungi),
        ):
            testo = json.dumps(dati, ensure_ascii=False, allow_nan=False).replace(str(T), FISSO)
            casa = os.path.expanduser("~")
            if casa in testo:
                raise SystemExit(f"a home path is left in progetti-{nome}.{lingua}.json")
            if not dati.get("ok"):
                raise SystemExit(f"progetti-{nome}.{lingua}: {dati.get('errore')}")
            (uscita / f"progetti-{nome}.{lingua}.json").write_text(testo + "\n", encoding="utf-8")
            print(f"progetti-{nome}.{lingua}.json")
    _indice(uscita, T)

    shutil.rmtree(T, ignore_errors=True)


if __name__ == "__main__":
    fai(Path(sys.argv[1]) if len(sys.argv) > 1 else QUI)
