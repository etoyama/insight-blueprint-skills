"""The words of the declaration of the invariants (Epic 41, Story 41.11, ADR-0101).

The analysis note (its method section), the check before a hand-over and a fix
of the scope that a self-check made say the keys of ``DECLARED_KEYS`` and their
values in these words, so no two of them say a declaration differently. A leaf:
it reads the model and nothing of the plugin.
"""

from __future__ import annotations

import json
from typing import TypeGuard

from insight_blueprint.models.design import DECLARED_KEYS, DataScope

DECLARED_WORDS = {
    "grain_keys": "粒度のキー",
    "denominator_count": "分母の期待件数",
    "period_column": "期間の列",
    "period_start": "期間の始め",
    "period_end": "期間の終わり",
    "ranges": "値域",
    "max_dropped_share": "落としてよい行の割合の上限",
}
DECLARED_LABEL = "数の確かめに使う値"
# A cell of a table says a missing value so, without a full stop: every row of
# the check before a hand-over and the fixes of the re-read before sending. The
# line of the analysis note is a sentence and keeps its full stop.
NOT_WRITTEN = "書かれていない"
NOT_DECLARED = f"{DECLARED_LABEL}: {NOT_WRITTEN}。"
# A key the scope keeps but the machine does not read (ADR-0101 2): spelt
# wrongly, a sentence such as ``period``, or one a newer plugin knows.
_UNREAD_LABEL = "数の確かめに使わないキー"


def _number(value: int | float) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value:,}" if isinstance(value, int) else str(value)


def _percent(share: int | float) -> str:
    # Rounded only to drop the tail binary floats leave (0.07 * 100).
    return f"{_number(round(share * 100, 10))}%"


def _is_number(value: object) -> TypeGuard[int | float]:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _range(column: str, bounds: object) -> str | None:
    if not isinstance(bounds, dict):
        return None
    ends = [
        f"{_number(bounds[end])} {word}"
        for end, word in (("min", "以上"), ("max", "以下"))
        if _is_number(bounds.get(end))
    ]
    return f"{column} は {' '.join(ends)}" if ends else None


def _said(key: str, value: object) -> str | None:
    """*value* of *key* in words, or None when it is not in the shape of the key."""
    if key == "grain_keys" and isinstance(value, list):
        return "、".join(str(v) for v in value)
    if key == "denominator_count" and isinstance(value, dict):
        expected, tolerance = value.get("expected"), value.get("tolerance")
        if _is_number(expected) and _is_number(tolerance):
            return f"{_number(expected)}件（許容幅 ±{_percent(tolerance)}）"
        return None
    if key in ("period_start", "period_end") and isinstance(value, str):
        return f"{value}（この日を含む）"
    if key == "period_column" and isinstance(value, str):
        return value
    if key == "ranges" and isinstance(value, dict):
        ranges = [_range(str(c), b) for c, b in value.items()]
        return None if None in ranges or not ranges else "、".join(map(str, ranges))
    if key == "max_dropped_share" and _is_number(value):
        return _percent(value)
    return None


def declared_value(key: str, value: object) -> str:
    """The value of a declared *key* as the record writes it (JSON), in words.

    A value in a shape the key does not take, as a record written by hand may
    hold, is said as written rather than dropped.
    """
    said = _said(key, value)
    if said is not None:
        return said
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _declares(scope: DataScope) -> bool:
    """Whether *scope* declares at least one key the machine reads."""
    return any(getattr(scope, key) is not None for key in DECLARED_KEYS)


def _lines(scope: DataScope) -> tuple[str, ...]:
    """Each declared key of *scope* on a line, then the keys it keeps unread.

    No line for a scope that declares nothing and keeps no other key: the
    caller says it is not written, in its own place's way.
    """
    written = scope.model_dump(mode="json")
    lines = [
        f"{DECLARED_WORDS[key]}: {declared_value(key, written[key])}"
        for key in DECLARED_KEYS
        if key in written
    ]
    unread = list(scope.model_extra or {})
    if unread:
        lines.append(f"{_UNREAD_LABEL}: {'、'.join(unread)}")
    return tuple(lines)


def declaration(scope: DataScope) -> tuple[str, ...]:
    """What the note and the check before a hand-over show of *scope*: the one rule.

    The declared keys; with none, that none is declared, then the keys kept
    unread, so a key spelt wrongly is seen. Empty when the scope declares
    nothing and keeps no other key: each place says that in its own way (the
    note by ``NOT_DECLARED``, the check by the word of an empty row).
    """
    lines = _lines(scope)
    return lines if _declares(scope) or not lines else (NOT_DECLARED, *lines)
