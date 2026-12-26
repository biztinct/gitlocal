# -*- coding: utf-8 -*-
"""SETTINGSFLOW P6 — the Demo data step, answered right on the Settings page.

The step shows how many demo people there are and offers "Add demo people" /
"Remove demo people", each asked first in the browser. Both REUSE the panel's
own buttons (`pb.demo.seed.action_load` / `action_remove`), so everything those
do is done here too — the register, the one-world-per-company rule, and, on a
database that is not a demo one, the request for approval instead of the change.

Removing is refused unless the caller says it asked first (`confirmed=True`):
the page always asks, naming how many people go, and a call that did not ask
is refused rather than trusted. Platform administrators only, like the panel.
"""
from odoo import api, models
from odoo.exceptions import AccessError, UserError


class PbSettingsDemoStep(models.AbstractModel):
    _inherit = 'pb.settings'

    def _demo_guard(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._("Only platform administrators can add or remove demo people."))

    def _demo_world(self):
        """This company's demo world (never the adopted panel of records the
        product made): the loaded one first, else an empty one, else nothing."""
        Seed = self.env['pb.demo.seed']
        worlds = Seed.search([('profile', '!=', 'adopted'), ('company_id', '=', self.env.company.id)],
                             order='id')
        return (worlds.filtered(lambda w: w.state == 'loaded')[:1]
                or worlds.filtered(lambda w: w.state == 'empty')[:1])

    @staticmethod
    def _demo_people(records):
        return len(records.filtered(lambda r: r.model_name == 'hr.employee' and not r.gone))

    @api.model
    def demo_state(self):
        """`{people, world: {id, name, loaded, people} | None}`.

        `people` = every demo person on this database (the step's fact);
        `world.people` = the ones a Remove would take out.
        """
        self._demo_guard()
        Record = self.env['pb.demo.record']
        world = self._demo_world()
        return {
            'people': self._demo_people(Record.search([('model_name', '=', 'hr.employee')])),
            'world': {
                'id': world.id,
                'name': world.name or '',
                'loaded': world.state == 'loaded',
                'people': self._demo_people(world.record_ids),
            } if world else None,
        }

    def _demo_answer(self, action):
        params = (action or {}).get('params') or {}
        return {
            'title': params.get('title') or '',
            'message': params.get('message') or '',
            'kind': params.get('type') or 'success',
            'state': self.demo_state(),
        }

    @api.model
    def demo_add(self):
        """Put this company's demo world in (the panel's own Load)."""
        self._demo_guard()
        world = self._demo_world()
        if world and world.state == 'loaded':
            raise UserError(self.env._("Demo people are already in. Remove them first to start again."))
        if not world:
            world = self.env['pb.demo.seed'].create({'company_id': self.env.company.id})
        return self._demo_answer(world.action_load())

    @api.model
    def demo_remove(self, confirmed=False):
        """Take this company's demo world out (the panel's own Remove).

        Refused unless `confirmed` is True: the page asks first, every time.
        """
        self._demo_guard()
        if confirmed is not True:
            raise UserError(self.env._("Removing demo people must be confirmed first."))
        world = self._demo_world()
        if not world or world.state != 'loaded':
            raise UserError(self.env._("There are no demo people to remove."))
        return self._demo_answer(world.action_remove())
