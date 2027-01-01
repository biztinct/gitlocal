"""Read a pay table locally, without a database or formula execution.

read_pay_file(data, filename, sheet=None, *, corrections=None, seconds=45)
returns a JSON-friendly dictionary. All rows are 1-based and columns are Excel
letters, including for CSV. CSV must be UTF-8 without zero bytes. Linked input keys
also include their source sheet.
No file, choice or state is kept between calls.

State and access
----------------
state is "read" (warnings may need review), "problems" (do not build or
replay, even when partial rows are returned), or "not_read" (unsupported).
problems and warnings are lists of English sentences. Warnings never block a
reading. Top-level warnings group similar issues into one message with a count
and an example (largest gap for totals). review.warnings lists the individual
notices. They can contain sheet names, labels and totals, never a person’s pay. Only problems and
counts are suitable for ordinary contacts. Keep everything else private.
On failure without a table, review and corrections are empty dictionaries.
An unexpected row error returns state "problems" with the headings, columns,
completed people and exclusions so far. The failed row is marked "could not
read" and unprocessed rows "not checked" in review.excluded_rows.

Choosing a sheet and correcting it
----------------------------------
candidates lists {sheet, people, number_columns, score, hidden} in workbook
order. score is people * number_columns, including resolved inputs. Selection
prefers visible originals over direct copies, then more recognised totals,
pay headings and the number of people times the number of non-detail columns
(with pay headings counted twice). A row failure takes priority so the caller
can correct it. With sheet set, only that sheet is a candidate. Its formulas
can still use other sheets. To correct a reading, pass the same sheet and the
COMPLETE corrections dictionary. There is no patch history. Without sheet,
each candidate is read once with the supplied choices and ranked as corrected.

All correction fields are optional. Example (JSON)::

    {"heading_rows": [4, 5], "key_column": "A", "name_column": "B",
     "decimal_mark": ",",
     "columns": {"C": {"use": "pay", "label": "Basic pay", "decimal_mark": "."},
                 "D": {"use": "detail"}, "E": {"use": "private"},
                 "F": {"use": "leave_out"},
                 "J": {"use": "pay", "number_format": "hours"},
                 "K": {"use": "detail", "show_private": true}},
     "rows": {"8": {"person": true}, "9": {"person": false}},
     "totals": {"gross": "G", "deductions": null, "net": "I"}}

heading_rows selects one to four filled rows in increasing order. key_column
and name_column select distinct detail columns. name_column accepts a single
letter or a nonempty list of distinct letters, e.g. ["B", "D", "C"]. Join
the nonblank parts in that order with spaces. Each columns entry accepts
use (one of the four uses above), a nonblank label with use, decimal_mark,
number_format and show_private. decimal_mark ("." or ",") sets the decimal
separator for ambiguous text such as 950.000. A column overrides the file.
Unambiguous grouping and decimal separators are detected from the value.
number_format "number" forces numeric reading even under a detail heading.
"hours" also converts signed h:mm text to decimal hours (7:30 becomes 7.5).
"percentage" marks a rate. Numeric cells keep their stored value. Text such as 8% becomes 0.08.
All three formats imply use "pay". Currency words or signs of up to four
characters at either end are allowed. Blanks and dashes give no amount. To use a private column as pay, detail, key,
name or total, set show_private to true on that column as well. This emits
a warning. False or absent gives a problem if the choice would reveal it.
show_private by itself never changes a column's use.
Each rows entry requires a boolean person flag and an existing row below
the headings. A choice can include a row beyond a long blank gap.
A person needs a key or name. totals accepts gross, deductions, net and
employer_cost. Use a numeric column or null to clear a role and prevent
inference. Contradictory, unknown or impossible choices give a problem.
Explicit totals survive arithmetic warnings. The reading echoes them in
corrections with uppercase letters and string row keys. corrected is true
on the reading and review when choices were supplied, and on affected columns,
included rows and excluded rows. Use corrections.heading_rows and
corrections.totals to distinguish explicit heading and total choices.

Reading
-------
sheet, heading_rows, people (count), counts (kind to count), columns (used
and private columns), rows [{row, key, details, values, corrected?}] and
unassigned [{row, values}] for amounts without a key. details maps staff,
name, first, middle, last, job, department or a chosen detail letter to strings.
values maps column keys to numbers. Missing/error cells are absent, never zero.
totals maps chosen, uniquely named or inferred roles to letters, even when
net arithmetic differs. total_candidates maps roles to lists of possible
letters. Duplicate headings need a choice or a unique arithmetic match.

Each column has column, label, hidden and kind. A numeric column may
also have number_format (percentage or hours) from a strict majority of numeric person cells, or an explicit hours or percentage correction. detail/private have identity.
Private values are omitted. Pay kinds are typed, same (value), formula, mixed,
text, empty or unchecked on timeout. filled counts occupied person cells.
For date-only columns, months maps person row numbers to YYYY-MM. Dates
never enter the numeric values used by the draft or the comparison.
Formula metadata includes formula (original Excel, private literals masked),
formula_row, relative (=B+C, B[-1] for previous row, FIXED_B2 for B$2,
COLUMNS(B:B) and ROWS(2:2) for entire ranges), shape_count, different_rows,
typed_rows, formula_rows (rows using the main shape), functions, fixed {token: {cell, label, value, sheet?}}, names
{name: target} and ranges {local address: matrix}. Fixed dates use ISO text.
A fixed cell on another sheet has a sheet field and a sheet-qualified token
(e.g. Params!FIXED_B1). Private or missing values are null. External files
are never opened. Unavailable outside references warn. A missing local fixed
value blocks replay. different_rows lists rows outside the main formula shape.
Numeric constants and bracket amounts keep all digits. Quoted email addresses,
digit strings and passport-like codes are masked, as are private fixed cells.

A formula column may have inputs, a list of same-row source keys such as
"Work hours!B". Each resolved key adds one column {column: key, label,
kind: "typed", hidden, filled, source_sheet, source_column} and entries
in rows[].values using that key. Use the source sheet and Excel column
separately when quoting references. Source row numbers must match. Where
both sheets have comparable staff numbers or names, these must agree too.
Missing, private and misaligned inputs warn and have no value for affected
rows. The saved local formula result is separate. Linked inputs are read-only
and cannot be selected as correction letters.

Review
------
review contains heading_rows, key_column, name_column (null if absent),
corrected, and these lists:
* columns [{column, label, hidden, use, kind, reason, identity?, total?,
  possible_total?, original_label?, corrected?, different_rows?, source_sheet?,
  source_column?, filled?}] includes leave_out columns and linked inputs.
  name_column is a letter or ordered list for split names (a supplied list
  stays a list). Automatic names use sheet order, family first for Vietnamese
  headings. details.name holds the joined name. When no staff key is available
  key_column points to the first name field and rows[].key is the joined name.
* excluded_rows [{row, reason, corrected?, end_row?}] accounts for rows after
  the headings through the last filled row. Blank runs use inclusive end_row.
  The table stops at 1,000 consecutive blank rows and warns about the next cell.
* row_labels maps excluded row numbers (strings) to a short preview from
  staff and name columns only, when present. Never show this to contacts.
* first_people and last_people contain up to three {row, key, name} each.
* file_totals maps pay column letters to {rows, value} for the selected
  total or combined department totals, including totals that agree. A
  single contributor's amount is excluded from totals and cross_foot.
* cross_foot lists differences as {row, column, sheet_total, people_total,
  rows?}. For combined department totals rows lists all sources and row is
  the last. Compare within 1 for whole money or 0.01 otherwise, allowing
  0.001% of the total and half a unit per person for whole sheet totals.
* net_differences lists {row, column} where gross less the absolute
  deduction differs from net. People missing any of these amounts are skipped.
* headcounts lists {row, source, expected, people} for mismatches, where
  source is sequence or headcount. Restarting sequences are skipped.
* warnings contains the ungrouped, distinct notices, including column and row
  details. See cross_foot and net_differences for individual arithmetic gaps.
* number_errors lists every failed person cell address for number_format
  "number", excluding blanks and dashes. The warning shows up to five.
* error_cells lists at most ten cell addresses. error_count is the full count.
"""
import csv
import math
import re
import unicodedata
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from datetime import date, datetime, timedelta, time
from functools import lru_cache
from io import BytesIO, StringIO
from itertools import product
from time import monotonic
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import load_workbook
from openpyxl.formula import Tokenizer
from openpyxl.xml.functions import iterparse
from openpyxl.utils import column_index_from_string, get_column_letter, range_boundaries


_SAVE = "Open this file in Excel, save it, and upload it again."
_KEY = "We could not find a pay table. Add a Staff number or Name heading above the people."
_TWO = "We found more than one table on this sheet. Check the table or put each table on its own sheet."
_WIDE = "Use no more than 300 columns on each sheet."
_SEPARATE = "Split this file into smaller files and try again."
_EMPTY = {"sheet": None, "people": 0}


class _Problem(Exception):
    """Only constant, safe messages may reach the caller."""


def _normal(value):
    text = unicodedata.normalize("NFKD", str(value).casefold().replace("đ", "d"))
    return "".join(c for c in text if c.isalnum())


_ALIASES = {
    "staff": "mã|ee id|worker id|code|mã số|staff|staff number|staff no|staff code|staff id|staff id no|staff id number|employee id number|employee id no|employee no|employee number|employee id|employee code|emp id|emp no|emp code|personnel number|badge|badge number|mã nhân viên|mã nv|mã số nhân viên|mã cnv|msnv|mã số nv|nomor karyawan|no karyawan|kode karyawan|id karyawan|nomor pegawai|no pegawai|id pegawai|kode pegawai|nip",
    "name": "tên nv|ee name|emp name|name of employee|name of the employee|full name (english)|name|full name|employee|employee name|employee full name|staff name|person name|họ và tên|họ tên|tên nhân viên|họ tên nhân viên|nama|nama lengkap|nama karyawan|nama pegawai",
    "department": "department|department name|dept|division|phòng ban|bộ phận|phòng|departemen|divisi|bagian",
    "job": "job|job title|position|title|chức danh|chức vụ|vị trí|jabatan|posisi",
    "gross": "lương gross|total income|gross|gross pay|gross salary|gross wages|gross income|gross earnings|total gross pay|total earnings|total gross|tổng thu nhập|lương gộp|tổng lương|gaji kotor|gaji bruto|penghasilan bruto|total pendapatan",
    "deductions": "paye & deductions|deductions|total deductions|total deduction|deductions total|total withheld|tổng khấu trừ|tổng các khoản khấu trừ|các khoản khấu trừ|tổng giảm trừ|tổng trừ|total potongan|total pemotongan|jumlah potongan|potongan",
    "net": "net wages|net payable|lương thực lĩnh|còn lại|thực lĩnh|net|net salary|net pay|net income|take home|take home pay|thực nhận|lương thực nhận|tổng thực nhận|lương ròng|gaji bersih|gaji diterima",
    "employer_cost": "tổng chi phí|total cost|employer cost|total employer cost|cost to company|company cost|chi phí công ty|chi phí người sử dụng lao động|tổng chi phí công ty|biaya perusahaan|biaya pemberi kerja|total biaya perusahaan",
}
_ROLES = {_normal(item): key for key, words in _ALIASES.items() for item in words.split("|")}
_NAME_PARTS = {"first", "middle", "last"}
_DETAILS = {"staff", "name", "department", "job"} | _NAME_PARTS
_ROLES.update(hovatendem="last", hodem="last", holot="last", tendem="middle", tenlot="middle",
              middlename="middle", middlenames="middle", givennames="first")
_PRIVATE = {"bank", "tax_id", "id", "personal"}
_ROLES.update(ho="last", ten="first", givenname="first", familyname="last", surname="last", id="id_key", firstname="first", lastname="last", nik="nik", stt="sequence", tt="sequence", no="sequence")
_KEYS = {"staff", "name", "nik", "id_key"} | _NAME_PARTS
_NEUTRAL = {"person", "details", "thongtin", "thongtinnhanvien", "personaldetails", "people",
            "employee", "employeedetails", "personalinformation", "information", "data", "datapegawai",
            "datakaryawan", "employeeinformation", "personnel", "payroll", "pay", "totals", "summary"}
