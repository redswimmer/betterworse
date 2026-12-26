"""Command line behind the review skill. Run it from inside the repository under review."""

from __future__ import annotations

import argparse
import shlex
import sys
import time
from pathlib import Path

from changes import ChangeError, find_change, run_git
from reviews import VERDICTS, Review, ReviewError, ReviewStore, parse_review


def prepare(args: argparse.Namespace) -> str:
    """Print what the reviewer needs: the change, and the command that saves its answer."""
    change = find_change(Path.cwd(), args.refs)
    save_command = [
        "python3", str(Path(__file__).resolve()), "save",
        "--repo", str(change.root), "--data", str(args.data.resolve()),
        "--before", change.before, "--after", change.after, "--label", change.label,
    ]  # fmt: skip
    return (
        f"Repository: {change.root}\n"
        f"Before: {change.before}\n"
        f"After: {change.after}\n"
        f"Save with: {shlex.join(save_command)}\n"
        f"\n{change.stat}"
    )


def save(args: argparse.Namespace) -> str:
    def file_exists(path: str) -> bool:
        return any(
            run_git(args.repo, "ls-tree", "--name-only", side, "--", path)
            for side in (args.after, args.before)
        )

    review = parse_review(
        sys.stdin.read(),
        before=args.before,
        after=args.after,
        label=args.label,
        created=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        file_exists=file_exists,
    )
    return f"Saved as review {_store(args.repo, args.data).add(review)}"


def show(args: argparse.Namespace) -> str:
    store = _store(Path.cwd(), args.data)
    numbers = store.numbers()
    if args.number is None and not numbers:
        return "No reviews yet for this repository."
    number = args.number or numbers[-1]
    return _render(number, store.get(number))


def history(args: argparse.Namespace) -> str:
    store = _store(Path.cwd(), args.data)
    lines = []
    for number in reversed(store.numbers()):
        review = store.get(number)
        overruled = f"  (you said {review.overruled})" if review.overruled else ""
        lines.append(
            f"{number:>3}  {review.verdict:<9}  {review.created[:10]}  {review.label}{overruled}"
        )
    return "\n".join(lines) or "No reviews yet for this repository."


def overrule(args: argparse.Namespace) -> str:
    _store(Path.cwd(), args.data).overrule(args.number, args.verdict, args.why)
    return f"Review {args.number} now records your answer: {args.verdict}"


def _store(folder: Path, data: Path) -> ReviewStore:
    git_folder = run_git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return ReviewStore(data, Path(git_folder))


def _render(number: int, review: Review) -> str:
    lines = [f"Review {number}: {review.verdict.upper()}  ({review.label})", ""]
    for lens, mark in review.marks.items():
        reason = f"  {mark.reason}" if mark.reason else ""
        lines.append(f"{lens.capitalize():<14} {mark.mark:<9}{reason}".rstrip())
        if mark.files:
            lines.append(f"{'':<14} {'':<9}  in {', '.join(mark.files)}")
    if review.unchecked:
        lines += ["", f"Nothing would catch: {review.unchecked}"]
    if review.overruled:
        why = f" ({review.overruled_why})" if review.overruled_why else ""
        lines += ["", f"You overruled this: {review.overruled}{why}"]
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="betterworse", description=__doc__)
    commands = parser.add_subparsers(required=True)

    def command(name: str, run, summary: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=summary)
        sub.add_argument("--data", type=Path, required=True, help="where reviews are kept")
        sub.set_defaults(run=run)
        return sub

    sub = command("prepare", prepare, "find the change to review")
    sub.add_argument("refs", nargs="*", help="before and after; default: this branch's work")

    sub = command("save", save, "save the review given as JSON on standard input")
    sub.add_argument("--repo", type=Path, required=True)
    for name in ("--before", "--after", "--label"):
        sub.add_argument(name, required=True)

    sub = command("show", show, "show one review; default: the latest")
    sub.add_argument("number", type=int, nargs="?")

    command("history", history, "list reviews, newest first")

    sub = command("overrule", overrule, "record that you disagree with a review")
    sub.add_argument("number", type=int)
    sub.add_argument("verdict", choices=VERDICTS)
    sub.add_argument("--why", default="")
    return parser


def main() -> int:
    args = _parser().parse_args()
    try:
        print(args.run(args))
    except (ChangeError, ReviewError) as error:
        print(f"Better Worse: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
