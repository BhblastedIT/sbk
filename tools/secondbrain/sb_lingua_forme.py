""











































from __future__ import annotations

import ast
import io
import re
import sys
import tokenize
from typing import NamedTuple




def _inizi(testo: str) -> list:
    ""
    inizi = [0]
    for i, c in enumerate(testo):
        if c == "\n":
            inizi.append(i + 1)
    return inizi


def _assoluto(inizi: list, posizione: tuple) -> int:
    return inizi[posizione[0] - 1] + posizione[1]




_PARENTESI_APERTE = {"(", "[", "{"}
_PARENTESI_CHIUSE = {")", "]", "}"}


def chiamate_l_python(testo: str):
    ""



    try:
        gettoni = list(tokenize.generate_tokens(io.StringIO(testo).readline))
    except (tokenize.TokenError, SyntaxError, ValueError):
        return None
    inizi = _inizi(testo)
    trovate = []
    for i, g in enumerate(gettoni[:-1]):
        if g.type != tokenize.NAME or g.string not in ("L", "F"):
            continue
        if i > 0 and gettoni[i - 1].type == tokenize.OP and gettoni[i - 1].string == ".":
            continue
        if gettoni[i + 1].type != tokenize.OP or gettoni[i + 1].string != "(":
            continue
        livello, inizio, argomenti, j = 0, None, [], i + 1
        while j < len(gettoni):
            t = gettoni[j]
            if t.type == tokenize.OP and t.string in _PARENTESI_APERTE:
                livello += 1
                if livello == 1:
                    inizio = _assoluto(inizi, t.end)
            elif t.type == tokenize.OP and t.string in _PARENTESI_CHIUSE:
                livello -= 1
                if livello == 0:
                    argomenti.append((inizio, _assoluto(inizi, t.start)))
                    trovate.append((_assoluto(inizi, g.start), _assoluto(inizi, t.end), argomenti))
                    break
            elif t.type == tokenize.OP and t.string == "," and livello == 1:
                argomenti.append((inizio, _assoluto(inizi, t.start)))
                inizio = _assoluto(inizi, t.end)
            j += 1
    return trovate




_GREZZA = re.compile(r'#+"')


def _scansiona_swift(testo: str, i: int = 0, fino_a_parentesi: bool = False):
    ""


    pezzi: list = []
    n = len(testo)
    profondita = 0
    while i < n:
        c = testo[i]
        if c == "/" and testo.startswith("//", i):
            fine = testo.find("\n", i)
            fine = n if fine < 0 else fine
            pezzi.append((i, fine, "commento"))
            i = fine
            continue
        if c == "/" and testo.startswith("/*", i):
            livello, j = 1, i + 2
            while j < n and livello:
                if testo.startswith("/*", j):
                    livello, j = livello + 1, j + 2
                elif testo.startswith("*/", j):
                    livello, j = livello - 1, j + 2
                else:
                    j += 1
            pezzi.append((i, j, "commento"))
            i = j
            continue
        if c == '"' or (c == "#" and _GREZZA.match(testo, i)):
            fine = _fine_stringa_swift(testo, i)
            pezzi.append((i, fine, "stringa"))
            i = fine
            continue
        if fino_a_parentesi:
            if c == "(":
                profondita += 1
            elif c == ")":
                if profondita == 0:
                    return pezzi, i + 1
                profondita -= 1
        i += 1
    return pezzi, n


def _fine_stringa_swift(testo: str, i: int) -> int:
    n = len(testo)
    cancelletti = 0
    while i < n and testo[i] == "#":
        cancelletti += 1
        i += 1
    multi = testo.startswith('"""', i)
    i += 3 if multi else 1
    chiusura = ('"""' if multi else '"') + "#" * cancelletti
    escape = "\\" + "#" * cancelletti
    while i < n:
        if testo.startswith(escape, i):
            j = i + len(escape)
            if j < n and testo[j] == "(":
                _, i = _scansiona_swift(testo, j + 1, fino_a_parentesi=True)
                continue
            i = j + 1
            continue
        if testo.startswith(chiusura, i):
            return i + len(chiusura)
        if not multi and testo[i] == "\n":
            return i
        i += 1
    return n


