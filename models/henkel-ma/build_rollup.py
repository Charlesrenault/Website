"""Portfolio Rollup — consolidate multiple M&A case files into one overview.

Usage:
    python3 build_rollup.py /path/to/cases/        → all .xlsx in directory
    python3 build_rollup.py file1.xlsx file2.xlsx   → specific files
    python3 build_rollup.py /path/to/cases/ -o /path/to/output.xlsx

Each case file must be a copy of the Henkel M&A Financing Model,
opened and saved in Excel at least once so that cached values exist.

The rollup reads cached cell values (data_only=True) from known
locations in each workbook and writes one row per case into a
styled summary workbook.

Output: MA_Portfolio_Rollup.xlsx (in the first case's directory,
or override with -o).
"""

import sys
import os
import glob
import argparse
from datetime import datetime

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, numbers
from openpyxl.utils import get_column_letter


# ═══════════════════════════════════════════════════════════════════════
# Field definitions — (label, unit, sheet, cell_or_range, number_format)
#
# Each field maps to a fixed cell in the model.  The rollup reads
# data_only=True, so it gets the CACHED value Excel wrote on last save.
# Fields marked with (Y1…Y8) expand into 8 year columns.
# ═══════════════════════════════════════════════════════════════════════

# Single-value fields: (label, sheet_name, cell, number_format)
DEAL_FIELDS = [
    ("Project name",          "1. Deal Inputs", "B7",  None),
    ("Enterprise Value",      "1. Deal Inputs", "B9",  '#,##0'),
    ("Currency",              "1. Deal Inputs", "B10", None),
    ("Purchase price (EV+adj)","1. Deal Inputs","B15", '#,##0'),
    ("Signing",               "1. Deal Inputs", "B19", 'DD.MM.YYYY'),
    ("Closing",               "1. Deal Inputs", "B20", 'DD.MM.YYYY'),
    ("Payment",               "1. Deal Inputs", "B21", 'DD.MM.YYYY'),
    ("Horizon (years)",       "1. Deal Inputs", "B40", '0'),
    ("Financing structure",   "1. Deal Inputs", "B29", None),
    ("Debt share (%)",        "1. Deal Inputs", "B37", '0%'),
    ("Tax rate",              "1. Deal Inputs", "B42", '0.0%'),
    ("Shares (m)",            "1. Deal Inputs", "B44", '#,##0'),
]

FINANCING_FIELDS = [
    ("Amount raised (EUR mm)", "E3 · Cost & Schedule", "B8",  '#,##0.0'),
    ("Year-1 month factor",    "E3 · Cost & Schedule", "B24", '0.00'),  # via DI ref
    ("Upfront fee rate",       "E3 · Cost & Schedule", "B49", '0.00%'),
    ("Entity spread total (bps)","E3 · Cost & Schedule","B51", '0'),
    ("Entity spread ext. (bps)","E3 · Cost & Schedule", "B52", '0'),
]

KPI_FIELDS = [
    ("Leverage — GROSS",          "E4 · KPIs & Funding", "B16", '0.0x'),
    ("Leverage — amortising",     "E4 · KPIs & Funding", "B17", '0.0x'),
    ("Interest coverage",         "E4 · KPIs & Funding", "B18", '0.0x'),
    ("Equity ratio",              "E4 · KPIs & Funding", "B19", '0.0%'),
    ("Financial headroom (EUR mm)","E4 · KPIs & Funding","B20", '#,##0'),
]

TAX_FIELDS = [
    ("IC-loan lender",        "E4 · KPIs & Funding", "B94", None),
    ("Blended CIT (%)",       "E4 · KPIs & Funding", "B92", '0.0%'),
    ("Effective WHT (%)",     "E4 · KPIs & Funding", "B93", '0.0%'),
    ("Financing-shield rate", "E4 · KPIs & Funding", "B96", '0.0%'),
]

