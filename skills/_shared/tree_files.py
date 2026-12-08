"""Read-only access to the tree file of a theme: the layer under tree_delegation.

The checks that a mark may be written (``tree_delegation``) read the tree, and
``design_io`` runs them before its mark commands. Reading the tree here, over
``design_files``, keeps the dependency one way: design_io -> tree_delegation ->
tree_files -> design_files. ``tree_read`` reads the tree through this module too.
"""

from __future__ import annotations

from pathlib import Path

from insight_blueprint.models.common import THEME_ID_PATTERN
from insight_blueprint.models.tree import QuestionTree
from insight_blueprint.validate import validate_tree_schema
from skills._shared.design_files import DEFAULT_BASE_DIR, read_yaml


def tree_path(theme_id: str, base_dir: Path) -> Path:
    """The canonical file of the tree of *theme_id*."""
    # theme_id becomes part of a path, so it is checked before any I/O.
    if not THEME_ID_PATTERN.fullmatch(theme_id):
        raise ValueError(f"Invalid theme_id '{theme_id}': must match [A-Z][A-Z0-9]*")
    return Path(base_dir) / "themes" / f"{theme_id}_tree.yaml"


def load_tree(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict:
    """Load ``{theme_id}_tree.yaml`` as a dict; {} if absent."""
    return read_yaml(tree_path(theme_id, base_dir))


def named_like_its_file(model: QuestionTree, theme_id: str) -> QuestionTree:
    """*model*, if it names the theme its file is named after."""
    if model.theme_id != theme_id:
        raise ValueError(
            f"theme_id: '{model.theme_id}' does not match the file name "
            f"({theme_id}_tree.yaml)"
        )
    return model


def load_tree_model(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> QuestionTree:
    """The validated tree of *theme_id*.

    Raises ValueError for an invalid theme id, a missing tree, a tree that
    fails its schema, or a tree that names another theme.
    """
    tree = load_tree(theme_id, base_dir)
    if not tree:
        raise ValueError(f"Theme '{theme_id}' has no question tree")
    return named_like_its_file(validate_tree_schema(tree), theme_id)
