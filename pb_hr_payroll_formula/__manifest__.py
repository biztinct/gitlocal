# -*- coding: utf-8 -*-
{
    'name': 'Excel Formula Payroll Calculator',
    # 19.0.1.169.0 — WDGAP S5-B: provenance via `late_minutes` (input_provenance VIAS).
    'version': '19.0.1.176.10',
    # RD49 — put the monthly fetch on the 5th at 02:00 (see hooks.py).
    'post_init_hook': 'rd49_schedule_monthly_fetch',
    'category': 'Human Resources/Payroll',
    'summary': 'State-of-the-art Excel-like formula-based salary calculation engine',
    'description': """
Excel Formula Payroll Calculator
================================

A modern, visually stunning module that provides Excel-like formula-based
salary rule configuration with an intuitive drag-and-drop interface.

Key Features:
-------------
* Excel-like grid interface with column letters (A, B, C...Z, AA, AB, etc.)
* Drag-and-drop column reordering with automatic formula reference updates
* Formula bar with syntax highlighting and autocomplete
* Real-time formula validation and circular reference detection
* Light/Dark theme support with smooth animations
* Multi-system HR integration (Zoho People, Excel Import, SAP, Workday, Oracle HCM)
* Advanced sample data testing with anonymized employee comparison
* Seamless integration with existing payroll workflow
* Multi-worksheet Excel import with dynamic header detection
* Component type extraction from merged cells
* Cross-worksheet formula resolution
* Data source mapping for missing fields

Technical Features:
------------------
* Uses Python 'formulas' library for Excel-to-Python conversion
* OWL-based modern frontend components
* Full backward compatibility with spreadsheet-based calculation

Author: Anthropic Claude Code
License: LGPL-3
    """,
    'author': 'Anthropic Claude Code',
    'website': 'https://github.com/anthropics/claude-code',
    'license': 'LGPL-3',
    'depends': [
        'om_hr_payroll',
        'pb_hr_payroll_base',
        'web',
        'mail',
        # Approval Matrix P4 — a change to a live pay scheme is a request like
        # any other. The ENGINE only: the Matrix UI module would drag the hub,
        # the rail and the import kit into every payroll install for nothing.
        'biz_approval_workflow',
    ],
    'external_dependencies': {
        # 'formulas' is an OPTIONAL runtime dep — formula_engine/converter.py does
        # `try: import formulas / except ImportError: <regex fallback>`. Declaring it
        # hard here wrongly blocks module upgrade when the package is absent, so it is
        # intentionally NOT listed. Install it (pip) to enable the richer Excel parser.
        'python': ['openpyxl'],
    },
    'data': [
        # Security
        'security/formula_security.xml',
        'security/ir.model.access.csv',
        'security/import_approval_rules.xml',
        'security/p7_proposal_rules.xml',
        'security/application_source_security.xml',
        'security/payroll_period_input_security.xml',

        # Data
        'data/formula_functions_data.xml',
        'data/payroll_accounting_data.xml',
        'data/legislation_pack_data.xml',
        # Integrations Cycle 3 — the vendor catalogues. Endpoints load BEFORE
        # the mapping templates that quote their codes in `endpoint_code`: the
        # resolution happens at apply time and not at load time, so the order is
        # not load-bearing, but reading the file list top-down should tell the
        # same story the apply does.
        'data/integration_endpoints.xml',
        'data/mapping_templates.xml',
        # Integrations Cycle 6 — what each of those feeds RETURNS. Loads after
        # the endpoints whose `code` its rows quote, for the same
        # read-top-down-and-the-story-holds reason.
        'data/integration_endpoint_fields.xml',
        # RD49 — the monthly 'fetch last month' schedule (opt-in per connector).
        'data/integration_cron_data.xml',
        'data/transformation_rule_templates.xml',
        'data/formula_snippet_data.xml',

        # Views
        'views/assets.xml',
        'views/formula_config_views.xml',
        'views/formula_rule_views.xml',
        'views/payroll_tax_table_views.xml',
        'views/integration_views.xml',
        # RD53 — inherits the two views above, so it must load AFTER them.
        'views/integration_cron_views.xml',
        'views/api_data_store_views.xml',
        'views/api_transformation_rule_views.xml',
        'views/payroll_import_views.xml',
        'views/contract_component_change_views.xml',
        'views/contract_advantage_typed_views.xml',
        'views/payslip_config_views.xml',
        'views/payslip_import_mapping_views.xml',
        'views/hr_employee_views.xml',
        'views/payroll_cycle_carryover_views.xml',
        'views/payroll_cycle_component_mapping_views.xml',
        'views/payroll_proration_views.xml',
        'views/payroll_retro_views.xml',
        # Wizards (actions used by views below)
        'wizards/wizard_views.xml',
        'wizards/integration_onboarding_views.xml',
        'wizards/multisheet_wizard_views.xml',
        'wizards/payslip_config_wizard_views.xml',
        'wizards/payslip_import_mapping_wizard_views.xml',
        'wizards/payroll_cycle_component_mapping_wizard_views.xml',
        'wizards/mapping_test_wizard_views.xml',
        'wizards/shadow_import_wizard_views.xml',
        'views/sample_data_views.xml',
        'views/menu_views.xml',
        'views/hr_payslip_formula_views.xml',
        'views/hr_payslip_run_views.xml',
        'views/application_source_views.xml',
        'views/payroll_period_input_views.xml',
        # Reports
        'report/shadow_certificate.xml',
        'report/payslip_themed.xml',
    ],
    'demo': [
        'data/demo_formula_config.xml',
    ],
    'assets': {
        'web.assets_backend': [
            # SCSS - Core styling only
            'pb_hr_payroll_formula/static/src/scss/excel_grid.scss',
            'pb_hr_payroll_formula/static/src/scss/animations.scss',

            # Multi-sheet wizard custom styling and functionality
            'pb_hr_payroll_formula/static/src/css/multisheet_wizard.css',
            'pb_hr_payroll_formula/static/src/css/payslip_json_wrap.css',
            'pb_hr_payroll_formula/static/src/css/formula_rule_list.css',
            'pb_hr_payroll_formula/static/src/js/multisheet_enhancements.js',
            'pb_hr_payroll_formula/static/src/js/formula_grid_top_scroll.js',
            # T4.4 — source-field autocomplete widget (integration field mapping)
            'pb_hr_payroll_formula/static/src/js/source_field_autocomplete.js',
            'pb_hr_payroll_formula/static/src/xml/source_field_autocomplete.xml',
            'pb_hr_payroll_formula/static/src/js/application_source_field.js',
            'pb_hr_payroll_formula/static/src/xml/application_source_field.xml',
            # PDR P2 W3b — contract component answers as words
            'pb_hr_payroll_formula/static/src/js/value_word_field.js',
            'pb_hr_payroll_formula/static/src/xml/value_word_field.xml',

            # NOTE: Custom Excel grid widget JS disabled until proper implementation
            # The standard Odoo tree view is used instead for formula configuration
            # To re-enable custom widget, uncomment the following lines:
            #
            # 'pb_hr_payroll_formula/static/src/js/formula_bar.js',
            # 'pb_hr_payroll_formula/static/src/js/column_header.js',
            # 'pb_hr_payroll_formula/static/src/js/cell_editor.js',
            # 'pb_hr_payroll_formula/static/src/js/formula_autocomplete.js',
            # 'pb_hr_payroll_formula/static/src/js/grid_actions.js',
            # 'pb_hr_payroll_formula/static/src/scss/formula_bar.scss',
            # 'pb_hr_payroll_formula/static/src/scss/dark_theme.scss',
            # 'pb_hr_payroll_formula/static/src/xml/excel_grid_templates.xml',
            # 'pb_hr_payroll_formula/static/src/xml/formula_components.xml',
        ],
    },
    'images': ['static/description/icon.png'],
    'installable': True,
    'application': True,
    'auto_install': False,
    'sequence': 1,
}