_SECRET = {
    "personal": r"sdt|dien thoai|tel|contact|no hp|whatsapp|nam sinh|birth year|e ?mail|address|date of birth|birth date|dob|year of birth|phone|mobile|telephone|epf (?:no|number)|kwsp (?:no|number)|socso (?:no|number)|kiwisaver (?:no|number)",
    "bank": r"acct|tk ngan hang|bank (?:account|a c|acc|acct|no|number)|account (?:no|number)|acct no|acc no|a c|so tai khoan|tai khoan|so tk|stk|rekening|no rek|iban|swift|bsb|beneficiary account|payee account",
    "tax_id": r"tax (?:id|identification number|file number|registration|number|no|code)|taxpayer|ma so thue|mst|npwp|nomor pokok wajib pajak|tin|ird|tfn|pan",
    "id": r"(?:ma )?so bhxh|so the bhyt|so cmt|cmtnd|so dinh danh|(?:no|nomor) bpjs|kpj|no kk|fin|social insurance number|national (?:id|insurance)|identity|id (?:card|number|no)|personal id|citizen id|passport|social security number|cccd|cmnd|can cuoc|chung minh|ho chieu|ktp|identitas|aadhaar|ssn|citizen number|nomor induk kependudukan|nric|bpjs (?:no|number)|so so bhxh|uan|work permit (?:no|number)|paspor",
}
_SECRET = {key: re.compile(r"\b(?:" + pattern + r")\b") for key, pattern in _SECRET.items()}
_PAY_WORD = re.compile(r"\b(?:pay|basic|gross|net|salary|bonus|fee|allowance|deductions?|paye|insurance|chuyen|luong|phi|tunjangan|potongan|transfer|gaji|earnings|income|wages|stipend|pension|cpf|bhxh|tax|meal|overtime|travel|commission)\b")
_CHANGING = re.compile(r"\b(?:manager|supervisor|bank|ngan hang|insurance|allowances?|phu cap|income tax|paid by|tunjangan|pension|cpf|bhxh|deductions?|earnings)\b")
_PIVOT = "The people are across the top of this sheet. We need one row for each person."
_TOTAL = re.compile(r"^(?:(?:grand |sub ?|department )?totals?|tong(?: cong| ket)?|cong|jumlah|sum|รวม|all)\b|^.+\b(?:sub ?)?totals?$")
_HEADCOUNT = re.compile(r"^(?:headcount|number of employees|tong so(?: nhan vien)?)\s*:?\s*(\d+)?$")
_GROUP = re.compile(r"\b(?:khối|department|dept|team|group|phòng|division|divisi|departemen|section)\b", re.I)
_SIGN = re.compile(r"^(?:prepared by|approved by|checked by|authori[sz]ed by|signed by|signature|nguoi lap|nguoi duyet|ke toan truong|ky ten|dibuat oleh|disetujui oleh|tanda tangan)\b")
_SUM = re.compile(r"^=\s*(?:SUM|SUBTOTAL)\(\s*(?:\d+[,;]\s*)?\$?([A-Z]+)\$?(\d+):\$?\1\$?(\d+)\s*\)$", re.I)
_TIME = "This file took too long to read. The result may be incomplete. " + _SEPARATE
_NO_PEOPLE = "This file has headings but no people yet. Upload a month that was paid."
_ONE = "This looks like the pay of one person. We need a table with one row for each person."
_BANK = "This looks like a bank payment file. We need the pay table it was made from."


def _words(v):
    text = unicodedata.normalize("NFKD", str(v).casefold().replace("đ", "d"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split()).strip(" :.-")


def _parts(label):
    label = re.sub(r"\bA/C\b", "A C", label, flags=re.I)
    return [v.strip() for v in re.split(r"[()\[\]/\n]", label) if v.strip()]


def _pay_hint(label):
    words = _words(label)
    # A number heading takes precedence over the word insurance or tax.
    if re.search(r"\b(?:tax (?:id|number|file|code|identification)|social insurance number|(?:ma )?so (?:so )?bhxh|tax no$)\b", words):
        return False
    return bool(_PAY_WORD.search(words))


def _pay_item(value):
    words = _words(value)
    return bool(_PAY_WORD.fullmatch(words) or _ROLES.get(_normal(value)) in _ROLES_TOTAL or
                re.fullmatch(r"(?:basic|base|overtime|holiday|net|gross) (?:salary|pay)|"
                             r"(?:meal|travel|food|housing|phone) allowance|income tax", words))


def _role(labels):
    while len(labels) > 1 and _normal(labels[-1]) in {"vnd", "usd", "sgd", "rm", "idr", "dong", "đ"}:
        labels = labels[:-1]
    leaf = labels[-1]
    parts = _parts(leaf)
    parents = " ".join(_words(v) for v in labels[:-1])
    if len(parts) > 1 and _normal(parts[0]) in ("manager", "bank", "incometax", "paidby",
                                                 "socialinsurance", "phucap"):
        return _role(labels[:-1] + parts)
    if (_normal(leaf) in ("number", "no", "so", "id") and
            re.search(r"\b(?:payment details|banking information|chuyen khoan|rekening|cccd|insurance|bhxh|tax)\b", parents)):
        return "personal"
    if re.search(r"\b(?:bank|ngan hang)\b", parents):
        return "bank"
    if re.search(r"\b(?:identity|identification|giay to|identitas)\b", parents):
        return "id"
    if re.search(r"\b(?:manager|supervisor)\b", parents) and _normal(leaf) in _ROLES:
        return "related"
    if re.fullmatch(r"(?:full |employee )?name \(as in passport\)", _words(leaf)):
        return "name"
    if re.search(r"\b(?:phone|mobile|telephone)\b", _words(leaf)) and re.search(r"\b(?:allowance|fee)\b", _words(leaf)):
        return None
    if _normal(leaf) == "givennames":
        return "first"
    if _normal(leaf) == "acct":
        return "personal"
    if _normal(leaf) == "fullnameenglish":
        return "name"
    if _normal(leaf) == "id":
        return "id_key"
    for text in [leaf] + parts:
        name = _normal(text)
        if name in ("staffidnumber", "staffidno", "employeeidnumber", "employeeidno"):
            return "staff"
        words = re.sub(r"[^a-z0-9]+", " ", _words(text))
        for kind, pattern in _SECRET.items():
            if pattern.search(words):
                return kind
        if name in ("account", "bankaccount", "accountnumber", "bankaccountnumber", "bankacno", "acno", "nganhang"):
            return "bank"
        if name in ("idnumber", "nationalid", "soct"):
            return "id"
        if name in ("taxid", "taxnumber"):
            return "tax_id"
    if _CHANGING.search(parents):
        if _ROLES.get(_normal(leaf)) in _ROLES_TOTAL and _normal(parents) in ("earnings", "deductions"):
            return _ROLES[_normal(leaf)]
        return None
    if _normal(leaf) == "bank":
        return "bank"
    for text in [leaf] + parts:
        role = "staff" if re.fullmatch(r"(?:employee|staff|emp)\s*#", text, re.I) else _ROLES.get(_normal(text))
        if role in _KEYS | _DETAILS and len(parts) > 1 and any(
            _normal(v) and _normal(v) not in _NEUTRAL and _ROLES.get(_normal(v)) not in _KEYS | _DETAILS
            for v in parts if v != text
        ):
            continue
        if role:
            return role
    return None


_DASHES = {"-", "–", "—", "−"}


def _currency(text):
    return 1 <= len(text) <= 4 and all(c.isalpha() or unicodedata.category(c) == "Sc" for c in text)


def _clean(value, currency=True):
    text = value.strip().replace("−", "-").replace("–", "-")
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1].strip()
    if text.endswith("-"):
        negative = True
        text = text[:-1].strip()
    if text.startswith("-"):
        negative = True
        text = text[1:].strip()
    if currency and text.startswith(("Rp.", "RP.", "rp.")):
        text = text[3:].strip()
    if currency:
        # Extract only the outside unit. Never discard letters inside an amount.
        match = re.fullmatch(r"([^\d+.,%-]{0,4})\s*([+-]?\d[\d.,\s]*%?)\s*([^\d.,%-]{0,4})", text)
        if match and (not match[1].strip() or _currency(match[1].strip())) and (
                not match[3].strip() or _currency(match[3].strip())):
            text = match[2]
    text = "".join(text.split())
    return "-" + text if negative else text


def _number(value, decimal=None, fmt=None, *, currency=False):
    if type(value) in (float, int):
        return value if math.isfinite(value) else None
    if not isinstance(value, str):
        return None
    if fmt == "hours":
        duration = re.fullmatch(r"(-?)(\d{1,6}):([0-5]\d)", value.strip())
        if duration:
            return (-1 if duration[1] else 1) * (int(duration[2]) + int(duration[3])/60)
    s = _clean(value, currency or fmt in ("number", "hours", "percentage"))
    percent = s.endswith("%")
    if percent:
        s = s[:-1]
    if not re.fullmatch(r"[+-]?[\d.,]+(?:[eE][+-]?\d+)?", s):
        return None
    if re.fullmatch(r"[+-]?\d{1,2}(?:,\d\d)+,\d{3}(?:\.\d+)?", s):
        s = s.replace(",", "")
    if "," in s or "." in s:
        if "," in s and "." in s:
            decimal = "," if s.rfind(",") > s.rfind(".") else "."
        else:
            mark = "," if "," in s else "."
            if s.count(mark) > 1:
                decimal = "." if mark == "," else ","
            elif len(s.split(mark)[1]) != 3:
                decimal = mark
            elif not decimal:
                decimal = "."
        group = "," if decimal == "." else "."
        if group in s and not re.fullmatch(r"[+-]?\d{1,3}(?:" + re.escape(group) + r"\d{3})+(?:[.,]\d+)?", s):
            return None
        s = s.replace(group, "").replace(decimal, ".")
    try:
        n = float(s)
        return (n / 100 if percent else n) if math.isfinite(n) else None
    except ValueError:
        return None


def _separators(grid, cols, warnings, changes):
    votes, ambiguous, file_votes = defaultdict(Counter), set(), Counter()
    for raw in grid.values():
        for j, value in raw.items():
            if not isinstance(value, str) or not ("," in value or "." in value):
                continue
            text = _clean(value).rstrip("%")
            if not re.fullmatch(r"[+-]?[\d.,]+", text):
                continue
            mark = "," if text.rfind(",") > text.rfind(".") else "."
            if text.count(mark) > 1:
                mark = "," if mark == "." else "."
            elif len(text.split(mark)[-1]) == 3 and not ("," in text and "." in text):
                ambiguous.add(j)
                continue
            votes[j][mark] += 1
            file_votes[mark] += 1
    result = {j: changes.get("columns", {}).get(c["column"], {}).get("decimal_mark", changes.get("decimal_mark"))
              for j,c in cols.items()}
    for j in ambiguous:
        if result.get(j):
            continue
        if j not in cols or "identity" in cols[j]:
            continue
        evidence = votes[j] or file_votes
        if not votes[j] or len(evidence) > 1:
            warnings.add(f"Check the decimal and thousands marks in column {get_column_letter(j)}.")
        if evidence:
            result[j] = evidence.most_common(1)[0][0]
        elif re.search(r"hours|gio|jam|rate", _words(cols[j]["label"])):
            result[j] = ","
    return result


class _Sheet:
    def __init__(self, title):
        self.title = title
        self.grid = {}
        self.fx = defaultdict(dict)
        self.errors = set()
        self.hidden = set()
        self.hidden_sheet = False
        self.display = {}
        self.formats = defaultdict(dict)
        self.hidden_rows = set()
        self.merges = []
        self.names = {}
        self.warnings = set()
        self.filled = set()
        self.partial = False
        self.lookup = None
        self.source = None
        self.links = defaultdict(set)
        self.repeated = set()

    def put(self, row, j, value, kind="n", formula=None, fmt=""):
        if formula is not None:
            self.fx[row][j] = getattr(formula, "text", formula)
        if kind == "e":
            self.errors.add((row, j))
            value = None
        if value is None or (isinstance(value, str) and not value.strip()):
            if formula is None and kind != "e":
                return
            value = "" if kind in ("str", "s") else None
        elif isinstance(value, timedelta):
            value = value.total_seconds() / 3600
        elif isinstance(value, time) and "h" in fmt.lower():
            value = value.hour + value.minute/60 + value.second/3600
        elif type(value) is int and fmt:
            mask = re.fullmatch(r'(?:"([^"]*)")?(0{1,32})', fmt)
            if mask:
                self.display[row, j] = (mask[1] or "") + str(value).zfill(len(mask[2]))
        if type(value) in (int, float) and fmt:
            if '%' in fmt:
                self.formats[j][row] = 'percentage'
            elif re.search(r'\[?h+\]?:mm', fmt, re.I):
                self.formats[j][row] = 'hours'
        self.grid.setdefault(row, {})[j] = value
        self.filled.add(j)
        if len(self.filled) > 300:
            raise _Problem(_WIDE)


def _csv_sheet(data, end):
    # A zero byte often indicates UTF-16. It cannot be stored in JSONB.
    if b"\x00" in data:
        raise _Problem("Save the file as CSV in UTF-8 and upload it again.")
    text = data.decode("utf-8-sig")
    tab = _Sheet("CSV")
    lines = text.splitlines()[:100]

    def score(delimiter):
        counts = Counter(line.count(delimiter) for line in lines if delimiter in line)
        heading = any(any(_normal(part.strip('"')) in _ROLES for part in line.split(delimiter))
                      for line in lines if delimiter in line)
        return heading, max(counts.values(), default=0), sum(counts.values())

    delimiter = max(",;\t", key=score)
    try:
        rows = list(csv.reader(StringIO(text, newline=""), delimiter=delimiter, strict=True))
    except csv.Error:
        tab.warnings.add("Some quotation marks do not match. Check the columns in the file.")
        rows = []
        for line in text.splitlines():
            if line.count('"') % 2:
                line = line.replace('"', "", 1)
            rows.append(next(csv.reader([line], delimiter=delimiter)))
    for i, row in enumerate(rows, 1):
        if monotonic() >= end:
            tab.partial = True
            break
        for j, value in enumerate(row, 1):
            tab.put(i, j, value)
    return tab


