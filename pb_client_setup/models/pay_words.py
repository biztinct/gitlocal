"""Localise the plain reader's reasons and grouped messages at display time.

Only fixed phrases go through the translation service. Workbook text is
inserted afterwards and never becomes a translation key.
"""
import re


_REASONS = {
    "typed": "Typed amounts",
    "same": "Typed amounts",
    "formula": "Formula",
    "mixed": "Formulas and typed amounts",
    "text": "Text",
    "empty": "Empty",
    "unchecked": "Not checked yet",
    "detail": "About the person (name, department…)",
    "leave_out": "Left out",
    "person detail": "The heading describes a person",
    "pay column": "Part of the pay table",
    "your choice": "Your choice",
    "another column was chosen": "You chose another column",
    "your choice of totals": "You chose the totals",
    "no heading": "No heading",
    "your number format": "You chose the number format",
    "another table": "Another table",
    "side table": "Beside the pay table",
    "repeated person detail": "Repeated person details",
    "amounts under a detail heading": "Amounts under a personal heading",
    "used in arithmetic": "Used in a calculation",
    "pay wording": "The heading mentions pay",
    "shared detail in merged cells": "Shared across several rows",
    "different amounts typed in formulas": "Different amounts in formulas",
    "unconfirmed total": "Possible total",
    "input from another sheet": "From another sheet",
    "blank": "Blank row",
    "repeated heading": "Repeated heading",
    "after the table": "After the table",
    "signature": "Signature",
    "column numbers": "Column numbers",
    "headcount": "Number of people",
    "subtotal": "Group total",
    "total": "Total",
    "summary": "Summary",
    "no person": "Amounts without a person",
    "group line": "Group heading",
    "count or rate": "Count or rate",
    "could not read": "Could not read this row",
    "not checked": "Not checked yet",
}

_PLAIN = {
    "Kept for the Payobook team. We can read .xlsx and .csv files ourselves.",
    "Open this file in Excel, save it, and upload it again.",
    "We could not find a pay table. Add a Staff number or Name heading above the people.",
    "We found more than one table on this sheet. Check the table or put each table on its own sheet.",
    "Use no more than 300 columns on each sheet.",
    "Split this file into smaller files and try again.",
    "This file took too long to read. The result may be incomplete. Split this file into smaller files and try again.",
    "This file has headings but no people yet. Upload a month that was paid.",
    "This looks like the pay of one person. We need a table with one row for each person.",
    "This looks like a bank payment file. We need the pay table it was made from.",
    "The people are across the top of this sheet. We need one row for each person.",
    "Check your reading choices. Use only the rows and columns on this sheet.",
    "Choose a staff number or name column that has a value for the person.",
    "Some quotation marks do not match. Check the columns in the file.",
    "We used a second way to open this file. Please check the reading.",
    "We could not open this workbook. Save a new copy and try again.",
    "Use no more than 20 sheets in one pay file.",
    "This sheet is damaged. Save a new copy and try again.",
    "We could not open this sheet. Save a new copy and try again.",
    "Choose up to four heading rows for PayrollHeader.",
    "We left out a count or rate beside the pay table.",
    "We left out a small table below the pay rows.",
    "We kept pay rows after a gap or total. Check where the table ends.",
    "Use no more than 5,000 people on each sheet.",
    "We hid a private number inside a formula. Check that rule before using it.",
    "A formula table has a blank, hidden or unreadable amount. Check the table.",
    "A formula uses a large table. Check this rule separately.",
    "Some formulas use different amounts typed for each person. We kept the saved amounts.",
    "More than one column has the same total heading. Check which to use.",
    "Several columns could make up the pay totals. Check the total columns.",
    "We could not find a name column. Choose it if the sheet has names.",
    "We found four heading rows. Check the column names.",
    "We read the largest pay table. Check the smaller table on this sheet.",
    "We could not find the net pay column. Choose it.",
    "Choose a file of 10 MB or less.",
    "We could not read this sheet. Check its headings and formulas.",
    "Choose a sheet that has a pay table.",
    "Save the file as CSV in UTF-8 and upload it again.",
    "We could not open this pay file. Save a new copy as .xlsx or .csv and try again.",
}

