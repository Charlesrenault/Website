"""Fix seven issues in the Henkel M&A Financing Model.

Fix 1: Wire E3 H120:H141 to check Tab 3 col I credit-spread override
       before falling back to the per-instrument blend.
       Bug: headline rate engine bypassed Tab 3 override → user types
       a spread override, structure comparison picks it up, headline doesn't.

Fix 2: Rewrite E4 B92/B93 to avoid implicit intersection.
       Bug: MATCH(array,...) inside SUMPRODUCT doesn't array-evaluate
       in non-365 Excel → only the first entity's tax rate is returned
       for all 8 entities, silently wrong.

Fix 3: Fix Deal Inputs B24 year-1 month factor for day-1 closings.
       Bug: May 1 → (12-5)/12 = 7/12 instead of 8/12.
       Fix: add +IF(DAY(B20)<=1,1,0) so "first of month" counts the
       full month (May 1 → 8 months, same as April 30).

Fix 4: Add entity structuring spread to structure comparison (E3 rows
       73-76).  Bug: headline rate C54 adds +$B$51/10000 (entity spread)
       but the comparison table below it does not → user sees different
       numbers for the same structure, misleading.

Fix 5: Add "External debt financing share (%)" input on Deal Inputs
       row 37.  New feature: scales Amount Raised (E3 B8) by the debt
       share.  Default 100% = fully debt-funded (no change to existing
       behaviour).

Fix 6: Add date-validation checks to the Acceptance Test tab.
       New feature: catches invalid closing dates (text like "31.04.2027")
       and closing < signing.

Fix 7: Add NES=0 / EBITDA=0 guards to E4 leverage & coverage formulas.
       Bug: when NES is empty, deal EBITDA = 0 → leverage divides by
       zero → #DIV/0! propagates to Dashboard.
"""

import openpyxl
from copy import copy

SRC = "/mnt/user-data/outputs/Henkel_MA_Financing_Model_teilverkauf_ccy.xlsx"
DST = SRC

wb = openpyxl.load_workbook(SRC)
di  = wb["1. Deal Inputs"]
e3  = wb["E3 · Cost & Schedule"]
e4  = wb["E4 · KPIs & Funding"]
at  = wb["✓ Acceptance Test"]

MIX = "'3. Scenario & Mix'"
TAX = "'Tax Reference'"
DI  = "'1. Deal Inputs'"
E1  = "'E1 · Rates & Spreads'"
E3S = "'E3 · Cost & Schedule'"
E4S = "'E4 · KPIs & Funding'"
E2  = "'E2 · Scenario & Plan'"


def copy_style(src, dst):
    for attr in ("font", "alignment", "border", "fill", "number_format"):
        v = getattr(src, attr, None)
        if v:
            setattr(dst, attr, copy(v))


# ═══════════════════════════════════════════════════════════════════════
# FIX 1 — Wire E3 H120:H141 to check Tab 3 col I credit-spread override
# ═══════════════════════════════════════════════════════════════════════
#
# Before: H120 = instrument-weighted blend of per-instrument credit
#   spreads (B120:G120), which each look up WSS Fin Instruments
#   directly, completely bypassing E1 column T and Tab 3 col I.
#
# After: H120 = IF Tab 3 col I has a numeric override for this
#   currency → use that (bps ÷ 10000).  ELSE → keep the existing
#   per-instrument blend.
#
# This makes the override "win" at the blended level, which is correct:
# a user typing 30 bps for USD on Tab 3 means "I know the spread for
# this currency; ignore the per-instrument book data."

print("Fix 1: wiring E3 H120:H141 to Tab 3 col I override …")

for r in range(120, 142):
    blend = (f"($B$42*B{r}+$B$43*C{r}+$B$44*D{r}"
             f"+$B$45*E{r}+$B$46*F{r}+$B$47*G{r})/$K$45")
    override_idx = f"INDEX({MIX}!$I$8:$I$29,MATCH($A{r},{MIX}!$A$8:$A$29,0))"
    formula = (
        f"=IF(ISNUMBER({override_idx}),"
        f"{override_idx}/10000,"
        f"IFERROR({blend},0))"
    )
    e3.cell(r, 8, formula)

