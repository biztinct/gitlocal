# -*- coding: utf-8 -*-
from . import models


def post_init_hook(env):
    """LEAVESETUP P1: every company gets its four ready-made approval paths
    and a main path for each kind of leave (the same idempotent call the
    upgrade's migration and a new company make).
    LEAVESETUP P2: then every company whose leave route is still the seeded
    one is switched onto its paths (the P2 migration's own call, LS3)."""
    companies = env['res.company'].sudo().search([])
    companies._lp_ensure_company()
    companies._lp_auto_adopt()
