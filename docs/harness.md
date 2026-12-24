# Harness v0.2

The runner is the threshold for Bangladeshi school and college. The questions
catch up later. A model is measured the same way whether it is local or behind
an API.

## Who it can score

Class bands:

| Band | Classes | Tasks |
|---|---|---|
| primary | 5 | MCQ, short answer |
| junior | 6–8 | MCQ, short answer, সৃজনশীল |
| ssc | 9–10 | MCQ, short answer, সৃজনশীল |
| hsc | 11–12 (college) | MCQ, short answer, সৃজনশীল |

Streams are `common`, `science`, `commerce` (ব্যবসায় শিক্ষা) and `arts` (মানবিক).
The subject list is [subjects.md](subjects.md). College subjects of two papers
take paper 1 in class 11 and paper 2 in class 12. ICT at HSC is one paper.

Schema 0.1, the physics seed, still validates. New items use schema 0.2.

## Any model, one protocol

```text
mock-oracle
ollama:<model>          local
vllm:<model>            local
openai:<model>          OPENAI_API_KEY
groq:<model>            GROQ_API_KEY
openrouter:<model>      OPENROUTER_API_KEY
openai-compat:<model>   --base-url and --api-key-env
```

The locked protocol (`protocol-v0.3`) is temperature 0 and 8192 completion tokens,
counting hidden reasoning. `--temperature` and `--max-tokens` are for a debug. When they
differ, the run card sets `protocol.deviation` to true and `threshold.comparable` to false.
A model that has no temperature setting runs at its provider's default, recorded as
`protocol.adapter_temperature: null`. An answer cut off by the token limit is scored as it
stands, so an empty one gets no marks. `usage.model.cut_off` counts them.

Prompts may leave this computer only for an endpoint that agrees not to keep them.
OpenRouter runs ask for that on every request. Any other online service makes the run not
comparable. Private questions also need `--send-private`, and are never sent to a service
that may keep them.

A numeric key is marked by the number alone. Part ঘ of a creative question is the
exception: it asks for reasoning, so it always goes to the judge.

The judge must be a different model from the one under test. The run refuses
otherwise. Written answers with no judge stay `needs_judge` and are left out of
the percent. A creative item whose every part still needs a judge is left out
the same way. An API or runtime error is `method: error` and is also left out.
It is not scored as a wrong answer. A judge that fails or replies without a score is
`judge_error`, counted in `n_judge_errors` and left out too. A run with any
failure, or one cut short by `--limit`, is not comparable and has no pass result.
Run the same command again to retry only the failures.

A rerun reuses a saved answer only if the item, prompt, scoring version, model
settings, grounding and judge are unchanged. Answers it replaces are kept in
`predictions.old-N.jsonl`. A judged run has its own `__judge-<judge>` folder.

A reply that repeats the canary GUID is contamination. `threshold.comparable`
is false for that run.

`--runs 3` repeats the split. The first run uses the plain folder and the others use
`run-2` and `run-3` inside it. The leaderboard averages runs of the same questions.

## What the report means

`summary.json` has:

- `usage`: calls, tokens, reported cost in US dollars, providers and cut-off answers, for
  the model and the judge. `cost_usd_with_retries` includes attempts that were replaced
- `by.class_band`, `by.stream`, `by.subject`, plus the older chapter and topic cuts
- `protocol` with the prompt hash, the endpoint, and `left_the_machine`
- `threshold.by_band` for primary, junior, SSC and college
- `threshold.overall_pct_ci95`, a 95% interval from resampling items
- `threshold.status` is `unverified_seed` while any item is still unchecked,
  and `not_comparable` when a checked set still broke the protocol
- `threshold.comparable`, false until every item in the run is two-reviewer
  verified, every item was run without a failure, and the protocol was followed

The pass line is 33 percent of the marks that were actually scored, the same
line as a board grade F. `pass` and `pass_pct` stay empty for a band until
every item of that band in the run is verified. Primary, junior, SSC and
college are all still empty, because no band is fully verified.

`sikkha-arena coverage` shows every subject slot, including the empty ones.
An empty college slot is a missing question, not a model failure.

## What this is not

The public physics, college, primary, and junior items are unverified. Sending
the private test split to an API marks that run as having left the machine.
Do not treat either number as the bar a model must clear.

`scripts/run_local_baselines.py` is the local baseline entry. It asks for five
to eight models on this machine, the locked protocol, with and without
MCP, and it refuses a third-party URL. The public report keeps primary, junior,
SSC, and college in separate columns. A missing private file or a missing local
server writes `review/baselines_public_report.md` with those columns marked
`not run` or `no private items`. The committed private split is Class 9–10
physics, so the other bands have no private items yet.
