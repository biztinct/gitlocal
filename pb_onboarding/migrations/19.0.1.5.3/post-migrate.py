"""Carry forward actual partners, never lists of people with payroll permissions."""


def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        UPDATE hr_employee AS partner SET pb_hr_partner = TRUE
          FROM res_users AS u
         WHERE partner.user_id = u.id AND partner.active AND u.active AND NOT u.share
           AND (EXISTS (
                 SELECT 1 FROM hr_employee AS staff
                  WHERE staff.active AND staff.company_id = partner.company_id
                    AND staff.hrbp_user_id = u.id)
             OR EXISTS (
                 SELECT 1 FROM pb_hrbp_rule AS rule
                  WHERE rule.active AND rule.hrbp_user_id = u.id
                    AND (rule.company_id IS NULL OR rule.company_id = partner.company_id)))
    """)
