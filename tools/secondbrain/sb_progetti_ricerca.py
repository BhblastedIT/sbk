""


















































from __future__ import annotations

import bisect
import json
import re
import sys
import unicodedata

VERSIONE = 1


PESI_CAMPO = {
    "codice": 100,
    "nome": 100,

    "numero_prima": 95,
    "nome_passato": 90,
    "alias": 85,
    "campo": 50,
    "pagina": 40,
    "cartella": 40,
    "entita": 35,
    "task": 30,
}


PESI_MODO = {
    "parola": 1.0,
    "spazi": 0.9,
    "cifre": 0.9,
    "inizio": 0.85,
    "radice": 0.8,
    "sinonimo": 0.6,
    "refuso": 0.5,
}

PREMIO_ALTRO_CAMPO = 5
ALTRI_CAMPI_MAX = 4
PREMIO_VICINE = 25


PREMIO_UGUALE = 30

CAMPI_UGUALI = frozenset({"codice", "numero_prima", "nome", "alias"})

INIZIO_PIENO = 4

REFUSO_MIN = 5
REFUSO_UNO = 7
RADICE_MIN = 6

DOMANDA_BREVE = 2


CAMPI_CORTI = frozenset(
    {"codice", "numero_prima", "nome", "nome_passato", "alias", "entita", "pagina"}
)

CAMPI_BREVI = frozenset({"codice", "numero_prima", "nome", "alias"})

CAMPI_ATTACCATI = frozenset({"codice", "numero_prima", "alias"})


CHIAVE_CAMPO = {
    "codice": "perche_codice",
    "numero_prima": "perche_numero_prima",
    "nome": "perche_nome",
    "nome_passato": "perche_nome_passato",
    "alias": "perche_alias",
    "campo": "perche_campo",
    "pagina": "perche_pagina",
    "cartella": "perche_cartella",
    "entita": "perche_entita",
    "task": "perche_task",
}
CHIAVE_MODO = {
    "sinonimo": "perche_sinonimo",
    "refuso": "perche_errore",
    "cifre": "perche_cifre",
    "parole vicine": "perche_vicine",
    "alcune parole": "ricerca_parziale",
}

NUMERI = {
    "0": "zero",
    "1": "uno",
    "2": "due",
    "3": "tre",
    "4": "quattro",
    "5": "cinque",
    "6": "sei",
    "7": "sette",
    "8": "otto",
    "9": "nove",
    "10": "dieci",
}
LETTERE = {
    "a": "a",
    "b": "bi",
    "c": "ci",
    "d": "di",
    "e": "e",
    "f": "effe",
    "g": "gi",
    "h": "acca",
    "i": "i",
    "k": "cappa",
    "l": "elle",
    "m": "emme",
    "n": "enne",
    "o": "o",
    "p": "pi",
    "q": "cu",
    "r": "erre",
    "s": "esse",
    "t": "ti",
    "u": "u",
    "v": "vu",
    "w": "doppiavu",
    "x": "ics",
    "y": "ipsilon",
    "z": "zeta",
}




SINONIMI_FORTI = [
    ["acquisizione", "acquisizioni", "acquisition", "acquisto", "acquisire", "rilevare", "comprare", "buyout", "m&a",
     "fusione", "merger"],
    ["contratto", "contract", "accordo", "agreement"],
    ["riservatezza", "nda", "non disclosure"],
    ["investitore", "investitori", "investor", "investors"],
    ["raccolta", "fundraising", "round", "aumento di capitale"],
    ["sito", "website", "sito web", "landing", "pagina web"],
    ["ecommerce", "e-commerce", "negozio online", "shop", "online store"],
    ["fattura", "fatture", "invoice", "fatturazione", "billing"],
    ["assunzione", "assunzioni", "hiring", "recruiting", "selezione"],
    ["prezzo", "prezzi", "pricing", "listino"],
    ["campagna", "campagne", "campaign", "inserzioni", "ads", "adv", "pubblicità"],
    ["presentazione", "deck", "slide", "pitch deck"],
    ["contenuti", "content", "editoriale"],
    ["motore", "engine", "automazione", "automation"],
    ["relazioni", "relationship", "rete", "network"],
    ["cliente", "clienti", "customer", "client"],
]


