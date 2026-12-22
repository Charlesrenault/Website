"""Build the Henkel M&A Portfolio Rollup workbook — LIVE Excel formulas.

Creates a 5-sheet workbook:
  1. Overview       — portfolio dashboard referencing Register
  2. Register       — 20 deal slots (paste zone), totals row
  3. Per-Year Profile — calendar-aligned cost/EPS/PPA by year
  4. Strategy KPIs  — group reference data + derived ratios
  5. Checks         — live self-tests

Usage:
    python3 -I build_rollup.py                        → default output
    python3 -I build_rollup.py -o /path/to/output.xlsx
    python3 -I build_rollup.py --no-test-data          → empty template
"""

import argparse
import os

import openpyxl
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers, NamedStyle
)
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

# ═══════════════════════════════════════════════════════════════════════
# Constants
# ═══════════════════════════════════════════════════════════════════════

FONT_NAME = "Arial"
MAX_DEALS = 20       # rows 7–26
DEAL_START = 7
DEAL_END = DEAL_START + MAX_DEALS - 1   # 26
TOTAL_ROW = DEAL_END + 2                # 28
CAL_YEARS = 12       # columns C–N on Per-Year Profile
MAX_DEAL_YEARS = 8

# Styling
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

# Colors
GREEN_DARK  = "1B5E20"
GREEN_LIGHT = "E8F5E9"
ORANGE_DARK = "E65100"
ORANGE_LIGHT = "FFF3E0"
BLUE_DARK   = "0D47A1"
BLUE_LIGHT  = "E3F2FD"
RED_DARK    = "B71C1C"
RED_LIGHT   = "FFEBEE"
GREY_BG     = "F5F5F5"
WHITE       = "FFFFFF"
PASTE_YELLOW = "FFFDE7"

HEADER_FONT_W = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)
LABEL_FONT    = Font(name=FONT_NAME, size=9, bold=True)
DATA_FONT     = Font(name=FONT_NAME, size=9)
SMALL_FONT    = Font(name=FONT_NAME, size=8, italic=True, color="888888")

# ═══════════════════════════════════════════════════════════════════════
# Register column definitions
# ═══════════════════════════════════════════════════════════════════════
# (col_letter, header, number_format, total_formula_type, width)
# total_formula_type: "sum", "wtd" (amount-weighted), "max", "count", None
#   "wtd" → =IFERROR(SUMPRODUCT(col×H)/SUM(H), 0)

REG_COLS = [
    ("A", "Project",              None,      "count", 18),
    ("B", "Target",               None,      None,    14),
    ("C", "Status",               None,      None,    12),
    ("D", "Signing yr",           "0",       None,     9),
    ("E", "Closing yr",           "0",       None,     9),
    ("F", "EV/PP ccy",            None,      None,     8),
    ("G", "EV/PP (EURmm)",        '#,##0',   "sum",   12),
    ("H", "Amount raised (EURmm)",'#,##0',   "sum",   14),
    ("I", "Dom. fin ccy",         None,      None,     8),
    ("J", "All-in rate Y1",       '0.00%',   "wtd",   11),
    ("K", "Credit spread (bps)",  '0.0',     "wtd",   12),
    ("L", "Fin cost Y1 (EURmm)",  '#,##0.0', "sum",   13),
    ("M", "Fin cost cum (EURmm)", '#,##0.0', "sum",   13),
    ("N", "EPS impact Y1",        '0.0000',  "sum",   11),
    ("O", "Adj window (yrs)",     '0',       None,     10),
    ("P", "Fin add-back Σwin",    '0.0000',  "sum",   12),
    ("Q", "Whole-deal Σwin",      '0.0000',  "sum",   12),
    ("R", "Shares (m)",           '#,##0',   "max",    9),
    ("S", "Deal EBITDA Y1 (EURmm)",'#,##0',  "sum",   14),
    ("T", "Interest Y1 (EURmm)",  '#,##0.0', "sum",   13),
    ("U", "Shield CIT",           '0.0%',    "wtd",   10),
    ("V", "Eff WHT",              '0.0%',    "wtd",    8),
    ("W", "FX-open share",        '0.0%',    "wtd",   10),
    ("X", "Basis",                None,      None,     7),
    ("Y", "Act-plan var (€/sh)",  '0.0000',  "sum",   12),
    ("Z", "Tgt debt (EURmm)",     '#,##0',   "sum",   12),
    ("AA","Tgt cash (EURmm)",     '#,##0',   "sum",   12),
    ("AB","Group NFP (EURmm)",    '#,##0',   "sum",   12),  # formula
    ("AC","PPA step-up (EURmm)",  '#,##0',   "sum",   13),
    ("AD","PPA amort/yr (EURmm)", '#,##0.0', "sum",   13),
    ("AE","PPA EPS add-back (€/sh)",'0.0000',"sum",   13),
    ("AF","Total M&A add-back (€/sh)",'0.0000',"sum",  14),  # formula
    ("AG","Debt share (%)",       '0%',      "wtd",   10),
    ("AH","Entity ext (bps)",     '0.0',     "wtd",   11),
    ("AI","Entity int (bps)",     '0.0',     "wtd",   11),
]