print(f"  → {142-120} H-column formulas updated")


# ═══════════════════════════════════════════════════════════════════════
# FIX 2 — Rewrite E4 B92/B93 to avoid implicit intersection
# ═══════════════════════════════════════════════════════════════════════
#
# Before: SUMPRODUCT(shares, IFERROR(INDEX(tax, MATCH(array,...)),
#         fallback)) — MATCH receives an 8-element array.  In non-365
#         Excel this implicit-intersects to a single value.
#
# After: explicit 8-term sum where each MATCH takes a single cell.
#
# B92 = Σ (PP_share_i × CIT_rate_i) / Σ PP_share_i
# B93 = Σ (PP_share_i × IC_flag_i × WHT_rate_i)

print("Fix 2: rewriting E4 B92/B93 (no array MATCH) …")

# B92: blended CIT — each term is a single-cell MATCH
cit_terms = []
for r in range(64, 72):
    term = (f"{MIX}!$D${r}*IFERROR(INDEX({TAX}!$C$7:$C$21,"
            f"MATCH({MIX}!$B${r},{TAX}!$A$7:$A$21,0)),{DI}!$B$42)")
    cit_terms.append(term)

b92 = f"=IFERROR(({'+'.join(cit_terms)})/SUM({MIX}!$D$64:$D$71),{DI}!$B$42)"
e4.cell(92, 2, b92)

# B93: effective WHT — each term is a single-cell MATCH
wht_terms = []
for r in range(64, 72):
    term = (f"{MIX}!$D${r}*IF({MIX}!$E${r}=\"IC Loan\","
            f"IFERROR(INDEX({TAX}!$B$26:$P$40,"
            f"MATCH($B$94,{TAX}!$A$26:$A$40,0),"
            f"MATCH({MIX}!$B${r},{TAX}!$B$25:$P$25,0)),0),0)")
    wht_terms.append(term)

b93 = f"=IFERROR({'+'.join(wht_terms)},0)"
e4.cell(93, 2, b93)

# Also expand B98 completeness check to cover all 8 entities
# Current: checks G90:G91 (only 2).  We can't easily check 8 without
# helper rows, but we CAN verify that every entity country is found
# in the tax reference.  Rewrite as a direct SUMPRODUCT over Tab 3.
b98_new = (
    '=IF(SUMPRODUCT(({mix}!$A$64:$A$71<>"")'
    '*(COUNTIF({tax}!$A$7:$A$21,{mix}!$B$64:$B$71)=0))=0,'
    '"✓ all entity jurisdictions found in tax reference",'
    '"⚠ some entity countries missing from Tax Reference tab")'
).format(mix=MIX, tax=TAX)
e4.cell(98, 2, b98_new)

print(f"  → B92 formula: {len(b92)} chars")
print(f"  → B93 formula: {len(b93)} chars")


# ═══════════════════════════════════════════════════════════════════════
# FIX 3 — Time factor for day-1 closings
# ═══════════════════════════════════════════════════════════════════════

print("Fix 3: fixing DI B24 time factor for day-1 closings …")

di.cell(24, 2,
    f"=IF(NOT(ISNUMBER({DI}!$B$20)),\"⛔\","
    f"(12-MONTH({DI}!$B$20)+IF(DAY({DI}!$B$20)<=1,1,0))/12)")

di.cell(24, 4,
    "(12 − MONTH(closing) + day≤1 bonus) ÷ 12 — months remaining in "
    "year 1.  First-of-month closings count the full month "
    "(May 1 → 8/12, same as Apr 30 → 8/12).")


# ═══════════════════════════════════════════════════════════════════════
# FIX 4 — Add entity structuring spread to structure comparison
# ═══════════════════════════════════════════════════════════════════════
#
# The headline rate (C54) = base + credit_spread + entity_spread.
# The structure comparison table (rows 73-76) = base + credit_spread
# but was MISSING entity_spread.  Every formula ends with ,"") from
# the IFERROR wrapper; we insert +$B$51/10000 just before it.

print("Fix 4: adding entity spread to structure comparison (E3 73-76) …")

