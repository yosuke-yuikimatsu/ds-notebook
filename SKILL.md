---
name: ds-notebook
description: R&D data-science work in Jupyter notebooks (.ipynb) - planning a notebook or a new section, EDA, evaluating models, LLM judges, classifiers or external APIs on real/prod data, metrics, error analysis, research questions and interpreting results. Explores first in throwaway tmp/ scripts (real calls, docs checked against code), proposes options for the stack, cells, experiments and data layout with a step plan in which every step has an expected result, waits for agreement, then builds the notebook step by step, checking each step and logging it in a ledger. Creates, edits and runs notebooks and inspects kernel variables with the bundled nbk script, uses subagents to explore and to double-check numbers, writes no mocks or test suites, and writes evidence-based conclusions. Use it whenever the user works in a notebook, wants to plan one, or asks to evaluate, measure, compare, explore or explain data or model results in a DS/ML project, even if they never say "notebook", and for notebook "setup"/"doctor".
---

# DS notebook R&D

The notebook is the deliverable. The user reads its cells and outputs top to bottom; nobody will maintain tests, mocks or helper modules around it, and no other code will ever call it. What counts is a correct answer on real data, in short cells the user can re-run and read. Getting there has two halves: find out how the data and the clients really behave in throwaway scripts, then build the notebook in small steps, each checked against an expected result. Every rule below follows from that.

`<skill-dir>` below is the folder that contains this file.

## Stages: read the stage's file when you enter it

This file holds the rules for every stage. The rules for each stage are in its own file under `<skill-dir>/stages/`. **Read the stage's file when you enter the stage**, before its first action. Read it again when you are not sure of its rules, for example after the conversation was compressed. The files are short. Their rules are not repeated here.

| Stage | Read | Where the work happens | Ends with (the gate) |
|---|---|---|---|
| 1. Explore | `stages/01-explore.md` | scripts in `tmp/<task>/`, `nbk exec`, scouts | facts checked by code or a real call; what is still unknown |
| 2. Design | `stages/02-design.md` | chat + `tmp/<task>/plan.md` | options, contracts, a step plan with a check per step. **Stop until the user agrees** |
| 3. Build | `stages/03-build.md` | the notebook, one step at a time, on a small sample where calls are slow | every step run, compared with its check, logged in the ledger |
| 4. Run | `stages/04-run.md` | the notebook: full or expensive runs, results cached | every run done, rows and errors counted, logged |
| 5. Conclude | `stages/05-conclude.md` | markdown cells in the notebook | a takeaway that covers six points; the notebook runs in order without errors |

`<task>` is a short slug for the piece of work (`decisions-eval`). The notebook is not changed in stages 1-2. `tmp/<task>/plan.md` has a `Stage:` line. Update it when you move to a stage. When you lose track of where you are, read plan.md, then the file its Stage line names.

Scale the stages to the request:
- A new question, notebook or section, a new client, model or dataset: all five stages. Skip stage 4 when the plan has no expensive run.
- The user said in so many words to go ahead without review ("делай сразу, без согласования", "plan approved"): stage 2 is short (plan.md with steps and checks, no options). Quote their words in its Status and go on. A request that names the data, the client and the metric ("посчитай accuracy на prod_sample") is not that: it says what to measure, not how the cells, experiments and data layout will look. Propose and stop.
- A small follow-up in a settled notebook (1-3 cells, nothing new to agree on, e.g. "add a slice by channel"), or a request to finish, check or fix something already there ("если надо, досчитай и запиши вывод", "проверь вывод коллеги"): no plan.md. Read `stages/03-build.md` before your first cell and `stages/05-conclude.md` before you interpret any number, yours or someone else's. Still say the expected result before you run, then compare.
- A side question ("max tokens of the API?", "latency of the judge?"): `stages/01-explore.md`, part "Side questions". The notebook is not touched.

## Rules for every stage

- **Real things only.** Call the real client on the real data. No mocks, fakes or stubs. If the real thing is unreachable (credentials, VPN, quota), stop and give the user the full error and what you need from them. A mock that passes proves nothing about the real client: that is how a "fully tested" pipeline ships with a client that returns None for every answer.
- **One writer.** Only you edit the notebook and run its cells: one writer keeps the file and the kernel's state consistent. Subagents work in their own folders under `tmp/<task>/` with plain python scripts.
- **Other people's cells.** Cells you did not write in this session belong to the user or a colleague: do not edit or delete them. Add your cells after them; if their conclusion is wrong, say so in a new cell.
- **The approval gate.** Present the plan and wait for a yes before you build.

| What | Where |
|---|---|
| Probes, experiments and doc checks before the design is agreed | scripts in `tmp/<task>/` |
| The plan, the contracts, the ledger | `tmp/<task>/plan.md` |
| A look at the kernel's state | `nbk vars`, `nbk exec`: no trace |
| An agreed step of the analysis, a result and its takeaway | cells in the notebook |
| A cache of expensive results that the notebook reads | `data/cache/`, not `tmp/` |
| A side question | a scout, in `tmp/<task>/<slug>/` |
| Code reused by several notebooks, when the user asks to extract it | a module, only then |

`tmp/` is git-ignored and disposable; never import from it in the notebook. Never put these in the repo unless the user asks for them: test files, mock/fake/stub clients, helper .py scripts outside `tmp/`, README, summary, spec or design .md files. Nobody maintains them, and after a few of them neither you nor the user knows which file holds the truth. Existing modules in the repo are fine to import.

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
- Output is cut to 60 lines per cell (`--max-lines N` for more). Images are saved to files and their paths printed; if you cannot see images, print the numbers behind the plot. `--timeout` defaults to 600 s per cell.

## Subagents

| Subagent | Use it for | Brief |
|---|---|---|
| `nb-scout` | One question that needs reading and experiments: several independent ones in parallel in stage 1, side questions later | `stages/01-explore.md` |
| `nb-checker` | Before you report a number the user will act on: it recomputes the number from the raw inputs without reading your cells | `stages/05-conclude.md` |
| a review skill | Code review on request (thermo-nuclear-code-quality-review, ponytail-review): `jupyter nbconvert --to script nb.ipynb --output-dir tmp/review`, then point the reviewer at that file. thermo-nuclear-code-quality-review runs only when the user invokes it: suggest it, do not wait for it | |

Dispatch them with your harness's subagent tool (Qwen Code: the installed subagent by name; otherwise a general subagent with the same brief) and keep working meanwhile. They cannot see the kernel, so give them data as files (`nbk dump`). Without a subagent tool, do the work yourself in the same folders: first read the subagent's file (`<skill-dir>/agents/nb-scout.md` or `nb-checker.md`) and follow its rules.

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

Outside notebook work, those skills apply as usual.
