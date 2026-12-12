#!/usr/bin/env python3
"""Fail a PR that changes the plugin and writes no CHANGELOG line (ADR-0092).

PRs #407 and #408 changed what users get and left no line in CHANGELOG: the
rule to write one bound only a Story (FLOW-0007). This check reads what the PR
changed (``git diff --name-only BASE...HEAD``) and exits 1 when a distributed
path changed and ``CHANGELOG.md`` did not, unless the PR has the
``no-changelog`` label. The labels come in ``PR_LABELS``, comma separated.

It judges by paths only: whether a change reaches users is the author's call,
made by writing the line or by adding the label.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

# The directories the plugin runs from. Docs, tests and uv.lock are not here:
# a dependency bump from Dependabot passes.
DISTRIBUTED = ("skills/", "src/", "hooks/", "bin/")
CHANGELOG = "CHANGELOG.md"
SKIP_LABEL = "no-changelog"


def changed_files(base: str) -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [line for line in out.splitlines() if line]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True, help="the commit the PR is based on")
    args = parser.parse_args()

    labels = {name.strip() for name in os.environ.get("PR_LABELS", "").split(",")}
    if SKIP_LABEL in labels:
        return 0
    files = changed_files(args.base)
    distributed = [f for f in files if f.startswith(DISTRIBUTED)]
    if not distributed or CHANGELOG in files:
        return 0
    print("This PR changes the plugin but not CHANGELOG.md (ADR-0092):")
    for path in distributed:
        print(f"  {path}")
    print(
        f"If the change reaches users, add a line under [Unreleased] in {CHANGELOG}.\n"
        f"If it does not, add the label `{SKIP_LABEL}` and say why in the PR body."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
