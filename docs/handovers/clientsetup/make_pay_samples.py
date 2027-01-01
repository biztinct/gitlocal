"""Invented Orchid Works files. Build in memory, including Excel's saved results."""
from io import BytesIO
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from random import Random
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.utils import get_column_letter
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook
from openpyxl.workbook.defined_name import DefinedName


LANGUAGES = {
    "en": ["Staff number", "Full name", "Department", "Job title", "Gross pay",
           "Total deductions", "Net pay", "Employer cost", "Bank account", "Tax number", "ID number"],
    "vi": ["Mã nhân viên", "Họ và tên", "Phòng ban", "Chức danh", "Tổng thu nhập",
           "Tổng khấu trừ", "Thực nhận", "Chi phí công ty", "Số tài khoản", "Mã số thuế", "Số CCCD"],
    "id": ["Nomor karyawan", "Nama lengkap", "Departemen", "Jabatan", "Gaji bruto",
           "Total potongan", "Gaji bersih", "Biaya perusahaan", "Nomor rekening", "NPWP", "No KTP"],
}


def _file(book, results, shared=False):
    stream = BytesIO()
    book.save(stream)
    if not results:
        return stream.getvalue()
    # openpyxl writes formulas with an empty <v>. Insert independent totals,
    # just as a spreadsheet application would on save.
    output = BytesIO()
    with ZipFile(stream) as src, ZipFile(output, "w", ZIP_DEFLATED) as dst:
        for path in src.namelist():
            data = src.read(path)
            if path == "xl/worksheets/sheet1.xml":
                xml = ET.fromstring(data)
                for cell in xml.iterfind(".//{*}c"):
                    if cell.get("r") in results:
                        if shared:
                            formula = cell.find("{*}f")
                            formula.set("t", "shared")
                            formula.set("si", "0")
                            if cell.get("r") == "D2":
                                formula.set("ref", "D2:D4")
                            else:
                                formula.text = None
                        value = results[cell.get("r")]
                        if isinstance(value, str):
                            cell.set("t", "e" if value.startswith("#") else "str")
                        cell.find("{*}v").text = str(value)
                data = ET.tostring(xml)
            dst.writestr(path, data)
    return output.getvalue()


