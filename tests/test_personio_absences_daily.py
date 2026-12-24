""








from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "pe_l2_absences_daily",
    Path(__file__).resolve().parents[1] / "tools" / "personio" / "pe-l2-absences-daily.py",
)
pe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(pe)


def _employee(eid: int, first: str = "Persona", last: str = "Uno") -> dict:
    ""
    return {
        "type": "Employee",
        "attributes": {
            "id": {"label": "ID", "value": eid, "type": "integer", "universal_id": "id"},
            "first_name": {"label": "First name", "value": first, "type": "standard"},
            "last_name": {"label": "Last name", "value": last, "type": "standard"},
            "email": {
                "label": "Email",
                "value": f"{first.lower()}@esempio.invalid",
                "type": "standard",
            },
        },
    }


def _time_off(
    eid: int, start: str, end: str, name: str, category: str, status: str = "approved"
) -> dict:
    return {
        "type": "TimeOffPeriod",
        "attributes": {
            "id": abs(hash((eid, start, name))) % 10**9,
            "status": status,
            "comment": "",
            "start_date": f"{start}T00:00:00+02:00",
            "end_date": f"{end}T00:00:00+02:00",
            "days_count": 1,
            "half_day_start": 0,
            "half_day_end": 0,
            "time_off_type": {
                "type": "TimeOffType",
                "attributes": {"id": 9000001, "name": name, "category": category},
            },
            "employee": _employee(eid),
            "created_by": "Persona Uno",
            "certificate": {"status": "not-required"},
        },
    }


def _absence_period(
    eid: int, type_id: int, breakdowns: list[tuple[str, int]], status: str = "approved"
) -> dict:
    return {
        "type": "AbsencePeriod",
        "attributes": {
            "id": "00000001-0000-4000-8000-0000000000b0",
            "measurement_unit": "hour",
            "effective_duration": sum(m for _, m in breakdowns),
            "employee": _employee(eid),
            "absence_type": {
                "type": "AbsenceType",
                "attributes": {
                    "id": "ba1b3b95",
                    "time_off_type_id": type_id,
                    "name": "Permessi Ex Festività",
                },
            },
            "status": status,
            "timezone": "Europe/Rome",
            "breakdowns": [{"date": d, "effective_duration": m} for d, m in breakdowns],
        },
    }


@pytest.fixture
def employees() -> dict[str, dict]:

    return {
        "99000003": {"department": "Reparto Uno", "daily_minutes": 480.0},
        "10000143": {"department": "Reparto Due", "daily_minutes": 480.0},
    }


@pytest.fixture
def categories() -> dict[str, str]:
    ""
    return {"9000002": "paid_vacation", "9000003": "other", "9000004": "offsite_work"}


def test_employee_id_letto_dalla_forma_vera(employees):
    ""
    rows = pe.expand_day_absences(
        [_time_off(99000003, "2026-09-07", "2026-09-07", "Remote Working", "offsite_work")],
        employees,
    )
    assert [r["employee_id"] for r in rows] == ["99000003"]
    assert rows[0]["department"] == "Reparto Uno"


def test_total_absent_conta_le_persone_non_e_sempre_uno(employees):
    ""
    records = [
        _time_off(99000003, "2026-09-07", "2026-09-07", "Remote Working", "offsite_work"),
        _time_off(10000143, "2026-09-07", "2026-09-07", "Ferie", "paid_vacation"),
    ]
    daily = pe.build_daily(pe.expand_day_absences(records, employees), [])
    assert len(daily) == 1
    assert int(daily.loc[0, "total_absent"]) == 2
    assert int(daily.loc[0, "departments_affected"]) == 2


