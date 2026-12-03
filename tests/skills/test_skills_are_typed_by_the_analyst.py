"""A procedure never has Claude run another skill (ADR-0005).

Every skill is `disable-model-invocation: true`, so the Skill tool refuses it, and a
procedure that says "run `/x`" stops the agent. Outside `/analysis-auto`, whose
invocation covers the skills it drives, the analyst types the command. Found on real
data in Epic 38 (finding 2, #371).
"""

import re
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / "skills"

# "run `/x`" said to the agent; "to run `/x`" and "the analyst runs `/x`" are
# what the analyst types, and pass.
AGENT_RUNS = re.compile(
    r"(?<!to )(?<!analyst )\b(?:[Rr]uns?|[Ii]nvokes?|[Ss]tarts?|[Cc]alls?|[Ee]xecutes?) `/[a-z]"
)


def _procedures() -> list[Path]:
    return sorted(
        p
        for p in SKILLS.rglob("*.md")
        if "analysis-auto" not in p.relative_to(SKILLS).parts
    )


def test_the_procedures_are_found() -> None:
    names = {p.relative_to(SKILLS).as_posix() for p in _procedures()}
    assert "analysis-reflection/references/design-reflection.md" in names
    assert not any(n.startswith("analysis-auto/") for n in names)


def test_no_procedure_has_claude_run_a_skill() -> None:
    found = [
        f"{p.relative_to(SKILLS)}:{n}: {line.strip()}"
        for p in _procedures()
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if AGENT_RUNS.search(line)
    ]
    assert found == []


def test_the_check_catches_an_agent_run_and_passes_the_analyst() -> None:
    assert AGENT_RUNS.search("→ run `/analysis-notebook {design_id}` in this session")
    assert not AGENT_RUNS.search(
        "ask the analyst to run `/analysis-review {design_id}`"
    )
    assert not AGENT_RUNS.search("the analyst runs `/tree-upload {theme_id}`")