def _argomenti(testo: str, aperta: int, salta: list):
    ""
    livello, j, inizio, argomenti = 0, aperta, aperta + 1, []
    salti = sorted(salta)
    k = 0
    n = len(testo)
    while j < n:
        while k < len(salti) and salti[k][1] <= j:
            k += 1
        if k < len(salti) and salti[k][0] <= j < salti[k][1]:
            j = salti[k][1]
            continue
        c = testo[j]
        if c in "([{":
            livello += 1
        elif c in ")]}":
            livello -= 1
            if livello == 0:
                argomenti.append((inizio, j))
                return argomenti, j + 1
        elif c == "," and livello == 1:
            argomenti.append((inizio, j))
            inizio = j + 1
        j += 1
    return None



_L_SWIFT = re.compile(r"(?<![\w.])(?:[A-Z]\w*\.)?L\.l\s*\(")


def chiamate_l_swift(testo: str) -> list:
    ""

    pezzi, _ = _scansiona_swift(testo)
    salta = [(a, b) for a, b, _ in pezzi]
    trovate = []
    for m in _L_SWIFT.finditer(testo):
        if any(a <= m.start() < b for a, b in salta):
            continue
        esito = _argomenti(testo, m.end() - 1, [s for s in salta if s[0] >= m.end()])
        if esito is not None:
            trovate.append((m.start(), esito[1], esito[0]))
    return trovate




_RE_IMPORT_LINGUA = re.compile(
    r"(?m)^[ \t]*from[ \t]+sb_lingua[ \t]+import[ \t]+\(?[^\n#]*\b[LF]\b"
)


def importa_l_o_f(testo: str) -> bool:
    ""

    return bool(_RE_IMPORT_LINGUA.search(testo))





class Forma(NamedTuple):
    ""


    tipo: str
    riga: int
    chiave: str
    it: str
    en: str
    it_da: int
    it_a: int
    en_da: int
    en_a: int


class _Sorgente:
    ""

    def __init__(self, testo: str) -> None:
        self.testo = testo
        self.righe = testo.split("\n")
        self.inizi = _inizi(testo)

    def posizione(self, riga: int, colonna_byte: int) -> int:
        r = self.righe[riga - 1] if riga - 1 < len(self.righe) else ""
        return self.inizi[riga - 1] + len(
            r.encode("utf-8")[:colonna_byte].decode("utf-8", "replace")
        )

    def pezzo(self, nodo: ast.AST) -> tuple:
        a = self.posizione(nodo.lineno, nodo.col_offset)
        b = self.posizione(nodo.end_lineno, nodo.end_col_offset)
        return a, b, self.testo[a:b]




_NODI_ELENCO = (ast.Tuple, ast.List)
_UGUALE_O_DIVERSO = (ast.Eq, ast.NotEq)
_TIPI_CHIAVE = (str, int)


def _testo(nodo: ast.AST) -> bool:
    ""
    return (isinstance(nodo, ast.Constant) and isinstance(nodo.value, str)) or isinstance(
        nodo, ast.JoinedStr
    )


def _stesso(pezzo: str, nodo: ast.AST) -> bool:
    ""
    try:
        return ast.dump(ast.parse("(" + pezzo + "\n)", mode="eval").body) == ast.dump(nodo)
    except (SyntaxError, ValueError):
        return False


def _chiave_di(nodo) -> str:
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, _TIPI_CHIAVE):
        return str(nodo.value)
    return "?"



_DEFINIZIONI_DELLA_LINGUA = {"L": ["it", "en"], "F": ["it", "en"]}


class _Nomi:
    ""







    def __init__(self, albero: ast.AST) -> None:
        self.presi: dict = {}
        self.moduli: set = set()
        for n in getattr(albero, "body", []):
            if (
                isinstance(n, ast.FunctionDef)
                and n.name in _DEFINIZIONI_DELLA_LINGUA
                and [a.arg for a in n.args.posonlyargs + n.args.args]
                == _DEFINIZIONI_DELLA_LINGUA[n.name]
                and not (n.args.vararg or n.args.kwarg or n.args.kwonlyargs)
            ):
                self.presi[n.name] = n.name
        for n in ast.walk(albero):
            if isinstance(n, ast.ImportFrom) and n.module == "sb_lingua" and not n.level:
                for a in n.names:
                    self.presi[a.asname or a.name] = a.name
            elif isinstance(n, ast.Import):
                for a in n.names:
                    if a.name == "sb_lingua":
                        self.moduli.add(a.asname or a.name)

    def vero(self, nodo: ast.AST):
        ""
        if isinstance(nodo, ast.Name):
            return self.presi.get(nodo.id)
        if (
            isinstance(nodo, ast.Attribute)
            and isinstance(nodo.value, ast.Name)
            and nodo.value.id in self.moduli
        ):
            return nodo.attr
        return None


