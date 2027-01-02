def migrate(cr, version):
    cr.execute("""
        UPDATE pb_huddle_member m
           SET tz = COALESCE(NULLIF(p.tz,''), r.tz), last_morning_date = r.last_morning_date
          FROM res_users u JOIN res_partner p ON p.id = u.partner_id, pb_huddle_room r
         WHERE m.user_id = u.id AND m.room_id = r.id AND m.tz IS NULL
    """)
