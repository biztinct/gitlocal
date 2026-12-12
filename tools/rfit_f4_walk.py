# -*- coding: utf-8 -*-
"""RFIT F4 — the four-country walk on a THROW-AWAY copy of a client database.

Run it with `odoo-bin shell` on the copy, the script on stdin (RC24):

    (echo "F4_ONLY = 'VN'"; cat tools/rfit_f4_walk.py) | \
        sudo -u odoo /odoo/odoo-server/odoo-bin shell -c /etc/odoo-server.conf \
        -d rfitf4clone --no-http --logfile=/tmp/rfit_f4/shell.log

`F4_ONLY` (optional) limits the walk to one country code. The script is
idempotent: set-up is find-or-create, and a country whose DEMO role already
exists is reported as walked and not walked again (drop the copy and restore
it to walk afresh).

What it does (handover `docs/handovers/recruit/RFIT_F4_PROOF_PACK.md`, Part 1):
  0. Set-up as the client would: DEMO people, the Countries lines filled to
     "Ready", "Use the recommended set" on Who sees what.
  1-9. For IN, VN, ID and SG one hire end to end, every step as the person who
     would press it (`with_user`) through the facade verbs the screens call.
Every step prints ONE line:  `F4 <cc> <step> PASS|FAIL <what> [evidence ids]`.

SAFETY: refuses to run on any database whose name does not start with "rfit";
no email can leave (the mail queue's sender is replaced by a no-op and the
SMTP door raises); the AI service is a fake inside this script; nothing here
holds a password.
"""

import base64
import json
import re
import traceback
from datetime import timedelta
from unittest.mock import patch

from markupsafe import Markup
from werkzeug.datastructures import FileStorage, MultiDict
from io import BytesIO

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tools import html2plaintext

from odoo.addons.pb_hiring.models.interview_lock import lock_skipped  # noqa: F401

DBNAME = env.cr.dbname  # noqa: F821 — `env` is the shell's
if not DBNAME.startswith('rfit'):
    raise SystemExit('F4 walk refuses to run on %r: throw-away copies only.' % DBNAME)

try:
    F4_ONLY  # noqa: F821, B018
except NameError:
    F4_ONLY = None

env = env(context=dict(env.context, tz='UTC'))  # noqa: F821
SU = env
CO = env['res.company'].browse(1)
TODAY = fields.Date.today()
NOW = fields.Datetime.now()
RESULTS = []          # (cc, step, ok, words, evidence)
PROMPTS = {}

# ---------------------------------------------------------------- the guards
MailMail = type(env['mail.mail'])
MailServer = type(env['ir.mail_server'])
Hiring = type(env['pb.hiring'])


def _no_send(self, *a, **k):
    return True                      # mails stay in the queue as evidence


def _no_smtp(self, *a, **k):
    raise RuntimeError('F4 walk: nothing leaves this copy')


AI_ANSWER = json.dumps({
    "saw": [{"heading": "Running a field team", "points": [
        {"text": "Interviewer A heard a clear plan for the first month on the farms.",
         "from": ["Interviewer A"], "round": "Round 1"}]}],
    "differ": [{"text": "Interviewer A found the planting numbers convincing; Interviewer B wanted more detail.",
                "from": ["Interviewer A", "Interviewer B"]}],
    "open": [{"text": "How the candidate would split time between two districts."}],
})


def _fake_ai(model, config, messages):
    PROMPTS.setdefault('last', []).append(messages)
    return AI_ANSWER


patches = [patch.object(MailMail, 'send', _no_send),
           patch.object(MailServer, 'send_email', _no_smtp),
           patch.object(Hiring, '_ai_send', _fake_ai)]
for p in patches:
    p.start()


# ---------------------------------------------------------------- printing
def say(cc, step, ok, words, evidence=''):
    RESULTS.append((cc, step, ok, words, evidence))
    print('F4 %-3s %-4s %s %s%s' % (cc, step, 'PASS' if ok else 'FAIL', words,
                                    (' [%s]' % evidence) if evidence else ''), flush=True)


def check(cc, step, cond, words, evidence=''):
    say(cc, step, bool(cond), words, evidence)
    return bool(cond)


# ---------------------------------------------------------------- set-up
COUNTRIES = {
    'IN': {'name': 'India', 'lang': 'en_US', 'city': 'Pune', 'cur': 'INR', 'budget': 1800000.0},
    'VN': {'name': 'Vietnam', 'lang': 'vi_VN', 'city': 'Can Tho', 'cur': 'VND', 'budget': 600000000.0},
    'ID': {'name': 'Indonesia', 'lang': 'id_ID', 'city': 'Makassar', 'cur': 'IDR', 'budget': 420000000.0},
    'SG': {'name': 'Singapore', 'lang': 'en_US', 'city': 'Singapore', 'cur': 'SGD', 'budget': 90000.0},
}
OVER_BUDGET = 'VN'          # the one country whose request goes over budget
NO_EMAIL_PANEL = 'SG'       # the country with a panellist who has no email (C5)

