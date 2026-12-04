---
name: ds-notebook
description: R&D data-science work in Jupyter notebooks (.ipynb) - planning a notebook or a new section, EDA, evaluating models, LLM judges, classifiers or external APIs on real/prod data, metrics, error analysis, research questions and interpreting results. Explores first in throwaway tmp/ scripts (real calls, docs checked against code), proposes options for the stack, cells, experiments and data layout with a step plan in which every step has an expected result, waits for agreement, then builds the notebook step by step, checking each step and logging it in a ledger. Creates, edits and runs notebooks and inspects kernel variables with the bundled nbk script, uses subagents to explore and to double-check numbers, writes no mocks or test suites, and writes evidence-based conclusions. Use it whenever the user works in a notebook, wants to plan one, or asks to evaluate, measure, compare, explore or explain data or model results in a DS/ML project, even if they never say "notebook", and for notebook "setup"/"doctor".
---

# DS notebook R&D

The notebook is the deliverable. The user reads its cells and outputs top to bottom; nobody will maintain tests, mocks or helper modules around it, and no other code will ever call it. What counts is a correct answer on real data, in short cells the user can re-run and read. Getting there has two halves: find out how the data and the clients really behave in throwaway scripts, then build the notebook in small steps, each checked against an expected result. Every rule below follows from that.

`<skill-dir>` below is the folder that contains this file.

## The workflow

| Stage | Where | Ends with |
|---|---|---|
| 1. Explore | scripts in `tmp/<task>/`, `nbk exec`, scouts | facts checked by code or a real call; what is still unknown |
| 2. Propose | chat + `tmp/<task>/plan.md` | options, contracts, a step plan with a check per step. **Stop until the user agrees** |
| 3. Build | the notebook, one step at a time | every step run, compared with its check, logged in the ledger |
| 4. Conclude | markdown cells in the notebook | interpretation; the cells run in order without errors |

`<task>` is a short slug for the piece of work (`decisions-eval`). The notebook is not changed in stages 1-2.

Scale it to the request:
- A new question, notebook or section, a new client, model or dataset: all four stages.
- The user said in so many words to go ahead without review ("делай сразу, без согласования", "plan approved"): stage 2 is short (plan.md with steps and checks, no options); quote their words in its Status and go on. A request that names the data, the client and the metric ("посчитай accuracy на prod_sample") is not that: it says what to measure, not how the cells, experiments and data layout will look. Propose and stop.
- A small follow-up in a settled notebook (1-3 cells, nothing new to agree on, e.g. "add a slice by channel"), or a request that asks you to finish or fix something already there ("если надо, досчитай и запиши вывод"): no plan.md; still say the expected result before you run, then compare.
- A side question ("max tokens of the API?", "latency of the judge?"): a scout (see Subagents), or the same work yourself by the scout's rules. Then ask whether the answer should go into the notebook. The notebook is not touched.

## Setup

Run this on first use in a project, when the user says "setup"/"doctor", or when nbk cannot start a kernel. Run it from the project root, with the project's Python:

```bash
python <skill-dir>/scripts/nb_doctor.py --notebook path/to/nb.ipynb
```

It checks the kernel packages, starts a test kernel, inspects the notebook, `tmp/` (must be git-ignored), the `nb-scout` and `nb-checker` subagents, the `/nb-setup` command and companion skills, and prints the nbk command line for this project. `--fix` git-ignores `tmp/` and installs the subagents and the command into `./.qwen/`. Ask the user before running `--fix`.

## nbk: create, edit and run notebooks

Your harness cannot execute notebook cells. `nbk` runs them in a persistent Jupyter kernel and prints what happened, full tracebacks included. It also creates and edits notebooks and shows the kernel's variables.

