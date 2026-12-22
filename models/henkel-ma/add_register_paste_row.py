"""Add a horizontal Register-compatible paste row to ▶ Portfolio Export.

After running, the Portfolio Export tab has a single row (row 3) whose
columns A–AI match the Register layout exactly.  The user opens the case
model in Excel, selects row 3, copies (Ctrl+C), goes to the Rollup
Register, clicks the target row, and Paste Values (Ctrl+Shift+V).

Each cell is a formula pulling from the right tab in the model.
Fields the model cannot know (Target name, Status, PPA, target
debt/cash) are left blank for manual entry.

Run AFTER all other model scripts, on the finished .xlsx.

Usage:
    python3 -I add_register_paste_row.py
    python3 -I add_register_paste_row.py -f /path/to/model.xlsx
"""

import argparse
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

DEFAULT_SRC = "/mnt/user-data/outputs/Henkel_MA_Financing_Model_teilverkauf_ccy.xlsx"

FONT_NAME = "Arial"
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)

# Sheet name references (quoted for formulas)
DI  = "'1. Deal Inputs'"
MIX = "'3. Scenario & Mix'"
E1  = "'E1 · Rates & Spreads'"
E3  = "'E3 · Cost & Schedule'"
E4  = "'E4 · KPIs & Funding'"
HS  = "'Henkel Summary'"

# ═══════════════════════════════════════════════════════════════════════
# Register column mapping: (col_letter, header, formula_or_None, fmt)
#
# formula_or_None:
#   - string → Excel formula referencing model tabs
#   - None   → left blank (user enters manually after pasting)
#
# These MUST match build_rollup.py REG_COLS exactly.
# ═══════════════════════════════════════════════════════════════════════

PASTE_COLS = [
    # -- DEAL INFO --
    ("A",  "Project",
     f"=IFERROR({DI}!$B$7,\"\")", None),
    ("B",  "Target",
     None, None),  # manual
    ("C",  "Status",
     None, None),  # manual: Announced / Signed / Closed / Integrated
    ("D",  "Signing yr",
     f"=IFERROR(YEAR({DI}!$B$19),\"\")", "0"),
    ("E",  "Closing yr",
     f"=IFERROR(YEAR({DI}!$B$20),\"\")", "0"),
    ("F",  "EV/PP ccy",
     f"=IFERROR({DI}!$B$10,\"\")", None),
    ("G",  "EV/PP (EURmm)",
     f"=IFERROR({DI}!$B$15,\"\")", "#,##0"),
    ("H",  "Amount raised (EURmm)",
     f"=IFERROR({E3}!$B$8,\"\")", "#,##0"),
    ("I",  "Dom. fin ccy",
     f"=IFERROR({DI}!$B$10,\"\")", None),  # dominant = deal ccy
    # -- RATES --
    ("J",  "All-in rate Y1",
     f"=IFERROR({E3}!$C$54,\"\")", "0.00%"),
    ("K",  "Credit spread (bps)",
     f"=IFERROR({MIX}!$I$8,\"\")", "0.0"),  # first entity credit spread
    ("L",  "Fin cost Y1 (EURmm)",
     f"=IFERROR({E3}!$C$65,\"\")", "#,##0.0"),
    ("M",  "Fin cost cum (EURmm)",
     f"=IFERROR(SUM({E3}!$C$65:$J$65),\"\")", "#,##0.0"),
    # -- EPS --
    ("N",  "EPS impact Y1",
     f"=IFERROR({E4}!$C$57,\"\")", "0.0000"),
    ("O",  "Adj window (yrs)",
     f"=IFERROR({DI}!$B$40,\"\")", "0"),
    ("P",  "Fin add-back Σwin",
     f"=IFERROR({E4}!$B$62,\"\")", "0.0000"),  # cumulative add-back
    ("Q",  "Whole-deal Σwin",
     f"=IFERROR({E4}!$B$63,\"\")", "0.0000"),
    # -- DEAL ECONOMICS --
    ("R",  "Shares (m)",
     f"=IFERROR({DI}!$B$44,\"\")", "#,##0"),
    ("S",  "Deal EBITDA Y1 (EURmm)",
     f"=IFERROR({DI}!$B$46,\"\")", "#,##0"),
    ("T",  "Interest Y1 (EURmm)",
     f"=IFERROR({E3}!$C$65,\"\")", "#,##0.0"),
    # -- TAX --
    ("U",  "Shield CIT",
     f"=IFERROR({E4}!$B$92,\"\")", "0.0%"),
    ("V",  "Eff WHT",
     f"=IFERROR({E4}!$B$93,\"\")", "0.0%"),
    # -- FX --
    ("W",  "FX-open share",
     f"=IFERROR({E4}!$B$80,\"\")", "0.0%"),
    # -- BASIS --
    ("X",  "Basis",
     "=\"Plan\"", None),
    ("Y",  "Act-plan var (€/sh)",
     "=0", "0.0000"),
    # -- NFP --
    ("Z",  "Tgt debt (EURmm)",
     None, "#,##0"),  # manual
    ("AA", "Tgt cash (EURmm)",
     None, "#,##0"),  # manual
    ("AB", "Group NFP (EURmm)",
     None, "#,##0"),  # formula in Register — leave blank here
    # -- PPA --
    ("AC", "PPA step-up (EURmm)",
     None, "#,##0"),  # manual
    ("AD", "PPA amort/yr (EURmm)",
     None, "#,##0.0"),  # manual
    ("AE", "PPA EPS add-back (€/sh)",
     None, "0.0000"),  # manual
    ("AF", "Total M&A add-back (€/sh)",
     None, "0.0000"),  # formula in Register — leave blank here
    # -- NEW FIELDS --
    ("AG", "Debt share (%)",
     f"=IFERROR({DI}!$B$37,\"\")", "0%"),
    ("AH", "Entity ext (bps)",
     f"=IFERROR({E3}!$B$52,\"\")", "0.0"),
    ("AI", "Entity int (bps)",
     f"=IFERROR({E3}!$B$51-{E3}!$B$52,\"\")", "0.0"),
]


