""
















from __future__ import annotations

from dataclasses import dataclass

PREFISSO_NON_CHIUSI = "non chiusi: "
NESSUNO = "nessuno"

FINE = "FINE"
FINE_A_MANO = "FULL RUN CONCLUSO"
FERMATO = "FERMATO"




FINI = (FINE, "END")
FERMATI = (FERMATO, "STOPPED")
PREFISSI_NON_CHIUSI = (PREFISSO_NON_CHIUSI, "not closed: ")
NESSUNI = (NESSUNO, "none")



INIZI = ("INIZIO", "START")
TENTATIVI = ("tent.", "attempt.")
RIPRESI = ("ripreso", "resumed")
SOLI_L0 = ("solo L0", "L0 only")
POI_TUTTO = ("poi-tutto", "then-all")


@dataclass(frozen=True)
class Fine:
    ""


    presente: bool = False

    fermato: bool = False

    con_elenco: bool = False

    non_chiusi: tuple[str, ...] = ()

    ora: str | None = None

    def campo_di_prima(self) -> str:
        ""
        if not self.con_elenco:
            return ""
        return ", ".join(self.non_chiusi) or NESSUNO


def e_fine(campo: str) -> bool:
    ""
    return campo in FINI


def e_riga_di_fine(campi: list[str]) -> bool:
    return len(campi) > 1 and (e_fine(campi[1]) or campi[1].startswith(FINE_A_MANO))


def elenco(valore: str) -> tuple[str, ...]:
    ""
    valore = valore.strip()
    if not valore or valore in NESSUNI:
        return ()
    return tuple(x.strip() for x in valore.split(",") if x.strip())


def leggi_fine(campi: list[str] | None) -> Fine:
    ""

    if not campi:
        return Fine()
    valore = next((x for x in reversed(campi) if x.startswith(PREFISSI_NON_CHIUSI)), None)
    prefisso = next((p for p in PREFISSI_NON_CHIUSI if valore and valore.startswith(p)), "")
    return Fine(
        presente=True,
        fermato=len(campi) > 2 and campi[2] in FERMATI,
        con_elenco=valore is not None,
        non_chiusi=elenco(valore.removeprefix(prefisso)) if valore else (),
        ora=campi[0] or None,
    )


def ultima_fine(righe: list[str]) -> Fine:
    ""
    for riga in reversed(righe):
        campi = riga.split("\t")
        if e_riga_di_fine(campi):
            return leggi_fine(campi)
    return Fine()