def _names(book, ws):
    names = {}
    for scope in (book, ws):
        for name, definition in getattr(scope, "defined_names", {}).items():
            if definition.type == "RANGE":
                targets = list(definition.destinations)
                if len(targets) == 1:
                    names[name.casefold()] = targets[0]
            elif definition.type == "NUMBER":
                names[name.casefold()] = _number(definition.attr_text)
    return names


def _load_sheet(ws, cached, end, fast):
    tab = _Sheet(ws.title)
    tab.hidden_sheet = ws.sheet_state != "visible"
    tab.names = _names(ws.parent, ws)
    if fast:
        # Use the sparse parser behind read-only worksheets. Iterating
        # ws.rows expands a styled cell at the bottom into a million rows.
        from openpyxl.worksheet._reader import WorkSheetParser
        from openpyxl.styles.numbers import BUILTIN_FORMATS

        from openpyxl.worksheet._reader import FORMULA_TAG

        class SavedParser(WorkSheetParser):
            # Parse the cached result and formula from the same XML cell.
            def parse_cell(self, element):
                cell = super().parse_cell(element)
                if element.find(FORMULA_TAG) is not None:
                    cell["formula"] = self.parse_formula(element)
                return cell

        @lru_cache(None)
        def number_format(style):
            idx = ws.parent._cell_styles[style].numFmtId
            return BUILTIN_FORMATS.get(idx, "") if idx < 164 else ws.parent._number_formats[idx-164]

        with ws._get_source() as raw:
            book = ws.parent
            formulas = SavedParser(raw, ws._shared_strings, data_only=True, epoch=book.epoch,
                                   date_formats=book._date_formats, timedelta_formats=book._timedelta_formats)
            for i, row in formulas.parse():
                if monotonic() >= end:
                    tab.partial = True
                    break
                for cell in row:
                    tab.put(i, cell["column"], cell["value"], cell["data_type"], cell.get("formula"),
                            number_format(cell["style_id"]) if cell["style_id"] else "")
        tab.hidden_rows = {int(i) for i, attr in formulas.row_dimensions.items() if attr.get("hidden") in ("1", "true")}
        for attr in formulas.column_dimensions.values():
            if attr.get("hidden") in ("1", "true"):
                tab.hidden.update(j for j in tab.filled if int(attr["min"]) <= j <= int(attr["max"]))
        if formulas.merged_cells:
            tab.merges = [range_boundaries(m.ref) for m in formulas.merged_cells.mergeCell]
    else:
        for (i, j), cell in ws._cells.items():
            if monotonic() >= end:
                tab.partial = True
                break
            value = cached.cell(i, j)
            tab.put(i, j, value.value, value.data_type, cell.value if cell.data_type == "f" else None,
                    value.number_format or "")
        tab.merges = [m.bounds for m in ws.merged_cells.ranges]
        tab.hidden_rows = {i for i, dim in ws.row_dimensions.items() if dim.hidden}
        for dim in ws.column_dimensions.values():
            if dim.hidden:
                tab.hidden.update(j for j in tab.filled if dim.min <= j <= dim.max)
        tab.warnings.add("We used a second way to open this file. Please check the reading.")
    return tab


def _isolate_broken_sheets(data, end):
    # The workbook loader peeks at every sheet's dimensions up front. A
    # malformed first XML element can abort both loaders before iteration.
    # Preserve positions, names and relationships in a disposable memory
    # copy and explicitly skip each damaged part, never the original file.
    broken = set()
    output = BytesIO()
    with ZipFile(BytesIO(data)) as source:
        for path in source.namelist():
            if not re.fullmatch("xl/worksheets/[^/]+[.]xml", path):
                continue
            try:
                with source.open(path) as stream:
                    for _, node in iterparse(stream):
                        node.clear()
                        if monotonic() >= end:
                            raise _Problem(_TIME)
            except _Problem:
                raise
            except Exception:
                broken.add(path)
        if not broken:
            raise _Problem("We could not open this workbook. Save a new copy and try again.")
        blank = b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData/></worksheet>'
        with ZipFile(output, "w", ZIP_DEFLATED) as target:
            for path in source.namelist():
                target.writestr(path, blank if path in broken else source.read(path))
    return output.getvalue(), broken


_TOO_MANY = "Use no more than 5,000 people on each sheet."


def _dense_sheet(archive, path):
    # Count populated lines, never the last styled cell. Allow a heading,
    # gaps and a subtotal for every person before the early safety stop.
    if archive.getinfo(path).file_size < 300000:
        return False
    count = 0
    with archive.open(path) as stream:
        tail = b""
        while chunk := stream.read(256 * 1024):
            # Leave very large sparse XML to the unpacked-size guard.
            if stream.tell() > 100 * 1024**2:
                return False
            lines = (tail + chunk).split(b"</row>")
            tail = lines.pop()[-65536:]
            count += sum(b"<v" in line or b"<is" in line or b"<f" in line for line in lines)
            if count > 10100:
                return True
    return False


def oversized_pay_file(data, name):
    """Cheap refusal before the plan lock. Other sheets may still be useful."""
    if name.lower().endswith(".xlsx"):
        try:
            with ZipFile(BytesIO(data)) as book:
                sheets = [p for p in book.namelist() if re.fullmatch(r"xl/worksheets/[^/]+\.xml", p)]
                return bool(sheets) and all(_dense_sheet(book, path) for path in sheets)
        except Exception:
            return False  # the normal reader handles damaged files
    return False


def _sheets(data, csv_file, stack, end, selected):
    if csv_file:
        yield _csv_sheet(data, end)
        return
    if oversized_pay_file(data, "pay.xlsx"):
        raise _Problem(_TOO_MANY)
    with ZipFile(BytesIO(data)) as archive:
        if sum(f.file_size for f in archive.infolist()) > 100 * 1024**2:
            raise _Problem(_SEPARATE)

    @lru_cache(None)
    def books(fast):
        return tuple(stack.enter_context(closing(load_workbook(
            BytesIO(data), read_only=fast, data_only=values, keep_links=False))) for values in (False, True))

    broken = set()
    try:
        book, cached = books(True)
        fast = True
    except Exception:
        try:
            book, cached = books(False)
            fast = False
        except Exception:
            data, broken = _isolate_broken_sheets(data, end)
            book, cached = books(True)
            fast = True
    if len(book.sheetnames) > 20:
        raise _Problem("Use no more than 20 sheets in one pay file.")
    titles = {name.casefold(): name for name in cached.sheetnames}

    @lru_cache(1024)
    def lookup(title, r, j):
        # Only fixed references need another sheet. Read a small neighbourhood
        # for the amount and its label, once per referenced address.
        if monotonic() >= end or not 1 <= r <= 1048576 or not 1 <= j <= 16384:
            return None
        other = cached[titles[title.casefold()]]
        a, b = max(1, r-1), max(1, j-1)
        values = {}
        for i, line in enumerate(other.iter_rows(min_row=a, max_row=r, min_col=b, max_col=j+1), a):
            for k, cell in enumerate(line, b):
                if cell.data_type != "e":
                    values[i,k] = cell.value
        return values

    @lru_cache(2)
    def source(title):
        # Read a linked sheet once, never reopen it for each person.
        name = titles[title.casefold()]
        return _load_sheet(book[name], cached[name], end, fast)

    for ws in book.worksheets:
        if selected is not None and ws.title != selected:
            continue
        if fast and len(book.worksheets) > 1:
            with ZipFile(BytesIO(data)) as archive:
                if _dense_sheet(archive, ws._worksheet_path):
                    issue = _Problem(_TOO_MANY)
                    issue.sheet = ws.title
                    yield issue
                    continue
        if getattr(ws, "_worksheet_path", None) in broken:
            issue = _Problem("This sheet is damaged. Save a new copy and try again.")
            issue.sheet = ws.title
            yield issue
            continue
        if monotonic() >= end:
            yield _Problem(_TIME)
            return
        try:
            try:
                tab = _load_sheet(ws, cached[ws.title], end, fast)
            except _Problem:
                raise
            except Exception:
                if not fast:
                    raise
                plain, saved = books(False)
                tab = _load_sheet(plain[ws.title], saved[ws.title], end, False)
            tab.lookup = lookup
            tab.source = source
            yield tab
        except _Problem as problem:
            problem.sheet = ws.title
            yield problem
        except Exception:
            issue = _Problem("We could not open this sheet. Save a new copy and try again.")
            issue.sheet = ws.title
            yield issue


def _headings(tab):
    named = tab.names.get("payrollheader")
    if isinstance(named, tuple) and named[0].casefold() == tab.title.casefold():
        _, first, _, last = range_boundaries(named[1])
        if not first or not last or last-first not in range(4):
            raise _Problem("Choose up to four heading rows for PayrollHeader.")
        return [(first, last)]
    spans = defaultdict(list)
    for a, b, c, d in tab.merges:
        spans[b].append((a, c, d))
    headers = []
    for i, row in tab.grid.items():
        if len(row) < 2 or (headers and i <= headers[-1][1]):
            continue
        if headers:
            previous = tab.grid[headers[-1][1]]
            repeats = sum(j in previous and previous[j] == v for j,v in row.items())
            if repeats >= 2 and repeats*2 > max(len(row), len(previous)):
                tab.repeated.add(i)
                continue
            # A distinct table needs its own headings. A single surname
            # resembling a column title cannot split a run of paid people.
            if any(type(v) in (int,float) or (isinstance(v,str) and _number(v, currency=True) is not None)
                   for v in row.values()):
                continue
            if sum(_normal(v) in _ROLES or _pay_hint(v) for v in row.values()) < 2:
                continue
        if not any(isinstance(v, str) and (_normal(v) in _ROLES or
                   any(c in v for c in "(/#\n")) for v in row.values()):
            continue
        keys = {j for j, v in row.items() if isinstance(v, str) and _role([v]) in _KEYS}
        if not keys or (len(row) == 2 and any(_normal(v) == "employee" for v in row.values())
                        and any(_number(v) is not None for v in row.values())):
            continue
        first = last = i
        for a, c, bottom in spans[i]:
            if a in keys and bottom <= i+3:
                last = max(last, bottom)
        while last < first+3:
            below = tab.grid.get(last+1, {})
            if not below or not all(isinstance(v, str) and _number(v) is None for v in below.values()):
                break
            if keys & below.keys() and not any(a < c for a, c, d in spans[last]):
                break
            if len(below) < 2 or last+1 in tab.fx:
                break
            last += 1
        while first > last-3:
            above = tab.grid.get(first-1, {})
            if not above or any(not isinstance(v, (str, date)) or _number(v) is not None for v in above.values()):
                break
            if any(_normal(v) in ("company", "companyname", "congty") for v in above.values()):
                break
            if not any(c > a for a, c, d in spans[first-1]) and sum(isinstance(v, date) for v in above.values()) < 2:
                break
            if len(above) == 1 and (min(above) <= min(row) or _normal(next(iter(above.values()))) in ("title", "payroll")):
                break
            first -= 1
        if headers and row == tab.grid[headers[-1][1]]:
            tab.repeated.add(i)
            continue
        headers.append((first, last))
    return headers


_ROLES_TOTAL = ("gross", "deductions", "net", "employer_cost")
_BAD = "Check your reading choices. Use only the rows and columns on this sheet."
_NO_KEY = "Choose a staff number or name column that has a value for the person."


def _corrections(value):
    if value is None:
        return {}
    if not isinstance(value, dict) or value.keys() - {"heading_rows", "key_column", "name_column", "columns", "rows", "totals", "decimal_mark"}:
        raise _Problem(_BAD)
    output = {}
    def letter(v):
        if not isinstance(v, str) or not re.fullmatch("[A-Za-z]{1,3}", v):
            raise _Problem(_BAD)
        return v.upper()

    for key, choice in value.items():
        if key == "heading_rows":
            if (not isinstance(choice, list) or not 1 <= len(choice) <= 4 or
                    any(type(v) is not int or v < 1 for v in choice) or choice != sorted(set(choice))):
                raise _Problem(_BAD)
            output[key] = list(choice)
        elif key == "decimal_mark":
            if choice not in (".", ","):
                raise _Problem(_BAD)
            output[key] = choice
        elif key == "name_column" and isinstance(choice, list):
            names = [letter(v) for v in choice]
            if not names or len(set(names)) != len(names):
                raise _Problem(_BAD)
            output[key] = names
        elif key in ("key_column", "name_column"):
            output[key] = letter(choice)
        elif not isinstance(choice, dict):
            raise _Problem(_BAD)
        elif key == "totals":
            if choice.keys() - set(_ROLES_TOTAL):
                raise _Problem(_BAD)
            output[key] = {k: None if v is None else letter(v) for k, v in choice.items()}
        elif key == "columns":
            output[key] = {}
            for col, spec in choice.items():
                if (not isinstance(spec, dict) or not spec or spec.keys() - {"use", "label", "show_private", "number_format", "decimal_mark"} or
                        ("show_private" in spec and type(spec["show_private"]) is not bool) or
                        ("decimal_mark" in spec and spec["decimal_mark"] not in (".", ",")) or
                        ("number_format" in spec and spec["number_format"] not in ("number", "hours", "percentage")) or
                        ("label" in spec and "use" not in spec) or
                        ("use" in spec and spec["use"] not in ("pay", "detail", "private", "leave_out")) or
                        ("label" in spec and (not isinstance(spec["label"], str) or not spec["label"].strip()))):
                    raise _Problem(_BAD)
                if letter(col) in output[key]:
                    raise _Problem(_BAD)
                output[key][letter(col)] = dict(spec)
        else:
            output[key] = {}
            for row, spec in choice.items():
                if (not re.fullmatch("[1-9][0-9]{0,6}", str(row)) or not isinstance(spec, dict)
                        or set(spec) != {"person"} or type(spec["person"]) is not bool or str(row) in output[key]):
                    raise _Problem(_BAD)
                output[key][str(row)] = dict(spec)
    return output


