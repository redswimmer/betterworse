"""Reviews: what one says, what makes it valid, and where it is kept."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Literal, cast, get_args

Verdict = Literal["better", "worse", "mixed", "no change"]
VERDICTS: tuple[Verdict, ...] = get_args(Verdict)
LENSES = ("structure", "simplicity", "verifiability")


class ReviewError(Exception):
    """A review that is malformed, lacks evidence or does not exist."""


@dataclass(frozen=True)
class Mark:
    mark: Verdict
    reason: str
    files: tuple[str, ...]


@dataclass(frozen=True)
class Review:
    before: str
    after: str
    label: str
    created: str
    verdict: Verdict
    marks: dict[str, Mark]  # one for each lens
    unchecked: str  # the most important new behavior that no check would catch
    overruled: Verdict | None = None
    overruled_why: str = ""


def parse_review(
    text: str,
    *,
    before: str,
    after: str,
    label: str,
    created: str,
    file_exists: Callable[[str], bool],
) -> Review:
    """Turn the reviewer's JSON into a Review, or say exactly what is wrong with it."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise ReviewError(f"the review is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise ReviewError("the review must be a JSON object")
    expected = {"verdict", *LENSES, "unchecked"}
    if data.keys() != expected:
        wrong = ", ".join(sorted(data.keys() ^ expected))
        raise ReviewError(f"missing or unknown fields: {wrong}")
    if not isinstance(data["unchecked"], str):
        raise ReviewError("'unchecked' must be text, or empty text")

    marks = {lens: _parse_mark(lens, data[lens], file_exists) for lens in LENSES}
    verdict = _verdict("verdict", data["verdict"])
    if verdict != "no change" and all(mark.mark == "no change" for mark in marks.values()):
        raise ReviewError(f"the verdict is '{verdict}', but every mark is 'no change'")
    return Review(before, after, label, created, verdict, marks, data["unchecked"])


def _parse_mark(lens: str, data: Any, file_exists: Callable[[str], bool]) -> Mark:
    if not isinstance(data, dict) or data.keys() != {"mark", "reason", "files"}:
        raise ReviewError(f"'{lens}' must have exactly: mark, reason, files")
    mark, reason, files = _verdict(lens, data["mark"]), data["reason"], data["files"]
    if not isinstance(reason, str) or not isinstance(files, list):
        raise ReviewError(f"'{lens}' needs text for its reason and a list of files")
    if mark != "no change" and not (reason.strip() and files):
        raise ReviewError(f"'{lens}' is '{mark}', so it needs a reason and the files behind it")
    for file in files:
        if not isinstance(file, str) or not file_exists(file):
            raise ReviewError(f"'{lens}' names {file!r}, which is in neither version of the code")
    return Mark(mark, reason.strip(), tuple(files))


def _verdict(field: str, value: Any) -> Verdict:
    if value not in VERDICTS:
        raise ReviewError(f"'{field}' must be one of: {', '.join(VERDICTS)}")
    return cast(Verdict, value)


class ReviewStore:
    """One JSON file per review, numbered from 1, in a folder for each repository."""

    def __init__(self, data: Path, git_folder: Path) -> None:
        key = hashlib.sha256(str(git_folder.resolve()).encode()).hexdigest()[:16]
        self._folder = data / "reviews" / key

    def add(self, review: Review) -> int:
        self._folder.mkdir(parents=True, exist_ok=True)
        number = max(self.numbers(), default=0) + 1
        while True:
            try:
                with self._path(number).open("x", encoding="utf-8") as file:
                    file.write(_to_json(review))
                return number
            except FileExistsError:  # another session saved first
                number += 1

    def numbers(self) -> list[int]:
        return sorted(int(path.stem) for path in self._folder.glob("*.json"))

    def get(self, number: int) -> Review:
        try:
            data = json.loads(self._path(number).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise ReviewError(f"there is no review {number} for this repository") from None
        del data["version"]
        data["marks"] = {
            lens: Mark(mark["mark"], mark["reason"], tuple(mark["files"]))
            for lens, mark in data["marks"].items()
        }
        return Review(**data)

    def overrule(self, number: int, verdict: Verdict, why: str) -> None:
        review = replace(self.get(number), overruled=verdict, overruled_why=why)
        self._path(number).write_text(_to_json(review), encoding="utf-8")

    def _path(self, number: int) -> Path:
        return self._folder / f"{number}.json"


def _to_json(review: Review) -> str:
    return json.dumps({"version": 1, **asdict(review)}, indent=2, ensure_ascii=False) + "\n"
