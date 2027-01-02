"""Offline checks for the stored translations changed since d8a3e3fd2."""
from pathlib import Path
from runpy import run_path
from unittest import TestCase
from unittest.mock import MagicMock

import polib

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'migrations' / '19.0.1.4.3' / 'post-migrate.py'


class TestScreenTerms(TestCase):
    def test_no_global_reload_or_overwrite(self):
        self.assertNotRegex(SCRIPT.read_text(), r'_update_translations|_load_module_terms|overwrite\s*=\s*True')

    def test_pairs_from_catalog_diff(self):
        migration = run_path(str(SCRIPT))
        po = polib.pofile(str(ROOT / 'i18n/vi_VN.po'))
        # Previous words by English term, frozen from the base catalogue.
        previous = {
            'Action Needed': 'Hành động Cần',
            'Attachment Count': 'Tệp đính kèm Số lượng',
            'Attendance Bulk Import': 'Nhập số lượng lớn chấm công',
            'Attendance Correction Request': 'Yêu cầu sửa điểm danh',
            'Close Review (flag waived as-is)': 'Đóng đánh giá (cờ được miễn nguyên trạng)',
            'Flag': 'Cờ',
            'Followers (Partners)': 'Người theo dõi (Partners)',
            'Has Message': 'Có Thông báo',
            'If checked, new messages require your attention.': 'Nếu đã chọn, mới thông báo yêu cầu của bạn chú ý.',
            'If checked, some messages have a delivery error.': 'Nếu đã chọn, một số thông báo có giao lỗi.',
            'Is Follower': 'Là Follower',
            'Locked by': 'Bị khóa bởi',
            'Locked on': 'Đã khóa',
            'Message Delivery error': 'Thông báo Giao lỗi',
            'Messages': 'Thông báo',
            'Missing checkout': 'Thiếu thanh toán',
            'Missing punch': 'Cú đấm thiếu',
            'Number of Actions': 'Số của Hành động',
            'Number of errors': 'Số của lỗi',
            'Number of messages requiring action': 'Số của thông báo yêu cầu hành động',
            'Number of messages with delivery error': 'Số của thông báo với giao lỗi',
            'Ot pending': 'Đang chờ xử lý',
            'Payobook Run Payroll wizard orchestration': 'Payobook Run Payroll Wizard điều phối',
            'Reviewed by': 'Xem xét bởi',
            'Reviewed on': 'Đã đánh giá vào',
            'SMS Delivery error': 'SMS Giao lỗi',
            'That day already has a workforce lock row.': 'Ngày đó đã có hàng khóa lao động rồi.',
            'That flag has already been reviewed.': 'Lá cờ đó đã được xem xét.',
            'The calendar day this lock closes, in the employee-local sense.': 'Ngày dương lịch mà khóa này đóng lại, theo nghĩa nhân viên-địa phương.',
            'Unscheduled day': 'Ngày không hẹn trước',
            'Variance over': 'Phương sai trên',
            'Week variance': 'phương sai tuần',
            'Weekly Close Cockpit': 'Đóng buồng lái hàng tuần',
            'Weekly Entry Grid API': 'API lưới mục nhập hàng tuần',
            'Why the day was last locked or reopened. Required to reopen.': 'Tại sao ngày cuối cùng bị khóa hoặc mở lại. Bắt buộc phải mở lại.',
            'Workforce Day Lock': 'Khóa ngày lực lượng lao động',
            'Workforce Day Locks': 'Khóa ngày lao động',
        }
        expected = []
        for source, old in previous.items():
            entry = po.find(source)
            for ref, _ in entry.occurrences:
                if ref.startswith(('model:', 'model_terms:')):
                    _, target, xmlid = ref.split(':')
                    self.assertTrue(xmlid.startswith('pb_close.'))
                    expected.append((*target.split(','), xmlid, source, old, entry.msgstr))
        self.assertEqual(len(expected), 41)
        self.assertCountEqual(migration['TERMS'], expected)

    def test_only_unchanged_labels_and_complete_view_terms(self):
        migration = run_path(str(SCRIPT))
        env = MagicMock()
        records = {}
        env.ref.side_effect = lambda xmlid, **kw: records.get(xmlid)
        for model, field, xmlid, source, old, new in migration['TERMS']:
            if xmlid not in records:
                record = records[xmlid] = MagicMock()
                record._name = model
                languages = {'en_US': {}, 'vi_VN': {}}
                record.with_context.side_effect = lambda lang, data=languages: data[lang]
            record = records[xmlid]
            record.with_context(lang='en_US')[field] = source
            record.with_context(lang='vi_VN')[field] = old
            if field == 'arch_db':
                record._fields[field].get_translation_dictionary.side_effect = (
                    lambda english, translations: {english: translations})
        migration['_apply'](env)
        for model, field, xmlid, source, old, new in migration['TERMS']:
            record = records[xmlid]
            change = {source: new} if field == 'arch_db' else new
            record.update_field_translations.assert_any_call(field, {'vi_VN': change})
            record.with_context(lang='vi_VN')[field] = new
        for record in records.values():
            record.update_field_translations.reset_mock()
        migration['_apply'](env)
        for record in records.values():
            record.update_field_translations.assert_not_called()
        for _, field, xmlid, _, old, _ in migration['TERMS']:
            records[xmlid].with_context(lang='vi_VN')[field] = old + ' (edited)'
        migration['_apply'](env)
        for record in records.values():
            record.update_field_translations.assert_not_called()

    def test_inactive_language(self):
        env = MagicMock()
        env['res.lang'].search_count.return_value = 0
        run_path(str(SCRIPT))['_apply'](env)
        env['res.lang'].search_count.assert_called_once_with(
            [('code', '=', 'vi_VN'), ('active', '=', True)])
        env.ref.assert_not_called()
