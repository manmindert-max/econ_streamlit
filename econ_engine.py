from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable

import numpy as np
import pandas as pd


def arps_rate(qi: float, Di_eff_annual: float, b: float, t_months: float) -> float:
    """
    Arps decline: returns rate at time t_months.
    Di_eff_annual: effective annual decline (fraction, e.g. 0.30)
    b: hyperbolic exponent (0 -> exponential)
    """
    if qi <= 0:
        return 0.0
    if Di_eff_annual <= 0:
        return qi
    if b == 0.0:
        # Exponential: D_nominal = -ln(1 - D_eff_annual)
        D_nom_monthly = -np.log(1.0 - Di_eff_annual) / 12.0
        return float(qi * np.exp(-D_nom_monthly * t_months))

    # Hyperbolic / Harmonic
    D_nom_monthly = -np.log(1.0 - Di_eff_annual) / 12.0
    return float(qi / (1.0 + b * D_nom_monthly * t_months) ** (1.0 / b))


def build_monthly_schedule(
    *,
    qi_oil: float,
    Di_oil_eff: float,
    b_oil: float,
    qi_gas: float,
    Di_gas_eff: float,
    b_gas: float,
    qi_water: float,
    el_oil: float,
    WI: float,
    NRI: float,
    start_year: int,
    start_month: int,
    oil_price_init: float,
    oil_esc: float,
    gas_price_init: float,
    gas_esc: float,
    fixed_loe: float,
    var_oil: float,
    var_gas: float,
    var_water: float,
    loe_esc: float,
    oil_sev: float,
    gas_sev: float,
    adval: float,
    capex_list: Iterable[tuple[int, int, float]],
    max_months: int,
    disc_rate_annual: float,
) -> list[dict]:
    """
    Build monthly time series until economic limit (oil <= el_oil) or max_months.
    Returns list of dicts with monthly gross/net volumes, revenue, costs, taxes, CF, and discounted CF.
    """
    # Pre-index CAPEX by (year, month)
    capex_dict: dict[tuple[int, int], float] = {}
    for y, m, a in capex_list:
        capex_dict[(int(y), int(m))] = capex_dict.get((int(y), int(m)), 0.0) + float(a)

    rows: list[dict] = []
    for t in range(int(max_months)):
        yr = start_year + (start_month - 1 + t) // 12
        mo = (start_month - 1 + t) % 12 + 1

        # Rates at mid-month (matches the reference workbook convention)
        t_mid = float(t) + 0.5
        oil_gross = arps_rate(qi_oil, Di_oil_eff, b_oil, t_months=t_mid)
        if oil_gross < el_oil and t > 0:
            break
        gas_gross = arps_rate(qi_gas, Di_gas_eff, b_gas, t_months=t_mid)
        wat_gross = qi_water

        # Ownership
        oil_net = oil_gross * NRI
        gas_net = gas_gross * NRI

        # Pricing (annual escalators applied by integer years elapsed)
        years_elapsed = t / 12.0
        oil_p = oil_price_init * (1.0 + oil_esc) ** int(years_elapsed)
        gas_p = gas_price_init * (1.0 + gas_esc) ** int(years_elapsed)

        # Revenue ($)
        oil_rev = oil_net * oil_p
        gas_rev = gas_net * gas_p
        total_rev = oil_rev + gas_rev

        # Taxes ($)
        tax_oil = oil_rev * oil_sev
        tax_gas = gas_rev * gas_sev
        tax_adval = total_rev * adval
        total_tax = tax_oil + tax_gas + tax_adval

        # Operating costs ($)
        loe_esc_factor = (1.0 + loe_esc) ** int(years_elapsed)
        fixed_mo = fixed_loe * loe_esc_factor
        var_cost = (var_oil * oil_net) + (var_gas * gas_net) + (var_water * wat_gross * WI)
        total_cost = fixed_mo + var_cost

        # CAPEX
        capex_mo = capex_dict.get((yr, mo), 0.0)

        # Cash flow
        cf = total_rev - total_tax - total_cost - capex_mo

        # Discount factor (mid-month)
        disc_factor = 1.0 / (1.0 + disc_rate_annual) ** (t_mid / 12.0)
        disc_cf = cf * disc_factor

        rows.append(
            {
                "year": yr,
                "month": mo,
                "t": t,
                "oil_gross": oil_gross,
                "gas_gross": gas_gross,
                "water_gross": wat_gross,
                "oil_net": oil_net,
                "gas_net": gas_net,
                "oil_price": oil_p,
                "gas_price": gas_p,
                "oil_rev": oil_rev,
                "gas_rev": gas_rev,
                "total_rev": total_rev,
                "total_tax": total_tax,
                "total_cost": total_cost,
                "capex": capex_mo,
                "cf": cf,
                "disc_cf": disc_cf,
                "disc_factor": disc_factor,
            }
        )

    return rows