def _legge_l_ambiente(nodo: ast.AST) -> bool:
    ""
    if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute) and nodo.args:
        primo = nodo.args[0]
        if not (isinstance(primo, ast.Constant) and primo.value == "SB_LINGUA"):
            return False
        f = nodo.func
        if f.attr == "getenv":
            return True
        return f.attr == "get" and isinstance(f.value, ast.Attribute) and f.value.attr == "environ"
    if (
        isinstance(nodo, ast.Subscript)
        and isinstance(nodo.value, ast.Attribute)
        and nodo.value.attr == "environ"
    ):
        s = nodo.slice
        s = getattr(s, "value", s) if type(s).__name__ == "Index" else s
        return isinstance(s, ast.Constant) and s.value == "SB_LINGUA"
    return False


def _lettura(nodo: ast.AST, nomi: _Nomi) -> bool:
    ""

    if _legge_l_ambiente(nodo):
        return True
    if isinstance(nodo, ast.Call) and not nodo.keywords:
        vero = nomi.vero(nodo.func)
        if vero == "lingua" and not nodo.args:
            return True
        if (
            vero == "L"
            and len(nodo.args) == 2
            and all(isinstance(a, ast.Constant) for a in nodo.args)
        ):
            return [a.value for a in nodo.args] == ["it", "en"]
    return False


def _test_inglese(nodo: ast.AST, nomi: _Nomi):
    ""
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, ast.Not):
        dentro = _test_inglese(nodo.operand, nomi)
        return None if dentro is None else not dentro
    if nomi.vero(nodo) == "EN":
        return True
    if (
        isinstance(nodo, ast.Call)
        and not nodo.args
        and not nodo.keywords
        and nomi.vero(nodo.func) == "inglese"
    ):
        return True
    if (
        isinstance(nodo, ast.Compare)
        and len(nodo.ops) == 1
        and isinstance(nodo.ops[0], _UGUALE_O_DIVERSO)
    ):
        a, b = nodo.left, nodo.comparators[0]
        if _lettura(b, nomi) and isinstance(a, ast.Constant):
            a, b = b, a
        if _lettura(a, nomi) and isinstance(b, ast.Constant) and b.value in ("it", "en"):
            uguale = isinstance(nodo.ops[0], ast.Eq)
            return uguale if b.value == "en" else not uguale
    return None


