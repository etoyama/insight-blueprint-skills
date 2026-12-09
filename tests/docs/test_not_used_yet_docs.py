"""The canonical docs name the stage of an analysis not used yet (Story 38.3).

US-3 AC 4: every reader says the stage in the same word, so the glossary, the
architecture and the trial's guide hold it where they hold the other stages.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.analysis_stage import AnalysisStage
from skills._shared.tree_words import NOT_USED_REASON, STAGE_WORDS
from tests.docs.test_canonical_docs import words
from tests.skills._markdown import table_rows

REPO_ROOT = Path(__file__).resolve().parents[2]
GLOSSARY = (REPO_ROOT / "docs/UBIQUITOUS_LANGUAGE.md").read_text("utf-8")
ARCHITECTURE = (REPO_ROOT / "docs/ARCHITECTURE.md").read_text("utf-8")
ADR = "ADR-0080"


def _term(name: str) -> dict[str, str]:
    return next(r for r in words.terms_rows(GLOSSARY) if r[words.TERM] == name)


def _shown() -> dict[str, str]:
    rows = table_rows(words.section(GLOSSARY, "Words shown to the analyst"))[2:]
    return {r[0]: r[1] for r in rows}


class TestTheGlossary:
    @pytest.mark.parametrize("stage", list(AnalysisStage))
    def test_the_word_shown_for_every_stage_is_the_word_of_the_page(
        self, stage: AnalysisStage
    ) -> None:
        shown = [
            word
            for inner, word in _shown().items()
            if inner.startswith("分析の段階: ") and f"（`{stage.value}`）" in inner
        ]
        assert shown == [STAGE_WORDS[stage][0]]

    def test_the_phrases_of_the_page_are_in_the_table_of_phrases(self) -> None:
        shown = _shown()
        word, said = STAGE_WORDS[AnalysisStage.not_used_yet]
        stage_row = shown["ページの分析の段階の言葉と、言葉の説明: まだ使わない"]
        assert word in stage_row and said in stage_row
        reason_row = shown["ページの分析設計のカードに添える、まだ使わない理由"]
        assert reason_row.startswith(f"{NOT_USED_REASON}: ")
        note_row = shown["分析ノートの、状態の下の行: まだ使わない"]
        assert note_row.startswith(f"段階: {word}（")

    def test_the_word_of_the_page_does_not_narrow_the_answer_to_the_subject(
        self,
    ) -> None:
        """ADR-0080 1: the choice holds back the sentences of lower questions too."""
        assert "主題" not in STAGE_WORDS[AnalysisStage.not_used_yet][1]

    def test_the_reason_is_a_term_with_its_mark_and_its_command(self) -> None:
        row = _term("まだ使わない理由")
        assert row["コード上の名前"] == "`not_used_yet`、`not-used-yet`、`NotUsed`"
        assert ADR in row["初出"]
        assert row["使わない言い換え"] == "見送った"
        assert row["分析者に見せる言葉"] == NOT_USED_REASON

    def test_the_stage_term_counts_seven_stages(self) -> None:
        definition = _term("分析の段階")["定義"]
        assert "まだ使わない（`not_used_yet`）" in definition
        assert "の7つ" in definition

    def test_the_reading_holds_the_reason(self) -> None:
        assert "まだ使わない理由" in _term("段階の読み取り")["定義"]

    @pytest.mark.parametrize("term", ["巡回の現在地", "進捗"])
    def test_the_walk_and_the_progress_say_how_they_count_it(self, term: str) -> None:
        assert "まだ使わない分析" in _term(term)["定義"]


class TestTheArchitecture:
    def test_the_reading_is_drawn_with_the_reason(self) -> None:
        assert "        stop_reason\n        not_used\n" in ARCHITECTURE

    def test_the_walk_does_not_wait_for_it(self) -> None:
        assert "まだ使わない分析も、巡回を待たせない" in ARCHITECTURE


def test_the_trial_guide_lists_the_word_among_the_stages_of_the_page() -> None:
    guide = (REPO_ROOT / "docs/HANDOFF_TRIAL.md").read_text("utf-8")
    listed = guide.split("分析の段階（", 1)[1].split("）が1つのページに", 1)[0]
    assert listed.replace("\n", "") == "、".join(w for w, _ in STAGE_WORDS.values())
