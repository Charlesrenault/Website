"""Add in-file documentation to the Excel model.

Populates the 📘 Manual tab with a comprehensive user guide covering:
  1. Financing structure selector (Dashboard D9)
  2. Instrument weighting & customisation (E3 K-weights)
  3. How to exclude instruments (set weight to 0%)
  4. Target Plan source options (Tab 2)
  5. Entity routes overview (Tab 3 rows 64-71)
  6. Rate decomposition (how all-in rate is built)

Also adds inline helper notes on:
  - E3 instrument table area (rows 42-47)
  - Dashboard near D9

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
GUIDEBG  = PatternFill("solid", fgColor="F2F7FB")
YELLOW   = PatternFill("solid", fgColor="FFF2CC")
OKBG     = PatternFill("solid", fgColor="E2EFDA")
LIGHTGREY= PatternFill("solid", fgColor="F5F5F5")
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)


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
    """Dark navy section header spanning columns A-J."""
    put(ws, row, 1, text, F(12, True, WHITE), HEADERBG, wrap=True,
        merge_to=merge_to)


def sub_header(ws, row, text, merge_to=10):
    """Light-blue sub-header."""
    put(ws, row, 1, text, F(10, True), BANDBG, wrap=True,
        merge_to=merge_to)


def guide_line(ws, row, text, col=1, merge_to=10, bold=False, italic=False,
               indent=False):
    """Standard guide text line."""
    prefix = "    " if indent else ""
    put(ws, row, col, prefix + text,
        F(9, bold, GREY if italic else "000000", italic),
        wrap=True, merge_to=merge_to)


# ═══════════════════════════════════════════════════════════════════════
# 📘 MANUAL TAB — Comprehensive financing guide
# ═══════════════════════════════════════════════════════════════════════

ws = wb["📘 Manual"]

# Clear existing content to rebuild (preserve row 1 title if it exists)
title_val = ws.cell(1, 1).value
for r in range(1, 200):
    for c in range(1, 12):
        try:
            ws.cell(r, c).value = None
        except Exception:
            pass

# Unmerge everything
for mr in list(ws.merged_cells.ranges):
    ws.unmerge_cells(str(mr))

# Column widths
ws.column_dimensions["A"].width = 60
for col_letter in "BCDEFGHIJ":
    ws.column_dimensions[col_letter].width = 14

r = 1

# ── TITLE ──────────────────────────────────────────────────────────────
put(ws, r, 1, "HENKEL GROUP TREASURY  ·  M&A FINANCING COST & RISK MODEL",
    F(14, True, WHITE), HEADERBG, merge_to=10)
r += 1
put(ws, r, 1, "USER GUIDE  —  How the model works, what to change, how rates are built",
    F(10, False, GREY, True), merge_to=10)
r += 2

# ══════════════════════════════════════════════════════════════════════
# §1  FINANCING STRUCTURE SELECTOR
# ══════════════════════════════════════════════════════════════════════
section_header(ws, r, "§1   FINANCING STRUCTURE SELECTOR  (Dashboard cell D9)")
r += 1
guide_line(ws, r,
    "The Dashboard cell D9 controls HOW the base interest rate is determined for the entire deal. "
    "It does NOT change the amount borrowed — only which interest-rate curve applies.")
r += 2

sub_header(ws, r, "The 4 options:")
r += 1

# Option table
headers = ["Option (D9 value)", "What it means", "When to use it"]
for ci, h in enumerate(headers, 1):
    put(ws, r, ci, h, F(9, True), BANDBG, align="center", wrap=True, border=True)
r += 1

options = [
    ("(instrument mix)",
     "Weighted blend of ALL instruments by their K-weights (rows 42-47 on E3). "
     "Each instrument's rate is mixed according to the % you assign.",
     "DEFAULT. Best for modelling the real financing package — e.g. 40% bonds + 25% term loan + 10% RCF + ..."),
    ("Short Fix",
     "100% short-term FIXED rate. Ignores the instrument mix entirely. "
     "Uses the 1-3yr government-bond + credit-spread curve.",
     "Quick test: 'what if we fund entirely at the short end, fixed?'"),
    ("Short Float",
     "100% short-term FLOATING rate (EURIBOR/SOFR + spread). "
     "Ignores instrument mix.",
     "Stress test floating-rate exposure. Also useful for CP-heavy structures."),
    ("Long",
     "100% long-term FIXED rate. Uses the 5-10yr bond curve + credit spread.",
     "Conservative worst-case: everything at the long end."),
]

for opt_name, opt_desc, opt_when in options:
    put(ws, r, 1, opt_name, F(9, True, BLUE), YELLOW, align="center", wrap=True, border=True)
    put(ws, r, 2, opt_desc, F(9), wrap=True, border=True)
    put(ws, r, 3, opt_when, F(9, False, GREY, True), wrap=True, border=True)
    ws.row_dimensions[r].height = 52
    r += 1

r += 1
guide_line(ws, r,
    "HOW IT WORKS: The formula checks D9 and either (a) blends three rate buckets "
    "(short-fix × K42 + short-float × K43 + long × K44) / K45, or (b) picks one curve outright. "
    "The credit spread and entity structuring spread are ALWAYS added on top, regardless of D9.",
    italic=True)
r += 2

# ══════════════════════════════════════════════════════════════════════
# §2  INSTRUMENT WEIGHTING
# ══════════════════════════════════════════════════════════════════════
section_header(ws, r, "§2   INSTRUMENT WEIGHTING  (E3 · Cost & Schedule, rows 42-47)")
r += 1
guide_line(ws, r,
    "When D9 = \"(instrument mix)\", the model blends rates from 6 debt instruments. "
    "Each instrument has a WEIGHT (% of total financing) that you control directly.")
r += 2

sub_header(ws, r, "The 6 instruments and their default weights:")
r += 1

inst_headers = ["Row", "Instrument", "Default weight", "Rate bucket", "Typical tenor"]
for ci, h in enumerate(inst_headers, 1):
    put(ws, r, ci, h, F(9, True), BANDBG, align="center", wrap=True, border=True)
r += 1

instruments = [
    ("42", "Bond", "40%", "Long (5-10yr)", "5-10 years"),
    ("43", "Term Loan", "25%", "Long", "3-7 years"),
    ("44", "RCF (Revolving Credit Facility)", "10%", "Short Float", "3-5 years (drawn floating)"),
    ("45", "IC Loan (Intercompany)", "10%", "Short Float", "On demand / rolling"),
    ("46", "Commercial Paper (CP)", "10%", "Short Float", "< 1 year"),
    ("47", "Schuldschein", "5%", "Long", "3-10 years"),
]

for inst_row, name, wt, bucket, tenor in instruments:
    put(ws, r, 1, inst_row, F(9), align="center", border=True)
    put(ws, r, 2, name, F(9, True), wrap=True, border=True)
    put(ws, r, 3, wt, F(9, True, BLUE), YELLOW, align="center", border=True)
    put(ws, r, 4, bucket, F(9), align="center", wrap=True, border=True)
    put(ws, r, 5, tenor, F(9, False, GREY), align="center", wrap=True, border=True)
    r += 1

r += 1
guide_line(ws, r,
    "The weights on E3 col B (rows 42-47) are BLUE INPUT CELLS — type your desired % directly.",
    bold=True)
r += 1
guide_line(ws, r,
    "The weights MUST sum to 100%. The model has an acceptance check for this.",
    bold=True)
r += 2

sub_header(ws, r, "How to customise the instrument mix:")
r += 1

customs = [
    "1. Go to E3 · Cost & Schedule, rows 42-47 (the instrument table).",
    "2. In column B, type the weight (%) you want for each instrument.",
    "3. Example: to use 37% bonds, type 37% in B42.  Adjust others so they sum to 100%.",
    "4. To EXCLUDE an instrument entirely: set its weight to 0%.  "
    "   e.g. set Schuldschein (B47) = 0% if you won't use it.",
    "5. The model automatically recomputes the blended rate from your new weights.",
]
for line in customs:
    guide_line(ws, r, line)
    r += 1

r += 1
guide_line(ws, r,
    "TECHNICAL: The weights feed into K-weight buckets (K42-K45) which classify each "
    "instrument as short-fix, short-float, or long. The all-in rate formula uses "
    "(K42 × short_fix_rate + K43 × short_float_rate + K44 × long_rate) / K45.",
    italic=True)
r += 2

# Quick-reference box
sub_header(ws, r, "Quick reference — common financing structures:")
r += 1

struct_headers = ["Structure name", "Bond", "Term Loan", "RCF", "IC Loan", "CP", "Schuldschein"]
for ci, h in enumerate(struct_headers, 1):
    put(ws, r, ci, h, F(8, True), BANDBG, align="center", wrap=True, border=True)
r += 1

structures = [
    ("Investment-grade M&A (default)", "40%", "25%", "10%", "10%", "10%", "5%"),
    ("Bond-heavy", "60%", "15%", "10%", "5%", "5%", "5%"),
    ("Bank-only (no capital markets)", "0%", "50%", "30%", "10%", "10%", "0%"),
    ("CP-heavy (short-term)", "20%", "15%", "10%", "10%", "40%", "5%"),
    ("Schuldschein focus (German)", "30%", "15%", "10%", "10%", "10%", "25%"),
]

for sname, *weights in structures:
    put(ws, r, 1, sname, F(8), wrap=True, border=True)
    for ci, w in enumerate(weights, 2):
        put(ws, r, ci, w, F(8), align="center", border=True)
    r += 1

r += 1
guide_line(ws, r,
    "These are illustrative. Type whatever mix matches the actual or planned financing.",
    italic=True)
r += 2

# ══════════════════════════════════════════════════════════════════════
# §3  TARGET PLAN SOURCE
# ══════════════════════════════════════════════════════════════════════
section_header(ws, r, "§3   TARGET PLAN SOURCE  (Tab 2 · Target Plan)")
r += 1
guide_line(ws, r,
    "Tab 2 holds the target company's financial plan — the revenue, EBITDA, D&A, capex, "
    "and FCF projections that drive the operating side of the model. "
    "There are TWO ways to populate it:")
r += 2

sub_header(ws, r, "Option A — Direct / manual input:")
r += 1
option_a = [
    "Type the target's plan figures directly into Tab 2.",
    "Use this when you have a management case, a due-diligence model, or specific projections.",
    "You control every number — revenue, EBITDA margin, D&A, capex, and working capital.",
    "The model reads B10 (blended EBITDA margin) and B11 (D&A) from here for operating calculations.",
    "IMPACT: Gives you full precision. The EPS, operating-earnings, and post-sale EBIT all use these.",
]
for line in option_a:
    guide_line(ws, r, line)
    r += 1
r += 1

sub_header(ws, r, "Option B — Scenario-driven from E2 (engine applies growth / stress):")
r += 1
option_b = [
    "Enter base-year figures on Tab 2, then let E2 · Scenario & Plan apply growth rates or stress.",
    "Tab 3 scenario toggles (growth scenario, margin stress) drive how E2 projects the plan forward.",
    "Use this for sensitivity analysis: 'what if revenue grows 5% vs 3%?' or 'what if margins compress?'",
    "E2 reads the Tab 2 base year and applies the Tab 3 scenario assumptions over the horizon.",
    "IMPACT: Faster scenario testing. Change one growth rate on Tab 3 → E2 recomputes the whole plan.",
]
for line in option_b:
    guide_line(ws, r, line)
    r += 1
r += 1

guide_line(ws, r,
    "WHICH TO USE: For a specific management case or analyst model, use Option A (type the plan). "
    "For quick sensitivity or when you only have a base year, use Option B (let E2 project). "
    "In both cases, the FINANCING SIDE (interest rates, spreads, entity costs) is independent — "
    "it comes from the WSS market data, not from the target plan.",
    bold=True)
r += 2

# ══════════════════════════════════════════════════════════════════════
# §4  ENTITY ROUTES
# ══════════════════════════════════════════════════════════════════════
section_header(ws, r, "§4   ENTITY ROUTES  (Tab 3, rows 64-71)")
r += 1
guide_line(ws, r,
    "Entity routes define HOW each acquisition entity is financed and what structuring costs apply. "
    "Up to 8 entities can be configured. Each row specifies an entity name, country, currency, "
    "financing route, and whether FX hedging applies.")
r += 2

sub_header(ws, r, "The 3 financing routes:")
r += 1

route_headers = ["Route", "What happens", "Cost components", "External / Internal"]
for ci, h in enumerate(route_headers, 1):
    put(ws, r, ci, h, F(9, True), BANDBG, align="center", wrap=True, border=True)
r += 1

routes = [
    ("IC Loan",
     "Parent lends to the entity via intercompany loan",
     "IC margin (E4 B24) + cash-pool spread (E4 B25)",
     "INTERNAL (washes at group consolidation)"),
    ("Local External",
     "Entity borrows directly from a local bank",
     "Bank/facility fee (E4 B27)",
     "EXTERNAL (real cash cost to the group)"),
    ("Equity",
     "Parent capitalises the subsidiary (no debt)",
     "Zero financing cost",
     "N/A — no interest cost"),
]

for rte_name, desc, costs, ext_int in routes:
    put(ws, r, 1, rte_name, F(9, True, BLUE), YELLOW, align="center", wrap=True, border=True)
    put(ws, r, 2, desc, F(9), wrap=True, border=True)
    put(ws, r, 3, costs, F(9), wrap=True, border=True)
    put(ws, r, 4, ext_int, F(9, False, GREY, True), wrap=True, border=True)
    ws.row_dimensions[r].height = 44
    r += 1

r += 1
guide_line(ws, r,
    "HEDGING (col F): If F = 'Y', the entity's foreign-currency exposure is hedged. "
    "This adds E4 B26 (hedge cost, default 25 bps) as an EXTERNAL cost on top of the route cost.")
r += 1
guide_line(ws, r,
    "OVERRIDE (col G): Type a number in G to override the computed spread. "
    "The model will use your value instead of the route-based calculation. "
    "Leave blank for automatic.")
r += 2

sub_header(ws, r, "Understanding External vs Internal entity costs:")
r += 1
ext_int_lines = [
    "EXTERNAL costs (hedge + bank fee) are real cash outflows for the Henkel Group.",
    "INTERNAL costs (IC margin + cash-pool spread) are transfer-pricing allocations that wash at consolidation.",
    "The model shows BOTH perspectives:",
    "    • Entity-level all-in rate (E3 row 54): includes ALL entity costs (external + internal).",
    "    • Group all-in rate (E3 row 55): includes ONLY external entity costs.",
    "    • The difference = the IC margin/pool component that doesn't cost the group anything net.",
    "E4 row 36 shows the weighted breakdown: Total | External | Internal.",
]
for line in ext_int_lines:
    guide_line(ws, r, line)
    r += 1
r += 2

# ══════════════════════════════════════════════════════════════════════
# §5  RATE DECOMPOSITION
# ══════════════════════════════════════════════════════════════════════
section_header(ws, r, "§5   HOW THE ALL-IN RATE IS BUILT  (rate decomposition)")
r += 1
guide_line(ws, r,
    "The all-in financing rate has THREE additive layers, each with its own source:")
r += 2

layer_headers = ["Layer", "Source", "Typical range", "Where to change it"]
for ci, h in enumerate(layer_headers, 1):
    put(ws, r, ci, h, F(9, True), BANDBG, align="center", wrap=True, border=True)
r += 1

layers = [
    ("① Base rate",
     "Government bond yields from WSS · Interest Rates, blended by D9 selector + instrument weights",
     "2-4%",
     "Dashboard D9 (selector) + E3 rows 42-47 (weights)"),
    ("② Credit spread",
     "From WSS · Fin Instruments. Uses market pricing if ≥2 instruments per ccy, else house default 25 bps",
     "10-50 bps",
     "WSS data (market-driven). Override: E3 credit-spread cells"),
    ("③ Entity structuring",
     "PP-share-weighted average of per-entity spreads from Tab 3 rows 64-71",
     "10-65 bps",
     "Tab 3 entity routes (cols E, F, G) + E4 global params (B24-B27)"),
]

for lyr_name, source, rng, where in layers:
    put(ws, r, 1, lyr_name, F(9, True), wrap=True, border=True)
    put(ws, r, 2, source, F(9), wrap=True, border=True)
    put(ws, r, 3, rng, F(9), align="center", wrap=True, border=True)
    put(ws, r, 4, where, F(9, False, GREY, True), wrap=True, border=True)
    ws.row_dimensions[r].height = 52
    r += 1

r += 1
guide_line(ws, r, "ALL-IN RATE  =  base rate  +  credit spread  +  entity structuring spread", bold=True)
r += 1
guide_line(ws, r,
    "Entity-level (E3 row 54) uses total entity structuring; "
    "Group-level (E3 row 55) uses external-only entity structuring.",
    italic=True)
r += 2

# ══════════════════════════════════════════════════════════════════════
# §6  COLOUR CODING LEGEND
# ══════════════════════════════════════════════════════════════════════
section_header(ws, r, "§6   COLOUR CODING & MODEL CONVENTIONS")
r += 1

put(ws, r, 1, "BLUE text on YELLOW background", F(9, True, BLUE), YELLOW, border=True)
put(ws, r, 2, "= INPUT CELL — you type here", F(9, True), border=True, merge_to=4)
r += 1
put(ws, r, 1, "GREEN text", F(9, True, GREEN), border=True)
put(ws, r, 2, "= FORMULA / LINKED CELL — do not overwrite", F(9, True), border=True, merge_to=4)
r += 1
put(ws, r, 1, "ORANGE tab colour", F(9, True, "FF8C00"), border=True)
put(ws, r, 2, "= INPUT TAB (Dashboard, Deal Inputs, Target Plan, Scenario & Mix)", F(9), border=True, merge_to=4)
r += 1
put(ws, r, 1, "GREEN tab colour", F(9, True, GREEN), border=True)
put(ws, r, 2, "= ENGINE TAB (E1-E4, WSS tabs — formula-driven, don't edit)", F(9), border=True, merge_to=4)
r += 2

guide_line(ws, r,
    "ONE NUMBER, ONE HOME: Every input lives in exactly one cell. Everything else links to it. "
    "Never type the same number twice.",
    bold=True)
r += 1
guide_line(ws, r,
    "SCENARIOS CHANGE A CAUSE, NOT A RESULT: Change the D9 selector, change a weight on E3, "
    "change an entity route on Tab 3 — never overwrite a formula cell.",
    bold=True)
r += 2

# ══════════════════════════════════════════════════════════════════════
# §7  TAB MAP
# ══════════════════════════════════════════════════════════════════════
section_header(ws, r, "§7   TAB MAP  —  Where to find things")
r += 1

tab_headers = ["Tab", "Role", "Key cells"]
for ci, h in enumerate(tab_headers, 1):
    put(ws, r, ci, h, F(9, True), BANDBG, align="center", wrap=True, border=True)
r += 1

tabs = [
    ("Dashboard", "Control panel: financing structure (D9), headline outputs",
     "D9 = structure selector"),
    ("📘 Manual", "This guide", ""),
    ("1. Deal Inputs", "All deal parameters: EV, dates, FX, cash treatment, horizon",
     "B9=EV, B10=ccy, B19-20=dates, B29=structure, B40=horizon"),
    ("2. Target Plan", "Target company financials (revenue, EBITDA, D&A, capex, FCF)",
     "B10=EBITDA margin, B11=D&A"),
    ("3. Scenario & Mix", "Currency mix (rows 8-29), entity routes (64-71), targeted sales (86-91)",
     "C8:C29=ccy weights, A-H 64-71=entities"),
    ("WSS · Interest Rates", "Market interest rate data (government bonds, swaps)",
     "Source data — do not edit"),
    ("WSS · FX Rates", "Spot & forward FX rates", "Source data — do not edit"),
    ("WSS · Fin Instruments", "Credit spreads from outstanding debt instruments",
     "Source data — do not edit"),
    ("E1 · Rates & Spreads", "Engine: per-currency rate curves (short-fix, float, long) × horizon",
     "AJ=short-fix, mid cols=float, AR=long"),
    ("E2 · Scenario & Plan", "Engine: plan projections + scenario overlays", ""),
    ("E3 · Cost & Schedule", "Engine: financing schedule, rates, interest, FX. INSTRUMENT WEIGHTS HERE",
     "B42-B47=weights, K42-K45=buckets, row 54=entity all-in, row 55=group all-in"),
    ("E4 · KPIs & Funding", "Engine: KPIs, blended costs, entity structuring params",
     "B24=IC margin, B25=pool, B26=hedge, B27=bank fee, B36=entity spread"),
    ("Henkel Summary", "Output: 5 analysis blocks (interest, NFP, EPS, uniform sale, targeted sales)",
     "Blocks ①-⑤"),
    ("✓ Acceptance Test", "Self-checks: weights sum, rates reasonable, entity shares ≈ 100%", ""),
    ("▶ Portfolio Export", "Flat-file export of all key outputs for portfolio rollup", ""),
]

for tab_name, role, cells in tabs:
    put(ws, r, 1, tab_name, F(9, True), wrap=True, border=True)
    put(ws, r, 2, role, F(9), wrap=True, border=True)
    put(ws, r, 3, cells, F(8, False, GREY, True), wrap=True, border=True)
    ws.row_dimensions[r].height = 36
    r += 1

r += 2
guide_line(ws, r,
    "For questions or issues with this model, contact Henkel Group Treasury.",
    italic=True)

print(f"📘 Manual tab populated: {r} rows of documentation")


# ═══════════════════════════════════════════════════════════════════════
# INLINE NOTES — E3 instrument table
# ═══════════════════════════════════════════════════════════════════════

ws_e3 = wb["E3 · Cost & Schedule"]

# Add a note near the instrument table (check if row 40 or 41 is free for a note)
# Row 41 is likely the header row before the instruments.  Add note at row 48 (after instruments)
ws_e3.cell(48, 1).value = (
    "► CUSTOMISE: type any % in col B (rows 42-47) to change the instrument mix. "
    "Set an instrument to 0% to exclude it. Weights must sum to 100%. "
    "See 📘 Manual tab §2 for details + example structures.")
ws_e3.cell(48, 1).font = F(8, False, GREY, True)
ws_e3.cell(48, 1).alignment = Alignment(wrap_text=True)
# Try to merge for readability
try:
    ws_e3.merge_cells("A48:K48")
except Exception:
    pass


# ═══════════════════════════════════════════════════════════════════════
# INLINE NOTES — Dashboard near D9
# ═══════════════════════════════════════════════════════════════════════

ws_db = wb["Dashboard"]

# Add explanatory note near D9 (use E9 or F9 area)
# Check if E9 is free
if ws_db["F9"].value is None:
    ws_db["F9"].value = (
        "← (instrument mix) = weighted blend of 6 instruments; "
        "Short Fix / Short Float / Long = 100% single curve. "
        "See 📘 Manual §1.")
    ws_db["F9"].font = F(8, False, GREY, True)
    ws_db["F9"].alignment = Alignment(wrap_text=True)
    print("Dashboard: added D9 note at F9")
elif ws_db["G9"].value is None:
    ws_db["G9"].value = (
        "← instrument mix = blend; Short Fix / Float / Long = single curve. See 📘 Manual §1.")
    ws_db["G9"].font = F(8, False, GREY, True)
    ws_db["G9"].alignment = Alignment(wrap_text=True)
    print("Dashboard: added D9 note at G9")
else:
    print("Dashboard: D9 area occupied — skipping inline note")


# ═══════════════════════════════════════════════════════════════════════
# INLINE NOTES — Tab 3 entity routes
# ═══════════════════════════════════════════════════════════════════════

ws_mix = wb["3. Scenario & Mix"]

# Update the note at row 73 to reference the manual
current_73 = ws_mix.cell(73, 1).value or ""
if "📘 Manual" not in current_73:
    ws_mix.cell(73, 1).value = (
        "► Routes: IC Loan (internal — IC margin + pool), Local External (external — bank fee), "
        "Equity (zero cost). Hedge (col F) adds external cost. G overrides total spread. "
        "See 📘 Manual tab §4 for full details.")
    ws_mix.cell(73, 1).font = F(8, False, GREY, True)
    ws_mix.cell(73, 1).alignment = Alignment(wrap_text=True)
    print("Tab 3: updated entity-route note at row 73")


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
print("Added:")
print("  📘 Manual: 7-section user guide (financing structure, instruments, entity routes, rates)")
print("  E3 row 48: inline note on instrument customisation")
print("  Dashboard: inline note near D9 selector")
print("  Tab 3 row 73: updated entity-route note with Manual reference")
