""



































from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass
from pathlib import Path



def _non_si_aprono() -> tuple[str, ...]:
    return ()




def _e_chiuso(percorso, chiusi) -> bool:
    ""

    p = Path(percorso).as_posix()
    return any(p == c or p.endswith("/" + c) for c in chiusi)



PRODUTTORI = frozenset(
    {
        "L",
        "quando",
        "data_breve",
        "durata",
        "_dal",
        "_del",
        "_dal_breve",
        "_wa_fino",
        "_da_quanto",
        "_quando",
    }
)

METODI = frozenset(
    {
        "startswith",
        "endswith",
        "removeprefix",
        "removesuffix",
        "split",
        "replace",
        "index",
        "find",
        "match",
    }
)

CAMPI_DI_PAROLE = frozenset({"nome", "parola", "frase", "titolo", "nota", "breve"})

ALIAS_PAROLE = frozenset({"P"})


FRASI_DI_SB_LINGUA = frozenset({"L", "t", "conta"})
VISTE_DI_SB_LINGUA = frozenset({"scegli", "campo"})
FRASI_DI_SB_FORMA = frozenset(
    {"quando", "data_breve", "durata", "numero", "decimale", "data", "virgolette", "elenco"}
)
MODULI_DELLE_FRASI = ("sb_lingua", "sb_forma")

LINGUE_SCRITTE = frozenset({"it", "en"})

METODI_SWIFT = (
    "hasPrefix",
    "hasSuffix",
    "contains",
    "starts(with:",
    "range(of:",
    "components(separatedBy:",
    "replacingOccurrences(of:",
)

CARTELLA = Path(__file__).resolve().parent
AMMESSI = CARTELLA / "regole" / "confronti_ammessi.json"




FUORI = CARTELLA.parent

SALTA_FUORI = frozenset({"__pycache__", ".build", "node_modules", ".venv", "venv"})


@dataclass(frozen=True)
class Riga:
    file: str
    riga: int
    funzione: str
    famiglia: str
    testo: str

    def __str__(self) -> str:


        from sb_lingua import F

        return F(
            f"{self.file}:{self.riga} ({self.funzione}) decide su una frase tradotta, famiglia "
            f"{self.famiglia} «{self.testo}»",
            f"{self.file}:{self.riga} ({self.funzione}) decides on a translated phrase, family "
            f"{self.famiglia} “{self.testo}”",
        )


def _nome_chiamata(n: ast.AST) -> str | None:
    if isinstance(n, ast.Call):
        f = n.func
        if isinstance(f, ast.Name):
            return f.id
        if isinstance(f, ast.Attribute):
            return f.attr
    return None


def _e_dizionario_di_parole(n: ast.AST) -> bool:
    ""
    while isinstance(n, ast.Subscript | ast.Call):
        if isinstance(n, ast.Call):
            if not (isinstance(n.func, ast.Attribute) and n.func.attr == "get"):
                return False
            n = n.func.value
        else:
            n = n.value
    return (
        isinstance(n, ast.Attribute)
        and isinstance(n.value, ast.Name)
        and n.value.id in ALIAS_PAROLE
        and n.attr.isupper()
    )


def _porta_parole(n: ast.AST) -> bool:
    ""
    for x in ast.walk(n):
        if isinstance(x, ast.Call) and _nome_chiamata(x) == "L":
            return True
        if isinstance(x, ast.Subscript | ast.Call) and _e_dizionario_di_parole(x):
            return True
    return False


def _primi_argomenti_di_L(albero: ast.AST) -> set[str]:
    out = set()
    for n in ast.walk(albero):
        if (
            isinstance(n, ast.Call)
            and _nome_chiamata(n) == "L"
            and n.args
            and isinstance(n.args[0], ast.Constant)
            and isinstance(n.args[0].value, str)
        ):
            out.add(n.args[0].value)
    return out


def _campo_di_parole(n: ast.AST) -> bool:
    ""
    if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant):
        return n.slice.value in CAMPI_DI_PAROLE
    if (
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "get"
        and n.args
        and isinstance(n.args[0], ast.Constant)
    ):
        return n.args[0].value in CAMPI_DI_PAROLE
    return False


def _costante(n: ast.AST) -> str | None:
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


