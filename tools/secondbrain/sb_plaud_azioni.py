#!/usr/bin/env python3
""





















from __future__ import annotations

import json
import re
import sys

import sb_plaud
from sb_lingua import Coppie, F, L, scegli



_PULSANTI: Coppie = {
    "si": ("Sì", "Yes"),
    "no": ("No", "No"),
    "rumore": ("Rumore", "Noise"),
    "cameriere": ("Cameriere", "Waiter"),
    "mista": ("Più persone", "Several people"),
    "non-cera": ("Non c'era", "Wasn't there"),
    "non-so": ("Non so", "Don't know"),
}
PULSANTI = scegli(_PULSANTI)



SONO_IO = {"io", "me", "tu", "owner", "sono io", "sei tu"}
NON_NOMI = {
    "non so",
    "non lo so",
    "boh",
    "forse",
    "nessuno",
    "piu persone",
    "piu voci",
    "mista",
    "voce mista",
    "non c'era",
}
NOME_OWNER = sb_plaud.NOME_OWNER


def _no(messaggio: str) -> dict:
    return {"ok": False, "registrata": False, "id": "", "messaggio": messaggio}


def _opzioni(argv: list[str]) -> tuple[list[str], dict[str, str]]:
    ""

    posti, opz = [], {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--") and "=" in a:
            k, _, v = a[2:].partition("=")
            opz[k] = v
        elif a.startswith("--"):
            opz[a[2:]] = argv[i + 1] if i + 1 < len(argv) else ""
            i += 1
        else:
            posti.append(a)
        i += 1
    return posti, opz


def _esiste(file_id: str, slot: str) -> bool:
    ""
    try:
        q = json.loads(sb_plaud.QUADRO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return any(
        r.get("id") == file_id and any(v.get("voce") == slot for v in r.get("voci") or [])
        for r in q.get("registrazioni") or []
    )


def _cosa_dice(d: dict, esito: str, opz: dict[str, str], pc) -> tuple[dict, str] | str:
    ""
    proposto = (d.get("nome_proposto") or "").strip()

    def detto(nome: str) -> dict:
        ""
        np_ = pc.non_persona(nome)
        riga = {"non_persona": np_} if np_ else {"nome": nome}

        a, b = set(pc.norm(proposto).split()), set(pc.norm(nome).split())
        if proposto and not np_ and not (a <= b or b <= a):
            riga["non_e"] = proposto
        return riga

    if esito == "si":
        return detto(proposto), PULSANTI[esito]
    if esito == "no":
        return {"non_e": proposto}, PULSANTI[esito]
    if esito == "scelta":
        scelte = d.get("scelte") or []
        n = opz.get("scelta", "")
        if not n.isdecimal() or not 1 <= int(n) <= len(scelte):
            return L(
                "La scelta non è fra quelle della domanda. Non ho scritto niente.",
                "That choice isn't among the ones in the question. I didn't write anything.",
            )
        nome = scelte[int(n) - 1]
        return detto(nome), f"{n}, {nome}"
    if esito == "altro":
        nome = " ".join((opz.get("nome") or "").split()).strip(" .,;")
        if not pc.norm(nome) or not any(c.isalpha() for c in nome):
            return L(
                "Manca il nome. Scrivilo e riprova.", "The name is missing. Write it and try again."
            )
        if pc.norm(nome) in SONO_IO:
            nome = NOME_OWNER
        elif pc.norm(nome) in NON_NOMI or re.fullmatch(r"speaker \d+", pc.norm(nome)):
            return L(
                "Questo non è un nome. Scrivi nome e cognome, o premi un altro pulsante.",
                "This isn't a name. Write a first and last name, or press another button.",
            )
        return detto(nome), f"Un altro nome, {nome}"
    if esito in ("rumore", "cameriere"):
        return {"non_persona": esito}, PULSANTI[esito]
    if esito == "mista":
        return {"voce_mista": True}, PULSANTI[esito]
    if esito == "non-cera":
        return {"non_e": proposto, "non_c_era": proposto}, PULSANTI[esito]
    return {"non_so": True}, PULSANTI["non-so"]


def rispondi(argv: list[str], pc) -> dict:
    posti, opz = _opzioni(argv)
    esito = opz.get("esito", "")
    if len(posti) != 1 or esito not in sb_plaud.ESITI:
        return _no(
            L(
                "Questa risposta non la conosco. Non ho scritto niente.",
                "I don't know this answer. I didn't write anything.",
            )
        )
    if not sb_plaud.DOMANDE.exists():
        return _no(
            L(
                "Le domande non ci sono ancora. Nascono col prossimo giro di misura.",
                "The questions aren't here yet. They're born with the next measurement round.",
            )
        )
    doc = sb_plaud._json(sb_plaud.DOMANDE, {})
    d = next(
        (x for x in doc.get("domande") or [] if isinstance(x, dict) and x.get("id") == posti[0]),
        None,
    )
    if d is None:
        return _no(
            L(
                "Questa domanda non c'è più. Rileggi e guarda quelle nuove.",
                "This question is gone. Re-read and look at the new ones.",
            )
        )
    st = pc.stato(p=sb_plaud.CONFERME)
    if st["risposte"].get(d["id"]):
        return _no(
            L(
                "A questa domanda hai già risposto. Per cambiare, prima annulla.",
                "You've already answered this question. To change it, cancel first.",
            )
        )
    file_id, slot = d.get("file_id") or "", d.get("slot") or ""
    ammessi = sb_plaud.esiti_domanda(d, pc.non_persona)
    if esito == "testo" and "testo" in ammessi:


        testo = " ".join((opz.get("nome") or "").split()).strip()
        if len(testo) < 2:
            return _no(
                L(
                    "Manca la risposta. Scrivila e riprova.",
                    "The answer is missing. Write it and try again.",
                )
            )
        try:
            riga = pc.aggiungi_libera(
                testo, via="app", da=d["id"], file_id=file_id, p=sb_plaud.CONFERME
            )
        except (pc.RigaNonValida, OSError) as e:
            print(f"sb_plaud_azioni: {type(e).__name__}: {e}", file=sys.stderr)
            return _no(
                L(
                    "Non è andata, la risposta non si è potuta scrivere. Riprova.",
                    "It didn't go through, the answer couldn't be written. Try again.",
                )
            )
        if not any(r["id"] == riga["id"] for r in pc.tutte_libere(sb_plaud.CONFERME)):
            return {"ok": False, "registrata": False, "id": riga["id"],
                    "messaggio": L("Non so se è andata. Rileggi le domande prima di rifarla.", "I don't know if it went through. Re-read the questions before doing it again.")}
        return {"ok": True, "registrata": True, "id": riga["id"],
                "messaggio": L("Registrata. La leggo e la porto nei nomi al prossimo giro.", "Recorded. I'll read it and carry it into the names at the next round.")}
    if ammessi == ["testo"]:
        return _no(
            L(
                "Qui serve una risposta a parole, scrivila nel campo della domanda. Non ho scritto niente.",
                "This needs an answer in words, write it in the question's field. I didn't write anything.",
            )
        )
    if sb_plaud.gia_detto(d, st["voci"].get((file_id, slot)), st["assenti"].get(file_id)):
        return _no(
            L(
                "A questa hai già risposto per un'altra strada. Rileggi e guarda le domande nuove.",
                "You've already answered this one another way. Re-read and look at the new questions.",
            )
        )
    if not _esiste(file_id, slot):
        return _no(
            L(
                "Questo speaker non c'è più fra le registrazioni. Non ho scritto niente.",
                "This speaker is gone from the recordings. I didn't write anything.",
            )
        )
    if esito not in ammessi:
        return _no(
            L(
                "Questa risposta non vale per questa domanda. Non ho scritto niente.",
                "This answer doesn't apply to this question. I didn't write anything.",
            )
        )
    cosa = _cosa_dice(d, esito, opz, pc)
    if isinstance(cosa, str):
        return _no(cosa)
    campi, testo = cosa
    riga = {"file_id": file_id, "slot": slot, **campi, "via": "app", "da": d["id"], "testo": testo}
    return _scrivi(lambda: pc.aggiungi([riga], p=sb_plaud.CONFERME)[0], pc, sb_plaud.frase_risposta)



ESITI_VOCE = ("si", "no", "io", "altro", "rumore", "cameriere", "mista", "non-cera")


def voce(argv: list[str], pc) -> dict:
    ""


    posti, opz = _opzioni(argv)
    esito = opz.get("esito", "")
    if len(posti) != 2 or esito not in ESITI_VOCE:
        return _no(
            L(
                "Questa risposta non la conosco. Non ho scritto niente.",
                "I don't know this answer. I didn't write anything.",
            )
        )
    file_id, slot = posti
    proposto = " ".join((opz.get("proposto") or "").split())
    if esito in ("si", "no", "non-cera") and not proposto:
        return _no(
            L(
                "Qui non c'è un nome da confermare. Scrivilo con «Un altro nome».",
                "There's no name to confirm here. Use “Another name” to type it in.",
            )
        )
    if not _esiste(file_id, slot):
        return _no(
            L(
                "Questo speaker non c'è più fra le registrazioni. Non ho scritto niente.",
                "This speaker is gone from the recordings. I didn't write anything.",
            )
        )
    chiave = sb_plaud.chiave_voce(file_id, slot)
    st = pc.stato(p=sb_plaud.CONFERME)
    if st["risposte"].get(chiave):
        return _no(
            L(
                "Su questo speaker hai già risposto da qui. Per cambiare, prima annulla.",
                "You've already answered on this speaker from here. To change it, cancel first.",
            )
        )
    if esito == "io":
        esito, opz = "altro", {**opz, "nome": NOME_OWNER}
    cosa = _cosa_dice({"nome_proposto": proposto}, esito, opz, pc)
    if isinstance(cosa, str):
        return _no(cosa)
    campi, testo = cosa
    if opz.get("nome") == NOME_OWNER and esito == "altro":
        testo = "Sono io"
    riga = {"file_id": file_id, "slot": slot, **campi, "via": "app", "da": chiave, "testo": testo}
    return _scrivi(lambda: pc.aggiungi([riga], p=sb_plaud.CONFERME)[0], pc, sb_plaud.frase_risposta)


def annulla(argv: list[str], pc) -> dict:
    posti, _ = _opzioni(argv)
    if len(posti) != 1:
        return _no(
            L(
                "Non so quale risposta annullare. Non ho scritto niente.",
                "I don't know which answer to cancel. I didn't write anything.",
            )
        )
    st = pc.stato(p=sb_plaud.CONFERME)
    per_id = {r["id"]: r for r in pc.leggi(sb_plaud.CONFERME)}
    vive = {i for ids in st["risposte"].values() for i in ids}
    chiesta = posti[0]
    detta = per_id.get(chiesta) or {}
    if detta and not detta.get("ritira") and detta.get("via") != "app":
        return _no(
            L(
                "Questa risposta l'hai data in chat, si corregge in chat.",
                "You gave this answer in chat, it's corrected in chat.",
            )
        )
    da = chiesta if chiesta in st["risposte"] else detta.get("da") or ""
    if chiesta not in vive and chiesta not in st["risposte"]:
        return _no(
            L(
                "Questa risposta non c'è o l'hai già annullata.",
                "This answer isn't there or you've already cancelled it.",
            )
        )

    righe = [i for i in st["risposte"].get(da) or [] if (per_id.get(i) or {}).get("via") == "app"]
    if not righe:
        return _no(
            L(
                "Questa risposta l'hai data in chat, si corregge in chat.",
                "You gave this answer in chat, it's corrected in chat.",
            )
        )
    esito = _no("")
    for i in righe:
        esito = _scrivi(lambda i=i: pc.ritira(i, via="app", da=da, testo="Annulla", p=sb_plaud.CONFERME), pc,
                        lambda _r: L("Annullata. La domanda torna da rispondere.", "Cancelled. The question goes back to be answered."))
        if not esito["registrata"]:
            return esito
    if pc.stato(p=sb_plaud.CONFERME)["risposte"].get(da):
        esito["messaggio"] = L(
            "Annullata quella data da qui. Resta quella che hai dato in chat.",
            "Cancelled the one given from here. The one you gave in chat stays.",
        )
    return esito


def _scrivi(fa, pc, frase) -> dict:
    ""
    try:
        riga = fa()
    except pc.RigaNonValida as e:
        print(
            F(f"sb_plaud_azioni: riga rifiutata, {e}", f"sb_plaud_azioni: line rejected, {e}"),
            file=sys.stderr,
        )
        return _no(
            L(
                "La risposta non si può scrivere così. Non ho scritto niente.",
                "The answer can't be written this way. I didn't write anything.",
            )
        )
    except OSError as e:
        print(f"sb_plaud_azioni: {type(e).__name__}: {e}", file=sys.stderr)
        return _no(
            L(
                "Non è andata, la risposta non si è potuta scrivere. Riprova.",
                "It didn't go through, the answer couldn't be written. Try again.",
            )
        )
    scritta = any(r["id"] == riga["id"] for r in pc.leggi(sb_plaud.CONFERME))
    if not scritta:
        return {"ok": False, "registrata": False, "id": riga["id"],
                "messaggio": L("Non so se è andata. Rileggi le domande prima di rifarla.", "I don't know if it went through. Re-read the questions before doing it again.")}
    return {"ok": True, "registrata": True, "id": riga["id"], "messaggio": frase(riga)}


def esegui(argv: list[str]) -> dict:
    ""
    verbo = argv[0] if argv else ""
    if verbo not in ("domande", "rispondi", "annulla", "voce"):
        return _no(
            L(
                "Questo gesto non lo conosco. Non ho scritto niente.",
                "I don't know this gesture. I didn't write anything.",
            )
        )
    pc = sb_plaud.pl_conferme()
    if pc is None:
        return _no(
            L(
                "Le risposte da qui non si possono scrivere adesso. Scrivile in chat.",
                "Answers from here can't be written right now. Write them in chat.",
            )
        )
    try:
        return _fai(verbo, argv[1:], pc)
    except Exception as e:

        print(f"sb_plaud_azioni: {verbo}, {type(e).__name__}: {e}", file=sys.stderr)
        return _no(
            L(
                "Non so se è andata. Rileggi le domande prima di rifarla.",
                "I don't know if it went through. Re-read the questions before doing it again.",
            )
        )


def _fai(verbo: str, argv: list[str], pc) -> dict:
    if verbo == "domande":
        domande = sb_plaud._domande(sb_plaud._risposte())
        if domande is None:
            return _no(
                L(
                    "Le domande non ci sono ancora. Nascono col prossimo giro di misura.",
                    "The questions aren't here yet. They're born with the next measurement round.",
                )
            )
        return {"ok": True, "domande": domande, "testi": sb_plaud.TESTI}
    return {"rispondi": rispondi, "annulla": annulla, "voce": voce}[verbo](argv, pc)


def main(argv: list[str]) -> int:
    print(json.dumps(esegui(argv[1:]), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