```bash
NBK="python <skill-dir>/scripts/nbk.py"     # use the project's python; the kernel runs on it
$NBK new nb.ipynb --title "Title"            # a new notebook (refuses if it exists)
$NBK show nb.ipynb                           # map: index, cell id, [exec count], ERR flag, first line
$NBK show nb.ipynb 7                         # full source + outputs of cell 7
$NBK add nb.ipynb - --after 7 --run <<'EOF'  # insert a code cell after cell 7 and run it
df = pd.read_csv("../data/x.csv")
EOF
$NBK add nb.ipynb - --md <<'EOF'             # a markdown cell at the end
## Section title
EOF
$NBK edit nb.ipynb 8 - --run <<'EOF'         # replace the source of cell 8 and run it
...
EOF
$NBK rm nb.ipynb 9                           # delete a cell (only one you wrote)
$NBK run nb.ipynb 3-9                        # run cells in order; stops at the first error (exit code 1)
$NBK run nb.ipynb 12-                        # from cell 12 to the end; `all` = every code cell
$NBK run nb.ipynb all --restart              # fresh kernel, the whole notebook top to bottom
$NBK vars nb.ipynb                           # the kernel's variables: type, shape, preview
$NBK vars nb.ipynb df 'res.error' client     # a closer look at objects
$NBK dump nb.ipynb res tmp/<task>/res.parquet  # save a variable for scripts and subagents
$NBK exec nb.ipynb 'df.dtypes'               # probe the kernel; nothing is saved
$NBK restart nb.ipynb                        # also: stop nb.ipynb, ps
```

- Use `--file tmp/<task>/cell.py` instead of `- <<'EOF'` where the shell has no heredocs (PowerShell). Your harness's notebook tool (Qwen Code `notebook_edit`, Claude Code `NotebookEdit`) also works for edits. Never edit the .ipynb JSON by hand. nbk rewrites the file; if your edit tool says it changed, re-read it.
- After each cell, `run` prints a `[vars]` line: the variables the cell created, changed or deleted, with type and shape (`new: df (DataFrame 400x3)`). Compare it with the step's check.
- `vars NB expr` shows a DataFrame's dtypes, nulls, unique counts and head; a Series' value counts; an object's attributes and methods; an exception's attributes. Use it to inspect real objects instead of adding print cells.
- The kernel starts with cwd = the notebook's folder and keeps its variables between calls. When nbk prints `NEW KERNEL`, the state is empty: run the cells from the top (imports, data loading) before the one you need.
- `exec` runs in the notebook's namespace. Use it to look; a state change the notebook depends on belongs in a cell.
- Cells you did not write in this session belong to the user or a colleague: do not edit or delete them. Add your cells after them; if their conclusion is wrong, say so in a new cell.
- Output is cut to 60 lines per cell (`--max-lines N` for more). Images are saved to files and their paths printed; if you cannot see images, print the numbers behind the plot. `--timeout` defaults to 600 s per cell.

## 1. Explore in tmp/

Know how the data, the client and the model really behave before you design cells. Exploring needs no approval, and nothing from it goes into the notebook yet.

- Work in `tmp/<task>/` (git-ignored). Write throwaway probe scripts there, one question per script (`01_one_call.py`, `02_data.py`), run them with the project's python, print raw results. They can be rough. Put no scripts anywhere else in the repo, and never import from `tmp/` in the notebook.
- **Read the real code** of what you will call: `inspect.signature`, `inspect.getsource`, the package source. Check the parameter types (how choices, labels and options are encoded), the return type and field names, and what malformed input does.
- **Read the docs as claims.** README, docs/, Confluence exports drift from the code. A limit, a format or a field name from the docs is a fact only after the code or a real call confirms it. Where they disagree, the code and the call win; tell the user.
- **One real call** with one real row: print `type(resp)` and `repr(resp)`, and check that every field you will use is filled (not None, empty or a default). Then a small batch (5-20 rows): value counts of the outputs, the null and error rate, seconds per call, and from that the ETA of the full run.
- **Look at the data**: shape, dtypes, nulls, duplicates, where the labels come from and their values, and what is not in the data at all.
- **Probes, not answers.** Stage 1 checks that things work; it does not answer the question. Keep calls to one row plus a 5-20 row batch, and compute no metric that answers the user's question (accuracy, agreement, a comparison) before they agree on the plan. A number produced before the design is agreed is easy to take for the result, and it pulls the plan toward whatever was cheap to compute. Side questions are the exception: there the measurement is the answer.
- Independent questions can go to scouts in parallel (see Subagents) while you read.
- No mocks. If the real thing is unreachable (credentials, VPN, quota), stop and give the user the full error and what you need from them. A mock that passes proves nothing about the real client: that is how a "fully tested" pipeline ships with a client that returns None for every answer.

