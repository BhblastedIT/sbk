""








from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def cu(monkeypatch, tmp_path):
    monkeypatch.setenv("CLICKUP_API_KEY", "finta")
    monkeypatch.setenv("SBK_CLICKUP_TEAM", "00000001")
    spec = importlib.util.spec_from_file_location(
        "cu_l0_vecchi", ROOT / "tools/clickup/cu-l0-backup.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cu_l0_vecchi"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "BACKUP_DIR", tmp_path / "backup")
    monkeypatch.setattr(mod, "META_DIR", tmp_path / "backup" / "_meta")
    mod.stats["errors"] = []
    return mod


def _copia(
    cu,
    tid: str,
    lista: str,
    commenti: int = 25,
    stato: str = "aperto",
    completo=None,
    sotto: str = "spaces/s1/folders/f1",
) -> Path:
    ""
    p = cu.BACKUP_DIR / sotto / "lists" / lista / "tasks" / f"{tid}.json"
    if sotto.endswith("folderless_lists"):
        p = cu.BACKUP_DIR / sotto / lista / "tasks" / f"{tid}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    d = {
        "id": tid,
        "status": {"status": stato},
        "_comments": [{"id": f"c{i}"} for i in range(commenti)],
    }
    if completo is not None:
        d["_completo"] = completo
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def _clickup(cu, monkeypatch, liste: dict, spariti=(), negati=(), rotti=()):
    ""

    chiamate: list[str] = []

    def finta(endpoint, *, base=None, params=None, negato_e_errore=True, sparito_e_none=True):
        chiamate.append(endpoint)
        tid = endpoint.split("/task/")[1].split("/")[0] if "/task/" in endpoint else ""
        if endpoint == f"/task/{tid}":
            if tid in spariti:
                return None if sparito_e_none else cu.SPARITO
            if tid in negati:
                return None if negato_e_errore else cu.NEGATO
            if tid in rotti:
                return None
            dove = liste[tid] if isinstance(liste[tid], tuple) else ("s1", "f1", liste[tid])
            spazio, cartella, lista = dove
            return {
                "id": tid,
                "status": {"status": "chiuso"},
                "space": {"id": spazio},
                "folder": {"id": cartella or "nascosta", "hidden": cartella is None},
                "list": {"id": lista},
                "date_updated": "200",
            }
        if endpoint.endswith("/comment"):
            return {"comments": [{"id": "c1", "reply_count": 0}]}
        if endpoint.endswith("/time"):
            return {"data": []}
        return None

    monkeypatch.setattr(cu, "api_get", finta)
    return chiamate


def test_la_copia_della_lista_di_oggi_si_completa_quella_di_prima_resta(cu, monkeypatch):
    oggi = _copia(cu, "t1", "200", stato="in corso")
    prima_lista = _copia(cu, "t1", "100", stato="nuovo")
    vecchia = prima_lista.read_text(encoding="utf-8")
    chiamate = _clickup(cu, monkeypatch, {"t1": "200"})
    conti = cu.completa_i_vecchi()
    assert conti["task"] == 1 and conti["completati"] == 1 and conti["storici"] == 1
    assert [c for c in chiamate if c == "/task/t1"] == ["/task/t1"], (
        "un task si chiede una volta sola"
    )
    assert json.loads(oggi.read_text(encoding="utf-8"))["_completo"] is True
    assert prima_lista.read_text(encoding="utf-8") == vecchia, (
        "la fotografia di allora non si riscrive"
    )
    storici = json.loads((cu.META_DIR / cu.TASK_STORICI_FILE).read_text(encoding="utf-8"))
    rel = prima_lista.relative_to(cu.BACKUP_DIR).as_posix()
    assert storici[rel]["percorso_di_oggi"] == oggi.relative_to(cu.BACKUP_DIR).as_posix()
    salvata = cu.META_DIR / cu.PRIMA_DELLA_PASSATA_DIR / oggi.relative_to(cu.BACKUP_DIR)
    assert json.loads(salvata.read_text(encoding="utf-8"))["status"]["status"] == "in corso"
    chiamate.clear()
    assert cu.completa_i_vecchi()["da_completare"] == 0 and chiamate == [], (
        "la passata dopo non rifa' niente"
    )