class _Presi:
    ""



    def __init__(self, albero: ast.AST) -> None:
        self.presi: dict[str, tuple[str, str]] = {}
        self.moduli: dict[str, str] = {}
        for n in ast.walk(albero):
            if isinstance(n, ast.ImportFrom) and n.module in MODULI_DELLE_FRASI and not n.level:
                for a in n.names:
                    self.presi[a.asname or a.name] = (n.module, a.name)
            elif isinstance(n, ast.Import):
                for a in n.names:
                    if a.name in MODULI_DELLE_FRASI:
                        self.moduli[a.asname or a.name] = a.name
        self.viste: set[str] = set()
        for st in getattr(albero, "body", []):
            if isinstance(st, ast.Assign | ast.AnnAssign) and st.value is not None:
                bersagli = st.targets if isinstance(st, ast.Assign) else [st.target]
                if self.e_vista(st.value):
                    self.viste |= {b.id for b in bersagli if isinstance(b, ast.Name)}

    def vero(self, n: ast.AST) -> tuple[str, str] | None:
        ""
        f = n.func if isinstance(n, ast.Call) else n
        if isinstance(f, ast.Name):
            return self.presi.get(f.id)
        if (
            isinstance(f, ast.Attribute)
            and isinstance(f.value, ast.Name)
            and f.value.id in self.moduli
        ):
            return (self.moduli[f.value.id], f.attr)
        return None

    def e_vista(self, n: ast.AST) -> bool:
        ""

        while isinstance(n, ast.Subscript | ast.Call):
            if isinstance(n, ast.Call):
                vero = self.vero(n)
                if vero is not None:
                    return (
                        vero[0] == "sb_lingua"
                        and vero[1] in VISTE_DI_SB_LINGUA
                        and not _lingua_scritta(n)
                    )
                if not (isinstance(n.func, ast.Attribute) and n.func.attr == "get"):
                    return False
                n = n.func.value
            else:
                n = n.value
        if isinstance(n, ast.Name):
            if n.id in self.viste:
                return True
            preso = self.presi.get(n.id)
            return preso is not None and preso[0] == "sb_forma" and preso[1].isupper()
        return (
            isinstance(n, ast.Attribute)
            and isinstance(n.value, ast.Name)
            and self.moduli.get(n.value.id) == "sb_forma"
            and n.attr.isupper()
        )

    def frase_a(self, n: ast.AST) -> bool:
        ""

        if isinstance(n, ast.Call):
            vero = self.vero(n)
            if vero is not None and vero[0] == "sb_lingua" and vero[1] in FRASI_DI_SB_LINGUA:
                return not _lingua_scritta(n)
        return isinstance(n, ast.Subscript | ast.Call) and self.e_vista(n)

    def produttore(self, n: ast.AST) -> bool:
        ""
        if not isinstance(n, ast.Call):
            return False
        vero = self.vero(n)
        return (
            vero is not None
            and vero[0] == "sb_forma"
            and vero[1] in FRASI_DI_SB_FORMA
            and not _lingua_scritta(n)
        )


def _lingua_scritta(n: ast.Call) -> bool:
    ""
    valori = [*n.args, *(k.value for k in n.keywords)]
    return any(isinstance(v, ast.Constant) and v.value in LINGUE_SCRITTE for v in valori)


