""







from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))





@pytest.fixture()
def mock_data_root(tmp_path, monkeypatch):
    ""
    enriched = tmp_path / "enriched"
    enriched.mkdir()
    personio = tmp_path / "personio"
    personio.mkdir()
    personio_proc = personio / "processed"
    personio_proc.mkdir()
    exports = tmp_path / "exports"
    exports.mkdir()
    l3 = tmp_path / "l3" / "nlp"
    l3.mkdir(parents=True)


    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    monkeypatch.setattr("sbk_config.ENRICHED_DIR", enriched)
    monkeypatch.setattr("sbk_config.EXPORTS_DIR", exports)
    monkeypatch.setattr("sbk_config.PERSONIO_DIR", personio)
    monkeypatch.setattr("sbk_config.PERSONIO_PROCESSED_DIR", personio_proc)


    merge_mod = sys.modules.get("xs_l2_merge")
    if merge_mod:
        monkeypatch.setattr(merge_mod, "PERSONIO_DIR", personio)
        monkeypatch.setattr(merge_mod, "PERSONIO_PROCESSED_DIR", personio_proc)
        monkeypatch.setattr(merge_mod, "ENRICHED_DIR", enriched)
        monkeypatch.setattr(merge_mod, "EXPORTS_DIR", exports)

    pu_mod = sys.modules.get("xs_l2_people_universe")
    if pu_mod:
        monkeypatch.setattr(pu_mod, "DATA_ROOT", tmp_path)
        monkeypatch.setattr(pu_mod, "ENRICHED_DIR", enriched)
        monkeypatch.setattr(pu_mod, "OUTPUT_PATH", enriched / "people-universe.parquet")

    return tmp_path


@pytest.fixture()
def personio_employees_json(mock_data_root):
    ""
    employees = [
        {
            "id": 1,
            "first_name": "Tizio",
            "last_name": "Uno",
            "email": "tizio@aziendauno.example",
            "position": "Developer",
            "status": "active",
            "subcompany": "{'name': 'Aziendauno'}",
            "hire_date": "2023-01-15",
            "termination_date": "",
        },
        {
            "id": 2,
            "first_name": "Caio",
            "last_name": "Due",
            "email": "caio@esempio.example",
            "position": "Designer",
            "status": "inactive",
            "subcompany": "{'name': 'ESEMPIO Alfa'}",
            "hire_date": "2022-06-01",
            "termination_date": "2025-09-03T00:00:00+01:00",
        },
        {
            "id": 3,
            "first_name": "Sempronio",
            "last_name": "Tre",
            "email": "persona.uno@aziendadue.example",
            "position": "Marketing",
            "status": "inactive",
            "subcompany": "{'name': 'Aziendadue'}",
            "hire_date": "2024-01-10",
            "termination_date": "",
        },
    ]
    json_path = mock_data_root / "personio" / "employees-parsed.json"
    json_path.write_text(json.dumps(employees))
    return json_path


@pytest.fixture()
def personio_employees_parquet(mock_data_root):
    ""
    df = pd.DataFrame(
        [
            {
                "employee_id": 1,
                "name": "Tizio Uno",
                "email": "tizio@aziendauno.example",
                "position": "Developer",
                "status": "active",
                "subcompany": "Aziendauno",
                "hire_date": "2023-01-15",
                "termination_date": "",
                "department": "Engineering",
                "team": "Backend",
            },
            {
                "employee_id": 2,
                "name": "Caio Due",
                "email": "caio@esempio.example",
                "position": "Designer",
                "status": "terminated",
                "subcompany": "ESEMPIO Alfa",
                "hire_date": "2022-06-01",
                "termination_date": "2025-09-03",
                "department": "Design",
                "team": "Brand",
            },
            {
                "employee_id": 3,
                "name": "Sempronio Tre",
                "email": "persona.uno@aziendadue.example",
                "position": "Marketing",
                "status": "inactive",
                "subcompany": "Aziendadue",
                "hire_date": "2024-01-10",
                "termination_date": "",
                "department": "Marketing",
                "team": "Growth",
            },
        ]
    )
    parquet_path = mock_data_root / "personio" / "processed" / "employees.parquet"
    df.to_parquet(parquet_path, index=False)
    return parquet_path





