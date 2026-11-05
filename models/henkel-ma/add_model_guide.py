"""Add in-file documentation + mirror instrument weights on Deal Inputs.

STRUCTURAL CHANGE:
  Deal Inputs: new section with 6 instrument weight inputs (blue cells)
               + short explanation paragraph.
  Tab 3:       B54:B59 become formulas reading from Deal Inputs.
               (The rest of the instrument table — tenor, fix/float, fees,
               undrawn %, life — stays on Tab 3 since it's structural.)
  E3:          Already reads from Tab 3 → no change needed.
               Chain: Deal Inputs → Tab 3 B54:B59 → E3 B42:B47 → K42:K45

DOCUMENTATION:
  📘 Manual:   Extends the existing guide with new sections covering:
               - Financing structure selector (D9 options — now 5 including Long Float)
               - Instrument weighting and customisation
               - Target-plan source (2 options: Build-up vs Paste)
               - Entity routes
               - Rate decomposition
  Dashboard:   inline note near D9
  Tab 3:       inline notes near instrument table and entity routes

Run AFTER the main build and all enhancement scripts.
"""

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from copy import copy

SRC = "/mnt/user-data/outputs/Henkel_MA_Financing_Model_teilverkauf_ccy.xlsx"
DST = SRC

wb = openpyxl.load_workbook(SRC)

FONT = "Arial"
def F(sz=10, b=False, color="000000", it=False):
    return Font(name=FONT, size=sz, bold=b, color=color, italic=it)

BLUE = "0000FF"; GREEN = "008000"; GREY = "555555"; WHITE = "FFFFFF"
HEADERBG = PatternFill("solid", fgColor="1F3864")
BANDBG   = PatternFill("solid", fgColor="EEF3FA")
YELLOW   = PatternFill("solid", fgColor="FFF2CC")
OKBG     = PatternFill("solid", fgColor="E2EFDA")
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
PCT1 = "0.0%"

DI_REF = "'1. Deal Inputs'"


def put(ws, row, col, value, font=None, fill_c=None, num=None,
        align=None, wrap=False, border=False, merge_to=None):
    c = ws.cell(row, col)
    c.value = value
    c.font = font or F()
    if fill_c:
        c.fill = fill_c
    if num:
        c.number_format = num
    if align or wrap:
        c.alignment = Alignment(horizontal=align, vertical="top", wrap_text=wrap)
    if border:
        c.border = BORDER
    if merge_to:
        ws.merge_cells(start_row=row, start_column=col,
                        end_row=row, end_column=merge_to)
    return c


def section_header(ws, row, text, merge_to=10):
    put(ws, row, 1, text, F(12, True, WHITE), HEADERBG, wrap=True, merge_to=merge_to)

def sub_header(ws, row, text, merge_to=10):
    put(ws, row, 1, text, F(10, True), BANDBG, wrap=True, merge_to=merge_to)

def guide_line(ws, row, text, col=1, merge_to=10, bold=False, italic=False):
    put(ws, row, col, text,
        F(9, bold, GREY if italic else "000000", italic),
        wrap=True, merge_to=merge_to)


# ═══════════════════════════════════════════════════════════════════════
# PART 1 — ADD INSTRUMENT WEIGHTS TO DEAL INPUTS
# ═══════════════════════════════════════════════════════════════════════

ws_di = wb["1. Deal Inputs"]
ws_mix = wb["3. Scenario & Mix"]

# The 6 instruments with their Tab 3 source rows
INSTRUMENTS = [
    ("Bond",               54),
    ("Term Loan",          55),
    ("RCF",                56),
    ("Intercompany Loan",  57),
    ("Commercial Paper",   58),
    ("Schuldschein",       59),
]

# ── Discover last row on Deal Inputs ─────────────────────────────────
last_di = 0
for r in range(1, 200):
    for c in range(1, 8):
        if ws_di.cell(r, c).value is not None:
            last_di = r
print(f"Deal Inputs: last occupied row = {last_di}")

