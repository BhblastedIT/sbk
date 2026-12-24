""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from rq_content_quality import (  # noqa: E402
    _strip_quoted_reply,
    _tokenize,
    extract_content_quality_signals,
    extract_emotional_word_density,
    extract_formality_score,
    extract_formality_trend,
    extract_humor_markers,
    extract_inclusive_pronoun_ratio,
    extract_linguistic_style_matching,
    extract_meeting_warmth,
    extract_personal_topic_in_meeting,
    extract_self_disclosure_count,
    extract_topic_coherence,
    extract_turn_taking_balance,
)




def _make_emails(bodies: list[str], direction: str = "received") -> list[dict]:
    return [
        {"body": b, "subject": f"Subject {i}", "date": "2026-03-01", "direction": direction}
        for i, b in enumerate(bodies)
    ]


def _make_person_emails(
    email: str, bodies_received: list[str], bodies_sent: list[str] | None = None
) -> dict[str, list[dict]]:
    msgs = _make_emails(bodies_received, "received")
    if bodies_sent:
        msgs += _make_emails(bodies_sent, "sent")
    return {email: msgs}


DICTS = None


def _get_dicts():
    global DICTS
    if DICTS is None:
        dict_path = (
            Path(__file__).resolve().parent.parent.parent
            / "tools"
            / "cross-source"
            / "content-quality-dictionaries.json"
        )
        with open(dict_path, encoding="utf-8") as f:
            DICTS = json.load(f)
    return DICTS





class TestHelpers:
    def test_strip_quoted_reply(self):
        body = "Hello!\n\nOn Monday, March 1, 2026 Nomerqm wrote:\n> old text\n> more old"
        result = _strip_quoted_reply(body)
        assert "Hello!" in result
        assert "old text" not in result

    def test_strip_forwarded_message(self):
        body = "FYI see below\n\n---------- Forwarded message ----------\nFrom: someone"
        result = _strip_quoted_reply(body)
        assert "FYI" in result
        assert "From: someone" not in result

    def test_tokenize(self):
        assert _tokenize("Hello, World! How are you?") == ["hello", "world", "how", "are", "you"]





class TestFormalityScore:
    def test_dear_greeting_is_formal(self):
        emails = _make_person_emails(
            "test@x.example",
            ["Dear Mr. Smith,\n\nPlease find attached the document.\n\nBest regards,\nJohn"],
        )
        result = extract_formality_score(emails, _get_dicts())
        assert "test@x.example" in result
        score, count = result["test@x.example"]
        assert score <= 0.3, f"Dear + Best regards should be formal, got {score}"

    def test_ciao_greeting_is_informal(self):
        emails = _make_person_emails(
            "test@x.example", ["Ciao!\n\nCi vediamo domani ok?\n\nA presto"]
        )
        result = extract_formality_score(emails, _get_dicts())
        score, _ = result["test@x.example"]
        assert score > 0.5, f"Ciao + A presto should be informal, got {score}"

    def test_no_greeting_scores_high(self):
        emails = _make_person_emails(
            "test@x.example", ["Here is the file you requested. Let me know if questions."]
        )
        result = extract_formality_score(emails, _get_dicts())
        score, _ = result["test@x.example"]
        assert score > 0.4, f"No greeting should score moderately high, got {score}"

    def test_multiple_emails_averaged(self):
        emails = _make_person_emails(
            "test@x.example",
            [
                "Dear Sir,\n\nPlease find the attached report for your review.\n\nBest regards,\nJohn",
                "Ciao!\n\nSentiamoci domani!\n\nA presto",
            ],
        )
        result = extract_formality_score(emails, _get_dicts())
        score, count = result["test@x.example"]
        assert count == 2
        assert 0.2 < score < 0.8, "Average of formal + informal should be moderate"

    def test_empty_body_skipped(self):
        emails = _make_person_emails("test@x.example", ["short"])
        result = extract_formality_score(emails, _get_dicts())
        assert "test@x.example" not in result


