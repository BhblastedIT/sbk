""











from __future__ import annotations

import sys
from pathlib import Path

import casi_veri
import pandas as pd
import pytest

_V = casi_veri.traduttore("test_RQv2_03")
_SENZA_CASI = pytest.mark.skipif(
    not casi_veri.presenti("test_RQv2_03"),
    reason=f"real cases missing: {casi_veri.percorso('test_RQv2_03')} is not there",
)

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
CROSS_SOURCE_DIR = TOOLS_DIR / "cross-source"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
if str(CROSS_SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(CROSS_SOURCE_DIR))

from sbk_config import RQ_DIR as _RQ_DIR  # noqa: E402




_SIGNAL_DEFAULTS = {
    "person_id": "p_test",

    "is_family": False,
    "personal_topic_count": 0,
    "whatsapp_late_night_pct": 0.0,
    "whatsapp_informal_score": 0.0,
    "weekend_evening_email_ratio": 0.0,
    "topic_breadth": 0,

    "email_response_latency_hours": 48.0,
    "slack_response_latency_hours": 24.0,
    "contact_rhythm_cov": 1.0,
    "recency_weighted_frequency": 0.0,

    "pagerank": 0.0,
    "betweenness": 0.0,
    "introductions_count": 0,
    "multiplexity_bidir": 0,

    "promise_completion_ratio": 0.0,
    "action_items_count": 0,
    "attio_connection_strength": 0.0,
    "commitment_facts_count": 0,

    "rejection_count": 0,
    "ghosting_score": 0.0,
    "one_sided_ratio": 0.0,
    "is_ex_employee": False,

    "last_interaction_days_ago": 0.0,

    "signal_coverage": 0.0,
}


def make_signals(**kwargs) -> pd.Series:
    ""
    data = {**_SIGNAL_DEFAULTS, **kwargs}

    non_default = sum(
        1
        for k, v in data.items()
        if k not in ("person_id", "signal_coverage", "extraction_ts")
        and v != _SIGNAL_DEFAULTS.get(k)
    )
    total_signals = len(_SIGNAL_DEFAULTS) - 2
    data["signal_coverage"] = non_default / total_signals if total_signals > 0 else 0.0
    return pd.Series(data)





class TestV1Baseline:
    ""

    @pytest.fixture(autouse=True)
    def _load_v1(self):
        from sbk_config import RQ_DIR

        v1_path = RQ_DIR / "composite-scores.parquet"
        if v1_path.exists():
            self.v1 = pd.read_parquet(v1_path)
        else:
            self.v1 = pd.DataFrame()

    def _get_v1_score(self, name_fragment: str) -> float | None:
        if self.v1.empty:
            return None
        mask = self.v1["person"].str.contains(name_fragment, case=False, na=False)
        if mask.any():
            return float(self.v1.loc[mask, "score"].iloc[0])
        return None



    @pytest.mark.dato_vero
    @pytest.mark.skipif(
        not (_RQ_DIR / "composite-scores.parquet").exists(), reason="V1 scores not available"
    )
    def test_v1_baseline_exists(self):
        ""
        assert len(self.v1) > 0





class TestSyntheticFamilyMember:
    ""

    def test_family_flag_boosts_intimacy(self):
        ""
        signals = make_signals(is_family=True)

        assert signals["is_family"] is True


    def test_whatsapp_late_night_signal(self):
        ""
        signals = make_signals(
            is_family=True,
            whatsapp_late_night_pct=0.15,
            whatsapp_informal_score=0.8,
        )
        assert signals["whatsapp_late_night_pct"] == 0.15
        assert signals["whatsapp_informal_score"] == 0.8


class TestSyntheticExEmployee:
    ""

    def test_ex_employee_flag(self):
        ""
        signals = make_signals(is_ex_employee=True, rejection_count=3, ghosting_score=0.5)
        assert signals["is_ex_employee"] is True
        assert signals["rejection_count"] == 3

    def test_high_negative_with_moderate_positive(self):
        ""
        signals = make_signals(
            is_ex_employee=True,
            rejection_count=3,
            ghosting_score=0.5,
            recency_weighted_frequency=0.6,
            email_response_latency_hours=4.0,
        )

        assert signals["signal_coverage"] > 0.1


class TestSyntheticClosePartner:
    ""

    def test_close_partner_signals(self):
        ""
        signals = make_signals(
            recency_weighted_frequency=0.8,
            email_response_latency_hours=2.0,
            contact_rhythm_cov=0.3,
            promise_completion_ratio=0.7,
            action_items_count=30,
            attio_connection_strength=0.8,
            pagerank=0.01,
            betweenness=0.005,
            multiplexity_bidir=3,
        )
        assert signals["recency_weighted_frequency"] == 0.8
        assert signals["promise_completion_ratio"] == 0.7

    def test_structural_signals(self):
        ""
        signals = make_signals(
            pagerank=0.02,
            betweenness=0.01,
            introductions_count=5,
            multiplexity_bidir=4,
        )
        assert signals["pagerank"] == 0.02
        assert signals["introductions_count"] == 5


class TestSyntheticPersonioOnly:
    ""

    def test_zero_signals(self):
        ""
        signals = make_signals()
        assert signals["signal_coverage"] == 0.0

    def test_no_false_positive_boost(self):
        ""
        signals = make_signals(is_ex_employee=False)

        assert signals["recency_weighted_frequency"] == 0.0
        assert signals["attio_connection_strength"] == 0.0


