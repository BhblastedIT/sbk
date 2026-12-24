""
















from __future__ import annotations

import os
import sys




if os.path.dirname(os.path.realpath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))



from sb_lingua import Coppie, inglese, scegli  # noqa: E402, F401


ESITI = ("to do", "backlog", "roadmap", "in lavorazione", "tenuto", "scartato")

CON_TASK = ("to do", "backlog", "roadmap")


_ESITI_PAROLE: Coppie = {
    "to do": ("una cosa da fare", "something to do"),
    "backlog": ("da fare, non adesso", "to do, not now"),
    "roadmap": ("una funzione per la roadmap", "a roadmap feature"),
    "in lavorazione": ("da approfondire qui", "to dig into here"),
    "tenuto": ("da tenere come riferimento", "to keep as a reference"),
    "scartato": ("non serve", "not needed"),
}
ESITI_PAROLE = scegli(_ESITI_PAROLE)

ATTIVITA = (
    "prodotto",
    "marketing",
    "contenuti",
    "social",
    "sito",
    "ecommerce",
    "vendite",
    "operativo",
    "altro",
)
CHI = ("team", "owner")



_FRASI: Coppie = {
    "delicato": (
        "È una cosa delicata, dove metterla lo decidi tu",
        "It's a sensitive item, you decide where to put it",
    ),
    "senza_progetto": (
        "lo spunto non ha ancora un progetto",
        "the item doesn't have a project yet",
    ),
}
FRASI = scegli(_FRASI)


def destinazione(esito, progetto="", attivita="", chi="team", delicato=False):
    ""



    out = {"esito": esito, "crea_task": False, "nota": ""}
    if esito not in CON_TASK:
        return out
    if delicato:
        out["nota"] = FRASI["delicato"]
        return out
    out["crea_task"] = True
    return out