class TestFormalityTrend:
    def test_deepening_relationship(self):
        now = pd.Timestamp.now(tz="UTC")
        recent_date = (now - pd.Timedelta(days=30)).isoformat()
        older_date = (now - pd.Timedelta(days=120)).isoformat()

        emails = {"test@x.example": []}

        for _ in range(5):
            emails["test@x.example"].append(
                {
                    "body": "Dear Sir,\n\nPlease review the attached document at your earliest convenience.\n\nBest regards,\nTeam",
                    "subject": "Report",
                    "date": older_date,
                    "direction": "received",
                }
            )

        for _ in range(5):
            emails["test@x.example"].append(
                {
                    "body": "Ciao!\n\nTutto bene? Ci sentiamo domani per un caffe?\n\nA presto!",
                    "subject": "Caffe",
                    "date": recent_date,
                    "direction": "received",
                }
            )

        result = extract_formality_trend(emails, _get_dicts())
        assert "test@x.example" in result



        assert result["test@x.example"] > 0, "Should show increasing informality"

    def test_insufficient_data_excluded(self):
        now = pd.Timestamp.now(tz="UTC")
        emails = {
            "test@x.example": [
                {
                    "body": "Dear Sir,\n\nPlease see attached report.\n\nBest regards",
                    "subject": "x",
                    "date": (now - pd.Timedelta(days=30)).isoformat(),
                    "direction": "received",
                },
            ]
        }
        result = extract_formality_trend(emails, _get_dicts())
        assert "test@x.example" not in result


class TestSelfDisclosure:
    def test_english_patterns(self):
        emails = _make_person_emails(
            "test@x.example",
            ["I feel like this project is going well. Personally, I think we should continue."],
        )
        result = extract_self_disclosure_count(emails, dicts=_get_dicts())
        count, _ = result["test@x.example"]
        assert count >= 2, f"Should detect 'I feel' and 'personally', got {count}"

    def test_italian_patterns(self):
        emails = _make_person_emails(
            "test@x.example", ["Ti dico la verita, tra noi, sono preoccupato per il progetto."]
        )
        result = extract_self_disclosure_count(emails, dicts=_get_dicts())
        count, _ = result["test@x.example"]
        assert count >= 2, (
            f"Should detect 'ti dico' and 'tra noi' and 'sono preoccupato', got {count}"
        )

    def test_no_disclosure_zero(self):
        emails = _make_person_emails(
            "test@x.example", ["Please find attached the invoice for March 2026."]
        )
        result = extract_self_disclosure_count(emails, dicts=_get_dicts())

        if "test@x.example" in result:
            count, _ = result["test@x.example"]
            assert count == 0


class TestEmotionalDensity:
    def test_emotional_email(self):
        emails = _make_person_emails(
            "test@x.example",
            [
                "I am so happy and excited about this amazing opportunity! It's fantastic and wonderful!"
            ],
        )
        result = extract_emotional_word_density(emails, dicts=_get_dicts())
        density, _ = result["test@x.example"]
        assert density > 0.1, f"Highly emotional text should have high density, got {density}"

    def test_neutral_email(self):
        emails = _make_person_emails(
            "test@x.example",
            ["The report has been submitted to the accounting department for processing."],
        )
        result = extract_emotional_word_density(emails, dicts=_get_dicts())
        if "test@x.example" in result:
            density, _ = result["test@x.example"]
            assert density < 0.05, f"Neutral text should have low density, got {density}"


class TestInclusivePronounRatio:
    def test_we_dominated_text(self):
        emails = _make_person_emails(
            "test@x.example",
            [
                "We should discuss our plans. Our team has been working hard and we are proud of ourselves."
            ],
        )
        result = extract_inclusive_pronoun_ratio(emails, dicts=_get_dicts())
        ratio, _ = result["test@x.example"]
        assert ratio > 0.5, f"We/our dominated text should have ratio > 0.5, got {ratio}"

    def test_i_dominated_text(self):
        emails = _make_person_emails(
            "test@x.example",
            ["I need you to send me your report. I will review my notes and let you know."],
        )
        result = extract_inclusive_pronoun_ratio(emails, dicts=_get_dicts())
        ratio, _ = result["test@x.example"]
        assert ratio < 0.2, f"I/you dominated text should have ratio < 0.2, got {ratio}"


class TestHumorMarkers:
    def test_haha_counted(self):
        emails = _make_person_emails(
            "test@x.example", ["That was so funny haha! You always make me laugh ahah"]
        )
        result = extract_humor_markers(emails, dicts=_get_dicts())
        density, count = result["test@x.example"]
        assert density >= 2.0, f"Should count haha + ahah, got density {density}"

    def test_emoji_counted(self):
        emails = _make_person_emails("test@x.example", ["That's hilarious \U0001f602\U0001f923"])
        result = extract_humor_markers(emails, dicts=_get_dicts())
        density, _ = result["test@x.example"]
        assert density >= 1.0, f"Should count humor emoji, got density {density}"

    def test_no_humor_excluded(self):
        emails = _make_person_emails(
            "test@x.example",
            ["Please review the attached quarterly report and provide your feedback."],
        )
        result = extract_humor_markers(emails, dicts=_get_dicts())
        assert "test@x.example" not in result





