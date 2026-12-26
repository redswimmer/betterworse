# Better Worse

**Is your application's architecture getting better or worse, and where?**

Better Worse is a Claude Code plugin for developers who hand most of the coding to Claude. A separate Claude, which did not write the code, reviews a change and marks three things:

| Mark | The question it answers |
| --- | --- |
| Structure | Does core code stay unaware of details, with no loops? |
| Simplicity | Is everything here needed, with each rule in one place? |
| Verifiability | Can Claude start the app and see this change work, and would a check fail if it broke? |

Each mark is better, worse, mixed or no change. Anything other than "no change" comes with a reason and the files behind it. There is no score.

This is an early version. It has reviews and their history. The map, the trend and automatic reviews are planned.

## Install

You need git and Python 3.11 or later. In Claude Code, run:

```
/plugin install betterworse --marketplace redswimmer/betterworse
```

## Use

```
/betterworse:review                  # everything on this branch, uncommitted work included
/betterworse:review HEAD~1 HEAD      # any two commits
```

You can also ask in your own words, such as "is the architecture getting worse?" or "show my earlier architecture reviews". If you disagree with a review, say so, and Better Worse keeps your answer beside its own.

It works best on Python projects for now.

## What it does with your code

Reviews run in your own Claude Code session and are saved on your machine, outside your repository. Better Worse never runs your application or changes your files. To review unfinished work, it stores a copy in your repository's `.git` folder, which git cleans up in time. Ignored files are left out.

## Develop

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run ty check
claude plugin validate --strict .
claude --plugin-dir .                # try it in a session
```
