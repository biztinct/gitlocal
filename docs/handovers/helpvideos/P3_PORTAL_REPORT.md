# P3 employee help videos

The new module is ready for the orchestrator’s local app checks. No existing portal or recorder file was edited. No app was started, no database was accessed and nothing was committed, pushed or deployed.

## Files added

- `pb_help_videos/__manifest__.py` and `__init__.py` register the module, frontend assets and views. The module depends directly on `pb_me_portal` and its website bridge, `pb_me_portal_website`. The bridge owns the shared employee header. No extra hook was needed.
- `pb_help_videos/data/catalog.json` contains 20 employee guides, with three languages each. It follows the recording catalogue order. The first guide for a page is the first matching entry in that order. The parked alerts guide and office cases are excluded.
- `pb_help_videos/videos.py` selects the page, language and available files. Each worker checks the configured folder at most once per minute. Only guides with a nonempty English MP4 appear. The local title and search terms remain available if playback falls back to English. The More tab stays selected on the library page.
- `pb_help_videos/controllers.py` serves the signed-in library, MP4 files and WebVTT captions. A request must match a catalogue entry, language and allowed extension. The server checks each file on access, rejects links below the media root and streams private responses with byte ranges.
- `pb_help_videos/views/videos.xml` extends only the employee top bar and More rows. The link sits below the sticky controls so it leaves room for the account and language menus. The existing More search includes the library link. The library and header share the same player and row templates.
- `pb_help_videos/static/src/videos.js` and `videos.scss` provide search, playback, captions, focus return and the phone sheet or desktop dialog.
- `pb_help_videos/i18n/vi_VN.po` and `id_ID.po` contain the interface translations. The catalogue supplies titles and search terms.
- `pb_help_videos/tests/__init__.py` and `test_videos.py` include five isolated tests and four application HTTP tests.
- `tools/help-video/export-catalog.js` and `export-media.sh` are the only additions in the recorder folder. They turn recording output into the module’s text catalogue and the private media folder.
- This report and `P3_PORTAL_NEEDS.md` record the handover and outstanding checks.

## Try it on the practice copy

1. To refresh the supplied catalogue, run `node tools/help-video/export-catalog.js` from the repository root after the recorder catalogue is current. Durations are rounded to the nearest second. Run `tools/help-video/export-media.sh "/path/to/private/help-videos"` with a new or empty folder outside the repository. Give the application account read access. The export copies passed recordings with a named voice and matching captions. It warns about unchecked steps. Check the payslip PDF before publishing.
2. Install `pb_help_videos` on the practice copy. Set `pb_help_videos.media_dir` to the private directory, or leave it empty to use `<data_dir>/help-videos`. Use the normal test runner with `--test-tags /pb_help_videos`. Allow up to 60 seconds after changing the files.
3. Sign in as a practice employee. Open `/my/home`, `/my/work/leave` and `/my/payslips`. Choose **Show me how**. On Leave, switch videos under **More for this page**. Check speech, captions, seeking, keyboard focus and the last item. Use **Close** and Escape separately. Playback should stop and focus should return to the opener.
4. Open `/my/more`, search for **Help videos** and follow the link to `/my/help-videos`. Search for **day off**, then a word with no match, then clear the box. Repeat on `/vi/my/help-videos` with **xin nghỉ phép** and `/id/my/help-videos` with **ajukan cuti**. Check the page and recording languages. Repeat as an internal user.
5. Check `/my/help-videos/media/leave.ask-for-days-off/en.mp4` and the matching `.vtt` while signed in and signed out. With only English files in a separate practice folder, test `/vi/my/work/leave` for English playback and duration. With an empty folder the header link and More row should disappear and the library should return 404.

## Checks completed without the app

- The starter catalogue matches the exporter output. A temporary export produced 60 recordings and 60 caption files. All 120 matched the originals byte for byte. The export refused a repository target and a nonempty target. The temporary copy was removed.
- Python imports, XML schema validation, JavaScript and shell syntax, and SCSS compilation with the portal tokens passed. The translation reader loaded 14 references for 13 distinct terms in each language. All extracted view terms and group names matched.
- Five isolated test methods passed. The framework’s class cleanup could not list Mac processes in this sandbox, so the methods were run individually. A separate simulated request check exercised full responses, HEAD, byte ranges including a suffix, an unsatisfiable range, fallback, unsupported extensions and unknown languages.
- An offline template render with a stand-in layout and request matched both inherited anchors. It rendered 20 library rows, six Leave videos and no links for an empty folder. JavaScript checks with test objects covered search in three languages, empty results, reset, switching, caption mode and stopping.
- Still unverified in the app are installation, the four HTTP tests, actual authentication and website language routing, and playback with sound. Chrome functional checks, visual measurements and design review remain with the orchestrator. Compare with More and Payslips at desktop, laptop, tablet and 390 px phone widths. Check touch targets, contrast, overflow, keyboard and reduced motion. No screenshots were made.

## Interface wording