def _display(value):
    if isinstance(value, datetime) and value.time() == time():
        value = value.date()
    return value.isoformat() if isinstance(value, (date, time)) else str(value).strip()


def _name_choices(changes):
    choice = changes.get("name_column", [])
    return [choice] if isinstance(choice, str) else choice


def _column_choice(col, changes):
    letter = col["column"]
    spec = changes.get("columns", {}).get(letter, {})
    use = spec.get("use")
    total = [k for k, v in changes.get("totals", {}).items() if v == letter]
    key = letter == changes.get("key_column")
    name = letter in _name_choices(changes)
    if (key and name or len(total) > 1 or (total and (key or name or use not in (None, "pay")))
            or (key or name) and use not in (None, "detail")):
        raise _Problem(_BAD)
    if spec.get("number_format") and use is None and not (key or name):
        use = "pay"
    if key or name:
        use = "detail"
    elif total:
        use = "pay"
    if use:
        if "label" in spec:
            col["original_label"] = col["label"]
            col["label"] = spec["label"].strip()
        col.update(corrected=True, reason="your choice")
        if use != "pay":
            col.pop("total", None)
        if use == "private":
            col.update(kind="private", identity="id")
        elif use == "detail":
            identity = "staff" if key else "name" if name else col.get("identity")
            if ((identity == "staff" and "key_column" in changes and not key) or
                    (identity == "name" and "name_column" in changes and not name)):
                identity = letter
            col.update(kind="detail", identity=identity if identity in _DETAILS else letter)
        elif use == "leave_out":
            col.update(kind="leave_out", identity="excluded")
        else:
            col.pop("identity", None)
            col.pop("kind", None)
    elif col.get("identity") in {"staff", "name"} | _NAME_PARTS:
        field = "key_column" if col["identity"] == "staff" else "name_column"
        if field in changes:
            col.update(identity=letter, corrected=True, reason="another column was chosen")
    if col.get("total") in changes.get("totals", {}):
        col.pop("total")
        col.update(corrected=True, reason="your choice of totals")
    if total:
        col["total"] = total[0]


def _panels(tab, first, last, bottom, changes):
    headings = {i: dict(tab.grid.get(i, {})) for i in changes.get("heading_rows", range(first, last+1))}
    for a, b, c, d in tab.merges:
        if b in headings:
            for j in tab.filled:
                if a <= j <= c:
                    headings[b][j] = headings[b].get(a)
    # Currency rows describe units, not new identities or pay roles.
    if len(headings) > 1:
        units = [_display(v) for v in headings[last].values() if v is not None]
        if units and all((_currency(v) and (len(v)<=3 or v.isupper() or not v.isalpha() or len(set(units))==1))
                         or _normal(v) in ("days", "hours", "units", "dong") or v=="%" for v in units):
            if all(j in headings[first] or any(j in h for i,h in headings.items() if i!=last)
                   for j in headings[last]):
                headings.pop(last)
    for i in headings:
        if i+1 not in headings:
            continue
        current = None
        for j in sorted(tab.filled):
            if j in headings[i]:
                text = headings[i][j]
                current = text if text and _role([_display(text)]) not in _KEYS else None
            elif (current and j in headings[i+1] and
                  not (_normal(current) == "earnings" and _normal(headings[i+1][j]) in ("cpf", "tax", "bhxh"))):
                headings[i][j] = current
    columns, notes = {}, set()
    used = set().union(*headings.values())
    for i, row in tab.grid.items():
        if last < i < bottom:
            used.update(row)
    for j in sorted(used):
        parts = list(dict.fromkeys(_display(row[j]) for row in headings.values() if row.get(j) is not None))
        role = _role(parts) if parts else None
        letter = get_column_letter(j)
        label = " / ".join(" ".join(p.split()) for p in parts)
        col = dict(column=letter, label=label or f"Column {letter} (no heading)", hidden=j in tab.hidden)
        if not label:
            notes.add(f"Column {letter} has no heading. Check the amounts and give it a name.")
            col["reason"] = "no heading"
        if role in _DETAILS | _PRIVATE | {"sequence", "nik", "id_key", "related"}:
            col.update(identity=role, kind="private" if role in _PRIVATE else "detail")
        elif role:
            col["total"] = role
        columns[j] = col
    if len(headings) > 1 and any(isinstance(v, date) for row in headings.values() for v in row.values()):
        notes.add("We kept dates from the headings. Check which month each column belongs to.")
    leaf_counts = Counter(_normal(c["label"].split(" / ")[-1]) for c in columns.values()
                          if _normal(c["label"].split(" / ")[-1]) not in ("vnd", "usd", "rm", "idr", "sgd"))
    if any(n > 1 for n in leaf_counts.values()):
        notes.add("Some column headings repeat. Check their groups and months.")
    if changes:
        required = set(changes.get("columns", {})) | set(changes.get("totals", {}).values())
        required.add(changes.get("key_column"))
        required.update(_name_choices(changes))
        if required - {None} - {c["column"] for c in columns.values()}:
            raise _Problem(_BAD)
    staff = [j for j, c in columns.items() if c.get("identity") == "staff"]
    for c in columns.values():
        if c.get("identity") in ("nik", "id_key"):
            if staff:
                c.update(identity="id", kind="private")
            else:
                c.update(identity="staff", kind="detail")
    _privacy(tab, columns, last, bottom, notes)
    for c in columns.values():
        letter = c["column"]
        protected = c.get("kind") == "private"
        _column_choice(c, changes)
        spec = changes.get("columns", {}).get(letter, {})
        if protected and c.get("kind") not in ("private", "leave_out"):
            if not spec.get("show_private"):
                raise _Problem(f"Column {letter} looks private. Confirm that you want to show it before using it.")
            notes.add(f"You chose to show private column {letter} ('{c.get('original_label', c['label'])}').")
        if spec.get("number_format") or spec.get("decimal_mark"):
            if "identity" in c:
                raise _Problem(_BAD)
            c.update(corrected=True, reason="your number format")
    staff = [j for j, c in columns.items() if c.get("identity") == "staff"]
    starts = [min(columns, default=1)] + staff[1:]
    if len(staff) > 1:
        notes.add("The staff heading repeats. We kept the pay tables separate.")
    if not staff and not _name_choices(changes):
        names = [j for j, c in columns.items() if c.get("identity") == "name"]
        for a, b in zip(names, names[1:]):
            if any("identity" not in columns[j] for j in columns if a < j < b):
                starts.append(b)
                notes.add("The name heading repeats. We kept the pay tables separate.")
    for start, stop in zip(starts, starts[1:] + [max(tab.filled)+1]):
        cols = {j: dict(col) for j, col in columns.items()}
        key_indices = {j for j,c in cols.items() if start <= j < stop and c.get("identity") in _KEYS}
        potential = [r for i,r in tab.grid.items() if last<i<bottom and key_indices.intersection(r)]
        seen, side, prev = set(), False, None
        for j, col in cols.items():
            if not start <= j < stop:
                col.update(kind="leave_out", identity="excluded", reason="another table")
                col.pop("total", None)
                continue
            if (_normal(col["label"]) in ("item", "parameter", "ratename") and j+1 in cols and
                    _normal(cols[j+1]["label"]) in ("rate", "value") and j > min(key_indices, default=j)):
                side = True
            if prev and j > prev+1:
                side = True
            prev = j
            ident = col.get("identity")
            if (side and not col.get("corrected") and j not in key_indices and len(potential) >= 3
                    and sum(j in r for r in potential)*2 < len(potential)):
                col.update(kind="leave_out", identity="excluded", reason="side table")
                col.pop("total", None)
                continue
            if ident in _DETAILS - _NAME_PARTS and ident in seen and col["column"] not in _name_choices(changes):
                notes.add("A person detail has two columns. We used the first one.")
                col.update(identity="related", reason="repeated person detail")
            if ident in _DETAILS - {"staff"} and not col.get("corrected"):
                filled = [r[j] for r in potential if r.get(j) is not None and str(r[j]).strip() not in _DASHES]
                if filled and sum(_number(v, currency=ident in ("job","department")) is not None for v in filled)*2 > len(filled):
                    if ident in _NAME_PARTS | {"name"}:
                        notes.add("The names we read look like amounts. Choose the name column.")
                    else:
                        notes.add(f"We read '{col['label']}' as pay because it contains amounts. Check column {col['column']}.")
                    if staff or ident in ("job", "department") or key_indices - {j}:
                        col.pop("identity", None)
                        col.pop("kind", None)
                        col["reason"] = "amounts under a detail heading"
                        continue
            seen.add(ident)
        if seen & _KEYS:
            yield cols, set(notes)


_REF = re.compile(r"(?<![A-Za-z0-9_])\$?([A-Za-z]{1,3})\$?\d+\b")


def _in_total(tab, cols, j, start, stop):
    # A large earning can look like an identifier in a values-only export.
    # Check the column's own total and simple two-component pay totals.
    running, count = 0, 0
    examples = []
    for i, raw in tab.grid.items():
        if not start < i < stop or j not in raw:
            continue
        amount = _number(raw[j])
        if amount is None:
            continue
        if any(isinstance(v, str) and _TOTAL.search(_words(v)) for v in raw.values()):
            if count >= 2 and abs(running-amount) <= 1:
                return True
            continue
        running += amount
        count += 1
        if len(examples) < 24:
            examples.append((raw, amount))
    if len(examples) < 2:
        return False
    for t, total in cols.items():
        if t == j or not total.get("total"):
            continue
        for k, other in cols.items():
            if k in (t, j) or "identity" in other:
                continue
            if all((a := _number(raw.get(t))) is not None and (b := _number(raw.get(k))) is not None
                   and abs(a-b-amount) <= 1 for raw, amount in examples):
                return True
    return False


_ID_WORD = re.compile(r"\b(?:no|number|so|ma|nomor|id|contact|tel|phone|mobile|sdt|dien thoai|whatsapp|no hp)\b|#")


def _identifier(label, values):
    """Weak headings need independent evidence, including uniqueness."""
    if (not _ID_WORD.search(_words(label)) or not values or
            re.search(r"\b(?:allowance|fee|phu cap|tunjangan)\b", _words(label))):
        return False
    amounts = [_number(v) for v in values if str(v).strip() not in _DASHES]
    return (bool(amounts) and all(n is not None and int(n)==n for n in amounts)
            and len(set(amounts))*5 >= len(amounts)*4)


def _privacy(tab, cols, start, stop, warnings):
    # Strong private headings win over lookalike digits. Pay wording and
    # arithmetic are evidence to keep a disputed amount for review.
    suspect, arithmetic, identifiers, referenced = set(), set(), set(), set()
    for j, col in cols.items():
        if col.get("identity") in ("staff", "sequence") or col.get("kind") == "leave_out":
            continue
        if col.get("kind") == "private":
            suspect.add(j)
            col["reason"] = "private by its heading"
            continue
        values = [r[j] for i, r in tab.grid.items() if start < i < stop and r.get(j) is not None]
        if any(isinstance(v, str) and re.fullmatch(r"0\d{5,}", "".join(v.split())) for v in values):
            col.update(kind="private", identity="id", reason="number with a leading zero")
            col.pop("total", None)
            continue
        if col.get("kind") == "detail":
            continue
        if col.get("reason") != "no heading" and _identifier(col["label"], values):
            identifiers.add(j)
            suspect.add(j)
        if any((type(v) in (float,int) and v >= 100000000 and int(v)==v) or
               (isinstance(v,str) and re.fullmatch(r"\d{9,}", v.strip().removesuffix(".0"))) for v in values):
            numbers = [_number(v) for v in values if _number(v) is not None]
            if numbers and all(abs(n) >= 100000000 and int(n)==n for n in numbers):
                suspect.add(j)
    if suspect:
        for fx in tab.fx.values():
            for j, formula in fx.items():
                if not isinstance(formula, str):
                    continue
                expression = re.sub(r'"(?:[^"]|"")*"', "", formula)
                for ref in _REF.finditer(expression):
                    referenced.add(column_index_from_string(ref[1]))
                    before, after = expression[:ref.start()].rstrip(), expression[ref.end():].lstrip()
                    if (before.endswith(("+", "-", "*", "/", "^")) or after.startswith(("+", "-", "*", "/", "^"))
                            or re.search(r"(?:SUM|AVERAGE|MIN|MAX)\([^)]*$", before, re.I)):
                        arithmetic.add(column_index_from_string(ref[1]))
        for j in suspect:
            col = cols[j]
            label = col["label"]
            private_heading = col.get("kind") == "private"
            included = not private_heading and _in_total(tab, cols, j, start, stop)
            if j in identifiers and j not in referenced and not included and not col.get("total"):
                col.update(kind="private", identity="id", reason="distinct whole numbers under an identifier heading")
                continue
            if col.get("identity") == "personal" and not re.search(r"\b(?:allowance|fee)\b", _words(label)):
                continue
            if j in identifiers and (j in referenced or included):
                continue
            if j in arithmetic or included or _pay_hint(label) or col.get("total"):
                col.pop("kind", None)
                col.pop("identity", None)
                col["reason"] = "used in arithmetic" if j in arithmetic or included else "pay wording"
                if private_heading or not _pay_hint(label):
                    warnings.add(f"We kept '{label}' because it looks like pay. Check that it contains no private numbers.")
                for part in _parts(label):
                    if _ROLES.get(_normal(part)) in _ROLES_TOTAL:
                        col["total"] = _ROLES[_normal(part)]
            elif not private_heading:
                col.update(kind="private", identity="id", reason="long whole numbers")


