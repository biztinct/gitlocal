"""Move only stock OpenAI Insights selections to Luna, including inactive starters."""


def migrate(cr, version):
    cr.execute("""
        UPDATE payroll_ai_config
           SET model_name = CASE WHEN model_name = 'gpt-4o-mini' THEN 'gpt-6-luna' ELSE model_name END,
               onboarding_model = CASE WHEN onboarding_model = 'gpt-4o-mini'
                                       THEN 'gpt-6-luna' ELSE onboarding_model END,
               write_date = now() AT TIME ZONE 'UTC'
         WHERE provider_type = 'openai' AND purpose = 'insights'
           AND COALESCE(base_url, '') = ''
           AND (model_name = 'gpt-4o-mini' OR onboarding_model = 'gpt-4o-mini')
    """)
