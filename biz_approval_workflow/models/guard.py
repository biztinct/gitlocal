# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""APPROVAL-LOCK — a request changes only through the engine's own code.

Before this, every internal login could write a request, its steps and its
seats, and create decisions and events, straight over RPC: take somebody's
seat (`acting_user_id`), set a request to approved, invent a history line. The
engine refused a forged decision, but the state, the seats and the trail
around it could be forged without one.

Now no access line gives write, create or unlink on a request, a step, a seat,
a decision or an event, and the guard below refuses every change that does
not come from the engine itself, for every login, under ``sudo()`` too, so a
wider access line added later or a stray ``sudo()`` cannot reopen it.

The marker is a Python context variable, not an Odoo context key: it lives in
this process only, so nothing a caller sends (arguments, context keys) can
switch it on. The engine opens it for the length of one of its own calls
(`engine_door`); while it is open the guarded models write as the system,
because the access lines no longer allow the person to. ``sudo()`` does not
change ``env.uid``, so every trail keeps the real person's name.

Server code outside the engine that has a real reason to touch one of these
rows (a fixture in a test, a migration, a module adding a note to the request
it just sent in) opens the guard explicitly with ``with engine_writes():``.
"""

import contextvars
import functools
from contextlib import contextmanager

from odoo import api, models
from odoo.exceptions import AccessError

_ENGINE_WRITES = contextvars.ContextVar('biz_approval_engine_writes',
                                        default=False)


@contextmanager
def engine_writes():
    """Open the guard for the engine's own code, for the block only."""
    token = _ENGINE_WRITES.set(True)
    try:
        yield
    finally:
        _ENGINE_WRITES.reset(token)


def engine_door(method):
    """Decorator: run one engine method with the guard open.

    Put it UNDER ``@api.model`` (closest to the function): `functools.wraps`
    copies the function's attributes, and Odoo's decorator then marks the
    wrapper itself.
    """
    @functools.wraps(method)
    def door(*args, **kwargs):
        with engine_writes():
            return method(*args, **kwargs)
    return door


def engine_writing():
    """True while the engine's own code is running in this process."""
    return _ENGINE_WRITES.get()


def refuse(env):
    raise AccessError(env._(
        "Approval requests, their steps and their history change only "
        "through the approval buttons: send in, approve, send back, turn "
        "down, withdraw, move to someone else or try again."))


class BizApprovalEngineOwned(models.AbstractModel):
    """The guard, shared by the request, its steps and its seats."""
    _name = 'biz.approval.engine.owned'
    _description = 'Changed only by the approval engine'

    def _engine_free_fields(self):
        """Fields anybody may still write through the ordinary access rules:
        the discussion (followers, messages, activities), never the request."""
        free = set()
        mine = set(self._fields)
        for mixin in ('mail.thread', 'mail.activity.mixin'):
            if mixin not in self.env:
                continue
            names = set(self.env[mixin]._fields) - set(models.MAGIC_COLUMNS) \
                - {'display_name'}
            if names and names <= mine:
                free |= names
        return free

    @api.model_create_multi
    def create(self, vals_list):
        if not engine_writing():
            refuse(self.env)
        records = super(BizApprovalEngineOwned, self.sudo()).create(vals_list)
        return records.with_env(self.env)

    def write(self, vals):
        if engine_writing():
            return super(BizApprovalEngineOwned, self.sudo()).write(vals)
        if vals and set(vals) <= self._engine_free_fields():
            return super().write(vals)
        refuse(self.env)

    def unlink(self):
        if not engine_writing():
            refuse(self.env)
        return super(BizApprovalEngineOwned, self.sudo()).unlink()
