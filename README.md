# Daily Stock Watch

A small dashboard of 15 US stocks and ETFs plus gold and silver: price, returns, trend, risk, and a statistical 12-month range built from 5 years of daily prices.

**Live page:** https://yogireddy166.github.io/stock-watch/

- `pipeline.py` downloads daily prices from the public [yennanliu/finance_data](https://github.com/yennanliu/finance_data) dataset (Yahoo Finance, refreshed nightly) and writes `docs/data/*.json`.
- `.github/workflows/update.yml` runs it every weekday morning and commits the new data; GitHub Pages serves `docs/`.
- To change the watchlist, edit the `WATCH` list in `pipeline.py` (tickers must exist in that dataset).

Educational only. Not investment advice: past price patterns do not predict future prices.
