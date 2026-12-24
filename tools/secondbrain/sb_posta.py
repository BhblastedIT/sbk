#!/usr/bin/env python3
""











from __future__ import annotations

import importlib.util
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

from sb_forma import calendario
from sb_lingua import Coppie, L, scegli

_TOOLS = str(Path(__file__).resolve().parents[1])
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
import dati_propri  # noqa: E402
import titolare  # noqa: E402

_SRC = Path(__file__).resolve().parents[1] / "email" / "em-util-inbox-zero.py"
_spec = importlib.util.spec_from_file_location("em_util_inbox_zero", _SRC)
IZ = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(IZ)


MESI = calendario("it")["mesi"]

MESI_EN = calendario("en")["mesi"]

_CATEGORIE: Coppie = {
    "voci": [
        (
            "PRINCIPALE",
            ("Principale", "Primary"),
            "tray.full.fill",
            "blue",
            (
                "Resta nella posta in arrivo, nella scheda Principale, e ti arriva la notifica.",
                "Stays in the inbox, in the Primary tab, and you get the notification.",
            ),
        ),
        (
            "DA DECIDERE",
            ("Da decidere", "To decide"),
            "questionmark.circle.fill",
            "gray",
            (
                "Nessuna regola. La mail resta dove la mette Gmail finché non scegli una categoria.",
                "No rule. The email stays where Gmail puts it until you choose a category.",
            ),
        ),
        (
            "@Newsletter",
            "Newsletter",
            "newspaper.fill",
            "teal",
            (
                "Newsletter e promozioni. Escono dalla posta in arrivo e restano nell'etichetta @Newsletter, mai cancellate.",
                "Newsletters and promotions. They leave the inbox and stay in the @Newsletter label, never deleted.",
            ),
        ),
        (
            "@Notifiche",
            ("Notifiche", "Notifications"),
            "bell.fill",
            "orange",
            (
                "Avvisi automatici dei servizi, codici di accesso, nuovi accessi. Escono dalla posta in arrivo, etichetta @Notifiche.",
                "Automated service alerts, access codes, new sign-ins. They leave the inbox, @Notifiche label.",
            ),
        ),
        (
            "@Ricevute",
            ("Ricevute", "Receipts"),
            "doc.text.fill",
            "green",
            (
                "Ricevute, fatture e conferme di pagamento. Etichetta @Ricevute, le trovi lì quando servono.",
                "Receipts, invoices and payment confirmations. @Ricevute label, you find them there when needed.",
            ),
        ),
        (
            "@Eventi",
            ("Eventi", "Events"),
            "calendar",
            "pink",
            (
                "Inviti a eventi, webinar e fiere. Gli inviti di calendario delle persone restano in Principale. Etichetta @Eventi.",
                "Invitations to events, webinars and trade fairs. People's calendar invites stay in Primary. @Eventi label.",
            ),
        ),
        (
            "@Cold",
            "Cold",
            "hand.raised.fill",
            "red",
            (
                "Proposte commerciali non richieste. Escono dalla posta in arrivo, etichetta @Cold.",
                "Unsolicited sales pitches. They leave the inbox, @Cold label.",
            ),
        ),
        (
            "@PEC",
            "PEC",
            "checkmark.seal.fill",
            "indigo",
            (
                "Le PEC di qualunque gestore. Etichetta @PEC.",
                "Certified email (PEC) from any provider. @PEC label.",
            ),
        ),
        (
            "@Firme",
            ("Firme chiuse", "Closed signatures"),
            "signature",
            "purple",
            (
                "Buste di firma già completate o annullate. Le richieste di firma restano in Principale.",
                "Signature envelopes already completed or cancelled. Signature requests stay in Primary.",
            ),
        ),
    ]
}
CATEGORIE = scegli(_CATEGORIE)["voci"]


_TESTI: Coppie = {
    "titolo": ("Posta", "Mail"),
    "sotto_verdetto": (
        "Le regole valgono per la posta che arriva. Niente si cancella, la posta finisce in un'etichetta.",
        "The rules apply to incoming mail. Nothing is deleted, the mail ends up in a label.",
    ),
    "pulsante": ("Porta su Gmail", "Push to Gmail"),
    "aiuto_pulsante": (
        "Scrive su Gmail le regole cambiate e toglie quelle che non servono più, dopo aver salvato una copia dei filtri di adesso.",
        "Writes the changed rules to Gmail and removes the ones no longer needed, after saving a copy of the current filters.",
    ),
    "aiuto_pulsante_fermo": (
        "Gmail ha già le regole dell'elenco, non c'è niente da portare.",
        "Gmail already has the rules from the list, there is nothing to push.",
    ),
    "conferma_titolo": ("Porto le regole su Gmail?", "Push the rules to Gmail?"),
    "aiuto_icona_ok": (
        "Gmail ha le stesse regole dell'elenco.",
        "Gmail has the same rules as the list.",
    ),
    "aiuto_icona_da_fare": (
        "L'elenco è cambiato e Gmail non lo sa ancora.",
        "The list changed and Gmail does not know yet.",
    ),
    "aiuto_rotella": (
        "Sto lavorando su Gmail o sull'elenco. Il menu dei mittenti torna quando ho finito.",
        "I'm working on Gmail or on the list. The senders menu comes back when I'm done.",
    ),
    "caselle": ("Caselle", "Mailboxes"),
    "aiuto_conto_caselle": ("Le caselle di posta con le regole.", "The mailboxes with the rules."),
    "aiuto_pallino_ok": (
        "Verde, Gmail ha esattamente le regole dell'elenco per questa casella.",
        "Green, Gmail has exactly the rules from the list for this mailbox.",
    ),
    "aiuto_pallino_da_fare": (
        "Arancio, per questa casella c'è qualcosa da portare su Gmail o da guardare.",
        "Orange, for this mailbox there is something to push to Gmail or to check.",
    ),
    "aiuto_conti": (
        "Quanti mittenti ci sono in ogni categoria, per questa casella.",
        "How many senders there are in each category, for this mailbox.",
    ),
    "aiuto_tessera": (
        "Clic per vedere qui sotto i mittenti di questa casella.",
        "Click to see the senders of this mailbox below.",
    ),
    "mittenti_di": ("Mittenti di", "Senders of"),
    "aiuto_conto_mittenti": (
        "Quanti mittenti corrispondono alla ricerca e alla categoria scelte.",
        "How many senders match the chosen search and category.",
    ),
    "cerca": ("Cerca un mittente", "Search a sender"),
    "tutte": ("Tutte", "All"),
    "aiuto_filtro": (
        "Mostra solo i mittenti di una categoria.",
        "Shows only the senders of one category.",
    ),
    "nessuno": ("Nessun mittente con questi criteri.", "No sender with these criteria."),
    "troppi": (
        "Ne vedi {n} su {tot}, i più frequenti prima. Cerca un nome o scegli una categoria per restringere.",
        "You see {n} of {tot}, the most frequent first. Search a name or choose a category to narrow down.",
    ),
    "aiuto_mail": (
        "Le mail arrivate da questo mittente negli ultimi 90 giorni, contate quando è stato fatto l'elenco.",
        "The emails received from this sender in the last 90 days, counted when the list was made.",
    ),
    "aiuto_menu": (
        "Clic per spostarlo in un'altra categoria.",
        "Click to move it to another category.",
    ),
    "aiuto_menu_fermo": (
        "Su questo mittente decide una regola sull'oggetto della mail o sul dominio, per questo da qui non si sposta.",
        "On this sender a rule on the email subject or on the domain decides, so it does not move from here.",
    ),
    "foglio_titolo": ("Sposta", "Move"),
    "foglio_va_in": ("Va in", "Goes to"),
    "foglio_perche": ("Perché", "Why"),
    "foglio_nota": (
        "Su Gmail cambia quando premi «Porta su Gmail». Un mittente spostato può far riscrivere anche altre regole della stessa etichetta, perché i mittenti stanno in liste in ordine alfabetico.",
        "On Gmail it changes when you press “Push to Gmail”. A moved sender can cause other rules of the same label to be rewritten, because senders sit in alphabetically ordered lists.",
    ),
    "foglio_annulla": ("Annulla", "Cancel"),
    "foglio_sposta": ("Sposta", "Move"),
    "storia": ("Ultimi cambi", "Latest changes"),
}
TESTI = scegli(_TESTI)


