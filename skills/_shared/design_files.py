"""Read-only access to a design file: the layer under design_io and design_check.

design_check reads a design and its check record, and design_io runs the
``check`` / ``checked`` commands through design_check. Both read through this
module, so the dependency runs one way: design_io -> design_check -> design_files.
"""

from __future__ import annotations

import os
from pathlib import Path

from ruamel.yaml import YAML

from skills._shared.ids import SAFE_ID_PATTERN


def default_base_dir() -> Path:
    return Path(os.environ.get("INSIGHT_BASE_DIR", ".insight"))


DEFAULT_BASE_DIR = default_base_dir()


def validate_id(design_id: str) -> None:
    if not SAFE_ID_PATTERN.fullmatch(design_id):
        raise ValueError(f"Invalid design_id '{design_id}': must match [a-zA-Z0-9_-]+")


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
