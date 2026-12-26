const path = require('node:path');

module.exports = {
  base: process.env.HV_BASE || 'http://127.0.0.1:8169',
  timezone: 'Asia/Ho_Chi_Minh',
  brandWord: /odoo/i,
  outRoot: path.join(__dirname, 'out'),
  profiles: {
    phone: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true },
    desktop: { viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5, isMobile: false, hasTouch: false },
  },
  langs: {
    en: { code: 'en_US', locale: 'en-US', prefix: '', voice: 'Samantha', rate: null },
    vi: { code: 'vi_VN', locale: 'vi-VN', prefix: '/vi', voice: 'Linh', rate: null },
    id: { code: 'id_ID', locale: 'id-ID', prefix: '/id', voice: 'Damayanti', rate: null },
  },
  subs: { en: ['en', 'vi', 'id'], vi: ['vi', 'en'], id: ['id', 'en'] },
  ignoreErrors: [], // URL regular expressions for HTTP errors only
  resetCmd: ['sh', 'reset.sh'], // [program, ...args] to restore hv_demo from hv_seeded before each language
};
