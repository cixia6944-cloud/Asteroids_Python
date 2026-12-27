"""Third-party actions run with the repository's token, so they are pinned to a commit."""

import re

from conftest import ROOT

USES = re.compile(r"^\s*(?:-\s*)?uses:\s*(\S+)", re.MULTILINE)
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")


def test_actions_are_pinned_to_a_commit():
    unpinned = []
    for workflow in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        for reference in USES.findall(workflow.read_text()):
            # A workflow in this repository is called by path, not pinned.
            if not reference.startswith("./") and not PINNED.match(reference):
                unpinned.append(f"{workflow.name}: {reference}")
    assert not unpinned, f"pin these to a commit SHA, with the version in a comment: {unpinned}"
