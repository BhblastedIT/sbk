""









from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

CODICE = Path(__file__).resolve().parents[1] / "tools" / "secondbrain" / "sb_progetti_ricerca.py"
CASI = Path(__file__).resolve().parent / "dati" / "ricerca_progetti_casi.json"


def _carica():
    spec = importlib.util.spec_from_file_location("sb_progetti_ricerca_prova", CODICE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = _carica()


PROGETTI = [
    {
        "id": "t1",
        "nome": "Term sheet Zefiro",
        "voci": [
            {"f": "nome_passato", "t": "Term sheet Zefiro (socio nella ferramenta)"},
            {
                "f": "pagina",
                "t": "Indice . Il piano operativo con Due Cì Ferramenta",
                "e": "Indice",
            },
            {"f": "entita", "t": "2C Ferramenta", "e": "2C Ferramenta"},
            {"f": "cartella", "t": "term sheet zefiro", "e": "term-sheet-zefiro"},
        ],
    },
    {"id": "r1", "nome": "Report acquisizione di marzo", "voci": []},
    {
        "id": "s1",
        "nome": "Sito della pasticceria",
        "voci": [
            {
                "f": "campo",
                "t": "entrare come socio con una quota del forno, piano di lavoro",
                "e": "scopo",
            }
        ],
    },
    {
        "id": "g1",
        "nome": "Visita in negozio",
        "voci": [{"f": "pagina", "t": "Giro . La mail di Due Cì arrivata ieri", "e": "Giro"}],
    },
    {
        "id": "n1",
        "nome": "Rinnovo impianto",
        "voci": [{"f": "pagina", "t": "Fase 2 con 4 cose per il piano", "e": "Fase"}],
    },
    {"id": "c1", "nome": "Motore dei preventivi", "codice": "ABC-7.2", "voci": []},

    {
        "id": "x1",
        "nome": "Segreto ferramenta",
        "riservato": True,
        "voci": [
            {
                "f": "pagina",
                "t": "Indice . Il piano operativo con Due Cì Ferramenta",
                "e": "Indice",
            },
            {"f": "entita", "t": "2C Ferramenta"},
        ],
    },
    {
        "id": "x2",
        "nome": "Figlio nascosto",
        "padre": "x1",
        "voci": [{"f": "pagina", "t": "Il piano con Due Cì Ferramenta", "e": "Nascosta"}],
    },
]


@pytest.fixture(scope="module")
def ind():
    return R.Indice(json.loads(json.dumps(PROGETTI)))


def ids(res):
    return [r["id"] for r in res]



def test_piegatura_e_cifre_lette_a_parole():
    assert R.piega("Due Cì") == "due ci"
    assert R.piega("  DUE-CÌ / Ø ß ") == "due ci o ss"
    assert R.varianti_cifre("2c") == {"dueci"}
    assert R.varianti_cifre("b2b") == {"biduebi"}
    assert R.varianti_cifre("2conti") == set()
    assert R.varianti_cifre("12") == set()


@pytest.mark.parametrize("q", ["2c", "2C", "due ci", "dueci", "Due Cì", "2 c"])
def test_la_stessa_sigla_scritta_in_quattro_modi(ind, q):
    res = ind.cerca(q)
    assert res and res[0]["id"] == "t1", (q, res[:3])


def test_la_sigla_non_passa_i_confini_di_parola(ind):

    assert "n1" not in ids(ind.cerca("2c"))
    assert "n1" not in ids(ind.cerca("4c"))



def test_il_nome_di_prima_resta_cercabile(ind):
    res = ind.cerca("ferramenta")
    assert res[0]["id"] == "t1"
    pr = res[0]["perche"]
    assert pr["campo"] == "nome_passato" and pr["chiave"] == "perche_nome_passato"
    assert "ferramenta" in pr["dove"].lower()
    assert set(pr["campi"]) >= {"nome_passato", "pagina", "entita"}



def test_la_pagina_legata_porta_la_sigla(ind):
    for q in ("2c", "dueci"):
        res = ind.cerca(q)
        assert res[0]["id"] == "t1"
        assert {"pagina", "entita"} <= set(res[0]["perche"]["campi"])

    res = ind.cerca("dueci")
    g = next(r for r in res if r["id"] == "g1")
    assert g["perche"]["campo"] == "pagina" and g["perche"]["dove"] == "Giro"
    assert ids(res).index("t1") < ids(res).index("g1")



def test_la_parola_vicina_vale_solo_nei_campi_corti(ind):
    res = ind.cerca("acquisizione")
    t = next(r for r in res if r["id"] == "t1")
    assert t["perche"]["modo"] == "sinonimo" and t["perche"]["campo"] in R.CAMPI_CORTI
    assert t["perche"]["chiave_modo"] == "perche_sinonimo"

    assert "s1" not in ids(res)

    ind2 = R.Indice([{"id": "u1", "nome": "Uscita dalla società di trasporti"}])
    assert ind2.cerca("acquisizione") == []



def test_i_riservati_e_i_figli_non_escono_mai(ind):
    domande = [
        "segreto",
        "nascosto",
        "figlio",
        "ferramenta",
        "dueci",
        "2c",
        "due ci",
        "indice",
        "piano",
        "nascosta",
    ]
    for q in domande:
        for r in ind.cerca(q):
            assert r["id"] not in {"x1", "x2"}, q
            assert (
                "segreto" not in json.dumps(r).lower() and "nascost" not in json.dumps(r).lower()
            ), q
    assert {p["id"] for p in ind.progetti} == {"t1", "r1", "s1", "g1", "n1", "c1"}


def test_un_riservato_tolto_prima_toglie_anche_il_figlio_se_resta_il_padre():

    dati = [
        {"id": "a", "nome": "Alfa", "riservato": True},
        {"id": "b", "nome": "Beta", "padre": "a"},
        {"id": "c", "nome": "Gamma", "padre": "b"},
        {"id": "d", "nome": "Delta", "padre": "e"},
        {"id": "e", "nome": "Epsilon", "padre": "d"},
    ]
    ind = R.Indice(dati)
    assert {p["id"] for p in ind.progetti} == {"d", "e"}



def test_il_nome_esatto_sta_davanti_alla_parola_vicina(ind):
    res = ind.cerca("acquisizione")
    assert ids(res)[:2] == ["r1", "t1"]
    assert res[0]["perche"]["modo"] == "parola" and res[0]["perche"]["campo"] == "nome"
    assert res[0]["punti"] > res[1]["punti"]



def test_ogni_battuta_trova_qualcosa_e_dalla_quarta_lettera_l_atteso(ind):
    for parola, atteso, tutte in (
        ("zefiro", "t1", True),
        ("ferramenta", "t1", False),
        ("preventivi", "c1", True),
    ):
        for i in range(1, len(parola) + 1):
            res = ind.cerca(parola[:i])
            if tutte or i >= 4:
                assert res, parola[:i]
            if i >= 4:
                assert atteso in ids(res), parola[:i]



def test_domande_di_una_o_due_lettere_solo_su_codice_nome_alias(ind):

    res = ind.cerca("pi")
    assert "s1" not in ids(res) and "n1" not in ids(res)
    for r in res:
        assert r["perche"]["campo"] in R.CAMPI_BREVI


@pytest.mark.parametrize("q", ["ABC-7.2", "abc 7.2", "abc72", "abc-7"])
def test_il_codice_si_trova_in_ogni_forma(ind, q):
    res = ind.cerca(q)
    assert res[0]["id"] == "c1", (q, res[:2])
    assert res[0]["perche"]["campo"] == "codice" and res[0]["codice"] == "ABC-7.2"


def test_refusi_solo_quando_la_parola_esatta_non_trova_niente(ind):
    for q in ("zefrio", "ferarmenta", "ferramneta"):
        res = ind.cerca(q)
        assert res and res[0]["id"] == "t1", q
        assert (
            res[0]["perche"]["modo"] == "refuso"
            and res[0]["perche"]["chiave_modo"] == "perche_errore"
        )

    assert all(r["perche"]["modo"] != "refuso" for r in ind.cerca("ferramenta"))


def test_piu_parole_media_e_parole_vicine(ind):
    res = ind.cerca("due ci")
    assert res[0]["id"] == "t1" and res[0]["perche"]["modo"] == "parole vicine"
    assert res[0]["perche"]["chiave_modo"] == "perche_vicine"
    res = ind.cerca("zefiro ferramenta")
    assert ids(res) == ["t1"] and res[0]["perche"]["modo"] == "tutte le parole"

    assert res[0]["punti"] <= max(r["punti"] for r in ind.cerca("zefiro"))
    assert ind.cerca("zefiro pasticceria") == []


def test_parole_vicine_dei_dati_propri():
    ind = R.Indice(
        PROGETTI,
        sinonimi_forti=[["ferramenta", "bricolage"]],
        sinonimi_vicini={"forno": ["pasticceria"]},
    )
    res = ind.cerca("bricolage")
    assert res[0]["id"] == "t1" and res[0]["perche"]["modo"] == "sinonimo"
    assert ids(ind.cerca("forno"))[:1] == ["s1"]

    assert R.Indice(PROGETTI).cerca("bricolage") == []


def test_forma_del_risultato_e_tabelle(ind):
    r = ind.cerca("zefiro", limite=1)
    assert len(r) == 1
    assert set(r[0]) >= {"id", "nome", "punti", "perche"}
    assert set(r[0]["perche"]) == {
        "campo",
        "modo",
        "forma",
        "dove",
        "campi",
        "chiave",
        "chiave_modo",
    }
    tab = json.loads(json.dumps(R.tabelle()))
    assert tab["versione"] == R.VERSIONE and "term sheet" in tab["sinonimi"]["acquisizione"]
    assert R.cerca(PROGETTI, "") == [] and R.cerca(PROGETTI, " - ") == []

    assert ids(R.Indice({"progetti": PROGETTI}).cerca("zefiro"))[:1] == ["t1"]















G2 = [
    {
        "id": "a1",
        "nome": "Accordo Quercia",
        "voci": [
            {"f": "pagina", "t": "Indice . Catalogo Nove Zeta", "e": "Indice"},
            {"f": "numero_prima", "t": "88"},
            {"f": "campo", "t": "Il contratto firmato coi soci", "e": "dove_si_arriva"},
        ],
    },
    {"id": "a2", "nome": "Negozio 7C del centro", "voci": [{"f": "numero_prima", "t": "88.4"}]},
    {"id": "a3", "nome": "Tregua coi fornitori", "codice": "ABC-7", "voci": []},
    {"id": "a4", "nome": "Valutazione della Quercia", "voci": []},
    {
        "id": "a5",
        "nome": "Riordino del magazzino",
        "voci": [{"f": "campo", "t": "Nove persone sistemano le due cose rimaste", "e": "adesso"}],
    },
]


@pytest.fixture(scope="module")
def ind_g2():
    return R.Indice(json.loads(json.dumps(G2)))


def test_battuta_a_meta_di_una_forma_attaccata(ind_g2):
    ""

    res = ind_g2.cerca("novez")

    assert ids(res) == ["a1"], res
    assert res[0]["perche"]["campo"] == "pagina" and res[0]["perche"]["modo"] == "spazi"

    assert "a2" in ids(ind_g2.cerca("settec"))

    assert ids(ind_g2.cerca("treg"))[:1] == ["a3"]

    assert "a5" not in ids(ind_g2.cerca("novepe")) and "a5" not in ids(ind_g2.cerca("duec"))

    assert all(r["perche"]["modo"] != "spazi" for r in ind_g2.cerca("nov"))


def test_piu_parole_con_una_che_non_c_e(ind_g2):
    ""


    res = ind_g2.cerca("accordo shet quercia")
    assert ids(res) == ["a1"], res
    assert res[0]["perche"]["modo"] == "alcune parole"
    assert res[0]["perche"]["chiave_modo"] == R.CHIAVE_MODO["alcune parole"]

    assert res[0]["punti"] < ind_g2.cerca("accordo quercia")[0]["punti"]

    assert set(ids(ind_g2.cerca("shet quercia"))) == {"a1", "a4"}

    assert ind_g2.cerca("tregua negozio") == []

    assert ind_g2.cerca("zxqv wkjh accordo") == []


def test_il_numero_di_prima_ha_un_campo_suo(ind_g2):
    ""

    res = ind_g2.cerca("88")
    assert ids(res)[:2] == ["a1", "a2"], res
    assert res[0]["perche"]["campo"] == "numero_prima"
    assert res[0]["perche"]["chiave"] == "perche_numero_prima"
    assert ids(ind_g2.cerca("88.4"))[:1] == ["a2"]

    assert ind_g2.cerca("ABC-7")[0]["perche"]["campo"] == "codice"


def test_i_gemelli_hanno_le_stesse_tabelle():
    ""

    swift = (
        CODICE.parent / "app" / "Sources" / "SecondBrain" / "RicercaProgettiNucleo.swift"
    ).read_text(encoding="utf-8")

    def diz(nome):
        m = re.search(rf"static let {nome}: \[String: Double\] = \[(.*?)\]", swift, re.S)
        assert m, nome
        return {k: float(v) for k, v in re.findall(r'"([^"]+)":\s*([\d.]+)', m.group(1))}

    def insieme(nome):
        m = re.search(rf"static let {nome}: Set<String> = \[(.*?)\]", swift, re.S)
        assert m, nome
        return set(re.findall(r'"([^"]+)"', m.group(1)))

    assert diz("pesiCampo") == {k: float(v) for k, v in R.PESI_CAMPO.items()}
    assert diz("pesiModo") == {k: float(v) for k, v in R.PESI_MODO.items()}
    assert insieme("campiCorti") == set(R.CAMPI_CORTI)
    assert insieme("campiBrevi") == set(R.CAMPI_BREVI)
    assert insieme("campiAttaccati") == set(R.CAMPI_ATTACCATI)
    assert insieme("campiUguali") == set(R.CAMPI_UGUALI)

    frase = (CODICE.parent / "app" / "Sources" / "SecondBrain" / "RicercaProgetti.swift").read_text(
        encoding="utf-8"
    )
    for campo in R.PESI_CAMPO:
        if campo != "campo":
            assert f'case "{campo}"' in frase, campo
    assert '"alcune parole"' in frase and '"alcune parole"' in swift


def test_solo_libreria_standard():
    testo = CODICE.read_text(encoding="utf-8")
    importati = set(re.findall(r"^(?:from|import)\s+([a-zA-Z_][\w]*)", testo, flags=re.M))
    assert importati <= {"__future__", "bisect", "json", "re", "sys", "unicodedata"}, importati



def _casi():
    if not CASI.exists():
        return []
    try:
        d = json.loads(CASI.read_text(encoding="utf-8"))
    except ValueError:
        return []
    return [c for c in d.get("casi", []) if isinstance(c, dict) and c.get("q") is not None]


@pytest.fixture(scope="module")
def ind_casi():
    d = json.loads(CASI.read_text(encoding="utf-8"))
    return R.Indice(d["indice"]), {
        p["id"] for p in d.get("fuori_indice") or [] if isinstance(p, dict)
    }


@pytest.mark.skipif(
    not _casi(), reason="il file dei casi comuni non c'e' ancora o non ha la forma attesa"
)
@pytest.mark.parametrize("caso", _casi() or [None], ids=lambda c: (c or {}).get("q", "nessuno"))
def test_casi_comuni(ind_casi, caso):
    ind, fuori = ind_casi
    res = ind.cerca(caso["q"])
    trovati = ids(res)
    assert not set(trovati) & fuori, caso
    if caso.get("vuoto"):
        assert trovati == [], (caso, trovati[:5])
    atteso = caso.get("atteso")
    if atteso:
        entro = int(caso.get("entro", 1))
        assert atteso in trovati[:entro], (
            caso,
            [(r["id"], r["punti"], r["perche"]["campo"]) for r in res[:5]],
        )
        if caso.get("campo"):
            r = next(r for r in res if r["id"] == atteso)
            assert r["perche"]["campo"] == caso["campo"], (caso, r["perche"])
    for vietato in caso.get("mai", []):
        assert vietato not in trovati, (caso, trovati[:5])