count_fix4 = 0
for row in range(73, 77):
    for col in range(3, 11):  # C through J
        f = e3.cell(row, col).value
        if f and isinstance(f, str) and f.startswith("=") and f.endswith(',"")'):
            new_f = f[:-4] + '+$B$51/10000,"")'
            e3.cell(row, col, new_f)
            count_fix4 += 1

print(f"  → {count_fix4} cells updated (4 structures × 8 years)")


# ═══════════════════════════════════════════════════════════════════════
# FIX 5 — Debt/equity financing share input
# ═══════════════════════════════════════════════════════════════════════
#
# New blue input at Deal Inputs B37: percentage, default 100%.
# E3 B8 (Amount Raised) multiplied by this share.
# Effect: at 70%, all financing costs scale to 70%.

print("Fix 5: adding debt/equity share input at DI B37 …")

from openpyxl.styles import Font, PatternFill, Alignment

BLUE_FONT  = Font(name="Arial", size=10, bold=True, color="0000FF")
YELLOW_BG  = PatternFill("solid", fgColor="FFF2CC")
GREY_FONT  = Font(name="Arial", size=8, italic=True, color="555555")
PCT_FMT    = "0%"

# A37: label
di.cell(37, 1, "External debt financing share (%)")
di.cell(37, 1).font = Font(name="Arial", size=9)

# B37: blue input, default 100%
di.cell(37, 2, 1.0)
di.cell(37, 2).font = BLUE_FONT
di.cell(37, 2).fill = YELLOW_BG
di.cell(37, 2).number_format = PCT_FMT
di.cell(37, 2).alignment = Alignment(horizontal="center")

# D37: guide note
di.cell(37, 4,
    "100% = fully debt-funded (default). 70% = 30% equity / 70% debt. "
    "Scales Amount Raised, fees, and leverage.")
di.cell(37, 4).font = GREY_FONT

# Modify E3 B8 to multiply by the debt share
# Current B8: =IFERROR(MAX(0, <formula>), "")
# New:        =IFERROR(MAX(0, <formula>) * IF(ISNUMBER(DI!B37), DI!B37, 1), "")
old_b8 = e3.cell(8, 2).value
assert old_b8 and old_b8.startswith("=IFERROR(") and old_b8.endswith(',"")')

# Insert multiplier before the closing ,"")
inner = old_b8[len("=IFERROR("):-len(',"")')  ]
new_b8 = f'=IFERROR({inner}*IF(ISNUMBER({DI}!$B$37),{DI}!$B$37,1),"")'
e3.cell(8, 2, new_b8)

# Update D8 note
e3.cell(8, 4,
    "← peak/initial DEBT need (a STOCK; never summed across years). "
    "Scaled by Deal Inputs B37 (debt/equity share). "
    "+refinancing if switched on (Deal Inputs B36).")

print(f"  → DI B37 = 100%, E3 B8 multiplied by debt share")


# ═══════════════════════════════════════════════════════════════════════
# FIX 6 — Date validation on Acceptance Test
# ═══════════════════════════════════════════════════════════════════════

print("Fix 6: adding date validation checks to AT tab …")

# Row 101: closing date is a valid Excel date
at.cell(101, 1, "Closing date is a valid Excel date (not text)")
at.cell(101, 2,
    f'=IF(NOT(ISNUMBER({DI}!$B$20)),'
    f'"❌ FAIL — closing date is text or empty (B20 = "&TEXT({DI}!$B$20,"@")&")",'
    f'"✅ PASS")')
at.cell(101, 3,
    "Text dates like '31.04.2027' are not recognised by Excel date "
    "functions → time factor, year headers, and horizon all break silently.")
copy_style(at.cell(100, 1), at.cell(101, 1))
copy_style(at.cell(100, 2), at.cell(101, 2))
copy_style(at.cell(100, 3), at.cell(101, 3))

# Row 102: closing >= signing
at.cell(102, 1, "Closing date ≥ Signing date")
at.cell(102, 2,
    f'=IF(OR(NOT(ISNUMBER({DI}!$B$20)),NOT(ISNUMBER({DI}!$B$19))),'
    f'"⚠ SKIP — dates not both numeric",'
    f'IF({DI}!$B$20<{DI}!$B$19,'
    f'"❌ FAIL — closing before signing",'
    f'"✅ PASS"))')
