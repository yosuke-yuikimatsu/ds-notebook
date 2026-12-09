# ds-notebook

An agent skill for data-science R&D in Jupyter notebooks. It is written for Qwen Code with large open-source models and also works in Claude Code.

The agent:
1. explores first in throwaway `tmp/` scripts: real calls to the clients, docs checked against the code; what it found goes to `tmp/<task>/facts.md`, each fact with the output that proves it;
2. proposes options for the stack, cells, experiments and data layout, with a step plan in which every step has a code shape and an expected result; a critic subagent checks the plan for invented contracts and things to cut before you see it;
3. waits for your agreement;
4. builds the notebook step by step in a persistent kernel (`scripts/nbk.py`), checks each step and logs it in a ledger, then runs `nbk lint`;
5. before reporting, a checker recomputes the headline number and a reviewer reads the cells and the takeaway.

It writes no mocks or test suites, and it ends with a conclusion that gives n, a baseline, uncertainty and where the system fails.

Everything about a task stays on disk in `tmp/<task>/`: `facts.md`, `plan.md`, `ledger.md` (one line per step, subagent verdict and decision) and a `report.md` in each subagent's folder. After a compressed conversation the agent picks up from these files, and you can read them to see what it did and why.

## Install

Clone the repository into a skills folder. For all projects of one user:

```powershell
git clone https://github.com/yosuke-yuikimatsu/ds-notebook "$HOME\.qwen\skills\ds-notebook"
```

```bash
git clone https://github.com/yosuke-yuikimatsu/ds-notebook ~/.qwen/skills/ds-notebook
```

For one project, use `<project>/.qwen/skills/ds-notebook`. For Claude Code, use `~/.claude/skills/ds-notebook`.

Then, from the root of each project, run the doctor with the project's Python (the notebook kernel uses the same one):

```bash
python ~/.qwen/skills/ds-notebook/scripts/nb_doctor.py        # what is ready, what is missing
python ~/.qwen/skills/ds-notebook/scripts/nb_doctor.py --fix  # git-ignores tmp/, installs the subagents and /nb-setup into ./.qwen/
```

The kernel needs `ipykernel`, `nbformat` and `jupyter_client` in that Python (`python -m pip install ipykernel nbformat`).

## Update

```bash
git -C ~/.qwen/skills/ds-notebook pull
```

Then run `nb_doctor.py --fix` again in each project: it updates the subagent copies in `./.qwen/` that differ from the new version.

## Contents

| Path | What it is |
|---|---|
| `SKILL.md` | The router: the stages and which file to read for each, rules for every stage, nbk, subagents |
| `stages/01-explore.md` ... `05-conclude.md` | One file per stage (explore, design, build, run, conclude): inputs, process, outputs and the exit check. The agent reads a stage's file when it enters that stage |
| `scripts/nbk.py` | Create, edit and run notebooks in a persistent kernel; inspect kernel variables; `lint` for bloat and hygiene |
| `scripts/nb_doctor.py` | Check and set up a project for the skill |
| `agents/nb-scout.md`, `nb-critic.md`, `nb-checker.md`, `nb-reviewer.md` | Subagents: explore a question in `tmp/`; critique the plan against the facts; recompute a headline number independently; review the finished section |
| `assets/nb-setup.md` | The `/nb-setup` command |
| `references/` | Interpretation checklist and snippets, notebook patterns |