## 2. Propose, then wait for agreement

Write `tmp/<task>/plan.md` (template below) and give the user its short version in chat:

1. **Framing**: Question (and the decision it informs), Data, Method, Metrics, Known, Unknown, Questions.
   - Question: the user's question in their own words, copied as is. If the data or the tools do not fit it, keep the question anyway and put the gap into Unknown and Questions ("the repo has no labelled bot answers: where do we get them?"). Never rewrite it into a question the available data can answer.
   - Metrics: the primary metric, its baseline, and the target or threshold that would change the decision. If the user has not given a target or threshold, do not choose one silently: it is an Unknown and a Question (propose a value and say why).
   - Known: only what you checked in stage 1, each with how (read `Client.predict`, made one call, counted rows). What the docs say and you did not check is Unknown: "docs say 1024 tokens; not checked".
   - Unknown: what you still do not know, and how it gets resolved (a probe, or a question).
   - Questions: only what blocks the work or changes the design, at most 5.
2. **Options** for each decision that has real alternatives: the stack (libraries; how the client is called: one by one, threads, batches), the cell design (sections and cells of the notebook), the experiments (which runs, sample sizes, ETA), the data layout (tables, columns, cache files). Give 2-3 options with the trade-off and your recommendation. Where there is one sensible way, state it; do not invent alternatives.
3. **Contracts**, from what you checked in stage 1: what each part of the notebook must produce. Data: the table's name, columns and dtypes, allowed values, key, row count. Client: the call, how inputs are encoded, the output fields, the failure modes (errors, None, limits) and how they count in the metric.
4. **Steps** in notebook order. A step is 1-3 cells. Each step has a check: the expected result as numbers or conditions you can compare with the output. Expensive runs (full prod runs, long batches) are separate steps with their ETA.

Then stop. End your reply with the questions and ask whether the user agrees with the plan and the recommended options. Do not write notebook cells before they agree. Agreement can be partial ("ok, but threshold 0.8"): update plan.md, then build.

**Do not swap the question for one you can compute.** When the data or labels for the question are missing, say so. Do not substitute other labels, another dataset or another use of the model just to have numbers. A number for a different question looks like an answer, and the user may act on it.

## 3. Build the notebook step by step

Work that belongs to a topic goes into the notebook where that topic already lives, as a new section at the end; do not start a notebook for every question. Use `nbk new` only when the topic has no notebook yet. The section opens with a markdown cell: the question, the data and the metric in 3-5 lines.

For each step of the plan, in order:

1. Write the step's cells: the simplest code for this task (see "Simple code"), not the probe script pasted in.
2. Run them with nbk.
3. Compare the output with the step's check, expected against actual. Put the contract's invariants into the cell as one-line asserts (`assert df.id.is_unique`, `assert set(df.label) <= LABELS`, `assert len(merged) == len(df)`), so every re-run checks them again; print the numbers the check needs.
4. Tick the step in plan.md and append a ledger line.
5. Only then start the next step.

When the actual result differs from the expected one, stop: do not start the next step. Find the cause (read the traceback bottom up, look at the real object with `nbk vars`, read the source of the failing function), fix the cell in place, re-run it and the cells downstream, and log the failure and the fix. If the fix changes a contract, the plan or something the user agreed on, tell the user before you go on. A check that passes with a suspicious result is a failure: all None, a single class, a NaN metric, 0 rows after a join, 100% agreement.

Before an expensive step, recheck its ETA; if it is over ~10 minutes and the user has not agreed to it, ask. For long runs, append results to a file as you go ([references/patterns.md](references/patterns.md)).

### plan.md

````markdown
# <task>
Notebook: notebooks/x.ipynb, new section "<name>"
Status: proposed | agreed: "<the user's words>" | done

## Framing
Question: ...    Data: ...    Method: ...    Metrics: ...
Known: <fact> (how it was checked)
Unknown: <what> -> <how it gets resolved>
Questions: <for the user, at most 5>

## Decisions
<before agreement: the options and your recommendation; after: what was chosen>

## Contracts
- `df` (step 1): columns id:int, text:str, label in {approve, reject, escalate, request_docs}; 400 rows; id unique; text not null
- client (step 2): `Client.predict_choices(text, choices=[Choice(id, text)])` -> Prediction with decision.id in the choice ids; DecisionsAPIError(413) above 512 tokens; an error or None counts as a wrong answer

