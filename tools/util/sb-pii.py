#!/usr/bin/env python3
"""Pre-commit guard: real bank account numbers (IBANs whose check digit validates) must not enter the repo.

Usage:
    python tools/util/sb-pii.py <file> ...    check these files
    python tools/util/sb-pii.py --all         check every file tracked by git (--tutto is an alias)

A fake value for a fixture must NOT pass the check digit. A real one that has to stay is declared on its line
with `# pii-ok: <why>`.
"""








































































from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path



def _non_si_aprono() -> tuple[str, ...]:
    return ()




def _e_chiuso(percorso, chiusi) -> bool:
    ""

    p = Path(percorso).as_posix()
    return any(p == c or p.endswith("/" + c) for c in chiusi)





IBAN_RE = re.compile(r"(?<![A-Z0-9])([A-Z]{2}[0-9]{2}[A-Z0-9]{11,30})(?![A-Z0-9])")




IBAN_LARGO_RE = re.compile(
    r"(?<![A-Za-z0-9])([A-Za-z]{2}[0-9]{2}(?: ?[A-Za-z0-9]){11,40})(?![A-Za-z0-9])"
)



VIA_DUSCITA = re.compile(r"(?:#|<!--)\s*pii-ok:(.*)$", re.I)

PAROLE_DEL_MOTIVO = 3










CARTELLE_GREZZE = ("materiali", "raw")



SALTA_SUFFISSI = {
    ".parquet",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".pdf",
    ".zip",
    ".gz",
    ".db",
    ".sqlite",
    ".ico",
    ".woff",
    ".woff2",
    ".lock",
}


def _mod97(iban: str) -> int:
    ""

    ruotato = iban[4:] + iban[:4]
    cifre = "".join(str(int(c, 36)) for c in ruotato)
    resto = 0
    for c in cifre:
        resto = (resto * 10 + int(c)) % 97
    return resto


def e_un_conto_vero(candidato: str) -> bool:
    ""




    if not (15 <= len(candidato) <= 34):
        return False
    try:
        return _mod97(candidato) == 1
    except ValueError:
        return False


def dichiarata(riga: str, pezzo: bool = False) -> bool:
    ""



    m = VIA_DUSCITA.search(riga)
    if not m:
        return False
    motivo = _RARI.split(m.group(1), 1)[0] if pezzo else m.group(1)
    fine_commento = motivo.find("-->")
    if fine_commento >= 0:
        motivo = motivo[:fine_commento]
    return len(motivo.split()) >= PAROLE_DEL_MOTIVO



_FIRME = (
    (b"\xff\xfe\x00\x00", "utf-32-le"),
    (b"\x00\x00\xfe\xff", "utf-32-be"),
    (b"\xff\xfe", "utf-16-le"),
    (b"\xfe\xff", "utf-16-be"),
)


def _testo(dati: bytes) -> str:
    ""

    return _testi(dati)[0]


def _testi(dati: bytes) -> list[str]:
    ""






    for firma, codifica in _FIRME:
        if dati.startswith(firma):
            return [dati[len(firma) :].decode(codifica, errors="replace"), dati.decode("latin-1")]
    try:
        return [dati.decode("utf-8")]
    except UnicodeDecodeError:
        return [dati.decode("latin-1")]



_IN_CIFRE = str.maketrans({chr(c): str(c - 55) for c in range(ord("A"), ord("Z") + 1)})


def _prefisso_valido(pezzo: str) -> tuple[int, str] | None:
    ""







    tagli = [len(pezzo)] + [i for i in range(len(pezzo) - 1, 0, -1) if pezzo[i] == " "]
    for fine in tagli:
        candidato = pezzo[:fine].replace(" ", "").upper()
        if not 15 <= len(candidato) <= 34:
            continue
        if (
            candidato.isascii()
            and candidato.isalnum()
            and int((candidato[4:] + candidato[:4]).translate(_IN_CIFRE)) % 97 != 1
        ):
            continue
        if e_un_conto_vero(candidato):
            return fine, candidato
    return None


def _larghi(pezzi: list[tuple[str, frozenset[str]]]) -> list[str]:
    ""
















    esiti: list[str] = []

    posti: list[tuple[int, int]] = []



    da_continuare: list[int] = []
    i = -1
    for pezzo, presi in pezzi:
        i += 1
        for m in IBAN_LARGO_RE.finditer(pezzo):
            if IBAN_RE.fullmatch(m.group(1)):
                continue
            trovato = _prefisso_valido(m.group(1))
            if trovato is None:
                continue
            if not da_continuare or da_continuare[-1] != i:
                da_continuare.append(i)
            if trovato[1] not in presi:
                esiti.append(trovato[1])
                posti.append((i, m.start(1)))
    if not da_continuare:
        return esiti
    detti = {conto for _, presi in pezzi for conto in presi} | set(esiti)
    nuovi: list[tuple[tuple[int, int], str]] = []
    for i in da_continuare:
        for posto, conto in _larghi_che_continuano(pezzi[i][0]):
            if conto not in detti:
                detti.add(conto)
                nuovi.append(((i, posto), conto))
    if not nuovi:
        return esiti

    return [conto for _, conto in sorted(list(zip(posti, esiti)) + nuovi, key=lambda e: e[0])]