at.cell(102, 3,
    "Closing must follow signing; reversed dates flip the timeline.")
copy_style(at.cell(100, 1), at.cell(102, 1))
copy_style(at.cell(100, 2), at.cell(102, 2))
copy_style(at.cell(100, 3), at.cell(102, 3))

# Verify verdict range covers row 102
verdict = at.cell(5, 2).value
assert "$B$120" in verdict and 102 <= 120, \
    f"Verdict range doesn't cover row 102: {verdict}"

print("  → AT rows 101-102: date validity + closing ≥ signing")


# ═══════════════════════════════════════════════════════════════════════
# FIX 7 — NES=0 / EBITDA=0 guards on leverage & coverage
# ═══════════════════════════════════════════════════════════════════════
#
# When NES is empty, E2 C26 (deal EBITDA) = 0 → denominator = 0
# → #DIV/0!.  Add an IF(denom=0) guard inside the existing input gate.

print("Fix 7: adding EBITDA=0 guards to E4 B16-B18 …")

# B16: Leverage — GROSS
# Denominator = (B6 + E2!C26).  Guard: if that = 0, show message.
e4.cell(16, 2,
    f"=IF(OR(NOT(ISNUMBER({E4S}!$B$7)),NOT(ISNUMBER({E4S}!$B$6)),"
    f"NOT(Dashboard!$B$5)),\"— input required —\","
    f"IF(({E4S}!$B$6+{E2}!$C$26)=0,\"— no EBITDA —\","
    f"({E4S}!$B$7+{E3S}!$B$8)/({E4S}!$B$6+{E2}!$C$26)))")

# B17: Leverage — amortising
e4.cell(17, 2,
    f"=IF(OR(NOT(ISNUMBER({E4S}!$B$7)),NOT(ISNUMBER({E4S}!$B$6)),"
    f"NOT(Dashboard!$B$5)),\"— input required —\","
    f"IF(({E4S}!$B$6+{E2}!$C$26)=0,\"— no EBITDA —\","
    f"({E4S}!$B$7+{E3S}!$C$64)/({E4S}!$B$6+{E2}!$C$26)))")

# B18: Interest coverage — denominator = (B10 + E3!C65)
e4.cell(18, 2,
    f"=IF(OR(NOT(ISNUMBER({E4S}!$B$10)),NOT(ISNUMBER({E4S}!$B$6)),"
    f"NOT(Dashboard!$B$5)),\"— input required —\","
    f"IF(({E4S}!$B$10+{E3S}!$C$65)=0,\"— no interest —\","
    f"({E4S}!$B$6+{E2}!$C$26)/({E4S}!$B$10+{E3S}!$C$65)))")

# B19: Equity ratio — denominator = (B9 + DI!B15)
e4.cell(19, 2,
    f"=IF(OR(NOT(ISNUMBER({E4S}!$B$8)),NOT(ISNUMBER({E4S}!$B$9)),"
    f"NOT(Dashboard!$B$5)),\"— input required —\","
    f"IF(({E4S}!$B$9+{DI}!$B$15)=0,\"— no assets —\","
    f"{E4S}!$B$8/({E4S}!$B$9+{DI}!$B$15)))")

print("  → B16-B19: division-by-zero guards added")


# ═══════════════════════════════════════════════════════════════════════
# SAVE
# ═══════════════════════════════════════════════════════════════════════

wb.save(DST)

print()
print("All 7 fixes applied:")
print("  1. E3 H120:H141 — Tab 3 col I credit-spread override → headline")
print("  2. E4 B92/B93 — explicit 8-term sum (no implicit intersection)")
print("  3. DI B24 — day-1 closing month factor corrected")
print("  4. E3 rows 73-76 — entity spread added to structure comparison")
print("  5. DI B37 + E3 B8 — debt/equity share input (default 100%)")
print("  6. AT rows 101-102 — date validation checks")
print("  7. E4 B16-B19 — division-by-zero guards")
print(f"  Saved → {DST}")