## Steps
- [ ] 1. Load the data -> cells "Data"
      check: df 400x3, the contract holds, label counts printed
- [ ] 2. One real call per class -> cell "Client"
      check: 4/4 decisions not None, every id in the choices

## Ledger
<!-- the last section of the file: append one line per attempt at the end; never rewrite old lines -->
- step 1 | ok | cells 12-13 | df 400x3, ids unique, 0 null text, 4 classes: as expected
- step 2 | FAIL | cell 14 | decision None 4/4 (expected ids): choices passed as strings have no ids; fixed to Choice(id, text); re-run 4/4 ok
````

## Where things go

| What | Where |
|---|---|
| Probes, experiments and doc checks before the design is agreed | scripts in `tmp/<task>/` |
| The plan, the contracts, the ledger | `tmp/<task>/plan.md` |
| A look at the kernel's state | `nbk vars`, `nbk exec`: no trace |
| An agreed step of the analysis, a result and its takeaway | cells in the notebook |
| A cache of expensive results that the notebook reads | `data/cache/`, not `tmp/` |
| A side question | a scout, in `tmp/<task>/<slug>/` |
| Code reused by several notebooks, when the user asks to extract it | a module, only then |

Never put these in the repo unless the user asks for them: test files, mock/fake/stub clients, helper .py scripts outside `tmp/`, README, summary, spec or design .md files. Nobody maintains them, and after a few of them neither you nor the user knows which file holds the truth. Existing modules in the repo are fine to import.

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
- Use the libraries: pandas (`groupby`, `crosstab`, `merge(validate=...)`), `sklearn.metrics`, `scipy.stats`, `statsmodels`. Do not hand-roll metrics.
- Cache expensive results (API responses, model scores) to parquet/jsonl, so a kernel restart does not re-hit the API. A cache the notebook reads goes next to the data (`data/cache/x.parquet`), not into `tmp/`: `tmp/` is disposable, and the notebook must still run after it is cleaned. Ask before committing a large cache file.
- Fix your own broken cell in place; do not append a "fixed" copy and leave the broken one behind. Delete your own cells that no longer serve the story.
- With ponytail installed, its ladder applies to cell code, and `# shortcut: <limit>, <when to upgrade>` marks a deliberate shortcut such as "sample of 300 rows". pstack's prove-it-works and explain-the-number principles are this skill's checks and interpretation.

## Subagents

Only you edit the notebook and run its cells: one writer keeps the file and the kernel's state consistent. Subagents work in their own folders under `tmp/<task>/` with plain python scripts; they cannot see the kernel, so give them data as files (`nbk dump`). Dispatch them with your harness's subagent tool (Qwen Code: the installed subagent by name; otherwise a general subagent with the same brief) and keep working meanwhile.

| Subagent | Use it for |
|---|---|
| `nb-scout` | One question that needs reading and experiments. In stage 1, several independent ones in parallel ("how does the client encode choices", "what is in data/x.csv", "the max input size"); later, side questions |
| `nb-checker` | Before you report a number the user will act on (the headline metric, an A-vs-B difference): it recomputes the number from the raw inputs without reading your cells. A MISMATCH is a failed check |
| a review skill | Code review on request (thermo-nuclear-code-quality-review, ponytail-review): `jupyter nbconvert --to script nb.ipynb --output-dir tmp/review`, then point the reviewer at that file. thermo-nuclear-code-quality-review runs only when the user invokes it: suggest it, do not wait for it |

Briefs:

```
nb-scout
Question: <one sentence>
Context: notebook <path>; client: <class, constructor args, env vars>; data: <path, columns>
Work only in tmp/<task>/<slug>/. Do not edit the notebook or other repo files. Real client and data, no mocks.
Return: ANSWER (1-2 lines) / EVIDENCE (numbers, n, method) / SNIPPET (<= 15 lines, optional) / CAVEATS / FILES

nb-checker
Claim: <the number and its meaning, e.g. "v2 accuracy 0.792 on 400 rows, a missing answer counts as wrong">
Definition: <how it must be computed>
Inputs: <raw files: data/x.csv (columns); tmp/<task>/res.parquet (nbk dump of `res`)>
Work only in tmp/<task>/check-<slug>/. Do not read the notebook's code cells.
Return: VERDICT (MATCH | MISMATCH | CANNOT CHECK) / MINE / DIFF / NOTES / FILES
```

