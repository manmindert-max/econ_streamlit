from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import openpyxl

from econ_engine import EconInputs, run_case


def _read_assumptions(path: Path) -> dict[str, float | str]:
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Assumptions"]
    data = {}
    for r in range(1, ws.max_row + 1):
        k = ws.cell(r, 1).value
        v = ws.cell(r, 2).value
        if isinstance(k, str) and v is not None and k.strip():
            data[k.strip()] = v
    return data


def main() -> int:
    example = Path("Economic_Projection_EXAMPLE.xlsx")
    if not example.exists():
        raise SystemExit("Missing Economic_Projection_EXAMPLE.xlsx")

    assm = _read_assumptions(example)
    inputs = EconInputs(
        qi_oil=float(assm["Initial Oil Rate (bbl/mo)"]),
        qi_gas=float(assm["Initial Gas Rate (Mcf/mo)"]),
        di_oil_eff_pct=float(assm["Oil Annual Decline (% eff)"]),
        di_gas_eff_pct=float(assm["Gas Annual Decline (% eff)"]),
        b_oil=float(assm["Hyperbolic b — Oil"]),
        b_gas=float(assm["Hyperbolic b — Gas"]),
        el_oil=float(assm["Economic Limit — Oil (bbl/mo)"]),
        WI=float(assm["Working Interest"]),
        NRI=float(assm["Net Revenue Interest"]),
        oil_price_init=float(assm["Oil Price ($/bbl)"]),
        oil_esc_pct=float(assm["Oil Price Escalator (%/yr)"]),
        gas_price_init=float(assm["Gas Price ($/Mcf)"]),
        gas_esc_pct=float(assm["Gas Price Escalator (%/yr)"]),
        fixed_loe=float(assm["Fixed LOE ($/mo)"]),
        var_oil=float(assm["Variable Oil Cost ($/bbl)"]),
        var_gas=float(assm["Variable Gas Cost ($/Mcf)"]),
        oil_sev_pct=float(assm["Oil Severance Tax (%)"]),
        gas_sev_pct=float(assm["Gas Severance Tax (%)"]),
        adval_pct=float(assm["Ad Valorem Tax (% rev)"]),
        disc_rate_pct=float(assm["Discount Rate (%)"]),
        show_years=15,
        max_life_yrs=60,
    )

    res = run_case(inputs)
    wb = openpyxl.load_workbook(example, data_only=True)
    ws_eco = wb["Economic Projection"]

    # Compare annual table values for first 5 years (rows 14-18)
    max_abs = 0.0
    for r in range(14, 19):
        year = ws_eco.cell(r, 1).value
        if year is None:
            continue
        app_row = res["all_ann"][res["all_ann"]["year"] == int(year)].iloc[0]
        expected = {
            "oil_gross": ws_eco.cell(r, 2).value * 1000.0,
            "gas_gross": ws_eco.cell(r, 3).value * 1000.0,
            "oil_net": ws_eco.cell(r, 4).value * 1000.0,
            "gas_net": ws_eco.cell(r, 5).value * 1000.0,
            "total_rev": ws_eco.cell(r, 8).value * 1000.0,
            "total_cost": ws_eco.cell(r, 10).value * 1000.0,
            "total_tax": ws_eco.cell(r, 11).value * 1000.0,
            "cf": ws_eco.cell(r, 13).value * 1000.0,
            "cum_disc_cf": ws_eco.cell(r, 14).value * 1000.0,
        }
        for k, exp in expected.items():
            got = float(app_row[k])
            max_abs = max(max_abs, abs(got - float(exp)))

    # Compare PW@10% (cell Q37)
    pw10_expected = float(ws_eco["Q37"].value) * 1000.0
    pw10_got = float(res["pw_profile"].get(inputs.disc_rate_pct / 100.0, 0.0))
    max_abs = max(max_abs, abs(pw10_got - pw10_expected))

    print(f"Max abs difference (dollars, not M$): {max_abs:,.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

