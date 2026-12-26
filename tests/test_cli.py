"""The command line, run the way the review skill and the reviewer run it."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import Repo

SCRIPT = Path(__file__).parent.parent / "engine" / "betterworse.py"
NO_CHANGE = {"mark": "no change", "reason": "", "files": []}


def run(folder: Path, *args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=folder,
        input=stdin,
        capture_output=True,
        text=True,
    )


def review(**changes: object) -> str:
    base: dict[str, object] = {
        "verdict": "worse",
        "structure": NO_CHANGE,
        "simplicity": {
            "mark": "worse",
            "reason": "b.py repeats the price rule in a.py",
            "files": ["b.py", "a.py"],
        },
        "verifiability": NO_CHANGE,
        "unchecked": "Nothing checks the rounding in b.py",
    }
    return json.dumps(base | changes)


@pytest.fixture
def data(tmp_path: Path) -> Path:
    return tmp_path / "plugin data"


@pytest.fixture
def changed(repo: Repo) -> Repo:
    repo.commit("a.py", "a = 1\n")
    repo.write("b.py", "b = 1\n")
    return repo


def save(repo: Repo, data: Path, text: str) -> subprocess.CompletedProcess[str]:
    """Prepare a review, then run the exact save command that prepare printed."""
    prepared = run(repo.root, "prepare", "--data", str(data))
    assert prepared.returncode == 0, prepared.stderr
    line = re.search(r"^Save with: python3 (.*)$", prepared.stdout, re.M)
    assert line, prepared.stdout
    return subprocess.run(
        [sys.executable, *shlex.split(line[1])], input=text, capture_output=True, text=True
    )


def test_a_saved_review_can_be_shown_later(changed: Repo, data: Path) -> None:
    saved = save(changed, data, review())
    assert saved.returncode == 0, saved.stderr

    shown = run(changed.root, "show", "--data", str(data)).stdout

    assert "Review 1" in shown
    assert "WORSE" in shown
    assert "b.py repeats the price rule in a.py" in shown
    assert "b.py, a.py" in shown
    assert "Nothing checks the rounding in b.py" in shown
    assert "work on main" in shown


def test_history_lists_reviews_newest_first(changed: Repo, data: Path) -> None:
    save(changed, data, review())
    better = {"mark": "better", "reason": "a.py owns the rule", "files": ["a.py"]}
    save(changed, data, review(verdict="better", simplicity=better))

    lines = run(changed.root, "history", "--data", str(data)).stdout.splitlines()

    assert [line.split()[:2] for line in lines] == [["2", "better"], ["1", "worse"]]


def test_overruling_keeps_both_answers(changed: Repo, data: Path) -> None:
    save(changed, data, review())

    done = run(
        changed.root, "overrule", "1", "no change", "--why", "on purpose", "--data", str(data)
    )
    assert done.returncode == 0, done.stderr
    shown = run(changed.root, "show", "1", "--data", str(data)).stdout

    assert "WORSE" in shown
    assert "You overruled this: no change (on purpose)" in shown
    assert "no change" in run(changed.root, "history", "--data", str(data)).stdout


def test_each_repository_has_its_own_history(changed: Repo, data: Path, tmp_path: Path) -> None:
    save(changed, data, review())
    other_root = tmp_path / "other" / "app"
    other_root.mkdir(parents=True)
    other = Repo(other_root)
    other.commit("a.py", "a = 1\n")

    assert "No reviews yet" in run(other.root, "history", "--data", str(data)).stdout


def test_worktrees_share_their_repository_history(changed: Repo, data: Path) -> None:
    save(changed, data, review())
    worktree = changed.root.parent / "worktree"
    changed.git("worktree", "add", "-q", str(worktree), "-b", "side")

    assert "worse" in run(worktree, "history", "--data", str(data)).stdout


def test_reviews_are_stored_outside_the_repository(changed: Repo, data: Path) -> None:
    before = changed.git("status", "--porcelain")
    save(changed, data, review())

    assert changed.git("status", "--porcelain") == before


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("not json", "JSON"),
        ("[]", "object"),
        (review(verdict="awful"), "verdict"),
        (review(score=7), "score"),
        (review(structure={"mark": "worse", "reason": "", "files": ["a.py"]}), "structure"),
        (review(structure={"mark": "worse", "reason": "A loop", "files": []}), "structure"),
        (review(structure={"mark": "worse", "reason": "A loop", "files": ["gone.py"]}), "gone.py"),
        (review(structure="worse"), "structure"),
        (review(simplicity=NO_CHANGE), "verdict"),
    ],
)
def test_a_review_without_evidence_is_refused(
    changed: Repo, data: Path, text: str, message: str
) -> None:
    refused = save(changed, data, text)

    assert refused.returncode == 1
    assert message in refused.stderr
    assert "Traceback" not in refused.stderr
    assert "No reviews yet" in run(changed.root, "history", "--data", str(data)).stdout


def test_a_reason_may_name_a_file_the_change_deleted(repo: Repo, data: Path) -> None:
    repo.commit("old.py", "x = 1\n")
    (repo.root / "old.py").unlink()
    gone = {"mark": "better", "reason": "The unused old.py is gone", "files": ["old.py"]}

    saved = save(repo, data, review(verdict="better", simplicity=gone))

    assert saved.returncode == 0, saved.stderr


def test_nothing_to_review_is_a_message_not_a_crash(repo: Repo, data: Path) -> None:
    repo.commit("a.py", "a = 1\n")

    result = run(repo.root, "prepare", "--data", str(data))

    assert result.returncode == 1
    assert "nothing to review" in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("command", [["show", "7"], ["overrule", "7", "better"]])
def test_an_unknown_review_is_a_message(changed: Repo, data: Path, command: list[str]) -> None:
    result = run(changed.root, *command, "--data", str(data))

    assert result.returncode == 1
    assert "no review 7" in result.stderr.lower()