class TestLinguisticStyleMatching:
    def test_similar_style_high_score(self):

        common_text = "The report is very good and we should continue with this approach."
        emails = _make_person_emails(
            "test@x.example",
            [common_text] * 6,
            [common_text] * 6,
        )
        result = extract_linguistic_style_matching(emails, _get_dicts())
        lsm, _ = result["test@x.example"]
        assert lsm > 0.8, f"Identical texts should have high LSM, got {lsm}"

    def test_different_style_lower_score(self):

        formal = "The committee has determined that the proposed modifications are not acceptable."
        informal = "yo yo yo what up bro!! lol that was crazy man!!"
        emails = _make_person_emails(
            "test@x.example",
            [formal] * 6,
            [informal] * 6,
        )
        result = extract_linguistic_style_matching(emails, _get_dicts())
        lsm, _ = result["test@x.example"]
        assert lsm < 0.9, f"Different styles should have lower LSM, got {lsm}"

    def test_insufficient_emails_excluded(self):
        emails = _make_person_emails(
            "test@x.example",
            ["Hello from the other side."] * 3,
            ["Hi there, how are you doing today?"] * 2,
        )
        result = extract_linguistic_style_matching(emails, _get_dicts())
        assert "test@x.example" not in result, "Should require >= 5 emails each direction"


class TestTopicCoherence:
    def test_focused_topics_high_coherence(self):
        emails = {
            "test@x.example": [
                {
                    "body": "x",
                    "subject": "Q1 Budget Review",
                    "date": "2026-01-01",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Re: Q1 Budget Review",
                    "date": "2026-01-02",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Fwd: Q1 Budget Review update",
                    "date": "2026-01-03",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Budget Review Q2",
                    "date": "2026-01-04",
                    "direction": "received",
                },
            ]
        }
        result = extract_topic_coherence(emails)
        assert "test@x.example" in result
        assert result["test@x.example"] > 0.5, "Focused topics should have high coherence"

    def test_scattered_topics_low_coherence(self):
        emails = {
            "test@x.example": [
                {
                    "body": "x",
                    "subject": "Budget Review",
                    "date": "2026-01-01",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Team Vacation Plan",
                    "date": "2026-01-02",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Server Migration",
                    "date": "2026-01-03",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Marketing Campaign",
                    "date": "2026-01-04",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Legal Contract",
                    "date": "2026-01-05",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Product Launch",
                    "date": "2026-01-06",
                    "direction": "received",
                },
            ]
        }
        result = extract_topic_coherence(emails)
        assert result["test@x.example"] < 0.7, "Scattered topics should have lower coherence"

    def test_re_fwd_stripped(self):
        emails = {
            "test@x.example": [
                {
                    "body": "x",
                    "subject": "Project Alpha",
                    "date": "2026-01-01",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Re: Project Alpha",
                    "date": "2026-01-02",
                    "direction": "received",
                },
                {
                    "body": "x",
                    "subject": "Fwd: Project Alpha",
                    "date": "2026-01-03",
                    "direction": "received",
                },
            ]
        }
        result = extract_topic_coherence(emails)

        assert result["test@x.example"] > 0.8, "Re/Fwd should be stripped, giving 1 cluster"










def _make_transcript(segments, duration_sec=600):
    return {
        "source": "test",
        "meeting_id": "test-meeting",
        "title": "Test Meeting",
        "segments": segments,
        "duration_sec": duration_sec,
    }


class TestTurnTakingBalance:
    def test_balanced_meeting(self):
        segs = []
        for i in range(20):
            speaker = "Titolare Esempio" if i % 2 == 0 else "Nomerqm Doe"
            segs.append({"speaker": speaker, "text": "word " * 10, "start_sec": i * 30})
        t = _make_transcript(segs)
        result = extract_turn_taking_balance([t])
        assert "Nomerqm Doe" in result
        balance, count = result["Nomerqm Doe"]
        assert balance > 0.9, f"50/50 should be near 1.0, got {balance}"

    def test_one_sided_meeting(self):
        segs = [{"speaker": "Titolare Esempio", "text": "word " * 100, "start_sec": 0}]
        segs.append({"speaker": "Nomerqm Doe", "text": "word " * 10, "start_sec": 60})
        t = _make_transcript(segs)
        result = extract_turn_taking_balance([t])
        balance, _ = result["Nomerqm Doe"]
        assert balance < 0.5, f"90/10 should have low balance, got {balance}"


