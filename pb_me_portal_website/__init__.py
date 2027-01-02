# Part of Payobook. See LICENSE file for full copyright and licensing details.
from . import models
from . import controllers


def post_init_hook(env):
    models.website.fix_footer_label(env)
