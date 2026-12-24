# Teacher pack

Blank files to send to teachers. The guide and agreement PDFs are copies made on
2026-12-26 of these editable documents. If you change a document, export it again.

| File | For |
|---|---|
| `teacher-guide.pdf` ([edit](https://claude.ai/artifact/GTEKbb8V9gnfv5qja74iAB)) | Every teacher |
| `teacher-agreement.pdf` ([edit](https://claude.ai/artifact/VCC94jPbLa7REbhrkNS9rj)) | Signed by the teacher and the project owner |
| `question-writing-sheet.xlsx` | One file per teacher, subject and level |
| `question-review-sheet.xlsx` | One file per reviewer for each writer |

## Steps for the coordinator

1. Fill in the blanks in the agreement: pay, number of questions, dates and notice period.
2. Get it signed, then send the guide and a writing sheet.
3. Ask for 3 questions first: one of each type. Check them before the teacher continues.
4. Send each finished writing sheet to the other two teachers, each with a blank review sheet.
   Never show a reviewer the other reviewer's sheet.
5. If either reviewer says `revise`, the writer fixes the question once and both review it
   again on a new sheet. If they still disagree, drop it.

**Never save signed agreements or filled sheets in this folder.** This repository is public.
Keep them in `data/private/`, which git ignores, and keep a backup somewhere else.

## Turn the sheets into question files

Put every writing and review sheet of one set in one folder, for example
`data/private/sheets/physics-ssc/`. File names do not matter. Then run:

```bash
uv run sikkha-arena import-sheets physics-ssc --dry-run   # check only, writes nothing
uv run sikkha-arena import-sheets physics-ssc             # write the question files
uv run sikkha-arena import-sheets physics-ssc --finish    # pick the final 50, once enough are verified
```

- **Mistakes** are listed by file, sheet and cell. Fix the sheet and run it again. Never edit
  the JSONL: the next import replaces it.
- **Import a review before the writer changes the question.** A review counts for the wording
  it was first imported with. After a fix, both reviewers send a new review sheet holding
  only the changed questions. If a new row would be word for word the same as the old one,
  add a note such as "checked again".
- **When a writer sends a corrected sheet**, replace the old file. Keep old review sheets.
- **`--finish`** picks 30 MCQ, 10 short and 10 creative questions, as balanced as it can, and
  writes the 10 public ones to `data/dev/pilot/`. Until then everything stays private. The
  choice is permanent. If a chosen question is changed later, it needs two new reviews. If
  you run `--finish` before it has them, it is replaced and cannot come back.
- **Back up `data/private/`.** `pilot/ledger/` in it holds the question ids and all reviews.

The importer checks the form and the arithmetic. It cannot tell whether an answer is true or
whether the text was copied: that is what the two reviewers are for. The sheets name a
chapter but not a topic, so every topic id ends in `t00`.
