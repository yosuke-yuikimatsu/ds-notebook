# Stage 5: Conclude

A number without context is not a result. Read this file before you write a takeaway, before you report a number the user will act on, and when you inherit someone's numbers.

## Inputs
- The cells and outputs of stages 3-4, the plan's agreed target or threshold.
- `<skill-dir>/references/interpretation.md`: the section for your kind of result (1 CIs and paired tests, 2 classifiers and judges, 3 latency), and 4-5 (pitfalls, wording).
- `<skill-dir>/SKILL.md`, sections "Rules for every stage" and "nbk" (`$NBK` is the NBK line of plan.md, or the command nb_doctor printed): read them again if they are no longer in your context.

## Inherited numbers

When you inherit someone's numbers, check how they were computed, and on what code, model and data version, before you interpret them. A correction of someone's conclusion is a result too: its takeaway covers all six points below, including where it fails.

## Process

After each cell that produces a result the user will act on, add a markdown cell, in the user's language, that covers:

1. **What was measured**: the metric, n, which data (period, slice, filters), where the labels come from.
2. **Against what**: a baseline (majority class, the previous version, random, human agreement). A metric without a reference point means nothing.
3. **How sure**: a 95% CI (Wilson for proportions, bootstrap for anything else). For A vs B on the same items, a paired test (McNemar or paired bootstrap). Say whether the difference is larger than the noise.
4. **Can it be trusted**: the error/timeout/None rate of the calls and how they entered the metric. Dropping failures inflates the metric. So in the headline number a missing answer counts as wrong, or the coverage stands right next to it, and the answered-only number comes second. When two systems are compared and one answers less often, compare them on the common rows (paired), and also with each system's misses counted as errors. Then the class balance, duplicates or leakage, and how the sample differs from prod.
5. **Where it fails**: 5-10 concrete failures grouped into patterns, with counts, and the costly error broken down by segment. An average hides the segment where the system breaks. Start with the categorical columns the data already has (question or topic, channel, class), then derived ones (text length). For each segment, compare its error rate with the overall rate: a segment that holds 60% of the errors and 60% of the rows is not a pattern. Name a segment only when its rate clearly differs, with the counts. Per-class metrics when classes differ in cost. Before you write that there is no segment, run this over the error flag (`err`: a missing answer counts as an error); a text column with 12 distinct values over 400 rows is a segment:
   ```python
   for col in [c for c in df.columns if 1 < df[c].nunique() <= 30 and c != "err"]:
       print(df.groupby(col)["err"].agg(rate="mean", n_err="sum", n="size").sort_values("rate", ascending=False).head(5), "\n")
   ```
6. **So what**: what it means for the user's decision, measured against the agreed target or threshold; what is still unknown; the next step.

Write calibrated claims: "On 412 prod requests (Nov 1-15), accuracy 0.81 [0.77; 0.85] vs a majority baseline of 0.64; most errors are X" and not "the model works well".

## Review before you report

When the takeaway is written, dispatch two subagents in one message, in the foreground, and wait for both:

- `nb-checker` recomputes the number the user will act on (the headline metric, an A-vs-B difference) from the raw inputs without reading your cells.
- `nb-reviewer` reads the notebook's cells and outputs and looks for wrong results, claims the outputs or the data do not support, contracts not in facts.md, and code that should not exist.

```
nb-checker
Claim: <the number and its meaning, e.g. "v2 accuracy 0.792 on 400 rows, a missing answer counts as wrong">
Definition: <how it must be computed>
Inputs: <raw files: data/x.csv (columns); tmp/<task>/res.parquet (nbk dump of `res`)>
Work only in tmp/<task>/check-<slug>/. Do not read the notebook's code cells.
Return: VERDICT (MATCH | MISMATCH | CANNOT CHECK) / MINE / DIFF / NOTES / FILES; write the same to report.md in your folder

nb-reviewer
Question: <the user's words>
Notebook: <path>; read it with `<the nbk command line> show <path> 0-`; do not run or edit its cells
Files: tmp/<task>/facts.md, tmp/<task>/plan.md, tmp/<task>/ledger.md, data: <paths>
Work only in tmp/<task>/review/ (review-2/ on a second run).
Return: VERDICT PASS | FIX, then findings: cell, evidence, smallest fix; write the same to report.md in your folder
```

Log both verdicts in the ledger with their report paths, MATCH and PASS included. A MISMATCH or a finding with evidence is a failed check: fix the cell or the takeaway, re-run what changed, and log the fix. A finding you reject gets a ledger line with the reason. No subagent tool: follow `<skill-dir>/agents/nb-checker.md` and `nb-reviewer.md` yourself, in that order.

## Outputs
- A markdown takeaway cell after each result cell the user will act on.
- `report.md` of nb-checker and nb-reviewer; in the ledger, their verdicts and what you did with each finding.
- Root `README.md` updated (created if missing) **after** `nb-checker` MATCH and `nb-reviewer` PASS: append or update one short entry for this notebook/task with the question, notebook link, main experiments run, key verified numbers (metric, n, baseline, CI/test), failure modes, and decision.
- plan.md Status `done`, and a few-line report in chat.

## Exit check: finishing a turn

Done means: every step in plan.md (if there is one) is ticked and logged in the ledger; the takeaway covers the six points; the ledger has the nb-checker and nb-reviewer verdicts and a line for each of their findings; root `README.md` documents the main experiments and verified results; `$NBK lint nb.ipynb --final` is clean; your cells ran in order in the live kernel and show their outputs; `$NBK show nb.ipynb` reports no error outputs. When re-running is cheap (results cached), also run `$NBK run nb.ipynb all --restart` to prove the notebook runs top to bottom. Set plan.md Status to `done`.

Then tell the user, in a few lines: what you did (cell numbers), the key numbers and the takeaway, and what you did not run or check (for example "full 10k run not started, ETA 40 min"). Do not paste large outputs into the chat; they are in the notebook.