def _hidden_columns(cols):
    private = {j for j,c in cols.items() if c.get("kind") == "private" or
               (c.get("kind") == "leave_out" and c.get("reason") != "side table")}
    return private


def _numbering(raw):
    if not raw or str(next(iter(raw.values()))).strip().strip("()").upper() not in ("1", "A"):
        return False
    values = [str(v).strip().strip("()") for v in raw.values()]
    if len(values) < 3:
        return False
    if [v.upper() for v in values[:2]] == ["A", "B"]:
        values = values[2:]
    if not values or values[0] != "1" or not all(re.fullmatch(r"\d+(?:=[0-9+*/ -]+)?", v) for v in values):
        return False
    indices = [int(v.split("=")[0]) for v in values]
    return all(0 < b-a <= 3 for a,b in zip(indices, indices[1:]))


def _summary_formula(fx, pay, i):
    for j, text in fx.items():
        if j not in pay or not isinstance(text, str):
            continue
        simple = _SIMPLE.fullmatch(text)
        if simple and simple[2] == simple[5] == str(i):
            continue
        if not any(fn in text.upper() for fn in ("SUM(", "MAX(", "AVERAGE(", "SUBTOTAL(", "+", "-")):
            continue
        refs = [(m[1].upper(), int(re.search(r"\d+$", m[0])[0])) for m in _REF.finditer(text)]
        if refs and all(col == pay[j] for col, row in refs) and any(row != i for col,row in refs):
            return True
    return False


def _confirmed_sum(tab, i, pay, numbers):
    # When both identifiers are present, require evidence from saved
    # amounts as well as the formula before excluding a group line.
    confirmed = False
    for j, text in tab.fx.get(i, {}).items():
        if j not in pay or not isinstance(text, str):
            continue
        m = _SUM.fullmatch(text)
        if not m or m[1].upper() != pay[j] or pay[j] not in numbers:
            continue
        first, last = int(m[2]), int(m[3])
        if last-first > 5000 or first <= i <= last:
            return False
        values = [_number(tab.grid.get(r, {}).get(j)) for r in range(first, last+1)]
        if not any(v is not None for v in values) or not _matches(sum(v or 0 for v in values), numbers[pay[j]]):
            return False
        confirmed = True
    return confirmed


def _matches(a, b, people=0):
    whole = a == int(a) and b == int(b)
    tolerance = max(1 if whole else .01, abs(a)*.00001, .5*people if a==int(a) else 0)
    return abs(a-b) <= tolerance + 1e-9


def _adds_up(numbers, sums):
    # A blank or repeated zero is not positive evidence of a subtotal.
    return bool(numbers) and sum(bool(n) and k in sums and _matches(n, sums[k])
                                 for k,n in numbers.items())*2 > len(numbers)


def _nearby(records, pos, numbers, signs, end):
    """Check genuine runs of at least two contributors, in either direction."""
    if monotonic() >= end:
        raise _Problem(_TIME)
    if not numbers or sum(bool(v) for v in numbers.values())*2 <= len(numbers):
        return False
    for step in (-1, 1):
        running = Counter()
        counts = Counter()
        # The running department and whole-file totals are checked separately.
        for distance in range(1, min(len(records), 65)):
            index = pos + step*distance
            if not 0 <= index < len(records):
                break
            other = records[index]
            if not other["values"] or not other["key"]:
                break
            if distance % 16 == 0 and monotonic() >= end:
                raise _Problem(_TIME)
            for k,v in other["values"].items():
                if v:
                    running[k] += v
                    counts[k] += 1
            if distance < 2:
                continue
            matches = passed = 0
            for k,v in numbers.items():
                if v and counts[k] >= 2 and _matches(v, running[k]):
                    matches += 1
                elif not v or (running[k]-v)*signs.get(k, 0) > max(1, abs(v)*.00001):
                    passed += 1
            if matches*2 > len(numbers):
                return True
            if passed*2 >= len(numbers):
                break
    return False


def _code_pattern(code):
    return re.sub(r"\d+", "#", code.casefold())


def _ordinary_code(record, neighbours):
    staff = record["details"].get("staff")
    return bool(staff and any(_code_pattern(staff) == _code_pattern(p["details"].get("staff", ""))
                              for p in neighbours))


def _name_columns(detail, cols, changes):
    if "name_column" in changes:
        return [column_index_from_string(k) for k in _name_choices(changes)]
    full = [j for j,k in detail.items() if k == "name"]
    if full:
        return full
    parts = [j for j,k in detail.items() if k in _NAME_PARTS]
    if any(_normal(cols[j]["label"]).startswith(("ho", "ten")) for j in parts):
        parts.sort(key=lambda j: ("last", "middle", "first").index(detail[j]))
    return parts


def _people(tab, cols, last, bottom, changes, warnings, end, progress):
    decimals = _separators(tab.grid, cols, warnings, changes)
    progress["decimals"] = decimals
    formats = {j: changes.get("columns", {}).get(c["column"], {}).get("number_format") for j,c in cols.items()}
    detail = {j: c["identity"] for j, c in cols.items() if c.get("kind")=="detail" and
              c.get("identity") not in ("sequence", "related")}
    pay = {j: c["column"] for j, c in cols.items() if "identity" not in c}
    names = _name_columns(detail, cols, changes)
    merged = {}
    for a,b,c,d in tab.merges:
        if a==c and last < b < d and detail.get(a) in ("department", "job"):
            for i in range(b+1, min(d+1, bottom)):
                merged[i,a] = tab.grid.get(b, {}).get(a)
            cols[a]["reason"] = "shared detail in merged cells"
    records = []
    for i, raw in tab.grid.items():
        if not last < i < bottom:
            continue
        progress["row"] = i
        details = {}
        for j,k in detail.items():
            value = tab.display.get((i,j), raw.get(j, merged.get((i,j))))
            if value is not None and _display(value):
                details[k] = _display(value)
        parts = [_display(raw[j]) for j in names if raw.get(j) is not None and j in detail]
        if parts:
            details["name"] = " ".join(parts)
        key = details.get("staff") or details.get("name")
        numbers = {letter: n for j,letter in pay.items() if j in raw and
                   (n := _number(raw[j], decimals.get(j), formats.get(j), currency=True)) is not None}
        records.append(dict(row=i, key=key, details=details, values=numbers))
    signs, maxima = {}, {}
    for record in records:
        if not record["key"] or _TOTAL.search(_words(record["key"])):
            continue
        for k,v in record["values"].items():
            maxima[k] = max(maxima.get(k, 0), abs(v))
            if v:
                sign = 1 if v > 0 else -1
                if signs.setdefault(k, sign) != sign:
                    signs[k] = 0
    people, unassigned, excluded = (progress[k] for k in ("people", "unassigned", "excluded"))
    keys = set()
    sequence_cols = [j for j,c in cols.items() if c.get("identity") == "sequence"]
    group, sums = Counter(), Counter()
    group_name = ""
    after_total = stopped = False
    for pos, record in enumerate(records):
        i, key, details, numbers = (record[k] for k in ("row", "key", "details", "values"))
        progress["row"] = i
        raw, fx = tab.grid[i], tab.fx.get(i, {})
        labels = [_words(details[k]) for k in ("staff", "name") if k in details]
        both = "staff" in details and "name" in details
        if not key:
            labels = [_words(v) for j,v in raw.items() if isinstance(v, str) and
                      (cols.get(j, {}).get("identity") == "sequence" or _TOTAL.search(_words(v))
                       or _HEADCOUNT.fullmatch(_words(v)))]
        label = labels[0] if labels else ""
        summary = _summary_formula(fx, pay, i)
        labelled = any(_TOTAL.search(v) for v in labels)
        sequence = any(_number(raw.get(j)) is not None for j in sequence_cols)
        person_name = len(details.get("name", "").split()) >= 2 and (both or sequence)
        group_word = bool(_GROUP.search(key or ""))
        count_label = any(_HEADCOUNT.fullmatch(v) for v in labels)
        adjacent = records[max(0,pos-1):pos] + records[pos+1:pos+2]
        ordinary = _ordinary_code(record, adjacent) or (
            not both and key and any(c.isdigit() for c in key) and
            any(_code_pattern(key)==_code_pattern(p["key"] or "") for p in adjacent))
        between = len(adjacent)==2 and all(p["key"] and p["values"] for p in adjacent)
        dominant = bool(numbers) and sum(abs(v) >= maxima.get(k,0) for k,v in numbers.items())*2 > len(numbers)
        # A normal code, sequence or name alone is weak evidence either way.
        # Require independent numeric agreement before removing a coded group.
        incomplete = not both and not sequence and key and {"staff", "name"} <= set(detail.values())
        plausible = not sequence and (not ordinary or labelled or summary)
        adds_up = plausible and len(people) >= 2 and (_adds_up(numbers, group) or _adds_up(numbers, sums))
        neighbour = (plausible and not adds_up and not tab.partial and bool(numbers)
                     and _nearby(records, pos, numbers, signs, end))
        agrees = adds_up or neighbour
        scalar_doubt = len(numbers)==1 and key and not (group_word or labelled or incomplete or both)
        large_total = (labelled and dominant and not sequence and not both and
                       (not between or sum(abs(v) > 1.5*maxima.get(k,0) for k,v in numbers.items())*2 > len(numbers)))
        override = changes.get("rows", {}).get(str(i))
        reason = None
        if override is not None:
            if not override["person"]:
                reason = "your choice"
            elif not key:
                raise _Problem(_NO_KEY)
            record["corrected"] = True
        elif i in tab.repeated or raw == tab.grid[last]:
            reason = "repeated heading"
        elif stopped:
            reason = "after the table"
        elif any(_SIGN.search(v) for v in labels) or (not key and any(
                _SIGN.search(_words(v)) for v in raw.values() if isinstance(v, str))):
            reason, stopped = "signature", True
        elif _numbering(raw):
            reason = "column numbers"
            warnings.add(f"We skipped a row of column numbers at row {i}. Check the first person.")
        elif count_label and not both:
            reason = "headcount"
        elif ((agrees and not scalar_doubt and (not ordinary or not both)) or large_total):
            reason = "subtotal" if "sub" in label or (group_name and label==group_name) else "total"
            group.clear()
            after_total = True
        elif after_total and labelled and not sequence and not both and not any(
                p["key"] and not _TOTAL.search(_words(p["key"])) for p in records[pos+1:pos+3]):
            reason = "after the table"
        elif ((not both and label in ("average", "maximum", "minimum", "mean", "trung binh")) or
              (summary and ((not both and not person_name) or _confirmed_sum(tab, i, pay, numbers)))):
            reason = "summary"
            warnings.add(f"We left out row {i} because it looks like a summary. Check the subtotals.")
        elif not key:
            reason = "no person" if numbers else "group line"
            if numbers:
                unassigned.append(dict(row=i, values=numbers))
                warnings.add(f"Some amounts have no person beside them. Check row {i}.")
        elif not both and (label in ("headcount", "exchange rate", "health rate", "rate", "tax rate", "cap")
                          or (people and (after_total or i > people[-1]["row"]+1)
                              and re.search(r"\b(?:rate|count|summary|headcount)$", label))):
            reason = "count or rate"
            warnings.add("We left out a count or rate beside the pay table.")
        elif (people and (after_total or i > people[-1]["row"]+1) and not numbers and len(raw)>1 and not fx
              and any(v in ("item", "summary", "legend", "amount", "description", "department", "pay item") for v in labels)):
            reason, stopped = "another table", True
            warnings.add("We left out a small table below the pay rows.")
        elif not numbers and not pay.keys() & fx.keys() and not any((i,j) in tab.errors for j in pay):
            following = records[pos+1] if pos+1<len(records) else None
            if (not both and following and following["key"] and following["values"]
                    and not _TOTAL.search(_words(following["key"]))
                    and (label in ("packing", "sales", "operations", "office", "shop")
                         or group_word) and not person_name):
                reason, group_name = "group line", label
                group.clear()
            else:
                warnings.add(f"We kept a person with blank pay on row {i}. Check that they belong here.")
        if reason:
            excluded[i] = reason
            continue
        if not override and (summary or agrees or (incomplete and not details.get("name")) or (labelled and not sequence and not both) or
                             label in ("adjustment", "adjustments")):
            hint = " Adjustment." if label in ("adjustment", "adjustments") else ""
            warnings.add(f"Row {i} may be a total, not a person.{hint} Check it.")
        if (people and i > people[-1]["row"]+1 and
                any(excluded.get(r) not in ("total", "subtotal", "summary", "repeated heading", "group line")
                    for r in range(people[-1]["row"]+1, i))):
            warnings.add("We kept pay rows after a gap or total. Check where the table ends.")
        after_total = False
        if len(people) >= 5000:
            raise _Problem("Use no more than 5,000 people on each sheet.")
        if i in tab.hidden_rows:
            warnings.add(f"We included hidden pay row {i}.")
        normal = "".join(key.casefold().split())
        if normal in keys:
            warnings.add(f"A staff number or name appears more than once. Check row {i}.")
        keys.add(normal)
        people.append(record)
        group.update(numbers)
        sums.update(numbers)
    for j, letter in pay.items():
        if formats[j] in ('hours', 'percentage'):
            cols[j]['number_format'] = formats[j]
        elif j in tab.formats and not formats[j]:
            votes = Counter(tab.formats[j].get(p['row']) for p in people if letter in p['values'])
            for kind, count in votes.items():
                if kind and count * 2 > sum(votes.values()) and count > 1:
                    cols[j]['number_format'] = kind
    return people, unassigned, excluded, decimals