def build_monthly_rows_from_timeseries(
    *,
    df: pd.DataFrame,
    WI: float,
    NRI: float,
    oil_price_init: float,
    oil_esc: float,
    gas_price_init: float,
    gas_esc: float,
    fixed_loe: float,
    var_oil: float,
    var_gas: float,
    var_water: float,
    loe_esc: float,
    oil_sev: float,
    gas_sev: float,
    adval: float,
    capex_list: Iterable[tuple[int, int, float]],
    disc_rate_annual: float,
    el_oil: float | None = None,
    apply_econ_limit: bool = True,
) -> list[dict]:
    """
    Compute monthly economics from an explicit monthly time series.

    Required columns (case-insensitive expected by caller):
    - year, month, oil_gross, gas_gross

    Optional columns:
    - water_gross (default 0)
    - oil_price, gas_price (if absent, uses init + escalators)
    """
    if df.empty:
        return []

    capex_dict: dict[tuple[int, int], float] = {}
    for y, m, a in capex_list:
        capex_dict[(int(y), int(m))] = capex_dict.get((int(y), int(m)), 0.0) + float(a)

    df2 = df.copy()
    df2 = df2.sort_values(["year", "month"]).reset_index(drop=True)
    df2["year"] = df2["year"].astype(int)
    df2["month"] = df2["month"].astype(int)
    df2["water_gross"] = df2.get("water_gross", 0.0)

    rows: list[dict] = []
    for t in range(len(df2)):
        yr = int(df2.at[t, "year"])
        mo = int(df2.at[t, "month"])
        oil_gross = float(df2.at[t, "oil_gross"])
        gas_gross = float(df2.at[t, "gas_gross"])
        wat_gross = float(df2.at[t, "water_gross"])

        if apply_econ_limit and el_oil is not None and t > 0 and oil_gross < float(el_oil):
            break

        oil_net = oil_gross * float(NRI)
        gas_net = gas_gross * float(NRI)

        years_elapsed = t / 12.0
        oil_p = (
            float(df2.at[t, "oil_price"])
            if "oil_price" in df2.columns
            else float(oil_price_init) * (1.0 + float(oil_esc)) ** int(years_elapsed)
        )
        gas_p = (
            float(df2.at[t, "gas_price"])
            if "gas_price" in df2.columns
            else float(gas_price_init) * (1.0 + float(gas_esc)) ** int(years_elapsed)
        )

        oil_rev = oil_net * oil_p
        gas_rev = gas_net * gas_p
        total_rev = oil_rev + gas_rev

        total_tax = (oil_rev * float(oil_sev)) + (gas_rev * float(gas_sev)) + (total_rev * float(adval))

        loe_esc_factor = (1.0 + float(loe_esc)) ** int(years_elapsed)
        fixed_mo = float(fixed_loe) * loe_esc_factor
        var_cost = (float(var_oil) * oil_net) + (float(var_gas) * gas_net) + (float(var_water) * wat_gross * float(WI))
        total_cost = fixed_mo + var_cost

        capex_mo = capex_dict.get((yr, mo), 0.0)
        cf = total_rev - total_tax - total_cost - capex_mo

        t_mid = float(t) + 0.5
        disc_factor = 1.0 / (1.0 + float(disc_rate_annual)) ** (t_mid / 12.0)
        disc_cf = cf * disc_factor

        rows.append(
            {
                "year": yr,
                "month": mo,
                "t": t,
                "oil_gross": oil_gross,
                "gas_gross": gas_gross,
                "water_gross": wat_gross,
                "oil_net": oil_net,
                "gas_net": gas_net,
                "oil_price": oil_p,
                "gas_price": gas_p,
                "oil_rev": oil_rev,
                "gas_rev": gas_rev,
                "total_rev": total_rev,
                "total_tax": total_tax,
                "total_cost": total_cost,
                "capex": capex_mo,
                "cf": cf,
                "disc_cf": disc_cf,
                "disc_factor": disc_factor,
            }
        )

    return rows