def _quando(iso: str) -> str:
    try:
        d = datetime.fromisoformat(iso)
    except ValueError:
        return iso
    if d.date() == datetime.now().date():
        giorno = L("oggi", "today")
    else:
        art = f"l'{d.day}" if d.day in (1, 8, 11) else f"il {d.day}"
        giorno = L(f"{art} {MESI[d.month - 1]}", f"{MESI_EN[d.month - 1]} {d.day}")
    return L(f"{giorno} alle {d:%H:%M}", f"{giorno} at {d:%H:%M}")


def _regole(n: int) -> str:
    return L("1 regola", "1 rule") if n == 1 else L(f"{n} regole", f"{n} rules")


def _cambi(n: int) -> str:
    return L("un cambio", "one change") if n == 1 else L(f"{n} cambi", f"{n} changes")


def _nome_categoria(cid: str | None) -> str:
    if not cid:
        return L("nessuna categoria", "no category")
    return next((c[1] for c in CATEGORIE if c[0] == cid), cid)


def _nome_casella(c: str) -> str:
    return c.split("@", 1)[1].split(".")[0]




_GERGO = re.compile(r"(?!)")


def _nota(motivo: str) -> str:
    ""
    t = _GERGO.sub("", motivo or "").replace(";", ".").replace(":", ",")
    t = re.sub(
        r"\s*\((?:era|prima) [^)]*\bper\s*\)", "", t
    )
    t = re.sub(r"\s{2,}", " ", t).strip(" ,.")
    return (t[:1].upper() + t[1:] + ".") if t else ""


def _aiuto_mittente(e: dict, cat: tuple, spostabile: bool) -> str:
    if e["categoria"] == "PRINCIPALE":
        base = (
            (
                L(
                    "Resta in Principale e ti arriva la notifica. Una regola la riporta lì quando Gmail la metterebbe in "
                    "un'altra scheda.",
                    "Stays in Primary and you get the notification. A rule brings it back there when Gmail would put it in "
                    "another tab.",
                )
            )
            if e.get("in_principale")
            else (
                L(
                    "Nessuna regola. Resta nella posta in arrivo, nella scheda che sceglie Gmail.",
                    "No rule. Stays in the inbox, in the tab Gmail chooses.",
                )
            )
        )
    else:
        base = cat[4]
    nota = _nota(e.get("motivo", ""))
    out = base + (L(f" Perché sta qui. {nota}", f" Why it is here. {nota}") if nota else "")
    if not spostabile:
        out += " " + TESTI["aiuto_menu_fermo"]
    return out


def _frase_storia(v: dict) -> str:
    a = v.get("azione")
    if a == "sposta":
        return L(
            f"{v['mittente']} da {_nome_categoria(v.get('prima'))} a {_nome_categoria(v['dopo'])}. {v.get('perche', '')}",
            f"{v['mittente']} from {_nome_categoria(v.get('prima'))} to {_nome_categoria(v['dopo'])}. {v.get('perche', '')}",
        ).strip()
    esito = v.get("esito", [])
    if a == "applica":
        nomi = ", ".join(_nome_casella(c["casella"]) for c in esito)
        if any(c.get("errore") for c in esito):
            return L(
                f"Regole su Gmail non finite per {nomi}. {' '.join(c['errore'] for c in esito if c.get('errore'))}",
                f"Rules on Gmail not finished for {nomi}. {' '.join(c['errore'] for c in esito if c.get('errore'))}",
            )
        creati = sum(c.get("creati", 0) for c in esito)
        tolti = sum(len(c.get("togli_vecchi", [])) + c.get("cancella_nostri", 0) for c in esito)

        scritte = "scritta" if creati == 1 else "scritte"
        tolte = "tolta" if tolti == 1 else "tolte"
        return L(
            f"Regole portate su Gmail per {nomi}, {creati} {scritte} e {tolti} {tolte}.",
            f"Rules pushed to Gmail for {nomi}, {creati} written and {tolti} removed.",
        )
    if a == "pulizia":
        n = sum(c.get("modificate", 0) for c in esito)
        nomi = ", ".join(_nome_casella(c["casella"]) for c in esito)
        return L(
            f"Pulizia della posta già in arrivo su {nomi}, {n} mail spostate nelle etichette o in Principale.",
            f"Cleanup of the mail already in the inbox on {nomi}, {n} emails moved to labels or to Primary.",
        )
    if a == "annulla":
        return L(
            f"Pulizia annullata su {_nome_casella(v['casella'])}, {v.get('rimesse', 0)} mail rimesse com'erano.",
            f"Cleanup undone on {_nome_casella(v['casella'])}, {v.get('rimesse', 0)} emails put back as they were.",
        )
    return a or ""



