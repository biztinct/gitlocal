# -*- coding: utf-8 -*-
"""CLEANWIN — the PayAI window opens clean, and nothing said before is lost.

"Clear chat" starts a new chat and puts the old one in its owner's Past chats.
Past chats hold answers about pay: nobody else lists, opens or deletes them.
"""
from odoo.exceptions import AccessError
from odoo.service.model import get_public_method
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .common import drop_staff_payai, payai_group_ids


@tagged('post_install', '-at_install', 'payaicalm', 'payai_pastchats')
class TestPastChats(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        staff = [cls.env.ref('base.group_user').id]

        def user(login, groups):
            return Users.create({'name': 'Past %s' % login, 'login': 'past.%s@test.invalid' % login,
                                 'group_ids': [(6, 0, staff + groups)]})
        cls.ann = user('ann', payai_group_ids(cls.env))
        cls.boss = user('boss', payai_group_ids(cls.env, manager=True))
        cls.plain = user('plain', [])

    def _conv(self, user=None):
        return self.env['payroll.ai.conversation'].with_user(user or self.ann)

    def _said(self, *lines, user=None, minutes=0):
        """A new chat with `lines` (person, answer, person…); `minutes` ago."""
        chat = self._conv(user).browse(self._conv(user).rpc_start_chat()['session_id'])
        for n, line in enumerate(lines):
            chat.add_message('assistant' if n % 2 else 'user', line)
        self.env.flush_all()
        self.env.cr.execute("UPDATE payroll_ai_message SET create_date = now() at time zone 'utc' "
                            "- %s * interval '1 minute' WHERE conversation_id = %s", (minutes, chat.id))
        self.env.invalidate_all()
        return chat

    def test_01_clean_start_keeps_the_old_chat(self):
        Conv = self._conv()
        first = Conv.rpc_start_chat()
        self.assertFalse(first['last'])
        # a second window never shares the first one's chat, even unused
        self.assertNotEqual(Conv.rpc_start_chat()['session_id'], first['session_id'])
        old = self._said('Show overtime by department', 'Operations 212 hours')
        new = Conv.rpc_start_chat()
        self.assertNotEqual(new['session_id'], old.id)
        self.assertEqual((new['last']['id'], new['last']['title']), (old.id, 'Show overtime by department'))
        self.assertEqual(len(old.message_ids), 2)
        self.assertFalse(Conv.browse(new['session_id']).message_ids)
        # the full page (no id) still finds the last thing said
        self.assertEqual(Conv.rpc_get_history()['session_id'], old.id)

    def test_01b_unused_chats_go_after_two_days(self):
        Conv = self._conv()
        unused, fresh = Conv.rpc_start_chat()['session_id'], Conv.rpc_start_chat()['session_id']
        used = self._said('Kept')
        theirs = self._conv(self.boss).rpc_start_chat()['session_id']
        self.env.cr.execute("UPDATE payroll_ai_conversation SET create_date = create_date - interval '3 days' "
                            "WHERE id IN %s", ((unused, used.id, theirs),))
        self.env.invalidate_all()
        Conv.rpc_start_chat()
        left = self.env['payroll.ai.conversation'].sudo().browse([unused, fresh, used.id, theirs]).exists()
        self.assertEqual(set(left.ids), {fresh, used.id, theirs})

    def test_01c_a_deleted_chat_never_spills_into_another(self):
        """Deleted in one window, still open in the other: the next question
        starts a clean chat, not the middle of a different one."""
        gone, other = self._said('One'), self._said('Two')
        gone_id = gone.id
        self._conv().rpc_delete_chat(gone_id)
        for stale in (gone_id, self._said('Theirs', user=self.boss).id):
            got = self._conv()._session_or_own(stale)
            self.assertNotIn(got.id, (stale, other.id))
            self.assertFalse(got.message_ids)
            self.assertEqual(got.user_id, self.ann)

    def test_02_open_go_on_and_put_away_again(self):
        old = self._said('One', 'Answer', minutes=60)
        newer = self._said('Two', minutes=5)
        Conv = self._conv()
        got = Conv.rpc_open_chat(old.id)
        self.assertEqual([m['content'] for m in got['messages']], ['One', 'Answer'])
        self.assertEqual([c['id'] for c in Conv.rpc_past_chats()['chats']], [newer.id, old.id])
        # a tab still on the old chat goes on in the old chat
        self.assertEqual(Conv._session_or_own(old.id), old)
        old.add_message('user', 'One more')
        self.assertEqual([c['id'] for c in Conv.rpc_past_chats()['chats']][0], old.id)
        self.assertEqual(Conv.rpc_past_chats()['chats'][0]['title'], 'One')
        # the full page follows: the last chat used, not the newest one made
        self.assertEqual(Conv.rpc_get_history()['session_id'], old.id)

    def test_03_search_reads_the_questions_as_typed(self):
        a = self._said('100% attendance', 'Nobody asked about overtime')
        b = self._said('Overtime\n  by   team')
        c = self._said('100 people')
        find = lambda text: [x['id'] for x in self._conv().rpc_past_chats(text)['chats']]  # noqa: E731
        self.assertEqual(find('100%'), [a.id])
        self.assertEqual(find('OVERTIME'), [b.id])
        self.assertEqual(find("x' OR 1=1 --"), [])
        self.assertEqual(set(find('')), {a.id, b.id, c.id})
        self.assertEqual(set(find(None)), {a.id, b.id, c.id})
        self.assertEqual(self._conv().rpc_past_chats('overtime')['chats'][0]['title'], 'Overtime by team')

    def test_04_titles_and_the_cap(self):
        chat = self._said()
        chat.add_message('assistant', 'From the guide: How do I start a pay run?')
        self._said('x' * 300)
        rows = self._conv().rpc_past_chats()['chats']
        self.assertIn('From the guide: How do I start a pay run?', [r['title'] for r in rows])
        self.assertEqual(max(len(r['title']) for r in rows), 90)
        self.assertTrue(rows[0]['at'].endswith('Z'))
        rows, more = self._conv()._past_chats(limit=1)
        self.assertEqual((len(rows), more), (1, True))

    def test_05_delete_is_for_good_and_only_that_chat(self):
        one, two = self._said('One'), self._said('Two')
        one.store_redaction_map({'[person-1]': 'Made Up'})
        messages = one.message_ids.ids
        self.assertTrue(self._conv().rpc_delete_chat(one.id))
        self.assertFalse(one.exists())
        self.assertFalse(self.env['payroll.ai.message'].sudo().browse(messages).exists())
        self.assertEqual([c['id'] for c in self._conv().rpc_past_chats()['chats']], [two.id])

    def test_06_nobody_elses_chat(self):
        mine = self._said('My pay question', 'An answer')
        Boss = self._conv(self.boss)
        self.assertEqual(Boss.rpc_past_chats(), {'chats': [], 'more': False})
        self.assertEqual(Boss.rpc_past_chats('pay')['chats'], [])
        self.assertFalse(Boss.rpc_start_chat()['last'])
        self.assertFalse(Boss.rpc_get_history()['messages'])
        for bad in (mine.id, str(mine.id), 0, -1, None, False, 'x', 10 ** 8):
            for call in (Boss.rpc_open_chat, Boss.rpc_delete_chat):
                with self.assertRaises(AccessError), self.env.cr.savepoint():
                    call(bad)
        self.assertEqual(len(mine.message_ids), 2)
        # a number that is not exactly a chat's number deletes nothing of one's own
        for bad in (True, mine.id + 0.5, str(mine.id), [mine.id]):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                self._conv().rpc_delete_chat(bad)
        self.assertTrue(mine.exists())
        # no PayAI role: refused before anything is read
        drop_staff_payai(self.env)
        for call in ('rpc_past_chats', 'rpc_start_chat'):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                getattr(self._conv(self.plain), call)()
        for name in ('_past_chats', '_start_chat'):
            with self.assertRaises(AccessError):
                get_public_method(self.env['payroll.ai.conversation'], name)
