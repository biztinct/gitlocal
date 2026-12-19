"""TIMEOFF2 P4: add the country columns BEFORE the module loads.

A new stored computed column is computed by the ORM on load, and its flush
stamps ``write_date`` on every holiday row. Adding the columns here (empty)
means the ORM finds them and computes nothing; ``post-migrate`` fills them by
plain SQL. No holiday row is written through the ORM, so stock re-counts no
leave and nobody is told anything (ledger G3, FACTS F25).
"""


def migrate(cr, version):
    for table, column in (('resource_calendar', 'pb_country_id'),
                          ('resource_calendar_leaves', 'pb_country_id'),
                          ('pb_holiday_batch', 'country_id')):
        cr.execute("SELECT 1 FROM information_schema.tables WHERE table_name = %s", [table])
        if cr.fetchone():
            cr.execute('ALTER TABLE "%s" ADD COLUMN IF NOT EXISTS "%s" integer' % (table, column))