STORIA_VOCI = 8
STORIA_TUTTA = 10**9


def _testo(chiave: str, **valori) -> str:
    ""
    return TESTI[chiave].format(**valori)


def _conta(chiave: str, n: int, **valori) -> str:
    ""
    uno = (chiave[:-2] if chiave.endswith("_n") else chiave) + "_1"
    return _testo(uno if n == 1 and uno in TESTI else chiave, n=n, **valori)


def _tessera(id_, titolo, valore, nota, tono, vista, aiuto=None) -> dict:
    ""
    t = {"id": id_, "titolo": titolo, "valore": valore, "nota": nota, "tono": tono}
    if aiuto:
        t["aiuto"] = aiuto
    t["azione"] = {"tipo": "vista", "arg": vista}
    return t


def _tessera_regole(caselle: list[dict], da_fare: int) -> dict:
    ""
    allineate = sum(1 for c in caselle if c["allineata"])
    if da_fare:
        return _tessera(
            "regole",
            TESTI["t_regole"],
            _conta("t_regole_cambi", da_fare),
            TESTI["t_regole_cambi_nota"],
            "attenzione",
            "regole",
            TESTI["aiuto_icona_da_fare"],
        )
    tutte = allineate == len(caselle)
    return _tessera(
        "regole",
        TESTI["t_regole"],
        _testo("t_regole_valore", n=allineate, tot=len(caselle)),
        TESTI["t_regole_nota"],
        "neutro" if tutte else "attenzione",
        "regole",
        TESTI["aiuto_icona_ok"] if tutte else None,
    )


def _leggi(c: str):
    try:
        return IZ.leggi_vivo(c)
    except Exception as e:
        return e


def stato() -> dict:
    dato = IZ.carica()
    caselle, da_fare, mute = [], 0, []
    with ThreadPoolExecutor(max_workers=5) as ex:
        vivi = dict(
            zip(dato["caselle"].values(), ex.map(_leggi, dato["caselle"].values()), strict=True)
        )
    for casella in dato["caselle"].values():
        conta, mail = {}, {}
        for e in dato["mittenti"]:
            if e["casella"] == casella:
                conta[e["categoria"]] = conta.get(e["categoria"], 0) + 1
                mail[e["categoria"]] = mail.get(e["categoria"], 0) + (e.get("mail_90gg") or 0)
        per_categoria = [
            {
                "categoria": c[0],
                "mittenti": conta[c[0]],
                "mail_90gg": mail[c[0]],
                "etichetta": _testo(
                    "barra_categoria",
                    mittenti=_conta("mittenti_n", conta[c[0]]),
                    mail=_conta("mail_n", mail[c[0]]),
                ),
            }
            for c in CATEGORIE
            if conta.get(c[0])
        ]
        base = {
            "id": casella,
            "nome": _nome_casella(casella),
            "per_categoria": per_categoria,
            "da_scrivere": 0,
            "da_togliere": 0,
        }
        if isinstance(vivi[casella], Exception):
            mute.append(base["nome"])
            caselle.append(
                {
                    **base,
                    "allineata": False,
                    "frase": L(
                        "Gmail non ha risposto per questa casella. Riprovo alla prossima lettura.",
                        "Gmail did not respond for this mailbox. I'll retry at the next read.",
                    ),
                }
            )
            continue
        filtri, etichette, _ = vivi[casella]
        try:
            p = IZ.piano(dato, casella, filtri, etichette, IZ.gestiti_di(casella))
        except IZ.Fermo as e:
            mute.append(base["nome"])
            caselle.append({**base, "allineata": False, "frase": str(e)})
            continue
        scrivere = len(p["da_creare"])
        togliere = len(p["da_cancellare"]) + len(p["vecchi_da_togliere"])
        da_fare += scrivere + togliere
        guarda = bool(p["bloccati"] or p["cambiati_a_mano"])
        if guarda:
            mute.append(base["nome"])
            frase = L(
                "Una regola è stata cambiata a mano in Gmail. Non la tocco finché non la guardiamo insieme.",
                "A rule was changed by hand in Gmail. I won't touch it until we look at it together.",
            )
        elif scrivere or togliere:
            frase = L(
                f"Da portare su Gmail, {_regole(scrivere)} da scrivere e {togliere} da togliere.",
                f"To push to Gmail, {_regole(scrivere)} to write and {togliere} to remove.",
            )
        else:
            frase = L(
                f"Gmail ha esattamente queste regole, {p['voluti']} in tutto.",
                f"Gmail has exactly these rules, {p['voluti']} in all.",
            )
        caselle.append(
            {
                **base,
                "allineata": not (scrivere or togliere or guarda),
                "da_scrivere": scrivere,
                "da_togliere": togliere,
                "frase": frase,
            }
        )

    della_posta = [
        v
        for v in IZ.leggi_storia(STORIA_TUTTA)
        if not str(v.get("azione") or "").startswith("firme-")
    ]
    storia = [
        {"quando": _quando(v.get("quando", "")), "frase": _frase_storia(v)}
        for v in della_posta[-STORIA_VOCI:][::-1]
    ]
    cat_di = {c[0]: c for c in CATEGORIE}
    mittenti = []
    for e in dato["mittenti"]:
        spostabile = not IZ.legate(dato, e["casella"], e["mittente"]) and not (
            e["categoria"] not in IZ.SENZA_REGOLA and not e.get("lista")
        )
        mittenti.append(
            {
                "casella": e["casella"],
                "mittente": e["mittente"],
                "categoria": e["categoria"],
                "mail_90gg": e.get("mail_90gg", 0),
                "spostabile": spostabile,
                "aiuto": _aiuto_mittente(e, cat_di.get(e["categoria"], CATEGORIE[1]), spostabile),
            }
        )
    if mute:
        verdetto = L(f"Da guardare, {', '.join(mute)}.", f"To check, {', '.join(mute)}.")
        if da_fare:
            verdetto += L(
                f" Sulle altre caselle ci sono {_cambi(da_fare)} da portare su Gmail.",
                f" On the other mailboxes there are {_cambi(da_fare)} to push to Gmail.",
            )
    elif da_fare:
        verdetto = (
            L(
                f"C'è {_cambi(da_fare)} da portare su Gmail.",
                f"There is {_cambi(da_fare)} to push to Gmail.",
            )
            if da_fare == 1
            else L(
                f"Ci sono {_cambi(da_fare)} da portare su Gmail.",
                f"There are {_cambi(da_fare)} to push to Gmail.",
            )
        )
    else:
        verdetto = L(
            "Le regole su Gmail sono quelle dell'elenco, su tutte le caselle.",
            "The rules on Gmail match the list, on all mailboxes.",
        )
    testi = {
        **TESTI,
        "sottotitolo": L(
            f"Chi resta in Principale e chi finisce in un'etichetta, sulle tue {len(caselle)} caselle",
            f"Who stays in Primary and who ends up in a label, across your {len(caselle)} mailboxes",
        ),
        "conferma": L(
            f"{_cambi(da_fare).capitalize()} sulle caselle. Prima salvo una copia dei filtri di adesso.",
            f"{_cambi(da_fare).capitalize()} on the mailboxes. First I save a copy of the current filters.",
        ),
        "speciali": (
            L(
                f"Oltre ai mittenti ci sono {len(dato['speciali'])} regole sull'oggetto della mail o sul "
                "dominio, come i codici di accesso, le PEC e le firme chiuse. I mittenti che dipendono da "
                "queste regole non si spostano da qui.",
                f"Besides the senders there are {len(dato['speciali'])} rules on the email subject or on the "
                "domain, such as access codes, certified email (PEC) and closed signatures. The senders that depend on "
                "these rules do not move from here.",
            )
        ),
    }
    return {
        "ok": True,
        "verdetto": verdetto,
        "tono": "attenzione" if (da_fare or mute) else "neutro",

        "tessere": [_tessera_regole(caselle, da_fare)] if caselle else [],
        "da_fare": da_fare,
        "da_guardare": len(mute),
        "caselle": caselle,
        "categorie": [
            {"id": c[0], "nome": c[1], "simbolo": c[2], "colore": c[3], "aiuto": c[4]}
            for c in CATEGORIE
        ],
        "mittenti": mittenti,
        "storia": storia,
        "testi": testi,
    }


