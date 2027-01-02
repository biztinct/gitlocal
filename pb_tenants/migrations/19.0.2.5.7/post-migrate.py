"""Rename only the two unchanged English plan names in this database."""


def migrate(cr, version):
    if not version:
        return
    for xml_id, old, new in (('plan_starter', 'Starter', 'Essential'),
                             ('plan_growth', 'Growth', 'Professional')):
        # Update only matching JSON keys. In particular do not materialise
        # missing translations, run plan_save or change invoice snapshots.
        cr.execute("""
            UPDATE pb_plan AS p
               SET name = p.name || jsonb_build_object('en_US', %s::text)
                      || CASE WHEN p.name->>'vi_VN' = %s THEN jsonb_build_object('vi_VN', %s::text)
                              ELSE '{}'::jsonb END
                      || CASE WHEN p.name->>'id_ID' = %s THEN jsonb_build_object('id_ID', %s::text)
                              ELSE '{}'::jsonb END
              FROM ir_model_data AS d
             WHERE d.module = 'pb_tenants' AND d.name = %s AND d.model = 'pb.plan'
               AND p.id = d.res_id AND p.name->>'en_US' = %s
        """, (new, old, new, old, new, xml_id, old))