| English | Vietnamese | Indonesian |
|---|---|---|
| Help videos | Video hướng dẫn | Video panduan |
| Show me how | Xem hướng dẫn | Lihat caranya |
| %s s | %s giây | %s dtk |
| Search videos | Tìm video | Cari video |
| No videos found. Try another word. | Không tìm thấy video. Hãy thử từ khác. | Video tidak ditemukan. Coba kata lain. |
| Close | Đóng | Tutup |
| More for this page | Video khác cho trang này | Video lain untuk halaman ini |
| This video could not play. Please try again. | Không phát được video này. Vui lòng thử lại. | Video ini tidak dapat diputar. Silakan coba lagi. |
| Get an answer | Tìm câu trả lời | Dapatkan jawaban |
| Leave | Nghỉ phép | Cuti |
| Pay | Lương | Gaji |
| Start here | Bắt đầu tại đây | Mulai di sini |
| Time | Thời gian | Waktu |

## Video titles

| English | Vietnamese | Indonesian |
|---|---|---|
| Ask HR a question and read the reply | Gửi câu hỏi cho Nhân sự và đọc câu trả lời | Ajukan pertanyaan ke HR dan baca jawabannya |
| Read the company policies | Đọc chính sách công ty | Baca kebijakan perusahaan |
| See everything you have asked for | Xem tất cả yêu cầu bạn đã gửi | Lihat semua permintaan Anda |
| Add a sick note to a leave request | Thêm giấy xác nhận vào đơn nghỉ ốm | Tambahkan surat sakit ke pengajuan cuti |
| Ask for one or more days off | Xin nghỉ một hoặc nhiều ngày | Mengajukan cuti satu hari atau lebih |
| Ask for half a day | Xin nghỉ nửa ngày | Ajukan cuti setengah hari |
| See public holidays and who is away | Xem ngày lễ và ai đang nghỉ | Lihat hari libur dan siapa yang cuti |
| See how many days you have left | Xem bạn còn bao nhiêu ngày nghỉ | Lihat sisa hari cuti |
| See where your leave request is | Xem tình trạng đơn nghỉ phép | Lihat status pengajuan cuti |
| Withdraw a leave request | Rút lại đơn nghỉ phép | Tarik pengajuan cuti |
| Open and download your payslip | Mở và tải phiếu lương | Membuka dan mengunduh slip gaji |
| See your tax for each pay period | Xem thuế theo kỳ lương | Melihat pajak tiap periode gaji |
| Understand your payslip | Hiểu phiếu lương của bạn | Memahami slip gaji Anda |
| Put Payobook on your phone | Thêm Payobook vào điện thoại | Tambahkan Payobook ke ponsel |
| Sign in and look around your Home page | Đăng nhập và xem Trang chủ | Masuk dan lihat Beranda |
| Ask for overtime | Xin làm thêm giờ | Mengajukan lembur |
| Clock in and clock out | Chấm công vào ca và ra ca | Absen masuk dan pulang |
| Ask to fix a wrong or missing clock time | Yêu cầu điều chỉnh giờ chấm công sai hoặc thiếu | Meminta perbaikan jam absen yang salah atau terlewat |
| Read your timesheet | Xem bảng chấm công | Membaca catatan waktu Anda |
| See and confirm your shifts | Xem và xác nhận ca làm | Melihat dan mengonfirmasi giliran kerja |

The search phrases are stored alongside each title in the catalogue. They are used for matching and are never printed as separate labels.

## Fix round 1

The following changes supersede the original catalogue order and access rules.

- `tools/help-video/export-catalog.js` now assigns an explicit `order` to each guide and writes the catalogue in that order. Add new employee guides to `guideOrder` before exporting them. Export stops on a missing or blank title, missing search phrases or a blank or invalid phrase in English, Vietnamese or Indonesian. I regenerated `pb_help_videos/data/catalog.json` with 20 guides. No case file changed.
- `pb_help_videos/videos.py` reads that order. The library shows **Start here**, **Leave**, **Pay**, **Time**, then **Get an answer**. A guide needs at least one registered GET path on this database. A generic catch-all route does not count. If the first guide on a page is unavailable, the next available guide takes its place.
- The header, More entry, library and direct media requests require a signed-in user linked to an employee. This includes internal users. A help lookup runs inside a savepoint. A fault logs a warning and leaves the host page without help. A failure selecting the More tab leaves the existing navigation available.
- `pb_help_videos/views/videos.xml` adds the translated title to the accessible name of **Show me how**. Its visible text stays the same. No new wording or translation is needed.
- `pb_help_videos/videos.py`, `controllers.py` and `static/src/videos.js` select audio and captions together. If either local file is missing, both use English. If the English video has no captions, the player removes the track. If a translated file disappears after rendering, the player’s caption request refuses a different language. Titles and search terms stay in the page language.
- `pb_help_videos/tests/test_videos.py` checks guide and group order, route registration, optional help failures and incomplete language pairs. The anonymous media test now requires a redirect with `/web/login` in the Location header. The HTTP suite also checks Leave with a portal employee, `/vi/my/payslips`, an internal employee, an unlinked visitor and a missing local caption file.

