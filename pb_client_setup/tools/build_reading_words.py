"""Rebuild the three local dictionaries from translated interface sentences."""
from collections import Counter
import html
from pathlib import Path
import re
import unicodedata

import polib


EXTRA = {
    'en': """
saturdays sundays mile jury volunteering encashed clubbed availed gazetted citizens reservist outlet outpatient
bank film boss max grant bill times club volunteer outlets gazette inpatient
fabric assembly linen cutter timetable headcount guide payslip
entry employed action workweek workshop carryover cashier chef teacher resign crew mc mothers fathers petrol ramadan
a i aged handbook handbooks policy policies regulation regulations clause clauses appendix appendices section sections
contract contracts employee employees employer employers employment workplace payroll personnel staff workforce worker
workers contractor contractors regular permanent temporary probation probationary trainee trainees intern interns
casual seasonal part full time hourly salaried salary wage wages daily weekly monthly annually biweekly fortnightly
quarterly calendar financial fiscal year years month months week weeks day days hour hours minute minutes second seconds
continuous uninterrupted completed service seniority tenure eligibility eligible qualify qualifies qualifying entitlement
entitlements entitled receives receive granted grants grant allowed allows allowance allowances accrue accrues accrual
accrued accumulate accumulated balance balances rollover carry forward carried unused capped cap ceiling maximum minimum
limit limits exceed exceeding expires expire expiry lapses expires encashment encash convert cash equivalent payable
payment payments paid unpaid pay pays paying earned earning earnings remuneration compensation deduction deductions
benefit benefits premium premiums bonus bonuses commission commissions incentive incentives reimbursement reimburse
gratuity severance notice resignation termination dismissal retirement redundancy retrenchment separation misconduct
suspension discipline disciplinary misconduct approval approvals approved approve approves approving authorisation
authorization authorised authorized request requests requested requesting requirement requirements requires require
required needs need must may shall should before after prior following within advance inform notify notification
supervisor supervisors manager managers director directors team leader leads shift shifts morning afternoon evening
night overnight daytime late lateness early arrival arrivals departure departures absence absences attendance absent
absenteeism clock break breaks meal lunch rest roster rosters schedule schedules scheduled working work worked works
weekday weekdays workday workdays weekend weekends holiday holidays public national statutory observance observances
substitute replacement lieu compensatory overtime additional normal ordinary standard rate rates multiplier multipliers
differential differentials percentage percent rounding rounded bands band increments interval intervals threshold
thresholds grace period periods tardiness tardy delayed delay deduct deducted penalty penalties waived waive applicable
applies apply per each every consecutive consecutive half whole partial prorated prorate inclusive excluding included
includes including excludes leave leaves annual sick sickness medical maternity paternity parental adoption compassionate
bereavement marriage wedding funeral childcare care family emergency hospitalisation hospitalization privilege special
religious study examination education training travel business personal vacation sabbatical casual wellness injury
illness certificate certificates doctor practitioner clinic hospital document documents proof evidence supporting
submit submitted submission return returning absence disability recovery childbirth pregnancy miscarriage confinement
dependants dependent parents spouse children child immediate relative relatives insurance pension provident fund scheme
contribution contributions tax taxable income gross net basic base fixed variable amount amounts calculation calculated
calculations taxable deduction prorating joining date dates start end starts ends commencement effective scheduled
proportion proportionate based grade grades role roles position positions job jobs operator operators engineer engineers
technician technicians assistant assistants officer officers executives executive department departments operations
administration administrative finance accounts accounting human resources warehouse production sales transport travel
site sites factory office head headquarters location locations branch branches facilities security guards drivers
driver security manufacturing retail support plant production line lines equipment safety rule rules guidelines
conditions terms exception exceptions entitled entitlement either both whichever earlier later first last next previous
current same applies during through until between over under above below up more than less at least most only one two
three four five six seven eight nine ten eleven twelve fourteen fifteen twenty thirty sixty ninety monday tuesday
wednesday thursday friday saturday sunday january february march april may june july august september october november
december makes gets get does he she their them his her annually check review reviews reviewed reviewing reviewer
please ask choose allow extra tell explain question why how what when where which who can take takes taken use used
arrive lose daybreak rotating rotation flexible flexitime timesheet sign signed signature handbook guidelines
""",
    'vi': """
nhọc lần sáng học định thông kỳ quyền tám chị bà ông
sổ tay cẩm nang nội quy định quy chế chính sách chương điều khoản mục phụ lục hướng dẫn nguyên tắc phạm vi đối tượng
áp dụng công ty doanh nghiệp tổ chức cơ sở chi nhánh văn phòng nhà máy xưởng sản xuất kho cửa hàng trụ địa điểm làm
việc ban giám đốc trưởng quản lý nhóm nhân viên người lao động sử dụng hợp đồng thời hạn xác không chính thức thử
thực tập sinh vụ bán toàn phần ngắn dài nghỉ phép năm ngày lễ tết tuần cuối tháng quý giờ phút giây nửa buổi sáng
chiều tối đêm trực ca kíp luân phiên linh hoạt chấm công vào ra đến muộn trễ sớm vắng mặt thiếu đúng đủ quá quy
đổi bù tăng thêm vượt mức tối đa thiểu giới hạn hệ số phần trăm tính tiền lương thưởng cơ bản thực nhận trả thu
nhập chi phí cấp hỗ trợ ăn trưa đi lại phương tiện điện thoại nhà ở trách nhiệm thâm niên chuyên cần năng suất
hiệu quả hoa hồng doanh số doanh thu khấu trừ giảm phạt kỷ luật vi phạm miễn theo trên dưới mỗi cho từ sau khi
trước trong vòng ít nhất nhiều hơn liên tục tích lũy cộng dồn chuyển sang tiếp tới hết dư còn chưa đã dùng thanh
toán thành bảo lưu xóa tròn chia tỷ lệ hoàn đủ điều kiện hưởng được quyền lợi chế độ đặc biệt ưu tiên thâm niên
trợ thôi mất chấm dứt báo trước nghỉ hưu hưu trí tự nguyện thôi việc sa thải bồi thường trách nhiệm bàn giao
đơn xin đề nghị yêu cầu phê duyệt chấp thuận đồng ý ký xác nhận kiểm tra xét gửi nộp thông báo trình lên lãnh đạo
nhân sự hành chính kế toán tài chính kinh doanh vận hành kỹ thuật bảo vệ lái xe tiếp thị bán hàng chăm sóc khách
đào tạo học thi tập huấn du lịch công tác riêng gia đình kết hôn cưới tang hiếu hỉ cha mẹ vợ chồng con cái nuôi
sinh em bé thai sản khám bệnh ốm đau sức khỏe y tế bệnh viện bác sĩ giấy chứng nhận hồ sơ tài liệu bằng chứng cần
có phải bắt buộc kèm theo hợp lệ bổ sung muộn nhất trở lại dưỡng phục hồi tai nạn hiểm xã thất nghiệp thuế cá nhân
đóng quỹ hưu trí phí trợ cấp hàng tháng nghỉ việc không hưởng lương lịch làm việc bình thường cố định thay thế
ngày đầu tiên thứ hai ba tư năm sáu bảy chủ nhật một bốn tám chín mười mươi trăm ngàn nghìn đồng hoặc và nếu thì
đến bởi tại vì tùy khi nào chỉ giữa tương ứng bất kỳ mọi tất cả càng vẫn sẽ cũng đang này đó khác như thế giới
hằng riêng trường hợp ngoại lệ mới cũ phân loại hạng bậc vị trí chức danh chức vụ bộ phận đơn vị dịch vụ bảo trì
nghỉ bù liên tiếp kỳ xét duyệt làm đêm giờ chuẩn chênh lệch giảm trừ tăng ca bắt đầu kết thúc ngày hiệu lực hiệu
quả đảm bảo quanh hạn định chế độ chế tài nghỉ cưới lịch trình kỳ hạn trọn ngày phép tồn quyền hạn bồi hoàn bồi
dưỡng dưỡng sức rủi ro hỗ trợ trẻ nhỏ thời gian tiền mặt nghề nghiệp phổ thông hàng tuần nghỉ dưỡng thời vụ bán
thời gian bắt đầu hưởng phép sau khi hoàn thành thử việc quy đổi phép chưa sử dụng chi trả thôi việc quy định chung
""",
    'id': """
khitanan baptis mertua lebaran melampirkan bekerja kalau ramadan
buku pedoman panduan pegangan aturan peraturan kebijakan ketentuan pasal ayat bab bagian lampiran tata tertib kerja
perusahaan kantor pusat cabang pabrik tempat lokasi unit departemen tim divisi sumber daya manusia karyawan pegawai
pekerja tenaga pemberi kerja atasan penyelia supervisor manajer kepala direktur pimpinan pemimpin koordinator staf
tetap tidak sementara harian lepas kontrak perjanjian waktu tertentu percobaan magang paruh penuh masa jabatan
golongan tingkat kelas posisi jenis pekerjaan jabatan kehadiran hadir ketidakhadiran absen masuk keluar pulang
terlambat keterlambatan lambat datang kedatangan awal akhir lebih cepat mulai selesai jadwal giliran shift sif
pagi siang sore malam istirahat makan perjalanan dinas transportasi kendaraan rumah komunikasi lokasi lapangan
operasional produksi administrasi keuangan akuntansi penjualan pemasaran keamanan pengemudi operator teknisi petugas
asisten pengawas pelaksana toko gudang layanan pelanggan pemeliharaan keselamatan jam menit detik hari minggu bulan
tahun tahunan bulanan mingguan setiap per kalender biasa normal standar tetap fleksibel berturut turut berurutan
terus menerus selama setelah sebelum sesudah dalam sejak sampai hingga dari mulai berlaku bagi untuk semua seluruh
termasuk kecuali dengan tanpa apabila jika bila dan atau maka yang pada dapat harus wajib perlu hanya paling sedikit
kurang lebih banyak maksimal minimum maksimum minimal batas atas bawah jumlah total sisa saldo tambahan dasar tarif
persentase persen pengali kali lipat tingkat lembur dibayar bayar pembayaran upah gaji pokok bersih kotor penghasilan
pendapatan tunjangan insentif bonus komisi penghargaan uang penggantian biaya potongan dipotong pemotongan denda
sanksi pelanggaran disiplin pembulatan dibulatkan dihitung perhitungan menghitung dihitung berdasarkan sesuai secara
proporsional akumulasi terkumpul digunakan menggunakan pemakaian pemanfaatan dibawa dialihkan pengalihan berikutnya
sebelumnya hangus kedaluwarsa berakhir akhir penukaran diuangkan penguangan pencairan dicairkan kompensasi pesangon
penghargaan pensiun pemutusan hubungan pengunduran diri pemberitahuan mengundurkan berhenti pemberhentian serah terima
cuti libur nasional resmi bersama raya keagamaan pengganti kompensasi khusus istimewa hak berhak mendapatkan mendapat
memperoleh menerima diberikan pemberian diizinkan izin sakit kesehatan rawat inap jalan dokter klinik rumah sakit
surat keterangan bukti sertifikat dokumen pendukung wajib diserahkan menyerahkan mengajukan diajukan pengajuan
permohonan persetujuan disetujui menyetujui persyaratan syarat persetujuan tertulis tanda tangan ditandatangani
melapor melaporkan memberitahu memberi tahu kembali bekerja mengambil diambil pengambilan kebutuhan keperluan pribadi
keluarga menikah pernikahan melahirkan kelahiran hamil kehamilan keguguran ayah ibu orang tua anak adopsi suami istri
meninggal dunia duka cita kematian berkabung darurat penting pendidikan pelatihan ujian belajar tahunan liburan haid
berbayar tanggungan kecelakaan jaminan sosial asuransi iuran ketenagakerjaan pajak penghasilan dana pensiun hari tua
senin selasa rabu kamis jumat sabtu minggu januari februari maret april mei juni juli agustus september oktober
november desember satu dua tiga empat lima enam tujuh delapan sembilan sepuluh sebelas dua belas puluh setengah
pertama kedua ketiga terakhir masing penuh baru lama dihitung kebijakan tambahan perubahan pengesahan pemberlakuan
sesuai berlaku efektif tanggal terhitung sampai selesai ketidakhadiran penyesuaian pembayaran tunai selisih malam
perbedaan pembagian jadwal ketentuan jam kerja reguler aturan peralihan hak khusus layanan masa bakti hari besar
akhir pekan cuti panjang cuti tambahan sisanya mengurangi berlaku ditetapkan ditentukan berakhir menerima bagian
"""}

