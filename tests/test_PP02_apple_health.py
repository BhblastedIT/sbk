""







import importlib.util
import sys
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
AH_DIR = TOOLS_DIR / "apple-health"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))


def _load(name: str, filename: str):
    ""
    path = AH_DIR / filename
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod





def _build_xml(
    records: list[dict],
    correlations: list[dict] | None = None,
    activity_summaries: list[dict] | None = None,
) -> str:
    ""






    lines = ['<?xml version="1.0" encoding="UTF-8"?>']
    lines.append("<!DOCTYPE HealthData>")
    lines.append('<HealthData locale="it_IT">')
    for rec in records:
        attrs = " ".join(f'{k}="{v}"' for k, v in rec.items())
        lines.append(f"  <Record {attrs}/>")
    for corr in correlations or []:
        corr_attrs = " ".join(f'{k}="{v}"' for k, v in corr["attrs"].items())
        lines.append(f"  <Correlation {corr_attrs}>")
        for child in corr.get("children", []):
            child_attrs = " ".join(f'{k}="{v}"' for k, v in child.items())
            lines.append(f"    <Record {child_attrs}/>")
        lines.append("  </Correlation>")
    for summary in activity_summaries or []:
        s_attrs = " ".join(f'{k}="{v}"' for k, v in summary.items())
        lines.append(f"  <ActivitySummary {s_attrs}/>")
    lines.append("</HealthData>")
    return "\n".join(lines)


def _make_record(
    rec_type: str, value: str, unit: str, day: str, source: str = "iPhone", hour: str = "08:00:00"
) -> dict:
    ""
    return {
        "type": f"HKQuantityTypeIdentifier{rec_type}",
        "sourceName": source,
        "unit": unit,
        "value": value,
        "creationDate": f"{day} {hour} +0100",
        "startDate": f"{day} {hour} +0100",
        "endDate": f"{day} {hour} +0100",
    }


@pytest.fixture
def sample_xml(tmp_path):
    ""
    records = [

        _make_record("BodyMass", "70.0", "kg", "2009-03-20"),
        _make_record("StepCount", "4000", "count", "2009-03-20", hour="10:00:00"),
        _make_record("StepCount", "5000", "count", "2009-03-20", hour="15:00:00"),
        _make_record("ActiveEnergyBurned", "700", "kcal", "2009-03-20"),
        _make_record("BasalEnergyBurned", "1600", "kcal", "2009-03-20"),

        _make_record("BloodPressureSystolic", "120", "mmHg", "2009-03-20", hour="08:00:00"),
        _make_record("BloodPressureDiastolic", "80", "mmHg", "2009-03-20", hour="08:00:00"),
        _make_record("BloodPressureSystolic", "118", "mmHg", "2009-03-20", hour="20:00:00"),
        _make_record("BloodPressureDiastolic", "80", "mmHg", "2009-03-20", hour="20:00:00"),

        _make_record("BodyFatPercentage", "0.25", "%", "2009-03-20"),
        _make_record("VO2Max", "40.0", "mL/min·kg", "2009-03-20"),
        _make_record("RestingHeartRate", "60", "count/min", "2009-03-20"),
        _make_record("HeartRateVariabilitySDNN", "70.0", "ms", "2009-03-20", hour="08:00:00"),
        _make_record("HeartRateVariabilitySDNN", "50.0", "ms", "2009-03-20", hour="22:00:00"),
        _make_record("RespiratoryRate", "16.0", "count/min", "2009-03-20", hour="08:00:00"),
        _make_record("RespiratoryRate", "14.0", "count/min", "2009-03-20", hour="22:00:00"),

        _make_record("StepCount", "15000", "count", "2009-03-21"),
        _make_record("ActiveEnergyBurned", "300", "kcal", "2009-03-21"),
        _make_record("BasalEnergyBurned", "1500", "kcal", "2009-03-21"),
        _make_record("HeartRate", "70", "count/min", "2009-03-21", hour="09:00:00"),
        _make_record("HeartRate", "80", "count/min", "2009-03-21", hour="14:00:00"),

        _make_record("BodyMass", "150.0", "lb", "2009-03-22"),
        _make_record("StepCount", "3000", "count", "2009-03-22"),
    ]


    activity_summaries = [
        {
            "dateComponents": "2009-03-20",
            "activeEnergyBurned": "700",
            "activeEnergyBurnedGoal": "500",
            "appleExerciseTime": "40",
            "appleExerciseTimeGoal": "45",
            "appleStandHours": "15",
            "appleStandHoursGoal": "15",
        },
        {
            "dateComponents": "2009-03-21",
            "activeEnergyBurned": "300",
            "activeEnergyBurnedGoal": "500",
            "appleExerciseTime": "70",
            "appleExerciseTimeGoal": "45",
            "appleStandHours": "15",
            "appleStandHoursGoal": "15",
        },
    ]

    xml_content = _build_xml(records, activity_summaries=activity_summaries)
    raw_dir = tmp_path / "apple-health" / "raw"
    raw_dir.mkdir(parents=True)
    xml_path = raw_dir / "export.xml"
    xml_path.write_text(xml_content)

    processed_dir = tmp_path / "apple-health" / "processed"
    processed_dir.mkdir(parents=True)

    return tmp_path