def sposta(casella: str, mittente: str, categoria: str, perche: str) -> dict:
    try:
        out = IZ.sposta(
            casella, mittente, categoria, perche, principale=(categoria == "PRINCIPALE")
        )
    except ValueError as e:
        return {"ok": False, "frase": str(e)}
    return {
        "ok": True,
        "frase": L(
            f"{out['mittente']} passa a {_nome_categoria(categoria)}. Su Gmail cambia quando porti le regole.",
            f"{out['mittente']} moves to {_nome_categoria(categoria)}. On Gmail it changes when you push the rules.",
        ),
    }


def applica() -> dict:
    try:
        out = IZ.cmd_applica(IZ.carica(), esegui=True)
    except (
        Exception
    ) as e:
        return {
            "ok": False,
            "frase": L(
                f"Mi sono fermato prima di finire ({type(e).__name__}). Le caselle fatte restano fatte, le vedi negli ultimi cambi.",
                f"I stopped before finishing ({type(e).__name__}). The mailboxes done stay done, you see them in the latest changes.",
            ),
        }
    errori = [
        f"{_nome_casella(c['casella'])}, {c['errore']}" for c in out["caselle"] if c.get("errore")
    ]
    scritte = sum(c.get("creati", 0) for c in out["caselle"])
    tolte = sum(
        len(c.get("togli_vecchi", [])) + c.get("cancella_nostri", 0) for c in out["caselle"]
    )
    frase = L(
        f"Su Gmail ho scritto {_regole(scritte)} e ne ho tolte {tolte}, dopo aver salvato la copia di prima.",
        f"On Gmail I wrote {_regole(scritte)} and removed {tolte}, after saving the earlier copy.",
    )
    if errori:
        return {
            "ok": False,
            "frase": frase + L(" Non ho finito su ", " I did not finish on ") + " ".join(errori),
        }
    return {
        "ok": True,
        "frase": L("Fatto. ", "Done. ")
        + frase
        + L(
            " Valgono per la posta che arriva da adesso.",
            " They apply to mail arriving from now on.",
        ),
    }







VALIDITA_CONTO = 15 * 60




MIE: set[str] = set(dati_propri.carica("sb_posta", "MIE", [], facoltativa=True))
if not MIE:
    MIE = set(titolare.caselle().values())
DOMINI_TEAM: tuple[str, ...] = tuple(
    dati_propri.carica("sb_posta", "DOMINI_TEAM", [], facoltativa=True)
)
_AUTOMATICO = re.compile(
    r"^(?:no-?reply|do-?not-?reply|notifications?|notify|alerts?|mailer(?:-daemon)?|bounces?|system|automated|"
    r"updates?|news(?:letter)?|marketing|hello|info|team|support|billing|accounts?|security)\b",
    re.I,
)
_RICEVUTA = re.compile(
    r"\b(fattura|invoice|receipt|ricevuta|payment|pagamento|order|ordine|abbonamento|subscription)\b",
    re.I,
)
_EVENTO = re.compile(
    r"\b(webinar|evento|event|invito|invitation|conference|summit|fiera|meetup|workshop|forum|save the date)\b",
    re.I,
)
_COLD = re.compile(
    r"\b(partnership|collaborat\w*|quick question|demo|opportunit\w*|proposal|proposta|leads?|seo|growth|"
    r"outreach|backlinks?|guest post|scale your|book a call|15 min|boost|rankings?|recognition|award)\b",
    re.I,
)

