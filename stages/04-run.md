# Stage 4: Run the expensive steps

A `RUN` step sends the full data, or a long batch, through a slow or paid client or model. It runs only after the cells it uses passed their checks on a small sample in stage 3.

## Inputs
- The `RUN` steps of plan.md with their ETA and checks; the seconds per call measured in stage 1 or 3.
- `<skill-dir>/references/patterns.md`: append as you go and resume, concurrency without losing errors, timing and ETA.
- `<skill-dir>/SKILL.md`, sections "Rules for every stage" and "nbk" (`$NBK` is the NBK line of plan.md, or the command nb_doctor printed): read them again if they are no longer in your context.

## Process
- **Recheck the ETA** from the measured seconds per call and the row count. If it is over ~10 minutes and the user has not agreed to it, ask first.
- **Cache as you go.** Append each result to `data/cache/<name>.jsonl` (or parquet when it is written once), next to the data and not in `tmp/`: `tmp/` is disposable, and the notebook must still run after it is cleaned. A re-run skips the ids already in the cache, so a kernel restart or a timeout does not cost the calls already made. Ask before committing a large cache file.
- **Keep errors loud.** Record every failure with `repr(e)` in the cache, print the first traceback in full, and count the errors by type at the end. One failed row does not stop the run; all rows failing does.
- **Long runs.** If the run takes longer than your shell tool allows, run the cell with nbk in a background shell (`$NBK run nb.ipynb 12 > tmp/<task>/run12.log 2>&1 &`) and watch the cache file and the log. Concurrency only when the API allows parallel calls and the sequential ETA is too long.

## Outputs
- The cache file and a cell that loads it; the counts in the cell output.

## Exit check
- Rows in = ok + errors; the error rate and the output distribution are close to the small batch (a big change is a failure: find the cause before you go on).
- The cells downstream of the cache were re-run on the full results.
- The step is ticked in plan.md and logged in the ledger (rows, errors, minutes).

Next: steps left in plan.md -> set Stage to `3 build` and go on with `<skill-dir>/stages/03-build.md`. No step left -> set Stage to `5 conclude` and read `<skill-dir>/stages/05-conclude.md`.
