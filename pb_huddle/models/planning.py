from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError

from .follow_up import FollowUp


class PlanSnapshot(models.Model):
    _name = 'pb.huddle.snapshot'
    _description = 'Huddle plan snapshot'
    _order = 'id desc'

    room_id = fields.Many2one('pb.huddle.room', required=True, ondelete='cascade', index=True)
    author_id = fields.Many2one('pb.huddle.member', required=True, ondelete='cascade')
    label = fields.Char(required=True, size=80)
    contents = fields.Json(required=True)


class GoalProgress(models.Model):
    _inherit = 'pb.huddle.goal'
    progress_log = fields.Json()
    confidence = fields.Selection([('high','On course'),('medium','Unsure'),('low','At risk')])

    def _log_number(self, actor):
        self.ensure_one()
        if self.target:
            entry=dict(at=fields.Datetime.to_string(fields.Datetime.now()),by=actor.id,
                       current=self.current,target=self.target,measure=self.measure or '')
            self.progress_log=[*(self.progress_log or []),entry]


class Planning(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = (*FollowUp._PUBLIC,'snapshots','confidence','teammate')

    def _op_teammate(self,room_id,member_id):
        actor=self._member(room_id)
        member=self._person(member_id,actor)
        profile=self._profile_for(member.user_id)
        return dict(skills=profile.skills or [],domains=profile.domains or [],
                    local=self._clock(member).fromutc(fields.Datetime.now().replace(tzinfo=self._clock(member))).strftime('%a %H:%M'))

    def _op_confidence(self,room_id,goal_id,confidence):
        actor=self._member(room_id,lock=True)
        goal=self._in_room('goal',goal_id,actor)
        if not goal.active or goal.owner_id!=actor:
            raise AccessError(_('Only the lead can share a forecast.'))
        if confidence not in ('high','medium','low',False):
            raise UserError(_('Choose a forecast.'))
        goal.confidence=confidence
        self._change(goal)
        return self._serialize(goal)

    def _op_snapshots(self,room_id,label=None,snapshot_id=None):
        actor=self._member(room_id,lock=label is not None)
        if snapshot_id:
            saved=self._in_room('snapshot',snapshot_id,actor)
            return dict(label=saved.label,**saved.contents)
        snapshots=self._rows('snapshot')
        scope=[('room_id','=',actor.room_id.id)]
        if label is not None:
            points=self._rows('brief').search(scope+[('current','=',True)],order='sequence,id')
            goals=self._rows('goal').search(scope)
            contents=dict(vision=[p.text for p in points if p.kind=='vision'],
                          strategy=[dict(title=p.title,text=p.text) for p in points if p.kind=='strategy'],
                          goals=[dict(id=g.id,name=g.name,owner=g.owner_id.id,target_day=str(g.target_day or ''),
                                      measure=g.measure or '',current=g.current,target=g.target,
                                      progress=self._serialize(g)['progress']) for g in goals])
            snapshots.create(dict(room_id=actor.room_id.id,author_id=actor.id,label=self._text(label,80),contents=contents))
        return snapshots.search(scope,limit=100).read(['label','author_id','create_date'],load=None)