_TESTI_AGGIUNTE_1: Coppie = {
    "posta_in_arrivo": ("La posta in arrivo", "The inbox"),
    "aiuto_posta_in_arrivo": (
        "Quante mail ci sono adesso nella posta in arrivo di ogni casella. Questi numeri dicono quanto manca allo zero.",
        "How many emails are in the inbox of each mailbox right now. These numbers tell you how far you are from zero.",
    ),
    "rileggi": ("Rileggi", "Re-read"),
    "aiuto_rileggi": (
        "Rilegge adesso la posta in arrivo delle caselle.",
        "Re-reads the inbox of the mailboxes now.",
    ),
    "aiuto_in_arrivo": ("Mail nella posta in arrivo adesso.", "Emails in the inbox right now."),
    "aiuto_non_lette": (
        "Quante di queste non hai ancora aperto.",
        "How many of these you have not opened yet.",
    ),
    "aiuto_vecchie": (
        "Quante sono lì da più di un mese.",
        "How many have been there for more than a month.",
    ),
    "altre_schede": ("{n} nelle altre schede", "{n} in the other tabs"),
    "aiuto_altre_schede": (
        "Mail in arrivo che Gmail ha messo nelle schede Aggiornamenti, Forum, Social o Promozioni. Se usi solo la scheda Principale, le vedi nella stessa lista.",
        "Incoming mail that Gmail put in the Updates, Forums, Social or Promotions tabs. If you use only the Primary tab, you see them in the same list.",
    ),
    "nuovi": ("Mittenti nuovi", "New senders"),
    "aiuto_nuovi": (
        "Mittenti che hanno mail nella posta in arrivo e che l'elenco delle regole non conosce. Per ognuno c'è una proposta, la confermi tu.",
        "Senders that have mail in the inbox and that the rules list does not know. For each there is a suggestion, you confirm it.",
    ),
    "nessun_nuovo": ("Nessun mittente nuovo nella posta in arrivo.", "No new sender in the inbox."),
    "conferma_proposta": ("Conferma", "Confirm"),
    "aiuto_conferma_proposta": (
        "Lo metti nella categoria proposta, con il perché scritto qui. Su Gmail cambia quando porti le regole.",
        "You put it in the suggested category, with the reason written here. On Gmail it changes when you push the rules.",
    ),
    "aiuto_altra_categoria": ("Scegli tu un'altra categoria.", "You choose another category."),
    "aiuto_mail_in_arrivo": (
        "Le mail di questo mittente nella posta in arrivo adesso.",
        "This sender's emails in the inbox right now.",
    ),
    "conto_non_letto": (
        "La posta in arrivo non si è letta. Riprova con Rileggi.",
        "The inbox was not read. Try again with Re-read.",
    ),
}
TESTI.update(scegli(_TESTI_AGGIUNTE_1))


_TESTI_AGGIUNTE_2: Coppie = {
    "pillola_dashboard": "Dashboard",
    "pillola_arrivo": ("In arrivo", "Inbox"),
    "pillola_nuovi": ("Mittenti nuovi", "New senders"),
    "pillola_mittenti": ("Mittenti", "Senders"),
    "pillola_regole": ("Regole", "Rules"),
    "t_arrivo": ("In arrivo", "In the inbox"),
    "t_arrivo_nota": ("{n} non lette", "{n} unread"),
    "t_arrivo_nota_1": ("1 non letta", "1 unread"),


    "t_arrivo_mute": ("{n} caselle non hanno risposto", "{n} mailboxes didn't answer"),
    "t_arrivo_mute_1": ("1 casella non ha risposto", "1 mailbox didn't answer"),
    "frase_arrivo_mute": (
        "{totale} mail nella posta in arrivo di {lette} caselle su {tutte}, {n} non hanno risposto.",
        "{totale} emails in the inbox of {lette} of {tutte} mailboxes, {n} didn't answer.",
    ),
    "frase_arrivo_mute_1": (
        "{totale} mail nella posta in arrivo di {lette} caselle su {tutte}, 1 non ha risposto.",
        "{totale} emails in the inbox of {lette} of {tutte} mailboxes, 1 didn't answer.",
    ),
    "frase_zero_mute": (
        "Posta in arrivo a zero su {lette} caselle su {tutte}, {n} non hanno risposto.",
        "Inbox at zero on {lette} of {tutte} mailboxes, {n} didn't answer.",
    ),
    "frase_zero_mute_1": (
        "Posta in arrivo a zero su {lette} caselle su {tutte}, 1 non ha risposto.",
        "Inbox at zero on {lette} of {tutte} mailboxes, 1 didn't answer.",
    ),
    "t_vecchie": ("Da più di un mese", "Older than a month"),
    "t_vecchie_nota": ("su {n}", "of {n}"),
    "t_nuovi": ("Mittenti nuovi", "New senders"),
    "t_nuovi_nota": ("aspettano una tua scelta", "wait for your choice"),
    "t_nuovi_nota_1": ("aspetta una tua scelta", "waits for your choice"),
    "t_regole": ("Regole su Gmail", "Rules on Gmail"),
    "t_regole_valore": ("{n} su {tot}", "{n} of {tot}"),
    "t_regole_nota": ("uguali all'elenco", "match the list"),
    "t_regole_cambi": ("{n} cambi", "{n} changes"),
    "t_regole_cambi_1": ("1 cambio", "1 change"),
    "t_regole_cambi_nota": ("da portare", "to push"),
    "riga_nuovi": (
        "{n} mittenti nuovi aspettano una tua scelta ›",
        "{n} new senders wait for your choice ›",
    ),
    "riga_nuovi_1": (
        "1 mittente nuovo aspetta una tua scelta ›",
        "1 new sender waits for your choice ›",
    ),
    "figura_caselle": ("La posta in arrivo, casella per casella", "The inbox, mailbox by mailbox"),
    "figura_tempo": ("La posta in arrivo, ultimi 30 giorni", "The inbox, last 30 days"),
    "figura_adesso": ("Adesso", "Now"),
    "figura_30g": ("30 giorni", "30 days"),
    "legenda_vecchie": ("da più di un mese", "older than a month"),
    "legenda_recenti": ("ultimi 30 giorni", "last 30 days"),
    "serie_vuota": (
        "La storia comincia dalla lettura di oggi. Ogni lettura aggiunge un giorno.",
        "The history starts with today's read. Each read adds a day.",
    ),
    "serie_buchi": ("I giorni senza lettura restano vuoti.", "Days without a read are left empty."),
    "figura_categorie": ("Mittenti per categoria", "Senders by category"),
    "barra_categoria": ("{mittenti} · {mail} in 90 giorni", "{mittenti} · {mail} in 90 days"),
    "mittenti_n": ("{n} mittenti", "{n} senders"),
    "mittenti_1": ("1 mittente", "1 sender"),
    "aiuto_barra_categoria": (
        "Clic per vedere solo questa categoria.",
        "Click to see only this category.",
    ),
    "menu_casella": ("Casella", "Mailbox"),
    "tutto": ("Tutto ›", "All of it ›"),
    "colonna_nuovi": ("Mittenti nuovi con più mail", "New senders with the most mail"),
    "tutti": ("Tutti ›", "All of them ›"),
    "da_decidere_n": ("{n} di mittenti da decidere", "{n} from senders to decide"),
    "mail_n": ("{n} mail", "{n} emails"),
    "mail_1": ("1 mail", "1 email"),
    "non_si_legge_regole": (
        "Le regole delle caselle adesso non si leggono.",
        "The mailbox rules can't be read right now.",
    ),
}
TESTI.update(scegli(_TESTI_AGGIUNTE_2))