SINONIMI_VICINI = {
    "acquisizione": ["socio", "soci", "entrare socio", "quota", "quote", "partecipazione", "stake", "equity",
                     "term sheet", "lettera d'intenti", "loi", "due diligence", "closing", "valutazione", "cessione"],
    "investitore": ["socio", "quota", "term sheet", "equity"],
    "assunzione": ["candidato", "candidati", "colloquio", "talent"],
    "sito": ["dominio", "domain", "seo"],
    "campagna": ["lead", "contatti", "outreach"],
    "contratto": ["firma", "signature"],
    "motore": ["pipeline", "agenti"],
    "presentazione": ["artifact", "pagina"],
}

_SEGNI_SPECIALI = str.maketrans(
    {"ø": "o", "ł": "l", "đ": "d", "œ": "oe", "æ": "ae", "ß": "ss", "ı": "i"}
)
_NON_PAROLA = re.compile(r"[^a-z0-9]+")
_PEZZI_CIFRE = re.compile(r"\d+|[a-z]")



def piega(s: str) -> str:
    ""
    s = unicodedata.normalize("NFKD", (s or "").casefold().translate(_SEGNI_SPECIALI))
    s = "".join(c for c in s if not unicodedata.combining(c)).translate(_SEGNI_SPECIALI)
    return " ".join(_NON_PAROLA.sub(" ", s).split())


def varianti_cifre(tok: str) -> set[str]:
    ""
    if len(tok) > 4 or not re.search(r"\d", tok) or not re.search(r"[a-z]", tok):
        return set()
    pezzi = _PEZZI_CIFRE.findall(tok)
    if not all(p in NUMERI or p in LETTERE for p in pezzi):
        return set()
    return {"".join(NUMERI.get(p) or LETTERE[p] for p in pezzi)}


def lev(a: str, b: str, tetto: int) -> int:
    ""
    if abs(len(a) - len(b)) > tetto:
        return tetto + 1
    prec2: list[int] | None = None
    prec = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        minimo = i
        for j, cb in enumerate(b, 1):
            cur[j] = min(prec[j] + 1, cur[j - 1] + 1, prec[j - 1] + (ca != cb))
            if prec2 is not None and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                cur[j] = min(cur[j], prec2[j - 2] + 1)
            minimo = min(minimo, cur[j])
        if minimo > tetto:
            return tetto + 1
        prec2, prec = prec, cur
    return prec[-1]


def mappa_sinonimi(forti=None, vicini=None) -> dict[str, list[str]]:
    ""
    out: dict[str, set[str]] = {}
    for gruppo in list(SINONIMI_FORTI) + list(forti or []):
        pieghe = [piega(x) for x in gruppo if piega(x)]
        for a in pieghe:
            out.setdefault(a, set()).update(b for b in pieghe if b != a)
    for fonte in (SINONIMI_VICINI, vicini or {}):
        for da, verso in fonte.items():
            k = piega(da)
            if k:
                out.setdefault(k, set()).update(
                    piega(v) for v in verso if piega(v) and piega(v) != k
                )
    return {k: sorted(v) for k, v in out.items() if v}


def tabelle() -> dict:
    ""
    return {
        "versione": VERSIONE,
        "pesi_campo": dict(PESI_CAMPO),
        "pesi_modo": dict(PESI_MODO),
        "premio_altro_campo": PREMIO_ALTRO_CAMPO,
        "altri_campi_max": ALTRI_CAMPI_MAX,
        "premio_vicine": PREMIO_VICINE,
        "premio_uguale": PREMIO_UGUALE,
        "campi_uguali": sorted(CAMPI_UGUALI),
        "inizio_pieno": INIZIO_PIENO,
        "refuso_min": REFUSO_MIN,
        "refuso_uno": REFUSO_UNO,
        "radice_min": RADICE_MIN,
        "domanda_breve": DOMANDA_BREVE,
        "campi_corti": sorted(CAMPI_CORTI),
        "campi_brevi": sorted(CAMPI_BREVI),
        "campi_attaccati": sorted(CAMPI_ATTACCATI),
        "chiave_campo": dict(CHIAVE_CAMPO),
        "chiave_modo": dict(CHIAVE_MODO),
        "numeri": dict(NUMERI),
        "lettere": dict(LETTERE),
        "sinonimi": mappa_sinonimi(),
    }