_CELL = re.compile(r"\$?([A-Za-z]{1,3})(\$?)([1-9]\d*)$")
_LITERAL = re.compile(r'"(?:[^"]|"")*"')
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
_PRIVATE_TEXT = re.compile(r"(?<!\w)(?:[A-Za-z]+[ -]?\d{6,}|\+?\d(?:[ .-]*\d){6,})(?!\w)")


def _sensitive(value):
    # A numeric operand is an amount, regardless of the number of digits.
    return isinstance(value, str) and bool(_EMAIL.search(value) or _PRIVATE_TEXT.search(value))


def _private_label(value):
    return isinstance(value, str) and (_role([value]) in _PRIVATE or
                                      bool(_ID_WORD.search(_words(value))))


def _mask(formula, warnings):
    if not isinstance(formula, str):
        return formula

    def replace(match):
        if _sensitive(match[0].strip('"').replace('""', '"')):
            warnings.add("We hid a private number inside a formula. Check that rule before using it.")
            return '"[private]"'
        return match[0]

    return _LITERAL.sub(replace, formula)


def _shape(formula, row, tab, info, private, problems, warnings):
    def fixed_value(r, j):
        value = tab.grid.get(r, {}).get(j)
        if _sensitive(value) or _private_label(tab.grid.get(r-1, {}).get(j)):
            return None
        return _number(value, currency=True)

    def reference(ref, external=""):
        match = _CELL.fullmatch(ref)
        if not match:
            return ref
        letter, absolute, digits = match.groups()
        letter = letter.upper()
        r = int(digits)
        if not absolute:
            if external:
                if r == row:
                    token = external + "!" + letter
                    tab.links[token].add(row)
                    info.setdefault("inputs", set()).add(token)
                else:
                    warnings.add(f"We could not line up {external}!{letter}{r} with pay row {row}. Check the link.")
            return letter if r == row else f"{letter}[{r-row:+d}]"
        address = letter + digits
        token = (external + "!" if external else "") + "FIXED_" + address
        if token not in info["fixed"]:
            j = column_index_from_string(letter)
            if external:
                try:
                    cells = tab.lookup(external, r, j) or {}
                except Exception:
                    cells = {}
                def get(a, b):
                    return cells.get((a,b))
            else:
                def get(a, b):
                    return tab.grid.get(a, {}).get(b)
            saved = get(r, j)
            label = ""
            hidden = _sensitive(saved)
            for a, b in ((r, j-1), (r-1, j), (r, j+1)):
                neighbour = get(a, b)
                if not isinstance(neighbour, str) or _number(neighbour) is not None:
                    continue
                if _private_label(neighbour) and (b < j or a < r):
                    hidden = True
                if not label and (external or b not in private) and not _sensitive(neighbour):
                    label = neighbour
            value = _number(saved, currency=True)
            if hidden:
                value = None
                warnings.add(f"We hid a private fixed value in {external+'!' if external else ''}{address}.")
            elif value is None:
                if isinstance(saved, (date, str)) and saved:
                    value = _display(saved)
                    warnings.add(f"Cell {address} holds text or a date. Check how the formula uses it.")
                elif external:
                    warnings.add(f"We could not read fixed cell {external}!{address}. Check this formula.")
                else:
                    problems.add(f"Check cell {address}. The formula needs a value there.")
            item = dict(cell=address, label=label, value=value)
            if external:
                item["sheet"] = external
            info["fixed"][token] = item
        return token

    def address(value):
        prefix, bang, ref = value.rpartition("!")
        title = prefix.strip("'").replace("''", "'")
        external = title if bang and title.casefold() != tab.title.casefold() else ""
        if "[" in title or (external and ":" in ref):
            warnings.add(f"We could not read formula reference {value}. Check its values.")
            return value
        if re.fullmatch(r"\$?[a-zA-Z]{1,3}:\$?[a-zA-Z]{1,3}", ref):
            return prefix + bang + f"COLUMNS({ref})"
        if re.fullmatch(r"\$?\d+:\$?\d+", ref):
            return prefix + bang + f"ROWS({ref})"
        parts = ref.split(":")
        if not external and len(parts) == 2 and all(_CELL.fullmatch(v) and _CELL.fullmatch(v)[2] for v in parts):
            if ref not in info["ranges"]:
                a, b, c, d = range_boundaries(ref)
                if 0 <= d-b < 200 and 0 <= c-a < 300:
                    info["ranges"][ref] = [[fixed_value(r, j) for j in range(a, c+1)] for r in range(b, d+1)]
                    if any(v is None for line in info["ranges"][ref] for v in line):
                        warnings.add("A formula table has a blank, hidden or unreadable amount. Check the table.")
                else:
                    problems.add("A formula uses a large table. Check this rule separately.")
            return prefix + bang + ref
        if not all(_CELL.fullmatch(v) for v in parts):
            warnings.add(f"We could not read formula reference {value}. Check that rule.")
        if external and len(parts)==1 and _CELL.fullmatch(ref) and _CELL.fullmatch(ref)[2]:
            return reference(ref, external)
        return prefix + bang + ":".join(reference(v, external) for v in parts)

    out = ["="]
    literal = True
    for token in Tokenizer(formula).items:
        v = token.value
        if token.type == "WHITE-SPACE":
            continue
        if token.type == "FUNC" and token.subtype == "OPEN":
            v = re.sub(r"^_(?:XLUDF|XLFN)\.", "", v.upper())
            info["functions"].add(v[:-1])
            literal = False
        elif token.subtype == "RANGE":
            literal = False
            target = tab.names.get(v.casefold())
            if isinstance(target, tuple):
                sheet, location = target
                full = "'" + sheet.replace("'", "''") + "'!" + location
                info["names"][v] = full
                v = location if sheet == tab.title else full
            elif isinstance(target, (float, int)):
                info["names"][v] = target
                out.append(str(target))
                continue
            v = address(v)
        elif token.subtype in ("TEXT", "LOGICAL", "ERROR"):
            literal = False
        out.append(v)
    return "".join(out), literal


_SIMPLE = re.compile(r"=\$?([A-Za-z]{1,3})(\d+)([-+*/])\$?([A-Za-z]{1,3})(\d+)$")


def _classify(tab, cols, rows, private, problems, warnings, end):
    for j, col in cols.items():
        if "identity" in col:
            continue
        letter = col["column"]
        shapes, originals = defaultdict(list), {}
        typed, present = {}, 0
        info = {"functions": set(), "fixed": {}, "names": {}, "ranges": {}}
        literals = True
        for p in rows:
            i = p["row"]
            value = p["values"].get(letter)
            has_formula = j in tab.fx.get(i, {})
            present += j in tab.grid[i]
            if has_formula:
                if monotonic() >= end:
                    problems.add(_TIME)
                    return
                if tab.grid[i].get(j) is None and (i, j) not in tab.errors:
                    problems.add(_SAVE)
                formula = tab.fx[i][j]
                simple = _SIMPLE.fullmatch(formula) if isinstance(formula, str) else None
                if simple and simple[2] == simple[5] == str(i):
                    shape = "=" + simple[1].upper() + simple[3] + simple[4].upper()
                    shapes[shape].append(i)
                    originals.setdefault(shape, formula)
                    literals = False
                    continue
                formula = _mask(formula, warnings)
                try:
                    shape, literal = _shape(formula, i, tab, info, private, problems, warnings)
                    literals &= literal
                except Exception:
                    problems.add(f"Check the formula in cell {letter}{i}. We could not read it.")
                    shape, literals = None, False
                shapes[shape].append(i)
                originals.setdefault(shape, formula if isinstance(formula, str) else None)
            elif value is not None:
                typed[i] = value
        count = sum(map(len, shapes.values()))
        if count and literals and len(shapes) > 1:
            kind = "typed"
            warnings.add("Some formulas use different amounts typed for each person. We kept the saved amounts.")
        elif count and typed:
            kind = "mixed"
        elif count:
            kind = "formula"
        elif len(typed) == len(rows) and len(set(typed.values())) == 1:
            kind = "same"
            col["value"] = next(iter(typed.values()))
        elif typed:
            kind = "typed"
            if len(typed) < present:
                warnings.add(f"Some entries in column {letter} are not numbers. Check the amounts.")
        else:
            kind = "text" if present else "empty"
            dates = {str(p["row"]): v.strftime("%Y-%m") for p in rows
                     if isinstance(v := tab.grid[p["row"]].get(j), date)}
            if dates and len(dates) == present:
                col["months"] = dates
            if (present and _pay_hint(col["label"]) and
                    sum(bool(re.search(r"\d", str(tab.grid[p["row"]].get(j, "")))) for p in rows)*2 > present):
                warnings.add(f"Column {letter} ('{col['label']}') looks like pay stored as text. Choose a number format.")
        if kind in ("typed", "mixed", "formula") and len(typed) + count < present and any(
                isinstance(v := tab.grid[p["row"]].get(j), str) and v.strip() and v.strip() not in _DASHES
                and letter not in p["values"] for p in rows):
            col["mixed_text"] = True
        col.update(kind=kind, filled=present)
        if shapes:
            main = max(shapes, key=lambda s: len(shapes[s]))
            other = sorted(i for shape, indices in shapes.items() if shape != main for i in indices)
            if other:
                noun = "row" if len(other)==1 else "rows"
                warnings.add(f"Column {letter} has a different formula on {len(other)} {noun}. Check row {other[0]}.")
            if "inputs" in info:
                info["inputs"] = sorted(info["inputs"])
            info["functions"] = sorted(info["functions"])
            col.update(info, formula=originals[main], formula_row=shapes[main][0], relative=main,
                       shape_count=len(shapes), formula_rows=shapes[main], different_rows=other, typed_rows=list(typed))


def _linked_inputs(tab, cols, rows, warnings, end):
    """Same row numbers are necessary. Never shift rows to repair a mismatch."""
    inputs = []
    for token, requested in tab.links.items():
        title, letter = token.rsplit("!", 1)
        j = column_index_from_string(letter)
        first = min(requested)
        try:
            source = tab.source(title)
        except Exception:
            source = None
        if not source or source.partial:
            warnings.add(f"We could not line up {token}{first} with the pay rows. Check the link.")
            continue
        header = next((r for r in sorted(source.grid, reverse=True) if r < first and
                       isinstance(source.grid[r].get(j), str) and _number(source.grid[r][j]) is None), None)
        if header is None:
            warnings.add(f"We could not line up {token}{first} with its heading. Check the link.")
            continue
        heading = source.grid[header]
        label = _display(heading[j])
        staff = next((k for k,v in heading.items() if _role([_display(v)])=="staff"), None)
        names = next((k for k,v in heading.items() if _role([_display(v)])=="name"), None)
        values = [source.grid.get(i, {}).get(j) for i in requested]
        if _role([label]) in _PRIVATE or _identifier(label, [v for v in values if v is not None]):
            # A direct copy also carries the private value in its Excel cache.
            # Remove it before totals, previews or arithmetic checks can see it.
            for j,c in cols.items():
                if token not in c.get("inputs", []):
                    continue
                direct = False
                for p in rows:
                    formula = tab.fx.get(p["row"], {}).get(j, "")
                    if isinstance(formula, str) and re.fullmatch(r"=(?:'[^']+'|[\w.]+)!\$?[A-Za-z]{1,3}\d+", formula):
                        direct = True
                        p["values"].pop(c["column"], None)
                if direct:
                    c.update(kind="private", identity="id", reason="private input from another sheet")
                    c.pop("total", None)
            warnings.add(f"We hid a private input at {token}{first}. Check the link.")
            continue
        filled = 0
        for p in rows:
            i = p["row"]
            if i not in requested:
                continue
            if monotonic() >= end:
                break
            raw = source.grid.get(i, {})
            key = staff if staff and "staff" in p["details"] else names
            expected = p["details"].get("staff" if key == staff else "name")
            value = _number(raw.get(j), currency=True)
            if (value is None or (key and expected and
                    _normal(source.display.get((i,key), raw.get(key, ""))) != _normal(expected))):
                warnings.add(f"We could not line up {token}{i} with pay row {i}. Check the link.")
                continue
            p["values"][token] = value
            filled += 1
        if filled:
            item = dict(column=token, label=label, kind="typed", hidden=j in source.hidden,
                        source_sheet=source.title, source_column=letter)
            inputs.append(dict(item, filled=filled))
    return inputs