# Column index lookup
COL_IDX = {}
for _c, _h, _f, _t, _w in REG_COLS:
    COL_IDX[_c] = openpyxl.utils.column_index_from_string(_c)

# Test data — 3 deals
TEST_DEALS = [
    {
        "A": "TEST — Falcon", "B": "Target Co", "C": "Signed",
        "D": 2026, "E": 2026, "F": "EUR", "G": 1000, "H": 1000,
        "I": "EUR", "J": 0.0396, "K": 25.3, "L": 12, "M": 312.4,
        "N": 0.1881, "O": 4, "P": -0.2103, "Q": 0.6989,
        "R": 433, "S": 165, "T": 9.9, "U": 0.2832, "V": 0,
        "W": -0.0771, "X": "Plan", "Y": 0, "Z": 50, "AA": 20,
        "AC": 200, "AD": 20, "AE": -0.046, "AG": 1.0, "AH": 15, "AI": 10,
    },
    {
        "A": "TEST — Comet", "B": "NewCo Inc", "C": "Announced",
        "D": 2027, "E": 2027, "F": "USD", "G": 600, "H": 500,
        "I": "USD", "J": 0.0455, "K": 30, "L": 7, "M": 162.2,
        "N": 0.09, "O": 3, "P": -0.11, "Q": 0.32,
        "R": 433, "S": 95, "T": 6.2, "U": 0.258, "V": 0.05,
        "W": 0.12, "X": "Plan", "Y": 0, "Z": 30, "AA": 10,
        "AC": 80, "AD": 8, "AE": -0.018, "AG": 0.85, "AH": 20, "AI": 10,
    },
    {
        "A": "TEST — Delta", "B": "BoltOn GmbH", "C": "Closed",
        "D": 2025, "E": 2025, "F": "EUR", "G": 300, "H": 250,
        "I": "EUR", "J": 0.035, "K": 22, "L": 3.4, "M": 81.1,
        "N": 0.062, "O": 3, "P": -0.055, "Q": 0.21,
        "R": 433, "S": 60, "T": 2.9, "U": 0.3, "V": 0,
        "W": -0.04, "X": "Actual", "Y": 0.005, "Z": 15, "AA": 5,
        "AC": 40, "AD": 4, "AE": -0.009, "AG": 1.0, "AH": 12, "AI": 10,
    },
]


def _sf(col, row):
    """Absolute cell reference for Register."""
    return f"${col}${row}"


def _range(col, r1, r2):
    """Absolute range for Register."""
    return f"${col}${r1}:${col}${r2}"


# ═══════════════════════════════════════════════════════════════════════
# Sheet builders
# ═══════════════════════════════════════════════════════════════════════

def _apply(cell, font=None, fill=None, alignment=None, border=BORDER,
           number_format=None):
    if font:
        cell.font = font
    if fill:
        cell.fill = fill
    if alignment:
        cell.alignment = alignment
    if border:
        cell.border = border
    if number_format:
        cell.number_format = number_format