# ── Check if instrument section already exists ───────────────────────
has_inst = False
for r in range(1, last_di + 5):
    v = ws_di.cell(r, 1).value
    if v and "INSTRUMENT" in str(v).upper() and "WEIGHT" in str(v).upper():
        has_inst = True
        print("Instrument weight section already on Deal Inputs — skipping.")
        break

# Row addresses for DI weight cells
di_weight_rows = {}

if not has_inst:
    # ── Read current weight values from Tab 3 ────────────────────────
    current_weights = {}
    for name, t3r in INSTRUMENTS:
        val = ws_mix.cell(t3r, 2).value
        if isinstance(val, (int, float)):
            current_weights[name] = val
        else:
            current_weights[name] = 0
        print(f"  Tab 3 B{t3r} ({name}): {current_weights[name]}")

    # ── Place instrument weight section on Deal Inputs ───────────────
    start = last_di + 2

    # Section header
    put(ws_di, start, 1,
        "► INSTRUMENT MIX WEIGHTS  —  what % of financing each instrument carries",
        F(10, True, WHITE), HEADERBG, merge_to=5)
    r = start + 1

    # Explanation paragraph
    put(ws_di, r, 1,
        "When Dashboard D9 = \"(instrument mix)\", these weights control "
        "the blend.  The base rate is the weighted average of each instrument's "
        "market rate curve.  Type any % you want (e.g. 37% bonds).  "
        "Set to 0% to exclude an instrument.  Must sum to 100%.  "
        "The full instrument properties (tenor, fees, commit rates) are on Tab 3.",
        F(9, False, GREY, True), wrap=True, merge_to=5)
    ws_di.row_dimensions[r].height = 48
    r += 1

    # Column sub-header
    put(ws_di, r, 1, "Instrument", F(9, True), BANDBG,
        align="center", border=True)
    put(ws_di, r, 2, "Weight (%)", F(9, True), BANDBG,
        align="center", border=True)
    put(ws_di, r, 3, "", F(9))
    r += 1

    # 6 weight input rows
    for name, t3r in INSTRUMENTS:
        put(ws_di, r, 1, name, F(9, True), border=True)
        put(ws_di, r, 2, current_weights[name],
            F(10, True, BLUE), YELLOW, PCT1, align="center", border=True)
        di_weight_rows[name] = r
        r += 1

    # Sum check
    first_wt = di_weight_rows[INSTRUMENTS[0][0]]
    last_wt  = di_weight_rows[INSTRUMENTS[-1][0]]
    put(ws_di, r, 1, "Σ Total", F(9, True))
    put(ws_di, r, 2, f"=SUM(B{first_wt}:B{last_wt})",
        F(10, True, GREEN), None, PCT1, align="center", border=True)
    put(ws_di, r, 3,
        f'=IF(ABS(B{r}-1)>0.005,"⚠ not 100%","✓")',
        F(9, False, GREEN), OKBG, border=True)
    r += 1

    # Short note
    put(ws_di, r, 1,
        "When D9 = Short Fix, Short Float, Long Fix or Long Float, these "
        "weights are ignored — 100% single curve.  "
        "Full instrument table (tenor, fees, commit) stays on Tab 3.  "
        "See 📘 Manual for details.",
        F(8, False, GREY, True), wrap=True, merge_to=5)
    ws_di.row_dimensions[r].height = 32

    print(f"Deal Inputs: weight section rows {start}-{r}")
    print(f"  Input cells: B{first_wt}:B{last_wt}")

    # ── Rewire Tab 3 B54:B59 → read from Deal Inputs ────────────────
    for name, t3r in INSTRUMENTS:
        di_row = di_weight_rows[name]
        formula = f"={DI_REF}!$B${di_row}"
        ws_mix.cell(t3r, 2).value = formula
        ws_mix.cell(t3r, 2).font = F(10, False, GREEN)
        ws_mix.cell(t3r, 2).fill = PatternFill()  # remove yellow
        print(f"  Tab 3 B{t3r} → {formula}  ({name})")

    # ── Update Tab 3 note at row 60 ──────────────────────────────────
    ws_mix.cell(60, 1).value = (
        "Σ weight (must = 100%) — weights now live on Deal Inputs; "
        "this table reads them via formula")
    ws_mix.cell(60, 1).font = F(8, False, GREY, True)

