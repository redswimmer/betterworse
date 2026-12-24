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
- The scanner uses only the standard library at runtime. Development tools go in the uv dev group.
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

Type everything. Use frozen dataclasses for facts and pure functions for checks. Every finding carries the file and line that prove it:

```python
@dataclass(frozen=True)
class Finding:
    kind: str
    components: tuple[str, ...]
    evidence: tuple[ImportSite, ...]  # file and line of each import
```

## Design decisions

- Claude decides better or worse. The scanner supplies facts and never the verdict: a rules-only verdict matched reviewers on 3 of 20 real changes.
- No numeric score. It hides the reason and gives Claude a number to game.
- The scanner must give the same facts for the same code every time.
- The picture and Claude's text view come from the same data, so they can't disagree.

## Boundaries

- Never run the code being scanned, send it over the network, or edit the user's source files from a hook.
- Ask before adding a runtime dependency or changing a saved data format.
- Never skip a test, weaken an assertion or suppress a lint or type error to get a check to pass. This product exists to catch that.

## Gotchas

- Import scanning has to resolve relative imports and include imports inside functions. Keep `TYPE_CHECKING` imports separate, because they never run and create false loops.
- Refresh on the `Stop` hook, not `SessionEnd`, which has a very short time limit and can't send feedback to Claude. When `stop_hook_active` is true, stay silent or the hook can loop.
- Keep this file in `.claude/`. A `CLAUDE.md` at the plugin root makes `claude plugin validate --strict` fail.
