# Pilot questions

One file per set, named like `physics-ssc.jsonl`. The sets are physics, accounting,
civics and bangla, each for `ssc` and `hsc`.

| | Public | Private |
|---|---|---|
| Folder | `data/dev/pilot/` | `data/private/pilot/` (never committed) |
| `split` value | `pilot-public` | `pilot-private` |
| MCQ / short / creative | 6 / 2 / 2 | 24 / 8 / 8 |

Do not write these files by hand. `import-sheets` makes them from the teachers' sheets: see
[the teacher pack](../../../teacher-pack/README.md).

Questions use `schema_version` `0.2`. Their ids start at 101, for example `bebench-phy-c9-10-101`, so they
do not clash with the older questions.

```bash
uv run sikkha-arena pilot-check                       # what is wrong or still missing
uv run sikkha-arena pilot-check physics-ssc --complete  # fails until the set is finished
```

Keep review sheets for private questions in `data/private/`. The `review/` folder is public.
