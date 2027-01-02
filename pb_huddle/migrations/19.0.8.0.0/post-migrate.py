def migrate(cr, version):
    cr.execute("""UPDATE pb_huddle_brief SET key=replace(gen_random_uuid()::text,'-','')
                  WHERE kind='strategy' AND current AND key IS NULL""")
    cr.execute("UPDATE pb_huddle_goal SET touched_at=write_date")
