# Hiring videos · first review fixes

**Keep all 30 recordings.** Upgrade `pb_help_videos` to **19.0.1.7.1** and `pb_hiring` to **19.0.2.50.7**. No re-seed, re-recording or full media export is needed. The catalogue is already regenerated. Replace only the three English caption files below in any previously exported copy.

## Caption replacements

The recorder reads the button label from the screen. The English case text added “once” after it. I removed that fixed word from the case and from cue 8 in each English WebVTT file. The chapter heading, spoken track, picture, timestamps and other caption languages are unchanged. The audio can still say “once”.

I updated the recording outputs in `tools/help-video/out/office.chase-interview-feedback/<screen>/` and prepared the three files under their export names in `tools/help-video/out/b4-fix1/office.chase-interview-feedback/`. These are private, ignored files. The separate export folder named in the original handover was absent. No installed media library was changed.

| Screen | Replace under the private media root | Corrected English caption |
|---|---|---|
| English | `office.chase-interview-feedback/en.en.vtt` | Choose Remind. Practice email stays off. |
| Vietnamese | `office.chase-interview-feedback/vi.en.vtt` | Choose Nhắc. Practice email stays off. |
| Indonesian | `office.chase-interview-feedback/id.en.vtt` | Choose Ingatkan. Practice email stays off. |

For an existing local export, set `HV_MEDIA_ROOT` to the directory containing the guide folders. From this worktree root, the following copies and checks just those files. Keep private media out of Git.

```sh
(
  set -eu
  : "${HV_MEDIA_ROOT:?Set the existing private export directory}"
  guide=office.chase-interview-feedback
  from="tools/help-video/out/b4-fix1/$guide"
  to="$HV_MEDIA_ROOT/$guide"
  for file in en.en.vtt vi.en.vtt id.en.vtt; do
    test -f "$from/$file" && test -f "$to/$file" || exit 1
  done
  for file in en.en.vtt vi.en.vtt id.en.vtt; do
    cp "$from/$file" "$to/$file"
    cmp "$from/$file" "$to/$file"
  done
)
```

## Product changes

- **Player.** The note follows the recording’s screen language when the page or voice differs. English, Vietnamese and Indonesian now have separate branches. The existing Indonesian-screen translation in both language files needed the browser translation marker and the reference to `static/src/office.xml`. The original portal references remain.
- **Interviews.** A department head can open Hiring to request a hire. As in the overview, a reader without permission to read candidates gets no interviews. The page explains why. The filter panel returns no sections and zero matches, so searching or refreshing cannot expose candidate details or run the applicant merge check. Recruiters keep the company and merged-application filters. Stand-ins keep their existing limit to covered recruiters. No permissions changed.
- **PayAI.** Seven guides gained 11 phrases from their case files. Requests for a new hire are distinguished from adding an employee and asking a starter for details. The original near misses still return nothing. All 11 questions were checked with both the manager and recruiter profiles.
- **Catalogue.** I ran `node tools/help-video/export-catalog.js --b4-only` using the recorded files. The merge validated 180 media files. A comparison with `bc31f2b76` found only the 11 added phrases. All 70 guides retain their order, titles, access, durations, voices and caption lists. The first 60 entries are identical.

## Checks

All 62 Python tests, 86 Node tests and five recorder helper suites passed offline. They include 782 matching examples, the player note across 27 combinations of picture, page and voice, interview access checks, clearing old results and all three English reminder captions. The four translation files passed `msgfmt --check` with existing warnings about missing header details. XML, Python and JavaScript syntax and `git diff --check` passed.

The practice app was unavailable. The browser translation test in `pb_help_videos/tests/test_videos.py` and the database test in `pb_hiring/tests/test_filters_w3.py` still need an isolated practice environment. The [review checklist](B4_NEEDS.md) includes the remaining screen checks and all cosmetic observations. No commit, push or deployment was made.
