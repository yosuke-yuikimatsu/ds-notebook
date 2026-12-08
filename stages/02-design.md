# Stage 2: Design, then wait for agreement

## Inputs
- What stage 1 checked (Known) and did not (Unknown).
- The user's question and every constraint they gave, in their words.

## Process

Write `tmp/<task>/plan.md` (template below) and give the user its short version in chat:

1. **Framing**: Question (and the decision it informs), Data, Method, Metrics, Known, Unknown, Questions.
   - Question: the user's question in their own words, copied as is. If the data or the tools do not fit it, keep the question anyway and put the gap into Unknown and Questions ("the repo has no labelled bot answers: where do we get them?"). Never rewrite it into a question the available data can answer.
   - Metrics: the primary metric, its baseline, and the target or threshold that would change the decision. If the user has not given a target or threshold, do not choose one silently: it is an Unknown and a Question (propose a value and say why).
   - Known: only what you checked in stage 1, each with how. What the docs say and you did not check is Unknown: "docs say 1024 tokens; not checked".
   - Unknown: what you still do not know, and how it gets resolved (a probe, or a question).
   - Questions: only what blocks the work or changes the design, at most 5.
2. **Options** for each decision that has real alternatives: the stack (libraries; how the client is called: one by one, threads, batches), the cell design (sections and cells of the notebook), the experiments (which runs, sample sizes, ETA), the data layout (tables, columns, cache files). Give 2-3 options with the trade-off and your recommendation. Where there is one sensible way, state it; do not invent alternatives.
3. **Contracts**, from what you checked in stage 1: what each part of the notebook must produce. Data: the table's name, columns and dtypes, allowed values, key, row count. Client: the call, how inputs are encoded, the output fields, the failure modes (errors, None, limits) and how they count in the metric.
4. **Steps** in notebook order. A step is 1-3 cells. Each step has a check: the expected result as numbers or conditions you can compare with the output. Build steps that call something slow run on a small sample first. Expensive runs (full prod runs, long batches) are separate `RUN` steps with their ETA (stage 4).

**Do not swap the question for one you can compute.** When the data or labels for the question are missing, say so. Do not substitute other labels, another dataset or another use of the model just to have numbers. A number for a different question looks like an answer, and the user may act on it.

### plan.md

````markdown
# <task>
Notebook: notebooks/x.ipynb, new section "<name>"
Status: proposed | agreed: "<the user's words>" | done
Stage: 2 design (stages/02-design.md)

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
- [ ] 3. RUN: all 400 rows, cached to data/cache/decisions.jsonl, ETA ~4 min
      check: 400 rows = ok + errors; error rate close to the 20-row batch

## Ledger
<!-- the last section of the file: append one line per attempt at the end; never rewrite old lines -->
- step 1 | ok | cells 12-13 | df 400x3, ids unique, 0 null text, 4 classes: as expected
- step 2 | FAIL | cell 14 | decision None 4/4 (expected ids): choices passed as strings have no ids; fixed to Choice(id, text); re-run 4/4 ok
````

## Outputs
- `tmp/<task>/plan.md` with Status `proposed`, and its short version in chat.

## Exit check: the gate

Stop. End your reply with the questions and ask whether the user agrees with the plan and the recommended options. Do not write notebook cells before they agree. Agreement can be partial ("ok, but threshold 0.8"): update plan.md, then build.

When the user said in so many words to go ahead without review, this stage is short (steps and checks, no options), Status quotes their words, and you go on.

Next, after agreement: set Status to `agreed: "<their words>"`, set Stage to `3 build (stages/03-build.md)`, and read `<skill-dir>/stages/03-build.md`.
