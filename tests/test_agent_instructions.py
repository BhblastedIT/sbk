"""The repo instructions reach every coding agent from one file, AGENTS.md, with nothing to install.

Claude Code reads CLAUDE.md, which imports AGENTS.md; Gemini CLI reads GEMINI.md, which imports it too; Codex,
Antigravity and Grok read AGENTS.md by name. Skills are in .claude/skills, and .agents/skills links there for Codex,
Gemini CLI and Antigravity. Nothing here reads or writes outside the repo.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

ROOT = Path(os.environ.get("AGENT_INSTRUCTIONS_ROOT") or Path(__file__).resolve().parents[1])

#: Antigravity cuts a rule file at 24,000 bytes; Codex stops at 32,768 bytes of project files
LIMIT_BYTES = 24_000
IMPORT_LINE = "@AGENTS.md"
#: names some agent reads as project instructions, besides the three files above
OTHER_NAMES = (
    "AGENT.md",
    "AGENTS.override.md",
    ".agents/AGENTS.md",
    ".agents/GEMINI.md",
    ".agents/rules",
)


def _text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_agents_md_is_the_one_file():
    p = ROOT / "AGENTS.md"
    assert p.is_file() and not p.is_symlink()
    assert len(p.read_bytes()) <= LIMIT_BYTES
    assert "## Every agent reads this file" in _text("AGENTS.md")


def test_claude_md_and_gemini_md_only_import_it():
    for name in ("CLAUDE.md", "GEMINI.md"):
        p = ROOT / name
        assert p.is_file() and not p.is_symlink(), name
        assert _text(name).strip() == IMPORT_LINE, name


def test_no_other_instruction_file():
    names = {p.name for p in ROOT.iterdir()}
    found = [n for n in OTHER_NAMES if (ROOT / n).exists() or n in names]
    assert found == []


def _outside_code(text: str):
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            yield re.sub(r"`[^`]*`", "", line)


def test_agents_md_has_no_import():
    # Claude Code and Gemini CLI would expand an @path import, Codex, Antigravity and Grok would not
    hits = [
        ln for ln in _outside_code(_text("AGENTS.md")) if re.search(r"(^|\s)@[\w./-]+\.md\b", ln)
    ]
    assert hits == []


def test_skills_reach_the_other_agents():
    link = ROOT / ".agents" / "skills"
    assert link.is_symlink() and os.readlink(link) == "../.claude/skills"
    assert link.resolve() == (ROOT / ".claude" / "skills").resolve()
    skills = sorted(p for p in (ROOT / ".claude" / "skills").iterdir() if p.is_dir())
    assert skills
    for s in skills:
        head = (s / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
        assert re.search(r"^name:\s*\S", head, re.M), s.name
        assert re.search(r"^description:\s*\S", head, re.M), s.name


if __name__ == "__main__":
    red = 0
    for name, f in sorted(globals().items()):
        if name.startswith("test_") and callable(f):
            try:
                f()
                print(f"ok    {name}")
            except AssertionError as e:
                red += 1
                print(f"RED   {name}  {e}")
    raise SystemExit(1 if red else 0)