class _Lettore:
    def __init__(self, testo: str, albero: ast.Module) -> None:
        self.s = _Sorgente(testo)
        self.albero = albero
        self.nomi = _Nomi(albero)
        self.forme: list = []
        self.visti: set = set()

        self.saltate = 0
        self.in_fstring: set = set()
        for n in ast.walk(albero):
            if isinstance(n, ast.JoinedStr):
                for v in n.values:
                    for dentro in ast.walk(v):
                        self.in_fstring.add(id(dentro))

    def aggiungi(self, tipo: str, chiave: str, it: ast.AST, en: ast.AST, riga: int = 0) -> None:
        a, b, t_it = self.s.pezzo(it)
        c, d, t_en = self.s.pezzo(en)
        if (a, c) in self.visti:
            return


        if id(it) in self.in_fstring or id(en) in self.in_fstring:
            if not (_stesso(t_it, it) and _stesso(t_en, en)):
                self.saltate += 1
                return
        self.visti.add((a, c))
        self.forme.append(Forma(tipo, riga or it.lineno, chiave, t_it, t_en, a, b, c, d))


    def chiamate(self) -> None:
        for n in ast.walk(self.albero):
            if not isinstance(n, ast.Call) or n.keywords or len(n.args) != 2:
                continue
            vero = self.nomi.vero(n.func)
            if vero in ("L", "F"):
                self.aggiungi(vero, "", n.args[0], n.args[1], n.lineno)


    def foglie(self, nodo: ast.AST, chiave: str) -> None:
        if (
            isinstance(nodo, ast.Tuple)
            and len(nodo.elts) == 2
            and all(_testo(e) for e in nodo.elts)
        ):
            self.aggiungi("coppie", chiave, nodo.elts[0], nodo.elts[1])
        elif isinstance(nodo, _NODI_ELENCO):
            for i, e in enumerate(nodo.elts):
                self.foglie(e, f"{chiave}[{i}]")
        elif isinstance(nodo, ast.Dict):
            for k, v in zip(nodo.keys, nodo.values):
                self.foglie(v, f"{chiave}[{_chiave_di(k)}]")

    def coppie(self) -> None:
        for n in ast.walk(self.albero):
            if (
                isinstance(n, ast.AnnAssign)
                and isinstance(n.target, ast.Name)
                and isinstance(n.value, ast.Dict)
                and self.nomi.vero(n.annotation) == "Coppie"
            ):
                self.foglie(n.value, n.target.id)


    def appaia(self, tipo: str, chiave: str, it: ast.AST, en: ast.AST) -> None:
        if _testo(it) and _testo(en):
            self.aggiungi(tipo, chiave, it, en)
        elif isinstance(it, ast.Dict) and isinstance(en, ast.Dict):
            voci_en = {_chiave_di(k): v for k, v in zip(en.keys, en.values) if k is not None}
            for k, v in zip(it.keys, it.values):
                if k is not None and _chiave_di(k) in voci_en:
                    self.appaia(tipo, f"{chiave}[{_chiave_di(k)}]", v, voci_en[_chiave_di(k)])
        elif isinstance(it, _NODI_ELENCO) and isinstance(en, _NODI_ELENCO):
            if len(it.elts) == len(en.elts):
                for i, (x, y) in enumerate(zip(it.elts, en.elts)):
                    self.appaia(tipo, f"{chiave}[{i}]", x, y)

    @staticmethod
    def _assegnazioni(corpo: list) -> list:
        ""
        out = []
        for st in corpo:
            if (
                isinstance(st, ast.Assign)
                and len(st.targets) == 1
                and isinstance(st.targets[0], ast.Name)
            ):
                out.append((st.targets[0].id, st.value, st))
            elif (
                isinstance(st, ast.AnnAssign)
                and isinstance(st.target, ast.Name)
                and st.value is not None
            ):
                out.append((st.target.id, st.value, st))
        return out

    def gemelli(self) -> None:
        primi: dict = {}
        for nome, valore, _ in self._assegnazioni(self.albero.body):
            primi.setdefault(nome, valore)
        for nome, valore in primi.items():
            pezzi = nome.split("_")
            for i, p in enumerate(pezzi):
                if p not in ("IT", "it"):
                    continue
                gemello = "_".join(pezzi[:i] + [("EN" if p == "IT" else "en")] + pezzi[i + 1 :])
                if gemello in primi:
                    self.appaia("gemello", nome, valore, primi[gemello])
                    break

    def blocchi(self) -> None:
        prima: dict = {}
        for st in self.albero.body:
            if isinstance(st, ast.If):
                inglese = _test_inglese(st.test, self.nomi)
                if inglese is not None:
                    ramo_en, ramo_it = (st.body, st.orelse) if inglese else (st.orelse, st.body)
                    italiani = dict(prima)
                    for nome, valore, _ in self._assegnazioni(ramo_it):
                        italiani[nome] = valore
                    self.ramo_inglese(ramo_en, italiani)
            for nome, valore, _ in self._assegnazioni([st]):
                prima[nome] = valore

    def ramo_inglese(self, ramo: list, italiani: dict) -> None:
        for st in ramo:
            if isinstance(st, ast.Assign) and len(st.targets) == 1:
                bersaglio = st.targets[0]
                if isinstance(bersaglio, ast.Name) and bersaglio.id in italiani:

                    self.appaia("blocco", bersaglio.id, italiani[bersaglio.id], st.value)
                elif (
                    isinstance(bersaglio, ast.Subscript)
                    and isinstance(bersaglio.value, ast.Name)
                    and isinstance(italiani.get(bersaglio.value.id), ast.Dict)
                ):
                    s = bersaglio.slice
                    s = getattr(s, "value", s) if type(s).__name__ == "Index" else s
                    it_d = italiani[bersaglio.value.id]
                    for k, v in zip(it_d.keys, it_d.values):
                        if k is not None and _chiave_di(k) == _chiave_di(s):
                            self.appaia(
                                "blocco", f"{bersaglio.value.id}[{_chiave_di(s)}]", v, st.value
                            )
            elif (
                isinstance(st, ast.Expr)
                and isinstance(st.value, ast.Call)
                and isinstance(st.value.func, ast.Attribute)
                and st.value.func.attr == "update"
                and isinstance(st.value.func.value, ast.Name)
                and len(st.value.args) == 1
                and isinstance(st.value.args[0], ast.Dict)
                and isinstance(italiani.get(st.value.func.value.id), ast.Dict)
            ):
                nome = st.value.func.value.id
                self.appaia("blocco", nome, italiani[nome], st.value.args[0])

    def scelte(self) -> None:
        for n in ast.walk(self.albero):
            if isinstance(n, ast.IfExp):
                inglese = _test_inglese(n.test, self.nomi)
                if inglese is None:
                    continue
                en, it = (n.body, n.orelse) if inglese else (n.orelse, n.body)

                self.appaia("scelta", "", it, en)

    def dati(self) -> None:
        for n in ast.walk(self.albero):
            if not isinstance(n, ast.Dict) or any(k is None for k in n.keys):
                continue
            voci = {}
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    voci[k.value] = v
            if set(voci) == {"it", "en"} and len(n.keys) == 2:
                if _testo(voci["it"]) and _testo(voci["en"]):
                    self.aggiungi("dati", "", voci["it"], voci["en"])
                continue
            for k, v in voci.items():
                gemello = voci.get(k + "_en")
                if not k.endswith("_en") and gemello is not None and _testo(v) and _testo(gemello):
                    self.aggiungi("campo", k, v, gemello)