else:
    # Already exists — find rows
    for r in range(1, 200):
        v = ws_di.cell(r, 1).value
        if v:
            for name, t3r in INSTRUMENTS:
                if str(v).strip() == name:
                    di_weight_rows[name] = r


# ═══════════════════════════════════════════════════════════════════════
# PART 2 — 📘 MANUAL TAB  (extend existing guide, don't destroy it)
# ═══════════════════════════════════════════════════════════════════════

ws = wb["📘 Manual"]

# Find where existing content ends
last_manual = 0
for r in range(1, 200):
    if ws.cell(r, 1).value is not None:
        last_manual = r
print(f"Manual tab: existing content through row {last_manual}")

# Start new sections after existing content
r = last_manual + 3

# ═══ FINANCING STRUCTURE SELECTOR ════════════════════════════════════
section_header(ws, r,
    "FINANCING STRUCTURE SELECTOR  (Dashboard cell D9)")
r += 1
guide_line(ws, r,
    "Dashboard D9 controls which interest-rate curve(s) price the deal. "
    "It does NOT change the amount — only which rate applies.")
r += 2

sub_header(ws, r, "The 5 options:")
r += 1

for ci, h in enumerate(["D9 value", "What it means", "When to use"], 1):
    put(ws, r, ci, h, F(9, True), BANDBG, align="center", wrap=True, border=True)
r += 1

for oname, odesc, owhen in [
    ("(instrument mix)",
     "Weighted blend of all 6 instruments by weight %.  "
     "Short-fix, short-float and long curves are mixed per the K-weights.",
     "DEFAULT — models the actual financing package."),
    ("Short Fix",
     "100% short-term FIXED rate (1-3yr govt bond + credit spread).",
     "Test: all funding at the short fixed end."),
    ("Short Float",
     "100% short-term FLOATING (EURIBOR/SOFR + spread).",
     "Stress floating exposure; CP-heavy structures."),
    ("Long Fix",
     "100% long-term FIXED rate (5-10yr bond + credit spread).",
     "Conservative: everything at the long end, fixed."),
    ("Long Float",
     "100% long-term FLOATING rate.",
     "Long-end floating stress test."),
]:
    put(ws, r, 1, oname, F(9, True, BLUE), YELLOW,
        align="center", wrap=True, border=True)
    put(ws, r, 2, odesc, F(9), wrap=True, border=True)
    put(ws, r, 3, owhen, F(9, False, GREY, True), wrap=True, border=True)
    ws.row_dimensions[r].height = 44
    r += 1

r += 1
guide_line(ws, r,
    "When D9 = (instrument mix), the formula blends: "
    "(K42 × short-fix + K43 × short-float + K44 × long) / K45.  "
    "Any other D9 choice uses 100% of that single curve.  "
    "Credit spread and entity structuring are ALWAYS added on top.",
    italic=True)
r += 2


# ═══ INSTRUMENT WEIGHTING ════════════════════════════════════════════
section_header(ws, r,
    "INSTRUMENT WEIGHTING  (Deal Inputs → Tab 3 → E3)")
r += 1
guide_line(ws, r,
    "When D9 = \"(instrument mix)\", the base rate blends 6 debt instruments.  "
    "Each has a weight (% of financing) that you type on the "
    "Deal Inputs tab (blue cells).  Tab 3 reads them by formula; "
    "E3 reads Tab 3.  The full instrument properties (tenor, fix/float, "
    "fees, commit rate, undrawn %) stay on Tab 3.")
r += 2

sub_header(ws, r, "The 6 instruments and defaults:")
r += 1
for ci, h in enumerate(["Instrument", "Default", "Fix/Float", "Tenor"], 1):
    put(ws, r, ci, h, F(9, True), BANDBG, align="center", wrap=True, border=True)