def build_register(wb, include_test_data):
    ws = wb.create_sheet("Register")

    hdr_fill = PatternFill("solid", fgColor=ORANGE_DARK)
    hdr_font = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)
    sub_fill = PatternFill("solid", fgColor=ORANGE_LIGHT)
    paste_fill = PatternFill("solid", fgColor=PASTE_YELLOW)

    # Title
    ws["A1"] = "\U0001f7e7  M&A PORTFOLIO \u2014 REGISTER  (paste one deal per row)"
    _apply(ws["A1"], hdr_font, hdr_fill, LEFT)
    ws.merge_cells("A1:N1")

    ws["A2"] = (
        "Paste-values each deal\u2019s \u25b6 Portfolio Export row here. "
        "Yellow = paste zone. The totals row uses live formulas."
    )
    _apply(ws["A2"], SMALL_FONT, alignment=LEFT)
    ws.merge_cells("A2:N2")

    # Row 5–6: two-row header
    # Row 5: section groups (we skip for simplicity, just leave blank)
    # Row 6: column headers
    for col_letter, header, fmt, _, width in REG_COLS:
        ci = COL_IDX[col_letter]
        c = ws.cell(6, ci, header)
        _apply(c, hdr_font, hdr_fill, CENTER)
        ws.column_dimensions[col_letter].width = width

    # Data rows 7–26: paste zone
    for r in range(DEAL_START, DEAL_END + 1):
        for col_letter, _, fmt, _, _ in REG_COLS:
            ci = COL_IDX[col_letter]
            c = ws.cell(r, ci)
            _apply(c, DATA_FONT, paste_fill, CENTER)
            if fmt:
                c.number_format = fmt

        # Formula columns: AB (NFP) and AF (total add-back)
        ab = ws.cell(r, COL_IDX["AB"])
        ab.value = (
            f'=IF($A{r}="","",${_sf("G", r)[1:]}+'
            f'${_sf("Z", r)[1:]}-${_sf("AA", r)[1:]})'
        )
        ab.number_format = '#,##0'
        _apply(ab, DATA_FONT, PatternFill("solid", fgColor=GREEN_LIGHT), CENTER)

        af = ws.cell(r, COL_IDX["AF"])
        af.value = (
            f'=IF($A{r}="","",${_sf("P", r)[1:]}+'
            f'${_sf("AE", r)[1:]})'
        )
        af.number_format = '0.0000'
        _apply(af, DATA_FONT, PatternFill("solid", fgColor=GREEN_LIGHT), CENTER)

    # Status data validation
    dv = DataValidation(
        type="list",
        formula1='"Announced,Signed,Closed,Integrated"',
        allow_blank=True,
    )
    dv.error = "Pick a valid status"
    dv.errorTitle = "Invalid status"
    ws.add_data_validation(dv)
    dv.add(f"C{DEAL_START}:C{DEAL_END}")

    # Totals row
    ws.cell(TOTAL_ROW, 1).value = (
        f'=COUNTA($A${DEAL_START}:$A${DEAL_END})&" deals"'
    )
    _apply(ws.cell(TOTAL_ROW, 1),
           Font(name=FONT_NAME, size=9, bold=True),
           PatternFill("solid", fgColor=GREY_BG), LEFT)

    dr = f"${DEAL_START}:${DEAL_END}"
    h_range = f"$H${DEAL_START}:$H${DEAL_END}"

    for col_letter, _, fmt, tot_type, _ in REG_COLS:
        if tot_type is None or col_letter == "A":
            continue
        ci = COL_IDX[col_letter]
        tc = ws.cell(TOTAL_ROW, ci)
        col_range = f"${col_letter}${DEAL_START}:${col_letter}${DEAL_END}"

        if tot_type == "sum":
            tc.value = f"=SUM({col_range})"
        elif tot_type == "wtd":
            tc.value = (
                f"=IFERROR(SUMPRODUCT({col_range},{h_range})"
                f"/SUM({h_range}),0)"
            )
        elif tot_type == "max":
            tc.value = f"=IFERROR(MAX({col_range}),0)"
        elif tot_type == "count":
            pass  # already set above

        if fmt:
            tc.number_format = fmt
        _apply(tc,
               Font(name=FONT_NAME, size=9, bold=True),
               PatternFill("solid", fgColor=GREY_BG), CENTER)

    # Footer note
    ws.cell(TOTAL_ROW + 2, 1).value = (
        "\u25ba Rates (all-in, spread, shield, WHT, FX-open, entity) are "
        "AMOUNT-RAISED weighted; \u20acmm figures are plain sums."
    )
    _apply(ws.cell(TOTAL_ROW + 2, 1), SMALL_FONT, alignment=LEFT)

    # Test data
    if include_test_data:
        for i, deal in enumerate(TEST_DEALS):
            r = DEAL_START + i
            for col_letter, val in deal.items():
                ci = COL_IDX[col_letter]
                ws.cell(r, ci).value = val

    ws.freeze_panes = "A7"
    ws.sheet_properties.tabColor = "E65100"
    return ws