def _formulas(book, ws, case):
    ws.append(["Rate", 0.08, "Cap", 36000])
    ws.append(["Staff no", "Basic", "Meal", "Bus", "Allowances", "Insurance", "Tax",
               "Rounded", "Rate from table", "Bonus", "Memo"])
    rates = book.create_sheet("Rate sheet")
    rates.append(["Threshold", "Rate"])
    rates.append([0, 0.02])
    rates.append([30000, 0.05])
    book.defined_names.add(DefinedName("BonusRate", attr_text="'March'!$B$1"))
    book.defined_names.add(DefinedName("RateTable", attr_text="'Rate sheet'!$A$2:$B$3"))
    saved = {}
    for i in range(3, 13):
        basic = i * 5321
        tax = 0 if basic < 20000 else basic * (0.1 if basic < 40000 else 0.2)
        lookup = 0.02 if basic < 30000 else 0.05
        fx = [
            (f"=SUM(C{i}:D{i})", 1200),
            (f"=MIN(B{i},$D$1)*$B$1", min(basic, 36000) * 0.08),
            (f"=IF(B{i}<20000,0,IF(B{i}<40000,B{i}*10%,B{i}*20%))", tax),
            (f"=ROUND(B{i},-3)", (basic + 500) // 1000 * 1000),
            (f"=VLOOKUP(B{i},'Rate sheet'!$A$2:$B$3,2,TRUE)", lookup),
            (f"=B{i}*BonusRate", basic * 0.08),
            (f"=VLOOKUP(B{i},RateTable,2,TRUE)", lookup),
        ]
        if case == "different" and i in (3, 9):
            fx[0] = (f"=C{i}+D{i}", 1200)
        if case == "mixed" and i in (4, 7, 12):
            fx[2] = (999, None)
        ws.append([f"OW{i}", basic, 1000, 200] + [formula for formula, _ in fx])
        for j, (_, amount) in enumerate(fx, 5):
            if amount is not None:
                saved[ws.cell(i, j).coordinate] = amount
    return {} if case == "uncalculated" else saved


def make_sample(case="plain"):
    """Return (bytes, filename). All non-CSV cases produce one Excel file."""
    if case == "csv":
        return ("\ufeffStaff ID;Name;Pay;Extra\r\n001;Demo One;1.234,50;=B2\r\n"
                "002;Demo Two;3.456,70;note\r\n").encode(), "Orchid Works.csv"
    if case in CSV_CASES:
        return CSV_CASES[case].encode(), "Orchid Works.csv"
    book = Workbook()
    ws = book.active
    ws.title = "March"
    saved = {}
    if case in ("own_topups", "one_topup", "own_links", "shared_link", "half", "most", "pay_check"):
        extra = book.create_sheet("Extra")
        extra.append(["Name", "Extra"])
        ws.append(["Staff number", "Name", "Basic pay", "Gross pay", "Tax", "Insurance", "Taken", "Net pay"])
        for i in range(2, 22 if case in ("half", "most") else 14):
            pay = i * 730
            extra.append([f"Private name {i}", 1234567+i])
            gross, rule = pay, f"=C{i}"
            if case == "own_topups" or (case == "one_topup" and i == 2) or (
                    case in ("half", "most") and i >= (12 if case == "half" else 13)):
                gross += 1234567+i
                rule += f"+{1234567+i}"
            elif case in ("own_links", "shared_link"):
                ref = i if case == "own_links" else 2
                rule += f"*0+Extra!$B${ref}"
                gross = 1234567+ref
            tax, insurance = gross / 10, gross * .08
            ws.append([f"P{i}", f"Demo {i}", pay, rule, f"=D{i}*10%", f"=C{i}*0.08",
                       f"=E{i}+F{i}", f"=D{i}-G{i}"])
            for col, value in zip("DEFGH", (gross,tax,insurance,tax+insurance,gross-tax-insurance)):
                saved[col+str(i)] = value
    elif case == "plain":
        ws.append(["Staff number", "Full name", "Basic pay", "Days", "Notes", "Bonus"])
        ws.append(["001", "Demo One", 3200, 26, "part time"])
        ws.append(["002", "Demo Two", 4700, 26, "full time"])
    elif case in LANGUAGES:
        ws.append(LANGUAGES[case])
        for i in range(1, 4):
            ws.append([f"OW{i}", f"Demo {i}", "Packing", "Packer", 1000*i, 50, 1000*i-50,
                       200*i, "98765432101", "98765432102", 98765432103])
        ws.column_dimensions["I"].hidden = True
    elif case in ("formulas", "uncalculated", "different", "mixed"):
        saved = _formulas(book, ws, case)
    elif case in ("grouped", "third"):
        ws.append(["Orchid Works"])
        ws.merge_cells("A1:E1")
        ws.append(["March payroll"])
        ws.append(["Person", None, "Earnings", None, "Deductions"])
        ws.merge_cells("A3:B3")
        ws.merge_cells("C3:D3")
        if case == "third":
            ws.append(["Details", None, "Monthly", None, "Other"])
            ws.merge_cells("A4:B4")
            ws.merge_cells("C4:D4")
        ws.append(["Staff number", "Name", "Basic", "Bonus", "Tax"])
        ws.append(["001", "Demo One", 3100, 200, 100])
        ws.append(["002", "Demo Two", 3800, 0, 400])
        ws.append(["Total", "", 6900, 200, 500])
        ws.append([])
        ws.append(["Staff number", "Name", "Other amount"])
        ws.append(["003", "Demo Three", 1])
    elif case == "vertical":
        ws.append(["Employee ID", "Earnings", None, "Bank"])
        ws.merge_cells("A1:A2")
        ws.merge_cells("B1:C1")
        ws.append([None, "Salary", "Travel", "Account number"])
        ws.append(["007", 4500, 100, "98765432101"])
    elif case == "departments":
        ws.append(["Staff no", "Name", "Salary", "Meal"])
        ws.append(["Packing"])
        ws.append(["A1", "Demo One", 1000, 25])
        ws.append(["A2", "Demo Two", 1400, 50])
        ws.append(["Packing subtotal", None, 2400, 75])
        ws.append([])
        ws.append(["Sales"])
        ws.append(["B1", "Demo Three", 1100, 20])
        ws.append(["B2", "Demo Four", 1300, 30])
        ws.append(["Sales", None, 2400, 50])
        ws.append(["All", None, 4800, 125])
        for label in ("Tổng cộng", "Jumlah", "Grand Total"):
            ws.append([label, None, 999, 99])
    elif case == "messy":
        ws.append(["Staff number", None, "Pay", "Bonus", "Other", "Rate"])
        ws.column_dimensions["D"].hidden = True
        ws.append(["0005", None, "₫ 2,405,236", "(1,250.25)", " 2 500 ", "8%"])
        ws.append(["0006", None, "2.405.237", "1.234,56", "100", "9%"])
        ws.append([])
        ws.append(["Prepared by", None, "Checked by", "Approved by"])
        ws.append(["Demo Signer", None, 2027, 1])
    elif case == "badges":
        ws.append(["Staff ID", "Name", "Salary", "Other"])
        for i in range(1, 5):
            ws.append([i, f"Demo {i}"] + ([i*1000, i*5] if i < 4 else []))
            ws.cell(i+1, 1).number_format = "0000"
    elif case == "private":
        ws.append(["Staff ID", "Bank A/C No.", "Tax file number", "ID card No.", "Basic", "Bonus"])
        ws.append(["OW1", 87654321, 87654322, 87654323, 5000, "=IF($B$2>0,E2*5%,0)"])
        ws.append(["OW2", "=87654324", 87654325, 87654326, 4000, "=IF($B$2>0,E3*5%,0)"])
        saved = {"B3": 87654324, "F2": 250, "F3": 200}
    elif case == "unlabelled":
        ws.append(["Employee number", None, "Basic"])
        ws.append(["OW1", 87654321, 4000])
    elif case == "boundary":
        ws.append(["Staff no", "Pay", "Bonus", "Carry"])
        for i in range(2, 7):
            bonus = f"=B{i}*10%" if i <= 4 else 100
            ws.append([f"OW{i}", 1000*i, bonus, f'=IF("B2"="B2",$B{i}-B{i-1},0)'])
            if i <= 4:
                saved[f"C{i}"] = 100*i
            saved[f"D{i}"] = 1000
        # First row has a different formula as there is no previous amount.
        ws["D2"] = "=B2"
        saved["D2"] = 2000
    elif case == "months":
        for month, count, width in ((ws, 4, 1), (book.create_sheet("April"), 3, 2)):
            month.append(["Staff no", "Basic", "Bonus"][:width+1])
            for i in range(count):
                month.append([f"OW{i}", 4000+i, 123][:width+1])
    elif case == "named":
        ws.append(["Staff no", "Example"])
        ws.append(["Ignore", 400])
        ws.append(["Staff no", "Basic"])
        ws.append(["OW1", 5100])
        book.defined_names.add(DefinedName("PayrollHeader", attr_text="'March'!$A$3:$B$3"))
    elif case == "arithmetic":
        ws.append(["Name", "Gross", "Total deductions", "Paid", "Bonus"])
        for i in range(1, 21):
            ws.append([f"Demo {i}", 100*i, 10*i, 90*i + (50 if i == 8 else 1), i*4])
    elif case == "many":
        ws.append(["Staff number", "Salary"])
        for i in range(5001):
            ws.append([f"OW{i}", i+1])
    elif case == "wide":
        ws.append(["Staff no"] + ["Pay"] * 300)
    elif case == "sheets":
        for i in range(20):
            book.create_sheet()
    elif case == "no_key":
        ws.append(["Pay", "Days"])
        ws.append([100, 26])
    else:
        saved = _review_case(case, book, ws)
    payload = _file(book, saved, shared=case == "shared")
    if case == "damaged_xml":
        output = BytesIO()
        with ZipFile(BytesIO(payload)) as src, ZipFile(output, "w", ZIP_DEFLATED) as dst:
            for path in src.namelist():
                dst.writestr(path, b"<worksheet><broken" if path=="xl/worksheets/sheet3.xml" else src.read(path))
        payload = output.getvalue()
    return payload, "Orchid Works.xlsx"


CSV_CASES = {
    "blank_total_csv": "Name,Basic,Bonus\nAn,1000,10\nBo,1100,20\n,2100,30",
    "separators": "Code;Pay;Hours;Extra\nA;5.000.000;1,125;500.000\nB;500.000;2,5;125.000",
    "ambiguous": "Staff no;Hours\nA;1,125\nB;2,750",
    "tab": "Orchid,Works,Pay,Team\nMarch,report\nStaff no\tBasic\n001\t123\n002\t456",
    "quotes": 'Staff no,Name,Basic\n001,"Demo" One,"1,200"\n002,Demo Two,"2,300"',
    "unclosed": 'Staff no,Name,Basic\n001,"Demo,1200\n002,Demo Two,2300',
    "money": 'Staff no,Pay\n001,"VND 5,000,000"\n002,"VND 500,000"',
}


def _review_case(case, book, ws):
    saved = {}

    def people(sheet, count, heading="Staff no"):
        sheet.append([heading, "Basic", "Extra"])
        for i in range(count):
            sheet.append([f"OW{i}", 3000+i, 100+i])

    if case == "bilingual":
        ws.append(["STT", "Mã nhân viên\n(Code)", "Họ và tên (Full name)", "Vị trí\n(Position)",
                   "Type\n/ Loại thanh toán", "Lương hợp đồng (Gross salary)", "Ngày công chuẩn\n(Standard days)"])
        ws.append([1, "OW1", "Demo One", "Packer", "Monthly", 4000, 26])
    elif case.startswith("alias:"):
        people(ws, 2, case.split(":")[1])
    elif case == "export":
        ws.append(["Mã số"] + [f"Amount {j}" for j in range(79)])
        for i in range(100):
            ws.append([f"OW{i}"] + [1000+i+j for j in range(79)])
    elif case.startswith("titles:"):
        for i in range(1, int(case.split(":")[1])):
            ws.append(["CV Anggrek Teknik"])
            ws.merge_cells(f"A{i}:B{i}")
        people(ws, 3)
    elif case in ("legend", "two_blocks", "similar", "side_legend"):
        if case == "two_blocks":
            people(ws, 2)
        for i in range(8):
            ws.append(["Orchid Works"])
        ws.append(["Staff no", "Earnings", None])
        ws.merge_cells("B9:C9")
        ws.append([None, "Salary", "Bonus"])
        for i in range(68):
            ws.append([f"OW{i}", 3100+i, 100+i])
        if case == "legend":
            ws.append([])
            ws.append(["Item", "Amount"])
            ws.append(["Health rate", 0.08])
        elif case == "similar":
            people(ws, 64)
        elif case == "side_legend":
            ws["F9"], ws["G9"], ws["F11"], ws["G11"] = "Item", "Amount", "Health", 0.03
    elif case in ("inflated", "sparse_columns"):
        people(ws, 2)
        ws["XFD1048576"].number_format = "0.00"
        if case == "sparse_columns":
            ws["LM1"], ws["LM2"] = "Bonus", 450
    elif case in ("fallback", "eight_months"):
        for month in range(8):
            tab = ws if not month else book.create_sheet()
            tab.title = f"Month {month+1}"
            tab.append(["No.", "Employee ID", "Full name", "DOB", "Position", "Basic"])
            for i in range(3):
                tab.append([i+1, f"OW{i}", f"Demo {i}", "01/01/1990", "Packer", 3000+month])
    elif case.startswith("totals:"):
        ws.append(["Staff number"] + case.split(":")[1].split("|"))
        ws.append(["OW1", 3000, 150, 2850, 3300])
    elif case == "functions":
        ws.append(["Staff no", "Pay", "Test", "Other"])
        ws.append(["OW1", 123, "=_xludf.IFS(B2>1,1,TRUE,0)", "=_xlfn.IFS(B2>1,1,TRUE,0)"])
        saved.update(C2=1, D2=1)
    elif case in ("empty_pay", "vertical_pay", "annual", "payment"):
        ws.append({"empty_pay": ["Staff no", "Basic", "Net"], "vertical_pay": ["Item", "Amount"],
                   "annual": ["Earnings", "Monthly", "Annual"], "payment": ["Payee account", "Payment amount"]}[case])
        ws.append([None, None, "=B2"] if case == "empty_pay" else ["Example", 123])
    elif case == "real_people":
        ws.append(["Staff number", "Name", "Job", "Department", "Salary"])
        for i, (name, job) in enumerate(zip(["Cong Demo", "Demo Total", "Total", "Demo Four"],
                                           ["Công nhân", "Tổng giám đốc", "Cộng tác viên", "Packer"])):
            ws.append([f"OW{i}", name, job, "Total Rewards", 500+i])
    elif case == "false_people":
        ws.append(["Staff no", "Name", "Basic", "Bonus"])
        ws.append([1, 2, 3, 4])
        ws.append(["I", "Khối văn phòng", "=SUM(C4:C5)", "=SUM(D4:D5)"])
        ws.append(["OW1", "Demo One", 1200, 10])
        ws.append(["OW2", "Demo Two", 1400, 20])
        ws.append(["Sales"])
        ws.append(["OW3", "Demo Three", 1300, 25])
        ws.append(["Sales subtotal", None, 1300, 25])
        ws.append(["Grand Total", None, 3900, 55])
        ws.append(["Headcount", None, 3])
        ws.append(["Exchange rate", None, 2500])
        ws.append(["Health rate", None, 0.1])
        ws.append(["Kế toán trưởng", "Giám đốc"])
        ws.append(["Demo A", "Demo B"])
        saved.update(C3=2600, D3=30)
    elif case == "coincidence":
        ws.append(["Staff no", "Basic", "Extra"])
        for i, value in enumerate((1, 1, 2)):
            ws.append([f"A{i+1}", value*1000, value*50])
    elif case == "context":
        ws.append(["Person", None, "Social insurance", "Phụ cấp", "Bank", "Manager", "Paid by"])
        ws.merge_cells("A1:B1")
        ws.append(["Staff no", "Name", "Employee", "Chức vụ", "Name", "Staff no", "Bank"])
        ws.append(["OW1", "Demo One", 80, 100, "Demo Bank", "OW6", 3500])
        ws.append(["OW2", "Demo Two", 160, 110, "Demo Bank", "OW6", 4000])
    elif case == "side":
        ws.append(["Staff no", "Pay", None, "Staff no", "Pay"])
        ws.append(["A1", 100, None, "B1", 200])
        ws.append(["A2", 300, None, "B2", 400])
    elif case == "duplicate_details":
        ws.append(["Employee name", "Employee #", "Name", "Basic"])
        ws.append(["Demo One", "OW1", "Wrong", 1200])
    elif case == "safe_words":
        ws.append(["NIK", "Tunjangan komunikasi", "Tunjangan teknik", "Lump sum stipend", "Room stipend", "Paid normal hours"])
        ws.append(["OW1", 10, 20, 30, 40, 50])
    elif case == "secrets":
        headers = ["IRD number", "TFN", "NRIC", "PAN", "BSB", "A/C", "Beneficiary a/c", "BPJS No",
                   "Số sổ BHXH", "UAN", "Work permit no", "NIK", "Reference"]
        ws.append(["Staff no"] + headers + ["Check", "Other", "Basic"])
        ws.append(["OW1"] + [str(8765432101+j) for j in range(len(headers))] +
                  ['=IF(B2="8765432101",1,0)', '=IF(C2="8765432102",1,0)' , 1000])
        saved.update(O2=1, P2=1)
    elif case == "sparse":
        ws.append(["Staff no", "Basic", "Bonus", "Extra"])
        for i in range(10):
            ws.append([f"OW{i}", 1000+i, 100 if i < 4 else None, f"=B{i+2}*2" if i < 5 else 99])
            if i < 5:
                saved[f"D{i+2}"] = (1000+i)*2
    elif case == "two_headings":
        ws.append(["Staff no", "Name", "Earnings", "Deductions"])
        ws.append([None, None, "Basic", "Tax", "Loan"])
        ws.append(["OW1", "Demo One", 3000, 200, 50])
    elif case in ("two_nets", "bad_total", "relief"):
        ws.append(["Staff no", "Gross", "Total deductions", "Net", "Net pay" if case=="two_nets" else "Income tax / Deductions"])
        for i in range(4):
            ws.append([f"OW{i}", 1000+i, 100, (800 if case=="bad_total" else 900)+i, 900+i if case=="two_nets" else 40])
    elif case == "addresses":
        book.create_sheet("Att")
        ws.append(["Staff no", "Basic", "External", "Share", "Rows"])
        for i in (2, 3, 4):
            ws.append([f"OW{i}", 3000+i, f"=Att!B{i}", f"=B{i}/SUM(B:B)" if i<4 else "=B4/SUM(B4:B4)", "=SUM(2:2)"])
            saved.update({f"{key}{i}": 1 for key in "CDE"})
    elif case in ("parameters", "missing_fixed"):
        ws.append(["Staff no", "Basic", "Tax", "Other"])
        ws.append([None, "Rate", 0.08])
        for i in (3, 4):
            ws.append([f"OW{i}", 1000, f"=B{i}*C$2", f"=B{i}*$B$7"])
            saved.update({f"C{i}": 80, f"D{i}": 50})
        if case == "parameters":
            ws["A7"], ws["B7"] = "Health rate", 0.05
    elif case == "formula_details":
        book.defined_names.add(DefinedName("SIRATE", attr_text="0.08"))
        ws.append(["Staff no", "Basic", "Extra", "Array", "Tax", "Lookup", "Manual"])
        for i in (2, 3, 4):
            ws.append([f"OW{i}", 5000, f"=B{i} + 1" if i==2 else f"=B{i}+1",
                       ArrayFormula(f"D{i}", f"=B{i}*2"), f"=B{i}*SIRATE",
                       f"=VLOOKUP(B{i},$I$7:$J$9,2,TRUE)", f"=5000/26*{18+i}"])
            saved.update({f"{key}{i}": value for key, value in zip("CDEFG", [5001, 10000, 400, 0.02, 5000/26*(18+i)])})
        for i in range(7, 10):
            ws[f"I{i}"], ws[f"J{i}"] = (i-7)*3000, (i-6)/100
    elif case in ("errors", "empty_result"):
        ws.append(["Staff no", "Pay", "Result"])
        ws.append(["OW1", 2200, "=NA()" if case=="errors" else '=IF(B2>0,"",1)'])
        saved["C2"] = "#N/A" if case=="errors" else ""
    elif case == "shared":
        ws.append(["Staff no", "Base", "Extra", "Sum"])
        for i in range(2, 5):
            ws.append([f"OW{i}", 2000+i, 50, f"=SUM(B{i}:C{i})"])
            saved[f"D{i}"] = 2050+i
    elif case == "linked_amounts":
        ws.append(["Staff no", "Other", "Salary", "Tax"])
        for i in range(2, 4):
            ws.append([f"OW{i}", str(1200000000+i), str(1300000000+i), f"=B{i}*10%"])
            saved[f"D{i}"] = (1200000000+i)*0.1
    elif case == "vertical_one":
        ws.append(["Staff no", "Pay"])
        ws.append(["OW1", 2500])
        ws.append(["Sales", "=SUM(B2:B2)"])
        saved["B3"] = 2500
    elif case == "bad_neighbour":
        people(ws, 2)
        people(book.create_sheet("Log"), 5100)
    elif case == "row_issues":
        ws.append(["Staff no", "Basic", "Hours"])
        ws.append(["OW1", 1900, timedelta(hours=27, minutes=30)])
        ws.append(["OW1", 1600, timedelta(hours=10)])
        ws.append([None, 100])
        ws.row_dimensions[3].hidden = True
        ws["C2"].number_format = ws["C3"].number_format = "[h]:mm"
    elif case == "four_headings":
        for a, b in [("Person", "Pay"), ("Details", "Earnings"), ("Information", "Monthly")]:
            ws.append([a, None, b, None])
            ws.merge_cells(f"A{ws.max_row}:B{ws.max_row}")
            ws.merge_cells(f"C{ws.max_row}:D{ws.max_row}")
        ws.append(["Staff no", "Name", "Basic", "Travel"])
        ws.append(["OW1", "Demo One", 1500, 50])
    elif case == "split_name":
        ws.append(["Employee", 62])
        ws.append(["First name", "Last name", "Basic"])
        ws.append(["Demo", "One", 1700])
    elif case == "partial":
        people(ws, 250)
    else:
        return _second_review(case, book, ws)
    return saved


def make_fit_sample(case, count=40):
    """Invented observations for the independent review and the timed run."""
    rng = Random(3 if case == "round_floor" else 310)
    rows = []
    for i in range(count):
        x = 200 + 190*i/count + 0.01
        if case.startswith("cents"):
            row = {"B": x, "Y": round(float(case.split(":")[1])*x, 2)}
        elif case == "retry":
            row = {"Base": x, "Tax": x*.05, "Bonus": x*.02, "Net": x*.97}
        elif case == "six_days":
            row = {"D": 18+i%6, "Y": 35000*(18+i%6)}
        elif case == "round_floor":
            base = rng.randint(5000000, 40000000)
            rng.randint(18, 23)
            row = {"B": base, "Y": int(.05*max(0, base-11000000)+.5)}
        elif case == "top_band":
            base = 50000000 + (i-387)*100000
            row = {"B": base, "Y": .05*base + .03*max(0, base-50000000)}
        elif case == "dense":
            row = {f"C{j}": rng.randrange(100000, 8000000) for j in range(58)}
            row["Pay"] = row["C1"]+row["C2"]-row["C3"]
            row["Y"] = row["C57"]*.08 + (900 if i >= count-150 else 0)
        elif case == "negative":
            row = {"B": x, "Y": -0.08*x}
        elif case == "zero":
            row = {"B": x, "Y": 0}
        elif case.startswith("round_money:"):
            _, rate, digits, seed = case.split(":")
            x = Random(int(seed)*1000+i).randrange(1700001, 31723001)
            amount = Decimal(str(float(rate)*x)).quantize(Decimal(1).scaleb(-int(digits)), ROUND_HALF_UP)
            row = {"B": x, "Y": float(amount) + (33333 if i%25 == 0 else 0)}
        elif case == "one_off":
            row = {"key": str(i), "L": 3 if i==2 else 0, "Y": 1500000 if i==2 else 0}
        elif case == "grades":
            row = {"key": str(i), "B": 3000+i%2*1000, "Y": 300+i%2*100, "Unrelated": i}
        elif case == "rare_bonus":
            bonus = i*100 if i%25==1 else 0
            row = {"B": x, "Extra": bonus, "Y": x+bonus}
        elif case == "per_day":
            row = {"D": i%23+1, "Y": (i%23+1)*35000}
        elif case == "same_sources":
            row = {"B": x, "Salary": x, "Y": x*0.08}
        elif case in ("minimum", "bands", "pay_days", "two_bases"):
            base, days = rng.randint(1300, 6000), rng.randint(1, 26)
            amount = {"minimum": max(1250, base*0.4),
                      "bands": base*0.1+max(0, base-3500)*0.2,
                      "pay_days": base*days/26, "two_bases": base*0.08+days*135}[case]
            row = {"B": base, "D": days, "Y": amount}
        elif case == "hours":
            row = {"B": i, "Y": i % 3}
        elif case == "small":
            row = {"B": i, "Y": [0.02, 0.05][i%2]}
        elif case == "advance":
            row = {"B": i, "Y": 0 if i < 95 else 500+i}
        elif case == "few":
            row = {"B": x, "Y": max(0, x-220)*0.08}
        elif case == "few_sides":
            row = {"B": x, "Y": max(0, x-208)*0.08}
        elif case == "repeat":
            row = {"B": i%3, "Y": (i%3)*100}
        elif case == "blanks":
            tax = rng.randrange(20, 60)
            ot = None if i%2 else rng.randrange(60, 120)
            row = {"Basic": x, "OT": ot, "T": tax, "Y": x+(ot or 0)-tax}
        elif case == "near":
            row = {"A": x+0.25, "B": x, "Y": x}
        elif case == "small_rate":
            row = {"B": x, "Y": 1.002*x}
        elif case in ("duplicate", "mostly_zero"):
            row = {f"C{j}": x if case == "duplicate" or j == 0 else (j if rng.random()<0.02 else 0)
                   for j in range(59)}
            row["Y"] = x if i%100 < 92 else x+31
        else:
            raise ValueError("Unknown sample.")
        rows.append(row)
    return rows


def make_benchmark():
    """5,000 people, 80 columns including 38 formulas with saved results."""
    book = Workbook(write_only=True)
    ws = book.create_sheet("Month")
    ws.append(["Staff no"] + [f"Amount {j}" for j in range(1, 80)])
    results = {}
    for i in range(2, 5002):
        ws.append([f"OW{i}"] + [i+j for j in range(41)] + [f"=B{i}+C{i}"]*38)
        for j in range(43, 81):
            results[f"{get_column_letter(j)}{i}"] = 2*i+1
    return _file(book, results), "Orchid Works.xlsx"


def _second_review(case, book, ws):
    """Layouts for the correctable reading, with no customer data."""
    saved = {}
    if case == "corrections":
        ws.append(["Orchid Works"])
        ws.append(["Ref", "Person", "Bank acct", "Extra", "Memo", "Unused", "Paid"])
        ws.append(["OW1", "Demo One", 100, 50, "Team A", 456, 150])
        ws.append(["Total", None, 200, 40, "Team B", 999, 240])
        ws.append(["OW3", "Demo Three", 400, 20, "Team C", 777, 420])
    elif case in ("audit", "audit_ok"):
        ws.append(["No.", "Staff no", "Name", "Basic pay", "Tax number"])
        for i in range(1, 9):
            ws.append([i if case=="audit_ok" or i < 8 else 9, f"OW{i}", f"Demo {i}", 100*i, 900000000+i])
        ws.append([])
        ws.append([None, "Grand total", None, 3600 if case=="audit_ok" else 3900])
        ws.append([None, "Tổng số", None, 8 if case=="audit_ok" else 10])
        ws.append([None, "Signed by"])
        ws.append([None, "Demo Signer"])
    elif case == "edge_total":
        ws.append(["No.", "Staff no", "Basic", "Other", "Gross"])
        ws.append([1, "OW1", 1000, 123000000, 123001000])
        ws.append([2, "OW2", 1700, 234000000, 234001700])
        ws.append(["Grand total", None, 2800, 357000000, 357002700])
    elif case == "sequence_only":
        ws.append(["No.", "Staff no", "Basic"])
        ws.append([1, "OW1", 1500])
        ws.append([2, "OW2", 1700])
    elif case == "roman_staff":
        ws.append(["Staff no", "Name", "Pay"])
        ws.append(["I", "Demo One", "=SUM(C3:C4)"])
        ws.append(["OW2", "Demo Two", 400])
        ws.append(["OW3", "Demo Three", 300])
        saved["C2"] = 900
    elif case in ("amount_name", "amount_key"):
        ws.append(["Staff number", "Name", "Basic pay"])
        for i in range(4):
            ws.append([f"OW{i}" if case=="amount_name" else 1500+i, 3450+i if case=="amount_name" else f"Demo {i}", 500+i])
    elif case in ("cpf", "insurance"):
        headings = ["CPF (Employee)", "BHXH / Employee", "SI (Employee)", "Pension (Employee)",
                    "Insurance (Employee)", "CPF\nEmployee", "CPF (Employer)"]
        ws.append(["Staff number", "Name" if case=="insurance" else "Basic"]+headings)
        for i in range(3):
            ws.append([f"OW{i}", f"Demo {i}" if case=="insurance" else 3000+i]+[1000+i+j for j in range(7)])
    elif case == "private_pay":
        ws.append(["Staff no", "Net pay (to bank account)", "Số tiền chuyển tài khoản", "Transfer ke rekening",
                   "PAYE (IRD)", "National insurance", "Passport allowance", "ID card fee", "Tax no. of dependants",
                   "Bank acct", "Calculated"])
        ws.append(["OW1", 1300, 50, 100, 16, 40, 10, 20, 2, 300, "=J2*2"])
        saved["K2"] = 600
    elif case == "more_ids":
        names = ["Số BHXH", "Mã số BHXH", "Số thẻ BHYT", "Số CMT/CMTND", "Số định danh", "TK ngân hàng",
                 "No BPJS", "Nomor BPJS", "KPJ", "No KK", "Bank acct", "FIN", "Tax identification number",
                 "Social insurance number", "Reference", "Other"]
        ws.append(["Staff no", "Basic"] + names)
        for i in range(2):
            ws.append([f"OW{i}", 2000+i]+[str(812345600+j) if i else 812345600+j for j in range(len(names))])
    elif case == "bank_groups":
        ws.append(["Staff details", None, "Bank details", None, "Thông tin ngân hàng", None, "Pay"])
        for span in ("A1:B1", "C1:D1", "E1:F1"):
            ws.merge_cells(span)
        ws.append(["Staff no", "Name", "Number", "Branch", "Số", "Name", "Basic"])
        ws.append(["OW1", "Demo One", 1234, "Office", 5678, "Demo Bank", 3300])
    elif case in ("ytd", "whole_sum", "running"):
        ws.append(["Staff no", "Name", "Basic", "Running"])
        for i in range(2, 7):
            formula = {"ytd": f"=SUM(C$2:C{i})", "whole_sum": "=SUM(C$2:C$6)",
                       "running": f"=D{i-1}+C{i}" if i>2 else "=C2"}[case]
            ws.append([f"OW{i}", f"Demo {i}", 100, formula])
            saved[f"D{i}"] = 500 if case=="whole_sum" else (i-1)*100
    elif case in ("unpaid", "unpaid_last"):
        ws.append(["Name" if case=="unpaid" else "Staff no", "Pay"])
        ws.append(["Demo One", 400])
        ws.append(["Demo Two"])
        if case == "unpaid":
            ws.append(["Total", 400])
    elif case == "numbering":
        ws.append(["Staff no", "Name", "Basic", "Bonus", "Pay"])
        ws.append(["(1)", "(2)", "(3)", "(4)", "(5)"])
        ws.append(["A", "B", "1", "2", "3=1+2"])
        ws.append([1, 2, 3, 5, 6])
        ws.append(["OW1", "Demo One", 1700, 50, 1750])
    elif case == "before_group":
        ws.append(["Name", "Basic", "Extra"])
        ws.append(["Khối văn phòng", 300, 30])
        ws.append(["Demo One", 100, 10])
        ws.append(["Demo Two", 200, 20])
        ws.append(["Shop", "=B3+B4", "=C3+C4"])
        ws.append(["Average", "=AVERAGE(B3:B4)", 15])
        ws.append(["Maximum", 200, 20])
        saved.update(B5=300, C5=30, B6=150)
    elif case in ("side_cost", "side_gross"):
        ws.append(["Staff no", "Net pay", None]+(["Department", "Cost"] if case=="side_cost" else ["Gross pay", "Amount"]))
        ws.append(["OW1", 1234, None, "Shop" if case=="side_cost" else 1600, 500])
        for i in range(2, 6):
            ws.append([f"OW{i}", 1234+i])
    elif case == "pivot":
        ws.append(["Employee", "An", "Binh", "Chi"])
        for name in ("Basic", "Meal", "Tax"):
            ws.append([name, 100, 200, 300])
    elif case.startswith("group2:"):
        ws.append([case.split(":")[1], None, "Orchid Works March", None, None])
        ws.merge_cells("A1:B1")
        ws.merge_cells("C1:E1")
        ws.append(["Staff no", "Name", "Gross", "Deductions", "Net"])
        ws.append(["OW1", "Demo One", 2500, 100, 2400])
    elif case == "company_line":
        ws.append(["Company:", None, "Orchid Works"])
        ws.merge_cells("A1:B1")
        ws.merge_cells("C1:E1")
        ws.append(["Staff no", "Name", "Gross", "Deductions", "Net"])
        ws.append(["OW1", "Demo One", 2500, 100, 2400])
    elif case == "dated_headers":
        ws.append(["Staff no", 1, 2, 31, 2026, date(2026, 1, 1)])
        ws.append(["OW1", 10, 20, 30, 1000, 500])
    elif case in ("date_months", "text_months"):
        dates = [date(2026, 1, 1), date(2026, 2, 1)] if case == "date_months" else ["January", "February"]
        ws.append([None, dates[0], None, dates[1], None])
        ws.merge_cells("B1:C1")
        ws.merge_cells("D1:E1")
        ws.append(["Staff no", "Basic", "Extra", "Basic", "Extra"])
        ws.append(["OW1", 1000, 3, 1500, 5])
    elif case == "fixed_text":
        ws.append(["Period start", date(2026, 3, 1), "Currency", "USD"])
        ws.append(["Staff no", "Basic", "Month", "Amount"])
        ws.append(["OW1", 1000, "=MONTH($B$1)", '=IF($D$1="USD",B3,0)'])
        saved.update(C3=3, D3=1000)
    elif case == "ids_and_masks":
        ws.append(["ID", "Full name (as in passport)", "Basic", "Extra", "Department", "Tax number"])
        for i in (2, 3):
            ws.append([i+9, f"Demo {i}", 3000, f"=C{i}*1+8", "Packing" if i==2 else None, 1 if i==2 else 8])
            ws[f"A{i}"].number_format = '"NV"0000'
            saved[f"D{i}"] = 3008
        ws.merge_cells("E2:E3")
    elif case == "named_bank":
        ws.append(["Name", "Payee account", "Payment amount"])
        ws.append(["Demo One", 53462, 800])
    elif case in ("hidden_tab", "broken_tab", "damaged_xml"):
        for i in range(2 if case=="hidden_tab" else 8):
            sh = ws if not i else book.create_sheet(f"Sheet {i}")
            if case=="hidden_tab" and i:
                sh.sheet_state = "hidden"
            sh.append(["Staff no", "Pay"])
            for j in range(i+2):
                sh.append([f"OW{j}", 1000+j])
    elif case == "few_errors":
        ws.append(["Staff no", "Pay", "Extra"])
        for i in range(2, 32):
            ws.append([f"OW{i}", 4000, "=NA()" if i < 14 else 100])
            if i < 14:
                saved[f"C{i}"] = "#DIV/0!" if i%2 else "#N/A"
    elif case == "exchange":
        ws.append(["Exchange rate", 25000])
        ws.append(["Staff no", "USD", "VND", "Lookup"])
        ws.append(["OW1", 400, "=B3*$B$1", "=IFERROR(VLOOKUP(B3,Rates!$A$2:$B$3,2,TRUE),0)"])
        book.create_sheet("Rates").append(["Threshold", "Rate"])
        saved.update(C3=10000000, D3=0)
    elif case == "protected":
        ws.append(["STAFF NO:", "FULL NAME (*)", "BHXH 8%", "Salary", "Deductions", "Gross", "Net"])
        for i in range(2, 6):
            ws.append([f"00{i}", "Demo", "8%", 1000+i, -50, 1000+i, 950+i])
        ws.protection.sheet = True
        ws.auto_filter.ref = "A1:G5"
        ws.row_dimensions[4].hidden = True
    elif case == "formula_heading":
        ws.append(["Staff no", '="Basic"', "Bonus"])
        ws.append(["OW1", 1000, 100])
        saved["B1"] = "Basic"
    elif case == "wide_ok":
        ws.append(["Staff no"]+[f"Amount {i}" for i in range(299)])
        ws.append(["OW1"]+list(range(299)))
    else:
        return _third_review(case, book, ws)
    return saved


def _third_review(case, book, ws):
    """Invented edge cases for row decisions, self-checks and private data."""
    saved = {}
    header = ["Staff no", "Name", "Basic", "Bonus"]
    people = [[f"E{i}", f"Test {i}", 900+i*100, i*10] for i in range(1, 7)]
    a, b, c, d = people[:4]
    if case.startswith("line:"):
        label = case.partition(":")[2]
        ws.append(header)
        if label == "numbers":
            ws.append(["(a)", "(b)", "(1)", "(2)"])
        elif label == "OPS":
            ws.append(["OPS", None, 2100, 30])
        elif label == "Marketing":
            ws.append([None, label, 2100.01, 30])
        ws.append(a)
        ws.append(b)
        if label == "Marketing":
            ws.append([None, "Finance", 2500, 70])
            ws.append(c)
            ws.append(d)
        elif label not in ("numbers", "OPS"):
            ws.append([None, label, -50 if label=="Adjustment" else 3300 if label=="Totals" else 2100.01, 30])
    elif case == "accented":
        ws.append(["STT", "Họ và tên", "Lương cơ bản", "Phụ cấp"])
        for i, name in enumerate(["Trần Văn Nam", "Nguyễn Hoàng Phong", "Lê Thị Hồng", "Phạm Minh Khôi", "Đỗ Quang"]):
            ws.append([i+1, name, 5000000, 500000])
    elif case == "money_strings":
        ws.append(header)
        for i, amount in enumerate(["S$ 1,200", "SGD 1,200.00", "RM 950.00", "1.200.000đ", "2.000.000 VNĐ",
                                    "500-", "−500", "1,20,000"]):
            ws.append([f"E{i}", "Demo", 900, amount])
    elif case == "marks":
        ws.append(header+["Overtime"])
        ws.append(["E1", "Test One", "950.000", "3.750", "7:30"])
        ws.append(["E2", "Test Two", "850.000", "2.250", "1:45"])
    elif case == "personal":
        ws.append(header+["Acct", "EPF No", "KWSP No", "SOCSO No", "KiwiSaver no", "Phone", "Mobile",
                          "Year of birth", "Email", "Address", "Date of birth", "Reference"])
        ws.append(a+[73519260]*6+["0912 345 670", 1984, "ann@orchid.test", "Lane 27", date(1984, 1, 1), "073519"])
    elif case.startswith("sensitive:"):
        ws.append([None]*4+[case.partition(":")[2], None])
        ws.merge_cells("E1:F1")
        ws.append(header+["Number", "Branch"])
        ws.append(a+[73519260, "Office"])
    elif case == "literals":
        ws.append(["Rate", "demo@orchid.test", "Account number", 7351926021])
        ws.append(header+["Fee", "Extra", "Other"])
        ws.append(a+['=IF(A3="ann@orchid.test",1,0)', '=IF(C3="7351926021",1,0)', '=IF($B$1=$D$1,1,0)'])
        saved.update(E3=0, F3=0, G3=0)
    elif case == "other_rates":
        params = book.create_sheet("Params")
        params.append(["Rate", .1, "Email", "demo@orchid.test", "Acct", 73519260])
        book.defined_names.add(DefinedName("MyRate", attr_text="'Params'!$B$1"))
        ws.append(header+["Contribution", "Named", "Other", "Missing", "Private", "Varies"])
        for i, person in enumerate(people, 2):
            ws.append(person+[f"=C{i}*Params!$B$1", f"=C{i}*MyRate", "='[Old.xlsx]Rates'!$C$2",
                              "=Params!$Z$3", "=IF(Params!$D$1=Params!$F$1,1,0)", f"=C{i}*{.15 if i==5 else .1}"])
            saved.update({f"{k}{i}": 100 for k in "EFGHIJ"})
    elif case.startswith("check:"):
        test = case.partition(":")[2]
        ws.append(header+["Gross", "PAYE & Deductions", test if test not in
                          ("unpaid", "units", "four", "reimburse", "cents") else "Net"])
        if test == "units":
            ws.append([None, None]+["VND"]*5)
        for i in range(100 if test=="four" else 6):
            extra = 5000 if test=="four" and i<4 else 40 if test=="reimburse" else 0
            amounts = [10.25, 1, 9.75] if test=="cents" else [3000+i, 200, 2800+i+extra]
            ws.append([f"E{i}", f"Demo {i}"]+([] if i==1 and test=="unpaid" else [2000, 3]+amounts))
    elif case.startswith("job:"):
        ws.append(header+[case.partition(":")[2]])
        ws.append(a+[300])
        ws.append(b+[350])
    elif case in ("compete", "close_months", "twelve"):
        for k in range(12 if case=="twelve" else 2):
            sh = book.create_sheet(f"Month {k}") if k else ws
            sh.append(header+["Gross", "Deductions", "Net"])
            for i in range(800 if case=="twelve" else 6):
                sh.append([f"E{i}", f"Demo {i}", 1000+i, 40, 1040+i, 200, 840+i])
        if case=="compete":
            for title, headings, n in (("Attendance", [f"D{i}" for i in range(31)], 6), ("Staff list", ["Level"], 100)):
                sh = book.create_sheet(title)
                sh.append(header[:2]+headings)
                for i in range(n):
                    sh.append([f"E{i}", f"Demo {i}"]+[8]*len(headings))
    elif case.startswith("names:"):
        names = case.partition(":")[2].split("|")
        ws.append(names+["Basic"])
        ws.append((["E1", "Trần", "Lan"] if len(names)==3 else ["E1", "Demo One"])+[2100])
    elif case in ("stray", "dept_only", "company", "rates", "many_gaps", "small_gap", "repeat_head", "adjoining"):
        extra = {"rates": ["Average", "Days", "Rate", "Daily rate", "Exchange rate"],
                 "adjoining": ["Item", "Rate"]}.get(case, [])
        ws.append(header+extra)
        ws.append(a+([20]*5 if case=="rates" else ["Pension", .08] if case=="adjoining" else []))
        ws.append(b+([21]*5 if case=="rates" else []))
        if case=="stray":
            ws["B1048000"] = "end"
        elif case=="repeat_head":
            ws.append(header)
            ws.append(c)
            ws.append(d)
        elif case=="adjoining":
            ws.append(c)
            ws.append(d)
        elif case=="many_gaps":
            ws.append(["Total", None, 1100.33, 20.22])
        elif case=="small_gap":
            ws.append(["Total", None, 2100, 30.50])
        else:
            ws.append(["Total", None, 2100, 30]+[21]*len(extra))
            if case=="company":
                ws.append(["Total company cost", None, 2500, 500])
            if case=="dept_only":
                ws.append(c)
                ws.append(d)
                ws.append(["Total", None, 2500, 70])
    elif case == "restarts":
        ws.append(["No", "Name", "Pay"])
        for i in range(6):
            ws.append([1+i%3, f"Demo {i}", 300+i])
    elif case == "centred":
        ws.append(["Staff no", "Name", None, "Earnings", None, "Deductions"])
        ws.append([None, None, "Basic", "Bonus", "CPF", "Tax"])
        ws.append(a+[30, 50])
    else:
        return _fourth_review(case, book, ws)
    return saved


def _fourth_review(case, book, ws):
    """Verification layouts, including ordinary files that need no review."""
    header = ["Staff no", "Name", "Basic", "Bonus"]
    people = [[f"E{i}", name, 900+100*i, i*10] for i,name in enumerate(("An","Bo","Cy","Di"), 1)]
    saved = {}
    if case.startswith("ordinary:"):
        mode = case.split(":")[1]
        if mode in ("Rates", "Notes"):
            other = book.create_sheet(mode)
            other.append(["Threshold", "Rate"] if mode=="Rates" else ["Prepared for internal review"])
            other.append([30000000, .1] if mode=="Rates" else ["Check next month"])
        ws.append(header+([mode] if mode in ("Phone allowance", "Gross pay", "Allowance") else []))
        for i,row in enumerate(people):
            amounts = {"Phone allowance": [100+i], "Gross pay": [row[2]+row[3]], "Allowance": [11000000]}
            if mode=="rounded":
                row[2] += .33
                row[3] += .11
            if mode=="currency":
                row[2] = "PHP 1,250.50"
            if mode=="threshold":
                row[3] = f"=MAX(0,C{i+2}-11000000)*5%"
                saved[f"D{i+2}"] = 0
            ws.append(row+amounts.get(mode, []))
        if mode=="rounded":
            ws.append([None, "Total", 4601, 100])
        if mode=="signature":
            ws.append(["Prepared by", "Reviewer"])
        if mode=="blank_total":
            ws.append([None, None, 4600, 100])
    elif case in ("blank_total_month", "blank_total_names", "row_failure"):
        start = 1 if case=="blank_total_names" else 0
        ws.append(header[start:])
        for row in people:
            ws.append(row[start:])
        ws.append([None, None, 4600, 100][start:])
        if case=="blank_total_month":
            other = book.create_sheet("February")
            other.append(header)
            for row in people[:3]:
                other.append(row)
    elif case=="limits":
        ws.append(["From", "Rate", "Cap", 46800000, "Phone", 78123901])
        ws.append([0, .05])
        ws.append([10000000, .1])
        ws.append([30000000, .15])
        ws.append(header+["SI", "Tax", "Score", "Compare", "Private"])
        ws.append(people[0]+["=MIN(C6,$D$1)*8%", "=MAX(0,C6-11000000)*5%",
                             "=C6*VLOOKUP(C6,$A$2:$B$4,2)", "=IF(C6>=11000000,ROUND(C6/100000000,2),0)",
                             "=IF($F$1>0,1,0)"])
        saved.update(E6=80, F6=0, G6=50, H6=0, I6=1)
    elif case=="quoted_codes":
        ws.append(header+["Result"])
        for i, code in enumerate(["0912.345.678", "0912 345-678", "P123456", "AB654321", "1234567", "a@orchid.test"], 2):
            ws.append([f"E{i}", "Demo", 200, 5, f'=IF(B{i}="{code}",1,0)'])
            saved[f"E{i}"] = 0
    elif case=="surname_headings":
        ws.append(["Staff no", "First name", "Last name", "Basic", "Bonus"])
        for i, name in enumerate(["Lee", "Ma", "Hồ", "Mã", "Ho"]):
            ws.append([f"E{i}", f"Test {i}", name, 1000+i, 20])
        ws.append(["Total", None, None, 5010, 100])
    elif case.startswith("person:"):
        _, mode, name = case.split(":")
        ws.append([{"sequence":"No", "staff":"Staff no"}.get(mode), "Name", "Pay", "Bonus"])
        for i, n in enumerate(["An Le", name, "Cy Le"], 1):
            key = i if mode=="sequence" else f"S{i}" if mode=="staff" and i!=2 else None
            ws.append([key, n, 1300 if i==2 else 1200, 20])
    elif case in ("coinciding_names", "coded_group", "half_paid", "one_equal"):
        if case=="coinciding_names":
            ws.append(["Name", "Basic", "Bonus", "Allowance"])
            for i,n in enumerate(("An", "Bo", "Cam", "Di")):
                ws.append([n, (1000, 1000, 2000, 1000)[i], 20, 50])
        else:
            ws.append(header)
            if case=="coded_group":
                ws.append(["D01", "Marketing", 2100, 30])
            if case=="half_paid":
                ws.append(["E0", "Demo", 2100, 30])
            ws.append(people[0])
            ws.append(people[1])
            if case=="one_equal":
                ws.append(["E3", "Cy", 1100, 20])
    elif case in ("bank_copy", "full_copy"):
        ws.title = "Bank"
        other = book.create_sheet("Payroll")
        heads = header[:3]+["Gross", "Deductions", "Net pay"]
        other.append(heads)
        ws.append(heads if case=="full_copy" else heads[:2]+["Net pay"])
        for i in range(2, 42):
            row = [f"E{i}", f"Demo {i}", 3000, 3100+i, 200, 2900+i]
            other.append(row)
            letters = "CDEF" if case=="full_copy" else "F"
            ws.append(row[:2]+[f"=Payroll!{k}{i}" for k in letters])
            for j,k in enumerate(letters,3):
                saved[f"{get_column_letter(j)}{i}"] = row[ord(k)-65]
    elif case.startswith("cash:"):
        ws.append(header[:3]+[case.partition(":")[2]])
        currencies = ["PHP", "MYR", "THB", "AUD", "A$", "US$", "HK$", "Rs", "₱", "฿", "XZY", "ABCD"]
        amounts = [f"{c} 1,250.50" for c in currencies]+["1,250.50 đồng", "(SGD 500)", "–500", "400 HK$"]
        for i, amount in enumerate(amounts):
            ws.append([f"E{i}", "Demo", 1000, amount])
    elif case=="force_numbers":
        ws.append(header[:3]+["Position"])
        for i,v in enumerate(["bad", "PHP 1,250.50", "?", "none", "–", "12x34"]):
            ws.append([f"E{i}", "Demo", 1000, v])
    elif case=="number_words":
        words = ["CPF No", "EPF Member No", "PF No", "IC No", "Mã BHXH", "BHXH No", "Tax file no.",
                 "SĐT", "Điện thoại", "Tel", "Contact no", "No HP", "WhatsApp", "Năm sinh", "Birth year",
                 "Voucher #", "Nomor plan", "Scheme ID", "Số hợp đồng"]
        ws.append(header+words)
        for i,p in enumerate(people):
            ws.append(p+[1980+i if "year" in w.lower() or "sinh" in w else 7351926+i for w in words])
    elif case.startswith("merged_id:"):
        ws.append([None]*4+[case.partition(":")[2], None])
        ws.merge_cells("E1:F1")
        ws.append(header+["Number", "Office"])
        for i,p in enumerate(people):
            ws.append(p+[73519260+i, "Main"])
    elif case=="id_evidence":
        ws.append(header+["Scheme No", "Group ID", "Shift #", "Tax", "Insurance", "BHXH", "Calculated"])
        for i,p in enumerate(people, 2):
            ws.append(p+[200+i, 300+i, 200, 400, 500, 600, f"=E{i}*2"])
            saved[f"K{i}"] = (200+i)*2
        ws.append(["Total", None, 4600, 100, None, 1214])
    elif case.startswith("parts:"):
        parts = case.partition(":")[2].split("|")
        ws.append(["Staff no"]+parts+["Basic"])
        ws.append(["E1"]+(["Trần", "Văn", "Lan"] if len(parts)==3 else ["Trần Văn", "Lan"])+[3000])
    elif case in ("linked", "misaligned", "private_link", "linked_ten"):
        if case == "linked_ten":
            people = [[f"E{i}", f"Person {i}", 2000+i, 300+i] for i in range(10)]
        source = book.create_sheet("Work hours")
        source.append(["Staff no", "Phone" if case=="private_link" else "Hours"])
        ws.append(header+["Hours", "Amount"])
        for i,p in enumerate(people, 2):
            source.append(["X1" if case=="misaligned" and i==3 else p[0], 73519260+i if case=="private_link" else 150+i])
            ws.append(p+[f"='Work hours'!B{i}", f"=C{i}*'Work hours'!B{i}"])
            saved[f"E{i}"], saved[f"F{i}"] = (73519260+i if case=="private_link" else 150+i), p[2]*(150+i)
    elif case=="dashes":
        ws.append(header[:3]+["Chức vụ"])
        for i,v in enumerate([2000, 3000, "-", "–", "-", "-"]):
            ws.append([f"E{i}", "Demo", 1000, v])
    elif case.startswith("units:"):
        ws.append(header[:2]+["Gross", "Deductions", "Net pay"])
        ws.append([None, None]+(["Rp", "THB", "MYR"] if case=="units:mixed" else [case.partition(":")[2]]*3))
        ws.append(["E1", "An", 1000, 50, 950])
    elif case=="missing_net":
        ws.append(header[:2]+["Gross", "Deductions"])
        ws.append(["E1", "An", 1000, 50])
    elif case=="mixed_signs":
        ws.append(["Name", "Adjustment"])
        rng = Random(2)
        for i in range(5000):
            name = "N"+"".join(chr(97+int(d)) for d in str(i))
            ws.append([name, rng.randint(-9000, 9000)])
    else:
        raise ValueError("Unknown sample.")
    return saved