Users = SU['res.users'].sudo().with_context(no_reset_password=True, active_test=False)
Emp = SU['hr.employee'].sudo()
G = {k: SU.ref(x) for k, x in (('base', 'base.group_user'),
                                ('rec', 'pb_hiring.group_hiring_user'),
                                ('lead', 'pb_hiring.group_hiring_manager'),
                                ('head', 'pb_hiring.group_hiring_admin'))}


def mk_user(key, name, groups, lang='en_US'):
    login = 'demo.f4.%s@example.invalid' % key
    user = Users.search([('login', '=', login)], limit=1)
    vals = {'name': name, 'login': login, 'email': login, 'lang': lang,
            'company_id': CO.id, 'company_ids': [(6, 0, [CO.id])],
            'group_ids': [(6, 0, [G[g].id for g in groups])]}
    if not user:
        user = Users.create(vals)
    else:
        user.write({'lang': lang, 'active': True})
    return user


def mk_emp(name, user=None, parent=None, dept=None, email=True):
    emp = Emp.with_context(active_test=False).search([('name', '=', name), ('company_id', '=', CO.id)],
                                                     limit=1)
    vals = {'name': name, 'company_id': CO.id,
            'work_email': (user.email if user else
                           ('%s@example.invalid' % name.lower().replace(' ', '.'))) if email else False,
            'user_id': user.id if user else False,
            'parent_id': parent.id if parent else False}
    if dept:
        vals['department_id'] = dept.id
    if not emp:
        emp = Emp.create(vals)
    else:
        emp.write(vals)
    return emp


def setup():
    """The people Rize would name, and the two set-up presses."""
    lead = mk_user('talentlead', 'DEMO Talent Lead', ['base', 'lead'])
    head = mk_user('headhiring', 'DEMO Head of Hiring', ['base', 'head'])
    mk_emp('DEMO Talent Lead', lead)
    mk_emp('DEMO Head of Hiring', head)
    P = {'lead': lead, 'head': head}
    for cc, c in COUNTRIES.items():
        lang = c['lang']
        n = c['name']
        p = {}
        p['rec'] = mk_user('rec.%s' % cc.lower(), 'DEMO Recruiter %s' % n, ['base', 'rec'], lang)
        p['standin'] = mk_user('standin.%s' % cc.lower(), 'DEMO Stand-in %s' % n, ['base'], lang)
        p['budget'] = mk_user('budget.%s' % cc.lower(), 'DEMO Budget %s' % n, ['base'], lang)
        p['signer'] = mk_user('signer.%s' % cc.lower(), 'DEMO Signer %s' % n, ['base'], lang)
        p['hm'] = mk_user('hm.%s' % cc.lower(), 'DEMO Hiring Manager %s' % n, ['base'], lang)
        p['boss'] = mk_user('boss.%s' % cc.lower(), 'DEMO Country Head %s' % n, ['base'], lang)
        p['rec_emp'] = mk_emp('DEMO Recruiter %s' % n, p['rec'])
        p['standin_emp'] = mk_emp('DEMO Stand-in %s' % n, p['standin'])
        p['boss_emp'] = mk_emp('DEMO Country Head %s' % n, p['boss'])
        dept = SU['hr.department'].sudo().search([('name', '=', 'DEMO Field Team %s' % n),
                                                   ('company_id', '=', CO.id)], limit=1)
        if not dept:
            dept = SU['hr.department'].sudo().create({'name': 'DEMO Field Team %s' % n,
                                                      'company_id': CO.id})
        p['hm_emp'] = mk_emp('DEMO Hiring Manager %s' % n, p['hm'], parent=p['boss_emp'], dept=dept)
        dept.write({'manager_id': p['hm_emp'].id})
        p['dept'] = dept
        if cc == NO_EMAIL_PANEL:
            p['panel_emp'] = mk_emp('DEMO Agronomist %s' % n, None, email=False)
            p['panel'] = SU['res.users']
        else:
            p['panel'] = mk_user('panel.%s' % cc.lower(), 'DEMO Agronomist %s' % n, ['base'], lang)
            p['panel_emp'] = mk_emp('DEMO Agronomist %s' % n, p['panel'], dept=dept)
        p['country'] = SU['res.country'].search([('code', '=', cc)], limit=1)
        cur = SU['res.currency'].with_context(active_test=False).search([('name', '=', c['cur'])], limit=1)
        if cur and not cur.active:
            cur.write({'active': True})
        p['currency'] = cur or CO.currency_id
        P[cc] = p
    # the one over-budget department has a budget for this year, smaller than the ask
    vn = P[OVER_BUDGET]
    Line = SU['pb.budget.line'].sudo()
    if not Line.search_count([('department_id', '=', vn['dept'].id)]):
        Line.create({'company_id': CO.id, 'department_id': vn['dept'].id,
                     'period_month': TODAY.replace(day=1), 'currency_id': vn['currency'].id,
                     'forecast_cost': 250000000.0, 'actual_cost': 0.0,
                     'pb_note': 'DEMO F4 budget'})
    SU.cr.commit()

    # --- the Countries card, as the talent lead (facade verbs) -------------
    f = SU['pb.hiring'].with_user(lead).with_company(CO)
    Rule = SU['pb.hiring.country.rule'].sudo()
    for cc in COUNTRIES:
        p = P[cc]
        rule = Rule.search([('company_id', '=', CO.id), ('country_id', '=', p['country'].id)], limit=1)
        if not rule:
            res = f.act('country_add', {'country_id': p['country'].id, 'recruiter_id': p['rec'].id})
            rule = Rule.browse(res['id'])
        for field, value in (('recruiter', p['rec'].id), ('lead', lead.id),
                             ('standin', p['standin'].id), ('budget', [p['budget'].id]),
                             ('signer', p['signer'].id)):
            f.act('country_save', {'id': rule.id, 'field': field, 'value': value})
        p['rule'] = rule
        status = rule._pb_status()
        check('SET', cc, status[0] == 'ready', 'Countries line %s reads "Ready"' % cc,
              'line %s%s' % (rule.id, '' if status[0] == 'ready' else ', %s to fill' % status[1]))
    countries = f.get_countries()
    check('SET', 'card', countries.get('chip') == '%s of %s ready' % (len(countries['rows']), len(countries['rows'])),
          'Countries card chip: %s' % countries.get('chip'))
    # REC-005: the talent lead saves the company story (the brand form's own write)
    try:
        with SU.cr.savepoint():
            SU['res.company'].with_user(lead).browse(CO.id).write(
                {'pb_hiring_why': 'DEMO F4: why join us (rolled back).'})
            raise RuntimeError('roll back')
    except RuntimeError:
        brand_ok, why = True, ''
    except Exception as exc:            # noqa: BLE001
        brand_ok, why = False, str(exc).splitlines()[0][:160]
    check('SET', 'brand', brand_ok, 'the talent lead can save the company story (Recruitment identity)', why)
    res = f.act('visibility_recommended', {})
    grid = f.get_setup().get('visibility') or {}
    check('SET', 'vis', not grid.get('empty'),
          '"Use the recommended set" pressed: %s new rules, grid filled' % len(res.get('ids') or []))
    SU.cr.commit()
    return P


