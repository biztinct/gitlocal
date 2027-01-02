const fs = require('node:fs');
const path = require('node:path');
const { timezone, langs } = require('../config');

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

// Match the page's MMM y and d MMM y patterns, regardless of the host's
// date order or time zone. Keep ISO values for inputs, links and saved data.
function printedMonth(date, lang) {
  const parts = new Intl.DateTimeFormat(langs[lang].locale, {
    month: 'short', year: 'numeric', timeZone: 'UTC',
  }).formatToParts(date);
  return parts.find(part => part.type === 'month').value + ' ' + date.getUTCFullYear();
}

function printedDay(iso, lang) {
  const date = new Date(iso + 'T00:00:00Z');
  return date.getUTCDate() + ' ' + printedMonth(date, lang);
}

function leaveRow(page, lang, from, to, duration) {
  const join = { en: 'to', vi: 'đến', id: 'sampai' }[lang];
  const dates = from === to ? printedDay(from, lang)
    : [printedDay(from, lang), join, printedDay(to, lang)].join(' ');
  // The two dates, separator and duration are separate nodes. Match the
  // whole line so a longer request starting on the same day cannot match.
  const line = new RegExp(`^\\s*${dates}\\s*·\\s*${duration}\\s*$`);
  return page.locator('.pbew-lvlist [data-pbew-leave]').filter({
    has: page.locator('.pbew-lv-when').filter({ hasText: line }),
  });
}

function tabs(page) {
  const link = href => page.locator(`nav.o_pbme_appbar a[href$="${href}"]`);
  return {
    home: link('/my/home'), payslips: link('/my/payslips'), leave: link('/my/work/leave'),
    requests: link('/my/requests'), approvals: link('/my/team/approvals'), more: link('/my/more'),
  };
}

function dayShift(lang) {
  return { en: '08:00 AM – 05:00 PM', vi: '08:00 – 17:00', id: '08.00 – 17.00' }[lang];
}

module.exports = { dayShift, people, pw, isoDate, nextWeekday, printedMonth, printedDay, leaveRow, tabs };