| Page | First guide when available |
|---|---|
| `/my`, `/my/home`, `/my/more` | Sign in and look around your Home page |
| `/my/work/leave` | Ask for one or more days off |
| `/my/work/timesheet` | Read your timesheet |
| `/my/payslips` | Open and download your payslip |

The Home tour ends by showing how to find other pages under More, so the exporter also assigns it to More. The remaining paths each have one matching guide.

**Offline results.** All eight isolated test methods passed. A fresh export matched the saved catalogue exactly and 21 invalid input variants were rejected. Both translation files and the view schema passed validation. The standalone template renderer with a test layout and simulated employee rendered the 20 library rows and the expected first guide and accessible title on five pages in three languages. An unlinked account saw neither entry point. Simulated media requests checked ranges, fallback, wrong-language caption refusal and unlinked access. Player checks with test objects covered removing and restoring captions.

**Still to run on the practice copy.** The orchestrator should upgrade the module, run the nine HTTP tests and check playback and accessibility in Chrome. The Leave HTTP test needs the workforce module. This round did not start the app, access a database, take screenshots, commit, push or deploy.

## P6

Viewers can now choose **Voice** and **Captions** separately under the video. For example, an employee on an English page can listen in Indonesian and read Vietnamese captions. The picture stays in English. Both menus start in the page language and remember explicit choices, including **Off**. If the browser blocks storage, the choices last while that page is open.

Changing the voice keeps the position and whether the video was playing or paused. Changing captions replaces only the caption track. The player shows a short note about the screen language only when the voice is different. Each menu is at least 44 px high.

### Files and compatibility

- `pb_help_videos` is now version `19.0.1.1.0`. The changes cover the manifest, catalogue, file lookup, media route, player template, browser code, styles, both translations and tests. The two exporter scripts are the only recorder files changed for Part P.
- The current catalogue records the original matching voice and captions for each of the 60 existing recordings. Those recordings still work. Full language choices need the new recordings. The player checks the private folder and disables unavailable choices without losing the viewer’s preference for other videos.
- The two letters before the first dot identify the language on screen. For example, `/my/help-videos/media/leave.ask-for-days-off/en.id.mp4` has English screens with an Indonesian voice. Pair it with `en.vi.vtt` for Vietnamese captions. The old `en.mp4` and `en.vtt` links still work, including against the old private folder layout.
- When a voice is missing, the player tries the screen language, then English, without changing the picture. If that screen recording is entirely absent, the earlier English picture fallback remains. The player requests the exact caption language it labels. It never mixes old captions with a newly timed recording.
- After recording, run `node tools/help-video/export-catalog.js` and `tools/help-video/export-media.sh "/path/to/new/private/folder"`. Both check the recording results and files before writing. Every guide must have all three voices and all three caption files for English screens. The catalogue lists available voices and captions separately for each screen language. A full export has 18 files per guide, with no silent masters.

### New wording

| English | Vietnamese | Indonesian |
|---|---|---|
| Voice | Giọng đọc | Suara |
| Captions | Phụ đề | Teks video |
| Off | Tắt | Nonaktif |
| The screens in this video are in English. | Các màn hình trong video này dùng tiếng Anh. | Tampilan di video ini menggunakan bahasa Inggris. |
| The screens in this video are in Vietnamese. | Các màn hình trong video này dùng tiếng Việt. | Tampilan di video ini menggunakan bahasa Vietnam. |
| The screens in this video are in Indonesian. | Các màn hình trong video này dùng tiếng Indonesia. | Tampilan di video ini menggunakan bahasa Indonesia. |

The menus always show each language by its own name — English, Tiếng Việt and Bahasa Indonesia.

### Checks

- Ten isolated Python tests and three browser-code tests with simulated controls passed. The checks included rapid voice changes, playing and paused positions, captions without a picture reload, **Off**, blocked storage, incomplete recordings and saved preferences. The existing `test_refused` method is unchanged.
- Simulated requests passed for 18 new file URLs, six old aliases, partial downloads, both voice fallbacks, missing exact captions, invalid names and an unlinked account. The library and page player rendered offline in three languages. The view schema, styles and both translation files passed their checks.
- Temporary sample recordings produced 18 matching files for one complete guide. Both exporters rejected incomplete English sets before writing. Partial non-English sets, failed runs, existing output folders and destinations inside the repository were also checked. Temporary files were removed.
- The orchestrator still needs to run the 11 HTTP tests and Chrome checks on the practice copy with new recordings. On `/my/work/leave`, try **Bahasa Indonesia** for Voice and **Tiếng Việt** for Captions. Pause midway, switch voices, resume, then change captions while playing. Reopen the page to verify both saved choices. Check **Off**, phone and desktop layouts, spoken words, caption timing and seeking. No app, database, commit, push or deployment was used for this work.