# ---------------------------------------------------------------- helpers
def facade(user):
    return SU['pb.hiring'].with_user(user).with_company(CO)


def todos(model, res_id, user, words):
    return SU['mail.activity'].sudo().search([('res_model', '=', model), ('res_id', '=', res_id),
                                              ('user_id', '=', user.id), ('summary', 'ilike', words)])


def tiny_pdf(text):
    return ('%%PDF-1.4\n%% %s\n1 0 obj<<>>endobj\ntrailer<<>>\n%%%%EOF\n' % text).encode()


def apply_through_form(req, name, email, phone, lang, cc):
    """The careers page's own two steps (`_pb_check`, `_pb_make_applicant`)."""
    form = req.sudo().pb_form_id or req.sudo()._pb_ensure_form()
    page = form.with_context(lang=lang)
    data = MultiDict()
    files = MultiDict()
    for fld in form.field_ids.sorted('sequence'):
        w = fld.widget
        if w == 'country':
            data['country'] = str(req.country_id.id)
        elif fld.kind == 'name':
            data[fld.key] = name
        elif w == 'email':
            data[fld.key] = email
        elif w == 'tel':
            data[fld.key] = phone
        elif w == 'money':
            data[fld.key] = '1000'
        elif w in ('text', 'textarea'):
            data[fld.key] = COUNTRIES[cc]['city'] if fld.kind == 'city' else 'DEMO answer'
        elif w == 'url':
            data[fld.key] = 'https://example.invalid/in/demo'
        elif w in ('choice',):
            data[fld.key] = '0'
        elif w == 'yes_no':
            data[fld.key] = 'yes'
        elif w == 'consent':
            data[fld.key] = '1'
        elif w == 'file':
            files.add(fld.key, FileStorage(stream=BytesIO(tiny_pdf(name)), filename='cv.pdf',
                                           content_type='application/pdf'))
    currency = (req.country_id.currency_id or req.company_id.currency_id).name or ''
    clean, answers, uploads, errors = page._pb_check(data, files, {'currency': currency})
    if errors:
        raise UserError('the form refused: %s' % errors)
    job = req.sudo().job_id
    return form._pb_make_applicant(job, req.sudo(), clean, answers, uploads, lang,
                                   {'source_id': SU['utm.source'].sudo().search(
                                       [('name', '=', 'Careers page')], limit=1).id or False})


def answer_scorecard(row, decision, note):
    answers = {}
    for part in row.parts_for_page():
        kind = part.get('kind')
        if kind in ('rating', 'line'):
            answers[part['id']] = 4
        elif kind == 'yes_no':
            answers[part['id']] = 'yes'
        else:
            answers[part['id']] = 'Clear plan for the first month in the field.'
    return answers


def mails_since(start_id, **dom):
    domain = [('id', '>', start_id)] + [(k, '=', v) for k, v in dom.items()]
    return SU['mail.mail'].sudo().search(domain, order='id')


def first_line(mail):
    text = html2plaintext(mail.body_html or '').strip()
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith('['):
            return line[:110]
    return ''


# Words that only appear in the Vietnamese / Bahasa catalogues.
VI_RE = re.compile(r'[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]', re.I)
ID_WORDS = ('sudah', 'untuk', 'permintaan', 'dengan', 'kandidat', 'Halo', 'telah', 'belum',
            'anggaran', 'wawancara', 'tidak', 'Tentang')


