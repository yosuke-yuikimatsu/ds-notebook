# Stage 1: Explore in tmp/

Know how the data, the client and the model really behave before you design cells. Exploring needs no approval, and nothing from it goes into the notebook yet.

## Inputs
- The user's question, in their words.
- The code of everything you will call (the client, the model wrapper), the data files, the docs.

## Process
- Work in `tmp/<task>/` (git-ignored). Write throwaway probe scripts there, one question per script (`01_one_call.py`, `02_data.py`), run them with the project's python, print raw results. They can be rough. Put no scripts anywhere else in the repo.
- **Read the real code** of what you will call: `inspect.signature`, `inspect.getsource`, the package source. Check the parameter types (how choices, labels and options are encoded), the return type and field names, and what malformed input does.
- **Read the docs as claims.** README, docs/, Confluence exports drift from the code. A limit, a format or a field name from the docs is a fact only after the code or a real call confirms it. Where they disagree, the code and the call win; tell the user.
- **One real call** with one real row: print `type(resp)` and `repr(resp)`, and check that every field you will use is filled (not None, empty or a default). Then a small batch (5-20 rows): value counts of the outputs, the null and error rate, seconds per call, and from that the ETA of the full run.
- **Look at the data**: shape, dtypes, nulls, duplicates, where the labels come from and their values, and what is not in the data at all.
- **Probes, not answers.** Stage 1 checks that things work; it does not answer the question. Keep calls to one row plus a 5-20 row batch, and compute no metric that answers the user's question (accuracy, agreement, a comparison) before they agree on the plan. A number produced before the design is agreed is easy to take for the result, and it pulls the plan toward whatever was cheap to compute. Side questions are the exception: there the measurement is the answer.
- Independent questions can go to scouts in parallel while you read.

## Scouts

```
nb-scout
Question: <one sentence>
Context: notebook <path>; client: <class, constructor args, env vars>; data: <path, columns>
Work only in tmp/<task>/<slug>/. Do not edit the notebook or other repo files. Real client and data, no mocks.
Return: ANSWER (1-2 lines) / EVIDENCE (numbers, n, method) / SNIPPET (<= 15 lines, optional) / CAVEATS / FILES
```

## Side questions

A side question ("max tokens of the API?", "latency of the judge?") goes to a scout, or you do the same work yourself by the scout's rules (`<skill-dir>/agents/nb-scout.md`). Those rules make the answer trustworthy: for latency, warm up, then n >= 20 calls with p50/p95, and report the one-off load or first-call cost separately; for a limit, find the boundary with real calls and give the last value that works and the first that fails. Give the user the answer with its evidence, then ask whether it should go into the notebook and propose where. Default to not adding: the notebook tells one story. The notebook is not touched.

## Outputs
- Probe scripts in `tmp/<task>/`.
- Known: each fact with how it was checked (read `Client.predict`, made one call, counted rows). Unknown: what you still do not know, and how it gets resolved. Both go into the Framing of plan.md in stage 2.

## Exit check
- Every fact the design will rely on was checked by code or a real call; what the docs say and you did not check is listed as unknown.
- No metric that answers the question was computed. The notebook is unchanged.

Next: `<skill-dir>/stages/02-design.md`.
