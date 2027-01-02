# Part of Payobook. See LICENSE file for full copyright and licensing details.
from . import models
from . import controllers


def post_init_hook(env):
    """Lay the default remote-work route for every company that exists
    (a company made later gets it from `res.company.create`)."""
    from .models.remote_work import seed_all
    seed_all(env)