def _indirizzo(da: str) -> str:
    m = re.search(r"<([^>]+)>", da or "")
    return (m.group(1) if m else (da or "")).strip().lower()


_SICUREZZA = re.compile(
    r"\b(sicurezza|security|password|sospett\w*|suspicious|verifica il tuo account|account (?:bloccato|locked))\b",
    re.I,
)
_AZIONE = re.compile(
    r"\b(unsuccessful|failed|non riuscit\w*|action required|azione richiesta|scadut\w*|overdue|declined)\b",
    re.I,
)
_FINTA_RISPOSTA = re.compile(r"^\s*(?:\[ext\]\s*)?(?:re|r|fwd?)\s*:", re.I)
_DOMINIO_AUTOMATICO = re.compile(
    r"^(?:notifications?|mail|email|em|news|info|updates?|alerts?)\.", re.I
)


def proposta(indirizzo: str, oggetto: str, lista: bool, scritto_da_owner: bool) -> tuple[str, str]:
    ""


    locale, _, dominio = indirizzo.partition("@")
    if scritto_da_owner:
        return "PRINCIPALE", L(
            "Gli hai scritto tu, quindi resta in vista.", "You wrote to them, so it stays visible."
        )
    if dominio.endswith(DOMINI_TEAM):
        return "PRINCIPALE", L(
            "Scrive da un dominio del gruppo.", "Writes from a domain of your team."
        )
    if _SICUREZZA.search(oggetto):
        return "PRINCIPALE", L(
            "È un avviso di sicurezza, resta in vista.", "It's a security alert, it stays visible."
        )
    if _AZIONE.search(oggetto):
        return (
            "PRINCIPALE",
            L(
                "Chiede di fare qualcosa, per esempio un pagamento non riuscito. Resta in vista.",
                "Asks you to do something, for example a failed payment. It stays visible.",
            ),
        )
    if _FINTA_RISPOSTA.match(oggetto):
        return "@Cold", L(
            "L'oggetto finge una risposta, ma tu non gli hai mai scritto.",
            "The subject fakes a reply, but you never wrote to them.",
        )
    if _COLD.search(oggetto):
        return "@Cold", L(
            "Non gli hai mai scritto e l'oggetto sembra una proposta commerciale.",
            "You never wrote to them and the subject looks like a sales pitch.",
        )
    if _RICEVUTA.search(oggetto):
        return "@Ricevute", L(
            "L'oggetto parla di una fattura, un pagamento o un ordine.",
            "The subject mentions an invoice, a payment or an order.",
        )
    if _EVENTO.search(oggetto):
        return "@Eventi", L(
            "L'oggetto parla di un evento o di un invito.",
            "The subject mentions an event or an invitation.",
        )
    if lista:
        return "@Newsletter", L(
            "La mail ha il link per disiscriversi, è una lista.",
            "The email has an unsubscribe link, it's a mailing list.",
        )
    if _AUTOMATICO.match(locale) or _DOMINIO_AUTOMATICO.match(dominio):
        return "@Notifiche", L(
            "Scrive da un indirizzo automatico.", "Writes from an automated address."
        )
    return (
        "PRINCIPALE",
        L(
            "Sembra una persona e non c'è niente che la metta altrove. Resta in vista finché non decidi.",
            "Looks like a person and nothing puts it elsewhere. It stays visible until you decide.",
        ),
    )


def _servizio(casella: str):
    ""
    import google_accesso
    from googleapiclient.discovery import build

    permessi = ["https://www.googleapis.com/auth/gmail.readonly"]
    cred = google_accesso.credenziali(casella, permessi)
    return build("gmail", "v1", credentials=cred, cache_discovery=False)


_INTESTAZIONI = ["From", "Subject", "List-Unsubscribe", "List-Id"]


def _intestazioni(svc, ids: list[str]) -> list[dict]:
    ""
    msg = svc.users().messages()
    out: list[dict] = []
    for i in range(0, len(ids), 50):
        pezzo = ids[i : i + 50]
        pacco: dict[str, dict] = {}

        def presa(rid, risposta, errore, pacco=pacco):
            if errore is None:
                pacco[rid] = risposta

        b = svc.new_batch_http_request(callback=presa)
        for x in pezzo:
            b.add(
                msg.get(userId="me", id=x, format="metadata", metadataHeaders=_INTESTAZIONI),
                request_id=x,
            )
        IZ.riprova(b)
        for x in pezzo:
            if x not in pacco:
                pacco[x] = IZ.riprova(
                    msg.get(userId="me", id=x, format="metadata", metadataHeaders=_INTESTAZIONI)
                )
        out += [pacco[x] for x in pezzo]
    return out


