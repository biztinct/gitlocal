# -*- coding: utf-8 -*-
"""LEAVEPICK — a leave path (and a kind's use of one) is for one unit of ANY
grouping, kept in `unit_key` (`division:<id>` for the built-in grouping,
`unit:<id>` for a grouping split by a field) with its `grouping_id`.

Before the module's tables are updated, the existing rows for one part of the
business (`division_id`) get their key, so the new unique indexes on
`unit_key` (main row = no key) find every exception already keyed. Idempotent;
writes nothing else. On 2026-12-13 no live database had such a row.
"""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    cr.execute("SELECT id FROM pb_grouping WHERE kind = 'division' LIMIT 1")
    row = cr.fetchone()
    builtin = row[0] if row else None
    for table in ('pb_leave_path', 'pb_leave_path_use'):
        cr.execute("ALTER TABLE %s ADD COLUMN IF NOT EXISTS unit_key varchar"
                   % table)
        cr.execute("ALTER TABLE %s ADD COLUMN IF NOT EXISTS grouping_id "
                   "integer" % table)
        cr.execute("""
            UPDATE %s
               SET unit_key = 'division:' || division_id,
                   grouping_id = %%s
             WHERE division_id IS NOT NULL AND unit_key IS NULL
        """ % table, (builtin,))
        _logger.info('pb_leave_setup LEAVEPICK: %s rows of %s keyed by unit',
                     cr.rowcount, table)