def aggregate_annual(monthly_rows: list[dict], show_years: int = 15):
    """
    Aggregate monthly rows into annual rows.
    Returns (shown_annual_df, remaining_annual_df, all_annual_df).
    """
    df = pd.DataFrame(monthly_rows)
    if df.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    annual = (
        df.groupby("year")
        .agg(
            oil_gross=("oil_gross", "sum"),
            gas_gross=("gas_gross", "sum"),
            oil_net=("oil_net", "sum"),
            gas_net=("gas_net", "sum"),
            oil_price=("oil_price", "mean"),
            gas_price=("gas_price", "mean"),
            total_rev=("total_rev", "sum"),
            total_tax=("total_tax", "sum"),
            total_cost=("total_cost", "sum"),
            capex=("capex", "sum"),
            cf=("cf", "sum"),
            disc_cf=("disc_cf", "sum"),
        )
        .reset_index()
    )

    annual["cum_disc_cf"] = annual["disc_cf"].cumsum()

    years = sorted(annual["year"].unique())
    shown_years_list = years[:show_years]
    rem_years_list = years[show_years:]

    shown = annual[annual["year"].isin(shown_years_list)].copy()
    rem = annual[annual["year"].isin(rem_years_list)].copy()

    return shown, rem, annual


def compute_pw_profile(monthly_rows: list[dict], disc_rates: Iterable[float]) -> dict[float, float]:
    df = pd.DataFrame(monthly_rows)
    if df.empty:
        return {}
    result: dict[float, float] = {}
    for r in disc_rates:
        cf_series = df["cf"].values
        t_series = df["t"].values + 0.5  # mid-month
        pv = float(np.sum(cf_series / (1.0 + r) ** (t_series / 12.0)))
        result[float(r)] = pv
    return result


def compute_irr(
    monthly_rows: list[dict],
    capex_total: float,
    bracket: tuple[float, float] = (0.0, 5.0),
    tol: float = 1e-6,
):
    df = pd.DataFrame(monthly_rows)
    if df.empty or capex_total == 0:
        return None
    cf = df["cf"].values
    t = (df["t"].values + 0.5) / 12.0  # years

    def npv(r: float) -> float:
        return float(np.sum(cf / (1.0 + r) ** t))

    lo, hi = bracket
    if npv(lo) < 0:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2.0
        if npv(mid) > 0:
            lo = mid
        else:
            hi = mid
        if (hi - lo) < tol:
            break
    return (lo + hi) / 2.0


def compute_payout(annual_df: pd.DataFrame):
    cum = 0.0
    for _, row in annual_df.iterrows():
        prev_cum = cum
        cum += float(row["cf"])
        if prev_cum < 0 and cum >= 0:
            denom = float(row["cf"]) if float(row["cf"]) != 0 else 1.0
            frac = -prev_cum / denom
            return float(row["year"]) + frac
        if cum >= 0 and prev_cum >= 0:
            return 0.0
    return None


