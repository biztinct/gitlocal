const fs = require('node:fs');
const path = require('node:path');
const { timezone } = require('../config');

const people = {
  employee: { name: 'Lan Nguyen', login: 'lan@sunrise.example' },
  manager: { name: 'Minh Tran', login: 'minh@sunrise.example' },
  colleague: { name: 'Mai Le' },
  hr: { name: 'Hoa Pham', login: 'hoa@sunrise.example' },
};

function pw(login) {
  const file = path.join(__dirname, '..', 'accounts.local.json');
  let accounts;
  try {
    accounts = JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch (error) {
    throw new Error(`Expected a readable JSON login map at ${file}, saw ${error.code || 'invalid JSON'}`);
  }
  const value = accounts?.[login];
  if (typeof value !== 'string' || !value) {
    throw new Error(`Expected a password for ${login} in ${file}, saw a missing or empty entry`);
  }
  return value;
}

// Take today's calendar date in Vietnam, then do whole-day arithmetic in UTC.
function isoDate(offsetDays = 0) {
  const today = new Intl.DateTimeFormat('sv-SE', { timeZone: timezone }).format(new Date());
  const date = new Date(today + 'T00:00:00Z');
  date.setUTCDate(date.getUTCDate() + offsetDays);
  return date.toISOString().slice(0, 10);
}

function nextWeekday(isoWeekday, weeksAhead = 1) {
  const today = new Date(isoDate());
  const weekday = today.getUTCDay() || 7;
  today.setUTCDate(today.getUTCDate() + 7 * weeksAhead + isoWeekday - weekday);
  return today.toISOString().slice(0, 10);
}

function tabs(page) {
  const link = href => page.locator(`nav.o_pbme_appbar a[href$="${href}"]`);
  return {
    home: link('/my/home'), payslips: link('/my/payslips'), leave: link('/my/work/leave'),
    requests: link('/my/requests'), approvals: link('/my/team/approvals'), more: link('/my/more'),
  };
}

module.exports = { people, pw, isoDate, nextWeekday, tabs };