def test_categoria_dalla_api_non_dal_nome_italiano(employees):
    ""
    records = [
        _time_off(99000003, "2026-09-07", "2026-09-07", "Malattia", "sick_leave"),
        _time_off(10000143, "2026-09-07", "2026-09-07", "Ferie", "paid_vacation"),
        _time_off(99000003, "2026-09-08", "2026-09-08", "Remote Working", "offsite_work"),
        _time_off(
            10000143, "2026-09-08", "2026-09-08", "Permessi non retribuite", "unpaid_vacation"
        ),
        _time_off(
            99000003, "2026-09-09", "2026-09-09", "Congedo di maternità", "maternity_parental_leave"
        ),
        _time_off(10000143, "2026-09-09", "2026-09-09", "Permessi Legge 104", "family_care"),
        _time_off(99000003, "2026-09-10", "2026-09-10", "Congedo per lutto", "other"),
    ]
    daily = pe.build_daily(pe.expand_day_absences(records, employees), []).set_index("date")
    day = {str(k.date()): v for k, v in daily.iterrows()}
    assert int(day["2026-09-07"]["sickness_count"]) == 1
    assert int(day["2026-09-07"]["vacation_count"]) == 1
    assert int(day["2026-09-08"]["remote_count"]) == 1


    assert int(day["2026-09-08"]["vacation_count"]) == 1
    assert int(day["2026-09-09"]["parental_count"]) == 1
    assert int(day["2026-09-09"]["family_care_count"]) == 1
    assert int(day["2026-09-10"]["other_count"]) == 1

    assert int(day["2026-09-07"]["other_count"]) == 0


def test_categoria_sconosciuta_finisce_in_other(employees):
    records = [_time_off(99000003, "2026-09-07", "2026-09-07", "Sciopero", "strike_and_lockout")]
    daily = pe.build_daily(pe.expand_day_absences(records, employees), [])
    assert int(daily.loc[0, "other_count"]) == 1


def test_stati_non_concessi_esclusi(employees):
    records = [
        _time_off(
            99000003, "2026-09-07", "2026-09-07", "Ferie", "paid_vacation", status="rejected"
        ),
        _time_off(
            10000143, "2026-09-07", "2026-09-07", "Ferie", "paid_vacation", status="cancelled"
        ),
        _time_off(
            99000003, "2026-09-08", "2026-09-08", "Ferie", "paid_vacation", status="requested"
        ),
    ]
    rows = pe.expand_day_absences(records, employees)

    assert {r["date"] for r in rows} == {"2026-09-08"}


def test_weekend_saltati_nei_giorni(employees):
    ""
    records = [_time_off(99000003, "2026-09-04", "2026-09-07", "Ferie", "paid_vacation")]
    rows = pe.expand_day_absences(records, employees)
    assert sorted(r["date"] for r in rows) == ["2026-09-04", "2026-09-07"]


def test_assenze_orarie_dai_breakdowns(employees, categories):
    ""
    records = [_absence_period(10000143, 9000002, [("2026-09-07", 30), ("2026-09-08", 240)])]
    rows = pe.expand_hour_absences(records, employees, categories)
    assert len(rows) == 2
    daily = pe.build_daily([], rows).set_index("date")
    first = daily.iloc[0]
    assert float(first["hourly_minutes"]) == 30.0
    assert float(first["hourly_day_equivalent"]) == pytest.approx(0.0625)
    assert int(first["hourly_employees"]) == 1

    assert int(first["total_absent"]) == 0
    assert int(first["vacation_count"]) == 0


def test_ore_nel_weekend_restano(employees, categories):
    ""
    records = [_absence_period(10000143, 9000003, [("2026-09-05", 120)])]
    rows = pe.expand_hour_absences(records, employees, categories)
    assert [r["date"] for r in rows] == ["2026-09-05"]


def test_ore_senza_breakdown_cadono_sul_giorno_di_inizio(employees, categories):
    record = _absence_period(10000143, 9000002, [("2026-09-07", 60)])
    record["attributes"]["breakdowns"] = []
    record["attributes"]["start"] = "2026-09-07T16:30:00Z"
    record["attributes"]["effective_duration"] = 60
    rows = pe.expand_hour_absences([record], employees, categories)
    assert [(r["date"], r["minutes"]) for r in rows] == [("2026-09-07", 60.0)]


def test_ore_con_stato_non_concesso_escluse(employees, categories):
    records = [_absence_period(10000143, 9000002, [("2026-09-07", 60)], status="declined")]
    assert pe.expand_hour_absences(records, employees, categories) == []


