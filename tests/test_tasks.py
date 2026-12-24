""



from datetime import date

from conftest import xs_tasks




def test_score_inner_overdue_calendar_is_high():
    ""
    task = {
        "type": "calendar_prep",
        "person_email": "inner@test-com.example",
        "urgency": "overdue",
        "deadline": "2026-02-14",
        "person_tier": "inner",
    }
    tier_map = {"inner@test-com.example": "inner"}
    score = xs_tasks.score_task(task, [task], tier_map, date(2026, 2, 15))

    assert score >= 80


def test_score_unknown_no_deadline_is_low():
    ""
    task = {
        "type": "entity_review",
        "person_email": "",
        "urgency": ">7gg",
        "deadline": "",
        "person_tier": "unknown",
    }
    score = xs_tasks.score_task(task, [task], {}, date(2026, 2, 15))

    assert score <= 25


def test_multi_source_bonus():
    ""
    email = "multi@test-com.example"
    tasks = [
        {
            "type": "email_reply",
            "person_email": email,
            "urgency": "1-2gg",
            "deadline": "",
            "person_tier": "active",
        },
        {
            "type": "slack_thread",
            "person_email": email,
            "urgency": "1-2gg",
            "deadline": "",
            "person_tier": "active",
        },
        {
            "type": "action_item",
            "person_email": email,
            "urgency": "1-2gg",
            "deadline": "",
            "person_tier": "active",
        },
    ]
    multi_score = xs_tasks.compute_multi_source_score(tasks[0], tasks)
    assert multi_score == 15


def test_multi_source_single():
    ""
    task = {"person_email": "single@test-com.example"}
    assert xs_tasks.compute_multi_source_score(task, [task]) == 8


def test_multi_source_two():
    ""
    email = "duo@test-com.example"
    tasks = [{"person_email": email}, {"person_email": email}]
    assert xs_tasks.compute_multi_source_score(tasks[0], tasks) == 12





def test_urgency_overdue():
    assert xs_tasks.compute_urgency_score("overdue") == 20


def test_urgency_today():
    assert xs_tasks.compute_urgency_score("today") == 18


def test_urgency_week():
    assert xs_tasks.compute_urgency_score("3-7gg") == 10





def test_deadline_overdue():
    assert xs_tasks.compute_deadline_score("2026-02-14", date(2026, 2, 15)) == 20


def test_deadline_tomorrow():
    assert xs_tasks.compute_deadline_score("2026-02-16", date(2026, 2, 15)) == 18


def test_deadline_none():
    assert xs_tasks.compute_deadline_score("", date(2026, 2, 15)) == 0


def test_deadline_far():
    assert xs_tasks.compute_deadline_score("2026-03-15", date(2026, 2, 15)) == 5





def test_eisenhower_q1():
    ""
    q = xs_tasks.classify_eisenhower(75, "2026-02-16", date(2026, 2, 15))
    assert q == "Q1"


def test_eisenhower_q2():
    ""
    q = xs_tasks.classify_eisenhower(60, "", date(2026, 2, 15))
    assert q == "Q2"


def test_eisenhower_q3():
    ""
    q = xs_tasks.classify_eisenhower(30, "2026-02-16", date(2026, 2, 15))
    assert q == "Q3"


def test_eisenhower_q4():
    ""
    q = xs_tasks.classify_eisenhower(20, "", date(2026, 2, 15))
    assert q == "Q4"


def test_eisenhower_q1_today():
    ""
    q = xs_tasks.classify_eisenhower(55, "2026-02-15", date(2026, 2, 15))
    assert q == "Q1"


def test_eisenhower_q2_far_deadline():
    ""
    q = xs_tasks.classify_eisenhower(80, "2026-03-01", date(2026, 2, 15))
    assert q == "Q2"





def test_budget_total_cap():
    ""
    tasks = []
    for i in range(30):
        tasks.append(
            {
                "quadrant": ["Q1", "Q2", "Q3", "Q4"][i % 4],
                "priority_score": 90 - i,
            }
        )
    budgeted, overflow = xs_tasks.apply_budget(tasks)
    assert len(budgeted) <= 15


def test_budget_per_quadrant():
    ""
    tasks = [{"quadrant": "Q1", "priority_score": 90 - i} for i in range(10)]
    budgeted, overflow = xs_tasks.apply_budget(tasks)
    q1_count = len([t for t in budgeted if t["quadrant"] == "Q1"])
    assert q1_count <= 3


def test_budget_empty():
    ""
    budgeted, overflow = xs_tasks.apply_budget([])
    assert budgeted == []
    assert overflow == []





def test_dedup_removes_duplicates():
    ""
    tasks = [
        {"external_id": "abc123", "title": "First"},
        {"external_id": "abc123", "title": "Duplicate"},
        {"external_id": "def456", "title": "Different"},
    ]
    result = xs_tasks.dedup_tasks(tasks)
    assert len(result) == 2
    assert result[0]["title"] == "First"


def test_dedup_no_external_id():
    ""
    tasks = [
        {"external_id": "", "title": "A"},
        {"external_id": "", "title": "B"},
    ]
    result = xs_tasks.dedup_tasks(tasks)
    assert len(result) == 2





def test_tier_lookup_known():
    ""
    tier_map = {"known@test-com.example": "inner"}
    task = {
        "type": "email_reply",
        "person_email": "known@test-com.example",
        "urgency": "today",
        "deadline": "",
        "person_tier": "unknown",
    }
    xs_tasks.score_task(task, [task], tier_map, date(2026, 2, 15))
    assert task["person_tier"] == "inner"


def test_tier_lookup_unknown():
    ""
    task = {
        "type": "email_reply",
        "person_email": "nobody@test-com.example",
        "urgency": "today",
        "deadline": "",
        "person_tier": "unknown",
    }
    xs_tasks.score_task(task, [task], {}, date(2026, 2, 15))
    assert task["person_tier"] == "unknown"





def test_external_id_deterministic():
    ""
    a = xs_tasks._make_external_id("email_reply", "thread-123")
    b = xs_tasks._make_external_id("email_reply", "thread-123")
    assert a == b


def test_external_id_different():
    ""
    a = xs_tasks._make_external_id("email_reply", "thread-123")
    b = xs_tasks._make_external_id("email_reply", "thread-456")
    assert a != b
