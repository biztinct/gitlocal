# HELPVIDEOS P6 — independent review of the re-recorded help videos

You are a fresh reviewer. Do not edit, commit, push or deploy anything in the repository. Do not start agents.
Write only inside your scratch folder (given in your prompt). Delete the frame images you extract when you finish.

## What you are reviewing
Short how-to screen recordings of the Payobook product (employee pages in phone shape, back-office pages in wide shape).
They live in `tools/help-video/out/<key>/<S>/` in the `helpvideos` worktree, where `<S>` is the language shown on the
screen (`en`, `vi`, `id`):

- `<key>.<S>.silent.mp4` — the picture
- `<key>.<S>.<C>.vtt` — captions in language `<C>` (same timings as the picture)
- `run.json` — checks the recorder made

## What to do, for each (key, S) pair assigned to you
1. Read `<key>.<S>.<S>.vtt` (captions in the same language as the screen) and also the `en` captions for meaning.
2. For every caption, extract one frame from the silent video at the middle of the caption's time range
   (`ffmpeg -ss <t> -i <file> -frames:v 1 <scratch>/<name>.png`), and look at it with the Read tool.
3. Judge each frame against its caption:
   - Is the button, tab or value the caption names actually visible on the frame, with the same words the caption uses
     (in the screen's language)?
   - Is the thing being talked about highlighted or at least not hidden by a pop-up, tip, tour, cookie bar or help card?
   - Is anything clipped, overlapping, unreadable, raw (HTML tags, technical field names, ISO dates like 2027-01-21), or in the
     wrong language for that screen (English words left on a Vietnamese or Indonesian screen)?
   - Does the last caption's frame show the promised result?
4. Check caption wording: very easy language, short, correct grammar and natural wording in Vietnamese and Indonesian.
   Compare the `vi` and `id` captions with the `en` ones for meaning (read all three vtt files of the English screen folder).
5. White-label rule (owner rule): the word "Odoo" must never appear in anything a user can see or hear — captions, titles or the
   screen itself. Report any occurrence as a blocker.

## Report
Return a table of findings only (no praise): key, screen language, caption number, severity
(blocker = misleading or wrong; minor = cosmetic), whether the fault is in the VIDEO SCRIPT/CAPTION or in the PRODUCT SCREEN,
and one sentence saying what you saw. Then one line per (key, S) you reviewed saying "clean" or the count of findings.
State plainly anything you could not check.