def test_un_task_in_una_lista_che_il_backup_non_ha_si_tiene_a_parte(cu, monkeypatch):
    vecchia = _copia(cu, "t2", "100")
    prima = vecchia.read_text(encoding="utf-8")
    _clickup(cu, monkeypatch, {"t2": "999"})
    conti = cu.completa_i_vecchi()
    assert conti["ritrovati"] == 1 and conti["storici"] == 1 and conti["completati"] == 0
    assert vecchia.read_text(encoding="utf-8") == prima
    assert (
        json.loads((cu.META_DIR / cu.RITROVATI_DIR / "t2.json").read_text(encoding="utf-8"))[
            "_completo"
        ]
        is True
    )


def test_se_la_copia_di_oggi_e_gia_completa_non_si_scrive_niente(cu, monkeypatch):
    _copia(cu, "t3", "200", commenti=1, completo=True)
    vecchia = _copia(cu, "t3", "100")
    prima = vecchia.read_text(encoding="utf-8")
    _clickup(cu, monkeypatch, {"t3": "200"})
    conti = cu.completa_i_vecchi()
    assert conti["gia_completi"] == 1 and conti["storici"] == 1
    assert vecchia.read_text(encoding="utf-8") == prima
    assert not (cu.META_DIR / cu.RITROVATI_DIR).exists()


def test_chi_non_c_e_piu_si_segna_e_non_si_richiede(cu, monkeypatch):
    _copia(cu, "sparito", "100")
    _copia(cu, "negato", "100")
    chiamate = _clickup(cu, monkeypatch, {}, spariti={"sparito"}, negati={"negato"})
    conti = cu.completa_i_vecchi()
    assert conti["spariti"] == 1 and conti["negati"] == 1 and conti["errori"] == 0
    segnati = json.loads((cu.META_DIR / cu.TASK_SPARITI_FILE).read_text(encoding="utf-8"))
    assert (
        segnati["sparito"]["esito"] == "404" and segnati["negato"]["esito"] == "out of access"
    )
    chiamate.clear()
    assert cu.completa_i_vecchi()["da_completare"] == 0 and chiamate == []


def test_un_errore_resta_per_la_passata_dopo(cu, monkeypatch):
    p = _copia(cu, "rotto", "100")
    prima = p.read_text(encoding="utf-8")
    _clickup(cu, monkeypatch, {}, rotti={"rotto"})
    assert cu.completa_i_vecchi()["errori"] == 1
    assert p.read_text(encoding="utf-8") == prima and cu.da_completare(p)


def test_un_task_gia_completo_o_con_pochi_commenti_non_si_tocca(cu, monkeypatch):
    _copia(cu, "pochi", "100", commenti=3)
    _copia(cu, "completo", "100", commenti=0, completo=True)
    chiamate = _clickup(cu, monkeypatch, {})
    assert cu.completa_i_vecchi()["da_completare"] == 0 and chiamate == []


def test_a_secco_conta_e_non_chiama(cu, monkeypatch):
    _copia(cu, "t1", "100")
    _copia(cu, "t1", "200")
    chiamate = _clickup(cu, monkeypatch, {"t1": "200"})
    conti = cu.completa_i_vecchi(dry_run=True)
    assert conti["da_completare"] == 2 and conti["task"] == 1 and chiamate == []


def test_una_lista_spostata_fra_spazi_lascia_una_fotografia_anche_con_lo_stesso_id(cu, monkeypatch):
    ""
    vecchia = _copia(cu, "t4", "300", sotto="spaces/s9/folders/f9")
    oggi = _copia(cu, "t4", "300", sotto="spaces/s2/folderless_lists")
    prima = vecchia.read_text(encoding="utf-8")
    _clickup(cu, monkeypatch, {"t4": ("s2", None, "300")})
    conti = cu.completa_i_vecchi()
    assert conti["completati"] == 1 and conti["storici"] == 1
    assert json.loads(oggi.read_text(encoding="utf-8"))["_completo"] is True
    assert vecchia.read_text(encoding="utf-8") == prima
    assert cu.percorso_di_oggi(
        {"id": "t4", "space": {"id": "s2"}, "folder": {"hidden": True}, "list": {"id": "300"}}
    ) == ("spaces/s2/folderless_lists/300/tasks/t4.json")
