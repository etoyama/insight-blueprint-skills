"""How a skill runs the notebook, shared by the structure tests of every skill that runs it.

/analysis-notebook, /data-lineage and the brief of an execution agent run the same notebook
through the same command. Their tests assert against these constants, so a drift between
the procedures fails a test.
"""

from __future__ import annotations

import re

# The one command that runs a notebook (Epic 41, ADR-0100). It runs the cells in the plugin
# env, passes `--with` for the allowlisted packages itself, and appends the run to the record.
RUN = "design_io run --id {id}"


def commands(markdown: str) -> list[str]:
    """The shell commands of the bash blocks, with ``\\`` continuations joined."""
    blocks = re.findall(r"```bash\n(.*?)```", markdown, re.DOTALL)
    joined = [re.sub(r"\\\n\s*", "", block) for block in blocks]
    return [
        line.strip()
        for block in joined
        for line in block.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
