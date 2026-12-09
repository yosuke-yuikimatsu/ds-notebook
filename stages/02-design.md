# Stage 2: Design, then wait for agreement

## Inputs
- `tmp/<task>/facts.md`: what stage 1 checked, what the docs claim, what is unknown.
- The user's question and every constraint they gave, in their words.
- `<skill-dir>/SKILL.md`, sections "Rules for every stage" and "nbk" (`$NBK` is the NBK line of plan.md, or the command nb_doctor printed): read them again if they are no longer in your context.

## Process

Write `tmp/<task>/plan.md` (template below) and give the user its short version in chat:

1. **Framing**: Question (and the decision it informs), Data, Method, Metrics, Known, Unknown, Questions.
   - Question: the user's question in their own words, copied as is. If the data or the tools do not fit it, keep the question anyway and put the gap into Unknown and Questions ("the repo has no labelled bot answers: where do we get them?"). Never rewrite it into a question the available data can answer.
   - Metrics: the primary metric, its baseline, and the target or threshold that would change the decision. If the user has not given a target or threshold, do not choose one silently: it is an Unknown and a Question (propose a value and say why).
   - Known: the facts from facts.md the design rests on, in one line each. What the docs say and you did not check is Unknown: "docs say 1024 tokens; not checked".
   - Unknown: what you still do not know, and how it gets resolved (a probe, or a question).
   - Questions: only what blocks the work or changes the design, at most 5.
2. **Options** for each decision that has real alternatives: the stack (libraries; how the client is called: one by one, threads, batches), the cell design (sections and cells of the notebook), the experiments (which runs, sample sizes, ETA), the data layout (tables, columns, cache files). Give 2-3 options with the trade-off and your recommendation. Where there is one sensible way, state it; do not invent alternatives.
3. **Contracts**, taken from facts.md and nowhere else: what each part of the notebook must produce. Data: the table's name, columns and dtypes, allowed values, key, row count. Client: the call, how inputs are encoded, the output fields, the failure modes (errors, None, limits) and how they count in the metric. A contract that is not in facts.md: probe it first.
4. **Steps** in notebook order. A step is 1-3 cells. Each step has:
   - the code shape, the smallest that works. Ask in order: does it need to exist? is it already in the repo or a library (pandas, sklearn, the vendor client)? is it one line? Only then a few lines. Write it down: "inline loop over df with requests.post, ~8 lines", "sklearn f1_score".
   - a check: the expected result as numbers or conditions you can compare with the output. The expected value comes from facts.md and reasoning ("~300 rows, 4 of them 422"), never from a full run you made before agreement: a check copied from a result cannot fail.
   Build steps that call something slow run on a small sample first. Expensive runs (full prod runs, long batches) are separate `RUN` steps with their ETA (stage 4).
5. **Do not add** (a fixed section of plan.md): mock, fake or stub clients and servers; test files; client classes, wrappers or modules; retry, config or logging layers; handling of errors facts.md does not show; parameters nobody varies; files outside `tmp/` and `data/cache/`. "There is no client yet" means a few lines of `requests` in the notebook, not a client package.
6. **Critic.** Before you show the plan, dispatch the `nb-critic` subagent in the foreground with the brief below. It looks for what to cut and for contracts the plan invented. Fix the plan for each finding you accept. Log the verdict in the ledger, PASS included: which findings you applied, which you kept and why. Tell the user in the chat summary what the critic changed. No subagent tool: go through `<skill-dir>/agents/nb-critic.md` yourself.

```
nb-critic
Question: <the user's words>
Files: tmp/<task>/facts.md, tmp/<task>/plan.md, probes in tmp/<task>/
Work only in tmp/<task>/critic/ (critic-2/ on a second run).
Return: VERDICT PASS | REVISE, then findings, each with the plan line, the evidence and the smallest fix; write the same to report.md in your folder
```

**Do not swap the question for one you can compute.** When the data or labels for the question are missing, say so. Do not substitute other labels, another dataset or another use of the model just to have numbers. A number for a different question looks like an answer, and the user may act on it.

### plan.md

````markdown
# <task>
Notebook: notebooks/x.ipynb, new section "<name>"
Status: proposed | agreed: "<the user's words>" | done
Stage: 2 design
Skill: <absolute path of the folder that holds SKILL.md>
NBK: <the nbk command line for this project, as nb_doctor printed it>

## Framing
Question: ...    Data: ...    Method: ...    Metrics: ...
Known: <fact from facts.md, one line>
Unknown: <what> -> <how it gets resolved>
Questions: <for the user, at most 5>

## Decisions
<before agreement: the options and your recommendation; after: what was chosen>

## Contracts (from facts.md)
- `df` (step 1): columns id:int, text:str, label in {approve, reject, escalate, request_docs}; 400 rows; id unique; text not null
- client (step 2): `Client.predict_choices(text, choices=[Choice(id, text)])` -> Prediction with decision.id in the choice ids; DecisionsAPIError(413) above 512 tokens; an error or None counts as a wrong answer

## Do not add
mocks, fakes, stubs; test files; client classes, wrappers, modules; retry/config/logging layers; handling of errors facts.md does not show; parameters nobody varies; files outside tmp/ and data/cache/

## Steps
- [ ] 1. Load the data -> cells "Data"; shape: pd.read_csv + 2 asserts
      check: df 400x3, the contract holds, label counts printed
- [ ] 2. One real call per class -> cell "Client"; shape: inline loop, ~6 lines
      check: 4/4 decisions not None, every id in the choices
- [ ] 3. RUN: all 400 rows, cached to data/cache/decisions.jsonl, ETA ~4 min
      check: 400 rows = ok + errors; error rate close to the 20-row batch
````

Steps are ticked here; what happened at each step goes to `tmp/<task>/ledger.md`.

## Outputs
- `tmp/<task>/plan.md` with Status `proposed`, reviewed by nb-critic, and its short version in chat.
- `tmp/<task>/critic/report.md`; the critic's verdict and what you did with each finding in the ledger.

## Exit check: the gate

Stop. End your reply with the questions and ask whether the user agrees with the plan and the recommended options. Do not write notebook cells before they agree. Agreement can be partial ("ok, but threshold 0.8"): update plan.md, then build. Log the agreement in the ledger with their words.

When the user said in so many words to go ahead without review, this stage is short (steps with shapes and checks, the Do not add list, no options and no critic), Status quotes their words, and you go on.

Next, after agreement: set Status to `agreed: "<their words>"`, set Stage to `3 build`, and read `<skill-dir>/stages/03-build.md`.