def _da_fonti(d: dict) -> list[dict]:
    ""

    progetti = [dict(p) for p in (d.get("progetti") or [])]
    fonti = d.get("fonti")
    if not fonti:
        return progetti
    per_posto = {p.get("i", n): p for n, p in enumerate(progetti)}
    for p in progetti:
        p["voci"] = list(p.get("voci") or [])
    for x in fonti:
        p = per_posto.get(x.get("p"))
        if p is not None:
            p["voci"].append({"f": x.get("campo"), "t": x.get("testo"), "e": x.get("etichetta")})
    return progetti


def _riservati(progetti: list[dict]) -> set[str]:
    ""
    padre = {p.get("id"): p.get("padre") for p in progetti}
    segnati = {p.get("id") for p in progetti if p.get("riservato")}
    out = set()
    for pid in padre:
        x, visti = pid, set()
        while x and x not in visti:
            if x in segnati:
                out.add(pid)
                break
            visti.add(x)
            x = padre.get(x)
    return out


class Indice:
    ""



    def __init__(self, progetti, sinonimi_forti=None, sinonimi_vicini=None):
        if isinstance(progetti, dict):
            sinonimi_forti = sinonimi_forti or progetti.get("sinonimi_forti")
            sinonimi_vicini = sinonimi_vicini or progetti.get("sinonimi_vicini")
            progetti = _da_fonti(progetti)
        via = _riservati(progetti)
        self.progetti = [p for p in progetti if p.get("id") and p.get("id") not in via]
        self.sinonimi = mappa_sinonimi(sinonimi_forti, sinonimi_vicini)
        self.inv: dict[str, list[tuple[int, str, str]]] = {}
        self.pinv: dict[str, list[tuple[int, str, str]]] = {}
        self.cinv: dict[str, list[tuple[int, str, str]]] = {}

        self.uguali: dict[str, set[str]] = {}
        for ri, p in enumerate(self.progetti):
            voci = list(p.get("voci") or [])
            if p.get("nome") and not any(v.get("f") == "nome" for v in voci):
                voci.insert(0, {"f": "nome", "t": p["nome"]})
            if p.get("codice") and not any(v.get("f") == "codice" for v in voci):
                voci.insert(0, {"f": "codice", "t": p["codice"]})
            visti: set[tuple[str, str, str]] = set()
            for v in voci:
                f = v.get("f")
                if f not in PESI_CAMPO:
                    continue
                testo = str(v.get("t") or "")
                etich = str(v.get("e") or testo)
                toks = piega(testo).split()
                if not toks:
                    continue
                if f in CAMPI_UGUALI:
                    self.uguali.setdefault(p["id"], set()).add("".join(toks))
                for t in set(toks):
                    self._metti(self.inv, t, ri, f, etich, visti, "i")
                    for c in varianti_cifre(t):
                        self._metti(self.cinv, c, ri, f, etich, visti, "c")
                for n in (2, 3):
                    for i in range(len(toks) - n + 1):
                        self._metti(self.pinv, "".join(toks[i : i + n]), ri, f, etich, visti, "p")
                if f in CAMPI_ATTACCATI and len(toks) > 1:
                    self._metti(self.inv, "".join(toks), ri, f, etich, visti, "i")
        self.chiavi = sorted(self.inv)

        self.pchiavi = sorted(self.pinv)
        self.cchiavi = sorted(self.cinv)
        self.secchi: dict[tuple[str, int], list[str]] = {}
        for t in self.chiavi:
            self.secchi.setdefault((t[:1], len(t)), []).append(t)

    @staticmethod
    def _metti(dove, chiave, ri, f, etich, visti, quale):
        k = (quale + chiave, str(ri), f)
        if k in visti:
            return
        visti.add(k)
        dove.setdefault(chiave, []).append((ri, f, etich))

    def prefisso(self, p: str, chiavi: list[str] | None = None):
        chiavi = self.chiavi if chiavi is None else chiavi
        i = bisect.bisect_left(chiavi, p)
        while i < len(chiavi) and chiavi[i].startswith(p):
            yield chiavi[i]
            i += 1

    def refusi(self, q: str):
        tetto = 1 if len(q) <= REFUSO_UNO else 2
        for n in range(len(q) - tetto, len(q) + tetto + 1):
            for w in self.secchi.get((q[:1], n), []):
                if w != q and lev(q, w, tetto) <= tetto:
                    yield w


    def _una(self, pq: str, prefisso_ok: bool = True) -> list[dict]:
        ""
        colpi: dict[int, dict] = {}

        def segna(posti, modo, molt, forma, ammessi):
            for ri, f, etich in posti:
                if ammessi is not None and f not in ammessi:
                    continue
                punti = PESI_CAMPO[f] * molt
                c = colpi.setdefault(ri, {"best": None, "campi": set()})
                c["campi"].add(f)
                if c["best"] is None or punti > c["best"][0]:
                    c["best"] = (punti, f, modo, forma, etich)

        forme: list[tuple[str, str, float, frozenset | None]] = [(pq, "parola", 1.0, None)]
        for tok in pq.split():
            for v in varianti_cifre(tok):
                forme.append((v, "cifre", PESI_MODO["cifre"], None))
        for s in self.sinonimi.get(pq, []):
            forme.append((s, "sinonimo", PESI_MODO["sinonimo"], CAMPI_CORTI))
        for forma, modo, molt, solo in forme:
            comp = forma.replace(" ", "")

            ammessi = solo
            if len(comp) <= DOMANDA_BREVE:
                ammessi = CAMPI_BREVI if solo is None else solo & CAMPI_BREVI
            if " " in forma:
                segna(self.pinv.get(comp, []), modo, molt, forma, ammessi)
                continue
            segna(self.inv.get(forma, []), modo, molt, forma, ammessi)
            segna(
                self.pinv.get(forma, []),
                "spazi" if modo == "parola" else modo,
                molt * 0.9,
                forma,
                ammessi,
            )
            segna(
                self.cinv.get(forma, []),
                "cifre" if modo == "parola" else modo,
                molt * 0.9,
                forma,
                ammessi,
            )


            if prefisso_ok and modo != "sinonimo":
                peso = molt * PESI_MODO["inizio"] * min(1.0, len(forma) / INIZIO_PIENO)
                for k in self.prefisso(forma):
                    if k != forma:
                        segna(
                            self.inv[k],
                            "inizio" if modo == "parola" else modo,
                            peso,
                            forma,
                            ammessi,
                        )




            if prefisso_ok and modo == "parola" and len(forma) >= INIZIO_PIENO:
                peso = molt * 0.9 * PESI_MODO["inizio"]
                for dove, chiavi, nome_modo, solo_qui in (
                    (self.pinv, self.pchiavi, "spazi", CAMPI_CORTI),
                    (self.cinv, self.cchiavi, "cifre", None),
                ):
                    for k in self.prefisso(forma, chiavi):
                        if k != forma:
                            segna(dove[k], nome_modo, peso, k, solo_qui)
            if modo == "parola" and len(forma) >= RADICE_MIN and forma[-1] in "aeiou":
                for k in self.prefisso(forma[:-1]):
                    if k != forma and not k.startswith(forma):
                        segna(
                            self.inv[k], "radice", molt * PESI_MODO["radice"], forma[:-1], ammessi
                        )
        if not colpi and " " not in pq and len(pq) >= REFUSO_MIN:

            for w in self.refusi(pq):
                segna(self.inv[w], "refuso", PESI_MODO["refuso"], w, None)
        out = []
        for ri, c in colpi.items():
            punti, f, modo, forma, etich = c["best"]
            punti += PREMIO_ALTRO_CAMPO * min(ALTRI_CAMPI_MAX, len(c["campi"]) - 1)
            out.append(self._risultato(ri, punti, f, modo, forma, etich, c["campi"]))
        return out

    def _risultato(self, ri, punti, f, modo, forma, etich, campi) -> dict:
        p = self.progetti[ri]
        r = {
            "id": p["id"],
            "nome": p.get("nome") or "",
            "punti": round(punti, 1),
            "perche": {
                "campo": f,
                "modo": modo,
                "forma": forma,
                "dove": str(etich)[:90],
                "campi": sorted(campi),
                "chiave": CHIAVE_CAMPO.get(f),
                "chiave_modo": CHIAVE_MODO.get(modo),
            },
        }
        if p.get("codice"):
            r["codice"] = p["codice"]
        return r

    def cerca(self, testo: str, limite: int | None = None) -> list[dict]:
        ""
        pq = piega(testo)
        if not pq:
            return []
        toks = pq.split()
        if len(toks) == 1:
            out = {r["id"]: r for r in self._una(pq)}
        else:
            out = {}
            if pq in self.sinonimi:
                out.update({r["id"]: r for r in self._una(pq)})

            per = [
                {r["id"]: r for r in self._una(t, prefisso_ok=(i == len(toks) - 1))}
                for i, t in enumerate(toks)
            ]

            for r in self._una("".join(toks)):
                r["punti"] = round(r["punti"] + PREMIO_VICINE, 1)
                r["perche"]["modo"] = "parole vicine"
                r["perche"]["chiave_modo"] = CHIAVE_MODO["parole vicine"]
                if r["id"] not in out or r["punti"] > out[r["id"]]["punti"]:
                    out[r["id"]] = r
            comuni = set(per[0]).intersection(*per[1:])
            for pid in comuni:
                media = sum(d[pid]["punti"] for d in per) / len(per)
                if pid not in out or media > out[pid]["punti"]:
                    r = dict(per[0][pid])
                    r["punti"] = round(media, 1)
                    r["perche"] = dict(r["perche"], modo="tutte le parole", chiave_modo=None)
                    out[pid] = r



            vuote = [i for i, d in enumerate(per) if not d]
            if not out and len(vuote) == 1:
                altre = [d for d in per if d]
                for pid in set(altre[0]).intersection(*altre[1:]):
                    r = dict(altre[0][pid])
                    r["punti"] = round(sum(d[pid]["punti"] for d in altre) / len(per), 1)
                    r["perche"] = dict(
                        r["perche"], modo="alcune parole", chiave_modo=CHIAVE_MODO["alcune parole"]
                    )
                    out[pid] = r
        attaccata = "".join(toks)
        for r in out.values():
            if attaccata in self.uguali.get(r["id"], ()):
                r["punti"] = round(r["punti"] + PREMIO_UGUALE, 1)
        res = sorted(out.values(), key=lambda r: (-r["punti"], piega(r["nome"]), r["id"]))
        return res[:limite] if limite else res


def cerca(progetti, testo: str, limite: int | None = None) -> list[dict]:
    ""
    ind = progetti if isinstance(progetti, Indice) else Indice(progetti)
    return ind.cerca(testo, limite)


def main(argv: list[str]) -> int:


    from sb_lingua import F  # noqa: PLC0415

    if len(argv) < 2:
        print(
            F(
                'uso: sb_progetti_ricerca.py <voci.json> "<domanda>" [...]',
                'usage: sb_progetti_ricerca.py <entries.json> "<query>" [...]',
            )
        )
        return 2
    with open(argv[0], encoding="utf-8") as f:
        ind = Indice(json.load(f))
    for q in argv[1:]:
        res = ind.cerca(q)
        print(f"«{q}» {len(res)}")
        for r in res[:5]:
            pr = r["perche"]
            print(
                f"   {r['punti']:6.1f} {r['nome']} | {pr['campo']} {pr['modo']} {pr['forma']} | {pr['dove']}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
