# -*- coding: utf-8 -*-
# LEARNOS Phase 3 — the provisioning currency decision.
from . import test_currency
from . import test_tenant_admin_rails
from . import test_tenant_sync
# FLEET P1 — drift, versions, the release stamp.
from . import test_sync_rules
from . import test_release
# FLEET P2A — notices, the release history, and the one door out.
from . import test_tenancy_rules
from . import test_tenancy_push
# FLEET P2B — rings, windows and the rollout job.
from . import test_rollout_rules
from . import test_rollout
# FLEET P3 — alerts that reach a human, capacity, and the public page.
from . import test_alert_rules
from . import test_alerts
# FLEET P4 — which parts of the product each customer gets.
from . import test_feature_rules
from . import test_features
# FLEET P5 — plans, the meter, invoices and a customer's standing.
from . import test_billing_rules
from . import test_billing
# FLEET P6 — support access from the platform's side.
from . import test_support
# ERRORS E4-1 — how much of their own brand each customer gets.
from . import test_brand_rules
# Approval Matrix P7 — two owners agree before a customer is paused.
from . import test_p7_platform
from . import test_backup_retention
# UPDATES P3c — a new client's administrator approves its bank details.
from . import test_p3c_bank_approver
# SETTINGSFLOW P4 — a new tenant starts its Settings in First time.
from . import test_settings_first_time
