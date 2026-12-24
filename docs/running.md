# Running models (no paid API needed)

```bash
uv sync                                   # Python 3.10+
uv run sikkha-arena validate dev       # schema + recomputed numeric keys
uv run sikkha-arena run --model mock-oracle --split dev   # offline smoke test (100%)
```

## Local and free options

| Option | Cost | Command |
|---|---|---|
| **Ollama** (local) | free, runs on your machine | `ollama pull qwen2.5:7b` then `uv run sikkha-arena run --model ollama:qwen2.5:7b --split dev` |
| **vLLM** (local GPU) | free | `vllm serve <hf-model>` then `--model vllm:<hf-model>` |
| **llama.cpp / LM Studio** | free | start the OpenAI-compatible server, then `--model openai-compat:<name> --base-url http://localhost:8080/v1` |
| **OpenRouter `:free` models** | free tier, rate-limited; needs an account key | `export OPENROUTER_API_KEY=...` then `--model openrouter:<model>:free` |

Notes
* Models that handle Bangla reasonably at small sizes are worth trying first (for example
  Qwen 2.5/3, Gemma, Llama 3.x, TituLLM from Hishab). Check each model's licence.
* Private questions go to an online model only with `--send-private`, and only to an
  endpoint that agrees not to keep prompts (see below).
* An answer cut off by the 8192-token limit is scored as it stands and counted in
  `usage.model.cut_off`. If a small local model spends it all on reasoning, turn reasoning
  off in the server.
* `--workers` sets parallel requests (default 4); `--limit N` for a quick check; each
  answer is saved to `predictions.jsonl` as it arrives, so the same command resumes an
  interrupted run.

## Paid online models

Set `OPENROUTER_API_KEY` yourself, in the terminal you run from. Never put it in a file here.

```bash
uv run sikkha-arena run --model openrouter:openai/gpt-6-luna \
    --judge openrouter:x-ai/grok-4.7 \
    --split pilot-private --send-private --runs 3 --max-cost 5
```

* Every request asks OpenRouter for zero-retention endpoints that do not train on prompts.
  The run refuses to start if the model has none. `--allow-retention` lifts this for
  public questions, and the result is not comparable.
* OpenRouter may still count an endpoint that keeps prompts only for abuse checks. To
  exclude those too, choose "ZDR only" in your OpenRouter account.
* `--max-cost` is in US dollars and covers the model and the judge for this command.
  Requests already in progress still finish, so it can go slightly over. Set a credit
  limit on the key as well.
* If it stops, run the same command again. Finished answers are not paid for twice.
* `--no-temperature` is for other servers that reject that setting. OpenRouter is detected.

## With and without MCP

```bash
# baseline
uv run sikkha-arena run --model ollama:qwen2.5:7b --split test
# grounded, live MCP server (stdio)
uv run sikkha-arena run --model ollama:qwen2.5:7b --split test --grounding search \
    --mcp-command "node ../nctb-mcp/dist/cli.js"
# grounded, offline bundle
uv run sikkha-arena run --model ollama:qwen2.5:7b --split test --grounding search \
    --mcp-bundle ../nctb-shared/data/physics-9-10/physics-9-10-bn.json
uv run sikkha-arena leaderboard --split test
```

If the server's tools are named differently, pass `--mcp-search-tool`,
`--mcp-search-arg`, `--mcp-topic-tool`, `--mcp-topic-arg`.

## Judge

```bash
uv run sikkha-arena run --model ollama:qwen2.5:7b --split test --judge ollama:gemma2:9b
```

Then calibrate it (`docs/review.md` § judge calibration) before publishing judged numbers.
