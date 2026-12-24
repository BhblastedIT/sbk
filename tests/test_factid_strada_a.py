""




















































from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import sys as _sys  # noqa: E402
from pathlib import Path
from pathlib import Path as _Path  # noqa: E402

import pytest

_sys.path.insert(0, str(_Path(__file__).resolve().parents[0]))
import casi_veri  # noqa: E402


_V = casi_veri.traduttore("test_factid_strada_a")
_SENZA_CASI = pytest.mark.skipif(
    not casi_veri.presenti("test_factid_strada_a"),
    reason=f"casi veri assenti: manca {casi_veri.percorso('test_factid_strada_a')}",
)

_XS = Path(__file__).resolve().parent.parent / "tools" / "cross-source"
if str(_XS.parent) not in sys.path:
    sys.path.insert(0, str(_XS.parent))


def _load(nome: str, file: str):
    spec = importlib.util.spec_from_file_location(nome, _XS / file)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


ks = _load("knowledge_schema", "knowledge_schema.py")
xke = _load("xs_l2_knowledge_extract", "xs-l2-knowledge-extract.py")
l4 = _load("l4_03_exact_dedup", "l4-03-exact-dedup.py")



from sbk_config import DATA_ROOT  # noqa: E402

STORE = DATA_ROOT / "knowledge/entities/person"



CASO_REALE = (_V("person_0000b001"), "employment.status", "terminated", _V("f:caso_vero_1"))


ALTRI_ID_VERI = [
    (
        _V("person_0000b001"),
        "employment.termination_date",
        _V("data del caso vero"),
        _V("f:caso_vero_2"),
    ),
    (_V("person_0000b002"), "employment.status", "terminated", _V("f:caso_vero_3")),
]


BASELINE_ID_DETERMINISTICI = 52
BASELINE_FILE_CON_ID_DETERMINISTICI = 24


def _store_vivo() -> bool:
    return STORE.is_dir()


def _fatti(entity_id: str, attributo: str, valore: str) -> list:
    ""




    return [
        xke._make_fact(
            entity_id, "person", "identity.name", "Esca Zero", "email", "src.parquet", "rec_N"
        ),
        xke._make_fact(entity_id, "person", attributo, valore, "email", "src.parquet", "rec_A"),
    ]


@pytest.fixture
def store_tmp(tmp_path, monkeypatch):
    ""







    ent = tmp_path / "entities"
    fac = tmp_path / "facts"
    monkeypatch.setattr(xke, "KNOWLEDGE_ENTITIES_DIR", ent)
    monkeypatch.setattr(xke, "KNOWLEDGE_FACTS_DIR", fac)


    monkeypatch.setattr(xke, "_RICLASSIFICATI", set())
    return ent























def test_esca_un_id_gia_consumato_non_puo_rinascere(store_tmp):
    ""

















    entity_id, attributo, valore, id_storico = CASO_REALE



    registro = store_tmp.parent / "compaction-map-20260813.jsonl"
    registro.parent.mkdir(parents=True, exist_ok=True)
    registro.write_text(
        json.dumps({"old": id_storico, "surviving": _V("00000001-0000-4000-8000-0000000000b0")})
        + "\n"
    )
    consumati = {json.loads(r)["old"] for r in registro.read_text().splitlines() if r.strip()}


    xke.write_profiles(xke.reconcile(_fatti(entity_id, attributo, valore)), dry_run=False)

    profilo = json.loads((store_tmp / "person" / f"{entity_id}.json").read_text())
    vivi = {f["fact_id"] for f in profilo["facts"]}
    riciclati = vivi & consumati

    assert not riciclati, (
        f"recycled handle: {len(riciclati)} live fact carries an id already declared "
        f"consumato — {riciclati}"
    )


@_SENZA_CASI
def test_esca_bis_il_write_path_non_deriva_piu_l_id_dall_entita(store_tmp):
    ""








    for entity_id, attributo, valore, id_storico in [CASO_REALE, *ALTRI_ID_VERI]:


        assert ks.deterministic_fact_id(entity_id, attributo, valore) == id_storico

        coniato = xke._make_fact(
            entity_id, "person", attributo, valore, "email", "src.parquet", "rec_A"
        ).fact_id
        assert coniato != id_storico, (
            f"the write-path still mints the derived id {id_storico} for "
            f"({entity_id}, {attributo}, {valore})"
        )
        assert not coniato.startswith("f:"), f"id still derived: {coniato}"


def test_due_entita_diverse_stessa_asserzione_id_indipendenti(store_tmp):
    ""





    _, attributo, valore, _ = CASO_REALE
    a = xke._make_fact("person_aaaa1111", "person", attributo, valore, "email", "s", "r").fact_id
    b = xke._make_fact("person_bbbb2222", "person", attributo, valore, "email", "s", "r").fact_id

    assert a != b

    assert a != ks.deterministic_fact_id("person_aaaa1111", attributo, valore)
    assert b != ks.deterministic_fact_id("person_bbbb2222", attributo, valore)





