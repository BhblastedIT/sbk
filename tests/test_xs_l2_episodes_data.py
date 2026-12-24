""






import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

_P = Path(__file__).resolve().parents[1] / "tools" / "cross-source" / "xs-l2-episodes.py"
sys.path.insert(0, str(_P.parent))
_spec = importlib.util.spec_from_file_location("xs_l2_episodes", _P)
M = importlib.util.module_from_spec(_spec)
sys.modules["xs_l2_episodes"] = M
_spec.loader.exec_module(M)


def test_data_dal_nome():
    assert M.data_dal_nome("2026-02-25_02-25 Meeting_ Riunione di prova_chunk_1") == "2026-02-25"
    assert M.data_dal_nome("2025-09-12 09-12 Chiamata") == "2025-09-12"
    assert M.data_dal_nome("Riunione senza data") is None
    assert M.data_dal_nome("") is None


REGISTRAZIONE = "Chiamata di prova senza data nel nome"


def _parquet(tmp_path: Path) -> Path:
    righe = [
        {
            "fact_id": f"f{i}",
            "source_type": "plaud",
            "source_id": REGISTRAZIONE,
            "source_title": "",
            "source_date": "",
            "speaker": "Persona Prova",
            "subject": f"tema {i}",
        }
        for i in range(3)
    ]
    p = tmp_path / "deep-facts.parquet"
    pd.DataFrame(righe).to_parquet(p)
    return p


def _scrivi(tmp_path, monkeypatch, episodi: dict) -> Path:
    ep_dir = tmp_path / "episodes"
    monkeypatch.setattr(M, "EPISODES_DIR", ep_dir)
    monkeypatch.setattr(M, "_pretendi_una_rete", lambda: None)
    M.write_all(episodi, {}, apply=True)
    return ep_dir


def _quadro_finto(eid: str, ep_dir: Path) -> Path:
    ""
    p = ep_dir / "2026" / f"{eid}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(
            {
                "episode_id": eid,
                "episode_type": "call",
                "source_type": "plaud",
                "record_id": REGISTRAZIONE,
                "source_file": "plaud/quadro",
                "occurred_at": "2026-07-24",
                "n_facts": 0,
            }
        )
    )
    return p


