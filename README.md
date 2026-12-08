# ds-notebook

An agent skill for data-science R&D in Jupyter notebooks. It is written for Qwen Code with large open-source models and also works in Claude Code.

The agent:
1. explores first in throwaway `tmp/` scripts: real calls to the clients, docs checked against the code;
2. proposes options for the stack, cells, experiments and data layout, with a step plan in which every step has an expected result;
3. waits for your agreement;
4. builds the notebook step by step in a persistent kernel (`scripts/nbk.py`), checks each step and logs it in a ledger.

It writes no mocks or test suites, and it ends with a conclusion that gives n, a baseline, uncertainty and where the system fails.

`SKILL.md` is a short router. Each stage has its own file in `stages/`, and the agent reads it when it enters that stage, so the body loaded at invocation stays small.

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
python ~/.qwen/skills/ds-notebook/scripts/nb_doctor.py --fix  # git-ignores tmp/, installs nb-scout, nb-checker and /nb-setup into ./.qwen/
```

The kernel needs `ipykernel`, `nbformat` and `jupyter_client` in that Python (`python -m pip install ipykernel nbformat`).

## Update

```bash
git -C ~/.qwen/skills/ds-notebook pull
```

## Contents

| Path | What it is |
|---|---|
| `SKILL.md` | The router: the stages and which file to read for each, rules for every stage, nbk, subagents |
| `stages/01-explore.md` ... `05-conclude.md` | One file per stage (explore, design, build, run, conclude): inputs, process, outputs and the exit check |
| `scripts/nbk.py` | Create, edit and run notebooks in a persistent kernel; inspect kernel variables |
| `scripts/nb_doctor.py` | Check and set up a project for the skill |
| `agents/nb-scout.md`, `agents/nb-checker.md` | Subagents: explore a question in `tmp/`; recompute a headline number independently |
| `assets/nb-setup.md` | The `/nb-setup` command |
| `references/` | Interpretation checklist and snippets, notebook patterns |
