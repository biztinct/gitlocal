# -*- coding: utf-8 -*-
"""APPROVALS P8 — the HR lead becomes a group of people ("any one of them").

Owner ruling O1 (2026-12-10). The role catalogue (`data/roles.xml`) is
`noupdate`, so a database installed before this version keeps `is_pool` off
for `hr_lead` until something sets it: the 19.0.1.11.0 post-migration calls
`make_hr_lead_a_group`, and so can a test on a copy that had it unset.

WHAT CHANGES FOR WHOM: NOTHING, until an administrator adds a second person.
Each existing HR-lead row's holder becomes the only member of its group, so
the same person is asked. The stored BACKUP is NOT added — a group has no
backup — and it is NOT deleted either: it stays on the row, recoverable, and
the engine simply never reads it for a group (`_resolve_step_people`). The
counts this returns are what the release note tells the owner (rows whose
backup no longer stands in).

Plain SQL on purpose: no `write_date` moves on a role or a row, no ORM write
hook fires (`biz.approval.responsibility.write` would otherwise try to seat
"new" members on open requests — and a holder who becomes a group of one is
not new: they already hold every seat they should). Idempotent: a second run
finds the flag set and every group filled and changes nothing.
"""

import logging

_logger = logging.getLogger(__name__)


def make_hr_lead_a_group(env):
    """Set `is_pool` on `hr_lead` and fill each row's group from its holder.

    Returns a dict of counts for the log and the report:
    ``flag_set`` (0/1), ``rows`` (HR-lead rows, archived included),
    ``filled`` (rows whose holder became the only member just now),
    ``with_backup`` (active rows that carry a backup the group will not use).
    """
    cr = env.cr
    cr.execute("SELECT id, is_pool FROM biz_approval_role WHERE key = %s",
               ('hr_lead',))
    found = cr.fetchone()
    out = {'flag_set': 0, 'rows': 0, 'filled': 0, 'with_backup': 0}
    if not found:
        return out
    role_id, is_pool = found
    if not is_pool:
        cr.execute("UPDATE biz_approval_role SET is_pool = TRUE "
                   "WHERE id = %s", (role_id,))
        out['flag_set'] = 1
    cr.execute("""
        INSERT INTO biz_approval_resp_pool_rel (resp_id, user_id)
        SELECT r.id, r.user_id
          FROM biz_approval_responsibility r
         WHERE r.role_id = %s
           AND r.user_id IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM biz_approval_resp_pool_rel p
                            WHERE p.resp_id = r.id)
        ON CONFLICT DO NOTHING
    """, (role_id,))
    out['filled'] = cr.rowcount
    cr.execute("SELECT count(*), "
               "count(*) FILTER (WHERE active AND backup_user_id IS NOT NULL) "
               "FROM biz_approval_responsibility WHERE role_id = %s",
               (role_id,))
    out['rows'], out['with_backup'] = cr.fetchone()
    env.invalidate_all()
    env.registry.clear_cache()
    return out