def analizza_testo(testo: str, nome_file: str) -> list[Riga]:
    ""
    try:
        albero = ast.parse(testo)
    except SyntaxError:
        return []
    sorgente = testo.splitlines()
    tradotte = _primi_argomenti_di_L(albero)
    presi = _Presi(albero)

    def porta(n: ast.AST) -> bool:
        return _porta_parole(n) or any(presi.frase_a(x) for x in ast.walk(n))

    funzioni = [
        n for n in ast.walk(albero) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
    ]
    out: dict[tuple[int, str], Riga] = {}

    def segna(n: ast.AST, funzione: str, famiglia: str) -> None:
        riga = sorgente[n.lineno - 1].strip()
        out.setdefault((n.lineno, riga), Riga(nome_file, n.lineno, funzione, famiglia, riga))

    def guarda(corpo: ast.AST, funzione: str, frasi: set[str]) -> None:
        def e_frase(x: ast.AST) -> bool:
            return (
                (isinstance(x, ast.Name) and x.id in frasi)
                or (_nome_chiamata(x) in PRODUTTORI - {"L"})
                or presi.produttore(x)
            )

        for n in ast.walk(corpo):
            if isinstance(n, ast.Compare):
                parti = [n.left, *n.comparators]
                if any(porta(p) for p in parti):
                    segna(n, funzione, "A")
                elif (any(e_frase(p) for p in parti) and any(_costante(p) for p in parti)) or (
                    any(_campo_di_parole(p) for p in parti)
                    and any(_costante(p) in tradotte for p in parti if _costante(p))
                ):
                    segna(n, funzione, "B")
            elif (
                isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and n.func.attr in METODI
            ):
                if any(porta(a) for a in n.args):
                    segna(n, funzione, "A")
                elif e_frase(n.func.value) and n.args:
                    segna(n, funzione, "B")

    def da_frase(v: ast.AST) -> bool:
        ""
        if isinstance(v, ast.BoolOp):
            return any(da_frase(x) for x in v.values)
        return (
            _nome_chiamata(v) in PRODUTTORI
            or _campo_di_parole(v)
            or presi.produttore(v)
            or presi.frase_a(v)
        )

    for fn in funzioni:
        frasi = {
            t.id
            for n in ast.walk(fn)
            if isinstance(n, ast.Assign) and da_frase(n.value)
            for t in n.targets
            if isinstance(t, ast.Name)
        }
        guarda(fn, fn.name, frasi)

    modulo = ast.Module(
        body=[s for s in albero.body if not isinstance(s, ast.FunctionDef | ast.ClassDef)],
        type_ignores=[],
    )
    guarda(modulo, "<modulo>", set())
    return sorted(out.values(), key=lambda r: r.riga)




_CONFRONTO_PRIMA = re.compile(r"(?:==|!=)\s*$")
_CONFRONTO_DOPO = re.compile(r"^\s*(?:==|!=)")
_METODO_PRIMA = re.compile(r"\.(?:" + "|".join(re.escape(m) for m in METODI_SWIFT) + r")\s*\(?\s*$")
_CASO_PRIMA = re.compile(r"\bcase\s+(?:[^:\n]*,\s*)?$")


def _lettore_forme():
    ""
    import sb_lingua_forme

    return sb_lingua_forme


def _decide(testo: str, a: int, b: int) -> bool:
    ""

    prima = testo[max(0, a - 80) : a]
    prima = prima[prima.rfind("\n") + 1 :] if "\n" in prima else prima
    dopo = testo[b : b + 20]
    return bool(
        _CONFRONTO_PRIMA.search(prima)
        or _CONFRONTO_DOPO.match(dopo)
        or _METODO_PRIMA.search(prima)
        or _CASO_PRIMA.search(prima)
    )


