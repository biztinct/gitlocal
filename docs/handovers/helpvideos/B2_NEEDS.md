# Time videos · what still needs checking

## After the end-of-batch check

Restart the private practice app with the updated files before recording. No seed data changed. Reuse the main snapshots while the Vietnam date is unchanged. After midnight in Vietnam, refresh the dated copies as usual. Use the [report](B2_TIME_VIDEOS_REPORT.md) for setup and export.

Run these from the recording terminal in `tools/help-video` with the usual reset.

```sh
node run.js office.match-a-clock-number --lang all
node run.js office.see-who-is-late-today --lang all
node run.js office.make-a-shift-pattern --lang vi
node run.js office.upload-a-punch-file --lang vi
```

- **Match a clock number.** Matching runs the clock check immediately. Scheduled checks are off in practice. Sunrise had already been silent for more than 15 minutes, so this check finds an existing problem. Keep the clock disconnected for the recovery lesson. Check that the two punches belong to Mai, the unmatched list is empty, and the full Attention heading and Sunrise warning are visible in both languages.
- **Today.** Check that the last caption shows both Lan and Minh after Clear. At 320, 390 and 480 px, also check the full department and day, menu labels, job and shift details, counters and the person drawer. Compare the desktop board with the previous recording.
- **Vietnamese pictures.** The old Patterns picture cuts off the selected button below its icon at 3 seconds. Check that **Xoay ca** is readable. At 10 seconds in Import, check **mã thẻ**, **Giờ vào** and **Giờ ra**.
- **Subtitles only.** The existing English picture of the bank file has updated English and Indonesian subtitle files. Each instruction now breaks at the speech pause within the same time window. No picture, voice or other cue moved. The Done, Send for approval and Choose file captions now sit near the top on both pictures in all three languages. Include the updated private subtitle files from `tools/help-video/out` when exporting both batches. Check placement in the office player.

## Cosmetic, listed

- Hours grid can show an empty search message before a filter is entered. The lesson closes the panel before reading the grid.
- Today and the upload preview can say “1 people” in English. The lessons highlight the name or punch count.
- The Schedule copy dialog, skipped rows and overtime card can show year-month-day dates. The captions describe the day or week.
- The clock menu can show the device time zone.

## Run 1 follow-up

- Check both screen languages. The pointer should land on the tab icon without opening Learn. Check the Hours grid, Import and both Time clocks recordings. On Today, check that the tiles form a row and that Lan Nguyen, her 08:30 arrival and the late minutes are fully readable beside the map.
- The practice log counts 54 empty-user errors and 54 unpacking errors. The supplied extract has no traceback or request details. If these recur, keep one full traceback with the time and case so the source can be checked. The failed steps themselves show a covered target.

## Before recording

- Use today's English and Vietnamese office snapshots, their matching private file store and the same Vietnam date throughout. If the date changes, rebuild the source copies first. The local app must be stopped while preparing snapshots.
- Confirm the practice copy has Time clocks, Shift patterns, Today, Approvals, Hours grid, Schedule, Close, Overtime, Import and Help videos installed. The seed helper refreshes the four changed modules on the restored practice database. It does not install missing modules.
- Verify the two real seed summaries match for each language. Check that Hoa sees two eligible requests from Lan and that Minh can receive her overtime request as her existing supervisor. Do not add administrator rights to solve a failed check.
- The clock is a disconnected practice terminal. The recovery lesson ends when the resend is queued. Confirming delivery requires hardware and is outside this lesson. Scheduled jobs stay off. The upload checks saved punches, while the number assignment checks immediate pairing.

## Before using the videos

1. Check all 20 runs and watch both pictures for each task. Confirm three readable chapters, 60–120 seconds, three voices and three caption tracks per picture. Check labels, downloads, notices, moving highlights and the saved results listed in the report. Check the white-label requirement on every frame and track. Keep failures out of the catalogue.
2. With the checked media available privately, test **Show me how**, **Help → Help videos**, matching questions and Learn as Hoa and with restricted accounts. Check the shared choices for Schedule, Close, Overtime and Time clocks. An officer who can match numbers but cannot request a resend should only get the matching video. Check the active tab after switching between Hours grid, Import, Exceptions and Time clocks.
3. Compare each header with help hidden and visible at 320, 390, 768, 1000, 1001 and 1280 px. Check the same row and height, the 44 px circle through 1000 px, keyboard focus, tooltip, long Vietnamese labels, scrolling, menus, drawers and the player. Inspect the rendered contrast and confirm the last action is reachable. Source checks cannot establish these results.
4. If a run fails, keep its case name, picture language, failed step and private run report. Rebuild the affected snapshot if needed, then rerun that case with its normal reset. Use the batch export only after all pass.

## Separate follow-up

Close counts only days that have already reopened. On a route that needs another person's approval it can report zero reopened while the decision is pending. The practice company uses immediate reopening and the lesson mentions that approval can be required. Check the pending route separately before filming that alternative.