def _larghi_che_continuano(pezzo: str) -> list[tuple[int, str]]:
    ""







    esiti: list[tuple[int, str]] = []
    posto = 0
    while True:
        m = IBAN_LARGO_RE.search(pezzo, posto)
        if m is None:
            return esiti
        if IBAN_RE.fullmatch(m.group(1)):
            posto = m.end(1)
            continue
        trovato = _prefisso_valido(m.group(1))
        if trovato is None:
            posto = m.end(1)
            continue
        esiti.append((m.start(1), trovato[1]))
        posto = m.start(1) + trovato[0]


def motivo_corto(riga: str, pezzo: bool = False) -> int | None:
    ""

    m = VIA_DUSCITA.search(riga)
    if not m or dichiarata(riga, pezzo):
        return None
    motivo = _RARI.split(m.group(1), 1)[0] if pezzo else m.group(1)
    fine_commento = motivo.find("-->")
    if fine_commento >= 0:
        motivo = motivo[:fine_commento]
    return len(motivo.split())


def _esame(
    nome: str, dati: bytes
) -> tuple[list[tuple[int, str]], list[tuple[int, str]], dict[int, int]]:
    ""





    if Path(nome).suffix.lower() in SALTA_SUFFISSI:
        return [], [], {}
    fermi: list[tuple[int, str]] = []
    avvisi: list[tuple[int, str]] = []

    corti_per_riga: dict[tuple[int, int], int] = {}
    lettura_del_fermo: list[int] = []
    for k, testo in enumerate(_testi(dati)):






        in_piu = k > 0
        for n, riga in enumerate(_righe(testo) if in_piu else testo.splitlines(), 1):
            pezzi = _RARI.split(riga) if in_piu else [riga]
            dichiarati = [i for i, p in enumerate(pezzi) if dichiarata(p, in_piu)]
            ultimo = dichiarati[-1] if dichiarati else -1

            guardati: list[tuple[str, frozenset[str]]] = []
            for i, pezzo in enumerate(pezzi):
                if i <= ultimo:
                    continue
                presi = []
                for m in IBAN_RE.finditer(pezzo):
                    if e_un_conto_vero(m.group(1)):
                        presi.append(m.group(1))
                        fermi.append((n, m.group(1)))
                        lettura_del_fermo.append(k)
                if presi and (k, n) not in corti_per_riga:
                    for dopo in pezzi[i:]:
                        parole = motivo_corto(dopo, in_piu)
                        if parole is not None:
                            corti_per_riga[(k, n)] = parole
                            break
                guardati.append((pezzo, frozenset(presi)))
            for iban in _larghi(guardati):
                avvisi.append((n, iban))
    corti = {
        j: corti_per_riga[(lettura_del_fermo[j], n)]
        for j, (n, _) in enumerate(fermi)
        if (lettura_del_fermo[j], n) in corti_per_riga
    }
    return fermi, avvisi, corti




_RARI = re.compile("[\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]")






_A_CAPO = re.compile(r"\r\n|\n|\r")


def _righe(testo: str) -> list[str]:
    righe = _A_CAPO.split(testo)
    if righe and righe[-1] == "":
        righe.pop()
    return righe


def esame(nome: str, dati: bytes) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    ""


    fermi, avvisi, _ = _esame(nome, dati)
    return fermi, avvisi


def dichiarati_in_piu(dati: bytes) -> list[tuple[int, str]]:
    ""




    testi = _testi(dati)
    if not testi:
        return []
    esiti: list[tuple[int, str]] = []
    for n, riga in enumerate(testi[0].splitlines(), 1):
        if "pii-ok" not in riga.lower() or not dichiarata(riga):
            continue
        visti: list[str] = []
        for m in IBAN_RE.finditer(riga):
            if e_un_conto_vero(m.group(1)) and m.group(1) not in visti:
                visti.append(m.group(1))
        for conto in _larghi([(riga, frozenset(visti))]):
            if conto not in visti:
                visti.append(conto)
        esiti.extend((n, conto) for conto in visti[1:])
    return esiti


def trovati(percorso: Path) -> list[tuple[int, str]]:
    ""
    return esame_su_disco(percorso)[0]


def esame_su_disco(percorso: Path) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    fermi, avvisi, _ = _esame_su_disco(percorso)
    return fermi, avvisi


def _esame_su_disco(
    percorso: Path,
) -> tuple[list[tuple[int, str]], list[tuple[int, str]], dict[int, int]]:
    try:
        if not percorso.is_file():
            return [], [], {}
        return _esame(str(percorso), percorso.read_bytes())
    except OSError:
        return [], [], {}


