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
| 1. Explore | `stages/01-explore.md` | scripts in `tmp/<task>/`, `nbk exec`, scouts | `tmp/<task>/facts.md`: each fact with the output that proves it; what is still unknown |
| 2. Design | `stages/02-design.md` | chat + `tmp/<task>/plan.md`, `nb-critic` | options, contracts from facts.md, steps with code shape and check, reviewed by nb-critic. **Stop until the user agrees** |
| 3. Build | `stages/03-build.md` | the notebook, one step at a time, on a small sample where calls are slow | every step run, compared with its check, logged in the ledger; `nbk lint` clean |
| 4. Run | `stages/04-run.md` | the notebook: full or expensive runs, results cached | every run done, rows and errors counted, logged |
| 5. Conclude | `stages/05-conclude.md` | markdown cells in the notebook, `nb-checker` + `nb-reviewer` | a takeaway that covers six points, reviewed; the notebook runs in order without errors |

`<task>` is a short slug for the piece of work (`decisions-eval`). The notebook is not changed in stages 1-2. `tmp/<task>/plan.md` has `Stage:`, `Skill:` and `NBK:` lines. Update Stage when you move to a stage. When you lose track of where you are, read the newest `tmp/*/plan.md` whose Status is not `done`, the stage file its Stage line names (under its Skill folder), and the end of that task's `ledger.md`.

Scale the stages to the request:
- A new question, notebook or section, a new client, model or dataset: all five stages. Skip stage 4 when the plan has no expensive run.
- The user said in so many words to go ahead without review ("делай сразу, без согласования", "plan approved"): stage 2 is short (its last paragraph says what stays). A request that names the data, the client and the metric ("посчитай accuracy на prod_sample") is not that: it says what to measure, not how the cells, experiments and data layout will look. Propose and stop.
- A small follow-up in a settled notebook (1-3 cells, nothing new to agree on, e.g. "add a slice by channel"), or a request to finish, check or fix something already there ("если надо, досчитай и запиши вывод", "проверь вывод коллеги"): no plan.md. Read `stages/03-build.md` before your first cell and `stages/05-conclude.md` before you interpret any number, yours or someone else's. Still say the expected result before you run, then compare, and log steps and verdicts in the ledger.
- A side question ("max tokens of the API?", "latency of the judge?"): `stages/01-explore.md`, part "Side questions". The notebook is not touched.

## Rules for every stage

- **Real things only.** Call the real client on the real data. No mocks, fakes or stubs. If the real thing is unreachable (credentials, VPN, quota), stop and give the user the full error and what you need from them. A mock that passes proves nothing about the real client: that is how a "fully tested" pipeline ships with a client that returns None for every answer. When there is no client, only an endpoint, a few lines of `requests` in the notebook are the client.
- **Contracts come from facts.md.** Calls, fields, limits and label sets come from what a probe showed (`tmp/<task>/facts.md`), not from docs or memory. Missing one: probe it, add it, then use it.
- **One writer.** Only you edit the notebook and run its cells: one writer keeps the file and the kernel's state consistent. Subagents work in their own folders under `tmp/<task>/` with plain python scripts.
- **Other people's cells.** Cells you did not write in this session belong to the user or a colleague: do not edit or delete them. Add your cells after them; if their conclusion is wrong, say so in a new cell.
- **The approval gate.** Present the plan and wait for a yes before you build.
- **The ledger** is the task's log, so its state survives a compressed conversation. Only you write it. Append one line per event to `tmp/<task>/ledger.md` (create it with `# Ledger: <task>`), never rewrite old lines: `- <who> | <result> | <where> | <what you saw vs the check, what you did>`. An event is: each build or run step; each subagent's verdict with its report path, PASS and MATCH included, and which findings you applied or rejected and why; each lint run; the user's agreement. `- critic | REVISE 5 | tmp/x/critic/report.md | 1,2,4,5 applied; 3 kept: the user asked for it`.

| What | Where |
|---|---|
| Probes, experiments and doc checks before the design is agreed | scripts in `tmp/<task>/` |
| The facts found by probes, with their evidence | `tmp/<task>/facts.md` |
| The plan and the contracts | `tmp/<task>/plan.md` |
| Every step, verdict and decision, one line each | `tmp/<task>/ledger.md` |
| A subagent's work and its report | its folder in `tmp/<task>/`, report in `report.md`; a second run gets a new folder (`critic-2/`) |
| A look at the kernel's state | `nbk vars`, `nbk exec`: no trace |
| An agreed step of the analysis, a result and its takeaway | cells in the notebook |
| A cache of expensive results that the notebook reads | `data/cache/`, not `tmp/` |
| A side question | a scout, in `tmp/<task>/scout-<slug>/` |
| Scratch files: a `git show HEAD:<nb>` copy to compare cells, temp JSON | `tmp/<task>/`, never `/tmp` or another folder outside the project |
| Code reused by several notebooks, when the user asks to extract it | a module, only then |

`tmp/` is git-ignored and disposable; never import from it in the notebook. Never put these in the repo unless the user asks for them: test files, mock/fake/stub clients, helper .py scripts outside `tmp/`, summary, spec or design .md files (the only exception is the single repo-root `README.md` updated in stage 5 with the main experiments and verified results). Nobody maintains extra docs, and after a few of them neither you nor the user knows which file holds the truth. Existing modules in the repo are fine to import.