class TestMeetingWarmth:
    def test_warmth_detected(self):
        segs = [
            {
                "speaker": "Titolare Esempio",
                "text": "Ciao! Come stai? Tutto bene?",
                "start_sec": 0,
            },
            {
                "speaker": "Nomerqm Doe",
                "text": "Bene grazie! Come va la famiglia?",
                "start_sec": 30,
            },
            {
                "speaker": "Titolare Esempio",
                "text": "Ok parliamo di business",
                "start_sec": 200,
            },
        ]
        t = _make_transcript(segs)
        result = extract_meeting_warmth([t], dicts=_get_dicts())
        assert "Nomerqm Doe" in result
        warmth, _ = result["Nomerqm Doe"]
        assert warmth > 0.3, f"'Come stai' + 'tutto bene' should trigger warmth, got {warmth}"

    def test_cold_start_no_warmth(self):
        segs = [
            {
                "speaker": "Titolare Esempio",
                "text": "Let us start with the agenda for today.",
                "start_sec": 0,
            },
            {
                "speaker": "Nomerqm Doe",
                "text": "Sure, item one is the budget review.",
                "start_sec": 30,
            },
        ]
        t = _make_transcript(segs)
        result = extract_meeting_warmth([t], dicts=_get_dicts())
        if "Nomerqm Doe" in result:
            warmth, _ = result["Nomerqm Doe"]
            assert warmth < 0.2, f"Cold start should have low warmth, got {warmth}"





class TestPersonalTopicInMeeting:
    def test_family_discussion_detected(self):
        segs = [
            {"speaker": "Titolare Esempio", "text": "Come sta la famiglia?", "start_sec": 0},
            {
                "speaker": "Nomerqm Doe",
                "text": "Bene! Mia tizio e i figli stanno bene.",
                "start_sec": 10,
            },
            {
                "speaker": "Titolare Esempio",
                "text": "Che bello! E le vacanze?",
                "start_sec": 20,
            },
            {
                "speaker": "Nomerqm Doe",
                "text": "Siamo andati in vacanza a luglio.",
                "start_sec": 30,
            },
            {
                "speaker": "Titolare Esempio",
                "text": "Fantastico! Anche noi vorremmo andare.",
                "start_sec": 40,
            },
            {"speaker": "Nomerqm Doe", "text": "Poi parliamo di lavoro.", "start_sec": 50},
            {
                "speaker": "Titolare Esempio",
                "text": "Si, il progetto va bene.",
                "start_sec": 60,
            },
        ]
        t = _make_transcript(segs)
        result = extract_personal_topic_in_meeting([t])
        assert "Nomerqm Doe" in result
        ratio, _ = result["Nomerqm Doe"]
        assert ratio > 0.3, f"Family/vacation discussion should give ratio > 0.3, got {ratio}"





class TestIntegration:
    def test_orchestrator_returns_dict(self, tmp_path):
        ""

        df = pd.DataFrame(
            {
                "from_addr": ["test@example.com"] * 3,
                "to_addr": ["persona.n1@esempio.example"] * 3,
                "date": ["2026-03-01"] * 3,
                "body_text": [
                    "Dear Sir,\n\nPlease find attached the report.\n\nBest regards",
                    "Ciao! Come stai? Ti dico una cosa, sono preoccupato per il progetto.",
                    "We should discuss our plans. I feel this is very important personally.",
                ],
                "subject": ["Report", "Chat", "Plans"],
            }
        )
        pq_path = tmp_path / "filtered-messages.parquet"
        df.to_parquet(pq_path)

        result = extract_content_quality_signals(emails_dir=tmp_path)
        assert isinstance(result, dict)

        if result:
            pid = next(iter(result))
            signals = result[pid]
            assert isinstance(signals, dict)

            expected_keys = {"formality_score", "self_disclosure_count", "emotional_word_density"}
            assert expected_keys & set(signals.keys()), (
                f"Expected some content signals, got {signals.keys()}"
            )

    def test_empty_data_no_crash(self, tmp_path, monkeypatch):
        ""
        monkeypatch.setattr("rq_content_quality.DATA_ROOT", tmp_path)
        result = extract_content_quality_signals(emails_dir=tmp_path)
        assert isinstance(result, dict)
        assert len(result) == 0