# Multi-year fields: (label, sheet_name, row, start_col_letter, number_format)
# Columns C through J = years 1–8
YEAR_FIELDS = [
    ("All-in rate (%)",       "E3 · Cost & Schedule", 54, 'C', '0.00%'),
    ("Group all-in rate (%)", "E3 · Cost & Schedule", 55, 'C', '0.00%'),
    ("Interest expense (mm)", "E3 · Cost & Schedule", 65, 'C', '#,##0.0'),
    ("Net fin. result (mm)",  "E3 · Cost & Schedule", 70, 'C', '#,##0.0'),
    ("EPS impact (€/sh)",     "E4 · KPIs & Funding",  57, 'C', '0.0000'),
]

# How many year columns to include (max 8)
MAX_YEARS = 8


# ═══════════════════════════════════════════════════════════════════════
# Styling constants
# ═══════════════════════════════════════════════════════════════════════

FONT_NAME = "Arial"
HEADER_FONT = Font(name=FONT_NAME, size=9, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="1F3864")
SECTION_FONT = Font(name=FONT_NAME, size=9, bold=True, color="1F3864")
SECTION_FILL = PatternFill("solid", fgColor="D6E4F0")
DATA_FONT = Font(name=FONT_NAME, size=9)
GREY_FONT = Font(name=FONT_NAME, size=8, italic=True, color="888888")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center")
LEFT = Alignment(horizontal="left", vertical="center")


# ═══════════════════════════════════════════════════════════════════════
# Reader — extract values from one case file
# ═══════════════════════════════════════════════════════════════════════

def read_case(filepath):
    """Read all rollup fields from a single case .xlsx (cached values)."""
    wb = openpyxl.load_workbook(filepath, data_only=True, read_only=True)
    result = {"_file": os.path.basename(filepath)}

    def get(sheet_name, cell_ref):
        try:
            ws = wb[sheet_name]
            return ws[cell_ref].value
        except (KeyError, TypeError):
            return None

    # Single-value fields
    for label, sheet, cell, fmt in DEAL_FIELDS + FINANCING_FIELDS + KPI_FIELDS + TAX_FIELDS:
        result[label] = get(sheet, cell)

    # Multi-year fields
    for label, sheet, row, start_col, fmt in YEAR_FIELDS:
        start_idx = openpyxl.utils.column_index_from_string(start_col)
        years = []
        for y in range(MAX_YEARS):
            val = get(sheet, f"{get_column_letter(start_idx + y)}{row}")
            years.append(val)
        result[label] = years

    # Acceptance test verdict
    try:
        ws_at = wb["✓ Acceptance Test"]
        verdict = ws_at["B5"].value
        result["AT verdict"] = verdict
    except (KeyError, TypeError):
        result["AT verdict"] = None

    # Currency mix — top 3 currencies by share
    try:
        ws_mix = wb["3. Scenario & Mix"]
        ccys = []
        for r in range(8, 30):
            ccy = ws_mix.cell(r, 1).value
            share = ws_mix.cell(r, 3).value
            if ccy and share and isinstance(share, (int, float)) and share > 0:
                ccys.append((ccy, share))
        ccys.sort(key=lambda x: -x[1])
        result["Currency mix"] = ", ".join(
            f"{c} {s:.0%}" for c, s in ccys[:4]
        ) if ccys else "—"
    except (KeyError, TypeError):
        result["Currency mix"] = "—"

    # Entity route summary
    try:
        ws_mix = wb["3. Scenario & Mix"]
        routes = []
        for r in range(64, 72):
            name = ws_mix.cell(r, 1).value
            route = ws_mix.cell(r, 5).value
            ccy = ws_mix.cell(r, 3).value
            if name:
                routes.append(f"{name} ({ccy}, {route})")
        result["Entity routes"] = "; ".join(routes) if routes else "—"
        result["Entity count"] = len(routes)
    except (KeyError, TypeError):
        result["Entity routes"] = "—"
        result["Entity count"] = 0

    wb.close()
    return result


