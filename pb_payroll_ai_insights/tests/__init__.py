# -*- coding: utf-8 -*-
from . import test_action_envelope
from . import test_data_access
from . import test_egress
from . import test_redaction
from . import test_prompt_branding
from . import test_schemectx_p2_grouping
# PAYAI P0 — pulse rights, provider system turns, chat config purpose.
from . import test_p0_gates
# ONECHAT OC1 — one conversation: markers, helper status, the catch-all.
from . import test_onechat_conversation
# ONECHAT OC2 — the pill decides the answer language.
from . import test_onechat_prompt
# ONECHAT OC3 — voice: recognition language, formats, the hint, the log.
from . import test_onechat_voice
# WDGAP QF1 — alerts per company, one per thing, Home reader.
from . import test_wdgap_qf1_pulse
from . import test_location_headcount
# PAYAI CALM close-out — one conversation per person (no twin on first open).
from . import test_one_session
# PLAINWORDS P2b — PayAI answers typed questions in the plain style.
from . import test_plainwords_prompt
# SETTINGSFLOW P5 — the onboarding prompt knows First time.
from . import test_settingsflow_p5
from . import test_payai_desk_settings
# PAYAIPRIVACY — saved chats, pinned charts, alerts, the provider key, company reach.
from . import test_payaiprivacy
from . import test_chatlook_bar
from . import test_past_chats