def add_paste_row(filepath):
    wb = openpyxl.load_workbook(filepath)

    if "\u25b6 Portfolio Export" not in wb.sheetnames:
        print("ERROR: Sheet '\u25b6 Portfolio Export' not found.")
        print(f"  Available sheets: {wb.sheetnames}")
        wb.close()
        return

    ws = wb["\u25b6 Portfolio Export"]

    # ── Check if paste row already exists ──
    marker = ws.cell(1, 1).value
    if marker and "REGISTER PASTE ROW" in str(marker):
        print("Register paste row already present — overwriting.")

    # ── Row 1: section title ──
    hdr_fill = PatternFill("solid", fgColor="E65100")
    hdr_font = Font(name=FONT_NAME, size=9, bold=True, color="FFFFFF")

    ws.cell(1, 1, "\u25b6  REGISTER PASTE ROW  \u2014  select row 3, copy, paste-values into Rollup Register")
    ws.cell(1, 1).font = hdr_font
    ws.cell(1, 1).fill = hdr_fill
    ws.cell(1, 1).alignment = Alignment(horizontal="left", vertical="center")

    # ── Row 2: column headers (match Register) ──
    label_font = Font(name=FONT_NAME, size=8, bold=True, color="E65100")
    label_fill = PatternFill("solid", fgColor="FFF3E0")

    for col_letter, header, _, _ in PASTE_COLS:
        ci = openpyxl.utils.column_index_from_string(col_letter)
        c = ws.cell(2, ci, header)
        c.font = label_font
        c.fill = label_fill
        c.alignment = CENTER
        c.border = BORDER
        ws.column_dimensions[col_letter].width = max(
            len(header) + 2, 10
        )

    # ── Row 3: formulas / blanks ──
    formula_fill = PatternFill("solid", fgColor="E8F5E9")  # green = formula
    manual_fill  = PatternFill("solid", fgColor="BBDEFB")  # blue = you type
    skip_fill    = PatternFill("solid", fgColor="F5F5F5")  # grey = Register formula

    for col_letter, header, formula, fmt in PASTE_COLS:
        ci = openpyxl.utils.column_index_from_string(col_letter)
        c = ws.cell(3, ci)

        if col_letter in ("AB", "AF"):
            # These are formula columns in the Register — skip
            c.value = ""
            c.fill = skip_fill
        elif formula:
            c.value = formula
            c.fill = formula_fill
        else:
            c.value = ""
            c.fill = manual_fill

        c.font = Font(name=FONT_NAME, size=9)
        c.alignment = CENTER
        c.border = BORDER
        if fmt:
            c.number_format = fmt

    # ── Row 4: legend ──
    ws.cell(4, 1, "\U0001f7e2 = formula (auto)    \U0001f535 = you fill manually    \u2b1c = Register formula (leave blank)")
    ws.cell(4, 1).font = Font(name=FONT_NAME, size=8, italic=True, color="888888")

    # ── Save ──
    wb.save(filepath)
    print(f"\u2705 Register paste row added to '\u25b6 Portfolio Export' (row 3)")
    print(f"   {sum(1 for _, _, f, _ in PASTE_COLS if f)} formula fields, "
          f"{sum(1 for _, _, f, _ in PASTE_COLS if f is None and _ not in ('AB', 'AF'))} manual fields")
    print(f"   Saved \u2192 {filepath}")
    wb.close()


def main():
    parser = argparse.ArgumentParser(
        description="Add Register-compatible paste row to Portfolio Export tab.")
    parser.add_argument(
        "-f", "--file", default=DEFAULT_SRC,
        help="Model .xlsx file path")
    args = parser.parse_args()

    add_paste_row(args.file)


if __name__ == "__main__":
    main()
