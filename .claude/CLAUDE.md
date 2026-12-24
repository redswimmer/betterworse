# Better Worse

A Claude Code plugin that answers one question: is this application's architecture getting better or worse, and where? Developers read the answer in one quick picture. Claude reads the same information as text and uses it to check its own work.

If a feature does not help answer that question, leave it out. Good codebase maps already exist; a map alone is not the product.

## Status

<!-- Update this section when it stops being true. -->

Nothing is built yet: no `pyproject.toml`, plugin manifest or tests. Before building, read the relevant section of the [product spec](https://claude.ai/artifact/PX75RxK1srPPgTGabFSboL). It is a private doc; if you can't open it, ask for that section rather than guessing.

## How to work

- Use the Agent Skills plugin ([addyosmani/agent-skills](https://github.com/addyosmani/agent-skills)) for all development. Start with `agent-skills:using-agent-skills` to pick the skill for the task. If those skills aren't available, say so before you start.
- Work on a branch and open a pull request.
- When the spec, the code and a request disagree, name the conflict and ask. Don't pick one silently.

## Stack

- Python 3.11+, managed with uv. Ruff lints and formats, ty checks types, pytest runs tests.
- The installed plugin needs only Python 3.11+ and its standard library. Development tools go in the uv dev group.
- The plugin sits at the repository root. `.claude-plugin/` holds `plugin.json` and `marketplace.json`.

## Commands

The first four need `pyproject.toml`, and the last two need the plugin manifest.

```bash
uv run pytest path/to/test_file.py   # the affected tests; drop the path for all of them
uv run ruff check .
uv run ruff format .
uv run ty check
claude plugin validate --strict .
claude --plugin-dir .                # try the plugin in a session
```

Before opening a pull request, run every check that applies and report any that failed or were skipped.

## Code conventions

Type everything. Use frozen dataclasses for facts and pure functions for checks. Every reason names the files behind it:

```python
@dataclass(frozen=True)
class Review:
    before: str  # commit or saved starting point
    after: str
    verdict: Literal["better", "worse", "mixed", "no change"]
    reasons: tuple[Reason, ...]  # at most three, each with its files
```

## Design decisions

Settled:

- Claude decides better or worse, not fixed rules. A rules-only verdict matched reviewers on 3 of 20 real changes.

Proposed in the spec and awaiting the owner's approval. Follow these unless told otherwise, and move each one up when it is approved:

- The verdict comes from a separate reviewer agent that did not write the code. It gives at most three reasons, each naming files, and no numeric score.
- The scanner's facts draw the map and the trend. They are not given to the reviewer, because they did not improve its verdicts in testing.
- Reviews run once per session after enough code has changed, and on request. They don't run after every turn.
- Phase 1 is the reviewer agent, the review skill and saved verdicts. The scanner and map are phase 2.
- The scanner gives the same facts for the same code every time, and the picture and Claude's text view are built from the same saved data.

## Boundaries

- Never run the code being scanned, send it to any service other than the user's own Claude Code, or edit the user's source files from a hook.
- Ask before adding a runtime dependency, changing a saved data format or making reviews run more often.
- Never skip a test, weaken an assertion or suppress a lint or type error to get a check to pass. This product exists to catch that.

## Gotchas

- Import scanning has to resolve relative imports and include imports inside functions. Keep `TYPE_CHECKING` imports separate, because they never run and create false loops.
- Refresh on the `Stop` hook, not `SessionEnd`, which has a very short time limit and can't send feedback to Claude. When `stop_hook_active` is true, stay silent or the hook can loop.
- Keep this file in `.claude/`. A `CLAUDE.md` at the plugin root makes `claude plugin validate --strict` fail.
