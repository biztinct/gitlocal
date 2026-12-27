# -*- coding: utf-8 -*-
"""Common typed questions, matched without the AI.

Used only when the AI is not there to pick: not connected, no answer, or the month
is used up. It picks a finding, exactly like the AI does, and writes nothing.

STRICT ON PURPOSE. Every word of the question must be known, either to everybody
(`FILLER`), to the one intent that matches, or as part of the record's own name. One
strange word ("last", "Sarah", "probation") and nothing is picked: the person then sees
the questions that can be answered. A wrong answer is worse than none.

Vietnamese is turned into the same few English words first, with or without accents.
"""
import re
import unicodedata

MAX_WORDS = 20

#: In this order: a longer phrase before the shorter one inside it.
PHRASES = [(re.compile(r'\b(?:%s)\b' % words), ' %s ' % to) for words, to in (
    # English
    (r"(can|could|will) you( please)? (tell|show) me|(please )?(tell|show) me|do you know|"
     r"i (want|need) to know|(xin )?cho toi biet", ''),
    (r"can not|cannot|cant|can t", 'can not'),
    (r"(is|was|has|does|did|do|are) ?n t|(is|was|has|does|did|do|are)nt", 'not'),
    (r"who s|whos", 'who is'), (r"what s|whats", 'what is'), (r"when s|whens", 'when is'),
    (r"why s|whys", 'why is'), (r"(he|she|it) s", 'person'),
    (r"(person|employee|staff|manager|boss) s", r'\1'),
    (r"(sign|log)(ing|ging)? ?(in|on)", 'login'),
    (r"time offs?|days? off|timeoff|leaves?|holidays?|vacation", 'timeoff'),
    (r"pay ?run|payroll run", 'payrun'), (r"pay ?slips?", 'payslip'), (r"(last|final) day", 'end'),
    (r"some ?(body|one) else|any ?(body|one) else|another person|other people", 'other'),
    # Vietnamese, accents already gone
    (r"chuong trinh luong|che do luong|co che luong", 'pay scheme'),
    (r"bang luong|phieu luong|tinh luong|tra luong|ky luong|dot luong|luong", 'payroll'),
    (r"hop dong", 'contract'), (r"ket thuc|het han|cham dut", 'end'), (r"bat dau", 'start'),
    (r"(vao )?(khi|ngay|luc) nao|bao gio", 'when'),
    (r"tai sao|vi sao", 'why'),
    (r"(nguoi|nhan vien)( nay)?|(anh|chi|co|ong|ba) (ay|nay)", 'person'),
    (r"quan ly( truc tiep)?|sep", 'manager'),
    (r"tai khoan ngan hang|ngan hang", 'bank'), (r"tai khoan", 'account'),
    (r"dang nhap", 'login'),
    (r"(don |ngay )?nghi( phep)?|don phep", 'timeoff'),
    (r"phe duyet|duyet", 'approve'), (r"nguoi khac", 'other'),
    (r"(tong )?giam doc", 'ceo'), (r"dang cho", 'waiting'),
    (r"co the", 'can'), (r"chua|khong", 'not'), (r"duoc (tao|lap)", 'made'), (r"gui den", 'go'),
)]

#: "Who is he the manager of?" asks for his staff, not for his manager.
REVERSED = re.compile(
    r'\bcua ai\b|\bwho is (?!the )(\S+ ){1,4}(manager|boss|supervisor) (of|for|cua)\b')

FILLER = set(
    "is are was be the a an this that these his her hers their theirs him he she they them it its "
    "person employee staff member of for to does do did has have had can could will would please "
    "now currently today still yet any la cua cho co nay da duoc bi hien tai voi".split())


class Intent:
    """``need``: one word of every group. ``also``: words it may hold besides.
    ``codes``: the findings that answer it, the first one there wins."""

    def __init__(self, codes, need, also='', no=''):
        self.codes = codes.split()
        self.need = [set(group.split()) for group in need]
        self.known = FILLER.union(*self.need, also.split()) - set(no.split())


ENDS = 'end ends ended ending expire expires expired expiring expiry finish finishes finished'
PEOPLE = 'manager boss supervisor'
APPROVE = 'approve approves approver approvers approving'

INTENTS = [
    # "was/did/when": the same finding says ended, ends or runs.
    Intent('dates_ended dates ending_soon ends no_end ended', ('contract', ENDS),
           'when what date dates day last'),
    Intent('dates', ('contract', 'start starts started begin begins date dates'),
           'when what day first end ends and'),
    Intent('manager no_manager', ('who ai', PEOPLE), 'line direct',
           no='to do does he she they'),
    Intent('manager no_manager', ('who', 'does do', 'report', 'to')),
    Intent('bank no_bank', ('bank',), 'account accounts details saved there on record',
           no='for to'),
    Intent('no_login login_off login', ('login',), 'user account work working switched able',
           no='did was had has today'),
    Intent('no_login login_off', ('login', 'not'), 'why able account working'),
    Intent('no_bank', ('bank', 'not'), 'why paid by into account'),
    Intent('scheme no_scheme', ('scheme',), 'which what pay salary payroll on in name'),
    # Why pay is not made. "What is the salary" and "last month" stay unknown words.
    Intent('no_contract starts_later not_running ended pay_ended pay_ending pay_run',
           ('payroll payslip salary paid payrun', 'not missing no'),
           'why getting get got generated generate created made processed calculated run being '
           'been month months in from included pay there'),
    Intent('no_contract starts_later not_running ended pay_ended pay_ending pay_run',
           ('payrun', 'in included'), 'month months'),
    Intent('time_off_path', ('who ai', 'timeoff', APPROVE), 'request requests'),
    Intent('time_off_only', ('why', 'timeoff', 'not', 'ceo director other hr'),
           'approval approvals approve request requests go goes going sent send asked'),
    # requests
    Intent('waiting_for', ('who ai', 'waiting pending next ' + APPROVE),
           'request timeoff approval should must needs need'),
    Intent('decided', ('who', 'approved decided rejected refused declined'),
           'when and request timeoff'),
]


def _fold(text):
    text = unicodedata.normalize('NFD', (text or '').casefold().replace('đ', 'd'))
    return ''.join(c for c in text if not unicodedata.combining(c))


def _words(text):
    return re.findall(r'[^\W_]+', text)


def words_of(question):
    """The question as known words. A Vietnamese yes-or-no question ends on "không" or
    "chưa": that is its question mark, not a "not"."""
    text = ' '.join(_words(_fold(question)))
    if not re.search(r'\b(tai|vi) sao\b', text):
        text = re.sub(r' (khong|chua)$', '', text)
    for pattern, to in PHRASES:
        text = pattern.sub(to, text)
    return text.split()


def pick(findings, question, name=''):
    """The finding this question is surely about, or None. ``name``: the title of the
    record, so that "Hoa's manager" is understood on Hoa's record and on no other."""
    words = words_of(question)
    if not words or len(words) > MAX_WORDS or (words[-1] in ('of', 'for') and 'waiting' not in words) \
            or REVERSED.search(' '.join(words)):
        return None
    own = set(_words(_fold(name)))
    here, found = {f['verdict']['code']: f for f in findings if f.get('verdict')}, {}
    for intent in INTENTS:
        asked = {w for w in words if w in intent.known or (w not in own and w != 's')}
        if asked <= intent.known and all(group & asked for group in intent.need):
            code = next((c for c in intent.codes if c in here), None)
            if code:
                found[code] = here[code]
    return next(iter(found.values())) if len(found) == 1 else None