r += 1
for name, wt, ff, tenor in [
    ("Bond",              "40%", "Fix",   "Long (5-10yr)"),
    ("Term Loan",         "25%", "Float", "Long (3-7yr)"),
    ("RCF",               "10%", "Float", "Short (3-5yr)"),
    ("Intercompany Loan", "10%", "Float", "Short (rolling)"),
    ("Commercial Paper",  "10%", "Float", "Short (< 1yr)"),
    ("Schuldschein",       "5%", "Fix",   "Long (3-10yr)"),
]:
    put(ws, r, 1, name, F(9, True), wrap=True, border=True)
    put(ws, r, 2, wt, F(9, True, BLUE), YELLOW, align="center", border=True)
    put(ws, r, 3, ff, F(9), align="center", border=True)
    put(ws, r, 4, tenor, F(9, False, GREY), align="center", border=True)
    r += 1

r += 1
guide_line(ws, r, "HOW TO CUSTOMISE:", bold=True)
r += 1
for line in [
    "• Go to Deal Inputs → INSTRUMENT MIX WEIGHTS section (blue cells).",
    "• Type the % you want.  Example: 37% bonds = type 0.37 or 37%.",
    "• To EXCLUDE an instrument: set its weight to 0%.  Model ignores it.",
    "• Weights must sum to 100%.  A live check on the same section confirms.",
    "• If D9 ≠ (instrument mix), these weights are bypassed entirely.",
]:
    guide_line(ws, r, line)
    r += 1

r += 1
sub_header(ws, r, "Example structures (for reference):")
r += 1
for ci, h in enumerate(
        ["Structure", "Bond", "Term Ln", "RCF", "IC Ln", "CP", "SchSch"], 1):
    put(ws, r, ci, h, F(8, True), BANDBG, align="center", wrap=True, border=True)
r += 1
for sname, *wts in [
    ("IG M&A (default)",  "40%","25%","10%","10%","10%","5%"),
    ("Bond-heavy",        "60%","15%","10%","5%", "5%", "5%"),
    ("Bank-only",         "0%", "50%","30%","10%","10%","0%"),
    ("CP-heavy",          "20%","15%","10%","10%","40%","5%"),
    ("Schuldschein focus","30%","15%","10%","10%","10%","25%"),
]:
    put(ws, r, 1, sname, F(8), wrap=True, border=True)
    for ci, w in enumerate(wts, 2):
        put(ws, r, ci, w, F(8), align="center", border=True)
    r += 1
r += 2


# ═══ TARGET PLAN SOURCE ═════════════════════════════════════════════
section_header(ws, r,
    "TARGET PLAN SOURCE  (Deal Inputs B31)")
r += 1
guide_line(ws, r,
    "Deal Inputs cell B31 selects how the target company's financial plan "
    "(Tab 2) is structured.  There are 2 options:")
r += 2

sub_header(ws, r, "Option 1 — Build-up (drivers):")
r += 1
for line in [
    "Tab 2 uses DRIVER INPUTS: base revenue, growth rates, EBITDA margin, D&A, capex, WC.",
    "E2 · Scenario & Plan takes these drivers and projects each year of the horizon.",
    "Use this when you have an analyst model or management case with growth assumptions.",
    "ADVANTAGE: Change one growth rate → the entire plan re-projects automatically.",
    "ADVANTAGE: Scenario toggles on Tab 3 can stress-test margins or growth.",
]:
    guide_line(ws, r, "  " + line)
    r += 1
r += 1

sub_header(ws, r, "Option 2 — Paste finished line:")
r += 1
for line in [
    "Tab 2 accepts a FINISHED P&L LINE directly — revenue, EBITDA, D&A etc. per year.",
    "Paste from your own model, Bloomberg, or any source — one row per year.",
    "Use this when you already have a complete set of yearly projections.",
    "ADVANTAGE: Fastest — paste and go, no driver assumptions needed.",
    "LIMITATION: No automatic scenario stress; to test sensitivity, change the pasted numbers.",
]:
    guide_line(ws, r, "  " + line)
    r += 1
r += 1

guide_line(ws, r,
    "WHICH TO USE: Have drivers/growth rates → Build-up.  Have finished "
    "yearly figures → Paste.  Either way, the FINANCING SIDE (rates, "
    "spreads, entity costs) is independent — it comes from WSS market data.",
    bold=True)
r += 2


