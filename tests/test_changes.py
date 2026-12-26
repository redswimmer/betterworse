"""Which change gets reviewed, and that finding it leaves the user's repository alone."""

from __future__ import annotations

import pytest
from changes import ChangeError, find_change
from conftest import Repo


def changed_files(repo: Repo, before: str, after: str) -> list[str]:
    return repo.git("diff", "--name-only", before, after).splitlines()


def test_reviews_everything_on_the_branch_including_unsaved_work(repo: Repo) -> None:
    base = repo.commit("a.py", "a = 1\n")
    repo.git("checkout", "-q", "-b", "feature")
    repo.commit("b.py", "b = 1\n")
    repo.write("a.py", "a = 2\n")
    repo.write("new.py", "new = 1\n")

    change = find_change(repo.root)

    assert change.before == base
    assert changed_files(repo, change.before, change.after) == ["a.py", "b.py", "new.py"]


def test_ignores_work_that_landed_on_main_after_the_branch_started(repo: Repo) -> None:
    repo.commit("a.py", "a = 1\n")
    repo.git("checkout", "-q", "-b", "feature")
    repo.commit("b.py", "b = 1\n")
    repo.git("checkout", "-q", "main")
    repo.commit("other.py", "x = 1\n")
    repo.git("checkout", "-q", "feature")

    change = find_change(repo.root)

    assert changed_files(repo, change.before, change.after) == ["b.py"]


def test_on_main_reviews_uncommitted_work(repo: Repo) -> None:
    head = repo.commit("a.py", "a = 1\n")
    repo.write("a.py", "a = 2\n")

    change = find_change(repo.root)

    assert change.before == head
    assert changed_files(repo, change.before, change.after) == ["a.py"]


def test_leaves_staged_and_unstaged_work_exactly_as_it_was(repo: Repo) -> None:
    repo.commit("a.py", "a = 1\n")
    repo.write("a.py", "a = 2\n")
    repo.git("add", "a.py")
    repo.write("a.py", "a = 3\n")
    repo.write("new.py", "new = 1\n")
    status, staged = repo.git("status", "--porcelain"), repo.git("diff", "--cached")

    find_change(repo.root)

    assert repo.git("status", "--porcelain") == status
    assert repo.git("diff", "--cached") == staged
    assert repo.git("log", "--oneline").count("\n") == 0


def test_does_not_include_ignored_files(repo: Repo) -> None:
    repo.commit(".gitignore", ".env\n")
    repo.write(".env", "SECRET=1\n")
    repo.write("a.py", "a = 1\n")

    change = find_change(repo.root)

    assert changed_files(repo, change.before, change.after) == ["a.py"]


@pytest.mark.parametrize("form", ["two arguments", "range"])
def test_reviews_any_two_commits(repo: Repo, form: str) -> None:
    first = repo.commit("a.py", "a = 1\n")
    second = repo.commit("a.py", "a = 2\n")
    repo.write("a.py", "a = 3\n")

    refs = ["HEAD~1", "HEAD"] if form == "two arguments" else ["HEAD~1..HEAD"]
    change = find_change(repo.root, refs)

    assert (change.before, change.after) == (first, second)


def test_one_commit_is_compared_with_the_work_in_progress(repo: Repo) -> None:
    first = repo.commit("a.py", "a = 1\n")
    repo.commit("b.py", "b = 1\n")
    repo.write("c.py", "c = 1\n")

    change = find_change(repo.root, [first])

    assert changed_files(repo, change.before, change.after) == ["b.py", "c.py"]


def test_works_from_a_subfolder(repo: Repo) -> None:
    repo.commit("pkg/a.py", "a = 1\n")
    repo.write("b.py", "b = 1\n")

    change = find_change(repo.root / "pkg")

    assert change.root == repo.root
    assert changed_files(repo, change.before, change.after) == ["b.py"]


@pytest.mark.parametrize(
    ("refs", "message"),
    [
        ([], "nothing to review"),
        (["HEAD", "HEAD"], "nothing to review"),
        (["no-such-branch"], "no-such-branch"),
        (["--output=x", "HEAD"], "--output=x"),
        (["a", "b", "c"], "at most two"),
    ],
)
def test_explains_what_cannot_be_reviewed(repo: Repo, refs: list[str], message: str) -> None:
    repo.commit("a.py", "a = 1\n")

    with pytest.raises(ChangeError, match=message):
        find_change(repo.root, refs)


def test_explains_a_repository_without_commits(repo: Repo) -> None:
    repo.write("a.py", "a = 1\n")

    with pytest.raises(ChangeError, match="no commits"):
        find_change(repo.root)


def test_explains_a_folder_outside_git(tmp_path) -> None:
    with pytest.raises(ChangeError, match="git repository"):
        find_change(tmp_path)