class TestD1TerminatedStatus:
    ""

    def test_load_personio_prefers_parquet(self, personio_employees_parquet):
        ""
        merge_mod = sys.modules["xs_l2_merge"]
        df = merge_mod.load_personio_data()
        assert df is not None
        assert "personio_status" in df.columns
        statuses = set(df["personio_status"].unique())
        assert "terminated" in statuses

    def test_load_personio_json_fallback_normalizes_status(
        self, personio_employees_json, mock_data_root
    ):
        ""
        parquet_path = mock_data_root / "personio" / "processed" / "employees.parquet"
        if parquet_path.exists():
            parquet_path.unlink()

        merge_mod = sys.modules["xs_l2_merge"]
        df = merge_mod.load_personio_data()
        assert df is not None
        terminated = df[df["personio_status"] == "terminated"]
        assert len(terminated) >= 1, (
            "At least 1 employee should be terminated (Caio with termination_date)"
        )

    def test_termination_date_propagated(self, personio_employees_parquet):
        ""
        merge_mod = sys.modules["xs_l2_merge"]
        df = merge_mod.load_personio_data()
        assert "termination_date" in df.columns
        terminated = df[df["personio_status"] == "terminated"]
        assert len(terminated) > 0
        term_date = terminated.iloc[0]["termination_date"]
        assert term_date != "", "termination_date should not be empty for terminated employees"

    def test_hire_date_propagated(self, personio_employees_parquet):
        ""
        merge_mod = sys.modules["xs_l2_merge"]
        df = merge_mod.load_personio_data()
        assert "hire_date" in df.columns
        with_hire = df[df["hire_date"].astype(str).str.strip() != ""]
        assert len(with_hire) >= 2, "At least 2 employees should have hire_date"





class TestD2LastSeen:
    ""

    def test_enrich_temporal_data_from_contacts_merged(self, mock_data_root):
        ""
        cm_df = pd.DataFrame(
            [
                {
                    "email": "tizio@test.example",
                    "last_contact": pd.Timestamp("2026-03-10", tz="UTC"),
                    "first_contact": pd.Timestamp("2024-01-05", tz="UTC"),
                },
                {
                    "email": "bob@test.example",
                    "last_contact": pd.Timestamp("2026-02-15", tz="UTC"),
                    "first_contact": pd.Timestamp("2023-06-20", tz="UTC"),
                },
            ]
        )
        cm_path = mock_data_root / "enriched" / "contacts-merged.parquet"
        cm_df.to_parquet(cm_path, index=False)

        pu_df = pd.DataFrame(
            [
                {
                    "person_id": "pu_tizio",
                    "canonical_name": "Tizio Test",
                    "emails": "tizio@test.example",
                    "last_seen": "",
                    "first_seen": "",
                },
                {
                    "person_id": "pu_bob",
                    "canonical_name": "Bob Test",
                    "emails": "bob@test.example",
                    "last_seen": "",
                    "first_seen": "",
                },
                {
                    "person_id": "pu_nomelkz",
                    "canonical_name": "Nomelkz Test",
                    "emails": "",
                    "last_seen": "",
                    "first_seen": "",
                },
            ]
        )

        pu_mod = sys.modules["xs_l2_people_universe"]
        result = pu_mod.enrich_temporal_data(pu_df)

        tizio = result[result["person_id"] == "pu_tizio"].iloc[0]
        assert tizio["last_seen"] == "2026-03-10"
        assert tizio["first_seen"] == "2024-01-05"

        bob = result[result["person_id"] == "pu_bob"].iloc[0]
        assert bob["last_seen"] == "2026-02-15"
        assert bob["first_seen"] == "2023-06-20"

        nomelkz = result[result["person_id"] == "pu_nomelkz"].iloc[0]
        assert nomelkz["last_seen"] == ""

    def test_people_universe_last_seen_coverage(self, mock_data_root):
        ""
        cm_df = pd.DataFrame(
            [
                {
                    "email": f"user{i}@test.example",
                    "last_contact": pd.Timestamp("2026-03-01", tz="UTC"),
                    "first_contact": pd.Timestamp("2025-01-01", tz="UTC"),
                }
                for i in range(100)
            ]
        )
        cm_path = mock_data_root / "enriched" / "contacts-merged.parquet"
        cm_df.to_parquet(cm_path, index=False)

        rows = []
        for i in range(100):
            rows.append(
                {
                    "person_id": f"pu_user{i}",
                    "canonical_name": f"User {i}",
                    "emails": f"user{i}@test.example",
                    "last_seen": "",
                    "first_seen": "",
                }
            )
        for i in range(50):
            rows.append(
                {
                    "person_id": f"pu_noemail{i}",
                    "canonical_name": f"NoEmail {i}",
                    "emails": "",
                    "last_seen": "",
                    "first_seen": "",
                }
            )

        pu_df = pd.DataFrame(rows)

        pu_mod = sys.modules["xs_l2_people_universe"]
        result = pu_mod.enrich_temporal_data(pu_df)

        with_last_seen = len(result[result["last_seen"].astype(str).str.strip() != ""])
        coverage = with_last_seen / len(result)
        assert coverage > 0.50, f"last_seen coverage {coverage:.0%} should be >50%"
