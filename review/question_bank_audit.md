# Question bank audit, 2026-12-26

Done by an AI model, not by teachers. No question is verified.

## Public questions (97)

All were read and solved again. Changes:

- Right answers sat at ক in 14 of 22 college, 5 of 5 primary and 4 of 6 junior MCQs. They are now
  spread evenly.
- 41 rubrics said only "correct answer". Each now says what earns the mark.
- `bebench-phy-070` part ক defined acceleration as speed increasing. It now says change of velocity.
- "ভগ্নাংশ মূল্য" is now "ভগ্নাবশেষ মূল্য". Differentiation, integration and two ICT questions moved to
  their right chapters. Joke options in one insurance MCQ were replaced with real insurance principles.
- Two questions that repeated another one were replaced, and one paper 2 question was added.

Still open:

- The 79 easy questions were replaced the same day. See "Harder public questions" below.
- The private source of the physics file and the 52-question private test split are not on the
  computer used for this audit. The `bebench-phy-070` fix must also be made in that source. The 15
  replaced physics questions are safe: `build_seed.py` applies `scripts/physics_dev_revisions.py`.
- Some chapter numbers, such as opportunity cost in economics, need a teacher with the book.

### Harder public questions (79 replaced)

Every question marked easy was replaced: 40 college, 15 class 9-10 physics, 13 class 6-8 and 11
class 5. The public files now hold 62 medium and 35 hard questions. A replaced question keeps its id,
class, chapter and type, and has version `0.3.0`. Its `source` says that Claude drafted it.

- "Medium" and "hard" are for a student of that class. They are the drafter's guess: no student or
  model has been tested on them. A strong model may still find many of them easy.
- Wrong options are mostly the results of common mistakes, such as halving only one way of an echo.
- All stored calculations were recomputed. 22 answers were also found a second way, by simulation,
  search or counting.
- Facts, chapter fit and wording need two teachers. Check first: the constitution questions
  (articles 33 and 142), the ছন্দ and সন্ধি questions, and the insurance average clause.
- Results from before this change cannot be compared with new ones.

## New private drafts (240)

30 for each of the eight pilot sets: 160 MCQ, 64 short, 16 creative; 31 easy, 118 medium, 91 hard.
The right option falls 40 times on each letter. All 84 stored calculations were recomputed. The
automatic checks found nothing to clean.

- Drafted by Claude, and each question says so in `source`. AI cannot sign a review in the importer.
- Questions written by one model can suit that model. Report Claude's results on them separately, and
  keep AI drafts a minority of any final set.
- Facts, chapter numbers and wording need two teachers.

## Drafts for after the pilot (180)

30 each for chemistry, higher maths and biology at SSC and HSC level: 120 MCQ, 48 short, 12 creative.
They cover chapters the arena had nothing for. Same rules as above: drafted by Claude, labelled so,
and not verified. Stored calculations were recomputed, and 38 maths and chemistry answers were also
checked by a second method. Pilot runs leave these sets out.

## Marking change

A creative question's part ঘ asks for reasoning, but a right number alone used to earn all 4 marks.
It now goes to the judge (`scoring-v0.4`). Older scores cannot be mixed with new ones.

## Automatic checks

`sikkha-arena quality <splits or files>` finds uneven answer keys, right options that are always the
longest, empty rubrics, near repeats, answers given away in the question, hidden characters and too
many easy questions. It cannot tell whether an answer is true.