# ═══ ENTITY ROUTES ══════════════════════════════════════════════════
section_header(ws, r,
    "ENTITY ROUTES  (Tab 3, rows 64-71)")
r += 1
guide_line(ws, r,
    "Entity routes define HOW each acquisition entity is financed.  "
    "Up to 8 entities.  Each row: entity name, country, currency, "
    "route, FX hedge flag, spread override.")
r += 2

sub_header(ws, r, "The 3 financing routes:")
r += 1
for ci, h in enumerate(["Route", "What happens", "Cost", "External/Internal"], 1):
    put(ws, r, ci, h, F(9, True), BANDBG, align="center", wrap=True, border=True)
r += 1
for rname, desc, cost, ext in [
    ("IC Loan",
     "Parent lends to entity via intercompany loan",
     "IC margin (E4 B24) + pool spread (E4 B25)",
     "INTERNAL (group wash)"),
    ("Local External",
     "Entity borrows from a local bank directly",
     "Bank/facility fee (E4 B27)",
     "EXTERNAL (real cost)"),
    ("Equity",
     "Parent capitalises subsidiary — no debt",
     "Zero",
     "N/A"),
]:
    put(ws, r, 1, rname, F(9, True, BLUE), YELLOW,
        align="center", wrap=True, border=True)
    put(ws, r, 2, desc, F(9), wrap=True, border=True)
    put(ws, r, 3, cost, F(9), wrap=True, border=True)
    put(ws, r, 4, ext, F(9, False, GREY, True), wrap=True, border=True)
    ws.row_dimensions[r].height = 36
    r += 1
r += 1
for line in [
    "HEDGE (col F = Y): adds E4 B26 hedge cost (25 bps) as an EXTERNAL cost.",
    "OVERRIDE (col G): type a bps number to bypass the route formula.",
    "EXTERNAL = real cash outflow (hedge + bank fee).  INTERNAL = IC alloc (group wash).",
    "Entity-level all-in (E3 row 54) includes both.  Group all-in (row 55) = external only.",
]:
    guide_line(ws, r, line)
    r += 1
r += 2


# ═══ RATE DECOMPOSITION ═════════════════════════════════════════════
section_header(ws, r, "HOW THE ALL-IN RATE IS BUILT")
r += 1
guide_line(ws, r,
    "The all-in rate = three additive layers:")
r += 2
for ci, h in enumerate(["Layer", "Source", "Range", "Where to change"], 1):
    put(ws, r, ci, h, F(9, True), BANDBG, align="center", wrap=True, border=True)
r += 1
for lname, src, rng, where in [
    ("① Base rate",
     "WSS govt-bond yields, blended by D9 + weights",
     "2-4%",
     "D9 selector + Deal Inputs weights"),
    ("② Credit spread",
     "WSS Fin Instruments: market if ≥2 per ccy, else 25 bps",
     "10-50 bps",
     "Market (WSS data)"),
    ("③ Entity structuring",
     "PP-weighted avg of entity spreads (Tab 3 rows 64-71)",
     "10-65 bps",
     "Tab 3 routes + E4 params"),
]:
    put(ws, r, 1, lname, F(9, True), wrap=True, border=True)
    put(ws, r, 2, src, F(9), wrap=True, border=True)
    put(ws, r, 3, rng, F(9), align="center", border=True)
    put(ws, r, 4, where, F(9, False, GREY, True), wrap=True, border=True)
    ws.row_dimensions[r].height = 44
    r += 1
r += 1
guide_line(ws, r,
    "ALL-IN  =  ① base rate  +  ② credit spread  +  ③ entity structuring",
    bold=True)

print(f"📘 Manual: extended through row {r}")


# ═══════════════════════════════════════════════════════════════════════
# PART 3 — INLINE NOTES
# ═══════════════════════════════════════════════════════════════════════

# ── Dashboard near D9 ─────────────────────────────────────────────────
ws_db = wb["Dashboard"]
for try_col in ("F9", "G9", "H9"):
    if ws_db[try_col].value is None:
        ws_db[try_col].value = (
            "← (instrument mix) = weighted blend — set weights on Deal Inputs.  "
            "Others = 100% single curve.  📘 Manual for details.")
        ws_db[try_col].font = F(8, False, GREY, True)
        ws_db[try_col].alignment = Alignment(wrap_text=True)
        print(f"Dashboard: D9 note at {try_col}")
        break

