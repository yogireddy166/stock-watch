"""Save ~10 years of daily gold (GC=F) and silver (SI=F) futures closes
from Yahoo Finance to docs/data/prices/{gold,silver}.csv. Run by GitHub Actions."""
import datetime as dt
import os
from zoneinfo import ZoneInfo
import yfinance as yf

# Skip today's bar until 6 PM New York time: before then it is still moving.
now = dt.datetime.now(ZoneInfo("America/New_York"))
cutoff = now.date() if now.hour >= 18 else now.date() - dt.timedelta(days=1)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "data", "prices")
os.makedirs(out, exist_ok=True)
for sym, name in (("GC=F", "gold"), ("SI=F", "silver")):
    df = yf.Ticker(sym).history(period="10y", interval="1d", auto_adjust=False)
    df = df[df["Close"] > 0]
    df = df[[ts.date() <= cutoff for ts in df.index]]
    with open(os.path.join(out, name + ".csv"), "w") as f:
        f.write("date,close\n")
        for ts, c in df["Close"].items():
            f.write(f"{ts.strftime('%Y-%m-%d')},{c:.2f}\n")
    print(name, len(df), df.index[-1].date(), round(df["Close"].iloc[-1], 2))
