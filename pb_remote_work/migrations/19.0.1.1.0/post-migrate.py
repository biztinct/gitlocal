# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PORTAL3 P4 — rules made before "Start using these rules" existed were in
use: keep them in use (a new rules record now starts not in use)."""


def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        UPDATE pb_remote_policy
           SET in_use = TRUE, in_use_since = COALESCE(in_use_since, write_date, now())
         WHERE in_use IS NOT TRUE AND active
    """)
