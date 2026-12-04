---
description: Check the notebook tooling for the ds-notebook skill (kernel, packages, tmp/ work dir, nb-scout and nb-checker subagents). Args - optional path to a notebook.
---
Use the ds-notebook skill. From the project root run:

{DOCTOR} --notebook {{args}}

(drop `--notebook` if no path was given). Then tell me in a few lines: what is ready, what is missing, and the exact command for each fix. If fixes are needed, ask me before re-running it with `--fix`.
