"""Update ▶ Portfolio Export tab with entity cost split + group all-in rate.

Adds to the export:
  - Entity structuring breakdown (total / external / internal bps)
  - Group all-in rate (external entity costs only)
  - Entity route summary (count, routes used)
  - Partial-sale retained share & post-sale interest/EPS

Run AFTER: expand_entity_routes.py, split_entity_cost_view.py,
           build_multisale.py, build_ebit_share.py
"""

import openpyxl
from copy import copy

SRC = "/mnt/user-data/outputs/Henkel_MA_Financing_Model_teilverkauf_ccy.xlsx"
DST = SRC

wb = openpyxl.load_workbook(SRC)
ws = wb["▶ Portfolio Export"]

E3 = "'E3 · Cost & Schedule'"
E4 = "'E4 · KPIs & Funding'"
DI = "'1. Deal Inputs'"
MIX = "'3. Scenario & Mix'"
HS = "'Henkel Summary'"


def copy_style(src, dst):
    for attr in ("font", "alignment", "border", "fill", "number_format"):
        v = getattr(src, attr, None)
        if v:
            setattr(dst, attr, copy(v))


# ── Discover current layout ──────────────────────────────────────────
# The Portfolio Export tab is a label-value column layout.
# Find the last occupied row in column A (labels) and B (values).
last_row = 0
for r in range(1, 200):
    if ws.cell(r, 1).value is not None or ws.cell(r, 2).value is not None:
        last_row = r

print(f"Portfolio Export: last occupied row = {last_row}")
print("Current contents:")
for r in range(1, last_row + 1):
    a = ws.cell(r, 1).value
    b = ws.cell(r, 2).value
    if a or b:
        bstr = str(b)[:60] if b else ""
        print(f"  row {r}: {a} | {bstr}")


# ── Find or create the section for entity cost split ─────────────────

# Check if entity cost split already exists
has_split = False
for r in range(1, last_row + 1):
    v = ws.cell(r, 1).value
    if v and "external" in str(v).lower() and "entity" in str(v).lower():
        has_split = True
        break

if has_split:
    print("\nEntity cost split already present — skipping.")
