"""The strength screen of a round, read for the chat and from the analyst's reply (US-5).

``strength_screen_of`` reads the screen the tree page shows; ``chat`` says it as
lines, and reads a reply into what ``tree_io confirm`` and ``tree_io decide``
take. Nothing here writes: the CLI of ``tree_io`` runs ``chat``.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from insight_blueprint.models.proposal import StrengthChoice
from skills._shared.design_io import DEFAULT_BASE_DIR
from skills._shared.strength_chat import (
    figures_of,
    said_after,
    said_after_writing,
    said_before,
    said_for_review,
)
from skills._shared.strength_screen import (
    NextOption,
    StrengthScreen,
    confirmed_of,
    screen_of,
)
from skills._shared.strength_words import before_sending
from skills._shared.tree_check import designs_without_verdict
from skills._shared.tree_proposal import load_proposal
from skills._shared.tree_read import (
    analysed_by_text,
    cited_events,
    design_notes_of,
    load_tree_model,
    proposal_cites,
    require_linked_designs_exist,
)


def strength_screen_of(
    theme_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> StrengthScreen | None:
    """The strength screen of the round, as the tree page shows it; None without one."""
    tree = load_tree_model(theme_id, base_dir)
    proposal = load_proposal(theme_id, base_dir)
    if proposal is None:
        return None
    design_notes = design_notes_of(theme_id, base_dir)
    require_linked_designs_exist(tree, design_notes)
    events, _ = cited_events(tuple(proposal_cites(proposal)), base_dir)
    return screen_of(
        tree,
        proposal,
        design_notes,
        events,
        designs_without_verdict(proposal.design_ids(), base_dir),
        analysed_by_text(tree, base_dir),
    )


def chat(
    theme_id: str,
    *,
    reply: dict[str, Any] | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """What the chat says of the strength screen: the page's sentences, as lines (US-5).

    Without *reply*, ``text`` is what the page lays out and the shape of the
    reply, and ``figures`` names the file of each figure and the line said
    before it is sent. With *reply*, the analyst's choices (``round``,
    ``choices`` by sentence number, ``set_aside`` as design id to reason,
    ``removed`` as the texts of the kept statements taken out),
    ``text`` is the proposal from the records and what each choice writes, or
    what the reply still lacks. Once it lacks nothing, ``not_used_yet`` holds
    the payload of ``design_io not-used-yet`` for each analysis set aside and
    ``confirm`` the reply as ``tree_io confirm`` takes it (with ``view``, when
    the reply holds one); both are None until then. A reply with ``review``
    chooses nothing: ``review`` names the analyses to review first, and
    ``confirm`` stays None. ``decision`` holds what ``tree_io decide`` takes
    when the reply names the next decision with its reason, and None
    otherwise (US-8 AC 5). Writes nothing.

    Once the round is confirmed, ``text`` without *reply* is what the chat says
    after writing (US-8 AC 1-3), and ``figures`` is empty.
    """
    screen = strength_screen_of(theme_id, base_dir)
    if screen is None and reply is None:
        confirmed = confirmed_of(
            load_tree_model(theme_id, base_dir), load_proposal(theme_id, base_dir)
        )
        if confirmed is not None:
            return {"text": said_after_writing(confirmed), "figures": []}
    if screen is None:
        raise ValueError(
            f"no proposal of {theme_id} for this round: write one with propose"
        )
    if reply is None:
        notebooks = (Path(base_dir) / "notebooks").resolve()
        figures = []
        for shown in figures_of(screen):
            path = str(notebooks / shown.figure.file)
            figures.append(
                {
                    "design_id": shown.design_id,
                    "number": shown.figure.number,
                    "path": path,
                    "before_sending": before_sending(
                        shown.design_id, shown.figure, path
                    ),
                }
            )
        return {"text": said_before(screen), "figures": figures}
    if reply.get("round") != screen.round:
        raise ValueError(
            f"the reply answers round {reply.get('round')}, and the screen asks "
            f"round {screen.round}: take the reply to this screen"
        )
    review = _listed(reply, "review")
    if review:
        return {
            "text": said_for_review(screen, review),
            "review": review,
            "not_used_yet": None,
            "confirm": None,
            "decision": None,
        }
    choices: dict[int, StrengthChoice] = {}
    for number, choice in _strings(reply, "choices").items():
        if not number.isdigit() or str(int(number)) != number:
            raise ValueError(f"choices: sentence {number} is not a number from 1")
        choices[int(number)] = StrengthChoice(choice)
    set_aside = _strings(reply, "set_aside")
    view = reply.get("view")
    if view is not None and not isinstance(view, dict):
        raise ValueError("view: the statement of the analyst's view, as an object")
    removed = _texts(reply, "removed")
    decision = _decision(screen, reply)
    said = said_after(
        screen,
        choices,
        set_aside,
        removed,
        with_view=view is not None,
        decision=decision,
    )
    if said.choices is None:
        return {
            "text": said.text,
            "review": [],
            "not_used_yet": None,
            "confirm": None,
            "decision": None,
        }
    # The one place the reply of the chat becomes what the confirmation takes:
    # the marks with their reasons, and the reply as ``tree_io confirm`` reads it.
    confirm = {
        "round": screen.round,
        "choices": {str(n): c.value for n, c in sorted(said.choices.items())},
        "set_aside": list(set_aside),
    }
    if removed:
        confirm["removed"] = removed
    if view is not None:
        confirm["view"] = view
    return {
        "text": said.text,
        "review": [],
        "not_used_yet": [
            {"id": design_id, "content": " ".join(why.split())}
            for design_id, why in set_aside.items()
        ],
        "confirm": confirm,
        # What ``tree_io decide`` takes once the answers are written (US-8 AC 5).
        "decision": None
        if decision is None
        else {
            "kind": decision[0].kind.value,
            "node_id": decision[0].node_id,
            "reason": decision[1],
        },
    }


def _decision(
    screen: StrengthScreen, reply: Mapping[str, Any]
) -> tuple[NextOption, str] | None:
    """The option of the screen the reply names for the next decision, with its reason."""
    given = reply.get("decision")
    if given is None:
        return None
    if not isinstance(given, dict) or not all(
        isinstance(given.get(k), str) for k in ("kind", "node_id", "reason")
    ):
        raise ValueError("decision: an object of kind, node_id and reason")
    for option in screen.next_options:
        if (option.kind.value, option.node_id) == (given["kind"], given["node_id"]):
            # One reason for the line said and for the decision written.
            return option, " ".join(given["reason"].split())
    raise ValueError(
        f"decision: {given['kind']} {given['node_id']} is not offered on this screen"
    )


def _strings(reply: Mapping[str, Any], name: str) -> dict[str, str]:
    """The object *name* of *reply*, each key and value a string; empty when absent."""
    given = reply.get(name) or {}
    if not isinstance(given, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in given.items()
    ):
        raise ValueError(f"{name}: an object whose keys and values are strings")
    return given


def _listed(reply: Mapping[str, Any], name: str) -> list[str]:
    return _strings_listed(reply, name, "design ids")


def _texts(reply: Mapping[str, Any], name: str) -> list[str]:
    return _strings_listed(reply, name, "the texts of statements")


def _strings_listed(reply: Mapping[str, Any], name: str, what: str) -> list[str]:
    given = reply.get(name) or []
    if not isinstance(given, list) or not all(isinstance(v, str) for v in given):
        raise ValueError(f"{name}: a list of {what}")
    return list(dict.fromkeys(given))