When a scout answers a side question, give the user the answer with its evidence, then ask whether it should go into the notebook and propose where. Default to not adding: the notebook tells one story.

Without a subagent tool, do the work yourself in the same folders: first read the subagent's file (`<skill-dir>/agents/nb-scout.md` or `nb-checker.md`) and follow its rules. They are what make the answer trustworthy: for latency, warm up, then n >= 20 calls with p50/p95, and report the one-off load or first-call cost separately; for a limit, find the boundary with real calls and give the last value that works and the first that fails. Then give the user the answer in the report's form and ask about the notebook, as above.

## 4. Interpreting results

A number without context is not a result. After each cell that produces a result the user will act on, add a markdown cell, in the user's language, that covers:

1. **What was measured**: the metric, n, which data (period, slice, filters), where the labels come from.
2. **Against what**: a baseline (majority class, the previous version, random, human agreement). A metric without a reference point means nothing.
3. **How sure**: a 95% CI (Wilson for proportions, bootstrap for anything else). For A vs B on the same items, a paired test (McNemar or paired bootstrap). Say whether the difference is larger than the noise.
4. **Can it be trusted**: the error/timeout/None rate of the calls and how they entered the metric. Dropping failures inflates the metric. So in the headline number a missing answer counts as wrong, or the coverage stands right next to it, and the answered-only number comes second. When two systems are compared and one answers less often, compare them on the common rows (paired), and also with each system's misses counted as errors. Then the class balance, duplicates or leakage, and how the sample differs from prod.
5. **Where it fails**: 5-10 concrete failures grouped into patterns, with counts, and the costly error broken down by segment. An average hides the segment where the system breaks. Start with the categorical columns the data already has (question or topic, channel, class), then derived ones (text length). For each segment, compare its error rate with the overall rate: a segment that holds 60% of the errors and 60% of the rows is not a pattern. Name a segment only when its rate clearly differs, with the counts. Per-class metrics when classes differ in cost.
6. **So what**: what it means for the user's decision, measured against the agreed target or threshold; what is still unknown; the next step.

Write calibrated claims: "On 412 prod requests (Nov 1-15), accuracy 0.81 [0.77; 0.85] vs a majority baseline of 0.64; most errors are X" and not "the model works well". When you inherit someone's numbers, check how they were computed, and on what code, model and data version, before you interpret them. A correction of someone's conclusion is a result too: its takeaway covers all six points, including where it fails. Snippets and pitfalls: [references/interpretation.md](references/interpretation.md).

## Finishing a turn

Done means: every step in plan.md (if there is one) is ticked and has a ledger line; your cells ran in order in the live kernel and show their outputs; `$NBK show nb.ipynb` reports no error outputs. When re-running is cheap (results cached), also run `$NBK run nb.ipynb all --restart` to prove the notebook runs top to bottom. Then tell the user, in a few lines: what you did (cell numbers), the key numbers and the takeaway, and what you did not run or check (for example "full 10k run not started, ETA 40 min"). Do not paste large outputs into the chat; they are in the notebook.

## Process skills and notebooks

Workflow skills built for application code (for example superpowers' brainstorming, writing-plans, test-driven-development, subagent-driven-development) bring spec files, test suites and mock-based isolation that do not fit notebook R&D. The user installed this skill to replace them for notebook work; their discipline stays, in this form:

| Process skill says | In a notebook |
|---|---|
| brainstorm, then write a design spec | stages 1-2: explore in `tmp/`, then the framing, options and contracts in `tmp/<task>/plan.md`. No spec files in the repo |
| write an implementation plan | the Steps of plan.md: small steps, each with a check |
| write a failing test first | write the step's expected result before you run it |
| a fresh subagent per task, then review | you build the notebook yourself, step by step; subagents explore and recompute key numbers |
| verify before claiming completion | the ledger: every step compared with its check |
| isolate with mocks | call the real thing |

The approval gate stays: present the plan and wait for a yes before you build. Outside notebook work, those skills apply as usual.
