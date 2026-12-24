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
* Do **not** send the private test split to a hosted API unless its terms say prompts are
  not retained or trained on. Use dev for hosted experiments; run test locally.
* Reasoning models can use all 1024 tokens before answering. Those items are reported as
  errors, not wrong answers, and the run is not comparable. Turn reasoning off in the
  server, or use `--max-tokens` for a debug run.
* `--workers` sets parallel requests (default 4); `--limit N` for a quick check; each
  answer is saved to `predictions.jsonl` as it arrives, so the same command resumes an
  interrupted run.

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
