""








from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest
from rapidfuzz import fuzz

_TOOLS = Path(__file__).resolve().parent.parent / "tools"
for _p in (_TOOLS, _TOOLS / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import entity_dedup_index as edi  # noqa: E402




def _vecchio_find(idx: edi.EntityDedupIndex, name: str, email: str | None = None):
    idx._ensure_loaded()
    if edi.is_composite(name):
        return None
    normalized = edi.normalize_name(name)
    if not normalized:
        return None
    if normalized in idx._name_to_id:
        return (idx._name_to_id[normalized], 1.0, "exact_name")
    if email:
        email_lower = email.strip().lower()
        if email_lower in idx._email_to_id:
            return (idx._email_to_id[email_lower], 0.95, "email_exact")
    if len(idx._all_names) > 0:
        threshold = idx._get_dynamic_threshold(normalized)
        best_match = None
        best_score = 0
        for eid, existing_name in idx._all_names.items():
            if not existing_name:
                continue
            score = fuzz.token_sort_ratio(normalized, existing_name)
            if score >= threshold and score > best_score:
                if score - fuzz.ratio(
                    normalized, existing_name
                ) >= edi._DIVARIO_ANAGRAMMA and sorted(normalized.split()) != sorted(
                    existing_name.split()
                ):
                    continue
                best_score = score
                best_match = eid
        if best_match:
            return (best_match, round(best_score / 100.0, 3), "fuzzy_name")
    if " " not in normalized and len(normalized) >= 3:
        first = []
        for eid, existing_name in idx._all_names.items():
            if not existing_name:
                continue
            parts = existing_name.split()
            if parts and parts[0] == normalized:
                first.append(eid)
        if len(first) == 1:
            return (first[0], 0.75, "first_name_univocal")
    return None





def _indice(nomi: list[tuple[str, str]], email: dict[str, str] | None = None):
    ""
    idx = edi.EntityDedupIndex(entities_dir=Path("/non-esiste"))
    idx._loaded = True
    for eid, nome in nomi:
        n = edi.normalize_name(nome)
        idx._all_names[eid] = n
        if n and n not in idx._name_to_id:
            idx._name_to_id[n] = eid
    for indirizzo, eid in (email or {}).items():
        idx._email_to_id[indirizzo] = eid
    return idx


def _stessi(idx, domande, email=None):
    for q in domande:
        atteso = _vecchio_find(idx, q, email=email)
        avuto = idx.find_existing_entity(q, email=email)
        assert avuto == atteso, f"{q!r}: ciclo {atteso} contro nuovo {avuto}"


def test_anagramma_respinto_come_prima():


    idx = _indice([("p1", "Zarbonelli Quirtano"), ("p2", "Persona Uno")])
    assert idx.find_existing_entity("Quirtano Zarbonelli") == ("p1", 1.0, "fuzzy_name")
    assert idx.find_existing_entity("Quirtanoz Zarboneli") is None
    assert fuzz.token_sort_ratio("quirtanoz zarboneli", "zarbonelli quirtano") >= 88
    _stessi(idx, ["Quirtano Zarbonelli", "Quirtanoz Zarboneli", "Uno Persona", "Persona Unu"])


def test_pari_merito_vince_il_primo_in_ordine():

    idx = _indice([("a", "Giafomo Dialfhessi"), ("b", "Giafomo Dialfhesso")])
    domanda = "Giafomo Dialfhessu"
    assert fuzz.token_sort_ratio(edi.normalize_name(domanda), "giafomo dialfhessi") == (
        fuzz.token_sort_ratio(edi.normalize_name(domanda), "giafomo dialfhesso")
    )
    assert idx.find_existing_entity(domanda) == _vecchio_find(idx, domanda)
    assert idx.find_existing_entity(domanda)[0] == "a"
    rovescio = _indice([("b", "Giafomo Dialfhesso"), ("a", "Giafomo Dialfhessi")])
    assert rovescio.find_existing_entity(domanda)[0] == "b"


def test_le_tre_soglie():

    idx = _indice(
        [
            ("corto", "Aba No"),
            ("medio", "Marfo Dennili"),
            ("lungo", "Darsonomeo Fatsencralfhi"),
        ]
    )
    _stessi(
        idx,
        [
            "Aba Nu",
            "Aba Noo",
            "Marfo Dennil",
            "Marfo Denili",
            "Marko Denilo",
            "Darsonomeo Fatsencralfo",
            "Darsonomeo Fatsencrlafhi",
            "Dorsonomeo Fatsencrelki",
        ],
    )


def test_layer5_nome_singolo_univoco_e_ambiguo():
    idx = _indice([("x1", "Ossavio Rotti"), ("y1", "Terela Verbi"), ("y2", "Terela Leri")])
    assert idx.find_existing_entity("Ossavio") == (_vecchio_find(idx, "Ossavio"))
    assert idx.find_existing_entity("Ossavio") == ("x1", 0.75, "first_name_univocal")
    assert idx.find_existing_entity("Terela") is None
    assert _vecchio_find(idx, "Terela") is None

    _stessi(idx, ["Os", "Ossavio", "ossavio", "Dott. Ossavio"])


def test_email_prima_della_memoria():
    idx = _indice(
        [("n1", "Norelzo Caddri"), ("n2", "Altra Persona")],
        email={"norelzo@esempio.invalid": "n2"},
    )

    assert idx.find_existing_entity("Norelzo Cadri")[0] == "n1"

    assert idx.find_existing_entity("Norelzo Cadri", email="Norelzo@esempio.invalid ") == (
        "n2",
        0.95,
        "email_exact",
    )

    assert idx.find_existing_entity("Norelzo Cadri", email="altro@esempio.invalid")[0] == "n1"
    _stessi(idx, ["Norelzo Cadri"], email="norelzo@esempio.invalid")
    _stessi(idx, ["Norelzo Cadri"], email="altro@esempio.invalid")


def test_stesso_nome_un_solo_giro(monkeypatch):
    idx = _indice([("n1", "Norelzo Caddri"), ("n2", "Masinbe Folsi")])
    giri = []
    vero = edi.EntityDedupIndex._fuzzy_e_primo_nome

    def conta(self, normalized, name):
        giri.append(normalized)
        return vero(self, normalized, name)

    monkeypatch.setattr(edi.EntityDedupIndex, "_fuzzy_e_primo_nome", conta)
    for _ in range(5):
        assert idx.find_existing_entity("Norelzo Cadri")[0] == "n1"
        assert idx.find_existing_entity("Nessuno Qui") is None

    idx.find_existing_entity("Dott. NORELZO CADRI")
    assert giri == ["norelzo cadri", "nessuno qui"]

    idx.find_existing_entity("Masinbe Folsi")
    assert giri == ["norelzo cadri", "nessuno qui"]


def test_la_memoria_segue_l_indice_che_cambia():
    idx = _indice([("n1", "Norelzo Caddri")])
    assert idx.find_existing_entity("Gilevra Patsore") is None

    idx._all_names["n2"] = "gilevra patsori"
    assert idx.find_existing_entity("Gilevra Patsore") == _vecchio_find(idx, "Gilevra Patsore")
    assert idx.find_existing_entity("Gilevra Patsore")[0] == "n2"

    idx._all_names["n2"] = "tutt altro"
    assert idx.find_existing_entity("Gilevra Patsore") is None

    idx._all_names["n3"] = "gilevra patsora"
    assert idx.find_existing_entity("Gilevra Patsore")[0] == "n3"
    del idx._all_names["n3"]
    assert idx.find_existing_entity("Gilevra Patsore") is None

    idx._all_names = {"n9": "gilevra patsore"}
    idx._name_to_id = {}
    assert idx.find_existing_entity("Gilevra Patsore")[0] == "n9"

    assert idx.find_existing_entity("Gilevra") == ("n9", 0.75, "first_name_univocal")
    idx._all_names["n10"] = "gilevra datti"
    assert idx.find_existing_entity("Gilevra") is None


def test_invalida_memoria_a_mano():
    idx = _indice([("n1", "Norelzo Caddri")])
    assert idx.find_existing_entity("Norelzo Cadri")[0] == "n1"

    idx._fuzzy_ids[0] = "falso"
    idx.invalida_memoria()
    assert idx.find_existing_entity("Norelzo Cadri")[0] == "n1"


def test_caricamento_dal_disco_e_dict_con_versione(tmp_path):
    import json

    for i, nome in enumerate(["Norelzo Caddri", "Masinbe Folsi", "Ossavio Rotti"]):
        (tmp_path / f"p{i}.json").write_text(
            json.dumps({"entity_id": f"p{i}", "canonical_name": nome, "facts": []}),
            encoding="utf-8",
        )
    idx = edi.EntityDedupIndex(entities_dir=tmp_path)
    _stessi(idx, ["Norelzo Cadri", "Masinbe Kolsi", "Ossavio", "Nessuno"])
    assert isinstance(idx._all_names, edi._NomiConVersione)
    v = idx._all_names.versione
    idx._all_names.update({"p9": "x y"})
    idx._all_names.setdefault("p10", "z w")
    idx._all_names.pop("p9")
    assert idx._all_names.versione == v + 3


_SILLABE = [
    "ma", "ri", "lo", "ren", "zo", "gia", "co", "mo", "bel", "li", "ni", "ros", "si", "fab",
    "bri", "con", "ti", "pa", "sto", "re", "ana", "el", "la", "an", "dre", "a", "ka", "ro",
    "sa", "ve", "ne", "to", "ber", "na", "do", "chi", "ar", "lu", "ca", "fe",
]


def _parola(r: random.Random) -> str:
    return "".join(r.choice(_SILLABE) for _ in range(r.randint(1, 4))).capitalize()


def _storpia(r: random.Random, nome: str) -> str:
    ""
    parti = nome.split()
    scelta = r.randint(0, 6)
    if scelta == 0 and len(nome) > 3:
        i = r.randrange(len(nome))
        return nome[:i] + r.choice("aeioulnrst") + nome[i + 1 :]
    if scelta == 1:
        return " ".join(reversed(parti))
    if scelta == 2 and len(nome) > 4:
        i = r.randrange(len(nome) - 1)
        return nome[:i] + nome[i + 1] + nome[i] + nome[i + 2 :]
    if scelta == 3:
        return parti[0]
    if scelta == 4:
        return nome + " " + _parola(r)
    if scelta == 5 and len(nome) > 4:
        i = r.randrange(len(nome))
        return nome[:i] + nome[i + 1 :]
    return _parola(r) + " " + _parola(r)


@pytest.mark.parametrize("seme", [1, 2, 3])
def test_equivalenza_su_qualche_migliaio_di_nomi(seme):
    r = random.Random(seme)
    nomi = []
    for i in range(3000):
        n = " ".join(_parola(r) for _ in range(r.choice([1, 2, 2, 2, 3])))
        nomi.append((f"e{i}", n))

    nomi += [(f"d{i}", nomi[i][1]) for i in range(0, 60, 3)]
    nomi += [("vuoto1", ""), ("vuoto2", "Dr.")]
    idx = _indice(nomi)
    domande = [_storpia(r, r.choice(nomi[:3000])[1]) for _ in range(1500)]
    domande += [d for d in domande[:200]]
    trovati = 0
    for q in domande:
        atteso = _vecchio_find(idx, q)
        avuto = idx.find_existing_entity(q)
        assert avuto == atteso, f"{q!r}: ciclo {atteso} contro nuovo {avuto}"
        trovati += avuto is not None and avuto[2] != "exact_name"

    assert trovati > 100
