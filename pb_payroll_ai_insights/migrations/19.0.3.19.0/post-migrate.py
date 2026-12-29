# -*- coding: utf-8 -*-
"""PAYAIPRIVACY (29 Dec 2026) — alerts written before alerts carried a company.

`rule_payai_pulse_company` no longer lets an alert with NO company through
(with no company on it, it was shown to the payroll readers of every company).
Left alone those rows would stay open for ever where nobody can see or close
them: `_resolve_gone` works by company and by key, and they have neither.

  * a database with exactly ONE active company: the alerts can only be that
    company's, so they are filed under it and stay on its alerts list;
  * a database with several: nobody can say whose they were, so they are
    closed. The nightly scan raises a condition that still holds again, this
    time with its company.

Plain SQL on purpose: no record rule, no chatter, no recompute.
"""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("SELECT to_regclass('payroll_ai_pulse')")
    if not cr.fetchone()[0]:
        return
    cr.execute("SELECT id FROM res_company WHERE active ORDER BY id")
    companies = [row[0] for row in cr.fetchall()]
    if len(companies) == 1:
        cr.execute(
            "UPDATE payroll_ai_pulse SET company_id = %s WHERE company_id IS NULL",
            (companies[0],))
        _logger.info("PAYAIPRIVACY: %s alert(s) with no company filed under "
                     "company %s", cr.rowcount, companies[0])
    else:
        cr.execute(
            "UPDATE payroll_ai_pulse SET state = 'resolved' "
            "WHERE company_id IS NULL AND state IN ('new', 'acknowledged')")
        _logger.info("PAYAIPRIVACY: %s alert(s) with no company closed "
                     "(%s active companies)", cr.rowcount, len(companies))
