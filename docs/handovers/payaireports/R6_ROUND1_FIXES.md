# R6 round 1 — fixes for the screen part (from an independent check)

Same rules as R6_EXPLAIN_SCREEN.md (no commit, do not touch the orchestrator's files, report in
200 words or fewer).

1. **Critical — the settings patch targets the wrong template.**
   `static/src/provider_settings_patch.xml:3` extends `ProviderConnections`, but the
   `desk_enabled` control is in the separate template `pb_payroll_ai_insights.ProviderEditor`
   (`pb_payroll_ai_insights/static/src/components/provider_settings/provider_settings.xml:62,119`).
   The xpath matches nothing in `ProviderConnections`, so template inheritance throws and the whole
   AI providers panel fails to render. Inherit `pb_payroll_ai_insights.ProviderEditor`. Check how
   `ProviderEditor` gets its state/props (it may be a sub-template called with `t-call`, sharing the
   parent's context, or a component with props) and bind the switch accordingly.
   Fix the test too: `test_settings_switch_extends_both_connection_editors` must apply the xpath
   to the NAMED template's own element tree (parse the XML, find the `t-name`, evaluate the
   expression there), not search the whole file.
2. **High — the switch must be one choice for the company, not per connection.**
   `_share_desk_values` (`pb_payroll_ai_insights/models/payroll_ai_config.py:366-373`) copies only
   `desk_enabled` and `desk_monthly_limit` to the company's other connections. The server reads
   whichever connection `get_active_config` returns, so with two connections "off" on one can leave
   the other still sending report figures. Extend `_share_desk_values` in
   `pb_payai_reports/models/provider_settings.py` (super + `report_insights`) so every connection
   the parent shares to gets the same value. In `provider_settings_patch.js`, `add()` must start
   from the company's saved value (as the parent does for the Desk values), not from off. Add a
   Python test (`tests/test_provider_settings.py`, tagged `payai_reports`, registered in
   `tests/__init__.py`) with two connections of one company: switch on via the same save path the
   screen uses → both rows on; switch off → both off; a user without the PayAI administrator group
   cannot change it; another company's connection is not changed. Follow the set-up used in
   `pb_payroll_ai_insights/tests/test_payai_desk_settings.py`. You cannot run it; the orchestrator will.
3. **Medium — focus.** `report_page.js:110-112` moves focus to the panel heading for every
   `explained` payload. Move focus only after the button or the chip was pressed. For a typed line
   (compose box or chat) show the panel and scroll it into view, and leave the cursor where it is.
4. **Low — the Explain button while a request runs.** It disappears, so `t-att-disabled` never
   applies. Keep it visible and disabled while any request is pending.
5. Check that the SCSS compiles: `report_page.scss:349` uses
   `:not(.par-explain + .par-update)` — a complex selector inside `:not()`. Replace it with a
   plain selector that does the same (for example style `.par-explain + .par-update` directly).
6. Also add, in `pb_payroll_ai_insights/__manifest__.py`, a version bump of the last number
   (its script file changed by one line, so browsers need the new bundle).
