"""
All-in-One Financial Calculator
────────────────────────────────
Calculators included:
  1. Compound Interest
  2. Mortgage / Home Loan
  3. SIP (Systematic Investment Plan)
  4. Loan EMI
  5. Retirement Planner
  6. Inflation Impact
  7. Break-even Analysis
  8. Rule of 72

Run:  streamlit run tools/financial_calculator.py
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
from datetime import datetime, date

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="Financial Calculator Pro",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
# CUSTOM CSS
# ─────────────────────────────────────────────
st.markdown("""
<style>
    /* Main background */
    .stApp { background-color: #0f1117; }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1d2e 0%, #16192b 100%);
        border-right: 1px solid #2a2d3e;
    }

    /* Cards */
    .metric-card {
        background: linear-gradient(135deg, #1e2130 0%, #252840 100%);
        border: 1px solid #2e3250;
        border-radius: 12px;
        padding: 20px 24px;
        text-align: center;
        margin-bottom: 12px;
    }
    .metric-card .label {
        color: #8b8fa8;
        font-size: 13px;
        text-transform: uppercase;
        letter-spacing: 0.8px;
        margin-bottom: 6px;
    }
    .metric-card .value {
        color: #e8eaf0;
        font-size: 26px;
        font-weight: 700;
    }
    .metric-card .value.green { color: #4ade80; }
    .metric-card .value.blue  { color: #60a5fa; }
    .metric-card .value.amber { color: #fbbf24; }
    .metric-card .value.red   { color: #f87171; }

    /* Section header */
    .section-header {
        color: #c7d0f0;
        font-size: 22px;
        font-weight: 700;
        margin-bottom: 4px;
    }
    .section-sub {
        color: #5a5f7a;
        font-size: 13px;
        margin-bottom: 24px;
    }

    /* Nav items */
    .nav-item {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 10px 14px;
        border-radius: 8px;
        cursor: pointer;
        color: #8b8fa8;
        margin-bottom: 4px;
        font-size: 14px;
    }

    /* Divider */
    hr { border-color: #2a2d3e; }

    /* Streamlit metric override */
    [data-testid="metric-container"] {
        background: #1e2130;
        border: 1px solid #2e3250;
        border-radius: 10px;
        padding: 14px 18px;
    }

    /* Input labels */
    .stSlider label, .stNumberInput label, .stSelectbox label {
        color: #a0a4bc !important;
        font-size: 13px !important;
    }

    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        background: #1a1d2e;
        border-radius: 10px;
        padding: 4px;
        gap: 4px;
    }
    .stTabs [data-baseweb="tab"] {
        background: transparent;
        color: #6b7099;
        border-radius: 8px;
        font-size: 13px;
        padding: 8px 16px;
    }
    .stTabs [aria-selected="true"] {
        background: #2e3250 !important;
        color: #e8eaf0 !important;
    }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def fmt(value: float, prefix: str = "$") -> str:
    """Format a number as currency."""
    if abs(value) >= 1_000_000:
        return f"{prefix}{value/1_000_000:.2f}M"
    if abs(value) >= 1_000:
        return f"{prefix}{value:,.0f}"
    return f"{prefix}{value:.2f}"


def card(label: str, value: str, color: str = "") -> str:
    color_class = f" {color}" if color else ""
    return f"""
    <div class="metric-card">
        <div class="label">{label}</div>
        <div class="value{color_class}">{value}</div>
    </div>
    """


def plotly_dark_layout(fig: go.Figure, title: str = "") -> go.Figure:
    fig.update_layout(
        title=title,
        paper_bgcolor="#0f1117",
        plot_bgcolor="#141722",
        font=dict(color="#c7d0f0", size=12),
        title_font=dict(size=16, color="#e8eaf0"),
        xaxis=dict(gridcolor="#1e2130", zerolinecolor="#2e3250"),
        yaxis=dict(gridcolor="#1e2130", zerolinecolor="#2e3250"),
        legend=dict(bgcolor="#1a1d2e", bordercolor="#2e3250", borderwidth=1),
        margin=dict(t=50, b=40, l=50, r=20),
    )
    return fig


# ─────────────────────────────────────────────
# SIDEBAR NAVIGATION
# ─────────────────────────────────────────────
PAGES = {
    "💰 Compound Interest":  "compound",
    "🏠 Mortgage":           "mortgage",
    "📈 SIP Investment":     "sip",
    "💳 Loan EMI":           "emi",
    "🎯 Retirement Planner": "retirement",
    "📉 Inflation Impact":   "inflation",
    "📊 Break-even":         "breakeven",
    "⏱️ Rule of 72":         "rule72",
}

with st.sidebar:
    st.markdown("## 💰 Fin Calc Pro")
    st.markdown("---")
    page = st.radio(
        "Select Calculator",
        list(PAGES.keys()),
        label_visibility="collapsed",
    )
    st.markdown("---")
    st.markdown(
        "<div style='color:#4a4f6a;font-size:12px;'>All calculations are estimates.<br>"
        "Consult a financial advisor<br>for major decisions.</div>",
        unsafe_allow_html=True,
    )

mode = PAGES[page]


# ═══════════════════════════════════════════════════════════
# 1.  COMPOUND INTEREST
# ═══════════════════════════════════════════════════════════
if mode == "compound":
    st.markdown('<div class="section-header">Compound Interest Calculator</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">See how your money grows with the power of compounding</div>', unsafe_allow_html=True)

    col_in, col_out = st.columns([1, 1.6], gap="large")

    with col_in:
        principal = st.number_input("Principal Amount ($)", min_value=100.0, max_value=10_000_000.0,
                                    value=10_000.0, step=500.0)
        rate = st.slider("Annual Interest Rate (%)", 0.5, 30.0, 8.0, 0.1)
        years = st.slider("Time Period (years)", 1, 50, 10)
        freq_map = {"Annually": 1, "Semi-annually": 2, "Quarterly": 4, "Monthly": 12, "Daily": 365}
        freq_label = st.selectbox("Compounding Frequency", list(freq_map.keys()), index=4)
        n = freq_map[freq_label]
        monthly_contrib = st.number_input("Monthly Contribution ($)", 0.0, 100_000.0, 0.0, 50.0)

    # Compute year-by-year
    rows = []
    balance = principal
    for y in range(1, years + 1):
        # compound the principal for one year
        for period in range(n):
            balance += monthly_contrib * (12 / n)
            balance *= (1 + rate / 100 / n)
        rows.append({"Year": y, "Balance": round(balance, 2)})

    df = pd.DataFrame(rows)
    total_invested = principal + monthly_contrib * 12 * years
    final_balance  = df["Balance"].iloc[-1]
    total_interest = final_balance - total_invested

    with col_out:
        c1, c2, c3 = st.columns(3)
        c1.metric("Final Balance",   fmt(final_balance))
        c2.metric("Total Invested",  fmt(total_invested))
        c3.metric("Interest Earned", fmt(total_interest))

        # Area chart
        fig = go.Figure()
        invested_by_year = [principal + monthly_contrib * 12 * y for y in range(1, years + 1)]
        fig.add_trace(go.Scatter(x=df["Year"], y=invested_by_year,
                                  fill="tozeroy", name="Amount Invested",
                                  line=dict(color="#60a5fa", width=2),
                                  fillcolor="rgba(96,165,250,0.15)"))
        fig.add_trace(go.Scatter(x=df["Year"], y=df["Balance"],
                                  fill="tonexty", name="Balance",
                                  line=dict(color="#4ade80", width=2),
                                  fillcolor="rgba(74,222,128,0.15)"))
        plotly_dark_layout(fig, "Balance Growth Over Time")
        st.plotly_chart(fig, use_container_width=True)

    with st.expander("View Year-by-Year Breakdown"):
        display_df = df.copy()
        display_df["Amount Invested"] = [round(principal + monthly_contrib * 12 * y, 2) for y in range(1, years + 1)]
        display_df["Interest Earned"] = (display_df["Balance"] - display_df["Amount Invested"]).round(2)
        display_df["Balance"] = display_df["Balance"].apply(lambda x: f"${x:,.2f}")
        display_df["Amount Invested"] = display_df["Amount Invested"].apply(lambda x: f"${x:,.2f}")
        display_df["Interest Earned"] = display_df["Interest Earned"].apply(lambda x: f"${x:,.2f}")
        st.dataframe(display_df.set_index("Year"), use_container_width=True)


# ═══════════════════════════════════════════════════════════
# 2.  MORTGAGE CALCULATOR
# ═══════════════════════════════════════════════════════════
elif mode == "mortgage":
    st.markdown('<div class="section-header">Mortgage Calculator</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">Calculate monthly payments and full amortization schedule</div>', unsafe_allow_html=True)

    col_in, col_out = st.columns([1, 1.6], gap="large")

    with col_in:
        home_price  = st.number_input("Home Price ($)", 50_000.0, 10_000_000.0, 400_000.0, 5_000.0)
        down_pct    = st.slider("Down Payment (%)", 0, 50, 20)
        rate        = st.slider("Annual Interest Rate (%)", 0.5, 20.0, 6.5, 0.05)
        term_years  = st.selectbox("Loan Term (years)", [10, 15, 20, 25, 30], index=4)
        prop_tax    = st.number_input("Annual Property Tax ($)", 0.0, 50_000.0, 4_000.0, 100.0)
        insurance   = st.number_input("Annual Home Insurance ($)", 0.0, 20_000.0, 1_200.0, 100.0)
        pmi_rate    = st.slider("PMI Rate (% of loan, if down < 20%)", 0.0, 2.0, 0.5, 0.05)

    loan_amount  = home_price * (1 - down_pct / 100)
    down_amount  = home_price - loan_amount
    monthly_rate = rate / 100 / 12
    n_payments   = term_years * 12

    if monthly_rate == 0:
        monthly_pi = loan_amount / n_payments
    else:
        monthly_pi = loan_amount * (monthly_rate * (1 + monthly_rate) ** n_payments) / ((1 + monthly_rate) ** n_payments - 1)

    monthly_tax       = prop_tax / 12
    monthly_insurance = insurance / 12
    monthly_pmi       = (loan_amount * pmi_rate / 100 / 12) if down_pct < 20 else 0
    total_monthly     = monthly_pi + monthly_tax + monthly_insurance + monthly_pmi
    total_paid        = monthly_pi * n_payments
    total_interest    = total_paid - loan_amount

    with col_out:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Monthly P&I",     f"${monthly_pi:,.0f}")
        c2.metric("Total Monthly",   f"${total_monthly:,.0f}")
        c3.metric("Total Interest",  f"${total_interest:,.0f}")
        c4.metric("Total Cost",      f"${total_paid + down_amount:,.0f}")

        # Amortization
        balances, principals, interests = [], [], []
        bal = loan_amount
        for _ in range(n_payments):
            interest_payment  = bal * monthly_rate
            principal_payment = monthly_pi - interest_payment
            bal -= principal_payment
            balances.append(max(bal, 0))
            principals.append(principal_payment)
            interests.append(interest_payment)

        years_x = [i / 12 for i in range(1, n_payments + 1)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=years_x, y=balances,
                                  name="Remaining Balance",
                                  line=dict(color="#60a5fa", width=2),
                                  fill="tozeroy", fillcolor="rgba(96,165,250,0.1)"))
        plotly_dark_layout(fig, "Loan Balance Over Time")
        fig.update_xaxes(title="Year")
        fig.update_yaxes(title="Balance ($)")
        st.plotly_chart(fig, use_container_width=True)

        # Payment breakdown donut
        fig2 = go.Figure(go.Pie(
            labels=["Principal", "Interest", "Tax", "Insurance", "PMI"],
            values=[round(loan_amount, 0), round(total_interest, 0),
                    round(prop_tax * term_years, 0), round(insurance * term_years, 0),
                    round(monthly_pmi * n_payments, 0)],
            hole=0.55,
            marker=dict(colors=["#4ade80", "#f87171", "#fbbf24", "#60a5fa", "#a78bfa"]),
        ))
        plotly_dark_layout(fig2, "Total Cost Breakdown")
        st.plotly_chart(fig2, use_container_width=True)

    with st.expander("View Amortization Schedule (first 24 months)"):
        sched = pd.DataFrame({
            "Month": range(1, 25),
            "Principal": [f"${p:,.2f}" for p in principals[:24]],
            "Interest":  [f"${i:,.2f}" for i in interests[:24]],
            "Balance":   [f"${b:,.2f}" for b in balances[:24]],
        })
        st.dataframe(sched.set_index("Month"), use_container_width=True)


# ═══════════════════════════════════════════════════════════
# 3.  SIP INVESTMENT CALCULATOR
# ═══════════════════════════════════════════════════════════
elif mode == "sip":
    st.markdown('<div class="section-header">SIP Investment Calculator</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">Project returns on systematic monthly investments</div>', unsafe_allow_html=True)

    col_in, col_out = st.columns([1, 1.6], gap="large")

    with col_in:
        monthly_sip  = st.number_input("Monthly Investment ($)", 100.0, 100_000.0, 500.0, 50.0)
        annual_return= st.slider("Expected Annual Return (%)", 1.0, 30.0, 12.0, 0.5)
        years        = st.slider("Investment Period (years)", 1, 40, 15)
        lump_sum     = st.number_input("Initial Lump Sum ($)", 0.0, 1_000_000.0, 0.0, 500.0)
        step_up_pct  = st.slider("Annual SIP Step-Up (%)", 0, 50, 0, 1,
                                  help="Increase SIP amount each year by this %")

    monthly_rate = annual_return / 100 / 12
    rows = []
    sip = monthly_sip
    balance = lump_sum

    for y in range(1, years + 1):
        for m in range(12):
            balance = (balance + sip) * (1 + monthly_rate)
        rows.append({
            "Year": y,
            "SIP": round(sip, 2),
            "Balance": round(balance, 2),
        })
        sip *= (1 + step_up_pct / 100)

    df = pd.DataFrame(rows)
    total_invested = lump_sum + sum(
        monthly_sip * (1 + step_up_pct / 100) ** y * 12
        for y in range(years)
    )
    final_balance  = df["Balance"].iloc[-1]
    wealth_gained  = final_balance - total_invested

    with col_out:
        c1, c2, c3 = st.columns(3)
        c1.metric("Final Value",    fmt(final_balance), delta=f"+{fmt(wealth_gained)} gains")
        c2.metric("Total Invested", fmt(total_invested))
        c3.metric("Wealth Gained",  fmt(wealth_gained))

        fig = go.Figure()
        invested_cum = [lump_sum + monthly_sip * (1 + step_up_pct / 100) ** y * 12 * (y + 1)
                        for y in range(years)]
        fig.add_trace(go.Bar(x=df["Year"], y=df["Balance"] - pd.Series(invested_cum),
                              name="Wealth Gained", marker_color="#4ade80"))
        fig.add_trace(go.Bar(x=df["Year"], y=invested_cum,
                              name="Amount Invested", marker_color="#60a5fa"))
        fig.update_layout(barmode="stack")
        plotly_dark_layout(fig, "Investment Growth Year by Year")
        st.plotly_chart(fig, use_container_width=True)

    with st.expander("Detailed Table"):
        display = df.copy()
        display["Monthly SIP"] = display["SIP"].apply(lambda x: f"${x:,.2f}")
        display["Portfolio Value"] = display["Balance"].apply(lambda x: f"${x:,.2f}")
        st.dataframe(display[["Year", "Monthly SIP", "Portfolio Value"]].set_index("Year"),
                     use_container_width=True)


# ═══════════════════════════════════════════════════════════
# 4.  LOAN EMI CALCULATOR
# ═══════════════════════════════════════════════════════════
elif mode == "emi":
    st.markdown('<div class="section-header">Loan EMI Calculator</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">Calculate EMI for any loan — car, personal, education</div>', unsafe_allow_html=True)

    col_in, col_out = st.columns([1, 1.6], gap="large")

    with col_in:
        loan_type   = st.selectbox("Loan Type", ["Car Loan", "Personal Loan", "Education Loan", "Business Loan", "Custom"])
        defaults    = {"Car Loan": (25000, 7.5, 5), "Personal Loan": (10000, 14.0, 3),
                       "Education Loan": (50000, 8.5, 10), "Business Loan": (100000, 11.0, 7), "Custom": (20000, 10.0, 5)}
        d_amt, d_rate, d_yr = defaults[loan_type]

        loan_amount = st.number_input("Loan Amount ($)", 1_000.0, 10_000_000.0, float(d_amt), 500.0)
        rate        = st.slider("Annual Interest Rate (%)", 0.5, 36.0, float(d_rate), 0.1)
        years       = st.slider("Loan Tenure (years)", 1, 30, d_yr)
        processing  = st.slider("Processing Fee (%)", 0.0, 5.0, 1.0, 0.1)

    monthly_rate = rate / 100 / 12
    n            = years * 12
    if monthly_rate == 0:
        emi = loan_amount / n
    else:
        emi = loan_amount * monthly_rate * (1 + monthly_rate) ** n / ((1 + monthly_rate) ** n - 1)

    total_payment  = emi * n
    total_interest = total_payment - loan_amount
    proc_fee       = loan_amount * processing / 100
    effective_cost = total_payment + proc_fee

    with col_out:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Monthly EMI",     f"${emi:,.2f}")
        c2.metric("Total Payment",   fmt(total_payment))
        c3.metric("Total Interest",  fmt(total_interest))
        c4.metric("Processing Fee",  f"${proc_fee:,.2f}")

        # Principal vs Interest over time
        balances, cum_interest = [], []
        bal = loan_amount
        ci  = 0
        for _ in range(n):
            interest_payment  = bal * monthly_rate
            principal_payment = emi - interest_payment
            bal = max(bal - principal_payment, 0)
            ci += interest_payment
            balances.append(bal)
            cum_interest.append(ci)

        years_x = [i / 12 for i in range(1, n + 1)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=years_x, y=balances,
                                  name="Remaining Principal",
                                  line=dict(color="#f87171", width=2),
                                  fill="tozeroy", fillcolor="rgba(248,113,113,0.1)"))
        fig.add_trace(go.Scatter(x=years_x, y=cum_interest,
                                  name="Cumulative Interest Paid",
                                  line=dict(color="#fbbf24", width=2, dash="dash")))
        plotly_dark_layout(fig, "Loan Repayment Progress")
        fig.update_xaxes(title="Year")
        fig.update_yaxes(title="Amount ($)")
        st.plotly_chart(fig, use_container_width=True)

        # Donut
        fig2 = go.Figure(go.Pie(
            labels=["Principal", "Interest", "Processing Fee"],
            values=[loan_amount, total_interest, proc_fee],
            hole=0.55,
            marker=dict(colors=["#60a5fa", "#f87171", "#fbbf24"]),
        ))
        plotly_dark_layout(fig2, "Cost Breakdown")
        st.plotly_chart(fig2, use_container_width=True)


# ═══════════════════════════════════════════════════════════
# 5.  RETIREMENT PLANNER
# ═══════════════════════════════════════════════════════════
elif mode == "retirement":
    st.markdown('<div class="section-header">Retirement Planner</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">How much do you need to retire comfortably?</div>', unsafe_allow_html=True)

    col_in, col_out = st.columns([1, 1.6], gap="large")

    with col_in:
        current_age      = st.slider("Current Age", 18, 70, 30)
        retirement_age   = st.slider("Retirement Age", current_age + 1, 80, 60)
        life_expectancy  = st.slider("Life Expectancy", retirement_age + 1, 100, 85)
        monthly_expense  = st.number_input("Monthly Expenses in Retirement ($)", 500.0, 50_000.0, 3_000.0, 100.0)
        inflation        = st.slider("Inflation Rate (%)", 0.0, 15.0, 3.0, 0.1)
        pre_return       = st.slider("Pre-retirement Return (%)", 1.0, 20.0, 10.0, 0.1)
        post_return      = st.slider("Post-retirement Return (%)", 0.5, 15.0, 6.0, 0.1)
        current_savings  = st.number_input("Current Retirement Savings ($)", 0.0, 10_000_000.0, 10_000.0, 1_000.0)

    years_to_retire  = retirement_age - current_age
    years_in_retire  = life_expectancy - retirement_age

    # Inflation-adjusted monthly expense at retirement
    adj_monthly = monthly_expense * (1 + inflation / 100) ** years_to_retire
    adj_annual  = adj_monthly * 12

    # Corpus needed using present value of annuity (post-retirement)
    real_post = (1 + post_return / 100) / (1 + inflation / 100) - 1
    if real_post == 0:
        corpus_needed = adj_annual * years_in_retire
    else:
        corpus_needed = adj_annual * (1 - (1 + real_post) ** (-years_in_retire)) / real_post

    # Current savings grown to retirement
    grown_savings = current_savings * (1 + pre_return / 100) ** years_to_retire
    gap           = max(corpus_needed - grown_savings, 0)

    # Monthly SIP needed to fill gap
    monthly_rate = pre_return / 100 / 12
    months       = years_to_retire * 12
    if gap > 0 and monthly_rate > 0:
        sip_needed = gap * monthly_rate / ((1 + monthly_rate) ** months - 1)
    else:
        sip_needed = 0

    with col_out:
        c1, c2 = st.columns(2)
        c1.metric("Corpus Needed",         fmt(corpus_needed))
        c2.metric("Current Savings (grown)", fmt(grown_savings))
        c3, c4 = st.columns(2)
        c3.metric("Shortfall",             fmt(gap),         delta=f"-{fmt(gap)}" if gap > 0 else "Funded!")
        c4.metric("Monthly SIP Needed",    f"${sip_needed:,.0f}")

        # Timeline projection
        years_range = list(range(current_age, life_expectancy + 1))
        accumulation, spending = [], []
        bal = current_savings
        monthly_sip_sim = sip_needed

        for age in years_range:
            accumulation.append(bal if age <= retirement_age else None)
            if age <= retirement_age:
                bal = (bal + monthly_sip_sim * 12) * (1 + pre_return / 100)
            else:
                spending.append(bal)
                bal = bal * (1 + post_return / 100) - adj_annual
                bal = max(bal, 0)

        # Pad spending to same length
        spending = [None] * (retirement_age - current_age + 1) + spending

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=years_range, y=accumulation,
            name="Accumulation Phase",
            line=dict(color="#4ade80", width=2),
            fill="tozeroy", fillcolor="rgba(74,222,128,0.1)"))
        fig.add_trace(go.Scatter(
            x=years_range, y=spending,
            name="Withdrawal Phase",
            line=dict(color="#f87171", width=2),
            fill="tozeroy", fillcolor="rgba(248,113,113,0.1)"))
        fig.add_vline(x=retirement_age, line_dash="dash", line_color="#fbbf24",
                      annotation_text="Retire", annotation_position="top right")
        plotly_dark_layout(fig, "Retirement Wealth Timeline")
        fig.update_xaxes(title="Age")
        fig.update_yaxes(title="Portfolio Value ($)")
        st.plotly_chart(fig, use_container_width=True)

    st.info(f"💡 At retirement (age {retirement_age}), your monthly expenses will be **${adj_monthly:,.0f}** "
            f"(inflation-adjusted from today's ${monthly_expense:,.0f}).")


# ═══════════════════════════════════════════════════════════
# 6.  INFLATION IMPACT
# ═══════════════════════════════════════════════════════════
elif mode == "inflation":
    st.markdown('<div class="section-header">Inflation Impact Calculator</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">See how inflation erodes your purchasing power over time</div>', unsafe_allow_html=True)

    col_in, col_out = st.columns([1, 1.6], gap="large")

    with col_in:
        amount      = st.number_input("Current Amount ($)", 100.0, 10_000_000.0, 100_000.0, 1_000.0)
        inflation   = st.slider("Inflation Rate (%)", 0.5, 20.0, 3.0, 0.1)
        years       = st.slider("Years", 1, 50, 20)
        savings_rate= st.slider("Savings Account Rate (%)", 0.0, 15.0, 2.0, 0.1)
        invest_rate = st.slider("Investment Return (%)", 0.0, 30.0, 8.0, 0.1)

    rows = []
    for y in range(years + 1):
        purchasing_power = amount / (1 + inflation / 100) ** y
        savings_value    = amount * (1 + savings_rate / 100) ** y
        invest_value     = amount * (1 + invest_rate / 100) ** y
        rows.append({
            "Year": y,
            "Purchasing Power": round(purchasing_power, 2),
            "Savings Account":  round(savings_value, 2),
            "Investment":       round(invest_value, 2),
        })

    df = pd.DataFrame(rows)

    purchasing_power_end = df["Purchasing Power"].iloc[-1]
    savings_end          = df["Savings Account"].iloc[-1]
    invest_end           = df["Investment"].iloc[-1]

    with col_out:
        c1, c2, c3 = st.columns(3)
        c1.metric("Purchasing Power",  fmt(purchasing_power_end),
                   delta=f"-{fmt(amount - purchasing_power_end)} lost")
        c2.metric("Savings Account",   fmt(savings_end),
                   delta=f"Real: {fmt(savings_end - amount * (1+inflation/100)**years)}")
        c3.metric("Investment Value",  fmt(invest_end))

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df["Year"], y=df["Purchasing Power"],
                                  name="Purchasing Power", line=dict(color="#f87171", width=2)))
        fig.add_trace(go.Scatter(x=df["Year"], y=df["Savings Account"],
                                  name="Savings Account", line=dict(color="#fbbf24", width=2)))
        fig.add_trace(go.Scatter(x=df["Year"], y=df["Investment"],
                                  name="Investment Return", line=dict(color="#4ade80", width=2)))
        fig.add_hline(y=amount, line_dash="dot", line_color="#60a5fa",
                      annotation_text="Starting Value")
        plotly_dark_layout(fig, "Purchasing Power vs Growth")
        fig.update_xaxes(title="Year")
        fig.update_yaxes(title="Value ($)")
        st.plotly_chart(fig, use_container_width=True)

    st.warning(
        f"⚠️ At {inflation}% inflation, ${amount:,.0f} today will only buy what "
        f"${purchasing_power_end:,.0f} buys in {years} years."
    )


