# -*- coding: utf-8 -*-
{
    'name': 'Time Clocks',
    'summary': 'Time clocks: punches from attendance machines become attendance days',
    'description': """
Punches from fingerprint, face and card machines become paid hours with no
re-typing.

WHAT THIS MODULE ADDS

  * A PUNCH LEDGER. Every tap a machine (or a punch file) reports is kept once
    — the number on the machine, the time, the machine and how the person was
    recognised. The same tap arriving twice is kept once. Fingerprints, faces
    and photos are never stored.
  * MATCHING. The number on the machine is matched to a person: their clock
    number first, then their badge ID, then their ID number. A number nobody
    has is shown in the Time clocks lens, with a one-click assign that pairs
    everything that number punched so far.
  * PAIRING. A person's punches become work days: the first punch opens a day
    and every punch within the longest possible work day (21 hours unless the
    company changes it) belongs to it, so night shifts stay one day. First
    punch in, last punch out; taps in between are shown, not paid. Taps closer
    than two minutes count once.
  * DEVICE DATA NEVER OVERRIDES A PERSON. Pairing only ever writes the days it
    made itself. A day that is closed, a week that is with someone for
    approval, a day with a correction or a hand-typed entry is left alone and
    the punch is held, with the reason in plain words.
  * UPLOAD. The Import lens takes a punch file — Excel, CSV, the machine's own
    attendance log or the attendance program's daily sheet — into the same
    ledger, so it is paired exactly like a machine's punches.
  * THE TIME CLOCKS LENS in Time: the last punch, the machines, the numbers
    that match nobody, the punches on hold and the recent punches.

The hours then travel the road that already exists: the weekly timesheet, its
approval, and the pay run.

1.7.0 (TIMESHEETS stage 5): a punch file is an import that can be undone.
Each punch carries `import_batch_id`; pairing notes on the import the clock
records it creates or changes (with the values before). Undo removes the
file's punches (keeping any a remaining record uses) and pairs the people
again.

1.7.1 (TIMESHEETS stage 5, fix round 1): everything pairing does BECAUSE of a
punch file belongs to that file's import — records it deletes (kept whole),
creates or changes, and the state of every older punch it moves
(`pb.clock.import.punch`) — so the undo puts it all back exactly, without a
second pairing run.

1.7.2 (TIMESHEETS stage 5, fix round 2, F1): new punches from several sources
at once (two files before the job ran; a file and a door machine; a number
set by HR, then a new file) are paired one source at a time, in the order
they arrived, so each import notes only what its own punches did — undoing
the later one gives back exactly what the earlier one left. An undo that
would leave another file's or machine's punch counted on a record that is
gone is refused, naming the person and the day.
""",
    'version': '19.0.1.7.2',
    'category': 'Human Resources/Attendance',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    # NOT pb_close and NOT pb_timesheet_approval: the day lock and the week
    # freeze are soft-hooked (`'pb.wf.lock' in self.env`, `'pb.timesheet.freeze'
    # in self.env`) so this module installs on a database that has neither.
    'depends': [
        'pb_hr_workforce',
        'pb_attendance_flow',
        'pb_time_hub',
        'pb_import_kit',
        'pb_wf_kit',
        'pb_sidebar',
        'pb_hub',          # CLOCK-3: hub_place (Learn knows it is on Time clocks)
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/pb_clock_security.xml',
        'data/ir_cron.xml',
        'data/mail_template_data.xml',
        'views/hr_employee_views.xml',
        'views/clock_actions.xml',
        'views/clock_connector.xml',
        'views/connector_setup.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pb_clock/static/src/scss/clock_lens.scss',
            'pb_clock/static/src/js/clock_lens.js',
            'pb_clock/static/src/js/connector_settings.js',
            'pb_clock/static/src/xml/clock_lens.xml',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