def leggi_casella(
    casella: str, conosciuti: dict[str, str], ora: float | None = None, svc=None
) -> dict:
    ""
    svc = svc or _servizio(casella)
    msg = svc.users().messages()
    righe = _intestazioni(svc, IZ.cerca_ids(msg, "in:inbox"))
    ora = ora or datetime.now().timestamp()
    conto = {
        "in_arrivo": len(righe),
        "non_lette": 0,
        "altre_schede": 0,
        "oltre_un_mese": 0,
        "da_decidere": 0,
    }
    nuovi: dict[str, dict] = {}
    for r in righe:
        et = r.get("labelIds", [])
        h = {x["name"].lower(): x["value"] for x in r.get("payload", {}).get("headers", [])}
        quando = int(r.get("internalDate", 0))
        conto["non_lette"] += "UNREAD" in et
        conto["altre_schede"] += any(x in et for x in IZ.SCHEDE)
        conto["oltre_un_mese"] += ora - quando / 1000 > 30 * 86400
        da = _indirizzo(h.get("from", ""))
        if not da or da in MIE or da == casella.lower():
            continue
        cat = conosciuti.get(da)
        if cat == "DA DECIDERE":
            conto["da_decidere"] += 1
        if cat is None:
            v = nuovi.setdefault(da, {"mail": 0, "oggetto": "", "data": 0, "lista": False})
            v["mail"] += 1
            v["lista"] = v["lista"] or bool(h.get("list-unsubscribe") or h.get("list-id"))
            if quando > v["data"]:
                v["data"], v["oggetto"] = quando, h.get("subject", "")
    for da, v in nuovi.items():
        v["scritto_da_owner"] = bool(
            IZ.riprova(msg.list(userId="me", q=f"in:sent to:{da}", maxResults=1)).get("messages")
        )
    return {"casella": casella, "conto": conto, "nuovi": nuovi}


def _file_conto():
    return IZ.DIR / "conto-posta.json"


def _leggi_o_errore(casella: str, conosciuti: dict[str, str]):
    try:
        return leggi_casella(casella, conosciuti)
    except Exception as e:
        return {"casella": casella, "errore": type(e).__name__}


def leggi_conto() -> dict:
    dato = IZ.carica()
    caselle = list(dato["caselle"].values())
    conosciuti = {c: {} for c in caselle}
    for e in dato["mittenti"]:
        conosciuti.setdefault(e["casella"], {})[e["mittente"]] = e["categoria"]
    with ThreadPoolExecutor(max_workers=5) as ex:
        letture = list(ex.map(lambda c: _leggi_o_errore(c, conosciuti[c]), caselle))
    return {"letto": datetime.now().isoformat(timespec="seconds"), "caselle": letture}


def _frase_casella(c: dict) -> str:
    n = c["in_arrivo"]
    if n == 0:
        return L("Posta in arrivo a zero.", "Inbox at zero.")
    parti = [
        L(f"{c['non_lette']} non lette", f"{c['non_lette']} unread")
        if c["non_lette"] != 1
        else L("1 non letta", "1 unread")
    ]
    if c["oltre_un_mese"]:
        parti.append(
            L(f"{c['oltre_un_mese']} da più di un mese", f"{c['oltre_un_mese']} older than a month")
        )
    if c["da_decidere"]:
        parti.append(
            L(
                f"{c['da_decidere']} di mittenti da decidere",
                f"{c['da_decidere']} from senders to decide",
            )
        )
    return ", ".join(parti).capitalize() + "."


def componi_conto(grezzo: dict, dato: dict) -> dict:
    caselle, nuovi = [], []
    for c in grezzo["caselle"]:
        nome = _nome_casella(c["casella"])
        if "errore" in c:
            caselle.append(
                {
                    "id": c["casella"],
                    "nome": nome,
                    "letta": False,
                    "in_arrivo": 0,
                    "non_lette": 0,
                    "oltre_un_mese": 0,
                    "altre_schede": 0,
                    "recenti": 0,
                    "da_decidere": 0,
                    "frase": L(
                        "Gmail non ha risposto per questa casella.",
                        "Gmail did not respond for this mailbox.",
                    ),
                }
            )
            continue
        caselle.append(
            {
                "id": c["casella"],
                "nome": nome,
                "letta": True,
                **{
                    k: c["conto"][k]
                    for k in ("in_arrivo", "non_lette", "oltre_un_mese", "altre_schede")
                },

                "recenti": c["conto"]["in_arrivo"] - c["conto"]["oltre_un_mese"],
                "da_decidere": c["conto"].get("da_decidere", 0),
                "frase": _frase_casella({"da_decidere": 0, **c["conto"]}),
            }
        )
        for da, v in c["nuovi"].items():
            cat, perche = proposta(da, v["oggetto"], v["lista"], v.get("scritto_da_owner", False))
            nuovi.append(
                {
                    "casella": c["casella"],
                    "mittente": da,
                    "mail": v["mail"],
                    "oggetto": re.sub(r"^\s*\[ext\]\s*", "", v["oggetto"], flags=re.I),
                    "proposta": cat,
                    "perche": perche,
                    "data": v["data"],
                }
            )
    nuovi.sort(key=lambda x: (-x["mail"], -x["data"]))
    totale = sum(c["in_arrivo"] for c in caselle)
    letto = datetime.fromisoformat(grezzo["letto"])
    giorno = (
        L("oggi", "today")
        if letto.date() == datetime.now().date()
        else _quando(grezzo["letto"]).split(L(" alle", " at"))[0]
    )
    lette = sum(1 for c in caselle if c["letta"])
    mute = len(caselle) - lette
    if mute:

        frase = _conta(
            "frase_zero_mute" if totale == 0 else "frase_arrivo_mute",
            mute,
            totale=totale,
            lette=lette,
            tutte=len(caselle),
        )
    elif totale == 0:
        frase = L("Posta in arrivo a zero su tutte le caselle.", "Inbox at zero on all mailboxes.")
    else:
        frase = L(
            f"{totale} mail nella posta in arrivo delle {len(caselle)} caselle.",
            f"{totale} emails in the inbox of the {len(caselle)} mailboxes.",
        )
    return {
        "ok": True,
        "totale": totale,
        "frase": frase,
        "letto": L(f"Letta {giorno} alle {letto:%H:%M}.", f"Read {giorno} at {letto:%H:%M}."),
        "caselle": caselle,
        "nuovi": nuovi,
        "tessere": _tessere_conto(caselle, len(nuovi)),
        "riga_nuovi": _conta("riga_nuovi", len(nuovi)) if nuovi else "",
    }


