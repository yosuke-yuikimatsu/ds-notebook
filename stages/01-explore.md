# Stage 1: Explore in tmp/

Know how the data, the client and the model really behave before you design cells. Exploring needs no approval, and nothing from it goes into the notebook yet.

## Inputs
- The user's question, in their words: copy it into facts.md first.
- The code of everything you will call (the client, the model wrapper), the data files, the docs.
- `<skill-dir>/SKILL.md`, sections "Rules for every stage" and "nbk" (`$NBK` is the NBK line of plan.md, or the command nb_doctor printed): read them again if they are no longer in your context.

## Process
- Work in `tmp/<task>/` (git-ignored). Write throwaway probe scripts there, one question per script (`01_one_call.py`, `02_data.py`), run them with the project's python, print raw results. Edit an existing probe script in place when refining it; do not spawn `_v2`/`_fix` copies. They can be rough. Put no scripts anywhere else in the repo.
- **Read the real code** of what you will call: `inspect.signature`, `inspect.getsource`, the package source. Check the parameter types (how choices, labels and options are encoded), the return type and field names, and what malformed input does.
- **Read the docs as claims.** README, docs/, Confluence exports drift from the code. A limit, a format or a field name from the docs is a fact only after the code or a real call confirms it. Where they disagree, the code and the call win; tell the user.
- **One real call** with one real row: print `type(resp)` and `repr(resp)`, and check that every field you will use is filled (not None, empty or a default). Then a small batch (5-20 rows): value counts of the outputs, the null and error rate, seconds per call, and from that the ETA of the full run.
- **Print errors whole.** When a probe fails, print `repr(e)` and the response body, not only the status code: the detail ("513 tokens > 512") is the fact you need, and the unit of a limit is in it.
- **Look at the data**: shape, dtypes, nulls, duplicates, where the labels come from and their values, and what is not in the data at all.
- **Probes, not answers.** Stage 1 checks that things work; it does not answer the question. Keep calls to one row plus a 5-20 row batch, and compute no metric that answers the user's question (accuracy, agreement, a comparison) before they agree on the plan. A number produced before the design is agreed is easy to take for the result, and it pulls the plan toward whatever was cheap to compute. Side questions are the exception: there the measurement is the answer.
- Independent questions can go to scouts, several in one message: they run in parallel. Copy each scout's ANSWER and EVIDENCE into facts.md, with its report path in `how:`, and log its verdict in the ledger.

## Scouts

```
nb-scout
Question: <one sentence>
Context: notebook <path>; client: <class, constructor args, env vars>; data: <path, columns>
Work only in tmp/<task>/scout-<slug>/. Do not edit the notebook or other repo files. Real client and data, no mocks.
Return: ANSWER (1-2 lines) / EVIDENCE (numbers, n, method) / SNIPPET (<= 15 lines, optional) / CAVEATS / FILES; write the same to report.md in your folder
```

## Side questions

A side question ("max tokens of the API?", "latency of the judge?") goes to a scout, or you do the same work yourself by the scout's rules (`<skill-dir>/agents/nb-scout.md`). Those rules make the answer trustworthy: for latency, warm up, then n >= 20 calls with p50/p95, and report the one-off load or first-call cost separately; for a limit, find the boundary with real calls and give the last value that works and the first that fails. Give the user the answer with its evidence, then ask whether it should go into the notebook and propose where. Default to not adding: the notebook tells one story. The notebook is not touched.

## Outputs
- Probe scripts in `tmp/<task>/`; scout folders with their `report.md`; their verdicts in `tmp/<task>/ledger.md`.
- `tmp/<task>/facts.md`: what the design and the cells may rely on. Every later stage takes calls, fields, limits and data facts from this file only. A contract that is not in it gets probed and added, not guessed.

```markdown
# Facts: <task>
Question (the user's words): ...

## Checked
- <fact> | how: <ran tmp/<task>/02_call.py / read client.py:40-58 / counted rows> | evidence: `<the printed output, copied>`
- POST /v1/route needs header X-Api-Key | how: ran 01_auth.py | evidence: `401 {"detail": "invalid or missing X-Api-Key"}` with Bearer, `200` with X-Api-Key
- texts over 512 tokens fail | how: ran 03_limit.py, 510..516 | evidence: `DecisionsAPIError(status=413, detail='input too long: 513 tokens > 512')`

## Docs say, not checked
- <claim> (<source>)

## Unknown
- <what> -> <how it gets resolved: a probe or a question to the user>
```

Copy the evidence from the output; do not retell it. A fact the notebook's code depends on (a call, a field, a limit, a label set) needs a run behind it, not only reading code. A fact without evidence goes under Unknown.

## Exit check
- facts.md exists; every Checked line has its evidence; what the docs say and you did not check is listed apart.
- No metric that answers the question was computed. The notebook is unchanged.

Next: `<skill-dir>/stages/02-design.md`.