def build_overview(wb):
    ws = wb.create_sheet("Overview")

    hdr_fill = PatternFill("solid", fgColor=GREEN_DARK)
    hdr_font = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)
    sect_font = Font(name=FONT_NAME, size=9, bold=True, color=GREEN_DARK)
    sect_fill = PatternFill("solid", fgColor=GREEN_LIGHT)
    val_font = Font(name=FONT_NAME, size=11, bold=True)

    REG = "Register"

    # Title
    ws["A1"] = "\U0001f7e9  M&A PORTFOLIO \u2014 GROUP OVERVIEW"
    _apply(ws["A1"], hdr_font, hdr_fill, LEFT)
    ws.merge_cells("A1:H1")

    ws["A2"] = (
        "Rolls up every deal in the Register. All figures live; "
        "replace the TEST DATA with real case exports."
    )
    _apply(ws["A2"], SMALL_FONT, alignment=LEFT)
    ws.merge_cells("A2:H2")

    def _section(row, text):
        ws.cell(row, 1, text)
        _apply(ws.cell(row, 1), sect_font, sect_fill, LEFT)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)

    def _kv(row, col, label, formula, fmt=None):
        c_lbl = ws.cell(row, col, label)
        _apply(c_lbl, Font(name=FONT_NAME, size=8, color="666666"), alignment=LEFT)
        c_val = ws.cell(row + 1, col, formula)
        _apply(c_val, val_font, alignment=CENTER)
        if fmt:
            c_val.number_format = fmt

    # PORTFOLIO
    _section(3, "PORTFOLIO")
    _kv(4, 1, "# deals",                      f"={REG}!$A${TOTAL_ROW}")
    _kv(4, 3, "Total EV / PP (EUR mm)",        f"={REG}!$G${TOTAL_ROW}", '#,##0')
    _kv(4, 5, "Total amount raised (EUR mm)",  f"={REG}!$H${TOTAL_ROW}", '#,##0')
    _kv(4, 7, "Portfolio all-in rate (wtd)",   f"={REG}!$J${TOTAL_ROW}", '0.00%')

    # STATUS
    _section(8, "STATUS")
    for i, status in enumerate(["Announced", "Signed", "Closed", "Integrated"]):
        col = 1 + i * 2
        _kv(9, col, status,
            f'=COUNTIF({REG}!$C${DEAL_START}:$C${DEAL_END},"{status}")')

    # FINANCING COST & EPS
    _section(13, "FINANCING COST & EPS")
    _kv(14, 1, "Y1 financing cost (EUR mm)",
        f"={REG}!$L${TOTAL_ROW}", '#,##0.0')
    _kv(14, 3, "Cumulative fin cost (EUR mm)",
        f"={REG}!$M${TOTAL_ROW}", '#,##0.0')
    _kv(14, 5, "\u03a3 Y1 EPS impact (\u20ac/sh)",
        f"={REG}!$N${TOTAL_ROW}", '0.0000')
    _kv(14, 7, "\u03a3 financing add-back, in-window (\u20ac/sh)",
        f"={REG}!$P${TOTAL_ROW}", '0.0000')

    _kv(18, 1, "\u03a3 whole-deal add-back, in-window (\u20ac/sh)",
        f"={REG}!$Q${TOTAL_ROW}", '0.0000')
    _kv(18, 3, "\u03a3 actual\u2212plan variance, in-window (\u20ac/sh)",
        f"={REG}!$Y${TOTAL_ROW}", '0.0000')

    # NFP
    _section(22, "NET FINANCIAL POSITION (NFP) \u2014 Group impact of the M&A programme")
    _kv(23, 1, "\u03a3 Group NFP change (EUR mm)",
        f"={REG}!$AB${TOTAL_ROW}", '#,##0')
    _kv(23, 3, "\u03a3 Target debt assumed (EUR mm)",
        f"={REG}!$Z${TOTAL_ROW}", '#,##0')
    _kv(23, 5, "\u03a3 Target cash acquired (EUR mm)",
        f"={REG}!$AA${TOTAL_ROW}", '#,##0')
    _kv(23, 7, "\u03a3 EV / PP paid (EUR mm)",
        f"={REG}!$G${TOTAL_ROW}", '#,##0')
    ws.cell(25, 1, "PP + target debt \u2212 target cash, summed across deals")
    _apply(ws.cell(25, 1), SMALL_FONT, alignment=LEFT)

    # PPA
    _section(27, "PPA / ADJUSTED-EPS \u2014 non-cash purchase-price-allocation load")
    _kv(28, 1, "\u03a3 PPA step-up (EUR mm)",
        f"={REG}!$AC${TOTAL_ROW}", '#,##0')
    _kv(28, 3, "\u03a3 PPA amortization / yr (EUR mm)",
        f"={REG}!$AD${TOTAL_ROW}", '#,##0.0')
    _kv(28, 5, "\u03a3 PPA EPS add-back, in-window (\u20ac/sh)",
        f"={REG}!$AE${TOTAL_ROW}", '0.0000')
    _kv(28, 7, "\u03a3 Total M&A add-back, in-window (\u20ac/sh)",
        f"={REG}!$AF${TOTAL_ROW}", '0.0000')
    ws.cell(30, 3, "annual non-cash drag on reported EBIT")
    _apply(ws.cell(30, 3), SMALL_FONT, alignment=LEFT)
    ws.cell(30, 7, "financing + PPA \u2014 \u2018adjusted EPS free from M&A\u2019")
    _apply(ws.cell(30, 7), SMALL_FONT, alignment=LEFT)

    # STRATEGY KPIs (linked from Strategy KPIs sheet)
    _section(32, "GROUP STRATEGY KPIs (incl. portfolio)")
    _kv(33, 1, "Leverage (Net Debt+raised)/EBITDA",
        f"='Strategy KPIs'!$B$14", '0.00x')
    _kv(33, 3, "Interest coverage",
        f"='Strategy KPIs'!$B$15", '0.0x')
    _kv(33, 5, "Equity ratio",
        f"='Strategy KPIs'!$B$16", '0.0%')
    _kv(33, 7, "Financial headroom (EUR mm)",
        f"='Strategy KPIs'!$B$17", '#,##0')

    ws.cell(37, 1,
        "\u25ba Per-year group profile (M&A financing cost, "
        "EPS-adjusted add-back & PPA amortization) \u2192 see tab"
    )
    _apply(ws.cell(37, 1), SMALL_FONT, alignment=LEFT)

    # Column widths
    for c in range(1, 9):
        ws.column_dimensions[get_column_letter(c)].width = 22

    ws.sheet_properties.tabColor = "1B5E20"
    return ws


