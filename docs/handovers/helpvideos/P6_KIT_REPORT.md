# P6 recorder report

The recorder now makes one picture for each screen language. A viewer can use, for example, English screens, an Indonesian voice and Vietnamese captions. All three voices follow the same steps. The player and the two export scripts belong to Part P.

## How to run it

`--lang` still chooses the screen language. The default is English. Use `--lang all` for all three screens. The default voices are Samantha for English, Linh for Vietnamese and Damayanti for Indonesian.

A quick test can select fewer voices, for example `--lang en --voices id --out ./out/quick`. A test measures only the requested voices and still writes all three caption tracks. Use a separate output folder because a retry replaces earlier tracks for that case and screen. A complete recording needs the default three voices.

## Output

For an English screen in the leave request case, the folder is `out/leave.ask-for-days-off/en/`.

| Files | Contents |
|---|---|
| `leave.ask-for-days-off.en.silent.mp4` | The picture without sound |
| `leave.ask-for-days-off.en.en.mp4`, `.en.vi.mp4`, `.en.id.mp4` | The same picture with each voice |
| `leave.ask-for-days-off.en.en.vtt`, `.en.vi.vtt`, `.en.id.vtt` | Three sets of captions with the same start and end times |
| `run.json` | The checks, chapters, screen language, duration, caption languages and each voice's name and overruns |

The brief says nine files per screen. The named files add up to eight in each folder, including `run.json`. I followed the listed names. The shared `out/catalog.json` sits outside those folders.

The catalog gives each screen two language lists, `voices` and `captions`. The `files` and `subs` maps give the actual filenames. A missing or empty file is left out. Older recordings with one named voice keep their original filename. A failed office recording leaves diagnostics and clears its movies and captions. A failed phone run uses the existing `FAILED-` prefix for each voiced movie.

## What changed

- `run.js`, `config.js`, `kit.js`, `office-cue.js` and `voice.js` separate the screen choice from the voice choices. The recorder prepares the selected voices together. Each step allows enough time for the longest voice plus 0.4 seconds and the longest of all three captions at 15 characters per second. It also keeps the existing minimum reading times and the office limit of 120 seconds.
- Each voice has its own check. Speech more than 0.15 seconds beyond a step fails the recording. A missing speech tool, a failed audio mix or a different movie duration also fails the run. Each movie copies the original video stream.
- `captions.js`, `office.js` and the 25 case scripts keep control names in the screen language. Writers mark names in the same order in each sentence, for example `Tap {ui:Leave}.`, `Chạm {ui:Nghỉ phép}.` and `Ketuk {ui:Cuti}.`. On an English screen the last sentence becomes “Ketuk Leave.” Unmarked sentences keep their own language. Office controls that already read their labels from the live screen use that wording for every voice and caption.
- `catalog.js` checks which tracks are present. Both named runs and batches refresh the catalog. The recorder README covers the new options and outputs.

## Timing and checks

I measured the office lines with the three installed Mac voices, using the case scripts and simulated controls. The longest lines varied with the screen language. In the hire case, the Indonesian screen originally needed 70.8 seconds of caption time before loading and typing. I shortened the two longer Next instructions, the Vietnamese welcome instruction and the Indonesian wage, add and sign-in lines. The Indonesian screen now needs 67.1 seconds. The 13 steps, five chapters, button checks and result checks stay in place.

| Case | Minimum caption time across the three screens | Estimated time with screen changes |
|---|---:|---:|
| Approve leave | 55.6 s | 74 s |
| Close the time | 57.7–59.0 s | 76–77 s |
| Run a pay run | 57.1–58.5 s | 79–80 s |
| Add an employee | 65.6–67.1 s | 98 s |

The estimates use 1.65 seconds between steps and extra time for typing, notices and the final screen change. None reached 120 seconds in this simulation. Real screen labels, loading times and Mac load can change the result.

- The offline caption, error, office and voice tests passed. The new `test/voices.js` uses temporary files and checks all three screen languages, the longest voice, matching pictures and durations, file names, catalog entries, single-voice retries and a 151 ms overrun in a different language from the screen.
- I checked 113 phone captions across the 21 phone cases. All 1,017 combinations of screen and sentence language kept their marked labels. The alert case remains parked.
- A separate test with Samantha, Linh and Damayanti used two spoken lines on an 8.36-second sample. All three movies had the same video data and duration as the silent picture. The spoken lines were audible in their time slots. The lead-in and gap were silent.

The practice app, database and live recorder were not run. The orchestrator still needs to record the cases against the updated screens, check actual durations and listen to mixed-language control names. The work is uncommitted.
