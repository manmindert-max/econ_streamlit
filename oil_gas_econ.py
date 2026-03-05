"""
Oil & Gas Economic Projection – Streamlit App
Replicates the XLSM calculation steps and outputs the TRC-style Economic Projection
matching the PDF report format exactly.
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, date
import io
from pathlib import Path
from econ_engine import EconInputs
from econ_engine import run_case
from econ_engine import run_case_from_timeseries
from econ_workbook import build_matching_workbook_bytes

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="Oil & Gas Economic Projection",
    page_icon="🛢️",
    layout="wide",
)

APP_BUILD = datetime.fromtimestamp(Path(__file__).stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")

# ─────────────────────────────────────────────
# CUSTOM CSS
# ─────────────────────────────────────────────
st.markdown("""
<style>
  .main-header {
    background: linear-gradient(135deg, #1a3a5c 0%, #2d6a9f 100%);
    color: white; padding: 18px 24px; border-radius: 10px;
    margin-bottom: 20px;
  }
  .main-header h1 { color: white; font-size: 1.8rem; margin: 0; }
  .main-header p  { color: #c8dff0; font-size: 0.9rem; margin: 4px 0 0 0; }

  .section-header {
    background: #1a3a5c; color: white; padding: 6px 14px;
    border-radius: 6px; font-weight: 700; font-size: 0.85rem;
    margin: 16px 0 8px 0; letter-spacing: 1px;
  }

  .kpi-box {
    background: #f0f4f8; border-left: 4px solid #2d6a9f;
    padding: 10px 14px; border-radius: 6px; margin: 4px 0;
  }
  .kpi-label { font-size: 0.72rem; color: #666; text-transform: uppercase; }
  .kpi-value { font-size: 1.2rem; font-weight: 700; color: #1a3a5c; }

  .pw-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .pw-item {
    background: #f8fafc; border: 1px solid #d0dce8;
    padding: 6px 10px; border-radius: 5px; font-size: 0.82rem;
  }

  .stDataFrame thead th {
    background-color: #1a3a5c !important;
    color: white !important;
    font-size: 0.75rem !important;
  }
  .eco-table th {
    background: #1a3a5c; color: white; font-size: 0.73rem;
    padding: 4px 8px; white-space: nowrap; text-align: right;
  }
  .eco-table td {
    font-size: 0.73rem; padding: 3px 8px; text-align: right;
    border-bottom: 1px solid #eee;
  }
  .eco-table tr:hover td { background: #eef4fb; }
  .eco-table tr.subtotal td { background: #e8f0f8; font-weight: 600; }
  .eco-table tr.total-row td { background: #d0dff0; font-weight: 700; }

  .report-header {
    font-family: 'Courier New', monospace;
    background: #fafbfc; border: 1px solid #dde;
    padding: 12px; border-radius: 6px; font-size: 0.75rem;
    line-height: 1.6;
  }
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# CORE CALCULATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════

def arps_rate(qi: float, Di_eff_annual: float, b: float, t_months: float) -> float:
    """
    Arps decline: returns rate at time t_months.
    Di_eff_annual: effective annual decline rate (fraction, e.g. 0.02051)
    b: hyperbolic exponent (0 = exponential, 1 = harmonic)
    """
    if Di_eff_annual <= 0:
        return qi
    if b == 0.0:
        # Exponential: D_nominal = -ln(1 - D_eff_annual)
        D_nom_monthly = -np.log(1.0 - Di_eff_annual) / 12.0
        return qi * np.exp(-D_nom_monthly * t_months)
    else:
        # Hyperbolic / Harmonic
        D_nom_monthly = -np.log(1.0 - Di_eff_annual) / 12.0
        return qi / (1.0 + b * D_nom_monthly * t_months) ** (1.0 / b)


def build_monthly_schedule(
    # Production
    qi_oil, Di_oil_eff, b_oil,
    qi_gas, Di_gas_eff, b_gas,
    qi_water,
    # Economic limit
    el_oil,       # bbl/month – min oil rate
    # Ownership
    WI, NRI,
    # Start
    start_year, start_month,
    # Price & escalation
    oil_price_init, oil_esc, gas_price_init, gas_esc,
    # Costs (monthly, $)
    fixed_loe, var_oil, var_gas, var_water, loe_esc,
    # Taxes (fractions)
    oil_sev, gas_sev, adval,
    # CAPEX list: [(year, month, amount_$), ...]
    capex_list=None,
    # Max life
    max_months=720,
    # Discount
    disc_rate_annual=0.10,
):
    """
    Build a month-by-month schedule from month 0 through abandonment.
    Returns a list of monthly dicts.
    """
    if capex_list is None:
        capex_list = []
    capex_dict = {(c[0], c[1]): c[2] for c in capex_list}

    rows = []
    cum_oil_gross = 0.0
    cum_gas_gross = 0.0
    cum_water_gross = 0.0

    for t in range(max_months):  # t = 0-indexed months since start
        yr = start_year + (start_month - 1 + t) // 12
        mo = (start_month - 1 + t) % 12 + 1

        # Rates (bbl/month or Mcf/month) at mid-month: t + 0.5
        t_mid = t + 0.5
        q_oil  = arps_rate(qi_oil,  Di_oil_eff,  b_oil,  t_mid)
        q_gas  = arps_rate(qi_gas,  Di_gas_eff,  b_gas,  t_mid)
        q_water = qi_water  # flat water rate (could add decline)

        # Economic limit check
        if q_oil < el_oil and t > 0:
            break  # abandon

        # Net volumes
        oil_gross  = q_oil
        gas_gross  = q_gas
        wat_gross  = q_water
        oil_net    = oil_gross * NRI
        gas_net    = gas_gross * NRI

        cum_oil_gross  += oil_gross
        cum_gas_gross  += gas_gross
        cum_water_gross += wat_gross

        # Prices (escalated annually)
        years_elapsed = t / 12.0
        oil_p = oil_price_init * (1 + oil_esc) ** int(years_elapsed)
        gas_p = gas_price_init * (1 + gas_esc) ** int(years_elapsed)

        # Revenue ($)
        oil_rev = oil_net * oil_p          # $
        gas_rev = gas_net * gas_p * 1000   # MMcf→Mcf: net is in Mcf/mo, price in $/Mcf → $
        # NOTE: qi_gas in Mcf/month, gas_net in Mcf/month, gas_p in $/Mcf
        # Actually gas_gross is in Mcf/month already; keep consistent units
        # Let's keep everything in consistent base units:
        # oil in bbl, gas in Mcf, revenue in $
        oil_rev = oil_net * oil_p           # bbl × $/bbl = $
        gas_rev = gas_net * gas_p           # Mcf × $/Mcf = $
        total_rev = oil_rev + gas_rev

        # Taxes ($)
        tax_oil   = oil_rev  * oil_sev
        tax_gas   = gas_rev  * gas_sev
        tax_adval = total_rev * adval
        total_tax = tax_oil + tax_gas + tax_adval

        # Operating costs ($)
        loe_esc_factor = (1 + loe_esc) ** int(years_elapsed)
        fixed_mo = fixed_loe * loe_esc_factor
        var_cost = (var_oil * oil_net) + (var_gas * gas_net) + (var_water * wat_gross * WI)
        total_cost = fixed_mo + var_cost

        # CAPEX
        capex_mo = capex_dict.get((yr, mo), 0.0)

        # Cash flow
        cf = total_rev - total_tax - total_cost - capex_mo

        # Discount factor (mid-year-equivalent: continuous monthly)
        disc_factor = 1.0 / (1.0 + disc_rate_annual) ** (t_mid / 12.0)
        disc_cf = cf * disc_factor

        rows.append({
            "year": yr, "month": mo, "t": t,
            "oil_gross": oil_gross, "gas_gross": gas_gross, "water_gross": wat_gross,
            "oil_net": oil_net, "gas_net": gas_net,
            "oil_price": oil_p, "gas_price": gas_p,
            "oil_rev": oil_rev, "gas_rev": gas_rev, "total_rev": total_rev,
            "total_tax": total_tax, "total_cost": total_cost,
            "capex": capex_mo,
            "cf": cf, "disc_cf": disc_cf,
            "disc_factor": disc_factor,
        })

    return rows


def aggregate_annual(monthly_rows, show_years=15):
    """
    Aggregate monthly rows into annual rows.
    Returns (shown_annual, remaining_annual_rows, all_annual_rows).
    """
    df = pd.DataFrame(monthly_rows)
    if df.empty:
        return [], [], []

    annual = df.groupby("year").agg(
        oil_gross   = ("oil_gross",   "sum"),
        gas_gross   = ("gas_gross",   "sum"),
        oil_net     = ("oil_net",     "sum"),
        gas_net     = ("gas_net",     "sum"),
        oil_price   = ("oil_price",   "mean"),
        gas_price   = ("gas_price",   "mean"),
        total_rev   = ("total_rev",   "sum"),
        total_tax   = ("total_tax",   "sum"),
        total_cost  = ("total_cost",  "sum"),
        capex       = ("capex",       "sum"),
        cf          = ("cf",          "sum"),
        disc_cf     = ("disc_cf",     "sum"),
    ).reset_index()

    annual["cum_disc_cf"] = annual["disc_cf"].cumsum()

    years = sorted(annual["year"].unique())
    shown_years_list = years[:show_years]
    rem_years_list   = years[show_years:]

    shown = annual[annual["year"].isin(shown_years_list)].copy()
    rem   = annual[annual["year"].isin(rem_years_list)].copy()

    return shown, rem, annual


def compute_pw_profile(monthly_rows, disc_rates):
    """Present Worth at various discount rates."""
    df = pd.DataFrame(monthly_rows)
    if df.empty:
        return {}
    result = {}
    for r in disc_rates:
        cf_series = df["cf"].values
        t_series  = df["t"].values + 0.5   # mid-month
        pv = np.sum(cf_series / (1.0 + r) ** (t_series / 12.0))
        result[r] = pv
    return result


def compute_irr(monthly_rows, capex_total, bracket=(0.0, 5.0), tol=1e-6):
    """
    Compute project IRR via bisection.
    Returns IRR as a fraction.
    """
    df = pd.DataFrame(monthly_rows)
    if df.empty or capex_total == 0:
        return None
    cf = df["cf"].values
    t  = (df["t"].values + 0.5) / 12.0  # years

    def npv(r):
        return np.sum(cf / (1.0 + r) ** t)

    lo, hi = bracket
    if npv(lo) < 0:   # all negative
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if npv(mid) > 0:
            lo = mid
        else:
            hi = mid
        if (hi - lo) < tol:
            break
    return (lo + hi) / 2


def compute_payout(annual_df):
    """Return payout year/fraction based on cumulative non-discounted CF."""
    cum = 0.0
    for _, row in annual_df.iterrows():
        prev_cum = cum
        cum += row["cf"]
        if prev_cum < 0 and cum >= 0:
            frac = -prev_cum / (row["cf"] if row["cf"] != 0 else 1)
            return row["year"] + frac
        elif cum >= 0 and prev_cum >= 0:
            return 0.0  # paid out before or at start
    return None  # never pays out


# ═══════════════════════════════════════════════════════════════════════════
# SIDEBAR  — ALL INPUTS
# ═══════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown("### 🛢️ Econ Parameters")

    st.markdown("---")
    scenario = st.selectbox(
        "Scenario (preset)",
        [
            "Example (no CAPEX)",
            "1M CAPEX (matches Econ_Formula_Model_1M_CAPEX.xlsx)",
        ],
        index=0,
        help="Presets may override some inputs to match the reference workbooks.",
    )
    st.markdown("---")

    data_source = st.radio(
        "Production input",
        ["Decline model (Arps)", "Upload monthly time series"],
        index=0,
        help="Use Arps decline parameters, or upload an explicit monthly time series (year/month/oil/gas).",
    )
    ts_apply_el = st.checkbox("Apply economic limit cutoff (upload mode)", value=True)
    ts_file = None
    if data_source == "Upload monthly time series":
        ts_file = st.file_uploader(
            "Upload monthly series (CSV/XLSX)",
            type=["csv", "xlsx"],
            help="Required: year, month, oil_gross, gas_gross. Optional: oil_price, gas_price, water_gross.",
        )
    st.markdown("---")

    with st.expander("📋 Project Info", expanded=True):
        case_name   = st.text_input("Case Name",   "EXAMPLE")
        operator    = st.text_input("Operator",    "EXAMPLE OPERATOR")
        reservoir   = st.text_input("Reservoir",   "COTTON VALLEY")
        location    = st.text_input("Location",    "EXAMPLE")
        state       = st.text_input("State",       "TX")
        api_no      = st.text_input("API No.",     "")
        field       = st.text_input("Field",       "")
        reserve_cat = st.selectbox("Reserve Category",
                                   ["Proved Producing","Proved Undeveloped",
                                    "Probable","Possible"])
        start_date  = st.date_input("Forecast Start Date", value=date(2026, 1, 1))
        show_years  = st.number_input("Years to Show in Table", 5, 40, 15, 1)

    with st.expander("⛽ Oil Production", expanded=True):
        qi_oil      = st.number_input("Initial Oil Rate (bbl/mo)",  0.0, 1e7, 316.91, 1.0)
        di_oil      = st.number_input("Annual Decline Rate – Oil (%/yr eff)", 0.0, 99.0, 2.051, 0.001,
                                       format="%.3f")
        b_oil       = st.number_input("Hyperbolic b – Oil (0=exp)", 0.0, 2.0, 0.00, 0.01)
        di_oil_min  = st.number_input("Min Annual Decline – Oil (%/yr)", 0.0, 99.0, 6.0, 0.1,
                                       help="Minimum decline rate (exponential terminal phase)")
        el_oil      = st.number_input("Economic Limit – Oil (bbl/mo)", 0.0, 1e5, 136.66, 1.0)
        qi_water    = st.number_input("Water Rate (bbl/mo, flat)", 0.0, 1e6, 0.0, 1.0)

    with st.expander("🔥 Gas Production", expanded=True):
        st.caption("Gas can be defined as Initial GOR × oil rate (linked), or independently.")
        gas_mode = st.radio("Gas Mode", ["Linked GOR", "Independent Decline"], index=1)
        if gas_mode == "Linked GOR":
            gor_init = st.number_input("Initial GOR (Mcf/bbl)", 0.0, 100000.0, 2.664, 0.001,
                                        format="%.3f")
            qi_gas   = qi_oil * gor_init
            di_gas   = di_oil
            b_gas    = b_oil
            st.info(f"qi_gas = {qi_gas:,.1f} Mcf/mo")
        else:
            qi_gas_default = qi_oil * 2.664
            qi_gas = st.number_input("Initial Gas Rate (Mcf/mo)", 0.0, 1e8,
                                      float(round(qi_gas_default, 2)), 0.01)
            di_gas = st.number_input("Annual Decline Rate – Gas (%/yr eff)", 0.0, 99.0, 3.55, 0.001,
                                      format="%.3f")
            b_gas  = st.number_input("Hyperbolic b – Gas (0=exp)", 0.0, 2.0, 0.00, 0.01)

    with st.expander("🏦 Ownership", expanded=True):
        WI  = st.number_input("Working Interest – WI (%)", 0.0, 100.0, 100.0, 0.01,
                               format="%.5f") / 100.0
        NRI = st.number_input("Net Revenue Interest – NRI (%)", 0.0, 100.0, 81.25, 0.001,
                               format="%.5f") / 100.0
        st.caption(f"Implied royalty = {(WI - NRI)/WI*100:.2f}% (if WI > 0)")

    with st.expander("💲 Pricing", expanded=True):
        oil_price_init = st.number_input("Oil Price ($/bbl)", 0.0, 500.0, 58.00, 0.01)
        oil_esc        = st.number_input("Oil Price Escalator (%/yr)", -50.0, 50.0, 0.00, 0.01) / 100.0
        gas_price_init = st.number_input("Gas Price ($/Mcf)", 0.0, 50.0, 4.00, 0.01)
        gas_esc        = st.number_input("Gas Price Escalator (%/yr)", -50.0, 50.0, 0.00, 0.01) / 100.0

    with st.expander("🔧 Operating Costs", expanded=True):
        fixed_loe  = st.number_input("Fixed LOE ($/mo)", 0.0, 1e7, 6200.0, 10.0)
        loe_esc    = st.number_input("LOE Escalator (%/yr)", 0.0, 30.0, 0.0, 0.1) / 100.0
        var_oil    = st.number_input("Variable – Oil ($/bbl)", 0.0, 100.0, 0.0, 0.01)
        var_gas    = st.number_input("Variable – Gas ($/Mcf)", 0.0, 10.0, 0.0, 0.001, format="%.3f")
        var_water  = st.number_input("Variable – Water ($/bbl)", 0.0, 50.0, 0.0, 0.01)

    with st.expander("📊 Taxes", expanded=True):
        oil_sev  = st.number_input("Oil Severance Tax (%)", 0.0, 30.0, 4.60, 0.01) / 100.0
        gas_sev  = st.number_input("Gas Severance Tax (%)", 0.0, 30.0, 7.50, 0.01) / 100.0
        adval    = st.number_input("Ad Valorem Tax (% of net rev)", 0.0, 20.0, 2.05, 0.01) / 100.0
        st.caption(f"Combined effective ≈ {(oil_sev + adval)*100:.2f}% oil, "
                   f"{(gas_sev + adval)*100:.2f}% gas")

    with st.expander("🏗️ Capital Costs (CAPEX)", expanded=True):
        n_capex = st.number_input("Number of CAPEX Items", 0, 10, 0, 1)
        capex_list = []
        for i in range(n_capex):
            cols = st.columns([2, 2, 2])
            with cols[0]:
                cy = st.number_input(f"Year #{i+1}", 2000, 2100, 2026, 1, key=f"cy{i}")
            with cols[1]:
                cm = st.number_input(f"Month #{i+1}", 1, 12, 1, 1, key=f"cm{i}")
            with cols[2]:
                ca = st.number_input(f"Amount $ #{i+1}", 0.0, 1e9, 0.0, 1000.0, key=f"ca{i}")
            if ca > 0:
                capex_list.append((cy, cm, ca))

    with st.expander("📈 Economics", expanded=True):
        disc_rate = st.number_input("Discount Rate (%)", 0.0, 100.0, 10.0, 0.1) / 100.0
        max_life  = st.number_input("Max Project Life (yrs)", 1, 100, 50, 1)

# ─────────────────────────────────────────────
# RUN CALCULATION
# ─────────────────────────────────────────────
scenario_notes = []
scenario_capex_list = list(capex_list)
scenario_qi_gas = float(qi_gas)
scenario_di_gas = float(di_gas)
scenario_b_gas = float(b_gas)

if scenario.startswith("1M CAPEX"):
    scenario_capex_list = [(start_date.year, start_date.month, 1_000_000.0)]
    scenario_qi_gas = float(qi_oil) * 2.664
    scenario_di_gas = 3.55
    scenario_b_gas = 0.0
    scenario_notes.append("Applied upfront CAPEX: $1,000,000 at the start month (t=0).")
    scenario_notes.append("Gas forced to linked-GOR: qi_gas = qi_oil × 2.664; Di_gas = 3.55% eff/yr; b_gas = 0.")

if scenario_notes:
    st.info("Scenario overrides:\n- " + "\n- ".join(scenario_notes))

inputs = EconInputs(
    case_name=case_name,
    operator=operator,
    reservoir=reservoir,
    location=location,
    state=state,
    reserve_cat=reserve_cat,
    start_date=start_date,
    show_years=int(show_years),
    qi_oil=float(qi_oil),
    di_oil_eff_pct=float(di_oil),
    b_oil=float(b_oil),
    di_oil_min_pct=float(di_oil_min),
    el_oil=float(el_oil),
    qi_water=float(qi_water),
    qi_gas=float(scenario_qi_gas),
    di_gas_eff_pct=float(scenario_di_gas),
    b_gas=float(scenario_b_gas),
    WI=float(WI),
    NRI=float(NRI),
    oil_price_init=float(oil_price_init),
    oil_esc_pct=float(oil_esc * 100.0),
    gas_price_init=float(gas_price_init),
    gas_esc_pct=float(gas_esc * 100.0),
    fixed_loe=float(fixed_loe),
    loe_esc_pct=float(loe_esc * 100.0),
    var_oil=float(var_oil),
    var_gas=float(var_gas),
    var_water=float(var_water),
    oil_sev_pct=float(oil_sev * 100.0),
    gas_sev_pct=float(gas_sev * 100.0),
    adval_pct=float(adval * 100.0),
    capex_list=tuple((int(y), int(m), float(a)) for (y, m, a) in scenario_capex_list),
    disc_rate_pct=float(disc_rate * 100.0),
    max_life_yrs=int(max_life),
)

def _load_monthly_timeseries(uploaded_file) -> pd.DataFrame:
    if uploaded_file is None:
        return pd.DataFrame()

    name = getattr(uploaded_file, "name", "").lower()
    if name.endswith(".csv"):
        raw = pd.read_csv(uploaded_file)
    elif name.endswith(".xlsx") or name.endswith(".xls"):
        raw = pd.read_excel(uploaded_file)
    else:
        raw = pd.read_csv(uploaded_file)

    df = raw.copy()
    df.columns = [str(c).strip() for c in df.columns]
    col_l = {c: c.lower() for c in df.columns}

    def find_col(*aliases):
        for a in aliases:
            for c, lc in col_l.items():
                if lc == a:
                    return c
        return None

    date_col = find_col("date", "period")
    if date_col and ("year" not in col_l.values() or "month" not in col_l.values()):
        dt = pd.to_datetime(df[date_col], errors="coerce")
        df["year"] = dt.dt.year
        df["month"] = dt.dt.month

    mapping = {
        "year": ["year", "yr"],
        "month": ["month", "mo", "mn"],
        "oil_gross": ["oil_gross", "oil gross", "oil gross (bbl)", "oil (bbl)", "q_oil", "oil"],
        "gas_gross": ["gas_gross", "gas gross", "gas gross (mcf)", "gas (mcf)", "q_gas", "gas"],
        "water_gross": ["water_gross", "water gross", "water (bbl)", "water"],
        "oil_price": ["oil_price", "oil price", "oil price ($/bbl)"],
        "gas_price": ["gas_price", "gas price", "gas price ($/mcf)"],
    }

    ren = {}
    for canon, aliases in mapping.items():
        c = find_col(*aliases)
        if c:
            ren[c] = canon

    df = df.rename(columns=ren)
    required = ["year", "month", "oil_gross", "gas_gross"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    keep = [c for c in ["year", "month", "oil_gross", "gas_gross", "water_gross", "oil_price", "gas_price"] if c in df.columns]
    df = df[keep].copy()
    df["year"] = df["year"].astype(float).astype(int)
    df["month"] = df["month"].astype(float).astype(int)
    for c in ["oil_gross", "gas_gross", "water_gross", "oil_price", "gas_price"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["year", "month", "oil_gross", "gas_gross"])
    df = df[(df["month"] >= 1) & (df["month"] <= 12)].copy()
    if df.empty:
        raise ValueError("No valid rows after parsing. Check month values are 1–12 and numeric columns are not blank.")

    # Ensure uniqueness of (year, month)
    dup = df.duplicated(subset=["year", "month"], keep=False)
    if dup.any():
        samples = df.loc[dup, ["year", "month"]].head(10).values.tolist()
        raise ValueError(f"Duplicate (year, month) rows found (showing up to 10): {samples}")

    df = df.sort_values(["year", "month"]).reset_index(drop=True)

    # Detect gaps (optional informational warning; economics can still run)
    ym = (df["year"] * 12 + (df["month"] - 1)).astype(int).to_numpy()
    if len(ym) > 1:
        gaps = (ym[1:] - ym[:-1]) > 1
        if gaps.any():
            first_gap_at = int(df.index[1:][gaps][0])
            y1 = int(df.loc[first_gap_at - 1, "year"])
            m1 = int(df.loc[first_gap_at - 1, "month"])
            y2 = int(df.loc[first_gap_at, "year"])
            m2 = int(df.loc[first_gap_at, "month"])
            st.warning(f"Time series has missing months between {y1}-{m1:02d} and {y2}-{m2:02d}.")
    return df


if data_source == "Upload monthly time series":
    try:
        df_ts = _load_monthly_timeseries(ts_file)
    except Exception as e:
        st.error(f"Failed to load time series: {e}")
        df_ts = pd.DataFrame()

    if df_ts.empty:
        st.warning("Upload a monthly time series (CSV/XLSX) to run economics in upload mode.")
        results = {
            "monthly": [],
            "shown_ann": pd.DataFrame(),
            "rem_ann": pd.DataFrame(),
            "all_ann": pd.DataFrame(),
            "pw_profile": {},
            "totals": {
                "tot_oil_gross": 0.0,
                "tot_gas_gross": 0.0,
                "tot_oil_net": 0.0,
                "tot_gas_net": 0.0,
                "tot_rev": 0.0,
                "tot_tax": 0.0,
                "tot_cost": 0.0,
                "tot_capex": 0.0,
                "tot_cf": 0.0,
                "tot_disc_cf": 0.0,
            },
            "capex_total": 0.0,
            "payout_year": None,
            "irr": None,
            "roi_disc": 0.0,
            "roi_undisc": 0.0,
        }
    else:
        with st.expander("📄 Uploaded time series preview", expanded=False):
            st.dataframe(df_ts.head(50), use_container_width=True, hide_index=True)
        results = run_case_from_timeseries(inputs, df_ts, apply_econ_limit=ts_apply_el)
else:
    results = run_case(inputs)

monthly = results["monthly"]
shown_ann = results["shown_ann"]
rem_ann = results["rem_ann"]
all_ann = results["all_ann"]


# ─────────────────────────────────────────────
# PW PROFILE
# ─────────────────────────────────────────────
pw_rates = [0.0, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60]
pw_profile = results["pw_profile"]

# ─────────────────────────────────────────────
# TOTALS
# ─────────────────────────────────────────────
df_all = pd.DataFrame(monthly) if monthly else pd.DataFrame()
total_months = len(monthly)
project_life_yrs = total_months / 12.0

tot_oil_gross = results["totals"]["tot_oil_gross"]  # bbl
tot_gas_gross = results["totals"]["tot_gas_gross"]  # Mcf
tot_oil_net   = results["totals"]["tot_oil_net"]
tot_gas_net   = results["totals"]["tot_gas_net"]
tot_rev       = results["totals"]["tot_rev"]
tot_tax       = results["totals"]["tot_tax"]
tot_cost      = results["totals"]["tot_cost"]
tot_capex     = results["totals"]["tot_capex"]
tot_cf        = results["totals"]["tot_cf"]
tot_disc_cf   = results["totals"]["tot_disc_cf"]

shown_oil_g   = shown_ann["oil_gross"].sum() if not shown_ann.empty else 0
shown_gas_g   = shown_ann["gas_gross"].sum() if not shown_ann.empty else 0
rem_oil_g     = rem_ann["oil_gross"].sum()   if not rem_ann.empty else 0
rem_gas_g     = rem_ann["gas_gross"].sum()   if not rem_ann.empty else 0

capex_total = sum(c[2] for c in scenario_capex_list)
payout_year = compute_payout(all_ann) if not all_ann.empty else None

# ROI
roi_disc   = (tot_disc_cf - capex_total) / capex_total if capex_total > 0 else 0.0
roi_undisc = (tot_cf - capex_total) / capex_total if capex_total > 0 else 0.0


# ═══════════════════════════════════════════════════════════════════════════
# LAYOUT  — MAIN
# ═══════════════════════════════════════════════════════════════════════════

st.markdown(f"""
<div class="main-header">
  <h1>🛢️ ECONOMIC PROJECTION</h1>
  <p>Case: <b>{case_name}</b> &nbsp;|&nbsp;
     Operator: <b>{operator}</b> &nbsp;|&nbsp;
     Reservoir: <b>{reservoir}</b> &nbsp;|&nbsp;
     State: <b>{state}</b> &nbsp;|&nbsp;
     Reserve Cat.: <b>{reserve_cat}</b>
  </p>
  <p>Discount Rate: <b>{disc_rate*100:.2f}%</b> &nbsp;|&nbsp;
     WI: <b>{WI*100:.5f}%</b> &nbsp;|&nbsp;
     NRI: <b>{NRI*100:.5f}%</b> &nbsp;|&nbsp;
     As of: <b>{start_date.strftime('%m/%d/%Y')}</b>
  </p>
</div>
""", unsafe_allow_html=True)

if scenario.startswith("1M CAPEX") and capex_total > 0 and not all_ann.empty:
    irr_pct = float(results.get("irr") or 0.0) * 100.0
    payout_year_simple = 0
    cum_cf = all_ann["cf"].cumsum()
    yrs = all_ann["year"].astype(int).tolist()
    for y, c in zip(yrs, cum_cf.tolist()):
        if float(c) >= 0.0:
            payout_year_simple = int(y)
            break
    years_to_payout = max(0, payout_year_simple - int(start_date.year)) if payout_year_simple else 0

    pw10_net = float(pw_profile.get(0.10, 0.0))  # $
    pw10_op = pw10_net + float(capex_total)
    moic_u = (float(tot_cf) + float(capex_total)) / float(capex_total)
    moic_d_10 = pw10_op / float(capex_total)

    st.markdown(
        f"**Bottom line:** At ${capex_total/1_000_000:.0f}M CAPEX this well more than doubles capital "
        f"undiscounted ({moic_u:.2f}x MOIC), pays out in {years_to_payout} years, and has an {irr_pct:.2f}% IRR "
        f"— a viable project at any hurdle rate below ~{irr_pct:.2f}%. At the standard 10% engineering hurdle it "
        f"falls just short by ${abs(pw10_net/1000.0):,.0f}K NPV."
    )

    st.markdown('<div class="section-header">ECON DASHBOARD (1M CAPEX)</div>', unsafe_allow_html=True)
    k1, k2, k3, k4, k5, k6, k7 = st.columns(7)
    with k1:
        st.metric("IRR", f"{irr_pct:.2f}%")
    with k2:
        st.metric("MOIC (undisc.)", f"{moic_u:.3f}x")
    with k3:
        st.metric("MOIC (disc. 10%)", f"{moic_d_10:.3f}x")
    with k4:
        st.metric("PW @ 10% (M$)", f"{pw10_net/1000.0:,.2f}")
    with k5:
        st.metric("Net CF (undisc., M$)", f"{tot_cf/1000.0:,.2f}")
    with k6:
        st.metric("Payout year", f"{payout_year_simple}")
    with k7:
        st.metric("Project life", f"{project_life_yrs:.1f} yrs")

    v1, v2, v3 = st.columns(3)
    with v1:
        st.metric("Total oil", f"{tot_oil_gross/1000.0:,.2f} Mbbl")
    with v2:
        st.metric("Total gas", f"{tot_gas_gross/1000.0:,.2f} MMcf")
    with v3:
        st.metric("CAPEX", f"${capex_total:,.0f}")


# ─────────────────────────────────────────────
# CUMULATIVE SUMMARY BANNER
# ─────────────────────────────────────────────
c1, c2, c3 = st.columns(3)
with c1:
    st.markdown(f"""
    <div class="kpi-box">
      <div class="kpi-label">Est. Cum Oil (Mbbl)</div>
      <div class="kpi-value">{tot_oil_gross/1000:.2f}</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-label">Est. Cum Gas (MMcf)</div>
      <div class="kpi-value">{tot_gas_gross/1000:.2f}</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-label">Project Life (Years)</div>
      <div class="kpi-value">{project_life_yrs:.1f}</div>
    </div>
    """, unsafe_allow_html=True)
with c2:
    st.markdown(f"""
    <div class="kpi-box">
      <div class="kpi-label">Initial Oil Rate (bbl/mo)</div>
      <div class="kpi-value">{qi_oil:.2f}</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-label">Initial Decline (% / yr)</div>
      <div class="kpi-value">{di_oil:.3f}  b = {b_oil:.2f}</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-label">Abandonment Rate (bbl/mo)</div>
      <div class="kpi-value">{el_oil:.2f}</div>
    </div>
    """, unsafe_allow_html=True)
abdn_str = f"{monthly[-1]['month']:02d}/{monthly[-1]['year']}" if monthly else "N/A"
with c3:
    st.markdown(f"""
    <div class="kpi-box">
      <div class="kpi-label">PW @ {disc_rate*100:.0f}% (M$)</div>
      <div class="kpi-value">{pw_profile.get(disc_rate, 0)/1000:.2f}</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-label">Total Non-Disc CF (M$)</div>
      <div class="kpi-value">{tot_cf/1000:.2f}</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-label">Abandon Date</div>
      <div class="kpi-value">{abdn_str}</div>
    </div>
    """, unsafe_allow_html=True)

# ─────────────────────────────────────────────
# ANNUAL ECONOMIC PROJECTION TABLE
# ─────────────────────────────────────────────
with st.expander("✅ Reference validation (repo workbooks)", expanded=False):
    try:
        import openpyxl  # type: ignore
    except Exception as e:
        st.error(f"openpyxl is required for validation: {e}")
        openpyxl = None

    if openpyxl is not None:
        cval1, cval2 = st.columns(2)
        with cval1:
            if st.button("Validate Economic_Projection_EXAMPLE.xlsx", use_container_width=True):
                wb = openpyxl.load_workbook("Economic_Projection_EXAMPLE.xlsx", data_only=True)
                ws_a = wb["Assumptions"]
                assm = {}
                for r in range(1, ws_a.max_row + 1):
                    k = ws_a.cell(r, 1).value
                    v = ws_a.cell(r, 2).value
                    if isinstance(k, str) and v is not None and k.strip():
                        assm[k.strip()] = v

                chk_inputs = EconInputs(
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
                chk = run_case(chk_inputs)

                ws_eco = wb["Economic Projection"]
                max_abs = 0.0
                for rr in range(14, 19):
                    year = ws_eco.cell(rr, 1).value
                    if year is None:
                        continue
                    app_row = chk["all_ann"][chk["all_ann"]["year"] == int(year)].iloc[0]
                    expected = {
                        "oil_gross": ws_eco.cell(rr, 2).value * 1000.0,
                        "gas_gross": ws_eco.cell(rr, 3).value * 1000.0,
                        "oil_net": ws_eco.cell(rr, 4).value * 1000.0,
                        "gas_net": ws_eco.cell(rr, 5).value * 1000.0,
                        "total_rev": ws_eco.cell(rr, 8).value * 1000.0,
                        "total_cost": ws_eco.cell(rr, 10).value * 1000.0,
                        "total_tax": ws_eco.cell(rr, 11).value * 1000.0,
                        "cf": ws_eco.cell(rr, 13).value * 1000.0,
                        "cum_disc_cf": ws_eco.cell(rr, 14).value * 1000.0,
                    }
                    for k, exp in expected.items():
                        max_abs = max(max_abs, abs(float(app_row[k]) - float(exp)))

                st.success(f"Max abs difference (dollars): {max_abs:,.4f}")

        with cval2:
            if st.button("Validate Econ_Formula_Model_1M_CAPEX.xlsx", use_container_width=True):
                wb = openpyxl.load_workbook("Econ_Formula_Model_1M_CAPEX.xlsx", data_only=True)
                ws_i = wb["Inputs"]
                ws_e = wb["Economics"]

                qi_oil = float(ws_i["B4"].value)
                gor = float(ws_i["B7"].value)
                capex = float(ws_i["B32"].value)
                sy = int(ws_i["B33"].value)
                sm = int(ws_i["B34"].value)

                chk_inputs = EconInputs(
                    start_date=date(sy, sm, 1),
                    show_years=15,
                    qi_oil=qi_oil,
                    di_oil_eff_pct=float(ws_i["B5"].value),
                    b_oil=float(ws_i["B6"].value),
                    qi_gas=qi_oil * gor,
                    di_gas_eff_pct=float(ws_i["B9"].value),
                    b_gas=float(ws_i["B10"].value),
                    el_oil=float(ws_i["B11"].value),
                    WI=float(ws_i["B14"].value),
                    NRI=float(ws_i["B15"].value),
                    oil_price_init=float(ws_i["B17"].value),
                    gas_price_init=float(ws_i["B18"].value),
                    oil_esc_pct=float(ws_i["B19"].value),
                    gas_esc_pct=float(ws_i["B20"].value),
                    fixed_loe=float(ws_i["B22"].value),
                    var_oil=float(ws_i["B23"].value),
                    var_gas=float(ws_i["B24"].value),
                    loe_esc_pct=float(ws_i["B25"].value),
                    oil_sev_pct=float(ws_i["B27"].value),
                    gas_sev_pct=float(ws_i["B28"].value),
                    adval_pct=float(ws_i["B29"].value),
                    disc_rate_pct=float(ws_i["B31"].value),
                    capex_list=((sy, sm, capex),),
                    max_life_yrs=50,
                )

                chk = run_case(chk_inputs)
                disc = chk_inputs.disc_rate_pct / 100.0
                pw_net_m = float(chk["pw_profile"].get(disc, 0.0)) / 1000.0
                pw_op_m = (float(chk["pw_profile"].get(disc, 0.0)) + capex) / 1000.0

                expected_pw_op_m = float(ws_e["B23"].value)
                expected_pw_net_m = float(ws_e["B24"].value)
                expected_irr = float(ws_e["B28"].value)

                st.write(
                    pd.DataFrame(
                        [
                            {"Metric": "PW op (M$)", "Expected": expected_pw_op_m, "Got": pw_op_m, "AbsDiff": abs(pw_op_m - expected_pw_op_m)},
                            {"Metric": "PW net (M$)", "Expected": expected_pw_net_m, "Got": pw_net_m, "AbsDiff": abs(pw_net_m - expected_pw_net_m)},
                            {"Metric": "IRR", "Expected": expected_irr, "Got": float(chk["irr"] or 0.0), "AbsDiff": abs(float(chk["irr"] or 0.0) - expected_irr)},
                        ]
                    )
                )

st.markdown('<div class="section-header">ANNUAL ECONOMIC PROJECTION (M$ = Thousands of Dollars)</div>',
            unsafe_allow_html=True)

def format_row(row, is_rem=False, is_total=False, row_class=""):
    """Format a single annual row as HTML <tr>."""
    def f(v, dec=2): return f"{v:,.2f}"
    def fi(v): return f"{v:.2f}"

    label = row["year"] if not is_rem and not is_total else (
        f"Rem." if is_rem else f"Total  {project_life_yrs:.1f}"
    )
    cls = f'class="{row_class}"' if row_class else ""

    oil_g  = row["oil_gross"] / 1000      # bbl → Mbbl
    gas_g  = row["gas_gross"] / 1000      # Mcf → MMcf
    oil_n  = row["oil_net"]   / 1000
    gas_n  = row["gas_net"]   / 1000
    rev    = row["total_rev"] / 1000      # $ → M$
    cost   = row["total_cost"] / 1000
    tax    = row["total_tax"]  / 1000
    capex  = row.get("capex", 0.0) / 1000 if not isinstance(row.get("capex"), float) else row["capex"] / 1000
    cf     = row["cf"]         / 1000
    cdf    = row["cum_disc_cf"] / 1000

    return (f'<tr {cls}>'
            f'<td style="text-align:center">{label}</td>'
            f'<td>{f(oil_g,2)}</td><td>{f(gas_g,2)}</td>'
            f'<td>{f(oil_n,2)}</td><td>{f(gas_n,2)}</td>'
            f'<td>{fi(row["oil_price"])}</td><td>{fi(row["gas_price"])}</td>'
            f'<td>{f(rev)}</td>'
            f'<td>{f(cost)}</td><td>{f(tax)}</td><td>{f(capex)}</td>'
            f'<td>{f(cf)}</td><td>{f(cdf)}</td>'
            f'</tr>')


table_html = """
<table class="eco-table" style="width:100%; border-collapse:collapse;">
<thead>
<tr>
  <th style="text-align:center">Year</th>
  <th>Oil Gross<br>(Mbbl)</th><th>Gas Gross<br>(MMcf)</th>
  <th>Oil Net<br>(Mbbl)</th><th>Gas Net<br>(MMcf)</th>
  <th>Oil Price<br>($/bbl)</th><th>Gas Price<br>($/Mcf)</th>
  <th>Oil &amp; Gas<br>Rev. Net (M$)</th>
  <th>Costs Net<br>(M$)</th><th>Taxes Net<br>(M$)</th>
  <th>Invest. Net<br>(M$)</th>
  <th>NonDisc. CF<br>Annual (M$)</th>
  <th>Cum Disc. CF<br>(M$)</th>
</tr>
</thead>
<tbody>
"""

# Shown years
for _, row in shown_ann.iterrows():
    table_html += format_row(row)

# Remaining subtotal
if not rem_ann.empty:
    rem_row = {
        "year": "Rem.",
        "oil_gross":   rem_ann["oil_gross"].sum(),
        "gas_gross":   rem_ann["gas_gross"].sum(),
        "oil_net":     rem_ann["oil_net"].sum(),
        "gas_net":     rem_ann["gas_net"].sum(),
        "oil_price":   rem_ann["oil_price"].mean(),
        "gas_price":   rem_ann["gas_price"].mean(),
        "total_rev":   rem_ann["total_rev"].sum(),
        "total_cost":  rem_ann["total_cost"].sum(),
        "total_tax":   rem_ann["total_tax"].sum(),
        "capex":       rem_ann["capex"].sum(),
        "cf":          rem_ann["cf"].sum(),
        "cum_disc_cf": all_ann["cum_disc_cf"].iloc[-1],
    }
    table_html += (
        f'<tr class="subtotal">'
        f'<td style="text-align:left"><b>Rem.</b></td>'
        f'<td>{rem_row["oil_gross"]/1000:,.2f}</td>'
        f'<td>{rem_row["gas_gross"]/1000:,.2f}</td>'
        f'<td>{rem_row["oil_net"]/1000:,.2f}</td>'
        f'<td>{rem_row["gas_net"]/1000:,.2f}</td>'
        f'<td>{rem_row["oil_price"]:.2f}</td>'
        f'<td>{rem_row["gas_price"]:.2f}</td>'
        f'<td>{rem_row["total_rev"]/1000:,.2f}</td>'
        f'<td>{rem_row["total_cost"]/1000:,.2f}</td>'
        f'<td>{rem_row["total_tax"]/1000:,.2f}</td>'
        f'<td>{rem_row["capex"]/1000:,.2f}</td>'
        f'<td>{rem_row["cf"]/1000:,.2f}</td>'
        f'<td>{rem_row["cum_disc_cf"]/1000:,.2f}</td>'
        f'</tr>'
    )

# Grand total
total_row_data = {
    "year": f"Total  {project_life_yrs:.1f}",
    "oil_gross":  tot_oil_gross, "gas_gross":  tot_gas_gross,
    "oil_net":    tot_oil_net,   "gas_net":    tot_gas_net,
    "oil_price":  oil_price_init,"gas_price":  gas_price_init,
    "total_rev":  tot_rev,       "total_cost": tot_cost,
    "total_tax":  tot_tax,       "capex":      tot_capex,
    "cf":         tot_cf,        "cum_disc_cf":tot_disc_cf,
}
table_html += (
    f'<tr class="total-row">'
    f'<td style="text-align:left"><b>{total_row_data["year"]}</b></td>'
    f'<td>{tot_oil_gross/1000:,.2f}</td>'
    f'<td>{tot_gas_gross/1000:,.2f}</td>'
    f'<td>{tot_oil_net/1000:,.2f}</td>'
    f'<td>{tot_gas_net/1000:,.2f}</td>'
    f'<td>{oil_price_init:.2f}</td>'
    f'<td>{gas_price_init:.2f}</td>'
    f'<td>{tot_rev/1000:,.2f}</td>'
    f'<td>{tot_cost/1000:,.2f}</td>'
    f'<td>{tot_tax/1000:,.2f}</td>'
    f'<td>{tot_capex/1000:,.2f}</td>'
    f'<td>{tot_cf/1000:,.2f}</td>'
    f'<td>{tot_disc_cf/1000:,.2f}</td>'
    f'</tr>'
)

# Ultimate (reserves)
table_html += (
    f'<tr style="background:#fafafa; font-style:italic;">'
    f'<td style="text-align:left">Ult.</td>'
    f'<td>{tot_oil_gross/1000:,.2f}</td>'
    f'<td>{tot_gas_gross/1000:,.2f}</td>'
    f'<td colspan="11"></td>'
    f'</tr>'
)

table_html += "</tbody></table>"
with st.expander("📄 Annual Table (inline)", expanded=False):
    st.markdown(table_html, unsafe_allow_html=True)


# ─────────────────────────────────────────────
# ECO INDICATORS + PW PROFILE — SIDE BY SIDE
# ─────────────────────────────────────────────
st.markdown('<div class="section-header">ECONOMIC INDICATORS & PRESENT WORTH PROFILE</div>',
            unsafe_allow_html=True)

col_eco, col_pw = st.columns([1, 1])

with col_eco:
    st.markdown("**Eco. Indicators**")

    pw_at_disc = pw_profile.get(disc_rate, 0.0) / 1000.0   # M$
    pw_at_0    = pw_profile.get(0.0, 0.0) / 1000.0

    eco_data = {
        "Return on Investment (disc.)":   f"{roi_disc:.3f}",
        "Return on Investment (undisc.)": f"{roi_undisc:.3f}",
        "Years to Payout":
            f"{payout_year - start_date.year:.2f}" if payout_year else "Never",
        f"PW @ {disc_rate*100:.0f}% (M$)": f"{pw_at_disc:,.2f}",
        "Initial Rate (bbl/mo)":          f"{qi_oil:.2f}",
        "Abandonment (bbl/mo)":           f"{el_oil:.2f}",
        "Initial Decline (%/yr)":
            f"{di_oil:.3f}  b = {b_oil:.2f}",
        "Working Interest":               f"{WI*100:.5f}%",
        "Revenue Interest":               f"{NRI*100:.5f}%",
    }

    for k, v in eco_data.items():
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;'
            f'padding:3px 8px;border-bottom:1px solid #eee;font-size:0.8rem;">'
            f'<span>{k}</span><span><b>{v}</b></span></div>',
            unsafe_allow_html=True,
        )

with col_pw:
    st.markdown(f"**Present Worth Profile (M$) — Discounted Monthly, As of {start_date.strftime('%m/%d/%Y')}**")

    pw_rows = []
    pw_items = [
        (0.00,0.05),(0.08,0.10),(0.12,0.15),(0.20,0.25),(0.30,0.40),(0.50,0.60)
    ]
    for r1, r2 in pw_items:
        v1 = pw_profile.get(r1, 0.0) / 1000.0
        v2 = pw_profile.get(r2, 0.0) / 1000.0
        pw_rows.append({
            f"PW {r1*100:.0f}%": f"{v1:,.2f}",
            f"PW {r2*100:.0f}%": f"{v2:,.2f}",
        })

    pw_html = '<table style="width:100%;font-size:0.78rem;border-collapse:collapse;">'
    pw_html += '<tr style="background:#1a3a5c;color:white;">' \
               '<th style="padding:4px 10px">Rate</th><th>PW (M$)</th>' \
               '<th style="padding:4px 10px">Rate</th><th>PW (M$)</th></tr>'
    for row in pw_rows:
        keys = list(row.keys())
        pw_html += (f'<tr style="border-bottom:1px solid #eee;">'
                    f'<td style="padding:3px 10px;">{keys[0]}</td>'
                    f'<td style="font-weight:600; padding:3px 8px;">{row[keys[0]]}</td>'
                    f'<td style="padding:3px 10px;">{keys[1]}</td>'
                    f'<td style="font-weight:600; padding:3px 8px;">{row[keys[1]]}</td>'
                    f'</tr>')
    pw_html += "</table>"
    st.markdown(pw_html, unsafe_allow_html=True)


# ─────────────────────────────────────────────
# CHARTS
# ─────────────────────────────────────────────
st.markdown('<div class="section-header">PRODUCTION & CASHFLOW CHARTS</div>',
            unsafe_allow_html=True)

import json

if scenario.startswith("1M CAPEX") and capex_total > 0:
    irr_pct = float(results.get("irr") or 0.0) * 100.0
    op_cf_total = float(tot_cf) + float(capex_total)
    moic_u = op_cf_total / float(capex_total)

    payout_year_simple = 0
    if not all_ann.empty:
        cum_cf = all_ann["cf"].cumsum()
        yrs = all_ann["year"].astype(int).tolist()
        for y, c in zip(yrs, cum_cf.tolist()):
            if float(c) >= 0.0:
                payout_year_simple = int(y)
                break
    years_to_payout = max(0, payout_year_simple - int(start_date.year)) if payout_year_simple else 0

    npv10_m = float(pw_profile.get(0.10, 0.0)) / 1000.0  # M$ (thousands of dollars)
    npv10_k = int(round(npv10_m))
    st.markdown(
        f"**Bottom line:** At ${capex_total/1_000_000:.0f}M CAPEX this well more than doubles capital "
        f"undiscounted ({moic_u:.2f}x MOIC), pays out in {years_to_payout} years, and has an {irr_pct:.2f}% IRR "
        f"— a viable project at any hurdle rate below ~{irr_pct:.2f}%. At the standard 10% engineering hurdle it "
        f"falls just short by ${abs(npv10_k):,}K NPV."
    )

tab_prod, tab_econ, tab_cf, tab_pw, tab_annual = st.tabs([
    "📉 Production declines", "💰 Economics", "📊 Cash Flow", "📈 PW Profile", "📄 Annual Table"
])

if all_ann is not None and not all_ann.empty:
    with tab_prod:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Monthly Oil Production**")
            df_mo = pd.DataFrame(monthly)
            if not df_mo.empty:
                df_mo["date"] = pd.to_datetime(
                    {
                        "year": df_mo["year"].astype(int),
                        "month": df_mo["month"].astype(int),
                        "day": 1,
                    }
                )
                df_plot = df_mo[["date", "oil_gross"]].copy()
                df_plot = df_plot.set_index("date")
                df_plot.columns = ["Oil (bbl/mo)"]
                st.line_chart(df_plot)
        with c2:
            st.markdown("**Monthly Gas Production**")
            if not df_mo.empty:
                df_g = df_mo[["date", "gas_gross"]].copy()
                df_g = df_g.set_index("date")
                df_g.columns = ["Gas (Mcf/mo)"]
                st.line_chart(df_g)

    with tab_econ:
        st.markdown("**Annual revenue vs. costs & taxes (M$)**")
        plot_df = all_ann[["year","total_rev","total_cost","total_tax"]].copy()
        plot_df["total_rev"]  /= 1000
        plot_df["total_cost"] /= 1000
        plot_df["total_tax"]  /= 1000
        plot_df.columns = ["Year","Revenue","Costs","Taxes"]
        plot_df = plot_df.set_index("Year")
        st.bar_chart(plot_df)

    with tab_cf:
        st.markdown("**Annual & Cumulative Cash Flow (M$)**")
        plot_cf = all_ann[["year","cf","cum_disc_cf"]].copy()
        plot_cf["cf"]         /= 1000
        plot_cf["cum_disc_cf"]/= 1000
        plot_cf.columns = ["Year","Annual CF","Cum Disc CF"]
        plot_cf = plot_cf.set_index("Year")
        st.line_chart(plot_cf)

    with tab_pw:
        st.markdown("**Present worth vs. discount rate (M$)**")
        pw_df = pd.DataFrame(
            [(r * 100, v / 1000) for r, v in sorted(pw_profile.items())],
            columns=["Discount Rate (%)", "PW (M$)"]
        ).set_index("Discount Rate (%)")
        st.line_chart(pw_df)

    with tab_annual:
        st.markdown("**TRC-style annual table**")
        st.markdown(table_html, unsafe_allow_html=True)


# ─────────────────────────────────────────────
# EXPENSE SUMMARY
# ─────────────────────────────────────────────
st.markdown('<div class="section-header">EXPENSE & REVENUE SUMMARY</div>',
            unsafe_allow_html=True)

col_exp, col_revs = st.columns(2)
with col_exp:
    st.markdown("**Expense Summary (Annual Avg)**")
    avg_yrs = project_life_yrs if project_life_yrs > 0 else 1
    exp_items = {
        "Fixed LOE ($/mo)":          f"${fixed_loe:,.2f}",
        "Variable Oil ($/bbl)":       f"${var_oil:.2f}",
        "Variable Gas ($/Mcf)":       f"${var_gas:.3f}",
        "Variable Water ($/bbl)":     f"${var_water:.2f}",
        "Oil Severance Tax":          f"{oil_sev*100:.2f}%",
        "Gas Severance Tax":          f"{gas_sev*100:.2f}%",
        "Ad Valorem Tax":             f"{adval*100:.2f}% of net rev",
        "Total CAPEX":                f"${capex_total:,.0f}",
        "Avg Annual Total Cost (M$)": f"${tot_cost/avg_yrs/1000:,.2f}",
    }
    for k, v in exp_items.items():
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;'
            f'padding:3px 8px;border-bottom:1px solid #eee;font-size:0.8rem;">'
            f'<span>{k}</span><span><b>{v}</b></span></div>',
            unsafe_allow_html=True,
        )

with col_revs:
    st.markdown("**Revenue Summary (Total Life)**")
    oil_rev_tot = tot_rev * (tot_oil_net / (tot_oil_net + tot_gas_net * gas_price_init / oil_price_init + 1e-10))
    gas_rev_tot = tot_rev - oil_rev_tot
    rev_items = {
        "Total Oil Revenue (M$)":    f"${tot_oil_net/1000*oil_price_init:,.2f}",
        "Total Gas Revenue (M$)":    f"${tot_gas_net/1000*gas_price_init:,.2f}",
        "Total Revenue Net (M$)":    f"${tot_rev/1000:,.2f}",
        "Total Taxes (M$)":          f"${tot_tax/1000:,.2f}",
        "Total Costs (M$)":          f"${tot_cost/1000:,.2f}",
        "Total CAPEX (M$)":          f"${tot_capex/1000:,.2f}",
        "Total CF Non-Disc (M$)":    f"${tot_cf/1000:,.2f}",
        f"PW @ {disc_rate*100:.0f}% (M$)": f"${pw_profile.get(disc_rate,0)/1000:,.2f}",
        "Effective Tax Rate":        f"{tot_tax/tot_rev*100:.2f}% of revenue" if tot_rev > 0 else "N/A",
    }
    for k, v in rev_items.items():
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;'
            f'padding:3px 8px;border-bottom:1px solid #eee;font-size:0.8rem;">'
            f'<span>{k}</span><span><b>{v}</b></span></div>',
            unsafe_allow_html=True,
        )


# ─────────────────────────────────────────────
# MONTHLY DETAIL (COLLAPSIBLE)
# ─────────────────────────────────────────────
with st.expander("📋 Monthly Detail Table (first 60 months)", expanded=False):
    if monthly:
        df_det = pd.DataFrame(monthly[:60])[[
            "year","month","oil_gross","gas_gross","oil_net","gas_net",
            "oil_price","gas_price","total_rev","total_cost","total_tax",
            "cf","disc_cf"
        ]].copy()
        df_det.columns = [
            "Year","Month","Oil Gross (bbl)","Gas Gross (Mcf)",
            "Oil Net (bbl)","Gas Net (Mcf)","Oil Price","Gas Price",
            "Revenue ($)","Costs ($)","Taxes ($)","CF ($)","Disc CF ($)"
        ]
        for col in ["Oil Gross (bbl)","Gas Gross (Mcf)","Oil Net (bbl)","Gas Net (Mcf)",
                    "Revenue ($)","Costs ($)","Taxes ($)","CF ($)","Disc CF ($)"]:
            df_det[col] = df_det[col].map(lambda x: f"{x:,.2f}")
        st.dataframe(df_det, use_container_width=True, hide_index=True)


# ─────────────────────────────────────────────
# DOWNLOAD
# ─────────────────────────────────────────────
st.markdown('<div class="section-header">EXPORT</div>', unsafe_allow_html=True)

if not all_ann.empty:
    # Export annual CSV
    export_cols = [
        "year",
        "oil_gross",
        "gas_gross",
        "oil_net",
        "gas_net",
        "oil_price",
        "gas_price",
        "total_rev",
        "total_cost",
        "total_tax",
        "capex",
        "cf",
        "disc_cf",
        "cum_disc_cf",
    ]

    export_df = shown_ann[export_cols].copy() if not shown_ann.empty else all_ann[export_cols].head(0).copy()

    if not rem_ann.empty:
        rem = rem_ann.sum(numeric_only=True).to_dict()
        rem_row = {c: rem.get(c, 0.0) for c in export_cols}
        rem_row["year"] = "Rem."
        rem_row["oil_price"] = float(all_ann["oil_price"].iloc[-1])
        rem_row["gas_price"] = float(all_ann["gas_price"].iloc[-1])
        rem_row["cum_disc_cf"] = float(all_ann["cum_disc_cf"].iloc[-1])
        export_df = pd.concat([export_df, pd.DataFrame([rem_row])], ignore_index=True)

    total = all_ann.sum(numeric_only=True).to_dict()
    total_row = {c: total.get(c, 0.0) for c in export_cols}
    total_row["year"] = f"Total {project_life_yrs:.1f}"
    total_row["oil_price"] = float(all_ann["oil_price"].iloc[0])
    total_row["gas_price"] = float(all_ann["gas_price"].iloc[0])
    total_row["cum_disc_cf"] = float(all_ann["cum_disc_cf"].iloc[-1])
    export_df = pd.concat([export_df, pd.DataFrame([total_row])], ignore_index=True)

    for c in [c for c in export_cols if c != "year"]:
        export_df[c] = export_df[c].astype(float)

    export_df["oil_gross"] /= 1000;  export_df["gas_gross"] /= 1000
    export_df["oil_net"]   /= 1000;  export_df["gas_net"]   /= 1000
    export_df["total_rev"] /= 1000;  export_df["total_cost"] /= 1000
    export_df["total_tax"] /= 1000;  export_df["capex"]      /= 1000
    export_df["cf"]        /= 1000;  export_df["disc_cf"]    /= 1000
    export_df["cum_disc_cf"] /= 1000

    export_df.columns = [
        "Year","Oil Gross (Mbbl)","Gas Gross (MMcf)",
        "Oil Net (Mbbl)","Gas Net (MMcf)",
        "Oil Price ($/bbl)","Gas Price ($/Mcf)",
        "Revenue Net (M$)","Costs Net (M$)","Taxes Net (M$)","CAPEX Net (M$)",
        "NonDisc CF (M$)","Disc CF (M$)","Cum Disc CF (M$)"
    ]

    csv_buf = io.StringIO()
    export_df.to_csv(csv_buf, index=False)

    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            "⬇️ Download Annual Summary (CSV)",
            data=csv_buf.getvalue(),
            file_name=f"econ_projection_{case_name.replace(' ','_')}.csv",
            mime="text/csv",
        )
    with c2:
        # Export monthly CSV
        if monthly:
            df_mo_exp = pd.DataFrame(monthly)
            buf2 = io.StringIO()
            df_mo_exp.to_csv(buf2, index=False)
            st.download_button(
                "⬇️ Download Monthly Detail (CSV)",
                data=buf2.getvalue(),
                file_name=f"monthly_detail_{case_name.replace(' ','_')}.csv",
                mime="text/csv",
            )

    @st.cache_data(show_spinner=False)
    def _xlsx_bytes(_inputs: EconInputs) -> bytes:
        return build_matching_workbook_bytes(_inputs)

    xlsx_inputs = inputs

    st.download_button(
        "⬇️ Download Matching Workbook (XLSX)",
        data=_xlsx_bytes(xlsx_inputs),
        file_name=f"econ_projection_{case_name.replace(' ','_')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# ─────────────────────────────────────────────
# FOOTER
# ─────────────────────────────────────────────
st.markdown("---")
st.markdown(
    f"""<div style="text-align:center; color:#888; font-size:0.75rem;">
    Oil &amp; Gas Economic Projection &nbsp;|&nbsp;
    Case: <b>{case_name}</b> &nbsp;|&nbsp;
    Generated: {datetime.now().strftime('%m/%d/%Y %I:%M %p')} &nbsp;|&nbsp;
    AlphaCarbon Analytics
    </div>""",
    unsafe_allow_html=True
)