def lang_of(text):
    if VI_RE.search(text or ''):
        return 'vi_VN'
    low = (text or '')
    if any(w.lower() in low.lower().split() or (' %s ' % w.lower()) in (' %s ' % low.lower())
           for w in ID_WORDS):
        return 'id_ID'
    return 'en_US'


# ---------------------------------------------------------------- the walk
def walk(cc, P, start_mail):
    c = COUNTRIES[cc]
    p = P[cc]
    lead, head = P['lead'], P['head']
    rec, hm, boss = p['rec'], p['hm'], p['boss']
    title = 'DEMO F4 Field Lead %s' % c['name']
    Req = SU['pb.hiring.requisition'].sudo()
    existing = Req.with_context(active_test=False).search([('title', '=', title)], limit=1)
    if existing:
        say(cc, 'all', True, 'already walked on this copy (role %s); not walked twice' % existing.id)
        return
    ev = {}

    # ---- 1. the hiring manager raises the request and sends it in --------
    over = cc == OVER_BUDGET
    f_hm = facade(hm)
    res = f_hm.act('create', {
        'title': title, 'role_type': 'new_role', 'department_id': p['dept'].id, 'headcount': 1,
        'budget_cost': c['budget'], 'location': c['city'],
        'requirements': 'Leads a team of field officers; plans planting with farmers.',
        'country_id': p['country'].id, 'currency_id': p['currency'].id,
        'target_close_date': str(TODAY + timedelta(days=45)), 'role_level': 'Senior',
        'reporting_manager_id': p['hm_emp'].id,
        'interviews': [{'owner_id': hm.id, 'focus': 'Can they run a field team across two districts?'}]})
    req = Req.browse(res['id'])
    ev['request'] = req.id
    missing = req._missing_for_send_in()
    check(cc, '1a', not missing and req.step_ids and req.location,
          'hiring manager raised the request (location, reason, interview step, budget %s %s)'
          % (c['budget'], p['currency'].name), 'request %s, steps %s' % (req.id, req.step_ids.ids))
    f_hm.act('submit', {'id': req.id})
    req.invalidate_recordset()
    check(cc, '1b', req.request_state in ('sent_in', 'agreed', 'hr_ok'),
          'hiring manager sent it in: request is "%s"' % req.request_state,
          'sent in by %s' % req.sent_in_by_id.name)

    # ---- 2. the country hand-off notices, once; over budget names figures ---
    n_rec = len(todos('pb.hiring.requisition', req.id, rec, 'New hiring request'))
    n_lead = len(todos('pb.hiring.requisition', req.id, lead, 'New hiring request'))
    again = req._hand_to_country_team()
    check(cc, '2a', n_rec == 1 and n_lead == 1 and not again and req.recruiter_id == rec,
          'country hand-off: recruiter %s and talent lead told once each (a repeat tells nobody)'
          % rec.name, 'to-dos recruiter %s, lead %s' % (n_rec, n_lead))
    if over:
        req.invalidate_recordset()
        t_budget = todos('pb.hiring.requisition', req.id, p['budget'], 'Over budget')
        t_boss = todos('pb.hiring.requisition', req.id, boss, 'Over budget')
        mail = mails_since(start_mail, model='pb.hiring.requisition', res_id=req.id,
                           email_to=p['budget'].email)
        body = html2plaintext(mail[:1].body_html or '') if mail else ''
        check(cc, '2b', req.budget_status == 'over' and len(t_budget) == 1 and len(t_boss) == 1
              and 'over by' in (t_boss.note or '') and mail,
              'over budget: the budget contact AND the manager\'s manager (%s) told once, with the figures'
              % boss.name,
              'status %s; to-do: %s; email to %s: %s' % (
                  req.budget_status, html2plaintext(t_boss.note or '')[:120], p['budget'].email,
                  ' / '.join(l for l in body.splitlines() if l.strip())[:220]))
        ev['budget_mail'] = mail[:1].id
    else:
        check(cc, '2b', req.budget_status != 'over' and not todos(
            'pb.hiring.requisition', req.id, boss, 'Over budget'),
            'within budget or no budget to compare: nobody told about money (%s)' % req.budget_status)

    # ---- 3. agreed → final job description → referrals; competing referrals -
    if req.request_state != 'agreed':
        facade(lead).act('request_agree', {'id': req.id})
        req.invalidate_recordset()
    f_rec = facade(rec)
    f_rec.act('open_role', {'id': req.id})
    jd = f_rec.act('new_jd', {'id': req.id, 'title': title,
                              'body': '<p>DEMO: lead our field officers in %s.</p>' % c['city']})
    f_rec.act('make_final', {'jd_id': jd['id']})
    req.invalidate_recordset()
    check(cc, '3a', req.request_state == 'agreed' and req.state == 'open' and req.referral_open,
          'request agreed, job description final, role open, referrals opened by themselves',
          'jd %s' % jd['id'])
    Ref = SU['pb.hiring.referral']
    vals = {'name': 'DEMO Referred %s' % c['name'], 'email': 'demo.referred.%s@example.invalid' % cc.lower(),
            'phone': '+6281200000%s' % {'IN': '11', 'VN': '22', 'ID': '33', 'SG': '44'}[cc],
            'note': 'Worked with them on a rice project.', 'consent': True, 'declaration': True,
            'nationality': c['name'], 'location': c['city'], 'relationship': 'Former colleague',
            'linkedin': 'https://example.invalid/in/demo',
            'attachment': {'name': 'cv.pdf', 'datas': base64.b64encode(tiny_pdf('ref')).decode(),
                           'mimetype': 'application/pdf'}}
    first = Ref.with_user(boss).refer(req.id, p['boss_emp'].id, dict(vals))
    second = Ref.with_user(p['standin']).refer(req.id, p['standin_emp'].id,
                                              dict(vals, phone=vals['phone'][:-1] + '9'))
    a_app = first.applicant_id
    people = SU['hr.applicant'].sudo().with_context(active_test=False).search_count(
        [('email_normalized', '=', vals['email'])])
    check(cc, '3b', second.applicant_id == a_app and people == 1 and first.credit
          and second.is_later_claim and not second.credit,
          'two colleagues referred the same person: one candidate, %s (first in) keeps the credit'
          % boss.name, 'candidate %s, referrals %s/%s' % (a_app.id, first.id, second.id))
    f_lead = facade(lead)
    try:
        f_rec.act('referral_credit', {'referral_id': second.id, 'reason': 'x'})
        rec_refused = False
    except AccessError:
        rec_refused = True
    f_lead.act('referral_credit', {'referral_id': second.id, 'reason': 'Introduced them a month earlier'})
    moved = second.credit and not first.credit
    f_lead.act('referral_credit', {'referral_id': first.id, 'reason': 'Put back for the demo'})
    line = f_lead.get_candidate(a_app.id).get('referral_line', '')
    check(cc, '3c', rec_refused and moved and first.credit,
          '"Change who gets the credit": the talent lead moved it with a reason and back; '
          'a recruiter cannot', 'line: %s' % line)

    # ---- 4. candidates apply; a private recruiter note --------------------
    b_app = apply_through_form(req, 'DEMO Chosen %s' % c['name'], 'demo.chosen.%s@example.invalid' % cc.lower(),
                               {'IN': '+91 98200 00011', 'VN': '+84 912 000 022',
                                'ID': '+62 812 0000 0033', 'SG': '+65 8100 0044'}[cc], c['lang'], cc)
    c_app = apply_through_form(req, 'DEMO Not Chosen %s' % c['name'],
                               'demo.notchosen.%s@example.invalid' % cc.lower(),
                               {'IN': '+91 98200 00012', 'VN': '+84 912 000 023',
                                'ID': '+62 812 0000 0034', 'SG': '+65 8100 0045'}[cc], c['lang'], cc)
    check(cc, '4a', b_app.pb_lang == c['lang'] and c_app.pb_lang == c['lang'] and b_app.job_id == req.job_id,
          'two candidates applied through the application form, in %s' % c['lang'],
          'candidates %s, %s' % (b_app.id, c_app.id))
    note = f_rec.act('note_add', {'applicant_id': b_app.id,
                                  'body': 'Would move to %s for the right package.' % c['city'],
                                  'share_user_ids': [hm.id]})
    seen_by = {}
    for who, u in (('writer', rec), ('talent lead', lead), ('hiring manager', hm),
                   ('another recruiter', P['VN' if cc != 'VN' else 'IN']['rec'])):
        try:
            rows = facade(u).get_notes(b_app.id).get('rows') or []
        except AccessError:
            rows = []
        seen_by[who] = note['id'] in [r['id'] for r in rows]
    check(cc, '4b', seen_by['writer'] and seen_by['talent lead'] and not seen_by['hiring manager']
          and not seen_by['another recruiter'],
          'private note: the writer and the talent lead read it; the hiring manager and another recruiter do not '
          '(asked to share with the manager: ignored, sharing is off)', 'note %s %s' % (note['id'], seen_by))

    # ---- 5. interview, the lock, the result, blind scorecards --------------
    step = req.step_ids.sorted('sequence')[:1]
    start = (fields.Datetime.now() + timedelta(days=1)).replace(hour=3, minute=0, second=0, microsecond=0)
    out = f_rec.act('schedule', {'requisition_id': req.id, 'applicant_id': b_app.id,
                                 'step_id': step.id, 'start': start, 'duration_minutes': 45,
                                 'mode': 'in_person', 'location': 'DEMO office, %s' % c['city'],
                                 'panel_employee_ids': [p['hm_emp'].id, p['panel_emp'].id]})
    iv = SU['pb.hiring.interview'].sudo().browse(out['id'])
    ev['interview'] = iv.id
    # the clock moves on: the interview's hour is now behind us
    iv.write({'start': fields.Datetime.now() - timedelta(hours=3)})
    b_app.invalidate_recordset()
    locked = f_rec.act('journey_stage', {'applicant_ids': [b_app.id], 'key': 'discussion_2'})
    check(cc, '5a', locked.get('locked') and not locked.get('moved') and b_app.stage_id.pb_key == 'discussion_1',
          'moving %s forward before the result is locked (the screen asks "How did the interview go?")'
          % b_app.partner_name, 'interview %s; "%s"' % (iv.id, (locked.get('message') or '')[:120]))
    f_rec.act('mark_done', {'interview_id': iv.id})
    iv.invalidate_recordset()
    check(cc, '5b', iv.state == 'done', 'recorded "Attended": the interview is done', 'interview %s' % iv.id)
    rows = iv.feedback_ids.sorted('id')
    hm_row = rows.filtered(lambda r: r.panel_employee_id == p['hm_emp'])
    p2_row = rows.filtered(lambda r: r.panel_employee_id == p['panel_emp'])
    if cc == NO_EMAIL_PANEL:
        # C5: nobody can remind a panellist with no email -> the talent lead is told
        p2_row.write({'due_at': fields.Datetime.now() - timedelta(hours=2)})
        before = SU['mail.mail'].sudo().search([], order='id desc', limit=1).id or 0
        try:
            facade(rec).act('run_reminders', {})
        except Exception:               # noqa: BLE001
            pass
        if not iv.pb_noemail_told_at:
            p2_row._chase()             # what the night's job does, on its own
        iv.invalidate_recordset()
        t = SU['mail.activity'].sudo().search([('res_model', '=', 'pb.hiring.interview'),
                                               ('res_id', '=', iv.id), ('user_id', '=', lead.id),
                                               ('summary', 'ilike', 'Nobody can remind')])
        m = mails_since(before, model='pb.hiring.feedback', res_id=p2_row.id, email_to=lead.email)
        check(cc, '5c', iv.pb_noemail_told_at and len(t) == 1 and m,
              'panellist %s has no email: the talent lead got one to-do and one email' % p['panel_emp'].name,
              'to-do "%s"; email "%s"' % (t[:1].summary, m[:1].subject))
        f_rec.act('feedback_proxy', {'feedback_id': p2_row.id,
                                     'answers': answer_scorecard(p2_row, 'yes', ''),
                                     'decision': 'yes', 'notes': 'Solid on the farm plan.',
                                     'source': 'Phone call'})
        hm_row.with_user(hm).sudo().submit_answers(answer_scorecard(hm_row, 'yes', ''), 'yes',
                                                    notes='Ready to lead the team.')
        rows.invalidate_recordset()
        check(cc, '5d', set(rows.mapped('state')) == {'submitted'},
              'both scorecards in (the recruiter typed in the phoned answer for the panellist)')
    else:
        # the panellist answers first, from their own link
        p2_row.sudo().submit_answers(answer_scorecard(p2_row, 'yes', ''), 'yes',
                                     notes='Knows the crops; good with farmers.')
        cand = facade(hm).get_candidate(b_app.id)
        block = [b for b in cand.get('scorecards') or [] if b.get('interview_id') == iv.id]
        hidden = bool(block) and any(r.get('hidden') for r in block[0]['rows'])
        hm_row.sudo().submit_answers(answer_scorecard(hm_row, 'yes', ''), 'yes',
                                     notes='Ready to lead the team.')
        cand2 = facade(hm).get_candidate(b_app.id)
        block2 = [b for b in cand2.get('scorecards') or [] if b.get('interview_id') == iv.id]
        shown = bool(block2) and not any(r.get('hidden') for r in block2[0]['rows'])
        check(cc, '5c', hidden and shown,
              'scorecards blind: the hiring manager could not see the other answer until both were in',
              'interview %s; note "%s"' % (iv.id, (block[0].get('hidden_note') if block else '')))
        check(cc, '5d', set(iv.feedback_ids.mapped('state')) == {'submitted'}, 'both scorecards in')
    moved = f_rec.act('journey_stage', {'applicant_ids': [b_app.id], 'key': 'discussion_2'})
    check(cc, '5e', not moved.get('locked') and b_app.stage_id.pb_key == 'discussion_2',
          'with the result recorded, %s moves forward' % b_app.partner_name)

    # ---- 6. finalists: choose one, the others show "Decide"; not this time --
    for app in (a_app, c_app):
        f_rec.act('journey_stage', {'applicant_ids': [app.id], 'key': 'discussion_2'})
    chose = f_rec.act('finalist_decide', {'applicant_id': b_app.id, 'decision': 'choose'})
    fin = {x['id']: x for x in f_rec.get_finalists(req.id)['candidates']}
    check(cc, '6a', chose.get('flagged') == 2 and fin.get(a_app.id, {}).get('decide')
          and fin.get(c_app.id, {}).get('decide') and req.selected_applicant_id == b_app,
          'chose %s; the other two finalists show "Decide"' % b_app.partner_name,
          'note "%s"' % chose.get('note'))
    before = SU['mail.mail'].sudo().search([], order='id desc', limit=1).id or 0
    f_rec.act('finalist_decide', {'applicant_id': c_app.id, 'decision': 'no', 'send_email': True})
    m = mails_since(before, email_to=c_app.email_from)
    words = (m[:1].subject or '') + ' ' + first_line(m[:1]) if m else ''
    got = lang_of(words)
    check(cc, '6b', m and got == c['lang'] and c_app.stage_id.pb_key in ('interview_reject',)
          and not c_app.pb_decide_flag,
          '"Not this time" to %s, in the candidate\'s language (%s)' % (c_app.partner_name, got),
          'email %s: "%s"' % (m[:1].id, words[:140]))
    ev['reject_mail'] = m[:1].id

    # ---- 7. the offer, the signer, advisory sign-off, accept, sign, join ----
    d = f_rec.act('draft_offer', {'id': req.id})
    offer = SU['pb.hiring.offer'].sudo().browse(d['id'])
    signer_row = d['offer'].get('signer') or {}
    check(cc, '7a', offer.pb_company_signer_id == p['signer'] and signer_row.get('name') == p['signer'].name,
          'offer drafted; "Signs for the company: %s" shows' % signer_row.get('name'),
          'offer %s' % offer.id)
    amount = {'IN': 95000.0, 'VN': 32000000.0, 'ID': 18000000.0, 'SG': 6500.0}[cc]
    f_rec.act('offer_line', {'offer_id': offer.id, 'name': 'Basic pay', 'kind': 'earning',
                             'amount': amount, 'period': 'monthly'})
    f_rec.act('send_offer', {'offer_id': offer.id, 'force': True})
    offer.invalidate_recordset()
    chip = offer._pb_signoff_chip()
    check(cc, '7b', offer.state == 'sent' and offer.signoff_state == 'waiting',
          'offer sent to the candidate while its sign-off is still open (sign-offs never hold an offer)',
          'chip "%s"' % chip.get('label'))
    Engine = SU['biz.approval.engine']
    action = 'reject' if cc == 'SG' else 'approve'
    for _turn in range(6):
        request = offer.sudo().approval_request_id
        if not request or request.state not in ('pending', 'blocked'):
            break
        st = request.step_ids.filtered(lambda s: s.status == 'active').sorted('sequence')[:1]
        seat = st.seat_ids.filtered(lambda s: s.status == 'open')[:1]
        if not seat:
            break
        Engine.with_user(seat.acting_user_id).with_company(CO).decide(
            request.id, st.key, action,
            'The package is above the band for this grade.' if action == 'reject' else 'Fine.')
        offer.invalidate_recordset()
        if action == 'reject':
            break
    chip = offer._pb_signoff_chip()
    want = 'objected' if cc == 'SG' else 'agreed'
    check(cc, '7c', offer.signoff_state == want and offer.state == 'sent',
          'sign-off %s after sending; the offer stays with the candidate' % want,
          'chip "%s"' % chip.get('label'))
    offer.sudo().record_decision('accepted', 'Happy to join.')   # the candidate's page
    offer.invalidate_recordset()
    check(cc, '7d', offer.state == 'accepted', 'the candidate accepted on their offer page')
    f_rec.act('record_signed', {'offer_id': offer.id, 'filename': 'signed-offer.pdf',
                                'data': base64.b64encode(tiny_pdf('signed')).decode(),
                                'mimetype': 'application/pdf'})
    offer.invalidate_recordset()
    b_app.invalidate_recordset()
    check(cc, '7e', offer.state == 'signed' and offer.signed_attachment_id
          and b_app.stage_id.pb_key == 'post_offer',
          'signed copy uploaded (no e-signature service); candidate in Post-offer',
          'file %s' % offer.signed_attachment_id.id)
    items = offer.prejoin_ids
    if items:
        facade(rec).act('prejoin_done', {'item_id': items.sorted('sequence')[0].id})
    check(cc, '7f', items, 'Before they join list made (%s things); the first ticked off' % len(items))
    j = f_rec.act('confirm_joined', {'offer_id': offer.id})
    offer.invalidate_recordset()
    b_app.invalidate_recordset()
    req.invalidate_recordset()
    check(cc, '7g', offer.state == 'joined' and offer.employee_id and b_app.stage_id.pb_key == 'joined',
          'joined: employee record handed over (%s)' % (j.get('note') or ''),
          'employee %s, role %s' % (offer.employee_id.id, req.state))
    a_app.invalidate_recordset()
    check(cc, '7h', a_app.stage_id.pb_key in ('on_hold', 'interview_reject', 'drop_out')
          and not a_app.pb_decide_flag,
          'the last seat signed: the other finalist moved on by itself (%s)' % a_app.stage_id.name)
    role_mails = mails_since(start_mail, model='pb.hiring.requisition', res_id=req.id)
    to_lead = role_mails.filtered(lambda m: m.email_to == lead.email
                                  and not (m.subject or '').endswith(('is filled', 'đã tuyển đủ',
                                                                      'sudah terisi')))
    to_rec_yours = role_mails.filtered(lambda m: m.email_to == rec.email and any(
        w in (m.subject or '') for w in ('is yours to recruit', 'được giao cho bạn', 'tugas rekrutmen')))
    check(cc, '2c', len(to_lead) == 1 and len(to_rec_yours) == 1,
          'created, sent in and opened: the talent lead had "a new role" once and the recruiter '
          '"yours to recruit" once', 'lead %s, recruiter %s' % (len(to_lead), len(to_rec_yours)))
    ev.update({'offer': offer.id, 'employee': offer.employee_id.id, 'hire': b_app.id,
               'referred': a_app.id, 'rejected': c_app.id})

    # ---- 9. the AI debrief (mocked), as the Head of hiring switches it on ----
    Cfg = SU['payroll.ai.config'].sudo()
    demo_cfg = Cfg.search([('model_name', '=', 'demo-f4-fake')], limit=1) or Cfg.create({
        'provider_type': 'openai', 'purpose': 'insights', 'api_key': 'not-a-real-key',
        'model_name': 'demo-f4-fake', 'company_id': CO.id, 'is_active': True})
    demo_cfg.write({'is_active': True})
    try:
        facade(head).act('set_switch', {'key': 'ai_debrief', 'on': True})
        PROMPTS['last'] = []
        dr = f_rec.act('debrief_draft', {'applicant_id': b_app.id, 'interview_id': iv.id})
        sent = json.dumps(PROMPTS['last'][0], ensure_ascii=False) if PROMPTS['last'] else ''
        leaks = [s for s in (b_app.partner_name, b_app.email_from, p['hm_emp'].name,
                             p['panel_emp'].name, rec.name, str(int(amount)), '{:,.0f}'.format(amount),
                             b_app.partner_phone or '###')
                 if s and s in sent]
        PROMPTS[cc] = PROMPTS['last'][0] if PROMPTS['last'] else None
        used = f_rec.act('debrief_use', {'draft_id': dr['draft']['id'], 'lines': dr['draft']['lines']})
        iv.invalidate_recordset()
        notes = html2plaintext(iv.debrief_notes or '')
        check(cc, '9', len(PROMPTS['last']) == 1 and not leaks
              and notes.startswith('Drafted with AI, checked by %s' % rec.name),
              'AI debrief (fake service): one call, no names/contacts/pay in what would be sent; '
              '"Use this" wrote the notes with the checked line', 'draft %s; personal details found: %s; "%s"'
              % (dr['draft']['id'], ', '.join(leaks) or 'none', notes.splitlines()[0][:80] if notes else ''))
    finally:
        facade(head).act('set_switch', {'key': 'ai_debrief', 'on': False})
        demo_cfg.write({'is_active': False})
    say(cc, 'ev', True, 'evidence ids %s' % ev)