@dataclass(frozen=True)
class EconInputs:
    case_name: str = "EXAMPLE"
    operator: str = "EXAMPLE OPERATOR"
    reservoir: str = "COTTON VALLEY"
    location: str = "EXAMPLE"
    state: str = "TX"
    reserve_cat: str = "Proved Producing"
    start_date: date = date(2026, 1, 1)
    show_years: int = 15

    qi_oil: float = 316.91
    di_oil_eff_pct: float = 2.051
    b_oil: float = 0.0
    di_oil_min_pct: float = 6.0
    el_oil: float = 136.66
    qi_water: float = 0.0

    qi_gas: float = 844.25
    di_gas_eff_pct: float = 3.55
    b_gas: float = 0.0

    WI: float = 1.0
    NRI: float = 0.8125

    oil_price_init: float = 58.0
    oil_esc_pct: float = 0.0
    gas_price_init: float = 4.0
    gas_esc_pct: float = 0.0

    fixed_loe: float = 6200.0
    loe_esc_pct: float = 0.0
    var_oil: float = 0.0
    var_gas: float = 0.0
    var_water: float = 0.0

    oil_sev_pct: float = 4.6
    gas_sev_pct: float = 7.5
    adval_pct: float = 2.05

    capex_list: tuple[tuple[int, int, float], ...] = ()
    disc_rate_pct: float = 10.0
    max_life_yrs: int = 50


def run_case(inputs: EconInputs):
    monthly = build_monthly_schedule(
        qi_oil=inputs.qi_oil,
        Di_oil_eff=inputs.di_oil_eff_pct / 100.0,
        b_oil=inputs.b_oil,
        qi_gas=inputs.qi_gas,
        Di_gas_eff=inputs.di_gas_eff_pct / 100.0,
        b_gas=inputs.b_gas,
        qi_water=inputs.qi_water,
        el_oil=inputs.el_oil,
        WI=inputs.WI,
        NRI=inputs.NRI,
        start_year=inputs.start_date.year,
        start_month=inputs.start_date.month,
        oil_price_init=inputs.oil_price_init,
        oil_esc=inputs.oil_esc_pct / 100.0,
        gas_price_init=inputs.gas_price_init,
        gas_esc=inputs.gas_esc_pct / 100.0,
        fixed_loe=inputs.fixed_loe,
        var_oil=inputs.var_oil,
        var_gas=inputs.var_gas,
        var_water=inputs.var_water,
        loe_esc=inputs.loe_esc_pct / 100.0,
        oil_sev=inputs.oil_sev_pct / 100.0,
        gas_sev=inputs.gas_sev_pct / 100.0,
        adval=inputs.adval_pct / 100.0,
        capex_list=list(inputs.capex_list),
        max_months=int(inputs.max_life_yrs) * 12,
        disc_rate_annual=inputs.disc_rate_pct / 100.0,
    )

    shown_ann, rem_ann, all_ann = aggregate_annual(monthly, show_years=int(inputs.show_years))

    pw_rates = [0.0, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60]
    pw_profile = compute_pw_profile(monthly, pw_rates)

    totals = {
        "total_months": len(monthly),
        "project_life_yrs": len(monthly) / 12.0 if monthly else 0.0,
        "tot_oil_gross": sum(r["oil_gross"] for r in monthly),
        "tot_gas_gross": sum(r["gas_gross"] for r in monthly),
        "tot_oil_net": sum(r["oil_net"] for r in monthly),
        "tot_gas_net": sum(r["gas_net"] for r in monthly),
        "tot_rev": sum(r["total_rev"] for r in monthly),
        "tot_tax": sum(r["total_tax"] for r in monthly),
        "tot_cost": sum(r["total_cost"] for r in monthly),
        "tot_capex": sum(r["capex"] for r in monthly),
        "tot_cf": sum(r["cf"] for r in monthly),
        "tot_disc_cf": sum(r["disc_cf"] for r in monthly),
    }

    capex_total = sum(a for _, _, a in inputs.capex_list)
    payout_year = compute_payout(all_ann) if not all_ann.empty else None
    irr = compute_irr(monthly, capex_total) if monthly else None

    roi_disc = (totals["tot_disc_cf"] - capex_total) / capex_total if capex_total > 0 else 0.0
    roi_undisc = (totals["tot_cf"] - capex_total) / capex_total if capex_total > 0 else 0.0

    return {
        "monthly": monthly,
        "shown_ann": shown_ann,
        "rem_ann": rem_ann,
        "all_ann": all_ann,
        "pw_profile": pw_profile,
        "totals": totals,
        "capex_total": capex_total,
        "payout_year": payout_year,
        "irr": irr,
        "roi_disc": roi_disc,
        "roi_undisc": roi_undisc,
    }


