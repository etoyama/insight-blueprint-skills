"""The scan of what leaves the machine (Epic 41 US-4).

The scan looks for text in the shape of a credential, of personal data or of a
connection value, and for groups of a verdict measured on fewer observations
than ``SMALL_GROUP_BELOW``. It reads text only and changes nothing it reads.

A candidate keeps the place, the kind, the count and the first few characters:
never the value, so neither the chat nor a record can repeat it (US-4 AC 3).
The record of the runs keeps only the kind and the count (``scan_run``).

The command calls ``scan_run``, so this module imports neither ``design_run``
nor ``design_io``: the dependency runs one way.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import cast

from insight_blueprint.models.run import RunCapture, ScanCount, ScanKind
from skills._shared.notebook_files import Number, notebook_cells, verdict_metrics
from skills._shared.verdict_table import VerdictMetric

# A group measured on fewer observations than this is a small group. Five is the
# smallest line in common use for not publishing a cell of a table; the scan
# only lists, so a line set too low hides nothing the analyst would not see.
SMALL_GROUP_BELOW = 5


@dataclass(frozen=True)
class ScanCandidate:
    """One place the scan lists at the gate. Never stored (US-4 AC 5)."""

    kind: ScanKind
    place: str
    count: int
    masked: str | None  # the first few characters; a small group has none


def _individual_number(digits: str) -> bool:
    """Whether the last of the 12 digits is the check digit of the individual number."""
    body = [int(d) for d in reversed(digits[:11])]
    total = sum(p * (n + 1 if n <= 6 else n - 5) for n, p in enumerate(body, start=1))
    remainder = total % 11
    return int(digits[11]) == (0 if remainder <= 1 else 11 - remainder)


# Each shape is a pattern and an optional test of what it matched.
_Shape = tuple[re.Pattern[str], Callable[[str], bool] | None]

_SHAPES: Mapping[ScanKind, tuple[_Shape, ...]] = {
    ScanKind.secret: (
        (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), None),
        (re.compile(r"\bAIza[0-9A-Za-z_\-]{35}"), None),
        (re.compile(r"BEGIN (?:[A-Z]+ )*PRIVATE KEY"), None),
        (re.compile(r'"type"\s*:\s*"service_account"'), None),
        # A user and a password before the host of a connection string.
        (
            re.compile(r"(?<![A-Za-z0-9+.\-])[a-z][a-z0-9+.\-]*://[^\s/:@]+:[^\s/@]+@"),
            None,
        ),
    ),
    ScanKind.personal: (
        # Not right after a character of a user or a password: that is a host.
        (
            re.compile(
                r"(?<![\w.%+\-:])[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+"
                r"(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"
            ),
            None,
        ),
        (re.compile(r"(?<![\d.\-])0\d{1,4}-\d{1,4}-\d{4}(?![\d\-])"), None),
        (re.compile(r"\+81[- ]?\d{1,4}[- ]?\d{1,4}[- ]?\d{4}(?!\d)"), None),
        (
            re.compile(r"(?<![\d.\-])\d{4}-?\d{4}-?\d{4}(?![\d\-])"),
            lambda found: _individual_number(found.replace("-", "")),
        ),
    ),
    ScanKind.connection: (
        (re.compile(r"(?:/Users|/home)/[^/\s\"'<>]+/"), None),
        (re.compile(r"\b[A-Za-z]:\\Users\\[^\\\s\"'<>]+\\"), None),
        (
            re.compile(
                r"(?<![A-Za-z0-9\-.])[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*"
                r"\.(?:internal|corp|lan|intra|intranet|local)\b"
            ),
            None,
        ),
        (
            re.compile(
                r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))"
                r"\.\d{1,3}\.\d{1,3}(?![\d.])"
            ),
            None,
        ),
    ),
}

# What each kind is called at the gate: what the value is, never "認証情報".
_WORDS: Mapping[ScanKind, str] = {
    ScanKind.secret: "パスワードや API キーの形をした文字",
    ScanKind.personal: "メールアドレス・電話番号・個人番号の形をした文字",
    ScanKind.connection: "利用者名を含むパスや社内のホスト名",
    ScanKind.small_group: "人数の少ない群",
}


def _masked(value: str) -> str:
    # At most four characters, and at most a quarter of a short value.
    return value[: max(1, min(4, len(value) // 4))] + "…"


def _found(line: str) -> Iterator[tuple[ScanKind, str]]:
    for kind, shapes in _SHAPES.items():
        for pattern, accepts in shapes:
            for match in pattern.finditer(line):
                if accepts is None or accepts(match[0]):
                    yield kind, match[0]


def scan_lines(
    text: str, where: str, unescape: Callable[[str], str] = str
) -> list[ScanCandidate]:
    """The candidates of *text*, by line; *unescape* gives a line as the reader sees it."""
    candidates: list[ScanCandidate] = []
    for number, line in enumerate(text.split("\n"), start=1):
        seen = Counter((kind, _masked(value)) for kind, value in _found(unescape(line)))
        candidates += [
            ScanCandidate(kind, f"{where} の {number} 行目", count, masked)
            for (kind, masked), count in seen.items()
        ]
    return candidates


def _small_size(written: object) -> int | None:
    """The count a ``sample_size`` holds when it is under the line, else None."""
    try:
        size = Decimal(str(written))
    except InvalidOperation:
        return None
    # Compared as a Decimal first: int() of 1e999999999 would take minutes.
    if not size.is_finite() or not 0 <= size < SMALL_GROUP_BELOW:
        return None
    if size != size.to_integral_value():
        return None
    return int(size)


def _metric_place(position: int, name: str) -> str:
    """The metric as the place names it: by its name, unless the name holds a value.

    The name is held to the shapes of the text (``_found``), so a value the
    text would mask is never shown in full here.
    """
    if any(_found(name)):
        return f"の {position} 番目の指標"
    return f"の指標 {name}"


def _small(
    where: str, metrics: Iterable[tuple[str, Sequence[object]]]
) -> list[ScanCandidate]:
    """The small groups of *metrics*: every metric of the verdict, in its order.

    A metric and a row are counted from 1 in the order the verdict writes them;
    a metric without groups holds no sizes and still takes its number. The row
    is named by its number: a group's name can be a person's.
    """
    return [
        ScanCandidate(
            ScanKind.small_group,
            f"{where} {_metric_place(position, name)} の {row} 番目の群"
            f"（標本サイズ {size}）",
            1,
            None,
        )
        for position, (name, sizes) in enumerate(metrics, start=1)
        for row, size in enumerate(map(_small_size, sizes), start=1)
        if size is not None
    ]


def small_groups(where: str, metrics: Iterable[VerdictMetric]) -> list[ScanCandidate]:
    """The groups of *metrics* measured on fewer observations than ``SMALL_GROUP_BELOW``."""
    return _small(where, ((m.name, [g.sample_size for g in m.groups]) for m in metrics))


def counted(candidates: Iterable[ScanCandidate]) -> list[ScanCount]:
    """The count of each kind, in the order of ``ScanKind``; a kind not found is 0."""
    total = Counter[ScanKind]()
    for candidate in candidates:
        total[candidate.kind] += candidate.count
    return [ScanCount(kind=kind, count=total[kind]) for kind in ScanKind]


def shown(candidates: Iterable[ScanCandidate]) -> list[dict[str, object]]:
    """The candidates as the JSON of a command; ``text`` is the line of the gate."""
    return [
        {
            "kind": c.kind.value,
            "place": c.place,
            "count": c.count,
            "masked": c.masked,
            "text": f"{c.place}: {_WORDS[c.kind]} {c.count} 件"
            + ("" if c.masked is None else f"（先頭は {c.masked}）"),
        }
        for c in candidates
    ]


# A backslash before ASCII punctuation is an escape of Markdown (CommonMark).
_MARKDOWN_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")


def unescape_markdown(line: str) -> str:
    """*line* of Markdown as the reader sees it, without the escapes of the report."""
    return _MARKDOWN_ESCAPE.sub(r"\1", line)


def scan_sent(
    text: str,
    path: Path,
    base_dir: Path,
    designs: Mapping[str, Sequence[VerdictMetric]],
    *,
    unescape: Callable[[str], str] = str,
) -> list[dict[str, object]]:
    """The candidates of a file about to be sent, as the gate lists them (US-4 AC 1).

    *text* is what the command wrote to *path*; *designs* are the metrics of the
    designs the file holds, whose small groups are listed by design and row.
    The place of a line names the file from the project, as the analyst opens it.
    """
    where = Path(path).relative_to(Path(base_dir).parent).as_posix()
    found = scan_lines(text, where, unescape)
    for design_id, metrics in designs.items():
        found += small_groups(f"分析設計 {design_id}", metrics)
    return shown(found)


def _texts(value: object) -> Iterator[str]:
    """Every string in *value*, keys included; a number of the verdict is not text.

    A stack, not recursion: a verdict nested deeper than the recursion limit
    still parses, and the run must still be recorded.
    """
    pending: list[object] = [value]
    while pending:
        current = pending.pop()
        if isinstance(current, Number):
            continue
        if isinstance(current, str):
            yield current
        elif isinstance(current, Mapping):
            pairs = [part for pair in current.items() for part in pair]
            pending.extend(reversed(pairs))
        elif isinstance(current, list | tuple):
            pending.extend(reversed(current))


def _fits_names(value: object, count: int | None = None) -> bool:
    """Whether *value* is a list of *count* JSON scalars, as the note reads names."""
    if not isinstance(value, list) or not value:
        return False
    if count is not None and len(value) != count:
        return False
    return not any(name is None or isinstance(name, dict | list) for name in value)


def _verdict_groups(verdict: Mapping[str, object]) -> list[tuple[str, list[object]]]:
    """The sizes of the rows of each metric, read by the rule of the analysis note.

    ``design_note_read._groups`` shows no table when the metric has no axes or
    one row does not fit them; the record then counts no small group either.
    ``tests/test_scan.py`` holds the two readings to the same answer.
    """
    rows: list[tuple[str, list[object]]] = []
    for name, entry in verdict_metrics(dict(verdict)):
        by, groups = entry.get("by"), entry.get("groups")
        sizes: list[object] = []
        if _fits_names(by) and isinstance(groups, list) and groups:
            width = len(cast(list, by))
            if all(
                isinstance(g, dict) and _fits_names(g.get("group"), width)
                for g in groups
            ):
                sizes = [g.get("sample_size") for g in groups]
        # A metric without groups keeps its place, so the numbers match the note.
        rows.append((name, sizes))
    return rows


def scan_run(
    verdict: Mapping[str, object] | None,
    notebook: str,
    capture: RunCapture | None,
) -> list[ScanCount]:
    """The counts of what the run holds of each ``ScanKind``, without the values.

    It reads what the analysis note shows of the run: the text of the verdict,
    the code of the notebook without its data-load cell (none at all when that
    cell cannot be told apart, as in the note), and the text of the capture.
    """
    cells = notebook_cells(notebook) or ()
    texts = [
        *(_texts(verdict) if verdict is not None else ()),
        *(cell.source for cell in cells),
        *(_texts(capture.model_dump(mode="json")) if capture is not None else ()),
    ]
    found = [c for text in texts for c in scan_lines(text, "run")]
    if verdict is not None:
        found += _small("run", _verdict_groups(verdict))
    return counted(found)
