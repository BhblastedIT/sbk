""







from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def cu(monkeypatch, tmp_path):
    monkeypatch.setenv("CLICKUP_API_KEY", "finta")
    monkeypatch.setenv("SBK_CLICKUP_TEAM", "00000001")
    spec = importlib.util.spec_from_file_location(
        "cu_l0_completo",
        Path(os.environ.get("CU_L0_SCRIPT", ROOT / "tools/clickup/cu-l0-backup.py")),
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cu_l0_completo"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "BACKUP_DIR", tmp_path)
    mod._chiamate = []
    return mod


def _api(cu, monkeypatch, risposte: dict):
    def finta(endpoint, *, base=None, params=None, negato_e_errore=True):
        cu._chiamate.append((endpoint, dict(params or {})))
        chiave = (endpoint, json.dumps(params or {}, sort_keys=True))
        if chiave in risposte:
            return risposte[chiave]
        return risposte.get(endpoint)

    monkeypatch.setattr(cu, "api_get", finta)


def _c(i, risposte=0):
    return {
        "id": f"c{i}",
        "date": str(1_760_000_000_000 - i),
        "comment_text": f"commento {i}",
        "reply_count": risposte,
    }


def test_i_commenti_a_pagine_fino_in_fondo_con_le_risposte(cu, monkeypatch):
    prima = [_c(i) for i in range(25)]
    prima[3] = _c(3, risposte=2)
    seconda = [_c(i) for i in range(25, 30)]
    _api(
        cu,
        monkeypatch,
        {
            ("/task/t1/comment", "{}"): {"comments": prima},
            (
                "/task/t1/comment",
                json.dumps({"start": prima[-1]["date"], "start_id": "c24"}, sort_keys=True),
            ): {"comments": seconda},
            "/comment/c3/reply": {"comments": [{"id": "r1"}, {"id": "r2"}]},
        },
    )
    commenti, completo = cu.tutti_i_commenti("t1")
    assert completo and len(commenti) == 30
    assert [r["id"] for r in commenti[3]["_risposte"]] == ["r1", "r2"]


def test_un_task_con_le_risposte_mancanti_non_si_segna_aggiornato(cu, monkeypatch, tmp_path):
    _api(
        cu,
        monkeypatch,
        {
            "/list/L/task": {"tasks": [{"id": "t1", "date_updated": "5"}]},
            "/task/t1/comment": {"comments": [_c(1, risposte=1)]},
            "/task/t1/time": {"data": []},
        },
    )
    tracker: dict = {}
    monkeypatch.setattr(cu, "save_edit_tracker", lambda *a, **k: None)
    cu.backup_tasks_in_list(tmp_path / "L", "L", "Lista", tracker, incremental=True, dry_run=False)
    assert "t1" not in tracker, "without the answers the task is redone on the next round"
    salvato = json.loads((tmp_path / "L" / "tasks" / "t1.json").read_text())
    assert salvato["_completo"] is False


def test_gli_archiviati_entrano(cu, monkeypatch):
    _api(
        cu,
        monkeypatch,
        {
            ("/space/S/folder", json.dumps({"archived": "false"})): {"folders": [{"id": "f1"}]},
            ("/space/S/folder", json.dumps({"archived": "true"})): {"folders": [{"id": "f2"}]},
        },
    )
    assert [f["id"] for f in cu.backup_folders({"id": "S"})] == ["f1", "f2"]


def test_i_task_archiviati_si_chiedono_in_un_secondo_giro(cu, monkeypatch):
    def pagina(archiviati):
        return json.dumps(
            {"subtasks": "true", "include_closed": "true", "archived": archiviati, "page": "0",
             "order_by": "updated", "reverse": "true"},
            sort_keys=True,
        )

    _api(
        cu,
        monkeypatch,
        {
            ("/list/L/task", pagina("false")): {"tasks": [{"id": "vivo"}]},
            ("/list/L/task", pagina("true")): {"tasks": [{"id": "archiviato"}, {"id": "vivo"}]},
        },
    )
    assert [t["id"] for t in cu.get_all_tasks_in_list("L")] == ["vivo", "archiviato"]


def test_le_pagine_dei_documenti_una_volta_per_versione(cu, monkeypatch, tmp_path):
    _api(
        cu,
        monkeypatch,
        {"/workspaces/00000001/docs/d1/pages": [{"id": "p1", "content": "# Piano"}]},
    )
    doc = {"id": "d1", "date_updated": "100"}
    cu._pagine_del_documento(doc, tmp_path)
    cu._pagine_del_documento(doc, tmp_path)
    assert len(cu._chiamate) == 1, "the same document is not downloaded again"
    salvato = json.loads((tmp_path / "d1.pages.json").read_text())
    assert salvato["pages"][0]["content"] == "# Piano"
    cu._pagine_del_documento({"id": "d1", "date_updated": "200"}, tmp_path)
    assert len(cu._chiamate) == 2, "cambiato, si riscarica"


def test_il_giro_normale_completa_i_task_vecchi_una_volta(cu, tmp_path):
    cartella = tmp_path / "tasks"
    cartella.mkdir()
    (cartella / "pieno.json").write_text(json.dumps({"_comments": [_c(i) for i in range(25)]}))
    (cartella / "risposte.json").write_text(json.dumps({"_comments": [_c(1, risposte=3)]}))
    (cartella / "pochi.json").write_text(json.dumps({"_comments": [_c(1)]}))
    (cartella / "nuovo.json").write_text(
        json.dumps({"_comments": [_c(1, risposte=3)], "_completo": True})
    )
    assert cu.da_completare(cartella / "pieno.json")
    assert cu.da_completare(cartella / "risposte.json")
    assert not cu.da_completare(cartella / "pochi.json")
    assert not cu.da_completare(cartella / "nuovo.json"), "written from 19/10: it says so itself"
    assert cu.da_completare(cartella / "manca.json")





def _api_che_nega(cu, monkeypatch, negati: set[str]):
    ""

    def finta(endpoint, *, base=None, params=None, negato_e_errore=True):
        cu._chiamate.append(endpoint)
        doc = endpoint.split("/docs/")[1].split("/")[0]
        if doc in negati:
            if negato_e_errore:
                cu._add_error(f"AUTH 403: {endpoint}")
                return None
            return cu.NEGATO
        return [{"id": "p1", "content": "# testo"}]

    monkeypatch.setattr(cu, "api_get", finta)


def test_un_documento_fuori_dall_accesso_non_e_un_errore_e_non_si_richiede(
    cu, monkeypatch, tmp_path
):
    _api_che_nega(cu, monkeypatch, {"d9"})
    cu._negati.clear()
    cu.stats["errors"] = []
    doc = {"id": "d9", "date_updated": "100"}
    cu._pagine_del_documento(doc, tmp_path)
    assert cu.stats["errors"] == [], "outside the access it is not an error of the round"
    assert cu._negati == {"d9": "100"}
    cu._pagine_del_documento(doc, tmp_path)
    assert len(cu._chiamate) == 1, "the same denied document is not requested again"
    cu._pagine_del_documento({"id": "d9", "date_updated": "200"}, tmp_path)
    assert len(cu._chiamate) == 2, "cambiato, si riprova"
    assert cu.stats["docs_fuori_accesso"] == 3


def test_un_permesso_tolto_su_un_documento_gia_letto_resta_un_errore(cu, monkeypatch, tmp_path):
    _api_che_nega(cu, monkeypatch, set())
    cu._negati.clear()
    cu.stats["errors"] = []
    cu._pagine_del_documento({"id": "d1", "date_updated": "100"}, tmp_path)
    assert (tmp_path / "d1.pages.json").exists()
    _api_che_nega(cu, monkeypatch, {"d1"})
    cu._pagine_del_documento({"id": "d1", "date_updated": "200"}, tmp_path)
    assert cu.stats["errors"], "it was readable and now it is not: it is a changed permission"


def test_la_marca_del_giro_solo_senza_errori():
    testo = (ROOT / "tools/clickup/cu-l0-backup.py").read_text(encoding="utf-8")
    fine = testo[testo.index("    if not args.dry_run:\n        save_edit_tracker") :]
    assert fine.index('if stats["errors"]:') < fine.index('mark_last_run("clickup")')
