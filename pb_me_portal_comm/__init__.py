# Part of Payobook. See LICENSE file for full copyright and licensing details.
from . import models
from . import controllers


def post_init_hook(env):
    env['pb.wall.post']._sync_sent()
