# Mobile P2

Local, uncommitted. No push, deployment or deployment log edit.

## Changes

Only `pb_me_portal_website` 19.0.1.3.0 and this report. Changed the manifest, imports, website model and chrome view. Added settings, public asset controllers, redirect exceptions, Home and More template extensions, install interaction, styles, person icon, worker, offline page and Python and Node tests. Updated both language catalogues.

Settings administrators with Attendances access can use Settings → Attendances → Employee phone app. The website company supplies branding. The manifest supplies the native launch screen. Training keeps its manifest. Only the exact public assets skip password, two-step and privacy redirects. Home remains protected. The worker stores only icons and the neutral offline page.

The local barcode renderer lacked its PNG backend. The scan card uses a server-generated QR image of the website’s absolute Home URL.

## Words

28 English strings with Vietnamese and Indonesian translations cover Employee phone app, Name under the icon, Icon picture, both help lines, three shortcuts, Put on home screen, the guide title, explanation, six steps, iPhone tip, Android fallback, buttons, scan title, instructions, alternative text and three offline lines.

## Verification

Passed 5 Python and 4 Node tests, 7 standalone template renders, Settings inheritance, 12 simulated manifest combinations, 9 logo outputs, worker and page simulations, Python compilation, XML schema, combined SCSS, JS syntax, translation coverage and whitespace checks. Minimum calculated text contrast on white was 5.81:1.

SSH and PostgreSQL were blocked. Eight HTTP tests, clone upgrade, administrator save and reopen, Playwright workflows and measurements, Chrome design review and real-device installation remain unverified. Automatic approval review denied the isolated Chrome tab. No test screenshots or PNG files were saved.

## Fix round 1

Changed pb_me_portal_website 19.0.1.3.1, pb_me_privacy 19.0.1.0.1 and pb_settings 19.0.1.22.6. Each website language has matching Home links, QR codes, manifest and worker. Separate worker URLs keep permission inside each language’s employee pages. Navigations pass through unchanged. Only exact public assets bypass the notice. Only current icon versions get long caching. Training keeps its own head tags.

Replaced the Attendances block with Settings → Your company → Employee phone app, beside Logo. Tenant and system administrators edit the website company. Added Vietnamese and Indonesian text.

Passed six Node and six platform BaseCase tests (sandbox process listing stubbed), standalone routing, template, privacy, caching and simulated Settings checks, translations for new text, compilation, XML, SCSS and JS checks. Two broader Settings translation checks fail identically on HEAD.

PostgreSQL and SSH were blocked. Still needed on a fresh ts_s5_walk copy are the upgrade, ten database tests, Chrome workflow, measurements and design review. Chrome idle tracking remains unverified. No commit, push, deployment or stash changes.
