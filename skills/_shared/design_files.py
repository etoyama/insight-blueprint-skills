"""Read-only access to a design file: the layer under design_io and design_check.

design_check reads a design and its check record, and design_io runs the
``check`` / ``checked`` commands through design_check. Both read through this
module, so the dependency runs one way: design_io -> design_check -> design_files.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from ruamel.yaml import YAML

from insight_blueprint.models.common import THEME_ID_PATTERN
from skills._shared.ids import SAFE_ID_PATTERN


def default_base_dir() -> Path:
    return Path(os.environ.get("INSIGHT_BASE_DIR", ".insight"))


DEFAULT_BASE_DIR = default_base_dir()


def validate_id(design_id: str) -> None:
    if not SAFE_ID_PATTERN.fullmatch(design_id):
        raise ValueError(f"Invalid design_id '{design_id}': must match [a-zA-Z0-9_-]+")


# A design id is ``{theme_id}-H{nn}``: the theme is read from it, as from a file name.
_DESIGN_ID = re.compile(r"(.+)-H(\d+)")


def _design_id_parts(design_id: str) -> tuple[str, int] | None:
    found = _DESIGN_ID.fullmatch(design_id)
    if not found or not THEME_ID_PATTERN.fullmatch(found[1]):
        return None
    return found[1], int(found[2])


def theme_of(design_id: str) -> str | None:
    """The theme of *design_id*, or None when the id is not ``{theme_id}-H{nn}``."""
    parts = _design_id_parts(design_id)
    return parts[0] if parts else None


def design_number(design_id: str) -> int | None:
    """The number after ``-H`` in *design_id*, or None when the id is not ``{theme_id}-H{nn}``."""
    parts = _design_id_parts(design_id)
    return parts[1] if parts else None


def yaml_loader() -> YAML:
    yaml = YAML()
    yaml.preserve_quotes = True
    return yaml


def designs_path(base_dir: Path) -> Path:
    return Path(base_dir) / "designs"


def read_yaml(path: Path) -> dict:
    """Read a YAML file into a dict; {} if missing or empty."""
    path = Path(path)
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = yaml_loader().load(f)
    return dict(data) if isinstance(data, dict) else {}


def load_design(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict:
    """Load ``{design_id}_hypothesis.yaml`` as a dict; {} if absent."""
    validate_id(design_id)
    return read_yaml(designs_path(base_dir) / f"{design_id}_hypothesis.yaml")
