"""Read .insight/config.yaml: the premortem thresholds and the limit of the probe."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ruamel.yaml import YAML, YAMLError

from skills._shared.models import PremortemConfig, ProbeConfig

# Mapping: config YAML key -> PremortemConfig field name (static risk thresholds)
_PREMORTEM_KEY_MAP: dict[str, str] = {
    "static_rows_high": "static_rows_high",
    "static_rows_medium": "static_rows_medium",
}


def _raw(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            raw = YAML(typ="safe").load(f)
    # The text of the error quotes the line it failed on: the key is named, the value is not.
    except YAMLError:
        raise ValueError(
            "config.yaml: not valid YAML, so the probe section cannot be read"
        ) from None
    return raw if isinstance(raw, dict) else {}


def load_probe_config(path: Path) -> ProbeConfig:
    """What ``design_io probe`` may read of a costly source (ADR-0098).

    An absent file, section or key keeps the default: no costly source is read
    until the analyst writes a limit and the projects. A value of the wrong
    shape raises ValueError naming the key, never the value, rather than fall
    back: a typo is not read as something the analyst did not mean.
    """
    section = _raw(Path(path)).get("probe")
    if not isinstance(section, dict):
        return ProbeConfig()
    limit = section.get("max_bytes_processed", 0)
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError(
            "config.yaml: probe.max_bytes_processed is a count of bytes, "
            "an integer of 0 or more"
        )
    projects = section.get("bigquery_projects", [])
    if not isinstance(projects, list) or not all(isinstance(p, str) for p in projects):
        raise ValueError(
            "config.yaml: probe.bigquery_projects is a list of BigQuery project ids"
        )
    return ProbeConfig(max_bytes_processed=limit, bigquery_projects=frozenset(projects))


def load_premortem_config(path: Path) -> PremortemConfig:
    """Load config from *path*, merging with defaults.

    If the file does not exist or the ``premortem`` section is absent,
    ``PremortemConfig()`` defaults are used.
    """
    path = Path(path)
    if not path.exists():
        return PremortemConfig()

    yaml = YAML(typ="safe")
    with path.open("r", encoding="utf-8") as f:
        raw = yaml.load(f)

    if not isinstance(raw, dict):
        return PremortemConfig()

    overrides: dict[str, Any] = {}
    premortem_section = raw.get("premortem")
    if isinstance(premortem_section, dict):
        for yaml_key, field_name in _PREMORTEM_KEY_MAP.items():
            if yaml_key in premortem_section:
                overrides[field_name] = premortem_section[yaml_key]

    return PremortemConfig(**overrides)