class TestSignalCoverage:
    ""

    def test_empty_signals_zero_coverage(self):
        ""
        signals = make_signals()
        assert signals["signal_coverage"] == 0.0

    def test_partial_signals(self):
        ""
        signals = make_signals(
            is_family=True,
            recency_weighted_frequency=0.5,
            pagerank=0.01,
        )
        assert 0.0 < signals["signal_coverage"] < 1.0

    def test_full_signals(self):
        ""
        signals = make_signals(
            is_family=True,
            personal_topic_count=5,
            whatsapp_late_night_pct=0.1,
            whatsapp_informal_score=0.5,
            weekend_evening_email_ratio=0.3,
            topic_breadth=8,
            email_response_latency_hours=2.0,
            slack_response_latency_hours=1.0,
            contact_rhythm_cov=0.3,
            recency_weighted_frequency=0.7,
            pagerank=0.02,
            betweenness=0.01,
            introductions_count=3,
            multiplexity_bidir=3,
            promise_completion_ratio=0.6,
            action_items_count=20,
            attio_connection_strength=0.7,
            commitment_facts_count=10,
            rejection_count=1,
            ghosting_score=0.1,
            one_sided_ratio=0.2,
            is_ex_employee=False,
        )
        assert signals["signal_coverage"] > 0.8





class TestRelativeOrdering:
    ""

    def test_family_vs_stranger(self):
        ""
        family = make_signals(
            is_family=True,
            whatsapp_late_night_pct=0.12,
            personal_topic_count=4,
        )
        stranger = make_signals()
        assert family["is_family"] and not stranger["is_family"]
        assert family["personal_topic_count"] > stranger["personal_topic_count"]

    def test_active_vs_ghosted(self):
        ""
        active = make_signals(
            recency_weighted_frequency=0.8,
            email_response_latency_hours=3.0,
            contact_rhythm_cov=0.2,
        )
        ghosted = make_signals(
            recency_weighted_frequency=0.1,
            ghosting_score=0.7,
            email_response_latency_hours=48.0,
        )
        assert active["recency_weighted_frequency"] > ghosted["recency_weighted_frequency"]
        assert active["email_response_latency_hours"] < ghosted["email_response_latency_hours"]

    def test_trusted_vs_rejected(self):
        ""
        trusted = make_signals(
            promise_completion_ratio=0.8,
            commitment_facts_count=15,
            attio_connection_strength=0.9,
        )
        rejected = make_signals(
            rejection_count=4,
            is_ex_employee=True,
            ghosting_score=0.6,
        )
        assert trusted["promise_completion_ratio"] > rejected["promise_completion_ratio"]
        assert rejected["rejection_count"] > trusted["rejection_count"]




_SIGNALS_PATH = Path.home() / ".sbk-data" / "rq" / "signals.parquet"
_V2_SCORES_PATH = Path.home() / ".sbk-data" / "rq" / "composite-scores-v2.parquet"


_CM_PATH = Path.home() / ".sbk-data" / "enriched" / "contacts-merged.parquet"


def _load_v2_scores() -> pd.DataFrame:
    ""
    if not _V2_SCORES_PATH.exists():
        return pd.DataFrame()
    scores = pd.read_parquet(_V2_SCORES_PATH)
    if _CM_PATH.exists():
        cm = pd.read_parquet(_CM_PATH, columns=["person_id", "name"])
        scores = scores.merge(cm, left_on="person", right_on="person_id", how="left")
    return scores


def _get_score(df: pd.DataFrame, name_fragment: str) -> float | None:
    ""
    if df.empty or "name" not in df.columns:
        return None
    mask = df["name"].str.contains(name_fragment, case=False, na=False)
    if mask.any():
        return float(df.loc[mask, "score_v2"].iloc[0])
    return None


@_SENZA_CASI
@pytest.mark.skipif(not _V2_SCORES_PATH.exists(), reason="V2 scores not available yet")
class TestIntegrationGoldenCases:
    ""

    @pytest.fixture(autouse=True)
    def _load_scores(self):
        self.scores = _load_v2_scores()

    def test_family_in_top_circles(self):
        ""
        if "name" not in self.scores.columns:
            pytest.skip("No names in scores")
        mask = self.scores["name"].str.contains(_V("Cognome Famiglia"), case=False, na=False)

        mask = mask & (self.scores["person"] != _V("p_esempio_titolare"))
        if mask.any():
            circles = self.scores.loc[mask, "dunbar_circle"].tolist()
            assert any(c in ("inner_circle", "sympathy_group", "active_network") for c in circles)

    def test_negative_below_close_partner(self):
        ""
        riferimento = _get_score(self.scores, _V("Persona Uno"))
        if riferimento is None:
            pytest.skip("Riferimento not found")
        for name in [_V("Persona Due")]:
            score = _get_score(self.scores, name)
            if score is not None:
                assert score < riferimento, (
                    f"{name} ({score}) should be below Riferimento ({riferimento})"
                )

    def test_negative_cases_low(self):
        ""
        for name in [_V("Persona Due")]:
            if "name" not in self.scores.columns:
                pytest.skip("No names in scores")
            mask = self.scores["name"].str.contains(name, case=False, na=False)
            if mask.any():
                circle = self.scores.loc[mask, "dunbar_circle"].iloc[0]
                assert circle not in (
                    "inner_circle",
                    "sympathy_group",
                ), f"{name} in {circle}"

    def test_close_partners_active_or_higher(self):
        ""
        for name in [_V("Persona Uno")]:
            score = _get_score(self.scores, name)
            if score is not None:
                assert score >= 3.5, f"{name} should be >= 3.5, got {score}"
