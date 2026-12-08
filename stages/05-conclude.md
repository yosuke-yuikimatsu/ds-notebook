# Stage 5: Conclude

A number without context is not a result. Read this file before you write a takeaway, before you report a number the user will act on, and when you inherit someone's numbers.

## Inputs
- The cells and outputs of stages 3-4, the plan's agreed target or threshold.
- `<skill-dir>/references/interpretation.md`: read section 1 (the checklist, with the segment snippet) and the section for your kind of result (CIs and paired tests, classifiers and judges, latency).

## Inherited numbers

When you inherit someone's numbers, check how they were computed, and on what code, model and data version, before you interpret them. A correction of someone's conclusion is a result too: its takeaway covers all six points below, including where it fails.

## Process

After each cell that produces a result the user will act on, add a markdown cell, in the user's language, that covers:

1. **What was measured**: the metric, n, which data (period, slice, filters), where the labels come from.
2. **Against what**: a baseline (majority class, the previous version, random, human agreement). A metric without a reference point means nothing.
3. **How sure**: a 95% CI (Wilson for proportions, bootstrap for anything else). For A vs B on the same items, a paired test (McNemar or paired bootstrap). Say whether the difference is larger than the noise.
4. **Can it be trusted**: the error/timeout/None rate of the calls and how they entered the metric. Dropping failures inflates the metric. So in the headline number a missing answer counts as wrong, or the coverage stands right next to it, and the answered-only number comes second. When two systems are compared and one answers less often, compare them on the common rows (paired), and also with each system's misses counted as errors. Then the class balance, duplicates or leakage, and how the sample differs from prod.
5. **Where it fails**: 5-10 concrete failures grouped into patterns, with counts, and the costly error broken down by segment. An average hides the segment where the system breaks. Start with the categorical columns the data already has (question or topic, channel, class), then derived ones (text length). For each segment, compare its error rate with the overall rate: a segment that holds 60% of the errors and 60% of the rows is not a pattern. Name a segment only when its rate clearly differs, with the counts. Per-class metrics when classes differ in cost.
6. **So what**: what it means for the user's decision, measured against the agreed target or threshold; what is still unknown; the next step.

Write calibrated claims: "On 412 prod requests (Nov 1-15), accuracy 0.81 [0.77; 0.85] vs a majority baseline of 0.64; most errors are X" and not "the model works well".

## Double-check the headline number

Before you report a number the user will act on (the headline metric, an A-vs-B difference), have `nb-checker` recompute it from the raw inputs without reading your cells. A MISMATCH is a failed check: find the cause before you report.

```
nb-checker
Claim: <the number and its meaning, e.g. "v2 accuracy 0.792 on 400 rows, a missing answer counts as wrong">
Definition: <how it must be computed>
Inputs: <raw files: data/x.csv (columns); tmp/<task>/res.parquet (nbk dump of `res`)>
Work only in tmp/<task>/check-<slug>/. Do not read the notebook's code cells.
Return: VERDICT (MATCH | MISMATCH | CANNOT CHECK) / MINE / DIFF / NOTES / FILES
```

## Exit check: finishing a turn

Done means: every step in plan.md (if there is one) is ticked and has a ledger line; the takeaway covers the six points; your cells ran in order in the live kernel and show their outputs; `$NBK show nb.ipynb` reports no error outputs. When re-running is cheap (results cached), also run `$NBK run nb.ipynb all --restart` to prove the notebook runs top to bottom. Set plan.md Status to `done`.

Then tell the user, in a few lines: what you did (cell numbers), the key numbers and the takeaway, and what you did not run or check (for example "full 10k run not started, ETA 40 min"). Do not paste large outputs into the chat; they are in the notebook.