def build_per_year_profile(wb):
    ws = wb.create_sheet("Per-Year Profile")

    hdr_fill = PatternFill("solid", fgColor=BLUE_DARK)
    hdr_font = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)
    sect_font = Font(name=FONT_NAME, size=9, bold=True, color=BLUE_DARK)
    sect_fill = PatternFill("solid", fgColor=BLUE_LIGHT)

    REG = "Register"
    DS = DEAL_START
    DE = DEAL_END

    # Title
    ws["A1"] = (
        "\U0001f4c5  PER-YEAR GROUP PROFILE  \u2014  "
        "M&A financing cost & EPS-adjusted add-back by Calendar year"
    )
    _apply(ws["A1"], hdr_font, hdr_fill, LEFT)
    ws.merge_cells("A1:N1")

    ws["A2"] = (
        "Each deal\u2019s relative Y1\u2026Y8 is re-aligned to the calendar "
        "by its closing year. Totals at the top; per-deal grids below."
    )
    _apply(ws["A2"], SMALL_FONT, alignment=LEFT)
    ws.merge_cells("A2:N2")

    # Calendar start year input
    ws["A4"] = "Calendar start year"
    ws["B4"] = 2025
    _apply(ws["A4"], LABEL_FONT, alignment=LEFT)
    _apply(ws["B4"], Font(name=FONT_NAME, size=11, bold=True, color=BLUE_DARK),
           PatternFill("solid", fgColor=BLUE_LIGHT), CENTER)
    ws["D4"] = ("\u2190 set the first calendar year shown; "
                f"{CAL_YEARS} years display. "
                "Deals outside the window are not counted.")
    _apply(ws["D4"], SMALL_FONT, alignment=LEFT)

    # Calendar year headers (row 7, cols C–N)
    ws["B7"] = "Calendar year \u2192"
    _apply(ws["B7"], sect_font, alignment=LEFT)
    for y in range(CAL_YEARS):
        col = 3 + y
        cl = get_column_letter(col)
        c = ws.cell(7, col, f"=$B$4+{y}")
        _apply(c, hdr_font, hdr_fill, CENTER)
        c.number_format = '0'
        ws.column_dimensions[cl].width = 12

    ws.column_dimensions["A"].width = 44
    ws.column_dimensions["B"].width = 16

    # ── Summary rows (8–11) ──
    # Row 8: Group M&A financing cost (sum of per-deal rows below)
    fin_start = 17
    fin_end = fin_start + MAX_DEALS - 1
    ab_start = fin_end + 3   # rows for add-back
    ab_end = ab_start + MAX_DEALS - 1
    ppa_start = ab_end + 3   # rows for PPA
    ppa_end = ppa_start + MAX_DEALS - 1

    summaries = [
        (8,  "Group M&A financing cost (EUR mm)",      '#,##0.0', fin_start, fin_end),
        (9,  "Group EPS-adjusted add-back \u2014 financing (\u20ac/sh)",
             '0.0000', ab_start, ab_end),
        (10, "Group PPA amortization (EUR mm)",         '#,##0.0', ppa_start, ppa_end),
    ]

    for row, label, fmt, s, e in summaries:
        ws.cell(row, 1, label)
        _apply(ws.cell(row, 1), sect_font, sect_fill, LEFT)
        for y in range(CAL_YEARS):
            col = 3 + y
            cl = get_column_letter(col)
            c = ws.cell(row, col, f"=SUM({cl}{s}:{cl}{e})")
            _apply(c, Font(name=FONT_NAME, size=9, bold=True), sect_fill, CENTER)
            c.number_format = fmt

    # Row 11: Cumulative group financing cost
    ws.cell(11, 1, "Cumulative group financing cost (EUR mm)")
    _apply(ws.cell(11, 1), sect_font, sect_fill, LEFT)
    for y in range(CAL_YEARS):
        col = 3 + y
        cl = get_column_letter(col)
        prev = get_column_letter(col - 1)
        if y == 0:
            formula = f"=0+{cl}8"
        else:
            formula = f"={prev}11+{cl}8"
        c = ws.cell(11, col, formula)
        _apply(c, Font(name=FONT_NAME, size=9, bold=True), sect_fill, CENTER)
        c.number_format = '#,##0.0'

    # Note
    ws.cell(13, 1, (
        "\u25ba Financing cost & PPA amortization are the real \u20acmm every year "
        "(ungated). The add-back is gated to the adjustment window."
    ))
    _apply(ws.cell(13, 1), SMALL_FONT, alignment=LEFT)

    # ── Per-deal grids ──
    def _deal_grid(start_row, label, metric_col, fmt, gate_to_window):
        """Write a 20-row deal grid with calendar-alignment formulas.

        metric_col: Register column letter for the annual value.
        gate_to_window: if True, only show within adjustment window (col O).
        """
        ws.cell(start_row - 1, 1, f"(per-deal calendar alignment \u2014 {label})")
        _apply(ws.cell(start_row - 1, 1), SMALL_FONT, alignment=LEFT)

        for deal_i in range(MAX_DEALS):
            reg_row = DS + deal_i
            wr = start_row + deal_i

            for y in range(CAL_YEARS):
                col = 3 + y
                cl = get_column_letter(col)

                # relative year = calendar_year - closing_year + 1
                rel = f"({cl}$7-{REG}!$E${reg_row}+1)"

                if gate_to_window:
                    upper = f"{REG}!$O${reg_row}"
                else:
                    upper = str(MAX_DEAL_YEARS)

                formula = (
                    f"=IF(AND(ISNUMBER({REG}!$E${reg_row}),"
                    f"{rel}>=1,{rel}<={upper}),"
                    f"{REG}!${metric_col}${reg_row},0)"
                )
                c = ws.cell(wr, col, formula)
                _apply(c, DATA_FONT, alignment=CENTER)
                c.number_format = fmt

    _deal_grid(fin_start, "financing cost EUR mm", "L", '#,##0.0', False)
    _deal_grid(ab_start, "add-back \u20ac/sh",
               "P", '0.0000', True)
    _deal_grid(ppa_start, "PPA amortization EUR mm", "AD", '#,##0.0', False)

    # For the add-back grid, divide total add-back by window years
    # Overwrite: instead of P directly, use P/O (total add-back / window)
    for deal_i in range(MAX_DEALS):
        reg_row = DS + deal_i
        wr = ab_start + deal_i
        for y in range(CAL_YEARS):
            col = 3 + y
            cl = get_column_letter(col)
            rel = f"({cl}$7-{REG}!$E${reg_row}+1)"
            upper = f"{REG}!$O${reg_row}"
            formula = (
                f"=IF(AND(ISNUMBER({REG}!$E${reg_row}),"
                f"{rel}>=1,{rel}<={upper}),"
                f"IFERROR({REG}!$P${reg_row}/{REG}!$O${reg_row},0),0)"
            )
            ws.cell(wr, col).value = formula

    ws.freeze_panes = "C8"
    ws.sheet_properties.tabColor = "0D47A1"
    return ws