@pytest.fixture
def sample_zip(tmp_path):
    ""
    records = [
        _make_record("BodyMass", "70.0", "kg", "2009-03-20"),
        _make_record("StepCount", "9000", "count", "2009-03-20"),
    ]
    xml_content = _build_xml(records)

    imports_dir = tmp_path / "apple-health" / "imports"
    imports_dir.mkdir(parents=True)
    raw_dir = tmp_path / "apple-health" / "raw"
    raw_dir.mkdir(parents=True)

    zip_path = imports_dir / "export.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("apple_health_export/export.xml", xml_content)

    return tmp_path





class TestAppleHealthImport:
    ""

    def test_module_loads(self):
        mod = _load("ah_l0_import", "ah-l0-import.py")
        assert mod is not None

    def test_extract_zip(self, sample_zip):
        ""
        mod = _load("ah_l0_import", "ah-l0-import.py")
        zip_path = sample_zip / "apple-health" / "imports" / "export.zip"
        raw_dir = sample_zip / "apple-health" / "raw"
        mod.extract_zip(zip_path, raw_dir)
        assert (raw_dir / "export.xml").exists()

    def test_find_latest_zip(self, sample_zip):
        ""
        mod = _load("ah_l0_import", "ah-l0-import.py")
        imports_dir = sample_zip / "apple-health" / "imports"
        found = mod.find_latest_zip(imports_dir)
        assert found is not None
        assert found.name == "export.zip"

    def test_no_zip_found(self, tmp_path):
        ""
        mod = _load("ah_l0_import", "ah-l0-import.py")
        imports_dir = tmp_path / "empty"
        imports_dir.mkdir()
        found = mod.find_latest_zip(imports_dir)
        assert found is None





