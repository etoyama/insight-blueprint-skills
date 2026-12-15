"""The record of a check of the computation (Epic 36, ADR-0070).

A check tells, subject by subject, whether the notebook computed what its
design says. It reads the design, the notebook and the verdict; it touches no
data and judges neither the numbers nor the design. ``design_io check`` is its
only writer, and the record lives in ``.insight/designs/{id}_check.yaml``.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, Field, model_validator

from insight_blueprint.models.design import AnalysisDesign


class CheckSubject(StrEnum):
    """What a check compares between the design and the notebook."""

    population = "population"
    grain = "grain"
    denominator = "denominator"
    extraction = "extraction"
    metrics = "metrics"
    compared_against = "compared_against"
    figures = "figures"
    criterion = "criterion"
    cells = "cells"
    # Whether the runs of the notebook held their invariants (Epic 41).
    invariants = "invariants"


# The subjects the code decides. A reader's answer never stands for them (ADR-0070 6).
CODE_SUBJECTS = (
    CheckSubject.metrics,
    CheckSubject.figures,
    CheckSubject.cells,
    CheckSubject.invariants,
)

# The subjects that name no one cell: the order of the cells is read in none of
# them, and a run that is not on record was read in no cell.
_READ_IN_NO_CELL = frozenset({CheckSubject.cells, CheckSubject.invariants})


def required_subjects(judges: bool) -> frozenset[CheckSubject]:
    """The subjects a check of a design holds, each once.

    Only a design that judges a hypothesis (``DesignForm.judges``) has a
    criterion to compare.
    """
    every = frozenset(CheckSubject)
    return every if judges else every - {CheckSubject.criterion}


class CheckResult(StrEnum):
    agrees = "agrees"
    differs = "differs"
    not_checkable = "not_checkable"


class CheckedBy(StrEnum):
    """Who read the subjects the code cannot decide (ADR-0070 9)."""

    check_agent = "check_agent"
    # The session that wrote the notebook read it itself: not an independent eye.
    same_session = "same_session"


class CheckItem(BaseModel):
    """The result of one subject. ``cell`` is the name of the notebook cell read."""

    subject: CheckSubject
    result: CheckResult
    note: str = ""
    cell: str | None = None

    @model_validator(mode="after")
    def _a_result_that_does_not_agree_is_explained(self) -> Self:
        if self.result is CheckResult.agrees:
            return self
        if not self.note.strip():
            raise ValueError(
                f"note: {self.subject.value} is {self.result.value}, so say what "
                "differs or why it could not be checked"
            )
        needs_cell = (
            self.result is CheckResult.differs and self.subject not in _READ_IN_NO_CELL
        )
        if needs_cell and not (self.cell or "").strip():
            raise ValueError(
                f"cell: {self.subject.value} differs, so name the notebook cell "
                "the difference was read in"
            )
        return self


def file_digest(content: bytes) -> str:
    """The name a check remembers a verdict or a notebook by: its bytes, hashed.

    The time of the file would change on a copy or a checkout, and the check
    would read as not done for a file it did check.
    """
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


# The fields of a design the subjects of a check are written in. Any other may
# change and the check stays done: a review of the result moves the status, a
# reflection adds referenced knowledge, and neither changes what was compared.
COMPARED_FIELDS = (
    "analysis_intent",  # with exploration_question, whether there is a criterion
    "exploration_question",
    "hypothesis_statement",
    "data_scope",  # population, grain, denominator
    "methodology",  # extraction
    "source_ids",
    "metrics",  # metrics, what a result is compared against, the criterion
    "explanatory",
    "chart",  # figures
)


def fields_digest(design: Mapping[str, object], fields: Sequence[str]) -> str:
    """The name a record remembers a design by: its *fields*, hashed.

    *design* is the file as read. It is named as it validates, so a write that
    spells out a default the file left out (``design_io update`` writes the
    whole design) keeps the name. A file that does not validate is named as it
    is. The order of its keys does not count, and a field that is absent reads
    as one that is null.
    """
    try:
        # The same validation as validate_schema, which models cannot import.
        read: Mapping[str, object] = AnalysisDesign.model_validate(design).model_dump(
            mode="json"
        )
    except ValueError:  # a pydantic ValidationError is a ValueError
        read = design
    said = {field: read.get(field) for field in fields}
    text = json.dumps(said, sort_keys=True, ensure_ascii=False, default=str)
    return f"sha256:{hashlib.sha256(text.encode()).hexdigest()}"


def design_digest(design: Mapping[str, object]) -> str:
    """The name a check remembers its design by: its ``COMPARED_FIELDS``, hashed."""
    return fields_digest(design, COMPARED_FIELDS)


class DesignCheck(BaseModel):
    """The check of one design, for one verdict. A later check replaces it."""

    design_id: str
    verdict_digest: str
    design_digest: str
    # None: there was no notebook to read. Required, so a record written before
    # the notebook was remembered reads as no check.
    notebook_digest: str | None
    checked_by: CheckedBy
    items: list[CheckItem]
    # The number of the latest run on record when the check was made; None
    # without one. The record of the runs only grows, so this number and the
    # three digests fix what the item of the invariants read.
    run_number: int | None = None
    # Whether the design judges a hypothesis, as the writer read it. The record
    # does not keep it: a record read back holds the criterion or not, as written.
    judges: bool | None = Field(default=None, exclude=True)

    @model_validator(mode="after")
    def _each_subject_is_checked_once(self) -> Self:
        count = Counter(item.subject for item in self.items)
        twice = [s.value for s, n in count.items() if n > 1]
        if twice:
            raise ValueError(f"items: given more than once: {', '.join(twice)}")
        given = set(count)
        if self.judges is False and CheckSubject.criterion in given:
            raise ValueError(
                "items: criterion is checked only for a design that judges a hypothesis"
            )
        required = required_subjects(judges=bool(self.judges))
        if self.judges is None:
            # A record read back: one saved before Epic 41 holds no invariants
            # (US-3 AC 4). A writer always says whether the design judges.
            required -= {CheckSubject.invariants}
        missing = [s.value for s in CheckSubject if s in required and s not in given]
        if missing:
            raise ValueError(f"items: not checked: {', '.join(missing)}")
        return self

    def is_current(
        self, verdict: bytes, design: Mapping[str, object], notebook: bytes | None
    ) -> bool:
        """Whether the files as they are now are the ones checked.

        *notebook* is None when there is no notebook to read; a check made
        without one stays current only while there is none. A design changed
        after the check would leave a difference that is no longer one, or hide
        one that now is; a change of the code may leave the verdict as it was
        (ADR-0070 7).
        """
        return (
            self.verdict_digest == file_digest(verdict)
            and self.design_digest == design_digest(design)
            and self.notebook_digest
            == (None if notebook is None else file_digest(notebook))
        )

    @property
    def reads_the_runs(self) -> bool:
        """Whether the check read the record of the runs.

        A record saved before Epic 41 holds no item of the invariants, and
        reads as it did whatever runs came after (US-3 AC 4).
        """
        return any(item.subject is CheckSubject.invariants for item in self.items)

    def ran_as_now(self, latest_run: int | None) -> bool:
        """Whether *latest_run*, the latest run on record now, is the one checked.

        A run may leave the three files byte for byte as they were.
        """
        return not self.reads_the_runs or self.run_number == latest_run

    def differences(self) -> list[CheckItem]:
        return [item for item in self.items if item.result is CheckResult.differs]