# ═══════════════════════════════════════════════════════════════════════
# Writer — build the rollup workbook
# ═══════════════════════════════════════════════════════════════════════

def build_rollup(cases, output_path):
    """Write a styled rollup workbook from a list of case dicts."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Portfolio Overview"

    # ── Build column layout ──
    # Row 1 = section headers (merged), Row 2 = field labels, Row 3+ = data
    # Layout: File | DEAL INFO ... | FINANCING ... | KPIs ... | TAX ... | YEAR 1 ... YEAR 8

    columns = []  # list of (section, label, fmt, key, year_idx_or_None)

    for label, _, _, fmt in DEAL_FIELDS:
        columns.append(("DEAL", label, fmt, label, None))
    columns.append(("DEAL", "Currency mix", None, "Currency mix", None))

    for label, _, _, fmt in FINANCING_FIELDS:
        columns.append(("FINANCING", label, fmt, label, None))

    for label, _, _, fmt in KPI_FIELDS:
        columns.append(("KPIs", label, fmt, label, None))

    for label, _, _, fmt in TAX_FIELDS:
        columns.append(("TAX", label, fmt, label, None))

    columns.append(("ENTITIES", "Count", '0', "Entity count", None))
    columns.append(("ENTITIES", "Routes", None, "Entity routes", None))

    # Year-by-year fields: group by year
    for y in range(MAX_YEARS):
        yr_label = f"Y{y+1}"
        for label, _, _, _, fmt in YEAR_FIELDS:
            short = label.split("(")[0].strip()
            columns.append((yr_label, short, fmt, label, y))

    columns.append(("QA", "AT verdict", None, "AT verdict", None))

    # ── Row 1: section headers ──
    col = 2  # col 1 = file name
    ws.cell(1, 1, "Case file")
    ws.cell(1, 1).font = HEADER_FONT
    ws.cell(1, 1).fill = HEADER_FILL
    ws.cell(1, 1).border = BORDER

    current_section = None
    section_start = 2
    for i, (section, label, fmt, key, yidx) in enumerate(columns):
        c = i + 2
        if section != current_section:
            if current_section is not None and c - 1 > section_start:
                ws.merge_cells(start_row=1, start_column=section_start,
                               end_row=1, end_column=c - 1)
            current_section = section
            section_start = c
            ws.cell(1, c, section)
            ws.cell(1, c).font = HEADER_FONT
            ws.cell(1, c).fill = HEADER_FILL
            ws.cell(1, c).alignment = CENTER
        ws.cell(1, c).border = BORDER
    # Close last section
    last_c = len(columns) + 1
    if last_c > section_start:
        ws.merge_cells(start_row=1, start_column=section_start,
                       end_row=1, end_column=last_c)

    # ── Row 2: field labels ──
    ws.cell(2, 1, "File")
    ws.cell(2, 1).font = SECTION_FONT
    ws.cell(2, 1).fill = SECTION_FILL
    ws.cell(2, 1).border = BORDER

    for i, (section, label, fmt, key, yidx) in enumerate(columns):
        c = i + 2
        ws.cell(2, c, label)
        ws.cell(2, c).font = SECTION_FONT
        ws.cell(2, c).fill = SECTION_FILL
        ws.cell(2, c).alignment = CENTER
        ws.cell(2, c).border = BORDER

    # ── Data rows ──
    for row_idx, case in enumerate(cases, start=3):
        ws.cell(row_idx, 1, case["_file"])
        ws.cell(row_idx, 1).font = DATA_FONT
        ws.cell(row_idx, 1).border = BORDER
        ws.cell(row_idx, 1).alignment = LEFT

        for col_idx, (section, label, fmt, key, yidx) in enumerate(columns):
            c = col_idx + 2
            cell = ws.cell(row_idx, c)

            if yidx is not None:
                vals = case.get(key)
                val = vals[yidx] if vals and yidx < len(vals) else None
            else:
                val = case.get(key)

            if val is None:
                cell.value = "—"
                cell.font = GREY_FONT
            elif isinstance(val, str) and val.startswith("—"):
                cell.value = val
                cell.font = GREY_FONT
            else:
                cell.value = val
                cell.font = DATA_FONT

            if fmt and val is not None and not isinstance(val, str):
                if fmt == '0.0x':
                    cell.number_format = '0.0'
                    if isinstance(val, (int, float)):
                        cell.value = val
                else:
                    cell.number_format = fmt

            cell.border = BORDER
            cell.alignment = CENTER

    # ── Column widths ──
    ws.column_dimensions['A'].width = 28
    for i, (section, label, fmt, key, yidx) in enumerate(columns):
        c = i + 2
        cl = get_column_letter(c)
        if key in ("Entity routes", "Currency mix"):
            ws.column_dimensions[cl].width = 40
        elif key in ("Financing structure", "Project name"):
            ws.column_dimensions[cl].width = 18
        elif yidx is not None:
            ws.column_dimensions[cl].width = 13
        else:
            ws.column_dimensions[cl].width = 15

    # ── Freeze panes ──
    ws.freeze_panes = "B3"

    # ── Metadata sheet ──
    ws2 = wb.create_sheet("Rollup Info")
    ws2["A1"] = "Generated"
    ws2["B1"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    ws2["A2"] = "Cases"
    ws2["B2"] = len(cases)
    ws2["A3"] = "Source files"
    for i, case in enumerate(cases):
        ws2.cell(4 + i, 1, case["_file"])

    ws2["A7"] = "Note"
    ws2["B7"] = (
        "Values are cached from each case file's last Excel save. "
        "If a cell shows '—', open the case file in Excel, recalculate "
        "(Ctrl+Alt+F9), save, and re-run this script."
    )
    for r in range(1, 8):
        ws2.cell(r, 1).font = Font(name=FONT_NAME, size=9, bold=True)
        ws2.cell(r, 2).font = Font(name=FONT_NAME, size=9)

    wb.save(output_path)
    return output_path


# ═══════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Consolidate Henkel M&A case files into a portfolio rollup.")
    parser.add_argument("inputs", nargs="+",
                        help="Case .xlsx files, or a directory containing them")
    parser.add_argument("-o", "--output", default=None,
                        help="Output file path (default: MA_Portfolio_Rollup.xlsx "
                             "next to the first input)")
    args = parser.parse_args()

    # Resolve input files
    files = []
    for inp in args.inputs:
        if os.path.isdir(inp):
            found = sorted(glob.glob(os.path.join(inp, "*.xlsx")))
            found = [f for f in found if "Rollup" not in os.path.basename(f)]
            files.extend(found)
        elif os.path.isfile(inp) and inp.endswith(".xlsx"):
            files.append(inp)
        else:
            print(f"⚠ Skipping: {inp}")

    if not files:
        print("No .xlsx files found.")
        sys.exit(1)

    # Default output path
    if args.output:
        output = args.output
    else:
        output = os.path.join(os.path.dirname(files[0]) or ".",
                              "MA_Portfolio_Rollup.xlsx")

    print(f"Reading {len(files)} case file(s):")
    cases = []
    for f in files:
        print(f"  → {os.path.basename(f)} …", end=" ")
        try:
            case = read_case(f)
            proj = case.get("Project name", "?")
            ev = case.get("Enterprise Value", "?")
            print(f"OK ({proj}, EV={ev})")
            cases.append(case)
        except Exception as e:
            print(f"SKIP ({e})")

    if not cases:
        print("No valid cases read.")
        sys.exit(1)

    path = build_rollup(cases, output)
    print(f"\n✅ Portfolio rollup written: {path}")
    print(f"   {len(cases)} case(s), {len(DEAL_FIELDS) + len(FINANCING_FIELDS) + len(KPI_FIELDS) + len(TAX_FIELDS) + len(YEAR_FIELDS) * MAX_YEARS + 4} columns")


if __name__ == "__main__":
    main()