# ── Tab 3 instrument area ────────────────────────────────────────────
# Add note that weights now come from Deal Inputs
note_48 = ws_mix.cell(48, 1).value
# Row 48 on E3 (the E3 instrument note)
ws_e3 = wb["E3 · Cost & Schedule"]
current_e3_48 = ws_e3.cell(48, 1).value or ""
if "Deal Inputs" not in current_e3_48:
    # Unmerge if needed
    for mr in list(ws_e3.merged_cells.ranges):
        if mr.min_row == 48 and mr.max_row == 48:
            ws_e3.unmerge_cells(str(mr))
    ws_e3.cell(48, 1).value = (
        "► Instrument weights live on Deal Inputs.  "
        "This table reads them by formula.  "
        "Edit weights on Deal Inputs, not here.  "
        "See 📘 Manual for details.")
    ws_e3.cell(48, 1).font = F(8, False, GREY, True)
    ws_e3.cell(48, 1).alignment = Alignment(wrap_text=True)
    try:
        ws_e3.merge_cells("A48:K48")
    except Exception:
        pass
    print("E3 row 48: updated note")

# ── Tab 3 entity routes ──────────────────────────────────────────────
current_73 = ws_mix.cell(73, 1).value or ""
if "📘 Manual" not in current_73:
    ws_mix.cell(73, 1).value = (
        "► IC Loan = internal (margin + pool, group wash); "
        "Local External = external (bank fee); Equity = zero cost.  "
        "Hedge (F) adds external cost.  G overrides.  📘 Manual for details.")
    ws_mix.cell(73, 1).font = F(8, False, GREY, True)
    ws_mix.cell(73, 1).alignment = Alignment(wrap_text=True)
    print("Tab 3 row 73: updated entity-route note")

# ── Deal Inputs: short note near B31 (Target-plan source) ────────────
# D31 should be free for an inline note
if ws_di.cell(31, 4).value is None:
    ws_di.cell(31, 4).value = (
        "Build-up = enter drivers (growth, margins) → E2 projects the plan.  "
        "Paste = paste finished yearly P&L lines directly.  📘 Manual for details.")
    ws_di.cell(31, 4).font = F(8, False, GREY, True)
    ws_di.cell(31, 4).alignment = Alignment(wrap_text=True)
    try:
        ws_di.merge_cells("D31:F31")
    except Exception:
        pass
    print("Deal Inputs D31: target-plan source note added")

# ── Deal Inputs: short note near B29 (financing structure) ───────────
if ws_di.cell(29, 4).value is None:
    ws_di.cell(29, 4).value = (
        "This is a label for comparison view only — the actual structure "
        "selector is Dashboard D9.  See 📘 Manual.")
    ws_di.cell(29, 4).font = F(8, False, GREY, True)
    ws_di.cell(29, 4).alignment = Alignment(wrap_text=True)
    try:
        ws_di.merge_cells("D29:F29")
    except Exception:
        pass
    print("Deal Inputs D29: financing structure note added")


# ═══════════════════════════════════════════════════════════════════════
# SAVE
# ═══════════════════════════════════════════════════════════════════════

try:
    wb.calculation.fullCalcOnLoad = True
    wb.calculation.calcId = 0
except Exception as e:
    print(f"calc: {e}")

wb.save(DST)
print(f"\nSaved → {DST}")
print("CHANGES:")
print("  Deal Inputs: instrument weight section (blue inputs + explanation)")
print("  Tab 3 B54:B59: formula-linked to Deal Inputs (no longer direct input)")
print("  📘 Manual: extended with structure/weights/plan-source/routes/rate sections")
print("  Dashboard: D9 inline note")
print("  E3 row 48: note pointing to Deal Inputs")
print("  Tab 3 row 73: entity-route note")
print("  Deal Inputs D29, D31: inline notes for structure + plan source")
