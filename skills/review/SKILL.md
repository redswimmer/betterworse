---
name: review
description: Reviews whether a change made the application's architecture better or worse, and where, using a separate Claude that did not write the code. Use when asked if the architecture, design or structure is getting better or worse, to check your own work after a larger change, or to see, compare or overrule earlier architecture reviews. Not for finding bugs.
argument-hint: "[before] [after]"
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/engine/betterworse.py *)
---

# Review the architecture of a change

Every command below starts with:

```
python3 ${CLAUDE_PLUGIN_ROOT}/engine/betterworse.py
```

and ends with `--data ${CLAUDE_PLUGIN_DATA}`. Run them from inside the user's repository.

## Review a change

1. Run `prepare`, followed by the commits to compare: `$ARGUMENTS`. With none, it takes everything on this branch, uncommitted work included. If the user described the change in words, find the matching commits first. If it reports a problem, tell the user and stop.
2. Start the `betterworse:reviewer` agent and wait for it. Its prompt is the output of `prepare`, word for word, and nothing else. Don't say what the change was for, who wrote it or what you expect, because that would sway the answer.
3. Run `show` and give the user the verdict first, then any mark that is not "no change", with its reason and files, then what nothing would catch. Keep it short and don't soften it. If you wrote the code and disagree, say so separately and leave the review as it is.

Don't change any code because of a review unless the user asked you to act on it.

## Earlier reviews

- `history` lists them, newest first. `show 3` shows one.
- `overrule 3 "no change" --why "the reason"` records that the user disagrees. The verdict is `better`, `worse`, `mixed` or `no change`. Only record what the user said themselves, never your own disagreement.
