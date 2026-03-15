"""
Portfolio Tracker Pro
─────────────────────
Real-time stocks & crypto tracker with:
  • Dashboard with KPIs + performance charts
  • Holdings table with logos, P&L, live prices
  • Buy/Sell transaction management
  • Dividend tracking (income, ex-dates, history)
  • Opportunity Finder (52W low, RSI, high-yield)

Run:  streamlit run tools/stock_crypto_tracker.py
"""

import os
import sqlite3
from datetime import datetime, date, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="Portfolio Tracker Pro",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ─────────────────────────────────────────────
# CUSTOM CSS  (dark glassmorphism)
# ─────────────────────────────────────────────
st.markdown(
    """
<style>
/* ── base ── */
.stApp { background: linear-gradient(135deg,#070b14 0%,#0d1117 60%,#070b14 100%); }
[data-testid="stAppViewContainer"] { background: transparent; }
[data-testid="stHeader"] { background: transparent; }

/* ── cards ── */
.kpi-card {
    background: rgba(255,255,255,.04);
    border: 1px solid rgba(255,255,255,.09);
    border-radius: 18px;
    padding: 20px 22px;
    margin: 4px 0;
    transition: border-color .2s;
}
.kpi-card:hover { border-color: rgba(255,255,255,.18); }
.kpi-card.green { border-left: 3px solid #00d4aa; }
.kpi-card.red   { border-left: 3px solid #ff4757; }
.kpi-card.blue  { border-left: 3px solid #4361ee; }

.kpi-label  { font-size:11px; color:#6b7585; text-transform:uppercase; letter-spacing:.6px; margin-bottom:6px; }
.kpi-value  { font-size:26px; font-weight:800; color:#fff; line-height:1.1; }
.kpi-sub    { font-size:13px; margin-top:4px; }
.pos { color:#00d4aa; } .neg { color:#ff4757; } .muted { color:#6b7585; }

/* ── table header ── */
.tbl-header {
    display:grid;
    grid-template-columns: 44px 1fr 90px 100px 100px 120px 120px 90px;
    gap:0; padding:6px 14px 10px;
    color:#6b7585; font-size:11px; text-transform:uppercase; letter-spacing:.5px;
    border-bottom: 1px solid rgba(255,255,255,.07);
}
.tbl-row {
    display:grid;
    grid-template-columns: 44px 1fr 90px 100px 100px 120px 120px 90px;
    gap:0; padding:12px 14px;
    border-radius:12px; margin:2px 0;
    background:rgba(255,255,255,.02);
    border:1px solid rgba(255,255,255,.05);
    align-items:center;
    transition: background .15s;
}
.tbl-row:hover { background:rgba(255,255,255,.04); }

/* ── tabs ── */
.stTabs [data-baseweb="tab-list"] { gap:6px; background:transparent; border-bottom: 1px solid rgba(255,255,255,.07); }
.stTabs [data-baseweb="tab"] {
    border-radius:10px 10px 0 0; padding:8px 20px;
    background:rgba(255,255,255,.03); color:#6b7585; font-size:14px;
}
.stTabs [aria-selected="true"] {
    background:rgba(0,212,170,.12) !important; color:#00d4aa !important;
    border-bottom:2px solid #00d4aa;
}

/* ── buttons ── */
.stButton>button {
    border-radius:10px; border:1px solid rgba(0,212,170,.3);
    background:rgba(0,212,170,.08); color:#00d4aa;
    transition:all .2s;
}
.stButton>button:hover { background:rgba(0,212,170,.18); border-color:#00d4aa; }

/* ── forms ── */
[data-testid="stForm"] {
    background:rgba(255,255,255,.03); border:1px solid rgba(255,255,255,.08);
    border-radius:16px; padding:16px;
}

/* ── misc ── */
#MainMenu, footer, .stDeployButton { visibility:hidden; display:none; }
.block-container { padding-top:1.5rem; }
hr { border:none; border-top:1px solid rgba(255,255,255,.07); margin:18px 0; }

/* ── section title ── */
.section-title {
    font-size:20px; font-weight:800; color:#fff;
    margin:4px 0 16px; display:flex; align-items:center; gap:8px;
}
</style>
""",
    unsafe_allow_html=True,
)

# ─────────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────────
DB_PATH = ".tmp/portfolio.db"


