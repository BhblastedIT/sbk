""

























from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path


QUI = Path(__file__).resolve().parent
_TOOLS = str(QUI.parent)
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)

import primo_avvio as PA  # noqa: E402
import primo_avvio_domande as R  # noqa: E402

if str(QUI) not in sys.path:
    sys.path.append(str(QUI))
from sb_lingua import L  # noqa: E402


GESTI = ("stato", "a-secco", "salva")


def _stato_domande(cartella: Path) -> tuple[list[dict], bool]:
    ""
    per_domanda: dict[str, list[str]] = {}
    for v in PA.stati_controllo(cartella):
        per_domanda.setdefault(v["domanda"], []).append(v["stato"])
    domande = json.loads(PA.domande_json())
    completo = True
    for d in domande:
        stati = per_domanda.get(d["id"], [])
        mancano = sum(1 for s in stati if s in PA.STATI_MANCANTI)
        if mancano:
            completo = False
            d["stato"] = "manca"
        elif "ok" in stati:
            d["stato"] = "fatta"
        else:
            d["stato"] = "vuota"
        d["mancano"] = mancano
    return domande, completo


def stato() -> dict:
    ""
    cartella = PA.dati_propri.cartella()
    domande, completo = _stato_domande(cartella)
    return {
        "ok": True,
        "completo": completo,
        "scrive": not PA._scrittura_negata(cartella),
        "domande": domande,
    }


def _frase_della_forma(forma: str) -> str:
    ""
    if forma == "caselle":
        return L(
            "Ogni casella vuole un nome breve e un indirizzo come nome@example.com.",
            "Each address needs a short label and an address like name@example.com.",
        )
    if forma == "elenco-caselle":
        return L(
            "Ogni voce deve essere un indirizzo come nome@example.com.",
            "Each entry must be an address like name@example.com.",
        )
    if forma == "elenco-domini":
        return L(
            "Ogni voce deve essere un dominio come example.com.",
            "Each entry must be a domain like example.com.",
        )
    return L(
        "Questa risposta non si legge: scrivila su una riga sola.",
        "This answer cannot be read: write it on a single line.",
    )


def _errori_per_domanda(errori: list[str], grezze: dict) -> list[dict]:
    ""

    domande = {d.id: d for d in R.DOMANDE}
    out = []
    for e in errori:
        id_ = next((i for i in domande if f"«{i}»" in e or f"“{i}”" in e), "")
        if not id_:
            out.append({"domanda": "", "frase": e, "dettaglio": e})
            continue
        d = domande[id_]
        grezza = grezze.get(id_)
        if d.obbligatoria and PA._vuota(grezza):
            frase = L("Questa risposta serve.", "This answer is needed.")
        elif d.forma == "voce-di-caselle" and PA._vuota(grezze.get("caselle")):
            frase = L(
                "Per cambiare la principale riscrivi anche le caselle.",
                "To change the main one, write the addresses again too.",
            )
        elif d.forma == "voce-di-caselle" and isinstance(grezza, str) and grezza.strip():
            frase = L(
                "Non è il nome breve di una delle caselle scritte sopra.",
                "It is not the label of one of the addresses written above.",
            )
        else:
            frase = _frase_della_forma(d.forma)
        out.append({"domanda": id_, "frase": frase, "dettaglio": e})
    return out


def _piano_per_app(voci: list[dict]) -> list[dict]:
    ""
    return [
        {
            "file": v["file"],
            "esiste": bool(v["esiste"]),
            "nuove": list(v["nuove"]),
            "uguali": list(v["uguali"]),
            "diverse": list(v["diverse"]),
            "sostituite": list(v["sostituite"]),
            "da_scrivere": v["testo"] is not None,
        }
        for v in voci
    ]


def con_risposte(gesto: str, da: str, sostituisci: bool = False) -> dict:
    ""
    try:
        grezze = json.loads(Path(da).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {
            "ok": False,
            "fermo": L("il file delle risposte non si legge (", "the answers file cannot be read (")
            + type(e).__name__
            + ")",
        }
    if not isinstance(grezze, dict):
        return {
            "ok": False,
            "fermo": L(
                "il file delle risposte non e' un oggetto JSON",
                "the answers file is not a JSON object",
            ),
        }
    cartella = PA.dati_propri.cartella()
    risposte, errori = PA.completa(grezze, PA.domande_gia_date(cartella))
    if errori:
        return {"ok": False, "errori": _errori_per_domanda(errori, grezze)}
    try:
        voci = PA.piano(cartella, PA.valori_per_file(risposte), sostituisci)
        out = {
            "ok": True,
            "scritto": False,
            "file": _piano_per_app(voci),
            "da_scrivere": sum(1 for v in voci if v["testo"] is not None),
            "diverse": sum(len(v["diverse"]) for v in voci),
        }
        if gesto == "a-secco":
            return out
        negata = PA._scrittura_negata(cartella)
        if negata:
            raise PA.Fermo(negata)

        with contextlib.redirect_stdout(io.StringIO()):
            scritti = PA.scrivi(cartella, voci)
    except PA.Fermo as e:
        return {"ok": False, "fermo": str(e)}
    domande, completo = _stato_domande(cartella)
    out.update(scritto=True, file_scritti=scritti, completo=completo, domande=domande)
    return out


def esegui(gesto: str, da: str | None = None, sostituisci: bool = False) -> dict:
    ""
    if gesto == "stato":
        return stato()
    if gesto in ("a-secco", "salva"):
        if not da:
            return {
                "ok": False,
                "fermo": L(
                    "manca il file delle risposte (--da)", "the answers file is missing (--da)"
                ),
            }
        return con_risposte(gesto, da, sostituisci)
    return {"ok": False, "fermo": L(f"gesto sconosciuto: {gesto}", f"unknown action: {gesto}")}