## Setup

Run this on first use in a project, when the user says "setup"/"doctor", or when nbk cannot start a kernel. Run it from the project root, with the project's Python:

```bash
python <skill-dir>/scripts/nb_doctor.py --notebook path/to/nb.ipynb
```

It checks the kernel packages, starts a test kernel, inspects the notebook, `tmp/` (must be git-ignored), the subagents (`nb-scout`, `nb-critic`, `nb-checker`, `nb-reviewer`), the `/nb-setup` command and companion skills, and prints the nbk command line for this project. `--fix` git-ignores `tmp/` and installs the subagents and the command into `./.qwen/`. Ask the user before running `--fix`.

## nbk: create, edit and run notebooks

Your harness cannot execute notebook cells. `nbk` runs them in a persistent Jupyter kernel and prints what happened, full tracebacks included. It also creates and edits notebooks and shows the kernel's variables.

```bash
NBK="python <skill-dir>/scripts/nbk.py"     # use the project's python; the kernel runs on it
$NBK new nb.ipynb --title "Title"            # a new notebook (refuses if it exists; requires agreed plan.md)
$NBK show nb.ipynb                           # map: index, cell id, [exec count], ERR flag, first line
$NBK show nb.ipynb 7                         # full source + outputs of cell 7
$NBK add nb.ipynb - --after 7 --run <<'EOF'  # insert a code cell after cell 7 and run it (--followup if no plan.md)
df = pd.read_csv("../data/x.csv")
EOF
$NBK add nb.ipynb - --md <<'EOF'             # a markdown cell at the end
## Section title
EOF
$NBK edit nb.ipynb 8 - --run <<'EOF'         # replace the source of cell 8 and run it (--followup if no plan.md)
...
EOF
$NBK rm nb.ipynb 9                           # delete a cell (only one you wrote; --followup if no plan.md)
$NBK run nb.ipynb 3-9                        # run cells in order; stops at the first error (exit code 1)
$NBK run nb.ipynb 12-                        # from cell 12 to the end; `all` = every code cell
$NBK run nb.ipynb all --restart              # fresh kernel, the whole notebook top to bottom
$NBK vars nb.ipynb                           # the kernel's variables: type, shape, preview
$NBK vars nb.ipynb df 'res.error' client     # a closer look at objects
$NBK dump nb.ipynb res tmp/<task>/res.parquet  # save a variable for scripts and subagents
$NBK exec nb.ipynb 'df.dtypes'               # probe the kernel; nothing is saved
$NBK restart nb.ipynb                        # also: stop nb.ipynb, ps
$NBK lint nb.ipynb [--final]                 # cells hygiene, tmp/ leaks, stray files; with active plan.md also checks facts/critic, and with --final checks steps/checker/reviewer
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
| `nb-critic` | Before you show the plan: what to cut, contracts not in facts.md, checks that cannot fail, answers computed early | `stages/02-design.md` |
| `nb-checker` | Before you report a number the user will act on: it recomputes the number from the raw inputs without reading your cells | `stages/05-conclude.md` |
| `nb-reviewer` | Before you report, with nb-checker: wrong results, unsupported claims, contract drift, code that should not exist | `stages/05-conclude.md` |

Dispatch them with your harness's subagent tool: Qwen Code, the installed subagent by name (its `agent` tool may first have to be found with tool search); otherwise a general subagent whose brief says "read `<skill-dir>/agents/<name>.md` and follow it", plus the brief from the stage file. Run every subagent in the foreground and wait: in Qwen Code a background subagent cannot run shell commands, so it cannot probe or check anything. Several subagent calls in one message run in parallel. Each writes its report to `report.md` in its folder; log its verdict in the ledger. Subagents cannot see the kernel, so give them data as files (`nbk dump`). Without a subagent tool, do the work yourself in the same folders: first read the subagent's file and follow its rules.

thermo-nuclear-code-quality-review, ponytail-review: run only when the user asks. Point them at the notebook exported with `jupyter nbconvert --to script nb.ipynb --output-dir tmp/review`. Their remedies for application code (extract a module, add an abstraction, add tests) do not apply to a notebook; their "delete this layer" findings do.

## Process skills and notebooks

Workflow skills built for application code (for example superpowers' brainstorming, writing-plans, test-driven-development, subagent-driven-development) bring spec files, test suites and mock-based isolation that do not fit notebook R&D. The user installed this skill to replace them for notebook work; their discipline stays, in this form:

| Process skill says | In a notebook |
|---|---|
| brainstorm, then write a design spec | stages 1-2: explore in `tmp/`, facts in `tmp/<task>/facts.md`, then the framing, options and contracts in `tmp/<task>/plan.md`. No spec files in the repo |
| write an implementation plan | the Steps of plan.md: small steps, each with a code shape and a check |
| write a failing test first | write the step's expected result before you run it |
| a fresh subagent per task, then review | you build the notebook yourself, step by step (one writer, one kernel); subagents explore, critique the plan, review the result and recompute key numbers |
| verify before claiming completion | the ledger: every step compared with its check |
| isolate with mocks | call the real thing |

Outside notebook work, those skills apply as usual.