class TestAppleHealthProcess:
    ""

    def test_module_loads(self):
        mod = _load("ah_l1_process", "ah-l1-process.py")
        assert mod is not None

    def test_produces_metrics_parquet(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        assert (out_dir / "metrics.parquet").exists()

    def test_parquet_columns(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        required = [
            "date",
            "weight_kg",
            "systolic_bp",
            "diastolic_bp",
            "steps",
            "active_energy_kcal",
            "resting_energy_kcal",
            "avg_heart_rate",
            "avg_spo2",
        ]
        missing = [c for c in required if c not in df.columns]
        assert missing == [], f"Missing columns: {missing}"

    def test_steps_sum_aggregation(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]
        assert len(day1) == 1
        assert day1["steps"].iloc[0] == 9000

    def test_blood_pressure_average(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]

        assert abs(day1["systolic_bp"].iloc[0] - 119.0) < 1

        assert abs(day1["diastolic_bp"].iloc[0] - 80.0) < 1

    def test_weight_last_value(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]
        assert day1["weight_kg"].iloc[0] == pytest.approx(70.0)

    def test_nan_for_missing_days(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day2 = df[df["date"] == date(2009, 3, 21)]
        assert len(day2) == 1

        assert pd.isna(day2["weight_kg"].iloc[0])

        assert pd.isna(day2["systolic_bp"].iloc[0])

    def test_unit_conversion_lb_to_kg(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day3 = df[df["date"] == date(2009, 3, 22)]

        assert day3["weight_kg"].iloc[0] == pytest.approx(68.04, abs=0.5)

    def test_heart_rate_average(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day2 = df[df["date"] == date(2009, 3, 21)]
        assert day2["avg_heart_rate"].iloc[0] == pytest.approx(75, abs=0.1)

    def test_empty_xml(self, tmp_path):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = tmp_path / "apple-health" / "raw"
        raw_dir.mkdir(parents=True)
        out_dir = tmp_path / "apple-health" / "processed"
        out_dir.mkdir(parents=True)
        (raw_dir / "export.xml").write_text(_build_xml([]))
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        pq = out_dir / "metrics.parquet"
        if pq.exists():
            df = pd.read_parquet(pq)
            assert len(df) == 0

    def test_one_row_per_day(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        assert df["date"].is_unique

    def test_iterparse_used(self):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        import inspect

        source = inspect.getsource(mod)
        assert "iterparse" in source, "Must use iterparse for large XML files"





class TestAppleHealthV2:
    ""

    def test_body_fat_fraction_conversion(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]
        assert day1["body_fat_pct"].iloc[0] == pytest.approx(25.0, abs=0.1)

    def test_vo2max_parsing(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]
        assert day1["vo2max"].iloc[0] == pytest.approx(40.0)

    def test_resting_hr_apple(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]
        assert day1["resting_hr_apple"].iloc[0] == pytest.approx(60)

    def test_hrv_sdnn_apple(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]

        assert day1["hrv_sdnn_apple"].iloc[0] == pytest.approx(60.0, abs=0.1)

    def test_respiratory_rate_apple(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]

        assert day1["respiratory_rate_apple"].iloc[0] == pytest.approx(15.0, abs=0.1)

    def test_correlation_element_bp(self, tmp_path):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        correlations = [
            {
                "attrs": {
                    "type": "HKCorrelationTypeIdentifierBloodPressure",
                    "startDate": "2009-03-25 09:00:00 +0100",
                    "endDate": "2009-03-25 09:00:00 +0100",
                },
                "children": [
                    _make_record(
                        "BloodPressureSystolic", "130", "mmHg", "2009-03-25", hour="09:00:00"
                    ),
                    _make_record(
                        "BloodPressureDiastolic", "70", "mmHg", "2009-03-25", hour="09:00:00"
                    ),
                ],
            },
        ]
        xml = _build_xml([], correlations=correlations)
        raw_dir = tmp_path / "raw"
        raw_dir.mkdir()
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        (raw_dir / "export.xml").write_text(xml)
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day = df[df["date"] == date(2009, 3, 25)]
        assert len(day) == 1
        assert day["systolic_bp"].iloc[0] == pytest.approx(130)
        assert day["diastolic_bp"].iloc[0] == pytest.approx(70)

    def test_standalone_bp_still_works(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]
        assert day1["systolic_bp"].iloc[0] == pytest.approx(119.0, abs=1)
        assert day1["diastolic_bp"].iloc[0] == pytest.approx(80.0, abs=1)

    def test_activity_summary_exercise(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]
        assert day1["apple_exercise_min"].iloc[0] == pytest.approx(40)
        day2 = df[df["date"] == date(2009, 3, 21)]
        assert day2["apple_exercise_min"].iloc[0] == pytest.approx(70)

    def test_activity_summary_stand_hours(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        day1 = df[df["date"] == date(2009, 3, 20)]
        assert day1["apple_stand_hours"].iloc[0] == pytest.approx(15)

    def test_incremental_skip_old_records(self, tmp_path):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = tmp_path / "raw"
        raw_dir.mkdir()
        out_dir = tmp_path / "out"
        out_dir.mkdir()


        records = [
            _make_record("StepCount", "5000", "count", "2009-03-20"),
            _make_record("StepCount", "6000", "count", "2009-03-21"),
        ]
        (raw_dir / "export.xml").write_text(_build_xml(records))
        mod.process(raw_dir=raw_dir, output_dir=out_dir)


        records.append(_make_record("StepCount", "7000", "count", "2009-03-22"))
        (raw_dir / "export.xml").write_text(_build_xml(records))
        df = mod.process(raw_dir=raw_dir, output_dir=out_dir, incremental=True)

        assert len(df) == 3
        day22 = df[df["date"] == date(2009, 3, 22)]
        assert day22["steps"].iloc[0] == 7000

    def test_incremental_merge(self, tmp_path):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = tmp_path / "raw"
        raw_dir.mkdir()
        out_dir = tmp_path / "out"
        out_dir.mkdir()


        records = [_make_record("BodyMass", "70.0", "kg", "2009-03-20")]
        (raw_dir / "export.xml").write_text(_build_xml(records))
        mod.process(raw_dir=raw_dir, output_dir=out_dir)


        records.append(_make_record("BodyMass", "71.0", "kg", "2009-03-21"))
        (raw_dir / "export.xml").write_text(_build_xml(records))
        df = mod.process(raw_dir=raw_dir, output_dir=out_dir, incremental=True)

        assert len(df) == 2
        assert df[df["date"] == date(2009, 3, 20)]["weight_kg"].iloc[0] == pytest.approx(70.0)
        assert df[df["date"] == date(2009, 3, 21)]["weight_kg"].iloc[0] == pytest.approx(71.0)

    def test_incremental_no_existing_file(self, tmp_path):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = tmp_path / "raw"
        raw_dir.mkdir()
        out_dir = tmp_path / "out"
        out_dir.mkdir()

        records = [_make_record("StepCount", "5000", "count", "2009-03-20")]
        (raw_dir / "export.xml").write_text(_build_xml(records))
        df = mod.process(raw_dir=raw_dir, output_dir=out_dir, incremental=True)

        assert len(df) == 1
        assert df["steps"].iloc[0] == 5000

    def test_parquet_columns_v2(self, sample_xml):
        ""
        mod = _load("ah_l1_process", "ah-l1-process.py")
        raw_dir = sample_xml / "apple-health" / "raw"
        out_dir = sample_xml / "apple-health" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "metrics.parquet")
        expected = [
            "date",
            "weight_kg",
            "systolic_bp",
            "diastolic_bp",
            "steps",
            "active_energy_kcal",
            "resting_energy_kcal",
            "avg_heart_rate",
            "avg_spo2",
            "body_fat_pct",
            "vo2max",
            "resting_hr_apple",
            "hrv_sdnn_apple",
            "respiratory_rate_apple",
            "apple_exercise_min",
            "apple_stand_hours",
        ]
        missing = [c for c in expected if c not in df.columns]
        assert missing == [], f"Missing V2 columns: {missing}"
        assert len(df.columns) == 16

    def test_correlate_ah_cols_expanded(self):
        ""
        import importlib.util as ilu

        xs_path = TOOLS_DIR / "cross-source" / "xs-l3-correlate.py"
        spec = ilu.spec_from_file_location("xs_correlate", xs_path)
        mod = ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        import inspect

        source = inspect.getsource(mod.build_daily_features)
        for col in [
            "weight_kg",
            "body_fat_pct",
            "systolic_bp",
            "diastolic_bp",
            "steps",
            "active_energy_kcal",
            "resting_energy_kcal",
            "vo2max",
            "resting_hr_apple",
            "hrv_sdnn_apple",
            "apple_exercise_min",
            "apple_stand_hours",
        ]:
            assert col in source, f"ah_cols missing {col} in xs-l3-correlate.py"





class TestAppleHealthConfig:
    def test_dirs_in_config(self):
        from sbk_config import (
            APPLE_HEALTH_DIR,
            APPLE_HEALTH_IMPORTS_DIR,
            APPLE_HEALTH_PROCESSED_DIR,
        )

        assert APPLE_HEALTH_DIR is not None
        assert APPLE_HEALTH_IMPORTS_DIR is not None
        assert APPLE_HEALTH_PROCESSED_DIR is not None
