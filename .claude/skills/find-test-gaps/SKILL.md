---
name: find-test-gaps
description: Finds what Claude could break in this repository without any check noticing, and ranks the gaps. Use when asked about missing tests, test coverage, weak tests or whether a change can be trusted, when planning the checks for a new feature, before handing an agent a large change or refactor, and before opening a pull request that changes behavior. Reports gaps only; use agent-skills:test-driven-development to write the tests.
---

# Find test gaps

Claude can only correct its own work when something tells it the work is wrong. A gap is any promise this project makes that could be broken while every check still passes. Find those gaps, prove them, and rank them.

This is a tool for developing Better Worse. It is not part of the plugin that users install.

## 1. Set the scope

Use the scope you were given. Otherwise, take the behavior changed on this branch compared with `main`.

**If there is no code yet**, work from the spec and skip steps 3 and 4. The report is then a plan: each promise, the check it needs, and the order to build them in. List any missing setup first, such as `pyproject.toml`, because no check can run without it. Mark the questions that must be answered before building starts.

## 2. List the promises

Write down what must be true for a user, one line each, with where the promise comes from. Take them from the spec, `.claude/CLAUDE.md`, the request and docstrings before you read the tests or the logic. If you start from the code, you will treat its mistakes as intended. If you start from the tests, you will miss whatever they miss.

If you can't open the spec, ask for the relevant section, carry on with the other sources, and say under "Not checked" that the spec wasn't read.

Always include the "Never" rules under Boundaries in `CLAUDE.md` that the scope could break, such as running the scanned code or changing the user's files. They are easy to skip because no feature depends on them, and breaking one does the most harm.

Include the failure paths: bad input, a missing file, an empty repository, a tool that isn't installed. Where the sources don't say what should happen, or the code disagrees with them, list that as a question for the owner. Don't settle it yourself, because a test written now would lock in the wrong answer. You can recommend one.

## 3. Match each promise to a check

Open the check and read its assertions. A test's name is not evidence, and neither is an old reason for skipping it. Split a promise that has several parts, then give each one the first status that fits:

| Status | Meaning |
|---|---|
| Missing | No check covers it |
| Not running | A check exists but is skipped, not collected, or not part of a documented command or CI |
| Weak | It runs, but would still pass if the promise were broken |
| Unproven | It looks right, but nobody has seen it fail |
| Trusted | It failed when you broke the promise in step 4 |

Run a skipped test several times in the scratch copy from step 4 to see whether it still fails. Also run each documented command that applies, because a tool that isn't installed checks nothing.

Common causes of a weak check:

- The expected value is computed by the code under test, or was copied from its output.
- It asserts only that something exists, has a length or didn't raise.
- The part that matters is mocked.
- The input avoids the edge, such as a limit of three tested only with one item.

A useful check also runs with one command and no manual setup, gives a clear pass or fail, says what was expected and what it got, gives the same result every time, and is fast enough to run after each change. Report a check that falls short as a gap, because Claude will ignore it, misread it or stop running it.

## 4. Prove it by breaking the code

Do this for the promises whose failure would hurt most, and for any check you suspect is weak. Work in a scratch copy, so a deliberate bug can never reach the branch:

```bash
scratch=$(mktemp -d)
git ls-files -z --cached --others --exclude-standard | xargs -0 cp --parents -t "$scratch"
[ -f uv.lock ] && cp uv.lock "$scratch"
cd "$scratch" && export PYTHONDONTWRITEBYTECODE=1
```

Leave `.venv` out of the copy, because its editable install can point back at the original code. Bytecode is off because Python can reuse a stale `.pyc` after a quick edit. Either one makes a caught bug look like a missed one.

1. Run the tests unchanged. They should pass.
2. Put a `raise` after the imports of the module you will break. The tests should fail. If they pass, they aren't testing this copy, so fix that first.
3. Make one small, realistic mistake that breaks one promise: flip a comparison, drop a branch, return early, remove a sort. Run the tests that should notice.
4. Record whether a test failed, and whether its message would lead Claude to the cause. Restore the file before you make the next mistake.

For more than a few mistakes, write a short script in the scratch folder that makes each replacement, checks that the text was found, runs the tests and restores the file. Delete the scratch folder when you finish.

If the tests still pass, confirm that the mistake really changes the behavior by running the code on an input that shows it. Otherwise you may have made an edit that changes nothing. Try the same awkward inputs on the unchanged code too, and report anything that is already wrong.

Line coverage can show code that no test reaches. It can't show that a reached line is checked, so never offer a percentage as proof.

## 5. Choose the check that would close each gap

Pick the cheapest one that would catch the mistake:

| What could break | Check |
|---|---|
| A pure function or rule | pytest with explicit inputs and expected outputs, including both sides of each limit |
| A rule that holds for every input: same code gives same facts, saving then loading returns the same data | Property test with Hypothesis |
| Reading git history, files or saved verdicts | pytest against a real temporary git repository, not a mocked one |
| A "Never" rule | Run the feature on a temporary repository whose files would leave a marker if executed. Compare every file, `HEAD` and uncommitted edits before and after, with network access blocked |
| Saved data | Save and load in separate processes, interrupt a save partway, and load a committed sample of each older format |
| A hook | Run it as Claude Code does: a subprocess with JSON on stdin. Check stdout, the exit code and that `stop_hook_active` keeps it silent |
| Plugin files | `claude plugin validate --strict .` |
| The reviewer agent's judgment | Saved cases with known answers, run several times and scored as a rate. Include harmless changes, and reversed changes that should flip the verdict |
| The map | A browser test that finds things as a user would, by label or role |
| A whole user journey | One end-to-end run: change code in a sample repository, review it, find the saved verdict |

The reviewer's wording varies between runs, so an exact-match test on it will be flaky. Test the fixed parts around it, such as the allowed verdicts, at most three reasons and files that exist, with ordinary pytest.

## 6. Report

Lead with the answer: what can Claude safely change on its own today, and what can't it? Then list the gaps, worst first. Rank by the harm if it broke and how likely nobody would notice. A wrong verdict or a changed user file outranks a crash, because a crash is obvious.

```markdown
**Safe to delegate:** <areas whose promises are trusted>
**Not yet:** <areas with serious gaps>

| # | Promise (source) | Status | Evidence | Check to add |
|---|---|---|---|---|
| 1 | At most three reasons (spec, "The verdict") | Weak | Raised the limit to 4 in `verdict.py:41`; all 12 tests passed | pytest: four reasons in, first three out |

**Wrong today:** <promises the current code already breaks, with the input that shows it>
**Questions for the owner:** <promises that are unclear or that the code contradicts>
**Not checked:** <promises you left unproven, and why>
```

Keep the table to the gaps worth fixing, usually ten or fewer, and count the rest in one line. Say plainly if there are no serious gaps. If the next step is a refactor, also suggest saving the real output for a few known inputs now, to compare afterwards.

Stop there unless you were also asked to write the tests. The owner should review the list first, because a missing or misunderstood promise costs the most to find later. When asked to continue, close one gap at a time with `agent-skills:test-driven-development`. Watch each new test fail against a deliberate mistake before you keep it. If a new test fails on the real code, find out whether the test or the code is wrong, and never weaken the test to make it pass.