# ═══════════════════════════════════════════════════════════
# 7.  BREAK-EVEN ANALYSIS
# ═══════════════════════════════════════════════════════════
elif mode == "breakeven":
    st.markdown('<div class="section-header">Break-even Analysis</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">Find the sales volume needed to cover all costs</div>', unsafe_allow_html=True)

    col_in, col_out = st.columns([1, 1.6], gap="large")

    with col_in:
        fixed_costs    = st.number_input("Monthly Fixed Costs ($)", 0.0, 10_000_000.0, 5_000.0, 100.0,
                                          help="Rent, salaries, insurance…")
        variable_cost  = st.number_input("Variable Cost per Unit ($)", 0.01, 10_000.0, 20.0, 0.5,
                                          help="Materials, labor per unit")
        selling_price  = st.number_input("Selling Price per Unit ($)", 0.01, 100_000.0, 50.0, 0.5)
        target_profit  = st.number_input("Target Monthly Profit ($)", 0.0, 10_000_000.0, 0.0, 100.0)

    if selling_price <= variable_cost:
        st.error("Selling price must be greater than variable cost!")
    else:
        contribution_margin = selling_price - variable_cost
        cm_ratio            = contribution_margin / selling_price
        break_even_units    = fixed_costs / contribution_margin
        break_even_revenue  = fixed_costs / cm_ratio
        target_units        = (fixed_costs + target_profit) / contribution_margin

        with col_out:
            c1, c2, c3 = st.columns(3)
            c1.metric("Break-even Units",   f"{break_even_units:,.0f} units")
            c2.metric("Break-even Revenue", fmt(break_even_revenue))
            c3.metric("Units for Target",   f"{target_units:,.0f} units")

            c4, c5 = st.columns(2)
            c4.metric("Contribution Margin", f"${contribution_margin:.2f}/unit")
            c5.metric("CM Ratio",            f"{cm_ratio*100:.1f}%")

            # Chart
            max_units = int(break_even_units * 2.5)
            units     = list(range(0, max_units + 1, max(1, max_units // 100)))
            revenue   = [u * selling_price for u in units]
            total_cost= [fixed_costs + u * variable_cost for u in units]
            profit    = [r - c for r, c in zip(revenue, total_cost)]

            fig = go.Figure()
            fig.add_trace(go.Scatter(x=units, y=revenue,
                                      name="Revenue", line=dict(color="#4ade80", width=2)))
            fig.add_trace(go.Scatter(x=units, y=total_cost,
                                      name="Total Cost", line=dict(color="#f87171", width=2)))
            fig.add_trace(go.Scatter(x=units, y=[fixed_costs] * len(units),
                                      name="Fixed Cost", line=dict(color="#fbbf24", width=1, dash="dot")))
            fig.add_vline(x=break_even_units, line_dash="dash", line_color="#a78bfa",
                          annotation_text=f"BEP: {break_even_units:.0f} units")
            if target_profit > 0:
                fig.add_vline(x=target_units, line_dash="dash", line_color="#60a5fa",
                              annotation_text=f"Target: {target_units:.0f} units")
            plotly_dark_layout(fig, "Break-even Chart")
            fig.update_xaxes(title="Units Sold")
            fig.update_yaxes(title="Amount ($)")
            st.plotly_chart(fig, use_container_width=True)


# ═══════════════════════════════════════════════════════════
# 8.  RULE OF 72
# ═══════════════════════════════════════════════════════════
elif mode == "rule72":
    st.markdown('<div class="section-header">Rule of 72</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">Quick estimate for doubling time and required return</div>', unsafe_allow_html=True)

    tab1, tab2 = st.tabs(["📅 How long to double?", "📈 What rate to double in N years?"])

    with tab1:
        col_in, col_out = st.columns([1, 1.6], gap="large")
        with col_in:
            rate_72 = st.slider("Annual Return Rate (%)", 0.5, 36.0, 8.0, 0.1)
            amount  = st.number_input("Starting Amount ($)", 100.0, 10_000_000.0, 10_000.0, 500.0)

        years_to_double_approx = 72 / rate_72
        years_to_double_exact  = np.log(2) / np.log(1 + rate_72 / 100)

        with col_out:
            c1, c2, c3 = st.columns(3)
            c1.metric("Rule of 72 (approx)", f"{years_to_double_approx:.1f} years")
            c2.metric("Exact",               f"{years_to_double_exact:.1f} years")
            c3.metric("Doubled Amount",      fmt(amount * 2))

            # Doublings chart
            doublings_x, doublings_y = [0], [amount]
            bal = amount
            for _ in range(6):
                bal *= 2
                doublings_x.append(doublings_x[-1] + years_to_double_exact)
                doublings_y.append(bal)

            fig = go.Figure()
            fig.add_trace(go.Scatter(x=doublings_x, y=doublings_y,
                                      mode="lines+markers",
                                      name="Portfolio Value",
                                      line=dict(color="#4ade80", width=2),
                                      marker=dict(size=10, color="#4ade80")))
            for x, y in zip(doublings_x, doublings_y):
                fig.add_annotation(x=x, y=y, text=fmt(y),
                                   showarrow=False, yshift=14,
                                   font=dict(color="#c7d0f0", size=11))
            plotly_dark_layout(fig, f"Your Money Doubles Every {years_to_double_exact:.1f} Years")
            fig.update_xaxes(title="Year")
            fig.update_yaxes(title="Value ($)")
            st.plotly_chart(fig, use_container_width=True)

            # Comparison table across rates
            st.markdown("**Doubling Time at Different Rates**")
            rate_table = pd.DataFrame({
                "Rate (%)": [2, 4, 6, 8, 10, 12, 15, 20],
                "Rule of 72": [f"{72/r:.1f} yrs" for r in [2, 4, 6, 8, 10, 12, 15, 20]],
                "Exact": [f"{np.log(2)/np.log(1+r/100):.1f} yrs" for r in [2, 4, 6, 8, 10, 12, 15, 20]],
            })
            st.dataframe(rate_table.set_index("Rate (%)"), use_container_width=True)

    with tab2:
        col_in, col_out = st.columns([1, 1.6], gap="large")
        with col_in:
            target_years = st.slider("Years to Double", 1, 30, 7)
            start_amount = st.number_input("Starting Amount ($)", 100.0, 10_000_000.0, 10_000.0, 500.0)

        rate_needed_approx = 72 / target_years
        rate_needed_exact  = (2 ** (1 / target_years) - 1) * 100

        with col_out:
            c1, c2, c3 = st.columns(3)
            c1.metric("Rate Needed (approx)", f"{rate_needed_approx:.1f}%")
            c2.metric("Rate Needed (exact)",  f"{rate_needed_exact:.2f}%")
            c3.metric("Doubled Amount",       fmt(start_amount * 2))

            # Show what different rates achieve in target_years
            rates_list  = np.arange(1, 25, 0.5)
            final_vals  = [start_amount * (1 + r / 100) ** target_years for r in rates_list]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=rates_list, y=final_vals,
                                      name="Portfolio Value",
                                      line=dict(color="#60a5fa", width=2),
                                      fill="tozeroy", fillcolor="rgba(96,165,250,0.1)"))
            fig.add_hline(y=start_amount * 2, line_dash="dash", line_color="#4ade80",
                          annotation_text="Doubled")
            fig.add_vline(x=rate_needed_exact, line_dash="dash", line_color="#fbbf24",
                          annotation_text=f"{rate_needed_exact:.1f}%")
            plotly_dark_layout(fig, f"Value After {target_years} Years at Different Return Rates")
            fig.update_xaxes(title="Annual Return (%)")
            fig.update_yaxes(title="Final Value ($)")
            st.plotly_chart(fig, use_container_width=True)