def _totals(cols, rows, numeric, warnings, end, changes):
    candidates = defaultdict(list)
    for col in cols.values():
        if "total" in col:
            candidates[col["total"]].append(col["column"])
    found = {k: v[0] for k, v in candidates.items() if len(v) == 1}
    roles = ("gross", "deductions", "net")
    if 'deductions' not in candidates and changes.get('totals', {}).get('deductions', True) and len(rows) >= 2:
        # A heading such as "Total" can be the sum of the separate deductions.
        parts = [c['column'] for c in cols.values() if c['column'] in numeric and not c.get('total')
                 and re.search(r'\b(?:tax|insurance|deduction|withheld|thue|bao hiem|pajak|bpjs|potongan)\b',
                               _words(c['label']))]
        if len(parts) >= 2:
            sums = [sum(abs(p['values'].get(k, 0)) for k in parts) for p in rows]
            hits = [c for c in cols.values() if c['column'] in numeric and not c.get('total')
                    and c['column'] not in parts and any(sums)
                    and all(c['column'] in p['values'] and _matches(abs(p['values'][c['column']]), total)
                            for p, total in zip(rows, sums))]
            if len(hits) == 1:
                hits[0]['total'] = 'deductions'
                found['deductions'] = hits[0]['column']
                candidates['deductions'].append(hits[0]['column'])
    missing = [k for k in roles if k not in candidates]
    if any(len(v) > 1 for v in candidates.values()):
        warnings.add("More than one column has the same total heading. Check which to use.")
    if (any(changes.get("totals", {}).get(k, True) is None for k in roles)
            or len(missing) == 3 or missing == ["deductions", "net"] or (missing and len(rows) < 2)):
        return found, dict(candidates)
    options = [k for k in numeric if not any(k in v for v in candidates.values())]
    matches = []
    for g, d, n in product(*(candidates.get(k, options) for k in roles)):
        if monotonic() >= end:
            raise _Problem(_TIME)
        if len({g, d, n}) < 3:
            continue
        misses = checked = 0
        for person in rows:
            v = person["values"]
            if g not in v or d not in v or n not in v:
                continue
            checked += 1
            if not _matches(v[g]-abs(v[d]), v[n]):
                misses += 1
                if misses * 20 > len(rows):
                    break
        else:
            if not checked or misses * 20 > checked or (missing and checked < max(2, len(rows)*.8)):
                continue
            matches.append((g, d, n))
            if len(matches) > 1:
                warnings.add("Several columns could make up the pay totals. Check the total columns.")
                break
    if len(matches) == 1:
        for role, letter in zip(roles, matches[0]):
            found[role] = letter
            if role not in candidates:
                candidates[role].append(letter)
                for c in cols.values():
                    if c["column"] == letter:
                        c["total"] = role
    return found, dict(candidates)


def _explanation(tab):
    for row in list(tab.grid.values())[:100]:
        names = {_normal(v) for v in row.values() if isinstance(v, str)}
        if {"payeeaccount", "paymentamount"} <= names:
            return _BANK
        if {"item", "amount"} <= names or {"earnings", "monthly", "annual"} <= names:
            return _ONE
    return _KEY


def _money(n):
    return f"{n:,.2f}".rstrip("0").rstrip(".")


def public_total(values):
    """A lone amount plus blanks or zeros still identifies one person's pay."""
    if len(values) < 2 or sum(bool(v) for v in values) == 1:
        return None
    return math.fsum(values)


def _cross_foot(tab, cols, rows, excluded, decimals, review, warnings):
    review["file_totals"] = {}
    totals = [i for i, why in excluded.items() if why in ("total", "subtotal")]
    if not totals:
        return
    usable = {j:c for j,c in cols.items() if "identity" not in c and c["kind"] not in ("empty", "text")
              and not re.search(r"\b(?:avg|average|days?|rates?|percent|standard days|trung binh|ty gia)\b", _words(c["label"]))}
    totals_by_column = {c["column"]: public_total([p["values"][c["column"]] for p in rows
                                                  if c["column"] in p["values"]])
                        for c in cols.values() if c["kind"] in ("typed", "formula", "mixed", "same")}
    usable = {j:c for j,c in usable.items() if totals_by_column.get(c["column"]) is not None}
    sums = {j:totals_by_column[c["column"]] for j,c in usable.items()}
    amounts = {i:{j:n for j in usable if (n := _number(tab.grid[i].get(j), decimals.get(j), currency=True)) is not None}
               for i in totals}
    # Each department total closes a non-empty block of people. Consecutive
    # totals are alternatives, e.g. a grand total then a company cost line.
    blocks = []
    index = 0
    for i in totals:
        start = index
        while index < len(rows) and rows[index]["row"] < i:
            index += 1
        if index > start and amounts[i]:
            blocks.append(i)
    choices = []
    if len(blocks) > 1 and index == len(rows):
        shared = set.intersection(*(set(amounts[i]) for i in blocks))
        choices.append((blocks, {j:math.fsum(amounts[i][j] for i in blocks) for j in shared}))
    choices.extend(([i], amounts[i]) for i in totals if i > rows[-1]["row"])
    def rank(option):
        _, numbers = option
        return (sum(_matches(n, sums[j], len(rows)) for j,n in numbers.items()), len(numbers),
                -sum(abs(n-sums[j])/max(1, abs(sums[j])) for j,n in numbers.items()))
    if not choices:
        return
    source, numbers = max(choices, key=rank)
    for j, c in cols.items():
        if totals_by_column.get(c["column"]) is None:
            continue
        values = [_number(tab.grid[i].get(j), decimals.get(j), currency=True) for i in source]
        if all(v is not None for v in values):
            review["file_totals"][c["column"]] = dict(rows=source, value=math.fsum(values))
    gaps = review["cross_foot"]
    for j, n in numbers.items():
        if not _matches(n, sums[j], len(rows)):
            gap = dict(row=source[-1], column=cols[j]["column"], sheet_total=n, people_total=sums[j])
            if len(source) > 1:
                gap["rows"] = source
            gaps.append(gap)
    if gaps:
        worst = max(gaps, key=lambda g: abs(g["people_total"]-g["sheet_total"]))
        label = cols[column_index_from_string(worst["column"])]["label"]
        expected, actual = worst["sheet_total"], worst["people_total"]
        advice = "Check the rows we left out."
        if actual > expected:
            suspects = [str(p["row"]) for p in rows if not {"staff","name"} <= p["details"].keys()]
            where = ", ".join(suspects[:5]) if suspects else f"{rows[0]['row']} to {rows[-1]['row']}"
            advice = f"Check for total rows we read as people (rows {where})."
        noun = "column" if len(gaps)==1 else "columns"
        warnings.add(f"Your totals do not match the people we read in {len(gaps)} {noun}. "
                     f"The biggest gap is in '{label}', {_money(expected)} against {_money(actual)}. {advice}")


def _review(tab, heading, cols, rows, excluded, decimals, changes, warnings, problems):
    last = heading[-1]
    kept = {p["row"] for p in rows}
    detail = {c.get("identity"): c["column"] for c in cols.values() if c.get("kind") == "detail"}
    identities = {j:c["identity"] for j,c in cols.items() if c.get("kind")=="detail"}
    parts = [get_column_letter(j) for j in _name_columns(identities, cols, changes)]
    name = changes.get("name_column") or (parts if len(parts)>1 else next(iter(parts), None))
    key = detail.get("staff") or (name[0] if isinstance(name, list) else name)
    review = dict(heading_rows=heading, key_column=key, name_column=name, columns=[], excluded_rows=[],
                  cross_foot=[], headcounts=[], error_cells=[], error_count=0, corrected=bool(changes))
    for j, c in cols.items():
        kind = c.get("kind", "unchecked")
        use = kind if kind in ("private", "detail", "leave_out") else "pay"
        reason = c.get("reason", "person detail" if use == "detail" else "pay column")
        if use == "private":
            warnings.add(f"We hid the values in '{c['label']}' (column {c['column']}).")
        elif use == "leave_out":
            why = {"side table": "because it is beside the table", "another table": "because it is in another table",
                   "your choice": "as you chose"}.get(reason, "after review")
            warnings.add(f"We left out '{c['label']}' (column {c['column']}) {why}.")
        if c.get("different_rows") and kind == "typed":
            reason = "different amounts typed in formulas"
        if c.get("possible_total"):
            reason = "unconfirmed total"
        item = {k: c[k] for k in ("column", "label", "original_label", "identity", "hidden", "corrected", "total",
                                  "possible_total", "different_rows") if k in c}
        review["columns"].append(dict(item, kind=kind, use=use, reason=reason))
    preview_columns = [j for j, role in identities.items() if role in ("staff", "name", "first", "middle", "last")]
    review["row_labels"] = {}
    previous = last
    for i in sorted(tab.grid):
        if i <= last:
            continue
        if i > previous+1:
            gap = dict(row=previous+1, reason="blank")
            if i > previous+2:
                gap["end_row"] = i-1
            review["excluded_rows"].append(gap)
        previous = i
        if i not in kept:
            item = dict(row=i, reason=excluded.get(i, "after the table"))
            if str(i) in changes.get("rows", {}):
                item["corrected"] = True
            review["excluded_rows"].append(item)
            label = " ".join(_display(tab.grid[i][j]) for j in preview_columns if tab.grid[i].get(j) is not None)
            if label.strip():
                review["row_labels"][str(i)] = label.strip()[:160]

    def preview(group):
        return [dict(row=p["row"], key=p["key"], name=p["details"].get("name")) for p in group]

    review.update(first_people=preview(rows[:3]), last_people=preview(rows[-3:]))
    for field, label in (("staff", "keys"), ("name", "names")):
        values = [p["details"].get(field, "") for p in rows]
        if sum(_number(v) is not None and (field == "name" or not v.isdigit()) for v in values)*2 > len(rows):
            warnings.add(f"The {label} we read look like amounts. Choose the {label[:-1]} column.")
        if sum(_pay_item(v) for v in values)*2 > len(rows):
            warnings.add(f"The {label} we read look like pay items. Check the {label[:-1]} column.")

    if not name:
        warnings.add("We could not find a name column. Choose it if the sheet has names.")

    def headcount(source, i, expected):
        if expected is not None and expected != len(rows):
            review["headcounts"].append(dict(source=source, row=i, expected=expected, people=len(rows)))
            advice = "Check the rows we left out." if expected > len(rows) else "Check for total rows we read as people."
            warnings.add(f"Row {i} shows {_money(expected)} people. We read {len(rows):,}. {advice}")

    if "sequence" in detail:
        j = column_index_from_string(detail["sequence"])
        seq = [(i, _number(raw[j])) for i, raw in tab.grid.items() if j in raw and
               (i in kept or excluded.get(i)=="your choice") and _number(raw[j]) is not None]
        if seq and seq[0][1] == 1 and not any(v==1 for _,v in seq[1:]):
            headcount("sequence", *seq[-1])
    for i, raw in tab.grid.items():
        for j, v in raw.items():
            if i not in kept and isinstance(v, str) and (match := _HEADCOUNT.fullmatch(_words(v))):
                expected = int(match[1]) if match[1] else next((_number(value) for k,value in raw.items()
                                                            if k > j and _number(value) is not None), None)
                headcount("headcount", i, expected)
    if rows:
        _cross_foot(tab, cols, rows, excluded, decimals, review, warnings)
    errors = sorted((i,j) for i,j in tab.errors if i in kept and j in cols and "identity" not in cols[j])
    if errors:
        addresses = [f"{get_column_letter(j)}{i}" for i,j in errors[:10]]
        review.update(error_count=len(errors), error_cells=addresses)
        extra = f" and {len(errors)-10} more" if len(errors) > 10 else ""
        warnings.add("We left missing amounts for cells with errors in " + ", ".join(addresses) + extra + ".")
        for j, count in Counter(j for i,j in errors).items():
            if count*2 > len(rows):
                problems.add(f"Most cells in column {get_column_letter(j)} have errors. Check {next(get_column_letter(j)+str(i) for i,k in errors if k==j)}.")
    return review


