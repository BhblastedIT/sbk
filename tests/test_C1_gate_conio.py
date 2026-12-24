""





























import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools" / "cross-source"))

import conio  # noqa: E402



NATE = 20_000
COMPOSITE = 12_000
STOCK_PRIMA = 10_000
STOCK_PRIMA_SU = 40_000

QUOTA = 60.0
QUOTA_STOCK = 25.0



COMPOSITO_A = ("person_0000c001", "Persona Uno, operatori di prova")
COMPOSITO_B = ("person_0000c002", "Persona Due / Azienda Alfa Team")
PULITO = ("person_0000c003", "Persona Uno")


@pytest.fixture(scope="module")
def ke():
    ""
    spec = importlib.util.spec_from_file_location(
        "xs_l2_ke", REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_ke"] = mod
    spec.loader.exec_module(mod)
    return mod





def test_il_run_del_caso_e_rosso():
    v = conio.verdetto(NATE, COMPOSITE, STOCK_PRIMA + COMPOSITE, STOCK_PRIMA_SU + NATE)
    assert v["rosso"], v["perche"]
    assert round(v["quota"] * 100, 2) == QUOTA
    assert round(v["quota_stock"] * 100, 2) == QUOTA_STOCK



    assert (v["quota"] - v["soglia"]) * 100 > 29


def test_il_pavimento_domina_sui_numeri_grandi_e_la_banda_sui_piccoli():
    ""
    p = STOCK_PRIMA / STOCK_PRIMA_SU

    assert round((conio.soglia(p, NATE) - p) * 100, 2) == 5.0

    assert (conio.soglia(p, 8) - p) * 100 > 40


def test_controllo_positivo_un_run_in_linea_con_lo_stock_e_verde():
    ""
    nate, comp = NATE, 4_700
    v = conio.verdetto(nate, comp, STOCK_PRIMA + comp, STOCK_PRIMA_SU + nate)
    assert not v["rosso"], v["perche"]


def test_un_run_piccolo_non_diventa_rosso_per_rumore():
    ""
    v = conio.verdetto(8, 3, STOCK_PRIMA + 3, STOCK_PRIMA_SU + 8)
    assert not v["rosso"], v["perche"]


def test_un_run_che_non_conia_niente_non_e_giudicabile_e_non_e_rosso():
    v = conio.verdetto(0, 0, STOCK_PRIMA, STOCK_PRIMA_SU)
    assert not v["rosso"]
    assert v["quota"] is None


def test_senza_base_vale_linvariante_intero():
    ""




    assert conio.verdetto(10, 1, 1, 10)["rosso"]
    assert not conio.verdetto(10, 0, 0, 10)["rosso"]





def test_i_nomi_veri_sono_riconosciuti_dal_riconoscitore_del_repo(ke):
    assert ke._e_composito(COMPOSITO_A[1])
    assert ke._e_composito(COMPOSITO_B[1])
    assert not ke._e_composito(PULITO[1])





def _store(tmp_path, ke, preesistenti=0):
    ""
    ent, fat = tmp_path / "entities", tmp_path / "facts"
    for d in ("person", "organization"):
        (ent / d).mkdir(parents=True, exist_ok=True)
        (fat / d).mkdir(parents=True, exist_ok=True)
    ke.KNOWLEDGE_ENTITIES_DIR = ent
    ke.KNOWLEDGE_FACTS_DIR = fat
    import json

    for i in range(preesistenti):
        eid = f"person_pre{i:05d}"
        (ent / "person" / f"{eid}.json").write_text(
            json.dumps(
                {
                    "entity_id": eid,
                    "entity_type": "person",
                    "canonical_name": f"Nome{i} Cognome{i}",
                    "facts": [],
                    "created_at": "2000-01-01T00:00:00+00:00",
                    "updated_at": "2000-01-01T00:00:00+00:00",
                    "version": 1,
                }
            )
        )
    return ent


def _conia(ke, coppie):
    ""
    facts = [
        ke._make_fact(
            eid,
            "person",
            "identity.name",
            nome,
            "relationship_facts",
            "relationship-facts.parquet",
            record_id="r1",
            confidence=0.9,
        )
        for eid, nome in coppie
    ]
    return ke.write_profiles(facts, dry_run=False)


def test_write_profiles_conta_le_nate_e_le_composite(tmp_path, ke):
    _store(tmp_path, ke)
    st = _conia(ke, [COMPOSITO_A, COMPOSITO_B, PULITO])
    assert st["new_entities"] == 3
    assert st["nate_person"] == 3
    assert st["nate_composite"] == 2


def test_le_due_cifre_ci_sono_anche_quando_valgono_zero(tmp_path, ke):
    ""
    _store(tmp_path, ke)
    st = _conia(ke, [PULITO])
    assert st["nate_composite"] == 0
    assert "nate_composite" in st and "nate_person" in st


def test_la_fotografia_dello_store_usa_lo_stesso_riconoscitore(tmp_path, ke):
    ent = _store(tmp_path, ke, preesistenti=5)
    _conia(ke, [COMPOSITO_A, COMPOSITO_B, PULITO])
    comp, tot = conio.fotografia(ent / "person", ke._e_composito)
    assert (comp, tot) == (2, 8)





def test_lestrazione_esce_con_1_quando_il_conio_e_rosso(ke, monkeypatch):
    ""




    monkeypatch.setattr(
        ke,
        "run_extraction",
        lambda **kw: {
            "entities": 1,
            "new_entities": 1,
            "updated_entities": 0,
            "facts": 1,
            "conio": {"rosso": True, "perche": "prova"},
        },
    )
    args = type(
        "A",
        (),
        {
            "source": "all",
            "dry_run": False,
            "entity_id": None,
            "domain": "all",
            "incremental": False,
        },
    )()
    with pytest.raises(SystemExit) as e:
        ke._main_inner(args)
    assert e.value.code == 1


def test_controllo_positivo_un_conio_pulito_non_fa_uscire_con_1(ke, monkeypatch):
    monkeypatch.setattr(
        ke,
        "run_extraction",
        lambda **kw: {
            "entities": 1,
            "new_entities": 1,
            "updated_entities": 0,
            "facts": 1,
            "conio": {"rosso": False, "perche": "ok"},
        },
    )
    args = type(
        "A",
        (),
        {
            "source": "all",
            "dry_run": False,
            "entity_id": None,
            "domain": "all",
            "incremental": False,
        },
    )()
    ke._main_inner(args)





def test_esca_un_conio_composito_piantato_in_un_run_pulito_diventa_rosso(tmp_path, ke):
    ""





    ent = _store(tmp_path, ke, preesistenti=100)
    puliti = [(f"person_ok{i:05d}", f"Nome{100 + i} Cognome{100 + i}") for i in range(10)]

    st = _conia(ke, puliti)
    comp, tot = conio.fotografia(ent / "person", ke._e_composito)
    assert not conio.verdetto(st["nate_person"], st["nate_composite"], comp, tot)["rosso"]

    ent2 = _store(tmp_path / "b", ke, preesistenti=100)
    st = _conia(ke, [COMPOSITO_A] + puliti[1:])
    comp, tot = conio.fotografia(ent2 / "person", ke._e_composito)
    v = conio.verdetto(st["nate_person"], st["nate_composite"], comp, tot)
    assert v["rosso"], v["perche"]


def test_esca_la_soglia_e_portante(monkeypatch):
    ""




    monkeypatch.setattr(conio, "PUNTI_MINIMI", 1.0)
    v = conio.verdetto(NATE, COMPOSITE, STOCK_PRIMA + COMPOSITE, STOCK_PRIMA_SU + NATE)
    assert not v["rosso"]