# {} captures a value. * skips English wording, such as a plural ending.
_MESSAGES = [
    ("Column {} looks private.*",
     "Column %s is private. Choose another column."),
    ("Check the decimal and thousands marks in column {}.",
     "Check the decimal and thousands marks in column %s."),
    ("We kept '{}' because*",
     "Check that '%s' holds pay and no private numbers."),
    ("We skipped a row of column numbers at row {}.*",
     "We skipped column numbers on row %s. Check the first person."),
    ("We left out row {} because*",
     "Row %s looks like a summary. Check the subtotals."),
    ("Some amounts have no person beside them. Check row {}.",
     "Amounts without a person on row %s."),
    ("We kept a person with blank pay on row {}.*",
     "Check the person with blank pay on row %s."),
    ("Row {} may be a total*",
     "Row %s may be a total. Check it."),
    ("We included hidden pay row {}.",
     "We included hidden pay row %s."),
    ("A staff number or name appears more than once. Check row {}.",
     "A staff number or name appears more than once. Check row %s."),
    ("We could not line up {} with *",
     "Check the link to %s. The rows or headings do not match."),
    ("We hid a private fixed value in {}.",
     "We hid a private fixed value in %s."),
    ("Cell {} holds text or a date.*",
     "Cell %s holds text or a date. Check the formula."),
    ("We could not read fixed cell {}. Check*",
     "We could not read fixed cell %s. Check this formula."),
    ("Check cell {}. The formula*",
     "The formula needs a value in cell %s."),
    ("We could not read formula reference {}. Check*",
     "Check the formula link to %s."),
    ("Check the formula in cell {}. We*",
     "Check the formula in cell %s. We could not read it."),
    ("Some entries in column {} are not numbers.*",
     "Some entries in column %s are not numbers. Check the amounts."),
    ("Column {} ('*') looks like pay*",
     "Column %s looks like pay stored as text. Choose a number format."),
    ("Column {} has a different formula on {} *. Check row {}.",
     "Column %s has a different formula on %s rows. Check row %s."),
    ("We hid a private input at {}. Check*",
     "We hid a private input at %s. Check the link."),
    ("Your totals do not match the people we read in {} *. The biggest gap is in '{}', {} against {}. Check*",
     "Totals differ in %s columns. Largest gap in '%s', %s against %s. Check the people and totals."),
    ("We hid the values in '{}' (column {}).",
     "We hid the values in '%s' (column %s)."),
    ("We hid {} private columns.*",
     "We hid %s private columns. See the headings below."),
    ("We left out '{}' (column {}) *",
     "We left out '%s' (column %s). Check the reason below."),
    ("The names we read look like *",
     "The names look like amounts or pay items. Check the name columns."),
    ("The keys we read look like *",
     "The staff numbers look like amounts or pay items. Check the staff column."),
    ("Row {} shows {} people. We read {}. Check*",
     "Row %s shows %s people. We read %s. Check the rows."),
    ("We left missing amounts for cells with errors in {}.",
     "We left out amounts in these cells with errors: %s."),
    ("Most cells in column {} have errors. Check {}.",
     "Most cells in column %s have errors. Check %s."),
    ("We stopped after a long blank gap. Check the entry at {}.",
     "We stopped after a long blank gap. Check %s."),
    ("We could not finish reading row {}. Check*",
     "We could not finish reading row %s. Check the row and your choices."),
    ("Gross pay minus deductions does not match net pay for {} *. The biggest gap is on row {} in column {}.",
     "Net pay differs from gross less deductions for %s people. Largest gap on row %s in column %s."),
    ("We could not read {} amounts as numbers. Check {}.",
     "We could not read %s amounts as numbers. Check %s."),
    ("We read '{}'. Sheet '{}' also looks like pay.*",
     "We read '%s'. Sheet '%s' also looks like pay. Check the month."),
    ("We skipped sheet '{}'. *",
     "We skipped sheet '%s'. Check the headings and formulas."),
    ("Sheet '{}' is hidden.*",
     "Sheet '%s' is hidden. Check which month to use."),
]
_PATTERNS = [(re.compile(re.escape(source).replace(r"\{\}", "(.*?)").replace(r"\*", ".*?"), re.S), target)
             for source, target in _MESSAGES]


def describe(env, reason):
    return env._(_REASONS.get(reason, "Not checked yet"))


def message(env, text):
    if 'looks private. Confirm' in text:
        return env._('Choose only columns that are not private.')
    if env.lang not in ('vi_VN', 'id_ID'):
        return text
    if text in _PLAIN:
        return env._(text)
    group = re.fullmatch(r"(\d+) cases\. (.*) See the review for the others\.", text, re.S)
    if group:
        return env._('%(count)s cases. %(example)s', count=group[1], example=message(env, group[2]))
    for pattern, template in _PATTERNS:
        match = pattern.fullmatch(text)
        if match:
            return env._(template, *match.groups())
    return env._('Check the rows and columns in this file.')