def staff_mail_report(P, start_mail):
    """Step 8: every staff email the walk queued, one line per recipient."""
    staff = {}
    for cc in COUNTRIES:
        for k in ('rec', 'standin', 'budget', 'signer', 'hm', 'boss', 'panel'):
            u = P[cc].get(k)
            if u:
                staff[u.email] = (cc, u)
    staff[P['lead'].email] = ('--', P['lead'])
    staff[P['head'].email] = ('--', P['head'])
    seen = {}
    for m in mails_since(start_mail):
        to = (m.email_to or '').strip()
        if to not in staff:
            continue
        cc, u = staff[to]
        got = lang_of('%s %s' % (m.subject, first_line(m)))
        seen.setdefault(to, []).append((m, got))
    for to, rows in sorted(seen.items()):
        cc, u = staff[to]
        ok = all(got == (u.lang or 'en_US') for _m, got in rows)
        for m, got in rows:
            say(cc if cc != '--' else 'ALL', '8', got == (u.lang or 'en_US'),
                '%s (%s) got "%s" / "%s"' % (u.name, u.lang, m.subject[:70], first_line(m)[:70]),
                'mail %s' % m.id)
    for cc in COUNTRIES:
        langs = {u.lang for to, (c2, u) in staff.items() if c2 == cc and to in seen}
        check(cc, '8', seen and any(c2 == cc for to, (c2, _u) in staff.items() if to in seen),
              'staff emails queued for %s people: %s' % (cc, ', '.join(sorted(langs)) or 'none'))


