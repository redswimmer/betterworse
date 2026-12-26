"""Find the change to review: a before and an after that git can compare."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


class ChangeError(Exception):
    """There is no change to review, for a reason the user can act on."""


@dataclass(frozen=True)
class Change:
    root: Path
    before: str
    after: str  # a commit, or a snapshot of the work in progress
    label: str
    stat: str


def find_change(folder: Path, refs: Sequence[str] = ()) -> Change:
    """Return the change between two refs, or from one ref to the work in progress.

    Without refs, that is everything on this branch since it left the default
    branch, uncommitted work included.
    """
    root = Path(run_git(folder, "rev-parse", "--show-toplevel", error="not in a git repository"))
    run_git(root, "rev-parse", "--verify", "HEAD", error="this repository has no commits yet")

    refs = refs[0].split("..") if len(refs) == 1 else list(refs)
    if len(refs) > 2:
        raise ChangeError("give at most two commits: before and after")

    before = _commit(root, refs[0]) if refs else _branch_start(root)
    after = _commit(root, refs[1]) if len(refs) == 2 else _snapshot(root)
    stat = run_git(root, "diff", "--stat", before, after)
    if not stat:
        raise ChangeError(
            "nothing to review: no differences found. "
            "Name two commits to review an earlier change, such as HEAD~1 HEAD"
        )
    label = " to ".join(refs) if len(refs) == 2 else f"work on {_branch_name(root)}"
    return Change(root, before, after, label, stat)


def run_git(
    folder: Path, *args: str, error: str | None = None, env: dict[str, str] | None = None
) -> str:
    """Run git without the repository's own hooks. ``error`` replaces git's message."""
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *args],
        cwd=folder,
        env={**os.environ, **(env or {})},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode:
        raise ChangeError(error or result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout.strip()


def _commit(root: Path, ref: str) -> str:
    return run_git(
        root,
        "rev-parse",
        "--verify",
        "--end-of-options",
        f"{ref or 'HEAD'}^{{commit}}",
        error=f"'{ref}' is not a commit in this repository",
    )


def _branch_start(root: Path) -> str:
    """The commit where this branch left the default branch, or HEAD when there is none."""
    for name in ("origin/HEAD", "origin/main", "origin/master", "main", "master"):
        try:
            return run_git(root, "merge-base", "HEAD", name)
        except ChangeError:
            continue
    return _commit(root, "HEAD")


def _branch_name(root: Path) -> str:
    return run_git(root, "branch", "--show-current") or "a detached commit"


def _snapshot(root: Path) -> str:
    """Store the work in progress as a git tree, without touching the user's index or files."""
    index = Path(run_git(root, "rev-parse", "--path-format=absolute", "--git-path", "index"))
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "index"
        if index.exists():
            shutil.copy2(index, copy)  # keeps git from rereading unchanged files
        env = {"GIT_INDEX_FILE": str(copy)}
        run_git(root, "add", "--all", env=env)
        return run_git(root, "write-tree", env=env)
