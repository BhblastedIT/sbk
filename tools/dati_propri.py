#!/usr/bin/env python3
""































































from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path
from typing import Any



_MOTORE = str(Path(__file__).resolve().parent / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
import sb_personal
from sb_lingua import L



def _non_si_aprono() -> tuple[str, ...]:
    return ()




def _e_chiuso(percorso, chiusi) -> bool:
    ""

    p = Path(percorso).as_posix()
    return any(p == c or p.endswith("/" + c) for c in chiusi)


_SOTTOCARTELLA = Path("common") / "private"


_CACHE: dict[str, dict[str, Any] | None] = {}

_AVVISATI: set[str] = set()


_PROBLEMI: dict[str, tuple[str, str]] = {}


def cartella() -> Path:
    ""



    esplicita = os.environ.get("SBK_PRIVATE_DIR")
    if esplicita:
        return Path(esplicita).expanduser()

    radice = os.environ.get("SBK_DATA_ROOT") or str(Path.home() / ".sbk-data")
    propri = Path(radice).expanduser() / _SOTTOCARTELLA
    if propri.is_dir():
        return propri
    return sb_personal.cartella_dati()


def percorso(nome: str) -> Path:
    ""
    return cartella() / nome


def _avvisa(chiave_avviso: str, messaggio: str) -> None:
    if chiave_avviso in _AVVISATI:
        return
    _AVVISATI.add(chiave_avviso)
    try:
        sys.stderr.write("dati_propri: " + messaggio + "\n")

    except Exception:  # noqa: BLE001
        pass


def _leggi_file(file: Path, avvisa_se_manca: bool = True) -> dict[str, Any] | None:
    ""


    nome = str(file)
    if nome not in _CACHE:
        dati: dict[str, Any] | None = None
        try:
            if not file.is_file():
                _PROBLEMI[nome] = (
                    "file:" + nome,
                    L(
                        "manca il file " + nome + " (si usa il valore predefinito)",
                        "missing file " + nome + " (using the default value)",
                    ),
                )
            else:
                caricato = json.loads(file.read_text(encoding="utf-8"))
                if isinstance(caricato, dict):
                    dati = caricato
                else:
                    _PROBLEMI[nome] = (
                        "forma:" + nome,
                        L(
                            "il file "
                            + nome
                            + " non contiene un oggetto JSON (si usa il predefinito)",
                            "file " + nome + " does not hold a JSON object (using the default)",
                        ),
                    )

        except Exception as exc:  # noqa: BLE001
            tipo = type(exc).__name__
            _PROBLEMI[nome] = (
                "errore:" + nome,
                L(
                    "non leggo il file " + nome + " (" + tipo + "), si usa il predefinito",
                    "cannot read file " + nome + " (" + tipo + "), using the default",
                ),
            )
            dati = None
        _CACHE[nome] = dati
    problema = _PROBLEMI.get(nome)
    if problema is not None and (avvisa_se_manca or not problema[0].startswith("file:")):
        _avvisa(problema[0], problema[1])
    return _CACHE[nome]


def carica(modulo: str, chiave: str, predefinito: Any, *, facoltativa: bool = False) -> Any:
    ""



    file = cartella() / (modulo + ".json")
    dati = _leggi_file(file, avvisa_se_manca=not facoltativa)
    if dati is None:
        return predefinito
    if chiave not in dati:
        if facoltativa:
            return predefinito
        _avvisa(
            "chiave:" + str(file) + ":" + chiave,
            L(
                "nel file " + str(file) + " manca la chiave " + chiave,
                "file " + str(file) + " has no key " + chiave,
            ),
        )
        return predefinito

    return copy.deepcopy(dati[chiave])


class DatoProprioMancante(LookupError):
    ""




def _vuoto(valore: Any) -> bool:
    ""
    if valore is None:
        return True
    if isinstance(valore, str):
        return not valore.strip()

    if isinstance(valore, (list, dict, tuple, set, frozenset)):  # noqa: UP038
        return len(valore) == 0
    return False


def richiedi(modulo: str, chiave: str) -> Any:
    ""



    file = cartella() / (modulo + ".json")

    dati = _leggi_file(file, avvisa_se_manca=False)
    dove = str(file)
    if dati is None:
        raise DatoProprioMancante(
            L(
                "dato proprio che serve: manca o non si legge il file "
                + dove
                + " (chiave "
                + chiave
                + ")",
                "required own data: file "
                + dove
                + " is missing or unreadable (key "
                + chiave
                + ")",
            )
        )
    if chiave not in dati:
        raise DatoProprioMancante(
            L(
                "dato proprio che serve: nel file " + dove + " manca la chiave " + chiave,
                "required own data: file " + dove + " has no key " + chiave,
            )
        )
    if _vuoto(dati[chiave]):
        raise DatoProprioMancante(
            L(
                "dato proprio che serve: nel file " + dove + " la chiave " + chiave + " e' vuota",
                "required own data: key " + chiave + " in file " + dove + " is empty",
            )
        )
    return copy.deepcopy(dati[chiave])


def dimentica() -> None:
    ""
    _CACHE.clear()
    _AVVISATI.clear()
    _PROBLEMI.clear()







_RE_CARICA = re.compile(
    r"""dati_propri\.(?:carica|richiedi)\(\s*["']([^"']+)["']\s*,\s*["']([^"']+)["']"""
)
_RE_PERCORSO = re.compile(r"""dati_propri\.percorso\(\s*["']([^"']+)["']""")


_RE_FACOLTATIVA = re.compile(r"\bfacoltativa\s*(?:=\s*True|:\s*true)\b")

_MAX_CHIAMATA = 4000
_APRE = "([{"
_CHIUDE = ")]}"
_CARTELLE_CODICE = ("tools",)
_SALTA = {".venv", "node_modules", "__pycache__", ".git"}








_ESTENSIONI_SHELL = (".sh", ".zsh", ".bash", ".command")
_ESTENSIONI = (".py", ".js", ".mjs", ".cjs") + _ESTENSIONI_SHELL
_LETTORI = ("dati_propri.py", "dati_propri.js")


_TESTI = (".json", ".md", ".txt")



_RE_SH_FUNZIONE = re.compile(
    r"^[ \t]*(?:function[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*(?:\(\))?[ \t]*\{(.*)$", re.M
)

_RE_SH_ARGV = re.compile(
    r"""dati_propri\.(?:carica|richiedi)\(\s*["']([^"']+)["']\s*,\s*sys\.argv\[(\d+)\]"""
)

_RE_SH_MENO_C = re.compile(r"-c[ \t]+'([^']*)'")


_RE_SH_CHIAVE = re.compile(r"""^["']?([A-Za-z_][A-Za-z0-9_.-]*)["']?$""")

_SH_PRIMA_DEL_COMANDO = "\n;&|({`"
_SH_PAROLE_DI_COMANDO = ("then", "do", "else", "elif", "if", "while", "until", "!", "time")

_RE_SH_HEREDOC = re.compile(r"""<<(-?)[ \t]*(?:'([^'\n]+)'|"([^"\n]+)"|([A-Za-z0-9_.-]+))""")

_RE_SH_POSIZIONALE = re.compile(r"""^["']?\$\{?([1-9])\}?["']?$""")


def _parole_sh(testo: str) -> list[str]:
    ""


    parole: list[str] = []
    corrente = ""
    virgolette = ""
    for c in testo:
        if virgolette:
            corrente += c
            if c == virgolette:
                virgolette = ""
            continue
        if c in "\"'":
            virgolette = c
            corrente += c
        elif c in " \t\r":
            if corrente:
                parole.append(corrente)
                corrente = ""
        elif c in ";|&)}\n`" or (c == "#" and not corrente):
            break
        else:
            corrente += c
    if corrente:
        parole.append(corrente)
    return parole


def _corpo_funzione(testo: str, trovata: re.Match) -> str:
    ""
    resto = trovata.group(2)
    if resto.rstrip().endswith("}"):
        return resto
    fine = re.compile(r"^[ \t]*\}[ \t]*$", re.M).search(testo, trovata.end())
    return testo[trovata.end() : fine.start() if fine else len(testo)]


def _maschera_sh(testo: str) -> tuple[str, list[str]]:
    ""








    n = len(testo)
    out = list(testo)
    python: list[str] = []
    pila = ["C"]
    profondita = [0]
    inizi_d: list[int] = []
    pendenti: list[tuple[str, bool, bool]] = []

    def maschera(a: int, b: int) -> None:
        for k in range(max(a, 0), min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    def dopo_meno_c(pos: int) -> bool:
        return re.search(r"(?:^|\s)-c\s*$", testo[max(0, pos - 30) : pos]) is not None

    def corpi(pos: int) -> int:
        for delimitatore, trattino, di_python in pendenti:
            inizio = pos
            fine_corpo = n
            while pos < n:
                a_capo = testo.find("\n", pos)
                fine_riga = n if a_capo < 0 else a_capo
                riga = testo[pos:fine_riga].rstrip("\r")
                if (riga.lstrip("\t") if trattino else riga) == delimitatore:
                    fine_corpo = pos
                    pos = fine_riga + 1
                    break
                pos = fine_riga + 1
            maschera(inizio, min(pos, n))
            if di_python:
                python.append(testo[inizio : min(fine_corpo, n)])
        pendenti.clear()
        return pos

    i = 0
    while i < n:
        c = testo[i]
        if pila[-1] == "D":
            if c == "\\":
                maschera(i, i + 2)
                i += 2
            elif c == '"':
                maschera(i, i + 1)
                pila.pop()
                profondita.pop()
                inizio = inizi_d.pop()
                if dopo_meno_c(inizio):
                    python.append(testo[inizio + 1 : i])
                i += 1
            elif testo.startswith("$(", i):
                pila.append("C")
                profondita.append(0)
                i += 2
            else:
                maschera(i, i + 1)
                i += 1
            continue
        if c == "\n":
            i = corpi(i + 1) if pendenti else i + 1
        elif c == "\\":
            i += 2
        elif c == "#" and (i == 0 or testo[i - 1] in " \t\n;&|()"):
            a_capo = testo.find("\n", i)
            fine = n if a_capo < 0 else a_capo
            maschera(i, fine)
            i = fine
        elif c == "'":
            chiude = testo.find("'", i + 1)
            chiude = n - 1 if chiude < 0 else chiude
            if dopo_meno_c(i):
                python.append(testo[i + 1 : chiude])
            maschera(i, chiude + 1)
            i = chiude + 1
        elif c == '"':
            maschera(i, i + 1)
            pila.append("D")
            profondita.append(0)
            inizi_d.append(i)
            i += 1
        elif testo.startswith("<<", i) and not testo.startswith("<<<", i):
            apertura = _RE_SH_HEREDOC.match(testo, i)
            if apertura is None:
                i += 2
                continue
            delimitatore = apertura.group(2) or apertura.group(3) or apertura.group(4)
            inizio_riga = testo.rfind("\n", 0, i) + 1
            pendenti.append(
                (delimitatore, apertura.group(1) == "-", "python" in testo[inizio_riga:i])
            )
            i = apertura.end()
        elif c == "(":
            profondita[-1] += 1
            i += 1
        elif c == ")":
            if profondita[-1] == 0 and len(pila) > 1:
                pila.pop()
                profondita.pop()
            else:
                profondita[-1] = max(0, profondita[-1] - 1)
            i += 1
        else:
            i += 1
    return "".join(out), python


def _al_posto_di_un_comando(codice: str, pos: int) -> bool:
    ""
    j = pos - 1
    while j >= 0 and codice[j] in " \t":
        j -= 1
    if j < 0 or codice[j] in _SH_PRIMA_DEL_COMANDO:
        return True
    inizio = j
    while inizio >= 0 and codice[inizio] not in " \t\n;&|({`":
        inizio -= 1
    return codice[inizio + 1 : j + 1] in _SH_PAROLE_DI_COMANDO


def _chiamate_sh(testo: str, file: str) -> tuple[list[tuple[str, str]], list[str], str]:
    ""





    coppie: list[tuple[str, str]] = []
    non_scritte: list[str] = []
    codice, python = _maschera_sh(testo)
    for funzione in _RE_SH_FUNZIONE.finditer(testo):
        nome = funzione.group(1)
        if codice[funzione.start(1)] == " ":
            continue
        corpo = _corpo_funzione(testo, funzione)
        lettore = _RE_SH_ARGV.search(corpo)
        meno_c = _RE_SH_MENO_C.search(corpo)
        if not lettore or not meno_c:
            continue
        modulo, indice = lettore.group(1), int(lettore.group(2))
        argomenti = _parole_sh(corpo[meno_c.end() :])
        posizionale = None
        if 1 <= indice <= len(argomenti):
            uguale = _RE_SH_POSIZIONALE.match(argomenti[indice - 1])
            posizionale = int(uguale.group(1)) if uguale else None
        chiamata = re.compile(r"(?<![A-Za-z0-9_.-])" + re.escape(nome) + r"(?=[ \t])")
        for uso in chiamata.finditer(codice):
            if not _al_posto_di_un_comando(codice, uso.start()):
                continue
            riga = testo.count("\n", 0, uso.start()) + 1
            parole = _parole_sh(testo[uso.end() :])
            chiave = None
            if posizionale is not None and posizionale <= len(parole):
                scritta = _RE_SH_CHIAVE.match(parole[posizionale - 1])
                chiave = scritta.group(1) if scritta else None
            if chiave is None:
                non_scritte.append(file + ":" + str(riga))
            else:
                coppie.append((modulo, chiave))
    return coppie, non_scritte, "\n".join(python)


def _radice_repo() -> Path:
    return Path(__file__).resolve().parent.parent


def _resto_chiamata(testo: str, da: int) -> str:
    ""


    profondita = 1
    fine = min(len(testo), da + _MAX_CHIAMATA)
    virgolette = ""
    i = da
    while i < fine:
        c = testo[i]
        if virgolette:
            if c == "\\":
                i += 1
            elif c == virgolette:
                virgolette = ""
        elif c in "\"'":
            virgolette = c
        elif c == "#":
            a_capo = testo.find("\n", i, fine)
            i = fine if a_capo < 0 else a_capo
            continue
        elif c in _APRE:
            profondita += 1
        elif c in _CHIUDE:
            profondita -= 1
            if profondita == 0:
                return testo[da:i]
        i += 1
    return testo[da:fine]


def _chiamate_tutte(
    radice: Path | None = None,
) -> tuple[dict[str, set[str]], set[str], dict[str, set[str]], list[str]]:
    ""




    radice = radice or _radice_repo()
    chiavi: dict[str, set[str]] = {}
    interi: set[str] = set()
    con_parola: set[tuple[str, str]] = set()
    senza_parola: set[tuple[str, str]] = set()
    non_scritte: list[str] = []
    chiusi = _non_si_aprono()
    for nome_cartella in _CARTELLE_CODICE:
        base = radice / nome_cartella
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in _SALTA]
            for nome in sorted(filenames):
                if not nome.endswith(_ESTENSIONI) or nome in _LETTORI:
                    continue
                if _e_chiuso(Path(dirpath) / nome, chiusi):
                    continue
                try:
                    testo = (Path(dirpath) / nome).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if "dati_propri" not in testo:
                    continue
                if nome.endswith(_ESTENSIONI_SHELL):
                    relativo = (Path(dirpath) / nome).relative_to(radice).as_posix()
                    coppie, mancate, testo = _chiamate_sh(testo, relativo)

                    for modulo, chiave in coppie:
                        chiavi.setdefault(modulo, set()).add(chiave)
                        senza_parola.add((modulo, chiave))
                    non_scritte.extend(mancate)
                for trovata in _RE_CARICA.finditer(testo):
                    modulo, chiave = trovata.group(1), trovata.group(2)
                    chiavi.setdefault(modulo, set()).add(chiave)
                    con_carica = trovata.group(0).startswith("dati_propri.carica")
                    if con_carica and _RE_FACOLTATIVA.search(_resto_chiamata(testo, trovata.end())):
                        con_parola.add((modulo, chiave))
                    else:
                        senza_parola.add((modulo, chiave))
                for file in _RE_PERCORSO.findall(testo):
                    interi.add(file)
    facoltative: dict[str, set[str]] = {}
    for modulo, chiave in con_parola - senza_parola:
        facoltative.setdefault(modulo, set()).add(chiave)
    return chiavi, interi, facoltative, non_scritte


def _chiamate(
    radice: Path | None = None,
) -> tuple[dict[str, set[str]], set[str], dict[str, set[str]]]:
    ""
    chiavi, interi, facolt, _ = _chiamate_tutte(radice)
    return chiavi, interi, facolt


def attesi(radice: Path | None = None) -> tuple[dict[str, set[str]], set[str]]:
    ""

    chiavi, interi, _ = _chiamate(radice)
    return chiavi, interi


def facoltative(radice: Path | None = None) -> dict[str, set[str]]:
    ""
    return _chiamate(radice)[2]


def chiamate_in_altri_tipi(radice: Path | None = None) -> list[str] | None:
    ""




    import subprocess

    radice = Path(radice) if radice else _radice_repo()
    esito = subprocess.run(
        ["git", "ls-files", "-z", "--", *_CARTELLE_CODICE],
        cwd=radice,
        capture_output=True,
        check=False,
    )
    if esito.returncode != 0:
        return None
    fuori: list[str] = []
    for nome in esito.stdout.decode("utf-8", "surrogateescape").split("\0"):
        if not nome or nome.endswith(_ESTENSIONI + _TESTI):
            continue
        try:
            testo = (radice / nome).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if _RE_CARICA.search(testo) or _RE_PERCORSO.search(testo):
            fuori.append(nome)
    return fuori


def controlla(radice: Path | None = None) -> int:
    ""



    chiavi, interi, facolt, non_scritte = _chiamate_tutte(radice)
    base = cartella()
    print(L("cartella: ", "folder: ") + str(base))
    manca = L("MANCA", "MISSING")
    non_scritta = L("facoltativa, non scritta", "optional, not written")
    mancanti: list[str] = []
    for modulo in sorted(chiavi):
        file = base / (modulo + ".json")
        presenti: set[str] = set()
        stato = L("c'e'", "present")
        facoltative_qui = facolt.get(modulo, set())
        rotto = False
        if not file.is_file():
            stato = manca
            if chiavi[modulo] <= facoltative_qui:
                stato = L("non scritto, solo chiavi facoltative", "not written, optional keys only")
        else:
            try:
                caricato = json.loads(file.read_text(encoding="utf-8"))
                presenti = set(caricato) if isinstance(caricato, dict) else set()
                rotto = not isinstance(caricato, dict)
            except Exception:  # noqa: BLE001
                stato = L("ILLEGGIBILE", "UNREADABLE")
                rotto = True
        print("file " + modulo + ".json: " + stato)
        for chiave in sorted(chiavi[modulo]):
            ok = chiave in presenti
            if not ok and chiave in facoltative_qui and not rotto:
                print("  " + chiave + ": " + non_scritta)
                continue
            if not ok:
                mancanti.append(modulo + ".json:" + chiave)
            print("  " + chiave + ": " + ("ok" if ok else manca))
    for nome in sorted(interi):
        ok = (base / nome).is_file()
        if not ok:
            mancanti.append(nome)
        print(L("file intero ", "whole file ") + nome + ": " + ("ok" if ok else manca))


    for posto in non_scritte:
        print(
            L(
                "chiave non scritta per intero (shell, da guardare a mano): ",
                "key not written in full (shell, check by hand): ",
            )
            + posto
        )
    n_chiavi = str(sum(len(v) for v in chiavi.values()))
    n_file, n_interi, n_mancano = str(len(chiavi)), str(len(interi)), str(len(mancanti))
    print(
        L(
            f"attesi: {n_chiavi} chiavi in {n_file} file, {n_interi} file interi; mancano: {n_mancano}",
            f"expected: {n_chiavi} keys in {n_file} files, {n_interi} whole files; missing: {n_mancano}",
        )
    )
    return 1 if mancanti else 0


def _main(argv: list[str]) -> int:
    if "--controlla" in argv:
        return controlla()
    if "--cartella" in argv:

        print(cartella())
        return 0
    print(L("uso: ", "usage: ") + "python3 -B tools/dati_propri.py --controlla | --cartella")
    return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