else:
    # Find reference style from an existing data row
    ref_row = None
    for r in range(2, last_row + 1):
        if ws.cell(r, 2).value and isinstance(ws.cell(r, 2).value, str) and ws.cell(r, 2).value.startswith("="):
            ref_row = r
            break
    if not ref_row:
        ref_row = 2

    start = last_row + 2  # leave a blank row

    # ── Section header ──
    ws.cell(start, 1, "ENTITY COST SPLIT  (from Tab 3 entity routes)")
    if ref_row:
        copy_style(ws.cell(1, 1), ws.cell(start, 1))

    r = start + 1
    fields = [
        ("Entity count (filled routes)",
         f"=COUNTIF({MIX}!$A$64:$A$71,\"<>\")"),
        ("Entity structuring — TOTAL (bps, PP-weighted)",
         f"=IFERROR({E4}!$B$36,0)"),
        ("Entity structuring — EXTERNAL (bps, hedge + bank fee)",
         f"=IFERROR({E4}!$C$36,0)"),
        ("Entity structuring — INTERNAL (bps, IC margin + pool — group wash)",
         f"=IFERROR({E4}!$D$36,0)"),
        ("Blended entity-level all-in rate Y1 (%)",
         f"=IFERROR({E3}!$C$54,\"\")"),
        ("Group all-in rate Y1 (% — external entity costs only)",
         f"=IFERROR({E3}!$C$55,\"\")"),
        ("Blended entity-level all-in rate Y2 (%)",
         f"=IFERROR({E3}!$D$54,\"\")"),
        ("Group all-in rate Y2 (% — external entity costs only)",
         f"=IFERROR({E3}!$D$55,\"\")"),
    ]

    for label, formula in fields:
        ws.cell(r, 1, label)
        ws.cell(r, 2, formula)
        if ref_row:
            copy_style(ws.cell(ref_row, 1), ws.cell(r, 1))
            copy_style(ws.cell(ref_row, 2), ws.cell(r, 2))
        r += 1

    # ── Entity route detail (up to 8) ──
    r += 1
    ws.cell(r, 1, "ENTITY ROUTES (Tab 3 rows 64-71)")
    copy_style(ws.cell(1, 1), ws.cell(r, 1))
    r += 1

    ws.cell(r, 1, "Entity"); ws.cell(r, 2, "Country"); ws.cell(r, 3, "CCY")
    ws.cell(r, 4, "PP share"); ws.cell(r, 5, "Route"); ws.cell(r, 6, "Hedge")
    ws.cell(r, 7, "Total (bps)"); ws.cell(r, 8, "External (bps)"); ws.cell(r, 9, "Internal (bps)")
    for c in range(1, 10):
        copy_style(ws.cell(1, 1), ws.cell(r, c))
    r += 1

    for ent_row in range(64, 72):
        for c, src_c in enumerate([1, 2, 3, 4, 5, 6, 8, 9, 10], start=1):
            ws.cell(r, c, f"=IF({MIX}!$A${ent_row}=\"\",\"\",{MIX}!${chr(64+src_c)}${ent_row})")
        r += 1

    # ── Partial-sale summary ──
    r += 1
    ws.cell(r, 1, "PARTIAL SALES SUMMARY")
    copy_style(ws.cell(1, 1), ws.cell(r, 1))
    r += 1

    sale_fields = [
        ("Uniform stake sold (%)",
         f"=IFERROR({DI}!$B$57,0)"),
        ("Uniform sale event year",
         f"=IFERROR({DI}!$B$58,\"\")"),
        ("Retained share after uniform sale",
         f"=IFERROR(1-{DI}!$B$57,1)"),
        ("Targeted sales count",
         f"=COUNTIF({MIX}!$A$86:$A$91,\"<>\")"),
        ("Post-sale acquirer interest Y2 (Block ④, EUR mm)",
         f"=IFERROR({HS}!$D$64,\"\")"),
        ("Post-sale acquirer interest Y2 (Block ⑤, EUR mm)",
         f"=IFERROR({HS}!$D$76,\"\")"),
        ("Operating-earnings retained Y2 (Block ⑤, %)",
         f"=IFERROR({HS}!$D$79,\"\")"),
    ]

    for label, formula in sale_fields:
        ws.cell(r, 1, label)
        ws.cell(r, 2, formula)
        if ref_row:
            copy_style(ws.cell(ref_row, 1), ws.cell(r, 1))
            copy_style(ws.cell(ref_row, 2), ws.cell(r, 2))
        r += 1

    # ── Tax summary ──
    r += 1
    ws.cell(r, 1, "TAX SUMMARY")
    copy_style(ws.cell(1, 1), ws.cell(r, 1))
    r += 1

    tax_fields = [
        ("IC-loan lender jurisdiction",
         f"={E4}!$B$94"),
        ("Blended CIT (PP-weighted, %)",
         f"=IFERROR({E4}!$B$92,\"\")"),
        ("Effective WHT on IC interest (%)",
         f"=IFERROR({E4}!$B$93,\"\")"),
        ("Financing-shield rate USED (%)",
         f"=IFERROR({E4}!$B$96,\"\")"),
        ("Zinsschranke screen",
         f"=IFERROR({E4}!$B$95,\"\")"),
    ]

    for label, formula in tax_fields:
        ws.cell(r, 1, label)
        ws.cell(r, 2, formula)
        if ref_row:
            copy_style(ws.cell(ref_row, 1), ws.cell(r, 1))
            copy_style(ws.cell(ref_row, 2), ws.cell(r, 2))
        r += 1

    print(f"\nAdded entity cost split, partial-sale summary, and tax summary at rows {start}-{r-1}")


# ── SAVE ──────────────────────────────────────────────────────────────
wb.save(DST)
print(f"\nSaved → {DST}")
