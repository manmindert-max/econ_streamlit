from __future__ import annotations

from pathlib import Path

import openpyxl

from econ_engine import EconInputs, run_case


def main() -> int:
    model = Path("Econ_Formula_Model_1M_CAPEX.xlsx")
    if not model.exists():
        raise SystemExit("Missing Econ_Formula_Model_1M_CAPEX.xlsx")

    wb = openpyxl.load_workbook(model, data_only=True)
    ws_inputs = wb["Inputs"]
    ws_econ = wb["Economics"]

    # Inputs sheet uses fixed locations (column B)
    qi_oil = float(ws_inputs["B4"].value)
    di_oil = float(ws_inputs["B5"].value)
    b_oil = float(ws_inputs["B6"].value)
    gor = float(ws_inputs["B7"].value)
    qi_gas = float(qi_oil * gor)
    di_gas = float(ws_inputs["B9"].value)
    b_gas = float(ws_inputs["B10"].value)
    el_oil = float(ws_inputs["B11"].value)
    max_months = int(ws_inputs["B12"].value)
    WI = float(ws_inputs["B14"].value)
    NRI = float(ws_inputs["B15"].value)
    oil_price = float(ws_inputs["B17"].value)
    gas_price = float(ws_inputs["B18"].value)
    oil_esc = float(ws_inputs["B19"].value)
    gas_esc = float(ws_inputs["B20"].value)
    fixed_loe = float(ws_inputs["B22"].value)
    var_oil = float(ws_inputs["B23"].value)
    var_gas = float(ws_inputs["B24"].value)
    loe_esc = float(ws_inputs["B25"].value)
    oil_sev = float(ws_inputs["B27"].value)
    gas_sev = float(ws_inputs["B28"].value)
    adval = float(ws_inputs["B29"].value)
    disc_rate = float(ws_inputs["B31"].value)
    capex = float(ws_inputs["B32"].value)
    start_year = int(ws_inputs["B33"].value)
    start_month = int(ws_inputs["B34"].value)

    inputs = EconInputs(
        start_date=__import__("datetime").date(start_year, start_month, 1),
        show_years=15,
        qi_oil=qi_oil,
        di_oil_eff_pct=di_oil,
        b_oil=b_oil,
        el_oil=el_oil,
        qi_gas=qi_gas,
        di_gas_eff_pct=di_gas,
        b_gas=b_gas,
        WI=WI,
        NRI=NRI,
        oil_price_init=oil_price,
        gas_price_init=gas_price,
        oil_esc_pct=oil_esc,
        gas_esc_pct=gas_esc,
        fixed_loe=fixed_loe,
        var_oil=var_oil,
        var_gas=var_gas,
        loe_esc_pct=loe_esc,
        oil_sev_pct=oil_sev,
        gas_sev_pct=gas_sev,
        adval_pct=adval,
        capex_list=((start_year, start_month, capex),),
        disc_rate_pct=disc_rate,
        max_life_yrs=int(max_months / 12),
    )

    res = run_case(inputs)

    # Economics sheet expected values (all are in M$ except where noted)
    expected_pw_op_m = float(ws_econ["B23"].value)
    expected_pw_net_m = float(ws_econ["B24"].value)
    expected_irr = float(ws_econ["B28"].value)
    expected_moic_u = float(ws_econ["B29"].value)
    expected_moic_d = float(ws_econ["B30"].value)
    expected_payout_year = int(ws_econ["B33"].value)

    disc = inputs.disc_rate_pct / 100.0
    pw_net_m = float(res["pw_profile"].get(disc, 0.0)) / 1000.0
    pw_op_m = (float(res["pw_profile"].get(disc, 0.0)) + capex) / 1000.0
    irr = float(res["irr"] or 0.0)
    op_cf_total_m = (float(res["totals"]["tot_cf"]) + capex) / 1000.0
    moic_u = (op_cf_total_m * 1000.0) / capex if capex else 0.0  # (M$ -> $) / $
    moic_d = (pw_op_m * 1000.0) / capex if capex else 0.0
    payout_year = 0
    if not res["all_ann"].empty:
        cum_cf = res["all_ann"]["cf"].cumsum()
        yrs = res["all_ann"]["year"].astype(int).tolist()
        for y, c in zip(yrs, cum_cf.tolist()):
            if float(c) >= 0.0:
                payout_year = int(y)
                break

    diffs = {
        "PW op (M$)": abs(pw_op_m - expected_pw_op_m),
        "PW net (M$)": abs(pw_net_m - expected_pw_net_m),
        "IRR": abs(irr - expected_irr),
        "MOIC u": abs(moic_u - expected_moic_u),
        "MOIC d": abs(moic_d - expected_moic_d),
        "Payout year": abs(payout_year - expected_payout_year),
    }

    print("Diffs (absolute):")
    for k, v in diffs.items():
        print(f"- {k}: {v:.6f}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
