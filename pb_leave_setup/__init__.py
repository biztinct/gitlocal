# -*- coding: utf-8 -*-
from . import models


def post_init_hook(env):
    """LEAVESETUP P1: every company gets its four ready-made approval paths
    and a main path for each kind of leave (the same idempotent call the
    upgrade's migration and a new company make). Adopts nobody."""
    env['res.company'].sudo().search([])._lp_ensure_company()