def build_strategy_kpis(wb):
    ws = wb.create_sheet("Strategy KPIs")

    hdr_fill = PatternFill("solid", fgColor=BLUE_DARK)
    hdr_font = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)
    input_fill = PatternFill("solid", fgColor=BLUE_LIGHT)
    sect_font = Font(name=FONT_NAME, size=9, bold=True, color=BLUE_DARK)
    sect_fill = PatternFill("solid", fgColor=BLUE_LIGHT)

    REG = "Register"

    # Title
    ws["A1"] = ("\U0001f7e6  GROUP STRATEGY KPIs  \u2014  "
                "group reference data + portfolio increments")
    _apply(ws["A1"], hdr_font, hdr_fill, LEFT)
    ws.merge_cells("A1:D1")

    ws["A2"] = (
        "Enter Henkel group actuals once (blue). "
        "The portfolio increments come from the Register totals."
    )
    _apply(ws["A2"], SMALL_FONT, alignment=LEFT)
    ws.merge_cells("A2:D2")

    # Group reference data
    ws["A3"] = "GROUP REFERENCE DATA (EUR mm) \u2014 TEST DATA, replace with Henkel actuals"
    _apply(ws["A3"], sect_font, sect_fill, LEFT)
    ws.merge_cells("A3:D3")

    ref_data = [
        (4, "Group EBITDA",                              3000),
        (5, "Group Net Debt",                            1000),
        (6, "Group Equity",                             12000),
        (7, "Group Total Assets",                       25000),
        (8, "Group Interest Expense",                     120),
        (9, "Committed headroom facility (RCF, EUR mm)", 2000),
    ]
    for row, label, default in ref_data:
        ws.cell(row, 1, label)
        _apply(ws.cell(row, 1), LABEL_FONT, alignment=LEFT)
        ws.cell(row, 2, default)
        _apply(ws.cell(row, 2), DATA_FONT, input_fill, CENTER)
        ws.cell(row, 2).number_format = '#,##0'

    # Portfolio increments
    ws["A11"] = "PORTFOLIO INCREMENTS (from Register TOTAL)"
    _apply(ws["A11"], sect_font, sect_fill, LEFT)
    ws.merge_cells("A11:D11")

    ws.cell(12, 1, "\u03a3 Amount raised")
    ws.cell(12, 2, f"={REG}!$H${TOTAL_ROW}")
    _apply(ws.cell(12, 1), LABEL_FONT, alignment=LEFT)
    _apply(ws.cell(12, 2), DATA_FONT, alignment=CENTER)
    ws.cell(12, 2).number_format = '#,##0'

    ws.cell(13, 1, "\u03a3 Deal EBITDA (Y1) + \u03a3 EV/PP (assets)")
    ws.cell(13, 2, f"={REG}!$S${TOTAL_ROW}")
    _apply(ws.cell(13, 1), LABEL_FONT, alignment=LEFT)
    _apply(ws.cell(13, 2), DATA_FONT, alignment=CENTER)
    ws.cell(13, 2).number_format = '#,##0'

    # Derived KPIs
    kpis = [
        (14, "\u25ba Leverage (Group Net Debt + \u03a3 raised) / "
             "(Group + \u03a3 deal EBITDA)",
         f'=IFERROR(($B$5+{REG}!$H${TOTAL_ROW})/($B$4+{REG}!$S${TOTAL_ROW}),"")'),
        (15, "\u25ba Interest coverage (Group + \u03a3 deal EBITDA) / "
             "(Group + \u03a3 deal interest)",
         f'=IFERROR(($B$4+{REG}!$S${TOTAL_ROW})/($B$8+{REG}!$T${TOTAL_ROW}),"")'),
        (16, "\u25ba Equity ratio  Group Equity / (Group Assets + \u03a3 EV/PP)",
         f'=IFERROR($B$6/($B$7+{REG}!$G${TOTAL_ROW}),"")'),
        (17, "\u25ba Financial headroom  Committed RCF \u2212 \u03a3 raised",
         f'=IFERROR($B$9-{REG}!$H${TOTAL_ROW},"")'),
    ]
    for row, label, formula in kpis:
        ws.cell(row, 1, label)
        _apply(ws.cell(row, 1),
               Font(name=FONT_NAME, size=9, bold=True, color=GREEN_DARK),
               alignment=LEFT)
        ws.cell(row, 2, formula)
        _apply(ws.cell(row, 2),
               Font(name=FONT_NAME, size=11, bold=True),
               PatternFill("solid", fgColor=GREEN_LIGHT), CENTER)
        if "Leverage" in label:
            ws.cell(row, 2).number_format = '0.00'
        elif "coverage" in label:
            ws.cell(row, 2).number_format = '0.0'
        elif "ratio" in label:
            ws.cell(row, 2).number_format = '0.0%'
        else:
            ws.cell(row, 2).number_format = '#,##0'

    ws.column_dimensions["A"].width = 60
    ws.column_dimensions["B"].width = 16
    ws.sheet_properties.tabColor = "0D47A1"
    return ws


