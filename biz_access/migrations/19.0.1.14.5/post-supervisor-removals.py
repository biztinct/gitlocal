def migrate(cr, version):
    # Preserve the last explicit removal made before managers inherited this role.
    cr.execute("""
        INSERT INTO biz_approval_portal_supervisor_block_rel (user_id, company_id)
        SELECT latest.user_id, latest.company_id FROM (
            SELECT DISTINCT ON (user_id, company_id) user_id, company_id, name
              FROM pb_access_event
             WHERE name IN ('Supervisor role removed', 'Supervisor role granted')
               AND user_id IS NOT NULL AND company_id IS NOT NULL
             ORDER BY user_id, company_id, id DESC
        ) latest
        WHERE latest.name = 'Supervisor role removed'
          AND NOT EXISTS (
              SELECT 1 FROM biz_approval_portal_supervisor_rel g
               WHERE g.user_id = latest.user_id AND g.company_id = latest.company_id)
        ON CONFLICT DO NOTHING
    """)
    # Interim grants made through Access while waiting for this upgrade should
    # follow the team once it is live. Keep all other manual grants as issued.
    cr.execute("""
        DELETE FROM biz_approval_portal_supervisor_rel g
        USING (
            SELECT DISTINCT ON (user_id, company_id) user_id, company_id, name, reason
              FROM pb_access_event
             WHERE name IN ('Supervisor role removed', 'Supervisor role granted')
             ORDER BY user_id, company_id, id DESC
        ) latest
        WHERE g.user_id = latest.user_id AND g.company_id = latest.company_id
          AND latest.name = 'Supervisor role granted'
          AND latest.reason = %s
    """, ['Interim Supervisor access for current direct reports pending automatic team access.'])
