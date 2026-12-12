#!/usr/bin/env python3
"""Fail a PR that changes the plugin and writes no CHANGELOG line (ADR-0092).

CI checks out the merge of the PR into its base branch as it is now, so what
the PR changed is that merge against its first parent. The check exits 1 when
a distributed path changed and ``CHANGELOG.md`` did not, unless ``PR_LABELS``
(comma separated) holds ``no-changelog``, and 2 when git cannot tell.
"""

from __future__ import annotations

import os
import subprocess
import sys

# The directories the plugin runs from. A release bumps .claude-plugin/ and
# always writes CHANGELOG; docs, tests and uv.lock are not here, so a
# dependency bump from Dependabot passes.
DISTRIBUTED = ("skills/", "src/", "hooks/", "bin/")
CHANGELOG = "CHANGELOG.md"
SKIP_LABEL = "no-changelog"


def main() -> int:
    labels = {name.strip() for name in os.environ.get("PR_LABELS", "").split(",")}
    if SKIP_LABEL in labels:
        return 0
    # On anything but a merge, HEAD^1 is the last commit alone, and the verdict
    # would be about that commit.
    merge = subprocess.run(
        ["git", "rev-parse", "--verify", "-q", "HEAD^2"], stdout=subprocess.DEVNULL
    )
    if merge.returncode != 0:
        print("HEAD is not a merge commit: run this on the merge CI checks out.")
        return 2
    # --no-renames: a skill moved out of skills/ is a skill users lose, and the
    # old path shows only when a rename is read as a delete and an add.
    # -z: a plain git quotes a non-ASCII path in a list split by newlines.
    diff = subprocess.run(
        ["git", "diff", "--name-only", "-z", "--no-renames", "HEAD^1", "HEAD"],
        stdout=subprocess.PIPE,
        text=True,
    )
    if diff.returncode != 0:
        return 2
    files = [f for f in diff.stdout.split("\0") if f]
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
