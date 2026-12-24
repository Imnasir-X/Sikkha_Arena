# Pilot plan: 4 subjects, SSC and HSC

Draft, 2026-12-24. Prices were read that day. Items marked **(assumption)** are
estimates to check in the trial, not quotes.

## The pilot in one view

| | |
|---|---|
| Goal | A ranking of 8 AI models on SSC and HSC questions that teachers have checked |
| Subjects | Physics, Accounting, Civics, Bangla (science, commerce, arts, common) |
| Questions | 400: 50 for each subject at each level |
| People | 12 paid teachers, 3 per subject, plus the owner as coordinator |
| Budget | About Tk 2 lakh (about $1,600), of which the first Tk 25,000 is a trial |
| Time | 8 weeks **(assumption: teachers work part-time)** |
| Not included | Website, voting chatbot, company registration, other subjects |

**The pilot succeeds if** all 400 questions pass review, the judge passes its check, and
all 8 models finish with no failed answers. A clear winner is not required. "These three
models are tied" is a valid result.

## 1. Questions

Each of the 8 sets (4 subjects × 2 levels) has the same shape:

| Type | Per set | All 8 sets | Marked by |
|---|---|---|---|
| MCQ | 30 | 240 | Exact match |
| Short answer | 10 | 80 | Number or term match, otherwise judge |
| Creative (সৃজনশীল), 4 parts each | 10 | 80 (320 parts) | Numbers by code, the rest by judge |
| **Total** | **50** | **400** | 640 answers per model |

Rules for every set:

- **Private and public:** 40 private questions decide the ranking. 10 public ones (6 MCQ,
  2 short, 2 creative) show people what the test looks like.
- **Difficulty:** about 15 easy, 22 medium and 13 hard. Most current questions are easy,
  so they would not separate strong models.
- **MCQ keys:** each of ক, খ, গ, ঘ is correct 6 to 9 times out of 30.
- **Coverage:** at least 6 chapters. HSC is split evenly between paper 1 and paper 2.
- **Original only:** no board papers, guide books or textbook exercises, as in
  [licensing.md](licensing.md).

| Subject | Schema name (SSC / HSC) | Watch for |
|---|---|---|
| Physics | `physics` / `physics` | Existing items can be reused after review. No diagrams. |
| Accounting | `accounting` / `accounting` | Journal entries and calculations only. Full financial statements need tables, which the scorer cannot mark. |
| Civics | `civics` / `civics_good_governance` | Laws and office-holders change. Each such answer needs a source and a date. |
| Bangla | `bangla` / `bangla` | Write new passages. Do not copy poems or stories that may be in copyright. |

