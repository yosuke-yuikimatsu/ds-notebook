# Stage 3: Build the notebook step by step

## Inputs
- `tmp/<task>/plan.md` with Status agreed (or, for a small follow-up, the expected result you stated), and `tmp/<task>/facts.md` when there is one.
- The notebook: work that belongs to a topic goes into the notebook where that topic already lives, as a new section at the end; do not start a notebook for every question. Use `nbk new` only when the topic has no notebook yet. The section opens with a markdown cell: the question, the data and the metric in 3-5 lines.
- `<skill-dir>/SKILL.md`, sections "Rules for every stage" and "nbk" (`$NBK` is the NBK line of plan.md, or the command nb_doctor printed): read them again if they are no longer in your context.

## Process

For each step of the plan, in order:

1. Write the step's cells in the shape the plan names (see "Simple code"), not the probe script pasted in. Calls, fields and limits come from facts.md; if the step needs one that is not there, probe it in tmp/ and add it to facts.md first.
2. Run them with nbk.
3. Compare the output with the step's check, expected against actual. Put the contract's invariants into the cell as one-line asserts (`assert df.id.is_unique`, `assert set(df.label) <= LABELS`, `assert len(merged) == len(df)`), so every re-run checks them again; print the numbers the check needs.
4. Tick the step in plan.md and append a line to `tmp/<task>/ledger.md`: `- step 2 | FAIL | cell 14 | decision None 4/4 (expected ids): choices passed as strings have no ids; fixed to Choice(id, text); re-run 4/4 ok`.
5. Only then start the next step.

When the actual result differs from the expected one, stop: do not start the next step. Find the cause (read the traceback bottom up, look at the real object with `nbk vars`, read the source of the failing function), fix the cell in place, re-run it and the cells downstream, and log the failure and the fix. If the fix changes a contract, the plan or something the user agreed on, tell the user before you go on. A check that passes with a suspicious result is a failure: all None, a single class, a NaN metric, 0 rows after a join, 100% agreement.

A `RUN` step (a full or expensive run): read `<skill-dir>/stages/04-run.md` first.

## Errors must be loud

```python
import traceback
rows, errors = [], []
for r in df.itertuples():
    try:
        resp = client.call(r.text)                      # the real call
        rows.append({"id": r.id, "pred": resp.label})   # fields you checked in stage 1
    except Exception as e:
        errors.append({"id": r.id, "error": repr(e)})
        if len(errors) == 1:
            traceback.print_exc()                       # the first failure in full
res, err = pd.DataFrame(rows), pd.DataFrame(errors)
print(f"ok={len(res)} errors={len(err)}"); print(err.error.value_counts().head())
assert len(res), "every call failed, see the traceback above"
```

- Never `except: pass`, never `print(e)` alone: `str(e)` is empty for many exceptions. Use `repr(e)`, the traceback, and `vars(e)` (or `nbk vars NB e`) when the message lives in attributes.
- Do not re-run unchanged code hoping it passes, and do not wrap a failing call in try/except to make it quiet.
- An error the user pastes beats your assumptions. Reproduce it with nbk first.

## Checks, not tests

No pytest and no test files. A check compares a real output with an expected result:

- after each transform: the shape, `head()`, null counts, value counts of the key columns, and the `[vars]` line;
- one-line `assert`s for invariants that would silently corrupt the result;
- 3-5 raw examples followed end to end (input, response, parsed value).

Run the cells you changed and the cells downstream of them, not the whole notebook after every edit: prod calls are slow and cost money.

## Simple code: the notebook is a thing in itself

A notebook answers one question on one dataset. It has no consumers, no interface to keep stable and no future callers, so its code should be simpler than production code. Write exactly what this task needs:

- The "client" for the task is the few lines that call the real thing on this data: an inline loop or a 3-line function. Not a class, not a reusable wrapper, not a module.
- No parameters, options or branches "for later". No handling of cases that do not occur in this data. No backwards compatibility, config objects, CLIs, logging setup, retry frameworks, type-heavy signatures or user-facing docstrings. Paths, column names and constants are hardcoded in the first cells.
- If you catch yourself designing for someone else (extensibility, other consumers, other datasets), stop: nobody else will run this code.
- One step per cell; a cell fits on a screen (about 30 lines). A markdown header per section. Top-level code; a function only when it is called twice or is the thing being evaluated.
- Use the libraries: pandas (`groupby`, `crosstab`, `merge(validate=...)`), `sklearn.metrics`, `scipy.stats`, `statsmodels`. Do not hand-roll metrics. Samples and joins: `<skill-dir>/references/patterns.md`.
- Cache expensive results (API responses, model scores) to parquet/jsonl in `data/cache/`, so a kernel restart does not re-hit the API.
- Fix your own broken cell in place; do not append a "fixed" copy and leave the broken one behind. Delete your own cells that no longer serve the story.
- The plan's "Do not add" list holds here too. A shortcut you take on purpose gets `# shortcut: <limit>, <when to upgrade>` ("sample of 300 rows"), as in ponytail; reviewers treat it as a decision, not a defect.

## Outputs
- The step's cells, run, with their outputs in the notebook; the step ticked in plan.md and logged in the ledger.

## Exit check
- Every build step is ticked and has a ledger line; no cell you wrote shows an error output.
- `$NBK lint NB` is clean: no cell left unrun, no duplicate or leftover cell, no class, mock, swallowed exception or retry facts.md does not justify, no file in the repo outside `tmp/` and `data/cache/`. Fix what it finds and log the run: `- lint | clean`, or each finding you keep and why. It cannot see logic errors: the review in stage 5 looks for those.

Next: a `RUN` step -> set Stage to `4 run` and read `<skill-dir>/stages/04-run.md`. No step left -> set Stage to `5 conclude` and read `<skill-dir>/stages/05-conclude.md` before you write any takeaway.