def tradotte_del_motore(radice: Path | None = None) -> set[str]:
    ""

    out: set[str] = set()
    chiusi = _non_si_aprono()
    for p in sorted((radice or CARTELLA).glob("*.py")):
        if _e_chiuso(p.resolve(), chiusi):
            continue
        try:
            albero = ast.parse(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
            continue
        out |= _primi_argomenti_di_L(albero)
    return out


def analizza_swift(testo: str, nome_file: str, tradotte: set[str]) -> list[Riga]:
    ""






    lettore = _lettore_forme()
    pezzi, _ = lettore._scansiona_swift(testo)
    righe = testo.split("\n")
    out: dict[int, Riga] = {}

    def segna(posizione: int, famiglia: str) -> None:
        n = testo.count("\n", 0, posizione) + 1
        out.setdefault(n, Riga(nome_file, n, "<swift>", famiglia, righe[n - 1].strip()))

    for inizio, fine, _argomenti in lettore.chiamate_l_swift(testo):
        if _decide(testo, inizio, fine):
            segna(inizio, "A")
    for a, b, tipo in pezzi:
        if tipo != "stringa" or not testo.startswith('"', a) or testo.startswith('"""', a):
            continue
        dentro = testo[a + 1 : b - 1]
        if "\\(" in dentro or len(dentro.split()) < 2 or dentro not in tradotte:
            continue
        if _decide(testo, a, b):
            segna(a, "B")
    return [out[k] for k in sorted(out)]


def trova_swift(radice: Path = CARTELLA, tradotte: set[str] | None = None) -> list[Riga]:
    ""
    if tradotte is None:
        tradotte = tradotte_del_motore()
    righe: list[Riga] = []
    for p in sorted(radice.rglob("*.swift")):
        if set(p.parts) & SALTA_FUORI:
            continue
        try:
            testo = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        righe += analizza_swift(testo, p.relative_to(radice).as_posix(), tradotte)
    return righe


def trova(radice: Path) -> list[Riga]:
    ""
    righe: list[Riga] = []
    chiusi = _non_si_aprono()
    for p in sorted(radice.rglob("*.py")):
        if "__pycache__" in p.parts or ".build" in p.parts:
            continue
        if _e_chiuso(p.resolve(), chiusi):
            continue
        try:
            testo = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        righe += analizza_testo(testo, p.relative_to(radice).as_posix())
    return righe


def ammessi(percorso: Path = AMMESSI) -> list[dict]:
    ""
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [a for a in dati.get("ammessi") or [] if isinstance(a, dict)]


def trova_fuori(strumenti: Path = FUORI, motore: Path = CARTELLA) -> list[Riga]:
    ""

    righe: list[Riga] = []
    chiusi = _non_si_aprono()
    for p in sorted(strumenti.rglob("*.py")):
        if set(p.parts) & SALTA_FUORI or p.is_relative_to(motore):
            continue
        if _e_chiuso(p.resolve(), chiusi):
            continue
        try:
            testo = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not _PUO_PORTARE.search(testo):
            continue
        righe += analizza_testo(testo, f"{strumenti.name}/{p.relative_to(strumenti).as_posix()}")
    return righe





_PUO_PORTARE = re.compile(
    r"\b(?:" + "|".join(sorted(PRODUTTORI)) + r")\s*\("
    r"|\b(?:" + "|".join(sorted(ALIAS_PAROLE)) + r")\.[A-Z]"
    r"|[\"'](?:" + "|".join(sorted(CAMPI_DI_PAROLE)) + r")[\"']"
    r"|\b(?:" + "|".join(MODULI_DELLE_FRASI) + r")\b"
)


def _non_ammesse(trovate: list[Riga], eccezioni: list[dict]) -> tuple[list[str], set[int]]:
    ""
    out = []
    usate: set[int] = set()
    for r in trovate:
        i = next(
            (
                i
                for i, a in enumerate(eccezioni)
                if a.get("file") == r.file and (a.get("testo") or "").strip() == r.testo
            ),
            None,
        )
        if i is None:
            out.append(str(r))
        else:
            usate.add(i)
    return out, usate


def problemi_dei_file(
    percorsi: list[str | Path], percorso_ammessi: Path = AMMESSI, swift: bool = False
) -> list[str]:
    ""

    eccezioni = ammessi(percorso_ammessi)
    trovate: list[Riga] = []
    tradotte: set[str] | None = None
    for p in percorsi:
        p = Path(p).resolve()
        if p.suffix not in ((".py", ".swift") if swift else (".py",)) or set(p.parts) & SALTA_FUORI:
            continue
        if p.is_relative_to(CARTELLA):
            nome = p.relative_to(CARTELLA).as_posix()
        elif p.is_relative_to(FUORI):
            nome = f"{FUORI.name}/{p.relative_to(FUORI).as_posix()}"
        else:
            continue
        try:
            testo = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if p.suffix == ".swift":
            if tradotte is None:
                tradotte = tradotte_del_motore()
            trovate += analizza_swift(testo, nome, tradotte)
        else:
            trovate += analizza_testo(testo, nome)
    return _non_ammesse(trovate, eccezioni)[0]


def problemi(
    radice: Path = CARTELLA,
    percorso_ammessi: Path = AMMESSI,
    fuori: Path | None = None,
    swift: bool = False,
) -> list[str]:
    ""





    from sb_lingua import F

    trovate = trova(radice) + (trova_fuori(fuori, radice) if fuori is not None else [])
    if swift:
        trovate += trova_swift(radice)
    eccezioni = ammessi(percorso_ammessi)
    out, usate = _non_ammesse(trovate, eccezioni)
    for i, a in enumerate(eccezioni):
        if not (a.get("perche") or "").strip():
            out.append(
                F(
                    f"confronti_ammessi.json: l'eccezione «{a.get('testo')}» non dice perché",
                    f"confronti_ammessi.json: the exception “{a.get('testo')}” does not say why",
                )
            )
        if i not in usate:
            out.append(
                F(
                    f"confronti_ammessi.json: l'eccezione «{a.get('testo')}» in {a.get('file')} non trova "
                    "più la sua riga, si toglie",
                    f"confronti_ammessi.json: the exception “{a.get('testo')}” in {a.get('file')} no longer "
                    "finds its line, remove it",
                )
            )
    return out



SABOTAGGI = {
    "prefisso_tradotto": 'def f(x):\n    return x.removeprefix(L("non chiusi: ", ": "))\n',
    "nome_tradotto": (
        'def f(g):\n    nome = L("scarico", "download")\n    return g.get("nome") == "scarico"\n'
    ),
    "frase_di_quando": 'def f(ts):\n    q = quando(ts)\n    return q.startswith("il ")\n',
    "parola_nel_dizionario": 'def f(x):\n    return x == P.CAPSULA["mai"]\n',
    "parola_in_una_frase": (
        'def f(esito):\n    frase = esito.get("frase") or ""\n    return "riavviato" in frase\n'
    ),

    "frase_di_t": 'from sb_lingua import t\n\n\ndef f(x):\n    return x == t(TAB, "chiusi")\n',
    "l_con_un_altro_nome": 'from sb_lingua import L as T\n\n\ndef f(x):\n    return x.startswith(T("a", "b"))\n',
    "vista_di_scegli": 'from sb_lingua import scegli\n\nX = scegli(_X)\n\n\ndef f(x):\n    return x == X["mai"]\n',
    "numero_di_sb_forma": 'import sb_forma as SF\n\n\ndef f(n):\n    s = SF.numero(n)\n    return "." in s\n',
    "swift_l_l_confrontata": 'if sezione == L.l("cartelle condivise", "shared drives") { }\n',
    "swift_frase_del_motore": 'if sezione == "cartelle condivise" { }\n',
}

SABOTAGGI_SWIFT = {"swift_l_l_confrontata", "swift_frase_del_motore"}
TRADOTTE_DEL_SABOTAGGIO = frozenset({"cartelle condivise"})


def sabota() -> list[str]:
    ""
    mancati = []
    for n, testo in SABOTAGGI.items():
        if n in SABOTAGGI_SWIFT:
            visto = analizza_swift(testo, f"sabotaggio-{n}.swift", set(TRADOTTE_DEL_SABOTAGGIO))
        else:
            visto = analizza_testo(testo, f"sabotaggio-{n}.py")
        if not visto:
            mancati.append(n)
    return mancati


def main(argv: list[str] | None = None) -> int:
    ""


    import argparse

    from sb_lingua import L

    ap = argparse.ArgumentParser(prog="sb_frasi_tradotte.py")
    modo = ap.add_mutually_exclusive_group()
    modo.add_argument(
        "--controlla",
        action="store_true",
        help=L(
            "tutto tools/: le righe che decidono su una frase tradotta",
            "all of tools/: the lines that decide on a translated phrase",
        ),
    )
    modo.add_argument(
        "--file", nargs="+", metavar="PERCORSO", help=L("solo questi file", "only these files")
    )
    ap.add_argument(
        "--sabota", action="store_true", help=L("anche i guasti piantati", "the planted faults too")
    )
    ap.add_argument(
        "--swift",
        action="store_true",
        help=L(
            "con --controlla o --file anche i sorgenti Swift",
            "the Swift sources too, with --controlla or --file",
        ),
    )
    a = ap.parse_args(argv)
    if not (a.controlla or a.file or a.sabota):
        ap.print_help()
        return 0
    if a.file:
        trovati = problemi_dei_file(a.file, swift=a.swift)
    else:
        trovati = problemi(fuori=FUORI, swift=a.swift) if a.controlla else []
    mancati = sabota() if a.sabota else []
    for p in trovati:
        print(f"✗ {p}")
    for g in mancati:
        print(
            L(
                f"✗ la guardia non vede il guasto piantato «frase_tradotta_{g}»",
                f"✗ the guard does not see the planted fault “frase_tradotta_{g}”",
            )
        )
    return 1 if trovati or mancati else 0


if __name__ == "__main__":
    raise SystemExit(main())