@pytest.mark.dato_vero
@_SENZA_CASI
def test_a4_conserva_gli_id_sul_run_in_place(tmp_path, monkeypatch):
    ""











    if not _store_vivo():
        pytest.skip("live store not available")
    reali = [_V("person_0000b003.json"), _V("person_0000b004.json")]
    for f in reali:
        if not (STORE / f).exists():
            pytest.skip(f"real profile {f} no longer in the store")

    ent = tmp_path / "entities"
    (ent / "person").mkdir(parents=True)
    monkeypatch.setattr(xke, "KNOWLEDGE_ENTITIES_DIR", ent)
    monkeypatch.setattr(xke, "KNOWLEDGE_FACTS_DIR", tmp_path / "facts")
    monkeypatch.setattr(xke, "_RICLASSIFICATI", set())
    monkeypatch.setattr(l4, "ARCHIVE_DIR", tmp_path / "archive")

    for f in reali:
        shutil.copy(STORE / f, ent / "person" / f)

    def _descrittore(nome_file: str) -> dict:
        p = ent / "person" / nome_file
        d = json.loads(p.read_text())
        return {
            "entity_id": d["entity_id"],
            "canonical_name": d.get("canonical_name", ""),
            "fact_count": len(d.get("facts", [])),
            "high_conf_facts": sum(
                1 for f in d.get("facts", []) if (f.get("confidence") or 0) >= 0.7
            ),
            "file_path": str(p),
        }

    descrittori = [_descrittore(f) for f in reali]
    prima = set()
    for f in reali:
        prima |= {fa["fact_id"] for fa in json.loads((ent / "person" / f).read_text())["facts"]}

    esito = l4.merge_group("split reale", descrittori, dry_run=False)
    assert esito is not None
    canonico_id = esito["canonical_id"]
    canonico_path = ent / "person" / f"{canonico_id}.json"
    dopo = {fa["fact_id"] for fa in json.loads(canonico_path.read_text())["facts"]}


    assert dopo <= prima, f"the merge minted {len(dopo - prima)} new ids"


    campione = next(
        f
        for f in json.loads(canonico_path.read_text())["facts"]
        if f.get("attribute") and f.get("value") is not None
    )
    nuovo = xke._make_fact(
        canonico_id, "person", campione["attribute"], campione["value"], "email", "s", "r"
    )
    xke.write_profiles([nuovo], dry_run=False)
    dopo2 = {fa["fact_id"] for fa in json.loads(canonico_path.read_text())["facts"]}



    assert dopo2 - {f"classe-{canonico_id}"} == dopo, (
        "the in-place run changed the existing ids: the A.4 net did not hold"
    )


@pytest.mark.dato_vero
@_SENZA_CASI
def test_i_52_id_deterministici_dello_store_restano_dove_sono(tmp_path, monkeypatch):
    ""





    if not _store_vivo():
        pytest.skip("live store not available")

    import re

    rx = re.compile(r'"fact_id": "(f:[0-9a-f]{16})"')
    trovati: set[str] = set()
    file_coinvolti = 0
    radice = STORE.parent
    for tipo in sorted(p for p in radice.iterdir() if p.is_dir()):
        for f in tipo.iterdir():
            if f.suffix != ".json":
                continue
            ids = rx.findall(f.read_text(encoding="utf-8", errors="replace"))
            if ids:
                file_coinvolti += 1
                trovati |= set(ids)

    assert len(trovati) == BASELINE_ID_DETERMINISTICI, (
        f"gli id deterministici in store sono {len(trovati)}, baseline "
        f"{BASELINE_ID_DETERMINISTICI} del 22/08: se sono CRESCIUTI il write-path li "
        f"conia ancora; se sono CALATI qualcuno ha riscritto degli id"
    )
    assert file_coinvolti == BASELINE_FILE_CON_ID_DETERMINISTICI
    assert CASO_REALE[3] in trovati


@pytest.mark.dato_vero
@_SENZA_CASI
def test_controllo_positivo_i_merged_fact_ids_non_peggiorano():
    ""







    if not _store_vivo():
        pytest.skip("live store not available")
    p = STORE / _V("person_0000b006.json")
    if not p.exists():
        pytest.skip(_V("person_0000b006 no longer in the store"))
    d = json.loads(p.read_text())
    vivi = {f["fact_id"] for f in d["facts"]}
    bersaglio = next(
        f for f in d["facts"] if f["fact_id"] == _V("00000002-0000-4000-8000-0000000000b0")
    )
    merged = bersaglio.get("merged_fact_ids") or []
    assert len(merged) == 8
    assert sum(1 for x in merged if x in vivi) == 0