# ---------------------------------------------------------------- run
try:
    ICP = SU['ir.config_parameter'].sudo()
    START_MAIL = int(ICP.get_param('rfit_f4.start_mail') or 0)
    if not START_MAIL:
        START_MAIL = SU['mail.mail'].sudo().search([], order='id desc', limit=1).id or 0
        ICP.set_param('rfit_f4.start_mail', str(START_MAIL))
    P = setup()
    for cc in COUNTRIES:
        if F4_ONLY and cc != F4_ONLY:
            continue
        sp = SU.cr.savepoint()
        try:
            walk(cc, P, START_MAIL)
            sp.close(rollback=False)
            SU.cr.commit()
        except Exception as exc:        # noqa: BLE001
            sp.close(rollback=True)
            say(cc, 'stop', False, 'the walk stopped: %s' % exc)
            print(traceback.format_exc(), flush=True)
            SU.cr.rollback()
    staff_mail_report(P, START_MAIL)
    for key, msgs in PROMPTS.items():
        if key in COUNTRIES and msgs:
            print('F4 PROMPT %s SYSTEM >>>\n%s\n<<<' % (key, msgs[0]['content']))
            print('F4 PROMPT %s USER >>>\n%s\n<<<' % (key, msgs[1]['content']))
    # the switch is off again everywhere on this copy
    print('F4 --- ai_debrief now %r' % SU['ir.config_parameter'].sudo().get_param('pb_hiring.ai_debrief'))
    SU.cr.commit()
finally:
    for p in patches:
        p.stop()
    fails = [r for r in RESULTS if not r[2]]
    print('F4 SUMMARY %s steps, %s failed' % (len(RESULTS), len(fails)))