SKIP = re.compile(r'<[^>]*>|(?:https?://|www\.)\S+|\S*@\S+|%(?:\([^)]+\))?[\d.]*[a-zA-Z]|\{[^}]*\}'
                  r'|(?:\w+[._/\\-])+\w+|\w*[\d_]\w*|&\w+;')
WORD = re.compile(r'[^\W\d_]+')
SINGLES = {'en': {'a', 'i'}, 'vi': {'ý', 'ở', 'ô', 'ừ'}, 'id': set()}


def words(line, lang):
    text = SKIP.sub(' ', unicodedata.normalize('NFC', html.unescape(line)))
    return {w for w in WORD.findall(text) if (lang == 'vi' or w.isascii())
            and w.islower() and (len(w) > 1 or w in SINGLES[lang])
            and len(w) < 32 and all('LATIN' in unicodedata.name(c, '') for c in w)}


def translated(line, lang):
    # Some source strings contain examples in another interface language.
    text = unicodedata.normalize('NFC', html.unescape(line))
    if any(not w.isascii() for w in WORD.findall(text)) != (lang == 'vi'):
        return set()
    if lang == 'en' and re.search(r'\b(?:karyawan|perusahaan|dengan|pekerja|gaji|cuti|lembur|adalah)\b', text, re.I):
        return set()
    return words(text, lang)


def build(root, output):
    sets = {lang: words(text, lang) for lang, text in EXTRA.items()}
    counts = {lang: Counter() for lang in sets}
    for directory in sorted(root.glob('*/i18n')):
        module = {lang: set() for lang in sets}
        for lang in ('vi', 'id'):
            for path in sorted(directory.glob(lang + '*.po')):
                for entry in polib.pofile(str(path)):
                    if entry.obsolete:
                        continue
                    source = translated(entry.msgid, 'en') | translated(entry.msgid_plural, 'en')
                    module['en'].update(source)
                    for field in (entry.msgstr, *entry.msgstr_plural.values()):
                        if field and field not in (entry.msgid, entry.msgid_plural):
                            module[lang].update(translated(field, lang) - source)
        for lang in counts:
            counts[lang].update(module[lang])
    for lang, count in counts.items():
        sets[lang].update(word for word, n in count.items() if n >= 2)
    output.mkdir(parents=True, exist_ok=True)
    for lang, values in sets.items():
        (output / ('words_' + lang + '.txt')).write_text(''.join(w + '\n' for w in sorted(values)), encoding='utf-8')


if __name__ == '__main__':
    module = Path(__file__).resolve().parents[1]
    build(module.parent, module / 'data/reading')