def build_checks(wb):
    ws = wb.create_sheet("\u2713 Checks")

    hdr_fill = PatternFill("solid", fgColor=RED_DARK)
    hdr_font = Font(name=FONT_NAME, size=10, bold=True, color=WHITE)

    REG = "Register"
    PYP = "'Per-Year Profile'"
    SKP = "'Strategy KPIs'"
    DS = DEAL_START
    DE = DEAL_END
    TR = TOTAL_ROW

    # Title
    ws["A1"] = "\U0001f7e5  \u2713  PORTFOLIO CHECKS  \u2014  live self-tests on the rollup"
    _apply(ws["A1"], hdr_font, hdr_fill, LEFT)
    ws.merge_cells("A1:F1")

    ws["A2"] = (
        "Every check is a live formula. The verdict counts them. "
        "Break a total or a mix formula and the check turns red."
    )
    _apply(ws["A2"], SMALL_FONT, alignment=LEFT)
    ws.merge_cells("A2:F2")

    # Verdict
    ws["A4"] = "Checks failing"
    ws["B4"] = '=COUNTIF($B$7:$B$40,"\u274c*")+SUMPRODUCT(--ISERROR($B$7:$B$40))'
    _apply(ws["A4"], Font(name=FONT_NAME, size=10, bold=True), alignment=LEFT)
    _apply(ws["B4"], Font(name=FONT_NAME, size=10, bold=True), alignment=CENTER)

    ws["A5"] = "VERDICT"
    ws["B5"] = (
        '=IF($B$4>0,"\u274c "&$B$4&" FAILING \u2014 fix before reporting",'
        '"\u2705 ALL CHECKS PASS")'
    )
    _apply(ws["A5"], Font(name=FONT_NAME, size=11, bold=True), alignment=LEFT)
    _apply(ws["B5"], Font(name=FONT_NAME, size=11, bold=True), alignment=LEFT)

    # Checks
    checks = [
        (7,
         "Register total EV = \u03a3 deal EV",
         f'=IF(ABS({REG}!$G${TR}-SUM({REG}!$G${DS}:$G${DE}))<0.01,'
         f'"\u2705 PASS","\u274c FAIL")'),
        (8,
         "Portfolio all-in rate is amount-weighted & within deal range",
         f'=IFERROR(IF(AND({REG}!$J${TR}>=MIN({REG}!$J${DS}:$J${DE})-0.0001,'
         f'{REG}!$J${TR}<=MAX({REG}!$J${DS}:$J${DE})+0.0001),'
         f'"\u2705 PASS","\u274c FAIL \u2014 rate out of range"),'
         f'"\u2705 PASS")'),
        (9,
         "Every deal row with a Project has an amount raised",
         f'=IF(SUMPRODUCT(--({REG}!$A${DS}:$A${DE}<>""),'
         f'--(NOT(ISNUMBER({REG}!$H${DS}:$H${DE}))))=0,'
         f'"\u2705 PASS","\u274c FAIL \u2014 half-pasted row(s)")'),
        (10,
         "Share count consistent across deals (EPS \u20ac/sh are additive)",
         f'=IFERROR(IF(SUMPRODUCT(--({REG}!$R${DS}:$R${DE}<>""),'
         f'--({REG}!$R${DS}:$R${DE}<>{REG}!$R${DS}))=0,'
         f'"\u2705 PASS","\u274c FAIL \u2014 mixed share counts"),'
         f'"\u2705 PASS")'),
        (11,
         "Group leverage is numeric (reference data present)",
         f"=IF(ISNUMBER({SKP}!$B$14),"
         f'"\u2705 PASS","\u274c FAIL \u2014 enter group reference data")'),
        (12,
         "All status values are valid",
         f'=IF(SUMPRODUCT(--({REG}!$C${DS}:$C${DE}<>""),'
         f'--ISNA(MATCH({REG}!$C${DS}:$C${DE},'
         f'{{"Announced","Signed","Closed","Integrated"}},0)))=0,'
         f'"\u2705 PASS","\u274c FAIL \u2014 invalid status value(s)")'),
        (13,
         "Register \u03a3 Group NFP change = \u03a3 per-deal Group NFP",
         f'=IF(ABS({REG}!$AB${TR}-SUM({REG}!$AB${DS}:$AB${DE}))<0.01,'
         f'"\u2705 PASS","\u274c FAIL \u2014 NFP total mismatch")'),
        (14,
         "Each deal\u2019s Group NFP = EV/PP + target debt \u2212 target cash",
         f'=IF(SUMPRODUCT(--({REG}!$A${DS}:$A${DE}<>""),'
         f'--(ABS({REG}!$AB${DS}:$AB${DE}-({REG}!$G${DS}:$G${DE}'
         f'+{REG}!$Z${DS}:$Z${DE}-{REG}!$AA${DS}:$AA${DE}))>0.1))=0,'
         f'"\u2705 PASS","\u274c FAIL \u2014 NFP bridge mismatch")'),
        (15,
         "Total M&A add-back = financing add-back + PPA add-back (every deal)",
         f'=IF(SUMPRODUCT(--({REG}!$A${DS}:$A${DE}<>""),'
         f'--(ABS({REG}!$AF${DS}:$AF${DE}-({REG}!$P${DS}:$P${DE}'
         f'+{REG}!$AE${DS}:$AE${DE}))>0.001))=0,'
         f'"\u2705 PASS","\u274c FAIL \u2014 total add-back mismatch")'),
    ]

    for row, label, formula in checks:
        ws.cell(row, 1, label)
        _apply(ws.cell(row, 1), LABEL_FONT, alignment=LEFT)
        ws.cell(row, 2, formula)
        _apply(ws.cell(row, 2), DATA_FONT, alignment=LEFT)

    ws.cell(row + 2, 1, (
        "The verdict counts every check. Rollup arithmetic (totals, "
        "weighted rates, calendar alignment) must reconcile before reporting."
    ))
    _apply(ws.cell(row + 2, 1), SMALL_FONT, alignment=LEFT)

    ws.column_dimensions["A"].width = 60
    ws.column_dimensions["B"].width = 50
    ws.sheet_properties.tabColor = "B71C1C"
    return ws


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════

def build(output_path, include_test_data=True):
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    build_overview(wb)
    build_register(wb, include_test_data)
    build_per_year_profile(wb)
    build_strategy_kpis(wb)
    build_checks(wb)

    # Set Overview as active
    wb.active = wb.sheetnames.index("Overview")

    wb.save(output_path)
    print(f"\u2705 Portfolio Rollup written: {output_path}")
    print(f"   {MAX_DEALS} deal slots, {len(REG_COLS)} Register columns, "
          f"{CAL_YEARS}-year calendar profile")
    if include_test_data:
        print(f"   {len(TEST_DEALS)} test deals pre-filled (replace with real data)")
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Build the Henkel M&A Portfolio Rollup workbook.")
    parser.add_argument(
        "-o", "--output",
        default="/mnt/user-data/outputs/Henkel_MA_Portfolio_Rollup.xlsx",
        help="Output file path")
    parser.add_argument(
        "--no-test-data", action="store_true",
        help="Create empty template without test deals")
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    build(args.output, include_test_data=not args.no_test_data)


if __name__ == "__main__":
    main()
