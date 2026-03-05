from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from io import BytesIO

import openpyxl
from openpyxl.styles import Alignment, Font

from econ_engine import EconInputs, run_case


def _set(ws, cell, value, *, bold=False, align=None, num_format=None):
    c = ws[cell]
    c.value = value
    if bold:
        c.font = Font(bold=True)
    if align:
        c.alignment = Alignment(**align)
    if num_format:
        c.number_format = num_format


def build_matching_workbook_bytes(inputs: EconInputs) -> bytes:
    """
    Build an XLSX workbook with 3 sheets:
    - Economic Projection (TRC-style annual table + indicators)
    - Monthly Detail (all months)
    - Assumptions (input table)

    The goal is value-level parity with the example workbook; styling is kept minimal.
    """
    results = run_case(inputs)
    monthly = results["monthly"]
    shown_ann = results["shown_ann"]
    rem_ann = results["rem_ann"]
    all_ann = results["all_ann"]
    pw_profile = results["pw_profile"]
    totals = results["totals"]

    wb = openpyxl.Workbook()
    ws_eco = wb.active
    ws_eco.title = "Economic Projection"
    ws_mo = wb.create_sheet("Monthly Detail")
    ws_assm = wb.create_sheet("Assumptions")

    # -------------------------
    # Assumptions (A:B)
    # -------------------------
    rows = [
        ("PRODUCTION", None),
        ("Initial Oil Rate (bbl/mo)", inputs.qi_oil),
        ("Initial Gas Rate (Mcf/mo)", inputs.qi_gas),
        ("Oil Annual Decline (% eff)", inputs.di_oil_eff_pct),
        ("Gas Annual Decline (% eff)", inputs.di_gas_eff_pct),
        ("Hyperbolic b — Oil", inputs.b_oil),
        ("Hyperbolic b — Gas", inputs.b_gas),
        ("Economic Limit — Oil (bbl/mo)", inputs.el_oil),
        ("GOR (Mcf/bbl)", (inputs.qi_gas / inputs.qi_oil) if inputs.qi_oil else None),
        (None, None),
        ("OWNERSHIP", None),
        ("Working Interest", inputs.WI),
        ("Net Revenue Interest", inputs.NRI),
        (None, None),
        ("PRICING", None),
        ("Oil Price ($/bbl)", inputs.oil_price_init),
        ("Oil Price Escalator (%/yr)", inputs.oil_esc_pct),
        ("Gas Price ($/Mcf)", inputs.gas_price_init),
        ("Gas Price Escalator (%/yr)", inputs.gas_esc_pct),
        (None, None),
        ("COSTS", None),
        ("Fixed LOE ($/mo)", inputs.fixed_loe),
        ("Variable Oil Cost ($/bbl)", inputs.var_oil),
        ("Variable Gas Cost ($/Mcf)", inputs.var_gas),
        (None, None),
        ("TAXES", None),
        ("Oil Severance Tax (%)", inputs.oil_sev_pct),
        ("Gas Severance Tax (%)", inputs.gas_sev_pct),
        ("Ad Valorem Tax (% rev)", inputs.adval_pct),
        (None, None),
        ("ECONOMICS", None),
        ("Discount Rate (%)", inputs.disc_rate_pct),
        ("Project Life (yrs)", round(totals["project_life_yrs"], 1)),
        ("Abandonment Date", datetime(monthly[-1]["year"], monthly[-1]["month"], 1).strftime("%m/%d/%Y") if monthly else None),
        (f"PW @ {inputs.disc_rate_pct:.0f}% (M$)", round(pw_profile.get(inputs.disc_rate_pct / 100.0, 0.0) / 1000.0, 2)),
        ("Total Undiscounted CF (M$)", round(totals["tot_cf"] / 1000.0, 2)),
    ]

    r = 1
    for label, val in rows:
        if label is None and val is None:
            r += 1
            continue
        ws_assm.cell(r, 1, label)
        if val is not None:
            ws_assm.cell(r, 2, val)
        if label and label.isupper():
            ws_assm.cell(r, 1).font = Font(bold=True)
        r += 1

    ws_assm.column_dimensions["A"].width = 34
    ws_assm.column_dimensions["B"].width = 20

    # -------------------------
    # Monthly Detail
    # -------------------------
    headers = [
        "Year",
        "Month",
        "t",
        "Oil Gross (bbl)",
        "Gas Gross (Mcf)",
        "Oil Net (bbl)",
        "Gas Net (Mcf)",
        "Oil Price ($/bbl)",
        "Gas Price ($/Mcf)",
        "Revenue ($)",
        "Costs ($)",
        "Taxes ($)",
        "Cash Flow ($)",
        "Disc CF ($)",
        "Cum Disc CF ($)",
    ]
    ws_mo.append(headers)
    for cell in ws_mo[1]:
        cell.font = Font(bold=True)

    cum = 0.0
    for row in monthly:
        cum += float(row["disc_cf"])
        ws_mo.append(
            [
                row["year"],
                row["month"],
                row["t"],
                row["oil_gross"],
                row["gas_gross"],
                row["oil_net"],
                row["gas_net"],
                row["oil_price"],
                row["gas_price"],
                row["total_rev"],
                row["total_cost"],
                row["total_tax"],
                row["cf"],
                row["disc_cf"],
                cum,
            ]
        )

    # -------------------------
    # Economic Projection (Annual)
    # -------------------------
    _set(ws_eco, "A1", "ECONOMIC PROJECTION", bold=True)
    _set(ws_eco, "A2", "Date:", bold=True)
    now = datetime.now()
    time_str = now.strftime("%I:%M %p").lstrip("0")
    _set(ws_eco, "B2", f"{now.month}/{now.day}/{now.year} {time_str}")
    _set(ws_eco, "D2", f"Discount Rate: {inputs.disc_rate_pct:0.2f}")
    _set(ws_eco, "P2", "Case:", bold=True)
    _set(ws_eco, "Q2", inputs.case_name)

    _set(ws_eco, "A3", "Partner:", bold=True)
    _set(ws_eco, "B3", "All Cases")
    _set(ws_eco, "D3", f"As of:  {inputs.start_date.strftime('%m/%d/%Y')}")
    _set(ws_eco, "P3", "Type:", bold=True)

    _set(ws_eco, "A4", "Retrieval Code:", bold=True)
    _set(ws_eco, "B4", "")
    _set(ws_eco, "D4", f"{inputs.operator} - ${inputs.oil_price_init:g}, ${inputs.gas_price_init:0.2f} Gas")
    _set(ws_eco, "P4", "Field:", bold=True)

    _set(ws_eco, "A5", "Reserve Cat.:", bold=True)
    _set(ws_eco, "B5", inputs.reserve_cat)
    _set(ws_eco, "P5", "Operator:", bold=True)
    _set(ws_eco, "Q5", inputs.operator)

    _set(ws_eco, "A6", "Location:", bold=True)
    _set(ws_eco, "B6", inputs.location)
    _set(ws_eco, "P6", "Reservoir:", bold=True)
    _set(ws_eco, "Q6", inputs.reservoir)

    _set(ws_eco, "A7", "Archive Set:", bold=True)
    _set(ws_eco, "B7", "default")
    _set(ws_eco, "P7", "Co., State:", bold=True)
    _set(ws_eco, "Q7", inputs.state)

    _set(ws_eco, "A9", "Est. Cum Oil (Mbbl):", bold=True)
    _set(ws_eco, "E9", round(totals["tot_oil_gross"] / 1000.0, 2))
    _set(ws_eco, "A10", "Est. Cum Gas (MMcf):", bold=True)
    _set(ws_eco, "E10", round(totals["tot_gas_gross"] / 1000.0, 2))
    _set(ws_eco, "A11", "Est. Cum Water (Mbbl):", bold=True)
    _set(ws_eco, "E11", 0)

    # Table header rows (12, 13)
    ws_eco["B12"] = "Oil\nGross"
    ws_eco["C12"] = "Gas\nGross"
    ws_eco["D12"] = "Oil\nNet"
    ws_eco["E12"] = "Gas\nNet"
    ws_eco["F12"] = "Oil\nPrice"
    ws_eco["G12"] = "Gas\nPrice"
    ws_eco["H12"] = "Oil & Gas\nRev. Net"
    ws_eco["I12"] = "Misc.\nRev. Net"
    ws_eco["J12"] = "Costs\nNet"
    ws_eco["K12"] = "Taxes\nNet"
    ws_eco["L12"] = "Invest.\nNet"
    ws_eco["M12"] = "NonDisc. CF\nAnnual"
    ws_eco["N12"] = "Cum\nDisc. CF"

    ws_eco["A13"] = "Year"
    ws_eco["B13"] = "(Mbbl)"
    ws_eco["C13"] = "(MMcf)"
    ws_eco["D13"] = "(Mbbl)"
    ws_eco["E13"] = "(MMcf)"
    ws_eco["F13"] = "($/bbl)"
    ws_eco["G13"] = "($/Mcf)"
    ws_eco["H13"] = "(M$)"
    ws_eco["I13"] = "(M$)"
    ws_eco["J13"] = "(M$)"
    ws_eco["K13"] = "(M$)"
    ws_eco["L13"] = "(M$)"
    ws_eco["M13"] = "(M$)"
    ws_eco["N13"] = "(M$)"

    for cell in ws_eco["A12:N13"][0] + ws_eco["A12:N13"][1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Annual rows (show_years), then Rem/Total/Ult blocks like the example
    start_row = 14
    for i, row in shown_ann.iterrows():
        rr = start_row + int(i)
        ws_eco.cell(rr, 1, int(row["year"]))
        ws_eco.cell(rr, 2, round(float(row["oil_gross"]) / 1000.0, 2))
        ws_eco.cell(rr, 3, round(float(row["gas_gross"]) / 1000.0, 2))
        ws_eco.cell(rr, 4, round(float(row["oil_net"]) / 1000.0, 2))
        ws_eco.cell(rr, 5, round(float(row["gas_net"]) / 1000.0, 2))
        ws_eco.cell(rr, 6, round(float(row["oil_price"]), 2))
        ws_eco.cell(rr, 7, round(float(row["gas_price"]), 2))
        ws_eco.cell(rr, 8, round(float(row["total_rev"]) / 1000.0, 2))
        ws_eco.cell(rr, 9, 0.0)  # Misc Rev Net
        ws_eco.cell(rr, 10, round(float(row["total_cost"]) / 1000.0, 2))
        ws_eco.cell(rr, 11, round(float(row["total_tax"]) / 1000.0, 2))
        ws_eco.cell(rr, 12, round(float(row.get("capex", 0.0)) / 1000.0, 2))
        ws_eco.cell(rr, 13, round(float(row["cf"]) / 1000.0, 2))
        ws_eco.cell(rr, 14, round(float(row["cum_disc_cf"]) / 1000.0, 2))

    rr = start_row + len(shown_ann) + 1
    if not rem_ann.empty:
        rem = rem_ann.sum(numeric_only=True)
        ws_eco.cell(rr, 1, "Rem.")
        ws_eco.cell(rr, 2, round(float(rem["oil_gross"]) / 1000.0, 2))
        ws_eco.cell(rr, 3, round(float(rem["gas_gross"]) / 1000.0, 2))
        ws_eco.cell(rr, 4, round(float(rem["oil_net"]) / 1000.0, 2))
        ws_eco.cell(rr, 5, round(float(rem["gas_net"]) / 1000.0, 2))
        ws_eco.cell(rr, 6, round(float(all_ann["oil_price"].iloc[-1]), 2))
        ws_eco.cell(rr, 7, round(float(all_ann["gas_price"].iloc[-1]), 2))
        ws_eco.cell(rr, 8, round(float(rem["total_rev"]) / 1000.0, 2))
        ws_eco.cell(rr, 9, 0.0)
        ws_eco.cell(rr, 10, round(float(rem["total_cost"]) / 1000.0, 2))
        ws_eco.cell(rr, 11, round(float(rem["total_tax"]) / 1000.0, 2))
        ws_eco.cell(rr, 12, round(float(rem["capex"]) / 1000.0, 2))
        ws_eco.cell(rr, 13, round(float(rem["cf"]) / 1000.0, 2))
        ws_eco.cell(rr, 14, round(float(all_ann["cum_disc_cf"].iloc[-1]) / 1000.0, 2))

    rr_total = rr + 1
    life_yrs = totals["project_life_yrs"]
    total = all_ann.sum(numeric_only=True)
    ws_eco.cell(rr_total, 1, f"Total  {life_yrs:.1f}")
    ws_eco.cell(rr_total, 2, round(float(total["oil_gross"]) / 1000.0, 2))
    ws_eco.cell(rr_total, 3, round(float(total["gas_gross"]) / 1000.0, 2))
    ws_eco.cell(rr_total, 4, round(float(total["oil_net"]) / 1000.0, 2))
    ws_eco.cell(rr_total, 5, round(float(total["gas_net"]) / 1000.0, 2))
    ws_eco.cell(rr_total, 6, round(float(all_ann["oil_price"].iloc[0]), 2))
    ws_eco.cell(rr_total, 7, round(float(all_ann["gas_price"].iloc[0]), 2))
    ws_eco.cell(rr_total, 8, round(float(total["total_rev"]) / 1000.0, 2))
    ws_eco.cell(rr_total, 9, 0.0)
    ws_eco.cell(rr_total, 10, round(float(total["total_cost"]) / 1000.0, 2))
    ws_eco.cell(rr_total, 11, round(float(total["total_tax"]) / 1000.0, 2))
    ws_eco.cell(rr_total, 12, round(float(total["capex"]) / 1000.0, 2))
    ws_eco.cell(rr_total, 13, round(float(total["cf"]) / 1000.0, 2))
    ws_eco.cell(rr_total, 14, round(float(all_ann["cum_disc_cf"].iloc[-1]) / 1000.0, 2))

    rr_ult = rr_total + 1
    ws_eco.cell(rr_ult, 1, "Ult.")
    ws_eco.cell(rr_ult, 2, round(float(total["oil_gross"]) / 1000.0, 2))
    ws_eco.cell(rr_ult, 3, round(float(total["gas_gross"]) / 1000.0, 2))

    # Eco indicators + PW profile blocks (minimal)
    rr_ind = rr_ult + 2
    ws_eco.cell(rr_ind, 1, "Eco. Indicators").font = Font(bold=True)
    ws_eco.cell(rr_ind, 16, "Present Worth Profile (M$)").font = Font(bold=True)

    rr_ind += 1
    ws_eco.cell(rr_ind, 1, "Major Phase:").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, "Oil")

    rr_ind += 1
    ws_eco.cell(rr_ind, 1, "Initial Rate:").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{inputs.qi_oil:.2f} bbl/month")

    rr_ind += 1
    ws_eco.cell(rr_ind, 1, "Abandonment:").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{inputs.el_oil:.2f} bbl/month")

    rr_ind += 1
    ws_eco.cell(rr_ind, 1, "Initial Decline:").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{inputs.di_oil_eff_pct:.3f} %/year   b = {inputs.b_oil:.2f}")

    rr_ind += 1
    ws_eco.cell(rr_ind, 1, "Initial Ratio:").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{(inputs.qi_gas/inputs.qi_oil) if inputs.qi_oil else 0:.3f} Mcf/bbl")

    rr_ind += 2
    ws_eco.cell(rr_ind, 1, "Abandon Day:").font = Font(bold=True)
    if monthly:
        ws_eco.cell(rr_ind, 2, datetime(monthly[-1]["year"], monthly[-1]["month"], 1).strftime("%m/%d/%Y"))

    rr_ind += 2
    ws_eco.cell(rr_ind, 1, "Return on Investment (disc):").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{results['roi_disc']:.3f}")

    rr_ind += 1
    ws_eco.cell(rr_ind, 1, "Return on Investment (undisc):").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{results['roi_undisc']:.3f}")

    rr_ind += 1
    ws_eco.cell(rr_ind, 1, "Years to Payout:").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{(results['payout_year'] or 0.0):.2f}")

    rr_ind += 1
    ws_eco.cell(rr_ind, 1, "Internal Rate of Return (%):").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{(results['irr'] or 0.0)*100.0:.2f}")

    rr_ind += 2
    ws_eco.cell(rr_ind, 1, "Working Interest:").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{inputs.WI:.5f}")
    rr_ind += 1
    ws_eco.cell(rr_ind, 1, "Revenue Interest:").font = Font(bold=True)
    ws_eco.cell(rr_ind, 2, f"{inputs.NRI:.5f}")

    # PW profile values in P/Q and S/T like example
    pw_pairs = [
        (0.05, "PW 5%:", "Q35"),
        (0.08, "PW 8%:", "Q36"),
        (0.10, "PW 10%:", "Q37"),
        (0.12, "PW 12%:", "Q38"),
        (0.15, "PW 15%:", "Q39"),
        (0.20, "PW 20%:", "T35"),
        (0.30, "PW 30%:", "T36"),
        (0.40, "PW 40%:", "T37"),
        (0.50, "PW 50%:", "T38"),
        (0.60, "PW 60%:", "T39"),
    ]
    # labels
    ws_eco["P35"] = "PW 5%:"
    ws_eco["P36"] = "PW 8%:"
    ws_eco["P37"] = "PW 10%:"
    ws_eco["P38"] = "PW 12%:"
    ws_eco["P39"] = "PW 15%:"
    ws_eco["S35"] = "PW 20%:"
    ws_eco["S36"] = "PW 30%:"
    ws_eco["S37"] = "PW 40%:"
    ws_eco["S38"] = "PW 50%:"
    ws_eco["S39"] = "PW 60%:"
    for c in ["P35", "P36", "P37", "P38", "P39", "S35", "S36", "S37", "S38", "S39"]:
        ws_eco[c].font = Font(bold=True)

    ws_eco["Q35"] = round(pw_profile.get(0.05, 0.0) / 1000.0, 2)
    ws_eco["Q36"] = round(pw_profile.get(0.08, 0.0) / 1000.0, 2)
    ws_eco["Q37"] = round(pw_profile.get(0.10, 0.0) / 1000.0, 2)
    ws_eco["Q38"] = round(pw_profile.get(0.12, 0.0) / 1000.0, 2)
    ws_eco["Q39"] = round(pw_profile.get(0.15, 0.0) / 1000.0, 2)
    ws_eco["T35"] = round(pw_profile.get(0.20, 0.0) / 1000.0, 2)
    ws_eco["T36"] = round(pw_profile.get(0.30, 0.0) / 1000.0, 2)
    ws_eco["T37"] = round(pw_profile.get(0.40, 0.0) / 1000.0, 2)
    ws_eco["T38"] = round(pw_profile.get(0.50, 0.0) / 1000.0, 2)
    ws_eco["T39"] = round(pw_profile.get(0.60, 0.0) / 1000.0, 2)

    # Column widths (roughly)
    for col, w in [("A", 16), ("B", 12), ("C", 12), ("D", 12), ("E", 12), ("F", 10), ("G", 10), ("H", 16), ("I", 12), ("J", 12), ("K", 12), ("L", 12), ("M", 16), ("N", 14)]:
        ws_eco.column_dimensions[col].width = w

    # Write meta sheet (helps trace)
    ws_meta = wb.create_sheet("_meta")
    ws_meta.append(["generated_at", datetime.now().isoformat()])
    for k, v in asdict(inputs).items():
        ws_meta.append([k, str(v)])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