def _table(tab, end, changes=None):
    changes = changes or {}
    if _explanation(tab) == _BANK and "key_column" not in changes:
        raise _Problem(_BANK)
    if "heading_rows" in changes:
        heading = changes["heading_rows"]
        if not all(i in tab.grid for i in heading):
            raise _Problem(_BAD)
        headers = [(heading[0], heading[-1])]
    else:
        headers = _headings(tab)
        if not headers and ("key_column" in changes or "name_column" in changes):
            j = column_index_from_string(changes.get("key_column") or _name_choices(changes)[0])
            headers = [(i,i) for i, raw in tab.grid.items() if len(raw)>1 and j in raw][:1]
    choices = []
    previous = None
    cutoff = max(tab.grid, default=0)+1
    for i in sorted(tab.grid):
        if previous and i-previous > 1000 and headers and previous > headers[0][1] and not any(
                int(r) >= i for r in changes.get("rows", {})):
            cutoff = i
            cell = get_column_letter(min(tab.grid[i]))+str(i)
            tab.warnings.add(f"We stopped after a long blank gap. Check the entry at {cell}.")
            break
        previous = i
    for h, (first, last) in enumerate(headers):
        bottom = headers[h+1][0] if h+1 < len(headers) else max(tab.grid)+1
        bottom = min(bottom, cutoff)
        if first >= bottom:
            break
        if any(not last < int(i) < bottom or int(i) not in tab.grid for i in changes.get("rows", {})):
            continue
        for cols, warnings in _panels(tab, first, last, bottom, changes):
            problems = set()
            if last-first >= 3:
                warnings.add("We found four heading rows. Check the column names.")
            private = _hidden_columns(cols)
            progress = dict(people=[], unassigned=[], excluded={}, decimals={}, row=last+1)
            try:
                rows, unassigned, excluded, decimals = _people(tab, cols, last, bottom, changes, warnings, end, progress)
            except Exception as issue:
                if isinstance(issue, _Problem) and str(issue) not in (_TIME, _NO_KEY):
                    raise
                failed = progress["row"]
                problems.add(str(issue) if isinstance(issue, _Problem) else
                             f"We could not finish reading row {failed}. Check the row and your choices.")
                rows, unassigned, excluded, decimals = (progress[k] for k in ("people","unassigned","excluded","decimals"))
                kept = {p["row"] for p in rows}
                for i in tab.grid:
                    if last < i < bottom and i not in kept:
                        excluded.setdefault(i, "could not read" if i==failed else "not checked")
            numeric = set()
            for p in rows:
                numeric.update(p["values"])
                numeric.update(cols[j]["column"] for j in tab.fx.get(p["row"], {})
                               if j in cols and "identity" not in cols[j])
            ids = {p["row"] for p in rows}
            numeric.update(cols[j]["column"] for i,j in tab.errors if i in ids and j in cols and "identity" not in cols[j])
            text_pay = rows and not numeric and any(
                "identity" not in c and (
                    changes.get("columns", {}).get(c["column"], {}).get("number_format") == "number" or
                    (_pay_hint(c["label"]) and any(re.search(r"\d", str(tab.grid[p["row"]].get(j,""))) for p in rows)))
                for j,c in cols.items())
            if problems or (rows and (numeric or text_pay)):
                choices.append((len(rows), len(numeric), first, last, cols, rows, unassigned,
                                private, numeric, warnings, problems, excluded, decimals))
    if not choices:
        raise _Problem(_BAD if changes else _NO_PEOPLE if headers else _explanation(tab))
    choices.sort(key=lambda choice: choice[:2], reverse=True)
    count, width, first, last, cols, rows, unassigned, private, numeric, warnings, problems, excluded, decimals = choices[0]
    if changes and not problems:
        if any(letter and letter not in numeric for letter in changes.get("totals", {}).values()):
            raise _Problem(_BAD)
        if "key_column" in changes and not any(p["details"].get("staff") for p in rows):
            raise _Problem(_NO_KEY)
    if sum(_pay_item(p["key"]) for p in rows)*2 > count and "key_column" not in changes:
        raise _Problem(_PIVOT)
    if len(choices) > 1:
        if choices[1][0] * 2 >= count:
            problems.add(_TWO)
        else:
            warnings.add("We read the largest pay table. Check the smaller table on this sheet.")
    warnings.update(tab.warnings)
    totals, candidates, inputs = {}, {}, []
    if tab.partial or monotonic() >= end:
        problems.add(_TIME)
    elif not problems or problems == {_TWO}:
        _classify(tab, cols, rows, private, problems, warnings, end)
        inputs = _linked_inputs(tab, cols, rows, warnings, end)
        numeric.difference_update(c["column"] for c in cols.values() if c.get("kind")=="private")
        try:
            totals, candidates = _totals(cols, rows, sorted(numeric), warnings, end, changes)
        except _Problem as problem:
            problems.add(str(problem))
    if "gross" in totals and "deductions" in totals and "net" not in totals and "net" not in changes.get("totals", {}):
        warnings.add("We could not find the net pay column. Choose it.")
    differences = []
    if all(role in totals for role in ("gross", "deductions", "net")):
        g, d, n = (totals[k] for k in ("gross", "deductions", "net"))
        for person in rows:
            v = person["values"]
            if g in v and d in v and n in v and not _matches(v[g]-abs(v[d]), v[n]):
                differences.append(dict(row=person["row"], expected=v[g]-abs(v[d]), net=v[n]))
        if differences:
            worst = max(differences, key=lambda r: abs(r["net"]-r["expected"]))
            noun = "person" if len(differences)==1 else "people"
            warnings.add(f"Gross pay minus deductions does not match net pay for {len(differences)} {noun}. "
                         f"The biggest gap is on row {worst['row']} in column {n}.")
    for c in cols.values():
        if "total" in c and totals.get(c["total"]) != c["column"]:
            c["possible_total"] = c.pop("total")
        c.setdefault("kind", "unchecked")
    heading = changes.get("heading_rows", list(range(first, last+1)))
    review = _review(tab, heading, cols, rows, excluded, decimals, changes, warnings, problems)
    review["hidden_rows"] = [p["row"] for p in rows if p["row"] in tab.hidden_rows]
    review["net_differences"] = [dict(row=gap["row"], column=totals["net"]) for gap in differences]
    review["number_errors"] = []
    for letter, spec in changes.get("columns", {}).items():
        if spec.get("number_format") != "number":
            continue
        j = column_index_from_string(letter)
        failed = [letter+str(p["row"]) for p in rows if letter not in p["values"] and
                  tab.grid[p["row"]].get(j) is not None and str(tab.grid[p["row"]][j]).strip() not in _DASHES]
        review["number_errors"].extend(failed)
    if review["number_errors"]:
        errors = review["number_errors"]
        warnings.add(f"We could not read {len(errors)} amounts as numbers. Check {', '.join(errors[:5])}.")
    active = [c for c in cols.values() if c["kind"] != "leave_out"]
    for item in inputs:
        review["columns"].append(dict(item, use="pay", reason="input from another sheet"))
    if inputs:
        first_link = next((i for i,c in enumerate(active) if c.get("inputs")), len(active))
        active[first_link:first_link] = inputs
        width += len(inputs)
    if monotonic() >= end:
        problems.add(_TIME)
    return dict(sheet=tab.title, people=count, heading_rows=heading, corrected=bool(changes), corrections=changes,
                review=review, rows=rows, unassigned=unassigned, columns=active, totals=totals,
                total_candidates=candidates, counts=dict(Counter(c["kind"] for c in active)),
                warnings=sorted(warnings), problems=sorted(problems)), width


def _group_warnings(result):
    notes = sorted(set(result["warnings"]))
    result["review"]["warnings"] = notes
    groups = defaultdict(list)
    for note in notes:
        kind = next((key for key in (
            "We hid the values", "We left out '", "We kept '", "You chose to show private",
            "We skipped sheet", "We read '", "Sheet '", "Check the decimal", "We hid a private fixed",
            "We could not read fixed", "We could not read formula reference", "Some entries in column",
            "We could not line up", "We hid a private input", "We included hidden pay row", "A staff number or name appears", "We kept a person with blank",
            "Some amounts have no person", "We left out row ", "We skipped a row of column numbers", "Cell "
        ) if note.startswith(key)), None)
        if note.startswith("Row "):
            kind = "headcount" if re.match(r"Row \d+ shows ", note) else "possible total"
        elif note.startswith("We read '") and "as pay because" in note:
            kind = "amounts under a detail heading"
        elif note.startswith("Column "):
            kind = note.split(" ", 2)[-1].split("'")[0].split(" on ")[0]
        groups[kind or note].append(note)
    summary = []
    for kind, items in groups.items():
        if len(items) == 1:
            summary.append(items[0])
        elif kind == "We hid the values":
            summary.append(f"We hid {len(items)} private columns. " + ", ".join(
                w.removeprefix("We hid the values in ").rstrip(".") for w in items) + ".")
        else:
            example = items[0]
            if kind == "headcount":
                worst = max(result["review"]["headcounts"], key=lambda h: abs(h["people"]-h["expected"]))
                example = next(note for note in items if note.startswith(f"Row {worst['row']} "))
            if kind == "has a different formula":
                example = max(items, key=lambda note: int(re.search(r"on (\d+)", note)[1]))
            summary.append(f"{len(items)} cases. " + example + " See the review for the others.")
    result["warnings"] = summary


def read_pay_file(data, filename, sheet=None, *, corrections=None, seconds=45):
    """Read the best candidate or the specified sheet, with a caller-set budget."""
    empty = dict(_EMPTY, heading_rows=[], rows=[], columns=[], candidates=[], counts={}, totals={},
                 warnings=[], unassigned=[], total_candidates={}, review={}, corrected=False, corrections={})
    try:
        changes = _corrections(corrections)
        end = monotonic() + seconds
        ext = filename.lower().rsplit(".", 1)[-1]
        if ext not in ("xlsx", "csv"):
            return dict(empty, state="not_read", problems=[
                "Kept for the Payobook team. We can read .xlsx and .csv files ourselves."])
        if len(data) > 10 * 1024**2:
            raise _Problem("Choose a file of 10 MB or less.")
        if monotonic() >= end:
            raise _Problem(_TIME)
        best, rank = None, None
        ranked = []
        skipped, hidden = [], []
        with ExitStack() as stack:
            for tab in _sheets(data, ext == "csv", stack, end, sheet):
                if isinstance(tab, _Problem):
                    skipped.append((getattr(tab, "sheet", None), str(tab)))
                    continue
                try:
                    result, width = _table(tab, end, changes)
                except _Problem as problem:
                    skipped.append((tab.title, _TIME if tab.partial else str(problem)))
                    continue
                except Exception:
                    skipped.append((tab.title, "We could not read this sheet. Check its headings and formulas."))
                    continue
                weight = result["people"]*width
                empty["candidates"].append(dict(sheet=tab.title, people=result["people"], number_columns=width,
                                                score=weight, hidden=tab.hidden_sheet))
                local = [c for c in result["columns"] if "identity" not in c and "source_sheet" not in c]
                clues = sum(_pay_hint(c["label"]) for c in local)
                formulas = [c for c in local if c.get("formula")]
                amounts = [c for c in local if c["kind"] not in ("text", "empty")]
                copy = bool(formulas) and len(formulas)==len(amounts) and all(re.fullmatch(r"=(?:'[^']+'|[\w.]+)!\$?[a-zA-Z]{1,3}\d+", c["formula"])
                                              for c in formulas)
                interrupted = any("could not finish reading row" in m for m in result["problems"])
                priority = (interrupted, not tab.hidden_sheet, not copy, len(result["totals"]), bool(clues),
                            result["people"]*(len(local)+clues))
                ranked.append((priority, tab.title))
                if tab.hidden_sheet:
                    hidden.append(tab.title)
                if (sheet is None or sheet == tab.title) and (rank is None or priority > rank):
                    rank, best = priority, result
                if _TIME in result["problems"]:
                    skipped.append((tab.title, _TIME))
                    break
        if best:
            for priority, title in ranked:
                if title != best["sheet"] and priority[:-1]==rank[:-1] and priority[-1] >= rank[-1]*.6:
                    best["warnings"].append(f"We read '{best['sheet']}'. Sheet '{title}' also looks like pay. Check the month.")
            for title, issue in skipped:
                if issue == _TIME:
                    if _TIME not in best["problems"]:
                        best["problems"].append(_TIME)
                elif issue not in (_KEY, _NO_PEOPLE, _ONE):
                    best["warnings"].append(f"We skipped sheet '{title}'. {issue}")
            for title in hidden:
                best["warnings"].append(f"Sheet '{title}' is hidden. Check which month to use.")
            _group_warnings(best)
            return dict(best, candidates=empty["candidates"], state="problems" if best["problems"] else "read")
        if sheet is not None:
            raise _Problem(next((m for title,m in skipped if title==sheet or m==_TIME), "Choose a sheet that has a pay table."))
        raise _Problem(next((m for title,m in skipped if m != _KEY), _KEY))
    except _Problem as problem:
        message = str(problem)
    except UnicodeError:
        message = "Save the file as CSV in UTF-8 and upload it again."
    except Exception:
        message = "We could not open this pay file. Save a new copy as .xlsx or .csv and try again."
    return dict(empty, state="problems", problems=[message])