def init_db():
    os.makedirs(".tmp", exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker           TEXT NOT NULL,
            name             TEXT,
            asset_type       TEXT NOT NULL,      -- stock | etf | crypto
            transaction_type TEXT NOT NULL,      -- buy | sell
            shares           REAL NOT NULL,
            price            REAL NOT NULL,
            date             TEXT NOT NULL,
            notes            TEXT,
            created_at       TEXT DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS watchlist (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker     TEXT NOT NULL UNIQUE,
            asset_type TEXT NOT NULL,
            added_date TEXT DEFAULT CURRENT_DATE
        )"""
    )
    con.commit()
    con.close()


def _db():
    return sqlite3.connect(DB_PATH)


def add_transaction(ticker, name, asset_type, txn_type, shares, price, txn_date, notes=""):
    con = _db()
    con.execute(
        "INSERT INTO transactions(ticker,name,asset_type,transaction_type,shares,price,date,notes)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (ticker.upper(), name, asset_type, txn_type, float(shares), float(price), str(txn_date), notes),
    )
    con.commit()
    con.close()


def delete_transaction(tid):
    con = _db()
    con.execute("DELETE FROM transactions WHERE id=?", (tid,))
    con.commit()
    con.close()


def get_transactions() -> pd.DataFrame:
    con = _db()
    df = pd.read_sql("SELECT * FROM transactions ORDER BY date DESC, id DESC", con)
    con.close()
    return df


def get_holdings() -> pd.DataFrame:
    """Derive current holdings from all transactions (average cost basis)."""
    con = _db()
    df = pd.read_sql("SELECT * FROM transactions ORDER BY date ASC, id ASC", con)
    con.close()
    if df.empty:
        return pd.DataFrame()

    pool: dict[str, dict] = {}
    for _, r in df.iterrows():
        t = r["ticker"]
        if t not in pool:
            pool[t] = {
                "ticker": t,
                "name": r["name"],
                "asset_type": r["asset_type"],
                "shares": 0.0,
                "avg_cost": 0.0,
                "total_cost": 0.0,
            }
        h = pool[t]
        if r["transaction_type"] == "buy":
            new_shares = h["shares"] + r["shares"]
            new_cost = h["total_cost"] + r["shares"] * r["price"]
            h["avg_cost"] = new_cost / new_shares
            h["total_cost"] = new_cost
            h["shares"] = new_shares
        else:
            sold = min(r["shares"], h["shares"])
            h["total_cost"] -= sold * h["avg_cost"]
            h["shares"] -= sold
            if h["shares"] < 1e-6:
                h["shares"] = 0.0
                h["total_cost"] = 0.0

    rows = [v for v in pool.values() if v["shares"] > 1e-6]
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def add_watchlist(ticker, asset_type):
    con = _db()
    con.execute(
        "INSERT OR IGNORE INTO watchlist(ticker,asset_type) VALUES(?,?)",
        (ticker.upper(), asset_type),
    )
    con.commit()
    con.close()


def remove_watchlist(ticker):
    con = _db()
    con.execute("DELETE FROM watchlist WHERE ticker=?", (ticker.upper(),))
    con.commit()
    con.close()


def get_watchlist() -> pd.DataFrame:
    con = _db()
    df = pd.read_sql("SELECT * FROM watchlist ORDER BY added_date DESC", con)
    con.close()
    return df


# ─────────────────────────────────────────────
# MARKET DATA  (yfinance + CoinGecko)
# ─────────────────────────────────────────────

# Mapping of common crypto tickers → CoinGecko IDs
_CG_IDS = {
    "BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "BNB": "binancecoin",
    "XRP": "ripple", "ADA": "cardano", "DOGE": "dogecoin", "AVAX": "avalanche-2",
    "DOT": "polkadot", "MATIC": "matic-network", "LINK": "chainlink",
    "UNI": "uniswap", "LTC": "litecoin", "BCH": "bitcoin-cash",
    "ATOM": "cosmos", "NEAR": "near", "ALGO": "algorand", "VET": "vechain",
    "SHIB": "shiba-inu", "USDT": "tether", "USDC": "usd-coin", "XLM": "stellar",
    "TRX": "tron", "ETC": "ethereum-classic", "ICP": "internet-computer",
    "OP": "optimism", "ARB": "arbitrum", "SUI": "sui", "INJ": "injective-protocol",
    "TIA": "celestia", "FTM": "fantom", "SAND": "the-sandbox",
    "MANA": "decentraland", "AXS": "axie-infinity",
}


@st.cache_data(ttl=300)
def fetch_stock(ticker: str) -> dict:
    try:
        t = yf.Ticker(ticker)
        info = t.info
        price = (
            info.get("regularMarketPrice")
            or info.get("currentPrice")
            or info.get("ask")
            or info.get("bid")
            or 0
        )
        return {
            "ticker": ticker,
            "name": info.get("longName") or info.get("shortName") or ticker,
            "price": float(price or 0),
            "change": float(info.get("regularMarketChangePercent") or 0),
            "change_abs": float(info.get("regularMarketChange") or 0),
            "market_cap": info.get("marketCap", 0),
            "pe_ratio": info.get("trailingPE"),
            "forward_pe": info.get("forwardPE"),
            "dividend_yield": float(info.get("dividendYield") or 0),
            "dividend_rate": float(info.get("dividendRate") or 0),
            "ex_dividend_date": info.get("exDividendDate"),
            "payout_ratio": float(info.get("payoutRatio") or 0),
            "52w_high": float(info.get("fiftyTwoWeekHigh") or 0),
            "52w_low": float(info.get("fiftyTwoWeekLow") or 0),
            "volume": info.get("regularMarketVolume", 0),
            "sector": info.get("sector", ""),
            "logo_url": info.get("logo_url", ""),
        }
    except Exception as e:
        return {"ticker": ticker, "price": 0, "change": 0, "name": ticker, "error": str(e)}


@st.cache_data(ttl=300)
def fetch_crypto(ticker: str) -> dict:
    cg_id = _CG_IDS.get(ticker.upper(), ticker.lower())
    try:
        r = requests.get(
            f"https://api.coingecko.com/api/v3/coins/{cg_id}",
            params={"localization": "false", "tickers": "false",
                    "community_data": "false", "developer_data": "false"},
            timeout=10,
        )
        if r.status_code == 200:
            d = r.json()
            md = d.get("market_data", {})
            return {
                "ticker": ticker.upper(),
                "name": d.get("name", ticker),
                "price": float(md.get("current_price", {}).get("usd") or 0),
                "change": float(md.get("price_change_percentage_24h") or 0),
                "change_abs": float(md.get("price_change_24h") or 0),
                "market_cap": md.get("market_cap", {}).get("usd", 0),
                "52w_high": float(md.get("high_24h", {}).get("usd") or 0),
                "52w_low": float(md.get("low_24h", {}).get("usd") or 0),
                "volume": md.get("total_volume", {}).get("usd", 0),
                "logo_url": d.get("image", {}).get("large", ""),
                "dividend_yield": 0, "dividend_rate": 0,
                "pe_ratio": None, "payout_ratio": 0,
                "ex_dividend_date": None, "sector": "Crypto",
            }
    except Exception:
        pass
    # fallback: yfinance crypto
    return fetch_stock(ticker + "-USD")


def fetch_market(ticker: str, asset_type: str) -> dict:
    if asset_type == "crypto":
        return fetch_crypto(ticker)
    return fetch_stock(ticker)


@st.cache_data(ttl=600)
def price_history(ticker: str, asset_type: str, period: str = "6mo") -> pd.DataFrame:
    sym = (ticker + "-USD") if asset_type == "crypto" else ticker
    try:
        return yf.Ticker(sym).history(period=period)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=3600)
def dividend_history(ticker: str) -> pd.Series:
    try:
        return yf.Ticker(ticker).dividends
    except Exception:
        return pd.Series(dtype=float)


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def fmt_usd(v: float, decimals: int = 2) -> str:
    av = abs(v)
    if av >= 1e9:
        return f"${v/1e9:.2f}B"
    if av >= 1e6:
        return f"${v/1e6:.2f}M"
    return f"${v:,.{decimals}f}"


def fmt_pct(v: float) -> str:
    arrow = "▲" if v >= 0 else "▼"
    return f"{arrow} {abs(v):.2f}%"


def pct_color(v: float) -> str:
    return "#00d4aa" if v >= 0 else "#ff4757"


def logo_html(logo_url: str, ticker: str, size: int = 36) -> str:
    if logo_url:
        return (
            f'<img src="{logo_url}" width="{size}" height="{size}" '
            f'style="border-radius:50%;object-fit:contain;background:#fff;padding:2px;" '
            f'onerror="this.style.display=\'none\'">'
        )
    grad = "linear-gradient(135deg,#4361ee,#00d4aa)"
    return (
        f'<div style="width:{size}px;height:{size}px;border-radius:50%;background:{grad};'
        f'display:flex;align-items:center;justify-content:center;'
        f'font-weight:800;color:#fff;font-size:{size//3}px;">{ticker[0]}</div>'
    )


def fmp_logo(ticker: str) -> str:
    """Financial Modeling Prep has free stock logos."""
    return f"https://financialmodelingprep.com/image-stock/{ticker}.png"


# ─────────────────────────────────────────────
# PLOTLY THEME
# ─────────────────────────────────────────────
DARK_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font_color="#8b95a5",
    title_font_color="#ffffff",
    xaxis=dict(gridcolor="rgba(255,255,255,.05)", showgrid=True),
    yaxis=dict(gridcolor="rgba(255,255,255,.05)", showgrid=True),
    legend=dict(font=dict(color="#8b95a5"), bgcolor="rgba(0,0,0,0)"),
    margin=dict(t=44, b=10, l=10, r=10),
    hovermode="x unified",
)

PALETTE = ["#00d4aa", "#4361ee", "#f72585", "#ffa500", "#4cc9f0", "#7209b7", "#3a0ca3"]


# ─────────────────────────────────────────────
# ── PAGE: DASHBOARD ──────────────────────────
# ─────────────────────────────────────────────

def page_dashboard(holdings: pd.DataFrame, mkt: dict):
    st.markdown('<div class="section-title">📊 Dashboard</div>', unsafe_allow_html=True)

    if holdings.empty:
        st.info("No holdings yet — add your first transaction in the **Transactions** tab.")
        return

    # enrich
    rows = []
    for _, h in holdings.iterrows():
        d = mkt.get(h["ticker"], {})
        price = d.get("price", 0)
        val = h["shares"] * price
        pnl = val - h["total_cost"]
        pnl_pct = pnl / h["total_cost"] * 100 if h["total_cost"] else 0
        day_chg = val * d.get("change", 0) / 100
        rows.append({
            **h.to_dict(),
            "price": price,
            "value": val,
            "pnl": pnl,
            "pnl_pct": pnl_pct,
            "day_chg": day_chg,
            "day_chg_pct": d.get("change", 0),
            "logo_url": d.get("logo_url") or fmp_logo(h["ticker"]),
            "name": d.get("name", h.get("name", h["ticker"])),
        })

    df = pd.DataFrame(rows)
    total_val  = df["value"].sum()
    total_cost = df["total_cost"].sum()
    total_pnl  = df["pnl"].sum()
    total_pnl_pct = total_pnl / total_cost * 100 if total_cost else 0
    day_total  = df["day_chg"].sum()
    day_pct    = day_total / (total_val - day_total) * 100 if (total_val - day_total) else 0

    # ── KPI row ──
    c1, c2, c3, c4 = st.columns(4)
    def kpi(col, label, value, sub, cls=""):
        col.markdown(
            f'<div class="kpi-card {cls}">'
            f'<div class="kpi-label">{label}</div>'
            f'<div class="kpi-value">{value}</div>'
            f'<div class="kpi-sub">{sub}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    kpi(c1, "Portfolio Value",  fmt_usd(total_val),
        f'<span class="{("pos" if total_pnl>=0 else "neg")}">{fmt_pct(total_pnl_pct)} all-time</span>',
        "green" if total_pnl >= 0 else "red")
    kpi(c2, "Total P&L",
        f'<span style="color:{pct_color(total_pnl)}">{("+" if total_pnl>=0 else "")}{fmt_usd(total_pnl)}</span>',
        f'<span class="muted">Cost basis {fmt_usd(total_cost)}</span>',
        "green" if total_pnl >= 0 else "red")
    kpi(c3, "Today's Change",
        f'<span style="color:{pct_color(day_total)}">{("+" if day_total>=0 else "")}{fmt_usd(day_total)}</span>',
        f'<span class="{("pos" if day_pct>=0 else "neg")}">{fmt_pct(day_pct)}</span>',
        "green" if day_total >= 0 else "red")
    n_stocks = len(df[df["asset_type"].isin(["stock","etf"])])
    n_crypto = len(df[df["asset_type"] == "crypto"])
    kpi(c4, "Holdings", str(len(df)),
        f'<span class="muted">{n_stocks} stocks/ETF · {n_crypto} crypto</span>', "blue")

    st.markdown("<hr>", unsafe_allow_html=True)

    # ── Charts ──
    col_pie, col_perf = st.columns([1, 2])

    with col_pie:
        fig = px.pie(
            df, values="value", names="ticker",
            title="Allocation", hole=0.55,
            color_discrete_sequence=PALETTE,
        )
        fig.update_traces(textposition="inside", textinfo="percent+label",
                          hovertemplate="<b>%{label}</b><br>$%{value:,.2f}<extra></extra>")
        fig.update_layout(**DARK_LAYOUT, title_font_size=15,
                          annotations=[dict(text="<b>Portfolio</b>", x=0.5, y=0.5,
                                            font_size=13, font_color="#fff", showarrow=False)])
        st.plotly_chart(fig, use_container_width=True)

    with col_perf:
        fig2 = go.Figure()
        for i, (_, row) in enumerate(df.head(6).iterrows()):
            hist = price_history(row["ticker"], row["asset_type"], "3mo")
            if hist.empty or len(hist) < 2:
                continue
            norm = (hist["Close"] / hist["Close"].iloc[0] - 1) * 100
            fig2.add_trace(go.Scatter(
                x=hist.index, y=norm,
                name=row["ticker"],
                line=dict(color=PALETTE[i % len(PALETTE)], width=2),
                hovertemplate=f"<b>{row['ticker']}</b> %{{y:.2f}}%<extra></extra>",
            ))
        fig2.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,.2)")
        fig2.update_layout(
            **DARK_LAYOUT, title="Holdings Performance (3 months, normalised)",
            yaxis_ticksuffix="%", title_font_size=15,
        )
        st.plotly_chart(fig2, use_container_width=True)

    # ── Top Movers ──
    st.markdown("### Top Movers Today")
    sorted_df = df.sort_values("day_chg_pct", ascending=False)
    cols = st.columns(min(len(df), 5))
    for i, (_, row) in enumerate(sorted_df.head(5).iterrows()):
        chg = row["day_chg_pct"]
        c = pct_color(chg)
        with cols[i]:
            st.markdown(
                f'<div class="kpi-card">'
                f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">'
                f'{logo_html(row["logo_url"], row["ticker"], 28)}'
                f'<span style="font-weight:800;color:#fff;">{row["ticker"]}</span></div>'
                f'<div class="kpi-value">{fmt_usd(row["price"])}</div>'
                f'<div class="kpi-sub" style="color:{c};">{fmt_pct(chg)}</div>'
                f'<div class="kpi-sub muted" style="font-size:11px;">'
                f'P&L {("+" if row["pnl"]>=0 else "")}{fmt_usd(row["pnl"])}'
                f' ({("+" if row["pnl_pct"]>=0 else "")}{row["pnl_pct"]:.2f}%)</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    # ── Sector allocation (stocks only) ──
    stock_df = df[df["asset_type"].isin(["stock", "etf"])].copy()
    sectors = []
    for _, row in stock_df.iterrows():
        s = mkt.get(row["ticker"], {}).get("sector", "")
        sectors.append(s or "Other")
    if sectors:
        stock_df["sector"] = sectors
        sec_grp = stock_df.groupby("sector")["value"].sum().reset_index()
        if len(sec_grp) > 1:
            st.markdown("### Sector Allocation")
            fig3 = px.bar(
                sec_grp.sort_values("value", ascending=True),
                x="value", y="sector", orientation="h",
                color="sector", color_discrete_sequence=PALETTE,
                labels={"value": "Value ($)", "sector": ""},
            )
            fig3.update_layout(**DARK_LAYOUT, showlegend=False, height=max(200, len(sec_grp)*40),
                               xaxis_tickprefix="$")
            st.plotly_chart(fig3, use_container_width=True)


# ─────────────────────────────────────────────
# ── PAGE: HOLDINGS ───────────────────────────
# ─────────────────────────────────────────────

def page_holdings(holdings: pd.DataFrame, mkt: dict):
    st.markdown('<div class="section-title">💼 Holdings</div>', unsafe_allow_html=True)

    if holdings.empty:
        st.info("No holdings yet.")
        return

    rows = []
    for _, h in holdings.iterrows():
        d = mkt.get(h["ticker"], {})
        price = d.get("price", 0)
        val = h["shares"] * price
        pnl = val - h["total_cost"]
        pnl_pct = pnl / h["total_cost"] * 100 if h["total_cost"] else 0
        rows.append({
            "ticker": h["ticker"],
            "name": (d.get("name") or h.get("name") or h["ticker"])[:26],
            "type": h["asset_type"].upper(),
            "shares": h["shares"],
            "avg_cost": h["avg_cost"],
            "price": price,
            "value": val,
            "pnl": pnl,
            "pnl_pct": pnl_pct,
            "chg_today": d.get("change", 0),
            "logo_url": d.get("logo_url") or fmp_logo(h["ticker"]),
            "asset_type": h["asset_type"],
        })

    df = pd.DataFrame(rows).sort_values("value", ascending=False)

    # header
    st.markdown(
        '<div class="tbl-header">'
        '<div></div><div>Asset</div><div>Shares</div>'
        '<div>Avg Cost</div><div>Price</div><div>Value</div>'
        '<div>P&L</div><div>Today</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    for _, row in df.iterrows():
        pc  = pct_color(row["pnl"])
        tc  = pct_color(row["chg_today"])
        shr = f"{row['shares']:.4f}" if row["shares"] < 1 else f"{row['shares']:.4f}"
        ps  = "+" if row["pnl"] >= 0 else ""
        ts  = "+" if row["chg_today"] >= 0 else ""
        st.markdown(
            f'<div class="tbl-row">'
            f'<div>{logo_html(row["logo_url"], row["ticker"])}</div>'
            f'<div>'
            f'  <div style="font-weight:800;color:#fff;font-size:15px;">{row["ticker"]}</div>'
            f'  <div style="color:#6b7585;font-size:12px;">{row["name"]}</div>'
            f'  <div style="color:#444;font-size:10px;">{row["type"]}</div>'
            f'</div>'
            f'<div style="color:#ccc;">{shr}</div>'
            f'<div style="color:#8b95a5;">${row["avg_cost"]:.2f}</div>'
            f'<div style="color:#fff;font-weight:700;">${row["price"]:.2f}</div>'
            f'<div style="color:#fff;font-weight:700;">{fmt_usd(row["value"])}</div>'
            f'<div>'
            f'  <div style="color:{pc};font-weight:700;">{ps}{fmt_usd(row["pnl"])}</div>'
            f'  <div style="color:{pc};font-size:12px;">{ps}{row["pnl_pct"]:.2f}%</div>'
            f'</div>'
            f'<div style="color:{tc};">{ts}{row["chg_today"]:.2f}%</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    total_val = df["value"].sum()
    total_pnl = df["pnl"].sum()
    total_cost_sum = holdings["total_cost"].sum()
    tp_pct = total_pnl / total_cost_sum * 100 if total_cost_sum else 0
    pc = pct_color(total_pnl)

    st.markdown(
        f'<div style="margin-top:14px;padding:16px 20px;border-radius:12px;'
        f'background:rgba(0,212,170,.04);border:1px solid rgba(0,212,170,.2);'
        f'display:flex;justify-content:space-between;align-items:center;">'
        f'<span style="color:#8b95a5;">Total Portfolio</span>'
        f'<div>'
        f'  <span style="color:#fff;font-weight:800;font-size:20px;">{fmt_usd(total_val)}</span>'
        f'  <span style="color:{pc};margin-left:14px;">'
        f'{("+" if total_pnl>=0 else "")}{fmt_usd(total_pnl)} '
        f'({("+" if tp_pct>=0 else "")}{tp_pct:.2f}%)</span>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── mini price charts ──
    st.markdown("### Price Charts (3 months)")
    chart_rows = [df.iloc[i:i+3] for i in range(0, min(len(df), 9), 3)]
    for chunk in chart_rows:
        cols = st.columns(len(chunk))
        for col, (_, row) in zip(cols, chunk.iterrows()):
            h = price_history(row["ticker"], row["asset_type"], "3mo")
            if h.empty:
                continue
            pct = (h["Close"].iloc[-1] / h["Close"].iloc[0] - 1) * 100
            lc = "#00d4aa" if pct >= 0 else "#ff4757"
            rc = "0,212,170" if pct >= 0 else "255,71,87"
            fig = go.Figure(go.Scatter(
                x=h.index, y=h["Close"],
                line=dict(color=lc, width=2),
                fill="tozeroy", fillcolor=f"rgba({rc},.07)",
                hovertemplate="$%{y:.2f}<extra></extra>",
            ))
            fig.update_layout(
                **DARK_LAYOUT,
                title=f"{row['ticker']}  {('+' if pct>=0 else '')}{pct:.1f}%",
                title_font_size=13, height=170,
                xaxis_showticklabels=False, xaxis_showgrid=False,
                yaxis_showgrid=True,
            )
            with col:
                st.plotly_chart(fig, use_container_width=True)


# ─────────────────────────────────────────────
# ── PAGE: TRANSACTIONS ───────────────────────
# ─────────────────────────────────────────────

def page_transactions():
    st.markdown('<div class="section-title">📝 Transactions</div>', unsafe_allow_html=True)

    col_form, col_hist = st.columns([1, 2])

    with col_form:
        st.markdown("#### Add Transaction")
        with st.form("txn_form", clear_on_submit=True):
            asset_type = st.selectbox("Asset Type", ["Stock", "ETF", "Crypto"])
            txn_type   = st.radio("Type", ["Buy", "Sell"], horizontal=True)
            ticker     = st.text_input("Ticker", placeholder="AAPL / ETH / BTC…").upper().strip()
            shares     = st.number_input("Shares / Qty", min_value=0.000001, step=0.01, format="%.6f")
            price      = st.number_input("Price per Share ($)", min_value=0.0, step=0.01, format="%.4f")
            txn_date   = st.date_input("Date", value=date.today())
            notes      = st.text_input("Notes (optional)")

            if st.form_submit_button("➕  Add Transaction", use_container_width=True):
                if ticker and shares > 0 and price > 0:
                    # Try to resolve name
                    name = ticker
                    try:
                        d = fetch_crypto(ticker) if asset_type == "Crypto" else fetch_stock(ticker)
                        name = d.get("name", ticker)
                    except Exception:
                        pass
                    add_transaction(ticker, name, asset_type.lower(), txn_type.lower(),
                                    shares, price, txn_date, notes)
                    st.success(f"✓ {txn_type} {shares:.4f} {ticker} @ ${price:.4f}")
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.error("Fill in ticker, shares, and price.")

    with col_hist:
        st.markdown("#### Transaction History")
        df = get_transactions()
        if df.empty:
            st.info("No transactions yet.")
        else:
            for _, r in df.iterrows():
                is_buy = r["transaction_type"] == "buy"
                badge_color = "#00d4aa" if is_buy else "#ff4757"
                badge_text  = "BUY" if is_buy else "SELL"
                total = r["shares"] * r["price"]

                col_info, col_del = st.columns([12, 1])
                with col_info:
                    st.markdown(
                        f'<div style="padding:12px 16px;border-radius:10px;margin:3px 0;'
                        f'background:rgba(255,255,255,.02);border:1px solid rgba(255,255,255,.05);">'
                        f'<div style="display:flex;justify-content:space-between;">'
                        f'  <div>'
                        f'    <span style="background:{badge_color};color:#000;font-weight:800;'
                        f'          padding:2px 8px;border-radius:4px;font-size:10px;">{badge_text}</span>'
                        f'    <span style="color:#fff;font-weight:800;margin-left:10px;font-size:15px;">{r["ticker"]}</span>'
                        f'    <span style="color:#555;font-size:11px;margin-left:6px;">{r["asset_type"].upper()}</span>'
                        f'  </div>'
                        f'  <span style="color:#6b7585;font-size:12px;">{r["date"]}</span>'
                        f'</div>'
                        f'<div style="margin-top:5px;color:#8b95a5;font-size:13px;">'
                        f'{r["shares"]:.4f} @ ${r["price"]:.4f} = '
                        f'<span style="color:#fff;">${total:,.2f}</span>'
                        f'{(" · " + str(r["notes"])) if r.get("notes") else ""}'
                        f'</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with col_del:
                    if st.button("🗑", key=f"del_{r['id']}", help="Delete"):
                        delete_transaction(r["id"])
                        st.cache_data.clear()
                        st.rerun()


# ─────────────────────────────────────────────
# ── PAGE: DIVIDENDS ──────────────────────────
# ─────────────────────────────────────────────

def page_dividends(holdings: pd.DataFrame, mkt: dict):
    st.markdown('<div class="section-title">💰 Dividends</div>', unsafe_allow_html=True)

    stocks = holdings[holdings["asset_type"].isin(["stock", "etf"])]
    if stocks.empty:
        st.info("No stock/ETF holdings — dividends don't apply to crypto.")
        return

    rows = []
    for _, h in stocks.iterrows():
        d = mkt.get(h["ticker"], {})
        rate  = float(d.get("dividend_rate") or 0)
        yld   = float(d.get("dividend_yield") or 0) * 100
        ex_ts = d.get("ex_dividend_date")
        ann_income = h["shares"] * rate
        rows.append({
            "ticker": h["ticker"],
            "name": (d.get("name") or h.get("name") or h["ticker"])[:30],
            "shares": h["shares"],
            "yield": yld,
            "rate": rate,
            "annual_income": ann_income,
            "monthly_income": ann_income / 12,
            "payout_ratio": float(d.get("payout_ratio") or 0) * 100,
            "ex_dividend_date": ex_ts,
        })

    div_rows = [r for r in rows if r["rate"] > 0]
    non_div  = [r for r in rows if r["rate"] == 0]

    if not div_rows:
        st.info("None of your current stock holdings pay dividends.")
    else:
        div_df = pd.DataFrame(div_rows).sort_values("annual_income", ascending=False)
        tot_ann = div_df["annual_income"].sum()
        tot_mo  = div_df["monthly_income"].sum()
        avg_yld = div_df["yield"].mean()

        c1, c2, c3 = st.columns(3)
        c1.markdown(
            f'<div class="kpi-card green"><div class="kpi-label">Annual Dividend Income</div>'
            f'<div class="kpi-value">{fmt_usd(tot_ann)}</div></div>', unsafe_allow_html=True)
        c2.markdown(
            f'<div class="kpi-card green"><div class="kpi-label">Monthly Dividend Income</div>'
            f'<div class="kpi-value">{fmt_usd(tot_mo)}</div></div>', unsafe_allow_html=True)
        c3.markdown(
            f'<div class="kpi-card"><div class="kpi-label">Avg Dividend Yield</div>'
            f'<div class="kpi-value">{avg_yld:.2f}%</div></div>', unsafe_allow_html=True)

        st.markdown("<hr>", unsafe_allow_html=True)
        st.markdown("### Dividend Holdings")

        for _, r in div_df.iterrows():
            ex_str = "—"
            upcoming = ""
            if r["ex_dividend_date"] and r["ex_dividend_date"] > 0:
                try:
                    ex_dt = datetime.fromtimestamp(r["ex_dividend_date"])
                    ex_str = ex_dt.strftime("%b %d, %Y")
                    days = (ex_dt - datetime.now()).days
                    if 0 <= days <= 30:
                        upcoming = (
                            f'<span style="background:#f72585;color:#fff;padding:2px 8px;'
                            f'border-radius:4px;font-size:10px;margin-left:8px;">'
                            f'EX-DIV IN {days}d 🔔</span>'
                        )
                    elif days < 0:
                        upcoming = (
                            '<span style="background:#333;color:#fff;padding:2px 8px;'
                            'border-radius:4px;font-size:10px;margin-left:8px;">PASSED</span>'
                        )
                except Exception:
                    pass

            sustain = (
                "✅ Sustainable" if r["payout_ratio"] < 60
                else ("⚠️ Watch" if r["payout_ratio"] < 80 else "🔴 High risk")
            )

            st.markdown(
                f'<div style="padding:16px;border-radius:12px;margin:6px 0;'
                f'background:rgba(0,212,170,.03);border:1px solid rgba(0,212,170,.14);">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                f'  <div>'
                f'    <span style="color:#fff;font-weight:800;font-size:16px;">{r["ticker"]}</span>'
                f'    {upcoming}'
                f'    <div style="color:#6b7585;font-size:12px;margin-top:2px;">{r["name"]}</div>'
                f'  </div>'
                f'  <div style="text-align:right;">'
                f'    <div style="color:#00d4aa;font-weight:800;font-size:18px;">{fmt_usd(r["annual_income"])}/yr</div>'
                f'    <div style="color:#8b95a5;font-size:12px;">{fmt_usd(r["monthly_income"])}/mo</div>'
                f'  </div>'
                f'</div>'
                f'<div style="display:flex;gap:20px;margin-top:10px;font-size:13px;flex-wrap:wrap;">'
                f'  <span class="muted">Yield <span style="color:#fff;">{r["yield"]:.2f}%</span></span>'
                f'  <span class="muted">Rate <span style="color:#fff;">${r["rate"]:.2f}/share</span></span>'
                f'  <span class="muted">Shares <span style="color:#fff;">{r["shares"]:.2f}</span></span>'
                f'  <span class="muted">Ex-Date <span style="color:#fff;">{ex_str}</span></span>'
                f'  <span class="muted">Payout <span style="color:#fff;">{r["payout_ratio"]:.0f}% {sustain}</span></span>'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # ── Dividend history chart ──
        if not div_df.empty:
            top = div_df.iloc[0]["ticker"]
            st.markdown(f"### Dividend History: {top}")
            hist_d = dividend_history(top)
            if not hist_d.empty:
                hdf = pd.DataFrame({"date": hist_d.index, "dividend": hist_d.values}).tail(24)
                fig = px.bar(hdf, x="date", y="dividend",
                             color_discrete_sequence=["#00d4aa"],
                             labels={"dividend": "$ per share", "date": ""})
                fig.update_layout(**DARK_LAYOUT, yaxis_tickprefix="$", height=280)
                st.plotly_chart(fig, use_container_width=True)

    if non_div:
        with st.expander(f"Non-dividend holdings ({len(non_div)})"):
            st.caption(", ".join(r["ticker"] for r in non_div))


# ─────────────────────────────────────────────
# ── PAGE: OPPORTUNITIES ──────────────────────
# ─────────────────────────────────────────────

def page_opportunities(holdings: pd.DataFrame, mkt: dict):
    st.markdown('<div class="section-title">🔍 Opportunity Finder</div>', unsafe_allow_html=True)

    t1, t2, t3, t4 = st.tabs(
        ["📉 Near 52W Low", "💎 High Dividend", "📊 Technical Signals", "👁 Watchlist"]
    )

    # ── TAB 1: 52W Low ──
    with t1:
        st.caption("Holdings within 30% of their 52-week low — potential accumulation zones.")
        opps = []
        for _, h in holdings.iterrows():
            d = mkt.get(h["ticker"], {})
            price = d.get("price", 0)
            lo    = d.get("52w_low", 0)
            hi    = d.get("52w_high", 0)
            if price and lo and hi and hi > lo:
                pfl = (price - lo) / lo * 100
                pfh = (hi - price) / hi * 100
                pos = (price - lo) / (hi - lo) * 100
                opps.append({
                    "ticker": h["ticker"],
                    "name": (d.get("name") or h["ticker"])[:28],
                    "price": price, "52w_low": lo, "52w_high": hi,
                    "pct_from_low": pfl, "pct_from_high": pfh,
                    "position_pct": pos,
                })

        if not opps:
            st.info("No 52-week data available for your holdings yet.")
        else:
            for r in sorted(opps, key=lambda x: x["pct_from_low"]):
                pos = r["position_pct"]
                badge = ""
                if r["pct_from_low"] <= 10:
                    badge = '<span style="background:#f72585;color:#fff;padding:2px 8px;border-radius:4px;font-size:10px;">🔥 NEAR LOW</span>'
                elif r["pct_from_low"] <= 20:
                    badge = '<span style="background:#ffa500;color:#000;padding:2px 8px;border-radius:4px;font-size:10px;">WATCH</span>'

                st.markdown(
                    f'<div style="padding:16px;border-radius:12px;margin:6px 0;'
                    f'background:rgba(255,255,255,.02);border:1px solid rgba(255,255,255,.06);">'
                    f'<div style="display:flex;justify-content:space-between;margin-bottom:10px;">'
                    f'  <div>'
                    f'    <span style="color:#fff;font-weight:800;font-size:16px;">{r["ticker"]}</span>'
                    f'    <span style="margin-left:8px;">{badge}</span>'
                    f'    <div style="color:#6b7585;font-size:12px;margin-top:2px;">{r["name"]}</div>'
                    f'  </div>'
                    f'  <div style="text-align:right;">'
                    f'    <div style="color:#fff;font-weight:700;">${r["price"]:.2f}</div>'
                    f'    <div style="color:#8b95a5;font-size:12px;">+{r["pct_from_low"]:.1f}% from low</div>'
                    f'  </div>'
                    f'</div>'
                    f'<div style="display:flex;align-items:center;gap:8px;font-size:11px;color:#6b7585;">'
                    f'  <span>${r["52w_low"]:.2f}</span>'
                    f'  <div style="flex:1;height:6px;background:rgba(255,255,255,.1);border-radius:3px;position:relative;">'
                    f'    <div style="position:absolute;left:0;top:0;height:100%;width:{pos:.0f}%;'
                    f'              background:linear-gradient(90deg,#ff4757,#ffa500,#00d4aa);border-radius:3px;"></div>'
                    f'    <div style="position:absolute;top:-4px;left:{pos:.0f}%;transform:translateX(-50%);'
                    f'              width:14px;height:14px;background:#fff;border-radius:50%;border:2px solid #00d4aa;"></div>'
                    f'  </div>'
                    f'  <span>${r["52w_high"]:.2f}</span>'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    # ── TAB 2: High Dividend ──
    with t2:
        st.caption("Dividend-paying holdings ranked by yield + sustainability score.")
        divs = []
        for _, h in holdings.iterrows():
            d = mkt.get(h["ticker"], {})
            yld = float(d.get("dividend_yield") or 0) * 100
            rate = float(d.get("dividend_rate") or 0)
            pr   = float(d.get("payout_ratio") or 0) * 100
            if yld > 0:
                score = yld * (1 - pr / 200) if pr < 100 else 0
                divs.append({
                    "ticker": h["ticker"],
                    "name": (d.get("name") or h["ticker"])[:28],
                    "yield": yld, "rate": rate,
                    "payout_ratio": pr, "score": score,
                    "price": d.get("price", 0),
                })

        if not divs:
            st.info("None of your holdings pay dividends.")
        else:
            for r in sorted(divs, key=lambda x: -x["yield"]):
                sustain = (
                    ("✅ Sustainable", "#00d4aa") if r["payout_ratio"] < 60
                    else (("⚠️ Elevated", "#ffa500") if r["payout_ratio"] < 80
                          else ("🔴 Risky", "#ff4757"))
                )
                st.markdown(
                    f'<div style="padding:16px;border-radius:12px;margin:6px 0;'
                    f'background:rgba(0,212,170,.03);border:1px solid rgba(0,212,170,.12);">'
                    f'<div style="display:flex;justify-content:space-between;">'
                    f'  <div>'
                    f'    <span style="color:#fff;font-weight:800;font-size:16px;">{r["ticker"]}</span>'
                    f'    <div style="color:#6b7585;font-size:12px;margin-top:2px;">{r["name"]}</div>'
                    f'  </div>'
                    f'  <div style="text-align:right;">'
                    f'    <div style="color:#00d4aa;font-weight:800;font-size:22px;">{r["yield"]:.2f}%</div>'
                    f'    <div style="color:#8b95a5;font-size:11px;">yield</div>'
                    f'  </div>'
                    f'</div>'
                    f'<div style="display:flex;gap:20px;margin-top:10px;font-size:13px;flex-wrap:wrap;">'
                    f'  <span class="muted">Rate <span style="color:#fff;">${r["rate"]:.2f}/sh</span></span>'
                    f'  <span class="muted">Payout <span style="color:#fff;">{r["payout_ratio"]:.0f}%</span></span>'
                    f'  <span style="color:{sustain[1]};">{sustain[0]}</span>'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    # ── TAB 3: Technical Signals ──
    with t3:
        st.caption("RSI + Moving Average signals based on 3-month price data.")
        signals = []
        for _, h in holdings.iterrows():
            hist = price_history(h["ticker"], h["asset_type"], "3mo")
            if len(hist) < 15:
                continue
            close = hist["Close"]
            delta = close.diff()
            gain = delta.clip(lower=0).rolling(14).mean()
            loss = (-delta.clip(upper=0)).rolling(14).mean()
            rsi  = 100 - (100 / (1 + gain / loss.replace(0, 1e-9)))
            cur_rsi = rsi.iloc[-1]
            ma20 = close.rolling(20).mean().iloc[-1]
            ma50 = close.rolling(50).mean().iloc[-1] if len(close) >= 50 else None
            p    = close.iloc[-1]

            if cur_rsi < 30:
                sig, sig_c = "🟢 OVERSOLD — potential buy", "#00d4aa"
            elif cur_rsi > 70:
                sig, sig_c = "🔴 OVERBOUGHT — consider trimming", "#ff4757"
            elif p > ma20:
                sig, sig_c = "📈 Bullish — price above MA20", "#00d4aa"
            else:
                sig, sig_c = "📉 Bearish — price below MA20", "#ffa500"

            signals.append({
                "ticker": h["ticker"], "rsi": cur_rsi, "ma20": ma20,
                "ma50": ma50, "price": p, "signal": sig, "sig_c": sig_c,
            })

        if not signals:
            st.info("Need more price history to calculate technical indicators.")
        else:
            for s in sorted(signals, key=lambda x: x["rsi"]):
                rsi_w = min(max(s["rsi"], 0), 100)
                rsi_fill = "#ff4757" if s["rsi"] > 70 else ("#00d4aa" if s["rsi"] < 30 else "#4361ee")
                ma50_str = f"${s['ma50']:.2f}" if s["ma50"] else "N/A"
                st.markdown(
                    f'<div style="padding:16px;border-radius:12px;margin:6px 0;'
                    f'background:rgba(255,255,255,.02);border:1px solid rgba(255,255,255,.06);">'
                    f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                    f'  <div>'
                    f'    <span style="color:#fff;font-weight:800;font-size:16px;">{s["ticker"]}</span>'
                    f'    <div style="color:{s["sig_c"]};font-size:13px;margin-top:4px;">{s["signal"]}</div>'
                    f'  </div>'
                    f'  <div style="text-align:right;">'
                    f'    <div style="color:#fff;font-weight:800;font-size:18px;">RSI {s["rsi"]:.1f}</div>'
                    f'  </div>'
                    f'</div>'
                    f'<!-- RSI bar -->'
                    f'<div style="margin-top:10px;height:6px;background:rgba(255,255,255,.08);border-radius:3px;">'
                    f'  <div style="height:100%;width:{rsi_w:.0f}%;background:{rsi_fill};border-radius:3px;"></div>'
                    f'</div>'
                    f'<div style="display:flex;justify-content:space-between;font-size:10px;color:#444;margin-bottom:8px;">'
                    f'  <span>0 (Oversold)</span><span>50</span><span>100 (Overbought)</span>'
                    f'</div>'
                    f'<div style="display:flex;gap:20px;font-size:13px;flex-wrap:wrap;">'
                    f'  <span class="muted">Price <span style="color:#fff;">${s["price"]:.2f}</span></span>'
                    f'  <span class="muted">MA20 <span style="color:#fff;">${s["ma20"]:.2f}</span></span>'
                    f'  <span class="muted">MA50 <span style="color:#fff;">{ma50_str}</span></span>'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

            # RSI chart
            st.markdown("### RSI Overview")
            sig_df = pd.DataFrame(signals).sort_values("rsi")
            colors = [
                "#ff4757" if v > 70 else ("#00d4aa" if v < 30 else "#4361ee")
                for v in sig_df["rsi"]
            ]
            fig = go.Figure(go.Bar(
                x=sig_df["rsi"], y=sig_df["ticker"],
                orientation="h",
                marker_color=colors,
                hovertemplate="<b>%{y}</b> RSI: %{x:.1f}<extra></extra>",
            ))
            fig.add_vline(x=70, line_dash="dash", line_color="#ff4757",
                          annotation_text="Overbought 70", annotation_font_color="#ff4757")
            fig.add_vline(x=30, line_dash="dash", line_color="#00d4aa",
                          annotation_text="Oversold 30", annotation_font_color="#00d4aa")
            fig.update_layout(
                **DARK_LAYOUT, xaxis_range=[0, 100],
                height=max(200, len(sig_df) * 36), title="RSI by Holding",
            )
            st.plotly_chart(fig, use_container_width=True)

    # ── TAB 4: Watchlist ──
    with t4:
        st.markdown("#### Watchlist")
        col_add, _ = st.columns([1, 2])
        with col_add:
            with st.form("wl_form", clear_on_submit=True):
                wl_tick = st.text_input("Ticker", placeholder="VYM, SCHD, JEPI…").upper().strip()
                wl_type = st.selectbox("Type", ["Stock", "ETF", "Crypto"])
                if st.form_submit_button("Add to Watchlist", use_container_width=True):
                    if wl_tick:
                        add_watchlist(wl_tick, wl_type.lower())
                        st.success(f"Added {wl_tick}")
                        st.rerun()

        wl = get_watchlist()
        if wl.empty:
            st.info("Your watchlist is empty.")
        else:
            for _, w in wl.iterrows():
                d = fetch_crypto(w["ticker"]) if w["asset_type"] == "crypto" else fetch_stock(w["ticker"])
                price  = d.get("price", 0)
                chg    = d.get("change", 0)
                yld    = float(d.get("dividend_yield") or 0) * 100
                chg_c  = pct_color(chg)
                lurl   = d.get("logo_url") or fmp_logo(w["ticker"])

                col_i, col_d = st.columns([12, 1])
                with col_i:
                    st.markdown(
                        f'<div style="padding:12px 16px;border-radius:10px;margin:3px 0;'
                        f'background:rgba(255,255,255,.02);border:1px solid rgba(255,255,255,.05);'
                        f'display:flex;align-items:center;gap:12px;">'
                        f'{logo_html(lurl, w["ticker"], 32)}'
                        f'<div style="flex:1;">'
                        f'  <span style="color:#fff;font-weight:800;">{w["ticker"]}</span>'
                        f'  <span style="color:#555;font-size:11px;margin-left:6px;">{w["asset_type"].upper()}</span>'
                        f'</div>'
                        f'<div style="display:flex;gap:20px;align-items:center;">'
                        f'  <span style="color:#fff;">${price:.2f}</span>'
                        f'  <span style="color:{chg_c};">{("+" if chg>=0 else "")}{chg:.2f}%</span>'
                        f'  {f"<span style=\'color:#00d4aa;\'>{yld:.2f}% yield</span>" if yld > 0 else ""}'
                        f'</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with col_d:
                    if st.button("🗑", key=f"wl_del_{w['id']}", help="Remove"):
                        remove_watchlist(w["ticker"])
                        st.rerun()


# ─────────────────────────────────────────────
# ── MAIN ─────────────────────────────────────
# ─────────────────────────────────────────────

def main():
    init_db()

    # ── Header ──
    st.markdown(
        f'<div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:4px;">'
        f'<div>'
        f'  <h1 style="margin:0;font-size:30px;font-weight:900;'
        f'             background:linear-gradient(135deg,#00d4aa,#4361ee 60%,#f72585);'
        f'             -webkit-background-clip:text;-webkit-text-fill-color:transparent;">'
        f'  📈 Portfolio Tracker Pro</h1>'
        f'  <p style="color:#6b7585;margin:4px 0 0;font-size:13px;">'
        f'  Real-time stocks &amp; crypto · Dividends · Technical signals · Opportunity finder</p>'
        f'</div>'
        f'<div style="text-align:right;padding-top:4px;">'
        f'  <div style="color:#6b7585;font-size:11px;">LIVE DATA</div>'
        f'  <div style="color:#00d4aa;font-size:13px;font-weight:700;">{datetime.now().strftime("%H:%M:%S")}</div>'
        f'</div>'
        f'</div>'
        f'<hr>',
        unsafe_allow_html=True,
    )

    # ── Load data ──
    holdings = get_holdings()

    mkt: dict = {}
    if not holdings.empty:
        for _, h in holdings.iterrows():
            mkt[h["ticker"]] = fetch_market(h["ticker"], h["asset_type"])

    # ── Navigation ──
    tabs = st.tabs(["📊 Dashboard", "💼 Holdings", "📝 Transactions", "💰 Dividends", "🔍 Opportunities"])
    with tabs[0]: page_dashboard(holdings, mkt)
    with tabs[1]: page_holdings(holdings, mkt)
    with tabs[2]: page_transactions()
    with tabs[3]: page_dividends(holdings, mkt)
    with tabs[4]: page_opportunities(holdings, mkt)

    # ── Sidebar ──
    with st.sidebar:
        st.markdown("### ⚙️ Controls")
        if st.button("🔄 Refresh Prices", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

        st.markdown("---")
        if not holdings.empty:
            st.markdown("### 📊 Quick Stats")
            total_invested = holdings["total_cost"].sum()
            st.metric("Total Invested", fmt_usd(total_invested))
            st.metric("# Holdings", len(holdings))
            stock_count = len(holdings[holdings["asset_type"].isin(["stock","etf"])])
            crypto_count = len(holdings[holdings["asset_type"] == "crypto"])
            st.metric("Stocks/ETF", stock_count)
            st.metric("Crypto", crypto_count)

        st.markdown("---")
        st.markdown("### ℹ️ Data Sources")
        st.caption("📈 Stocks/ETF: Yahoo Finance\n🪙 Crypto: CoinGecko\n🖼 Logos: FMP / CoinGecko\nCache: 5 min")


if __name__ == "__main__":
    main()