def forme(testo: str, linguaggio: str):
    ""

    if linguaggio == "swift":
        out = []
        for inizio, _fine, argomenti in chiamate_l_swift(testo):
            if argomenti and not testo[argomenti[-1][0] : argomenti[-1][1]].strip():
                argomenti = argomenti[:-1]
            if len(argomenti) != 2:
                continue
            (a, b), (c, d) = argomenti
            ta, tb = testo[a:b], testo[c:d]
            a, b = a + len(ta) - len(ta.lstrip()), b - (len(ta) - len(ta.rstrip()))
            c, d = c + len(tb) - len(tb.lstrip()), d - (len(tb) - len(tb.rstrip()))
            out.append(
                Forma(
                    "L.l", testo.count("\n", 0, inizio) + 1, "", testo[a:b], testo[c:d], a, b, c, d
                )
            )
        return out
    if linguaggio != "python":
        return []
    try:
        albero = ast.parse(testo)
    except (SyntaxError, ValueError):
        return None
    lettore = _Lettore(testo, albero)
    lettore.chiamate()
    lettore.coppie()
    lettore.gemelli()
    lettore.blocchi()
    lettore.scelte()
    lettore.dati()
    return sorted(lettore.forme, key=lambda f: (f.it_da, f.en_da))


def linguaggio_di(percorso: str):
    ""
    if percorso.endswith(".py"):
        return "python"
    if percorso.endswith(".swift"):
        return "swift"
    return None


def main(argv=None) -> int:



    import os

    qui = os.path.dirname(os.path.abspath(__file__))
    if qui not in sys.path:
        sys.path.append(qui)
    from sb_lingua import F

    argomenti = list(sys.argv[1:] if argv is None else argv)
    con_testo = "--testo" in argomenti
    file = [a for a in argomenti if a != "--testo"]
    if not file:
        print(__doc__)
        return 2
    esito = 0
    for percorso in file:
        linguaggio = linguaggio_di(percorso)
        try:
            with open(percorso, encoding="utf-8") as fh:
                testo = fh.read()
        except (OSError, UnicodeDecodeError) as e:
            print(
                F(
                    f"{percorso}: non si legge ({type(e).__name__})",
                    f"{percorso}: cannot be read ({type(e).__name__})",
                )
            )
            esito = 1
            continue
        trovate = forme(testo, linguaggio or "")
        if trovate is None:
            print(
                F(
                    f"{percorso}: il Python non si legge",
                    f"{percorso}: the Python code cannot be parsed",
                )
            )
            esito = 1
            continue
        conti: dict = {}
        for f in trovate:
            conti[f.tipo] = conti.get(f.tipo, 0) + 1
            riga = f"{percorso}:{f.riga} {f.tipo} {f.chiave}".rstrip()
            print(f"{riga}  {f.it!r} | {f.en!r}" if con_testo else riga)
        print(
            f"{percorso}: {len(trovate)} forme "
            + " ".join(f"{k}={v}" for k, v in sorted(conti.items()))
        )
    return esito


if __name__ == "__main__":
    sys.exit(main())