def dallo_stage(nomi: list[str]) -> dict[str, bytes]:
    ""









    nomi = [n for n in nomi if "\n" not in n and not os.path.isabs(n)]
    if not nomi:
        return {}
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    try:
        elenco = subprocess.run(
            ["git", "--literal-pathspecs", "ls-files", "-s", "-z", "--", *nomi],
            capture_output=True,
            check=False,
            env=env,
        )
    except OSError:
        return {}
    if elenco.returncode != 0:
        return {}
    chiesti = {os.path.normpath(n): n for n in nomi}
    sha_di: dict[str, str] = {}
    for voce in elenco.stdout.decode("utf-8", "surrogateescape").split("\0"):
        testa, _, percorso = voce.partition("\t")
        parti = testa.split()

        if len(parti) != 3 or parti[2] != "0" or parti[0] == "160000":
            continue
        nome = chiesti.get(os.path.normpath(percorso))
        if nome is not None:
            sha_di[nome] = parti[1]
    if not sha_di:
        return {}
    ordine = list(sha_di)
    richiesta = "".join(sha_di[n] + "\n" for n in ordine).encode("ascii")
    try:
        proc = subprocess.run(
            ["git", "cat-file", "--batch"],
            input=richiesta,
            capture_output=True,
            check=False,
            env=env,
        )
    except OSError:
        return {}
    if proc.returncode != 0:
        return {}
    out: dict[str, bytes] = {}
    dati = proc.stdout
    pos = 0
    for n in ordine:
        a_capo = dati.find(b"\n", pos)
        if a_capo < 0:
            break
        testa = dati[pos:a_capo].split()
        pos = a_capo + 1
        if len(testa) == 3 and testa[2].isdigit():
            lunghezza = int(testa[2])
            if testa[1] == b"blob":
                out[n] = dati[pos : pos + lunghezza]
            pos += (
                lunghezza + 1
            )

    return out


def _tracciati() -> list[Path]:
    out = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=False).stdout
    return [Path(r) for r in out.splitlines() if r]


def main(argv: list[str]) -> int:
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    chiusi = _non_si_aprono()
    if "--all" in argv or "--tutto" in argv:
        file = [f for f in _tracciati() if not _e_chiuso(f, chiusi)]
        in_stage: dict[str, bytes] = {}
    else:
        file = [Path(a) for a in argv if not a.startswith("-") and not _e_chiuso(a, chiusi)]
        in_stage = dallo_stage([str(f) for f in file])
    if not file:
        return 0

    guasti: list[str] = []
    avvisi: list[str] = []
    in_piu: list[str] = []
    for f in file:
        if str(f) in in_stage:
            fermi, larghi, corti = _esame(str(f), in_stage[str(f)])
            dati = in_stage[str(f)] if f.suffix.lower() not in SALTA_SUFFISSI else b""
        else:
            fermi, larghi, corti = _esame_su_disco(f)
            try:
                dati = (
                    f.read_bytes()
                    if f.is_file() and f.suffix.lower() not in SALTA_SUFFISSI
                    else b""
                )
            except OSError:
                dati = b""
        for n, iban in dichiarati_in_piu(dati) if dati else []:
            in_piu.append(f"  {f}:{n} — {iban[:2]}…{iban[-4:]} ({len(iban)} characters)")
        for j, (n, iban) in enumerate(fermi):



            riga = f"  {f}:{n} — {iban[:2]}…{iban[-4:]} ({len(iban)} characters)"
            if j in corti:


                riga += (
                    f" — il marcatore pii-ok c'e' ma il motivo ha {corti[j]} parole: ne servono"
                    f" almeno {PAROLE_DEL_MOTIVO}"
                )
            guasti.append(riga)
        for n, iban in larghi:
            avvisi.append(f"  {f}:{n} — {iban[:2]}…{iban[-4:]} ({len(iban)} characters)")

    if avvisi:

        sys.stderr.write(
            "warning: valid bank details written in groups or in lower case (they do not block):\n"
            + "\n".join(avvisi)
            + "\nIf it is a fixture, put a fake value in it; if it is really needed, `# pii-ok: <perche', tre parole>`.\n"
        )

    if in_piu:

        sys.stderr.write(
            "warning: more than one account under the same pii-ok (the declaration covers one, these do not block):\n"
            + "\n".join(in_piu)
            + "\nIf they all need declaring, one line per account, each with its own `# pii-ok: <perche', tre parole>`.\n"
        )

    if guasti:
        print("REAL bank account numbers inside files about to enter the repo:")
        print("\n".join(guasti))
        print()
        print("The check digit validates: it's an account that exists, not a made-up")
        print("value. The real data lives in ~/.sbk-data at 0600, outside the repo,")
        print("and git history is not cleaned up with a later commit.")
        print()
        print("If it's a fixture: replace it with a fake value (one that does NOT pass the")
        print("check, for example IT00X0000000000000000000000).")
        print(
            "If it is really needed: declare it on the line with `# pii-ok: <perche', almeno tre parole>`."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