def _tessere_conto(caselle: list[dict], n_nuovi: int) -> list[dict]:
    ""

    totale = sum(c["in_arrivo"] for c in caselle)
    non_lette = sum(c["non_lette"] for c in caselle)
    vecchie = sum(c["oltre_un_mese"] for c in caselle)
    mute = sum(1 for c in caselle if not c["letta"])

    if mute:
        nota_arrivo = _conta("t_arrivo_mute", mute)
    else:
        nota_arrivo = _conta("t_arrivo_nota", non_lette) if non_lette else ""
    return [
        _tessera(
            "in_arrivo",
            TESTI["t_arrivo"],
            str(totale),
            nota_arrivo,
            "attenzione" if mute else "neutro",
            "arrivo",
        ),
        _tessera(
            "oltre_un_mese",
            TESTI["t_vecchie"],
            str(vecchie),
            _testo("t_vecchie_nota", n=totale) if totale else "",
            "neutro",
            "arrivo",
        ),
        _tessera(
            "nuovi",
            TESTI["t_nuovi"],
            str(n_nuovi),
            _conta("t_nuovi_nota", n_nuovi) if n_nuovi else "",
            "neutro",
            "nuovi",
        ),
    ]








SERIE_GIORNI = 30
SERIE_TETTO_GIORNI = 90
_NUMERI_SERIE = ("in_arrivo", "non_lette", "oltre_un_mese")


def _file_serie() -> Path:
    return IZ.DIR / "conto-storia.jsonl"


def _righe_serie() -> list[dict]:
    ""


    p = _file_serie()
    if not p.exists():
        return []
    try:
        grezzo = p.read_bytes()
    except OSError:
        return []
    out = []
    for riga in grezzo.splitlines():
        try:
            r = json.loads(riga.decode("utf-8"))

        except Exception:  # noqa: BLE001
            continue
        if _riga_serie_buona(r):
            out.append(r)
    return out


def _riga_serie_buona(r: object) -> bool:
    ""


    if not isinstance(r, dict) or not isinstance(r.get("letto"), str):
        return False
    caselle = r.get("caselle")
    return isinstance(caselle, list) and all(
        isinstance(c, dict) and isinstance(c.get("casella"), str) for c in caselle
    )


def scrivi_serie(grezzo: dict) -> None:
    ""

    riga = {
        "letto": grezzo["letto"],
        "caselle": [
            {"casella": c["casella"], **{k: int(c["conto"][k]) for k in _NUMERI_SERIE}}
            for c in grezzo["caselle"]
            if "errore" not in c and "conto" in c
        ],
    }
    limite = (
        datetime.fromisoformat(grezzo["letto"]) - timedelta(days=SERIE_TETTO_GIORNI)
    ).isoformat(timespec="seconds")
    with IZ.lucchetto():
        righe = [r for r in _righe_serie() if r["letto"] >= limite] + [riga]
        IZ._scrivi_atomico(
            _file_serie(), "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in righe)
        )


def serie_conto(
    caselle: list[tuple[str, str]], ora: datetime | None = None, righe: list[dict] | None = None
) -> dict:
    ""

    oggi = (ora or datetime.now()).date()
    giorni = [
        (oggi - timedelta(days=SERIE_GIORNI - 1 - i)).isoformat() for i in range(SERIE_GIORNI)
    ]
    dentro = set(giorni)
    per_giorno: dict[str, dict[str, int]] = {}
    for r in sorted(_righe_serie() if righe is None else righe, key=lambda r: r["letto"]):
        g = r["letto"][:10]
        if g not in dentro or not isinstance(r.get("caselle"), list):
            continue
        giorno = per_giorno.setdefault(g, {})
        for c in r["caselle"]:
            n = c.get("in_arrivo") if isinstance(c, dict) else None
            if isinstance(n, int) and not isinstance(n, bool):
                giorno[c.get("casella")] = n
    letti = [g for g in giorni if per_giorno.get(g)]
    buchi = bool(letti) and any(not per_giorno.get(g) for g in giorni if g > letti[0])



    vuota = not letti or letti == [giorni[-1]]
    return {
        "giorni": giorni,
        "caselle": [
            {"id": cid, "nome": nome, "punti": [per_giorno.get(g, {}).get(cid) for g in giorni]}
            for cid, nome in caselle
        ],
        "giorni_letti": len(letti),
        "frase_vuota": TESTI["serie_vuota"] if vuota else "",
        "frase_buchi": TESTI["serie_buchi"] if buchi else "",
    }


def conto(rileggi: bool = False) -> dict:
    ""
    grezzo = None
    p = _file_conto()
    if not rileggi and p.exists():
        try:
            g = json.loads(p.read_text())
            if (
                datetime.now().timestamp() - datetime.fromisoformat(g["letto"]).timestamp()
                < VALIDITA_CONTO
            ):
                grezzo = g
        except (json.JSONDecodeError, KeyError, ValueError):
            grezzo = None
    if grezzo is None:
        grezzo = leggi_conto()
        IZ._scrivi_atomico(p, json.dumps(grezzo, ensure_ascii=False))
        try:
            scrivi_serie(grezzo)
        except (OSError, ValueError, KeyError, TypeError):
            pass
    out = componi_conto(grezzo, IZ.carica())
    caselle = [(c["id"], c["nome"]) for c in out["caselle"]]
    try:
        out["serie"] = serie_conto(caselle)
    except (OSError, ValueError, KeyError, TypeError):
        out["serie"] = serie_conto(
            caselle, righe=[]
        )
    return out


def conferma_nuovo(casella: str, mittente: str, categoria: str, perche: str) -> dict:
    ""

    out = sposta(casella, mittente, categoria, perche)
    if out["ok"] and _file_conto().exists():
        try:
            g = json.loads(_file_conto().read_text())
            for c in g["caselle"]:
                if c["casella"] == casella and "nuovi" in c:
                    c["nuovi"].pop(mittente.lower().strip(), None)
            IZ._scrivi_atomico(_file_conto(), json.dumps(g, ensure_ascii=False))
        except (json.JSONDecodeError, KeyError):
            _file_conto().unlink(missing_ok=True)
    return out