def test_colonne_lette_da_correlate_presenti(employees, categories):
    ""
    day = pe.expand_day_absences(
        [_time_off(99000003, "2026-09-07", "2026-09-07", "Ferie", "paid_vacation")], employees
    )
    hour = pe.expand_hour_absences(
        [_absence_period(10000143, 9000002, [("2026-09-07", 60)])], employees, categories
    )
    daily = pe.build_daily(day, hour)
    for col in [
        "total_absent",
        "sickness_count",
        "vacation_count",
        "remote_count",
        "departments_affected",
    ]:
        assert col in daily.columns
    assert list(daily.columns)[:7] == [
        "date",
        "total_absent",
        "sickness_count",
        "vacation_count",
        "remote_count",
        "other_count",
        "departments_affected",
    ]


def test_indice_dipendenti_e_categorie_dai_file(tmp_path):
    flat = tmp_path / "employees-flat.json"
    flat.write_text(
        json.dumps(
            [
                {
                    "id": 99000003,
                    "department": "Reparto Uno",
                    "weekly_working_hours": "40",
                },
                {"id": 10000143, "department": None, "weekly_working_hours": "20"},
            ]
        )
    )
    index = pe.load_employee_index(flat)
    assert index["99000003"]["daily_minutes"] == 480.0
    assert index["10000143"]["daily_minutes"] == 240.0
    assert index["10000143"]["department"] == "unknown"

    types = tmp_path / "absence-types.json"
    types.write_text(
        json.dumps(
            {
                "success": True,
                "data": [
                    {
                        "type": "TimeOffType",
                        "attributes": {
                            "id": 9000002,
                            "name": "Permessi Ex Festività",
                            "category": "paid_vacation",
                        },
                    }
                ],
            }
        )
    )
    assert pe.load_category_by_type_id(types) == {"9000002": "paid_vacation"}


def test_main_esce_diverso_da_zero_senza_input(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr(pe, "ABSENCES_FILE", tmp_path / "assente.json")
    monkeypatch.setattr("sys.argv", ["pe-l2-absences-daily.py"])
    with pytest.raises(SystemExit) as exc:
        pe.main()
    assert exc.value.code == 1


def test_main_scrive_il_parquet(tmp_path, monkeypatch):
    absences = tmp_path / "absences-raw.json"
    absences.write_text(
        json.dumps(
            {
                "data": [
                    _time_off(99000003, "2026-09-07", "2026-09-07", "Malattia", "sick_leave"),
                    _time_off(10000143, "2026-09-07", "2026-09-07", "Ferie", "paid_vacation"),
                ],
                "total": 2,
            }
        )
    )
    periods = tmp_path / "absence-periods-raw.json"
    periods.write_text(
        json.dumps({"data": [_absence_period(10000143, 9000002, [("2026-09-07", 120)])]})
    )
    types = tmp_path / "absence-types.json"
    types.write_text(
        json.dumps({"data": [{"attributes": {"id": 9000002, "category": "paid_vacation"}}]})
    )
    flat = tmp_path / "employees-flat.json"
    flat.write_text(
        json.dumps(
            [
                {
                    "id": 99000003,
                    "department": "Reparto Uno",
                    "weekly_working_hours": "40",
                },
                {"id": 10000143, "department": "Finance", "weekly_working_hours": "40"},
            ]
        )
    )
    out = tmp_path / "processed" / "absences-daily.parquet"
    monkeypatch.setattr(pe, "ABSENCES_FILE", absences)
    monkeypatch.setattr(pe, "ABSENCE_PERIODS_FILE", periods)
    monkeypatch.setattr(pe, "ABSENCE_TYPES_FILE", types)
    monkeypatch.setattr(pe, "EMPLOYEES_FILE", flat)
    monkeypatch.setattr(pe, "PROCESSED_DIR", out.parent)
    monkeypatch.setattr(pe, "OUTPUT_FILE", out)

    monkeypatch.setattr(pe, "mark_last_run", lambda source: None)
    monkeypatch.setattr("sys.argv", ["pe-l2-absences-daily.py"])

    pe.main()

    import pandas as pd

    df = pd.read_parquet(out)
    assert len(df) == 1
    assert int(df.loc[0, "total_absent"]) == 2
    assert int(df.loc[0, "sickness_count"]) == 1
    assert int(df.loc[0, "vacation_count"]) == 1
    assert float(df.loc[0, "hourly_day_equivalent"]) == pytest.approx(0.25)