def test_la_data_del_quadro_quando_i_fatti_e_il_nome_non_la_portano(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr(M, "_DATE_QUADRO", {REGISTRAZIONE: "2026-07-24"}, raising=False)
    eps = M.build_episodes_from_parquets([_parquet(tmp_path)])["episodes"]
    ep = next(iter(eps.values()))
    assert ep.occurred_at == "2026-07-24" and ep.n_facts == 3
    ep_dir = _scrivi(tmp_path, monkeypatch, eps)
    assert [p.parent.name for p in ep_dir.glob("*/ep_*.json")] == ["2026"]


def test_senza_data_non_toglie_la_copia_datata_e_ne_prende_la_data(tmp_path, monkeypatch):
    ""

    monkeypatch.setattr(M, "_DATE_QUADRO", {}, raising=False)
    eps = M.build_episodes_from_parquets([_parquet(tmp_path)])["episodes"]
    eid, ep = next(iter(eps.items()))
    assert ep.occurred_at is None
    ep_dir = tmp_path / "episodes"
    _quadro_finto(eid, ep_dir)
    _scrivi(tmp_path, monkeypatch, eps)
    file = sorted(ep_dir.glob("*/ep_*.json"))
    assert [p.parent.name for p in file] == ["2026"]
    d = json.loads(file[0].read_text())
    assert d["n_facts"] == 3 and d["occurred_at"] == "2026-07-24"


def test_il_doppione_di_prima_si_toglie_e_resta_quello_datato(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr(M, "_DATE_QUADRO", {REGISTRAZIONE: "2026-07-24"}, raising=False)
    eps = M.build_episodes_from_parquets([_parquet(tmp_path)])["episodes"]
    eid = next(iter(eps))
    ep_dir = tmp_path / "episodes"
    _quadro_finto(eid, ep_dir)
    vecchia = ep_dir / "unknown" / f"{eid}.json"
    vecchia.parent.mkdir(parents=True)
    vecchia.write_text(json.dumps({"episode_id": eid, "occurred_at": None, "n_facts": 2}))
    _scrivi(tmp_path, monkeypatch, eps)
    file = sorted(ep_dir.glob("*/ep_*.json"))
    assert [p.parent.name for p in file] == ["2026"]
    assert json.loads(file[0].read_text())["n_facts"] == 3


def _p(pid: str) -> dict:
    return {"person_id": pid, "name": pid, "attendance": "spoke", "resolved": True}


def test_il_segno_del_quadro_aggiunge_toglie_e_non_cambia_due_volte():
    ""


    from episode_schema import SEGNO_DEL_QUADRO, unisci_il_quadro

    ep = {"record_id": REGISTRAZIONE, "title": REGISTRAZIONE, "participants": [_p("person_fatti")],
          "subjects": ["tema dai fatti"]}
    assert unisci_il_quadro(ep, [_p("person_fatti"), _p("person_a")], "il tema", "Titolo")
    assert [p["person_id"] for p in ep["participants"]] == ["person_fatti", "person_a"]
    assert ep["subjects"] == ["tema dai fatti", "il tema"] and ep["title"] == "Titolo"
    assert ep[SEGNO_DEL_QUADRO] == {
        "partecipanti": ["person_a"],
        "tema": "il tema",
        "titolo": "Titolo",
    }
    assert not unisci_il_quadro(ep, [_p("person_fatti"), _p("person_a")], "il tema", "Titolo")

    assert unisci_il_quadro(ep, [], "il tema", "Titolo")
    assert [p["person_id"] for p in ep["participants"]] == ["person_fatti"]

    assert unisci_il_quadro(ep, [], "", "")
    assert ep["title"] == REGISTRAZIONE and ep["subjects"] == ["tema dai fatti"]
    assert SEGNO_DEL_QUADRO not in ep

    ep2 = {"record_id": "r", "title": "Titolo dei fatti", "participants": [], "subjects": []}
    unisci_il_quadro(ep2, [], "", "Titolo del quadro")
    assert ep2["title"] == "Titolo dei fatti"


def test_l2_episodi_rimette_quello_del_quadro_anche_al_primo_incontro(tmp_path, monkeypatch):
    ""


    from episode_schema import SEGNO_DEL_QUADRO

    monkeypatch.setattr(M, "_DATE_QUADRO", {REGISTRAZIONE: "2026-07-24"}, raising=False)
    eps = M.build_episodes_from_parquets([_parquet(tmp_path)])["episodes"]
    eid = next(iter(eps))
    ep_dir = tmp_path / "episodes"
    q = _quadro_finto(eid, ep_dir)
    d = json.loads(q.read_text())
    d.update(title="Titolo del quadro", participants=[_p("person_a")], subjects=["il tema"])
    q.write_text(json.dumps(d))
    _scrivi(tmp_path, monkeypatch, eps)
    d = json.loads(q.read_text())
    assert d["n_facts"] == 3 and d["title"] == "Titolo del quadro"
    assert "il tema" in d["subjects"] and "person_a" in [p["person_id"] for p in d["participants"]]
    assert d[SEGNO_DEL_QUADRO] == {
        "partecipanti": ["person_a"],
        "tema": "il tema",
        "titolo": "Titolo del quadro",
    }


def test_le_date_del_quadro_si_leggono_dallo_stadio_plaud(tmp_path, monkeypatch):
    ""

    quadro = tmp_path / "plaud" / "quadro"
    raw = tmp_path / "plaud" / "raw"
    quadro.mkdir(parents=True)
    raw.mkdir(parents=True)
    (raw / f"{REGISTRAZIONE}.txt").write_text("# Titolo\n# ID: fid0001\n\ntesto\n")
    (quadro / "quadro.json").write_text(
        json.dumps(
            {
                "registrazioni": [
                    {"id": "fid0001", "data": "2026-07-24"},
                    {"id": "fid0002", "inizio": "2025-01-02T10:00:00"},
                    {"id": "fid0003"},
                ]
            }
        )
    )
    P = importlib.util.spec_from_file_location(
        "xs_l2_plaud_incontri_prova_date", _P.parent / "xs-l2-plaud-incontri.py"
    )
    mod = importlib.util.module_from_spec(P)
    P.loader.exec_module(mod)
    monkeypatch.setattr(mod, "QUADRO", quadro)
    monkeypatch.setattr(mod, "RAW", raw)
    assert mod.date_delle_registrazioni() == {REGISTRAZIONE: "2026-07-24", "fid0002": "2025-01-02"}
