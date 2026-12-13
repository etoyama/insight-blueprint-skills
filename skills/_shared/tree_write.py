"""Writes of the question tree of a theme (ADR-0024, ADR-0099).

Every writer of ``.insight/themes/{theme_id}_tree.yaml`` saves through here:
the tree is checked against the ``QuestionTree`` schema again before it is
written, since commands change a loaded tree in place. The callers hold
``write_lock``; this module does not take it.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from insight_blueprint.models.tree import QuestionTree
from insight_blueprint.validate import validate_tree_schema
from skills._shared._atomic import atomic_write_yaml
from skills._shared.tree_read import named_like_its_file, tree_path


def dump_model(model: BaseModel) -> dict:
    """*model* as it is written to the file and returned to a caller."""
    return model.model_dump(mode="json", exclude_none=True, exclude_defaults=True)


def checked_tree(tree: QuestionTree, theme_id: str) -> QuestionTree:
    """*tree* after every check of the schema has run again.

    Commands change a loaded tree in place, which pydantic does not check, so
    the invariants that span nodes are checked here. Raises pydantic
    ``ValidationError`` (a ValueError).
    """
    return named_like_its_file(validate_tree_schema(dump_model(tree)), theme_id)


def save_checked(checked: QuestionTree, theme_id: str, base_dir: Path) -> QuestionTree:
    """Write a tree that ``checked_tree`` returned to the file of *theme_id*.

    The path comes from the caller's theme, never from the content, so a tree
    that names another theme cannot redirect the write.
    """
    atomic_write_yaml(tree_path(theme_id, base_dir), dump_model(checked))
    return checked


def write_tree(tree: QuestionTree, theme_id: str, base_dir: Path) -> QuestionTree:
    """Check *tree* and write it; an invalid tree raises and nothing is written."""
    return save_checked(checked_tree(tree, theme_id), theme_id, base_dir)
