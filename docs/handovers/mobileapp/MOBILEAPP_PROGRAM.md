# MOBILEAPP: the employee pages feel like a phone app

Started 2026-12-22. Orchestrator: Claude Fable 5.2. Route chosen by the owner: Fable + Codex.
Mock-up (approved by the owner 2026-12-22): `docs/design/mobile-app-poc.html`.

## Goal
On a phone, the employee pages under `/my` look and behave like an app: clock in / out first, quick icons along
the bottom, alerts, a More page, a home-screen icon, and a guide to add it (iPhone / Android only, never on a laptop).
On a laptop nothing changes, apart from one small "scan to open on your phone" card (stage 2).

## Owner decisions
- OD1 Scope: employees only (`/my`). HR and payroll office screens are untouched.
- OD2 Build it as in the mock-up.
- OD3 Home-screen icon: each company's own name and logo, uploaded by its administrator.
- OD4 Clock in with no signal: keep it on the phone, send it when the signal is back, HR sees it marked "sent late".
- OD5 Stay signed in on a phone for 30 days. (Orchestrator builds this part: security.)
- Orchestrator picks, told to the owner: OP1 the fourth icon is Approvals for managers and Requests for everyone else;
  OP2 pay amounts are hidden until tapped.

## Stages
| Stage | Content | Builder |
|---|---|---|
| P1 | Phone shell: bottom bar, clock card first on Home, More page with search, back arrow on inner pages | gpt-6.3-astra high |
| P2 | Manifest per company, service worker, install guide, splash, desktop QR card, 30-day sign-in | gpt-6.3-astra high (+ orchestrator for sessions) |
| P3 | Bell and alerts list, web push, icon badge, icon shortcuts | gpt-6.3-astra high |
| P4 | Offline notice, last-saved view, clock-ins queued and sent late | gpt-6.3-astra high |
| P5 | Pay amounts hidden until tapped, lessons, languages sweep | gpt-6.2-sol medium |

Checker for every stage: Opus 5.5 high, new agent. Browser walks: Sonnet 5.5 medium.

## Differences between the mock-up and the product (found while collecting facts)
- D1 The product has no breaks in the portal clock. The mock-up's "Start break" is not built unless the owner asks.
- D2 The product has no geofence. "You are at Head office" cannot be shown truthfully. P1 shows the existing
  wording about the place being kept with each punch, only when the company keeps locations.
- D3 Sign-in length is one setting per database (`sessions.max_inactivity_seconds`, core default 7 days, sliding).
  It cannot be "30 days on phones only" without custom session code. Plan: a per-database setting (7 or 30 days) that
  the administrator can change in Settings; it applies to every sign-in on that database, laptops included.
  The owner must confirm this before it is set to 30 days.