def run_case_from_timeseries(
    inputs: EconInputs,
    df_monthly: pd.DataFrame,
    *,
    apply_econ_limit: bool = True,
) -> dict:
    monthly = build_monthly_rows_from_timeseries(
        df=df_monthly,
        WI=inputs.WI,
        NRI=inputs.NRI,
        oil_price_init=inputs.oil_price_init,
        oil_esc=inputs.oil_esc_pct / 100.0,
        gas_price_init=inputs.gas_price_init,
        gas_esc=inputs.gas_esc_pct / 100.0,
        fixed_loe=inputs.fixed_loe,
        var_oil=inputs.var_oil,
        var_gas=inputs.var_gas,
        var_water=inputs.var_water,
        loe_esc=inputs.loe_esc_pct / 100.0,
        oil_sev=inputs.oil_sev_pct / 100.0,
        gas_sev=inputs.gas_sev_pct / 100.0,
        adval=inputs.adval_pct / 100.0,
        capex_list=list(inputs.capex_list),
        disc_rate_annual=inputs.disc_rate_pct / 100.0,
        el_oil=inputs.el_oil,
        apply_econ_limit=apply_econ_limit,
    )

    shown_ann, rem_ann, all_ann = aggregate_annual(monthly, show_years=int(inputs.show_years))

    pw_rates = [0.0, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60]
    pw_profile = compute_pw_profile(monthly, pw_rates)

    totals = {
        "total_months": len(monthly),
        "project_life_yrs": len(monthly) / 12.0 if monthly else 0.0,
        "tot_oil_gross": sum(r["oil_gross"] for r in monthly),
        "tot_gas_gross": sum(r["gas_gross"] for r in monthly),
        "tot_oil_net": sum(r["oil_net"] for r in monthly),
        "tot_gas_net": sum(r["gas_net"] for r in monthly),
        "tot_rev": sum(r["total_rev"] for r in monthly),
        "tot_tax": sum(r["total_tax"] for r in monthly),
        "tot_cost": sum(r["total_cost"] for r in monthly),
        "tot_capex": sum(r["capex"] for r in monthly),
        "tot_cf": sum(r["cf"] for r in monthly),
        "tot_disc_cf": sum(r["disc_cf"] for r in monthly),
    }

    capex_total = sum(a for _, _, a in inputs.capex_list)
    payout_year = compute_payout(all_ann) if not all_ann.empty else None
    irr = compute_irr(monthly, capex_total) if monthly else None

    roi_disc = (totals["tot_disc_cf"] - capex_total) / capex_total if capex_total > 0 else 0.0
    roi_undisc = (totals["tot_cf"] - capex_total) / capex_total if capex_total > 0 else 0.0

    return {
        "monthly": monthly,
        "shown_ann": shown_ann,
        "rem_ann": rem_ann,
        "all_ann": all_ann,
        "pw_profile": pw_profile,
        "totals": totals,
        "capex_total": capex_total,
        "payout_year": payout_year,
        "irr": irr,
        "roi_disc": roi_disc,
        "roi_undisc": roi_undisc,
    }
