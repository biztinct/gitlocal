from datetime import timedelta
from uuid import UUID

import pytz

from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import email_normalize

from ..consts import EDIT_MINUTES, MAX_MESSAGE, PAGE_SIZE


class HuddleAPI(models.AbstractModel):
    _name = 'pb.huddle.api'
    _description = 'Huddle'

    # Only these operations are reachable through the HTTP dispatcher. The
    # implementations are private so generic model RPC cannot change the caller context.
    _PUBLIC = (
        'boot', 'state', 'messages', 'sync', 'seen', 'room_create', 'room_save',
        'admin_join', 'member_invite', 'member_add', 'member_remove', 'member_role',
        'leave', 'invite_link', 'prefs_save', 'post', 'edit', 'remove',
    )

    @api.model
    def _dispatch(self, method, args):
        if not isinstance(method, str) or method not in self._PUBLIC or not isinstance(args, dict):
            raise AccessError(_('This action is unavailable.'))
        return getattr(self, '_op_' + method)(**args)

    def _rows(self, model):
        return self.env['pb.huddle.' + model].sudo()

    def _member(self, room_id, *, lock=False, admin=False):
        member = self._rows('member').search([
            ('room_id', '=', int(room_id)), ('user_id', '=', self.env.uid),
            ('active', '=', True), ('room_id.active', '=', True),
        ], limit=1)
        if not member or (admin and member.role != 'admin'):
            raise AccessError(_('Ask an admin to add you.'))
        if lock:
            self._lock_room(member.room_id)
        return member

    def _lock_room(self, room):
        # A write also forces a stale repeatable-read transaction to retry.
        self.env.cr.execute('UPDATE pb_huddle_room SET write_date=NOW() WHERE id=%s', [room.id])

    def _in_room(self, model, record_id, member):
        if type(record_id) is not int and not (isinstance(record_id, str) and record_id.isascii() and record_id.isdecimal()):
            raise AccessError(_('This item is unavailable.'))
        row = self._rows(model).browse(int(record_id)).exists()
        if not row or row.room_id != member.room_id:
            raise AccessError(_('This item is unavailable.'))
        return row

    def _change(self, row, op='save'):
        room = row if row._name == 'pb.huddle.room' else row.room_id
        change = self._rows('change').create({
            'room_id': room.id, 'model': row._name.removeprefix('pb.huddle.'),
            'res_id': row.id, 'op': op,
        })
        for partner in room.member_ids.filtered('active').user_id.partner_id:
            self.env['bus.bus']._sendone(partner, 'pb_huddle/poke', {'room': room.id, 'cursor': change.id})

    def _system(self, actor, body, sys_kind=None):
        if self.env.context.get('huddle_from_card') and sys_kind != 'member':
            return self._rows('message').browse()
        row = self._rows('message').create({
            'room_id': actor.room_id.id, 'author_id': actor.id,
            'kind': 'system', 'sys_kind':sys_kind or 'other', 'body': body, 'ai_excluded': True,
        })
        self._change(row)
        return row

    def _may_start(self):
        return (self.env.user.has_group('base.group_system')
                or self.env.user.has_group('pb_hr_payroll_base.group_payroll_super_admin'))

    def _op_boot(self, tz=None):
        user = self.env.user
        memberships = self._rows('member').search([('user_id', '=', user.id), ('room_id.active', '=', True)])
        if isinstance(tz, str) and tz in pytz.all_timezones_set:
            memberships.filtered(lambda m: m.tz != tz).write({'tz':tz})
        rooms = memberships.room_id
        joinable = self._rows('room').search([('id', 'not in', rooms.ids)]) if user.has_group('base.group_system') else self._rows('room')
        return {'uid': user.id, 'rooms': [{'id': r.id, 'name': r.name} for r in rooms],
                'joinable': [{'id': r.id, 'name': r.name} for r in joinable],
                'can_create': self._may_start() or any(m.role == 'admin' for m in memberships)}

    def _new_member(self, room, user, role='member', inviter=None):
        self.env.cr.execute('UPDATE res_users SET write_date=NOW() WHERE id=%s', [user.id])
        members = self._rows('member').with_context(active_test=False)
        row = members.search([('room_id', '=', room.id), ('user_id', '=', user.id)], limit=1)
        if row.active:
            return row
        values = {'active': True, 'role': role, 'joined_at': fields.Datetime.now(),
                  'invited_by': inviter.id if inviter else False, 'present_until': False}
        if row:
            row.write(values)
        else:
            row = members.create(dict(values, room_id=room.id, user_id=user.id,
                                      colour_index=members.search_count([('room_id', '=', room.id)]) % 8))
        user.sudo().write({'group_ids': [Command.link(self.env.ref('pb_huddle.group_huddle_member').id)]})
        self._change(row)
        return row

    def _text(self, value, limit):
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            raise UserError(_('Enter text of up to %s characters.', limit))
        return value.strip()

    def _op_room_create(self, name, tz=None):
        if not self._op_boot()['can_create']:
            raise AccessError(_('Ask an admin to start a room.'))
        room = self._rows('room').create({'name': self._text(name, 100), 'company_id': self.env.company.id,
                                          'tz': tz if isinstance(tz, str) and tz in pytz.all_timezones_set else self.env.user.tz or 'Australia/Sydney'})
        self._new_member(room, self.env.user, 'admin')
        self._change(room)
        return {'id': room.id}

    def _op_admin_join(self, room_id):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(_('Ask an admin to add you.'))
        room = self._rows('room').search([('id', '=', int(room_id))], limit=1)
        if not room:
            raise AccessError(_('This room is unavailable.'))
        self._lock_room(room)
        if self.env.uid not in room.active_user_ids.ids:
            actor = self._new_member(room, self.env.user, 'admin')
            self._system(actor, _('%s joined as a Payobook administrator', actor.user_id.name), sys_kind='member')
        return {'id': room.id}

    def _op_room_save(self, room_id, name, tz, ai_on):
        actor = self._member(room_id, lock=True, admin=True)
        if tz not in pytz.all_timezones_set or not isinstance(ai_on, bool):
            raise UserError(_('Choose a time zone and an AI setting.'))
        room = actor.room_id
        changed_ai = room.ai_on != ai_on
        room.write({'name': self._text(name, 100), 'tz': tz, 'ai_on': ai_on})
        if changed_ai:
            body = (_('AI reading was switched on by %s', actor.user_id.name) if ai_on
                    else _('AI reading was switched off by %s', actor.user_id.name))
            self._system(actor, body, sys_kind='other')
        self._change(room)
        return self._ser_room(room)

    def _sample_room(self, room):
        return self._rows('message').search_count([('room_id','=',room.id),('kind','in',['text','voice'])],limit=5) < 5

    def _ser_room(self, room):
        return {'id': room.id, 'name': room.name, 'tz': room.tz, 'ai_on': room.ai_on, 'sample_room': self._sample_room(room)}

    def _ser_member(self, row):
        me = row.user_id.id == self.env.uid
        result = {'id': row.id, 'name': row.user_id.name, 'role': row.role,
                  'colour': row.colour_index, 'me': me, 'active': row.active,
                  'photo': bool(row.user_id.with_context(bin_size=True).image_128),
                  'pending_invite': bool(row.invite_sent_at and row.user_id.partner_id.signup_type == 'signup'
                                         and not row.user_id.login_date)}
        if me:
            result.update(quiet_start=row.quiet_start,quiet_end=row.quiet_end,alert_mode=row.alert_mode, alert_email=row.alert_email, voice_lang=row.voice_lang)
        if row.room_id.member_ids.filtered(lambda m: m.user_id.id == self.env.uid and m.role == 'admin'):
            phone = self._rows('push.device').search_count([('user_id','=',row.user_id.id)])
            result['channel'] = self._channel(row, phone)
        return result

    def _ser_message(self, row):
        quote = row.reply_to_id
        return {'id': row.id, 'author': row.author_id.id, 'kind': row.kind, 'body': row.body or '',
                'at': fields.Datetime.to_string(row.create_date), 'edited': bool(row.edited_at),
                'decision_id': row.decision_update_id.id, 'sys_kind':row.sys_kind,
                'removed': row.removed, 'off_record': row.off_record, 'client_uid': row.client_uid,
                'reply': {'id': quote.id, 'body': quote.body or '', 'removed': quote.removed} if quote else False,
                'files': [{'id': a.id, 'name': a.name, 'size': a.file_size, 'type': a.mimetype}
                          for a in row.attachment_ids]}

    def _op_messages(self, room_id, before_id=None, limit=PAGE_SIZE):
        member = self._member(room_id)
        domain = [('room_id', '=', member.room_id.id)]
        if before_id:
            domain.append(('id', '<', int(before_id)))
        rows = self._rows('message').search(domain, limit=max(1, min(int(limit), PAGE_SIZE)), order='id desc')
        return [self._ser_message(row) for row in rows]

    def _op_state(self, room_id):
        member = self._member(room_id)
        room = member.room_id
        last = self._rows('change').search([('room_id', '=', room.id)], order='id desc', limit=1)
        return {'room': self._ser_room(room), 'members': [self._ser_member(r) for r in room.member_ids],
                'me': self._ser_member(member), 'messages': self._op_messages(room.id),
                'last_seen': member.last_seen_message_id.id, 'cursor': last.id or 0}

    def _serialize(self, row):
        return getattr(self, '_ser_' + row._name.removeprefix('pb.huddle.'))(row)

    def _op_sync(self, room_id, cursor):
        member = self._member(room_id)
        domain = [('room_id', '=', member.room_id.id)]
        feed = self._rows('change')
        first = feed.search(domain, order='id', limit=1)
        rows = feed.search(domain + [('id', '>', int(cursor))], order='id')
        if cursor and first and int(cursor) < first.id:
            return {'reload': True}
        changed, gone = {}, {}
        latest = {(row.model, row.res_id): row for row in rows}
        for (model, rid), change in latest.items():
            record = self._rows(model).browse(rid).exists()
            if change.op == 'gone' or not record:
                gone.setdefault(model, []).append(rid)
            else:
                changed.setdefault(model, []).append(self._serialize(record))
        return {'sample_room': self._sample_room(member.room_id), 'cursor': rows[-1].id if rows else cursor, 'changed': changed, 'gone': gone, 'reload': False}

    def _op_seen(self, room_id, message_id=None, visible=True):
        actor = self._member(room_id)
        message = self._in_room('message', message_id, actor) if message_id else None
        now = fields.Datetime.now()
        # The client throttles presence separately from message delivery.
        self.env.cr.execute("""
            UPDATE pb_huddle_member
               SET last_seen_message_id = GREATEST(last_seen_message_id, %s),
                   last_seen_at = %s, present_until = %s
             WHERE id = %s AND active
         RETURNING last_seen_message_id
        """, [message.id if message else None, now, now + timedelta(seconds=45) if visible else None, actor.id])
        last_seen = self.env.cr.fetchone()
        if not last_seen:
            raise AccessError(_('Ask an admin to add you.'))
        actor.invalidate_recordset(['last_seen_message_id', 'last_seen_at', 'present_until', 'catch_up_since'])
        self._change(actor)
        return {'last_seen': last_seen[0] or False}

    def _op_prefs_save(self, room_id, alert_mode, voice_lang, alert_email=None):
        actor = self._member(room_id, lock=True)
        if alert_mode not in ('all', 'mine', 'none') or voice_lang not in ('en', 'spoken'):
            raise UserError(_('Choose one of the available options.'))
        if alert_email is not None and alert_email not in ('auto','always','never'):
            raise UserError(_('Choose an email option.'))
        actor.write({'alert_mode': alert_mode, 'voice_lang': voice_lang, 'alert_email': alert_email or actor.alert_email})
        self._change(actor)
        return self._ser_member(actor)

    def _op_member_invite(self, room_id, name, email):
        actor = self._member(room_id, lock=True, admin=True)
        email = email_normalize(email or '')
        if not email:
            raise UserError(_('Enter a valid email address.'))
        users = self.env['res.users'].sudo()
        existing = users.with_context(active_test=False).search([
            '|', ('login', '=ilike', email), ('email_normalized', '=', email),
        ], limit=1)
        if existing:
            if not existing.active:
                raise UserError(_('This login is inactive. Ask a Payobook administrator for help.'))
            return {'exists': True, 'name': existing.name, 'user_id': existing.id}
        company = actor.room_id.company_id
        user = users.with_context(no_reset_password=True, mail_create_nosubscribe=True).create({
            'name': self._text(name, 100), 'login': email, 'email': email, 'company_id': company.id,
            'company_ids': [Command.set(company.ids)],
            'group_ids': [Command.set([self.env.ref('base.group_portal').id,
                                       self.env.ref('pb_huddle.group_huddle_member').id])],
        })
        member = self._new_member(actor.room_id, user, inviter=actor)
        user.partner_id.signup_prepare()
        member.invite_sent_at = fields.Datetime.now()
        self._system(actor, _('%s invited %s', actor.user_id.name, user.name), sys_kind='member')
        return self._invite(actor, member, send=True)

    def _op_member_add(self, room_id, user_id, notify=False):
        actor = self._member(room_id, lock=True, admin=True)
        user = self.env['res.users'].sudo().search([('id', '=', int(user_id))], limit=1)
        if not user or user._is_public():
            raise UserError(_('Choose an active login.'))
        if user.id not in actor.room_id.active_user_ids.ids:
            member = self._new_member(actor.room_id, user)
            self._system(actor, _('%s joined', user.name), sys_kind='member')
            if notify is True:
                self._email_profile_invite(user, user.get_base_url().rstrip('/') + '/huddle?profile=1')
            return self._ser_member(member)
        return {'already': True}

    def _invite(self, actor, member, send=False):
        user = member.user_id
        # Never issue a credential for an existing account, including an invited
        # account after its initial registration has been completed.
        if (not member.active or not member.invite_sent_at or not user.share
                or user.partner_id.signup_type != 'signup' or user.login_date):
            raise UserError(_('This invitation is no longer pending.'))
        url = user.partner_id._get_signup_url_for_action(url='/huddle?profile=1')[user.partner_id.id]
        if send:
            self._email_profile_invite(user, url)
            member.invite_sent_at = fields.Datetime.now()
            self._change(member)
        return {'id': member.id, 'link': url}

    def _email_profile_invite(self, user, url):
        email = email_normalize(user.email or '') or email_normalize(user.login or '')
        if not email:
            raise UserError(_('This account needs an email address to receive an invitation.'))
        template = self.env.ref('pb_huddle.mail_invite').sudo()
        template.with_context(huddle_join_url=url, huddle_invite_email=email).send_mail(
            user.id, force_send=False, email_values={'headers': repr({'X-Payobook-Huddle-Invite': url})})

    def _op_invite_link(self, room_id, member_id, resend=False):
        actor = self._member(room_id, lock=True, admin=True)
        return self._invite(actor, self._in_room('member', member_id, actor), resend is True)

    def _protect_last(self, member):
        if member.role == 'admin' and not (member.room_id.member_ids - member).filtered(lambda m: m.active and m.role == 'admin'):
            raise UserError(_('Make someone else an admin first.'))

    def _remove_member(self, actor, member):
        if not member.active:
            return {'already': True}
        self._protect_last(member)
        self.env.cr.execute('UPDATE res_users SET write_date=NOW() WHERE id=%s', [member.user_id.id])
        self._rows('alert').search([('member_id','=',member.id),('state','=','queued')]).write({'state':'skipped'})
        self._rows('scheduled').search([('member_id','=',member.id)]).unlink()
        member.write({'active': False, 'present_until': False, 'starred':False})
        user = member.user_id
        if not self._rows('member').search_count([('user_id', '=', user.id)]):
            user.write({'group_ids': [Command.unlink(self.env.ref('pb_huddle.group_huddle_member').id)]})
        self._change(member, 'gone')
        self._system(actor, _('%s left the room', user.name), sys_kind='member')
        return {'removed': True}

    def _op_leave(self, room_id):
        actor = self._member(room_id, lock=True)
        return self._remove_member(actor, actor)

    def _op_member_remove(self, room_id, member_id):
        actor = self._member(room_id, lock=True, admin=True)
        return self._remove_member(actor, self._in_room('member', member_id, actor))

    def _op_member_role(self, room_id, member_id, role):
        actor = self._member(room_id, lock=True, admin=True)
        member = self._in_room('member', member_id, actor)
        if role not in ('member', 'admin') or not member.active:
            raise UserError(_('Choose an active member.'))
        if role != member.role:
            self._protect_last(member)
            member.role = role
            self._change(member)
            self._system(actor, _('%s changed the room role for %s', actor.user_id.name, member.user_id.name), sys_kind='member')
        return self._ser_member(member)

    def _post(self, actor, client_uid, body='', reply_to_id=None, off_record=False, attachment_ids=None, no_read=False, files_private=False, mentions=None, versions=None, **extra):
        try:
            client_uid = str(UUID(client_uid))
        except (ValueError, AttributeError, TypeError):
            raise UserError(_('Please send the message again.')) from None
        messages = self._rows('message')
        existing = messages.search([('room_id', '=', actor.room_id.id), ('author_id', '=', actor.id),
                                    ('client_uid', '=', client_uid)], limit=1)
        if existing:
            return existing
        files = attachment_ids or []
        if not isinstance(files, list) or len(files) > 20 or not all(type(i) is int for i in files):
            raise UserError(_('Choose the files again.'))
        if not isinstance(body, str) or len(body) > MAX_MESSAGE or not (body.strip() or files or extra.get('audio_attachment_id')):
            raise UserError(_('Write a message of up to %s characters, or choose a file.', MAX_MESSAGE))
        pending = self._rows('upload').search([('room_id', '=', actor.room_id.id), ('member_id', '=', actor.id),
                                               ('attachment_id', 'in', files)])
        if len(pending) != len(files):
            raise AccessError(_('Choose the files again.'))
        excluded = bool(off_record or no_read or not actor.room_id.ai_on)
        row = messages.create(dict(
            mentions=self._mention_targets(actor, body, mentions) if mentions is not None else False,
            room_id=actor.room_id.id, author_id=actor.id, client_uid=client_uid, body=body.strip(),
            off_record=bool(off_record), ai_excluded=excluded, ai_state='skip' if excluded or extra.get('kind') == 'voice' else 'waiting',
            reply_to_id=self._in_room('message', reply_to_id, actor).id if reply_to_id else False,
            attachment_ids=[Command.set(files)], **extra))
        pending.attachment_id.write({'res_model': row._name, 'res_id': row.id})
        pending.unlink()
        self._register_docs(row, files_private)
        if versions:
            if not isinstance(versions,dict) or not set(versions).issubset({str(i) for i in files}):
                raise UserError(_('Choose the files again.'))
            for doc in row.doc_ids:
                old_id=versions.get(str(doc.attachment_id.id))
                if old_id:
                    old=self._in_room('doc',old_id,actor)
                    if old.id>=doc.id or old.message_id.removed:
                        raise UserError(_('Choose an earlier file.'))
                    doc.write(dict(previous_id=old.id,goal_id=old.goal_id.id,collection=old.collection,pillar_key=old.pillar_key))
        self._message_alerts(row, explicit=mentions is not None)
        self._change(row)
        return row

    def _op_post(self, room_id, client_uid, body='', reply_to_id=None, off_record=False, attachment_ids=None, no_read=False, files_private=False, mentions=None, versions=None):
        actor = self._member(room_id, lock=True)
        return self._ser_message(self._post(actor, client_uid, body, reply_to_id, off_record, attachment_ids, no_read=no_read, files_private=files_private, mentions=mentions, versions=versions))

    def _own_message(self, actor, message_id):
        row = self._in_room('message', message_id, actor)
        if row.author_id != actor or row.kind not in ('text', 'voice') or row.removed:
            raise AccessError(_('Only the sender can change this message.'))
        return row

    def _op_edit(self, room_id, message_id, body):
        actor = self._member(room_id, lock=True)
        row = self._own_message(actor, message_id)
        now = fields.Datetime.now()
        if row.kind != 'text' or now - row.create_date > timedelta(minutes=EDIT_MINUTES):
            raise UserError(_('The time to edit this message has passed.'))
        if row.poll_options:
            raise UserError(_('Remove this poll and start a new one.'))
        excluded = row.ai_excluded or not actor.room_id.ai_on
        row.write({'mentions':[t for t in (row.mentions or []) if t['text'] in body], 'body': self._text(body, MAX_MESSAGE), 'edited_at': now, 'body_en': False, 'lang_code': False,
                   'ai_excluded': excluded, 'ai_state': 'skip' if excluded else 'waiting', 'ai_attempts': 0})
        for alert in self._rows('alert').search([('url','=',f'/huddle#{room_id}/message/{row.id}'),('state','=','queued')]):
            alert.body = row._alert_body(alert.kind == 'mention')[:140]
        self._change(row)
        return self._ser_message(row)

    def _op_remove(self, room_id, message_id):
        actor = self._member(room_id, lock=True)
        row = self._own_message(actor, message_id)
        (row.attachment_ids | row.audio_attachment_id).unlink()
        row.write({'poll_answers':False,'poll_options':False,'mentions':False,'pinned':False,'reactions':False,'removed': True, 'body': False, 'text_spoken': False, 'text_en': False,
                   'body_en': False, 'waveform': False, 'voice_empty_until': False, 'ai_excluded': True, 'ai_state': 'skip'})
        self._rows('alert').search([('url','=',f'/huddle#{room_id}/message/{row.id}')]).write({'hidden':True,'state':'skipped','mail_pending':False,'body':row._alert_body()[:140]})
        self._change(row)
        return self._ser_message(row)

    @api.model
    def _cron_sweep(self):
        pending = self._rows('upload').search([('create_date', '<', fields.Datetime.now()-timedelta(days=1))], limit=100)
        pending.attachment_id.unlink()
        pending.unlink()

    @api.model
    def _cron_hourly(self):
        self._rows('change').search([('at', '<', fields.Datetime.now()-timedelta(days=30))], limit=1000).unlink()
