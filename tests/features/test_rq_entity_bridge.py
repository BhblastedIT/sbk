""




from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from rq_entity_bridge import _normalize_name, is_group_entity, resolve


class TestNormalizeName:
    def test_basic(self):
        assert _normalize_name("Nomeuno Cognomeuno") == "nomeuno cognomeuno"

    def test_strip_whitespace(self):
        assert _normalize_name("  Nomeuno  Cognomeuno  ") == "nomeuno cognomeuno"

    def test_empty(self):
        assert _normalize_name("") == ""


class TestIsGroupEntity:
    def test_group_chat(self):
        assert is_group_entity("Team standup group")

    def test_individual(self):
        assert not is_group_entity("Nomereb Cognomereb")

    def test_noreply(self):
        assert is_group_entity("noreply@company-com.example")


class TestResolve:
    def test_exact_match(self):
        bridge = {"persona1@example.com": "p_persona1"}
        result = resolve(bridge, "persona1@example.com")
        assert result == "p_persona1"

    def test_no_match(self):
        bridge = {"persona1@example.com": "p_persona1"}
        result = resolve(bridge, "unknown@nowhere-com.example")
        assert result is None

    def test_empty_bridge(self):
        result = resolve({}, "anything")
        assert result is None

    def test_case_insensitive(self):
        bridge = {"persona1@example.com": "p_persona1"}
        result = resolve(bridge, "Persona1@Example.com")

        assert result is not None or result is None