**Confirm the 2027 exam format first.** I found no official NCTB mark distribution online.
Unofficial guides disagree: [one](https://obhyash.com/blog/ssc-2027-new-syllabus-exam-system-marks-distribution)
says SSC now includes short answers, and gives Accounting a separate financial-statement
section. Teachers should bring the official documents. The pilot reports MCQ and written
scores separately, so it does not depend on exact exam weights.

## 2. Teachers

Three teachers per subject. Each writes a third of the questions and independently reviews
the other two thirds. Every question then has one writer and two reviewers who did not
write it.

1. Reviewers check the answer, Bangla, syllabus and rubric without seeing each other's sheet.
2. If either says `revise`, the writer fixes it and both review it again.
3. If they still disagree after one fix, drop the question.
4. Commission 15% extra to cover dropped questions.

Pick teachers who have taught the subject at that level in the last three years. Board
examiners are ideal. Before starting, each one agrees in writing to the CC BY 4.0 licence,
to how they are credited, and to keep the private questions secret.

**Teachers should write the questions, not an AI model.** A model that wrote the questions
could have an unfair advantage when it is tested on them.

Quality bar, from [review.md](review.md): verdict kappa of at least 0.6, and reviewers
agree on at least 95% of answer keys.

## 3. Models

Prices are US dollars per million tokens from the
[OpenRouter model list](https://openrouter.ai/api/v1/models).

| Model | Why it is included | Input | Output | 3 runs |
|---|---|---|---|---|
| `openai/gpt-6.2-sol` | Mid-price, OpenAI | 2.00 | 10.00 | $60 |
| `anthropic/claude-sonnet-5.6` | Mid-price, Anthropic | 2.00 | 10.00 | $60 |
| `google/gemini-helium` | Mid-price, Google | 1.50 | 7.50 | $45 |
| `openai/gpt-6-luna` | Low-cost, OpenAI | 0.10 | 0.50 | $3 |
| `anthropic/claude-haiku-5.5` | Low-cost, Anthropic | 0.10 | 0.50 | $3 |
| `google/gemma-4-31b-it` | Open weights | 0.20 | 0.40 | $3 |
| `qwen/qwen4-35b-a3b` | Open weights | 0.02 | 0.15 | $1 |
| `deepseek/deepseek-v4.1-flash-1214` | Open weights, very cheap | 0.02 | 0.10 | $1 |

These are prices an edtech product could plausibly pay. The most expensive models are left
out: at $40 per million output tokens, one would add about $240. Check the list again
before the run, because models and prices change monthly.

This plan was drafted by Claude, which is made by Anthropic, one of the companies in the
table. The owner should confirm the list.

**Judge:** its company must have no model in the ranking, so it cannot favour its own.
Try `x-ai/grok-4.7` first and `z-ai/glm-5.4` as backup. Two teachers per subject each
score 50 written answers without seeing the judge's marks. Use the judge only if it passes
the bar in [review.md](review.md). If it fails in one subject, teachers mark that subject
or its written score is not published.

## 4. How precise the ranking will be

Margins of error for a model scoring 80% on the private MCQs:

| Result | Private MCQs | Margin |
|---|---|---|
| One subject at one level | 24 | ±16 points |
| One subject | 48 | ±11 points |
| All subjects | 192 | ±6 points |

So the pilot can separate strong models from weak ones overall. It **cannot** name the
best model for, say, HSC Accounting. Publish groups (strong, middle, weak) with margins
instead of ranks 1 to 8. A subject winner needs several hundred questions in that subject.

## 5. Budget

| Item | Calculation | Tk |
|---|---|---|
| Writing | 240 MCQ × 60, 80 short × 80, 80 creative × 350, plus 15% | 56,120 |
| Reviewing | 2 reviewers × (240 × 25, 80 × 35, 80 × 120), plus 15% | 42,320 |
| Subject leads | 4 × 5,000 | 20,000 |
| Judge check | 200 answers × 2 teachers × 15 | 6,000 |
| AI models and judge | $261 estimated, plus 50% for tests and reruns: about $400 | 49,200 |
| Reserve | 15% | 26,046 |
| **Total** | | **199,686** |

- **Teacher rates are an assumption.** I found no published SSC/HSC marking fee. The nearest
  figures are for [government recruitment exams](https://www.bssnews.net/news/402382):
  Tk 6,000 per question paper, Tk 130 per written script and Tk 35 per MCQ script. Ask
  three teachers before fixing rates.
- **AI cost assumes** 600 input and 3,000 output tokens per answer, including hidden
  reasoning, over 3 runs. The judge estimate is $86, counting every written answer. The
  trial will show real usage.
- **Exchange rate:** Tk 123 per dollar, the approximate 2026 level.

## 6. Schedule

| Week | Work | Done when |
|---|---|---|
| 1 | Recruit 6 teachers, get official syllabuses, write the guide, fix the software | Guide and agreements signed |
| 2–3 | **Trial:** SSC Physics and SSC Accounting, 100 questions, 3 cheap models | Gate below passed |
| 4–6 | Recruit the other 6 teachers, finish the remaining 300 questions | All 400 verified |
| 7 | Judge check, then 3 runs of all 8 models | No failed answers |
| 8 | Analysis and a written report | Owner approves publishing |

Exam season will slow teachers down. Check the SSC and HSC 2027 dates before fixing week 1.

**Gate after week 3 (about Tk 25,000 of teacher pay).** Continue only if:

- reviewers meet the quality bar in section 2;
- the three trial models do not all score above 90%. If they do, write harder questions;
- real time and cost per question are within 30% of this plan.

If the gate fails, fix the cause and repeat it. Do not start the other six sets.

## 7. Software for the trial

Done:

1. Online runs count as comparable when the endpoint keeps no prompts. All 8 models and
   both judges had such an endpoint on 2026-12-25.
2. Models without a temperature setting run at the provider's default, which is recorded.
3. Every model gets 8,192 tokens. An answer that is still cut off is scored as it stands.
4. Tokens and cost are recorded for every answer, with a spending limit per command.
5. Three runs are averaged on the leaderboard.
6. Pilot files have a place and a checker. See [the pilot folder](../data/dev/pilot/README.md).
7. `import-sheets` turns the filled teacher sheets into these files. See
   [the teacher pack](../teacher-pack/README.md).
8. Chemistry, higher maths and biology sets can be written and imported too. They sit in a
   `next` folder, so pilot runs neither include them nor pay for them.

Still to do:

- **Chapter lists.** Shared topic ids exist only for SSC Physics. The other 7 sets need
  chapter lists from the official books.
- **A first paid test** with a few public questions, to see real token use.

## 8. Risks

| Risk | What to do |
|---|---|
| The 52 private physics questions are missing from this computer | Find the backup. If it is gone, write new ones. This budget does not rely on them. |
| A teacher shares private questions | Written agreement, one named sheet per teacher, replace leaked questions |
| A provider keeps the private questions | Use no-retention settings, replace questions each edition |
| The judge is poor at Bangla | Judge check per subject before any written score is published |
| A company disputes its result | Publish the method, public questions, model versions and dates |

## 9. Decisions for the owner

1. Approve the Tk 25,000 trial first, not the full Tk 2 lakh.
2. Confirm teacher pay after asking three teachers.
3. Accept that private questions go to AI providers under no-retention settings.
4. Confirm whether a backup of the private physics questions exists.
5. Confirm the model list.
