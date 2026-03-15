# Stock & Crypto Portfolio Tracker

## Objective
Run a local Streamlit dashboard that gives a real-time professional view of your stock and crypto portfolio with full transaction management, dividend tracking, and opportunity signals.

## How to Run

```bash
# Install dependencies (first time only)
pip install streamlit yfinance plotly pandas requests

# Launch the dashboard
streamlit run tools/stock_crypto_tracker.py
```

Opens at **http://localhost:8501** in your browser.

---

## Features

### 📊 Dashboard
- Live portfolio value, total P&L, today's change
- Asset allocation donut chart
- Normalised 3-month performance chart (top 6 holdings)
- Today's movers cards (with logos)
- Sector allocation bar chart (stocks only)

### 💼 Holdings
- Full table: logo, ticker, shares, avg cost, live price, value, P&L $/%
- Green/red colour coding for gains and losses
- Per-holding mini price charts (3 months)

### 📝 Transactions
- Add **Buy** or **Sell** for stocks, ETFs, and crypto
- Ticker name auto-resolved on submission
- Full transaction history with delete button
- Holdings are derived automatically from all transactions (average cost basis)

### 💰 Dividends
- Annual and monthly dividend income totals
- Per-holding: yield %, rate $/share, ex-dividend date with countdown
- Payout ratio sustainability score
- Dividend history bar chart for top payer

### 🔍 Opportunities
| Tab | What it shows |
|-----|---------------|
| Near 52W Low | Holdings within 30% of 52-week low with visual range bar |
| High Dividend | Dividend yield ranking + sustainability indicator |
| Technical Signals | RSI (14) + MA20/MA50 signals; RSI overview bar chart |
| Watchlist | Add/remove tickers; live price + change + yield |

---

## Data Sources
| Source | Used for | Rate limit |
|--------|----------|------------|
| Yahoo Finance (yfinance) | Stocks, ETFs, prices, dividends, fundamentals | ~2000 req/hr (no key) |
| CoinGecko REST API | Crypto prices, 24h change, logos | 10–30 req/min (no key) |
| Financial Modeling Prep | Stock logos (PNG) | Free tier |

All market data is **cached for 5 minutes** inside Streamlit to avoid hammering APIs.

## Storage
- Holdings stored in **`.tmp/portfolio.db`** (SQLite, auto-created)
- All transactions are kept; holdings are computed on the fly
- `.tmp/` is gitignored — back up `portfolio.db` to preserve your data

## Known Constraints
- CoinGecko free tier: ~10–30 req/min. If you have many crypto holdings, you may get temporary 429 errors — just refresh after a moment.
- yfinance prices may lag by a few minutes during market hours.
- Logo images load from external URLs; they may occasionally fail for small-cap tickers.
- Crypto from yfinance fallback (ticker-USD) works for most major coins if CoinGecko is rate-limited.

## Adding New Crypto Tickers
If a coin isn't in the built-in `_CG_IDS` map, add it in `tools/stock_crypto_tracker.py`:
```python
_CG_IDS["NEW"] = "new-coingecko-id"
```
Find the CoinGecko ID at `https://www.coingecko.com`.
