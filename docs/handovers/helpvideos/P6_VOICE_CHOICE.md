# P6: separate choice of voice language and caption language (owner request, 28 Dec 2026)

Today one language choice switches screens, voice and captions together. The owner wants the viewer to choose the
voice language and the caption language separately (example: English screens, Indonesian voice, Vietnamese captions).
All videos will be recorded again anyway after the product fixes, so the recorder may change its output.

Rules as before: no commit, no "Odoo" in visible or spoken text, no passwords, existing checks stay.

## Contract between the recorder and the product (both workers follow this exactly)

Recorder output, per case and screen language S in en|vi|id (folder `out/<key>/<S>/`):
- `<key>.<S>.silent.mp4`: the picture, no sound (as today).
- `<key>.<S>.<V>.mp4` for each voice language V in en|vi|id: the same picture (video stream copied, not re-encoded)
  with the voice in language V. All three have exactly the same length and step timing.
- `<key>.<S>.<C>.vtt` for each caption language C in en|vi|id, timed to this recording.
- `run.json`: `voices: {en:{name, overruns}, vi:{…}, id:{…}}`, `captions: ['en','vi','id']`, the rest as today.
- `out/catalog.json`: per case and screen language the list of voices and captions present.
Private media folder (written by `export-media.sh`, read by the product):
- `<key>/<S>.<V>.mp4` and `<key>/<S>.<C>.vtt`.
Product URLs: `/my/help-videos/media/<key>/<S>.<V>.mp4` and `/my/help-videos/media/<key>/<S>.<C>.vtt`.

## Part K (recorder worker: kit.js, run.js, voice.js, captions.js, catalog.js, config.js, cases, tests)

1. Every step is held for the LONGEST of the three voices (plus the existing reading allowance), so one picture fits
   all three voices. Overrun check per voice. The 120 s limit for wide cases and the existing limits stay; where a
   case would now exceed its limit, shorten captions in the long language first, and report it.
2. Cross-language text: when the screen is in S and the voice or caption is in another language, button names that
   are spoken or written must be the names the SCREEN shows (language S), with the rest of the sentence in the
   voice or caption language. The cases already carry `en`, `vi`, `id` wording; add a small, explicit way for a case
   to mark screen words (for example `{ui:'Send for approval'}` tokens resolved per screen language) and convert
   the cases that name controls. Where a case has no marking, fall back to the plain sentence in the voice language.
3. Produce the nine files per screen language as in the contract. Voices: Samantha (en), Linh (vi), Damayanti (id).
4. `node run.js <case|all> --lang en|vi|id|all` keeps meaning the SCREEN language. Add `--voices en,vi,id` (default
   all three) for quick single-voice test runs.
5. Offline tests for hold = max of voices, equal lengths, file names, catalog shape.
Report in `P6_KIT_REPORT.md`.

## Part P (product worker: pb_help_videos, export-catalog.js, export-media.sh)

1. Exporters follow the contract (media layout above; catalogue lists per video and screen language the voices and
   captions that exist; refuse incomplete sets for `en`).
2. Route accepts `<S>.<V>.mp4` and `<S>.<C>.vtt` with S, V, C each in the allowed list; everything else as before.
   Keep the old `<S>.mp4` / `<S>.vtt` URLs working as aliases for V = S, C = S until the old files are gone.
3. Player: under the video one compact row with two labelled choices, "Voice" (English, Tiếng Việt, Bahasa
   Indonesia) and "Captions" (Off, English, Tiếng Việt, Bahasa Indonesia). Defaults: both follow the page
   language. Changing the voice keeps the playing position and play state. Changing captions swaps the track
   without reloading the video. Remember both choices in the browser for next time (safe when storage is blocked).
   The screen language of the video always follows the page language; say so in a short hint only if the chosen
   voice differs ("The screens in this video are in English.").
   Native selects or the existing Payobook segmented control; 44 px targets; labels translated (en, vi, id).
4. Tests for the new URL shapes, fallbacks (missing voice V falls back to V = S, then en), and the aliases.
Report under "P6" in `P3_PORTAL_REPORT.md`.
