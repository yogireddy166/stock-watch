"""Daily Stock Watch pipeline.
Downloads 10y daily OHLCV CSVs (nightly-refreshed from Yahoo Finance) from the
public GitHub dataset yennanliu/finance_data, keeps the last 5 years, and writes
summary.json, history.json and outlook.json for the dashboard.
Prices are split-adjusted closes; returns exclude dividends.
The 12-month range is a statistical spread from 5 years of daily moves
(lognormal model), NOT a forecast.
"""
import csv, io, json, math, os, sys, urllib.request, datetime as dt

BASE = "https://raw.githubusercontent.com/yennanliu/finance_data/main/data/prices/{}.csv"
# Gold/silver are not in that dataset: fetch_metals.py (run by GitHub Actions)
# saves them to docs/data/prices/ in this repo. Read the local copy if present,
# else the published copy on GitHub.
OWN = "https://raw.githubusercontent.com/yogireddy166/stock-watch/main/docs/data/prices/{}.csv"
LOCAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "data", "prices", "{}.csv")
METALS = {"GOLD": "gold", "SILVER": "silver"}
WATCH = [
    # ticker, name, kind, sector, one-line profile
    ("VTI", "Vanguard Total Stock Market ETF", "ETF", "Whole US market",
     "One fund holding ~3,500 US companies of every size - the simplest way to own 'the US market'."),
    ("QQQ", "Invesco QQQ (Nasdaq-100)", "ETF", "Large-cap growth / tech",
     "Tracks the 100 largest non-financial Nasdaq companies; tech-heavy, so it swings more than VTI."),
    ("SOXX", "iShares Semiconductor ETF", "ETF", "Semiconductors",
     "Basket of ~30 chip makers (NVDA, AVGO, AMD, MU...). Concentrated sector bet - big swings."),
    ("MSFT", "Microsoft", "Stock", "Software / cloud",
     "Windows, Office 365 and Azure cloud; major AI investor. Steady, diversified revenue."),
    ("GOOG", "Alphabet (Google)", "Stock", "Internet / ads / cloud",
     "Search and YouTube advertising, Google Cloud, Android, and Gemini AI."),
    ("AMZN", "Amazon", "Stock", "E-commerce / cloud",
     "Online retail plus AWS, the largest cloud provider, which drives most of its profit."),
    ("META", "Meta Platforms", "Stock", "Social media / ads",
     "Facebook, Instagram, WhatsApp; ad-driven, spending heavily on AI and VR."),
    ("NVDA", "NVIDIA", "Stock", "Semiconductors / AI",
     "Makes the GPUs that power most AI training; very fast growth and very large price swings."),
    ("AVGO", "Broadcom", "Stock", "Semiconductors / software",
     "Networking and custom AI chips plus enterprise software (VMware); pays a dividend."),
    ("TSM", "Taiwan Semiconductor (ADR)", "Stock", "Chip manufacturing",
     "Manufactures chips for Apple, NVIDIA, AMD and others; geopolitical risk from Taiwan location."),
    ("AMD", "Advanced Micro Devices", "Stock", "Semiconductors",
     "CPUs and GPUs for PCs, servers and AI; main challenger to Intel and NVIDIA."),
    ("TSLA", "Tesla", "Stock", "Electric vehicles / energy",
     "EVs, batteries and solar; price is driven heavily by expectations (robotaxi, AI), very volatile."),
    ("ORCL", "Oracle", "Stock", "Database / cloud",
     "Enterprise databases and a fast-growing cloud business building AI data centers."),
    ("PLTR", "Palantir", "Stock", "Data analytics software",
     "Data/AI software for governments and companies; high valuation, very volatile."),
    ("UBER", "Uber", "Stock", "Ride-hailing / delivery",
     "Rides and Uber Eats worldwide; became consistently profitable only recently."),
    ("GOLD", "Gold ($ per troy ounce)", "Metal", "Precious metals",
     "Front-month COMEX gold futures (GC=F). Often seen as a hedge in stress; no dividends. Small amounts: ETFs like GLD, IAU or GLDM."),
    ("SILVER", "Silver ($ per troy ounce)", "Metal", "Precious metals",
     "Front-month COMEX silver futures (SI=F). Part precious metal, part industrial (solar, electronics); swings more than gold. ETF: SLV."),
]
YEARS = 5
TD = 252  # trading days / year


def fetch(t):
    if t in METALS:
        lp = LOCAL.format(METALS[t])
        if os.path.exists(lp):
            text = open(lp).read()
        else:
            with urllib.request.urlopen(OWN.format(METALS[t]), timeout=30) as r:
                text = r.read().decode()
    else:
        with urllib.request.urlopen(BASE.format(t.lower()), timeout=30) as r:
            text = r.read().decode()
    rows = list(csv.DictReader(io.StringIO(text)))
    out = []
    for r in rows:
        try:
            out.append((r["date"], float(r["close"])))
        except (ValueError, TypeError):
            pass
    return out


def sma(v, n):
    return sum(v[-n:]) / n if len(v) >= n else None


def rsi(v, n=14):
    g = l = 0.0
    for i in range(len(v) - n, len(v)):
        d = v[i] - v[i - 1]
        g += max(d, 0); l += max(-d, 0)
    return 100.0 if l == 0 else 100 - 100 / (1 + g / l)


def r2(x, k=2):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(x, k)


summary, history, outlook = [], [], []
for t, name, kind, sector, profile in WATCH:
    try:
        data = fetch(t)
    except Exception as e:  # keep the rest of the dashboard if one source is down
        print("skip", t, e)
        continue
    cut = (dt.date.fromisoformat(data[-1][0]) - dt.timedelta(days=round(365.25 * YEARS))).isoformat()
    d5 = [x for x in data if x[0] >= cut]
    dates = [x[0] for x in d5]; c = [x[1] for x in d5]
    last, prev = c[-1], c[-2]
    lr = [math.log(c[i] / c[i - 1]) for i in range(1, len(c))]
    mu = sum(lr) / len(lr)
    sd = math.sqrt(sum((x - mu) ** 2 for x in lr) / (len(lr) - 1))
    vol = sd * math.sqrt(TD)
    yrs = (dt.date.fromisoformat(dates[-1]) - dt.date.fromisoformat(dates[0])).days / 365.25
    cagr = (last / c[0]) ** (1 / yrs) - 1
    peak, mdd = c[0], 0.0
    for x in c:
        peak = max(peak, x); mdd = min(mdd, x / peak - 1)
    # share of all rolling 12-month windows in 5y that ended higher
    ups = [c[i] > c[i - TD] for i in range(TD, len(c))]
    pct_up_12m = sum(ups) / len(ups)
    s50, s200 = sma(c, 50), sma(c, 200)
    if last > s50 > s200:
        trend = "Uptrend"
    elif last < s50 < s200:
        trend = "Downtrend"
    else:
        trend = "Mixed"
    yr = c[-TD:]
    risk = "Lower" if vol < 0.22 else ("Medium" if vol < 0.38 else "High")
    # lognormal 12-month spread from 5y daily drift & volatility
    z10, z90 = -1.2816, 1.2816
    for m in range(0, 13):
        h = m * 21
        outlook.append({"ticker": t, "month": m,
                        "p10": r2(last * math.exp(mu * h + z10 * sd * math.sqrt(h))),
                        "p50": r2(last * math.exp(mu * h)),
                        "p90": r2(last * math.exp(mu * h + z90 * sd * math.sqrt(h)))})
    h = 12 * 21
    summary.append({
        "ticker": t, "name": name, "kind": kind, "sector": sector, "profile": profile,
        "date": dates[-1], "price": r2(last),
        "chg_1d": r2((last / prev - 1) * 100),
        "ret_1w": r2((last / c[-6] - 1) * 100), "ret_1m": r2((last / c[-22] - 1) * 100),
        "ret_ytd": r2((last / [x for d, x in zip(dates, c) if d < dates[-1][:4]][-1] - 1) * 100),
        "ret_1y": r2((last / c[-TD - 1] - 1) * 100), "ret_5y": r2((last / c[0] - 1) * 100),
        "cagr_5y": r2(cagr * 100), "vol": r2(vol * 100), "risk": risk,
        "max_dd": r2(mdd * 100), "sma50": r2(s50), "sma200": r2(s200), "trend": trend,
        "rsi14": r2(rsi(c), 1), "hi52": r2(max(yr)), "lo52": r2(min(yr)),
        "from_hi": r2((last / max(yr) - 1) * 100),
        "pct_up_12m": r2(pct_up_12m * 100, 1),
        "low_12m": r2(last * math.exp(mu * h + z10 * sd * math.sqrt(h))),
        "mid_12m": r2(last * math.exp(mu * h)),
        "high_12m": r2(last * math.exp(mu * h + z90 * sd * math.sqrt(h))),
    })
    # weekly closes (every 5th trading day + last) for the 5y chart
    for i in range(0, len(c), 5):
        history.append({"ticker": t, "date": dates[i], "close": r2(c[i])})
    if (len(c) - 1) % 5:
        history.append({"ticker": t, "date": dates[-1], "close": r2(last)})

code = open(os.path.abspath(__file__)).read()
asof = max(s["date"] for s in summary)
meta = [{"label": "pipeline.py", "value": code, "type": "code", "lang": "python"},
        {"label": "Input", "value": "github.com/yennanliu/finance_data data/prices/<ticker>.csv (Yahoo Finance daily, refreshed nightly); gold/silver: Yahoo Finance GC=F / SI=F via github.com/yogireddy166/stock-watch docs/data/prices"},
        {"label": "Prices as of", "value": asof}]
outdir = sys.argv[1] if len(sys.argv) > 1 else "."
for fn, rows in (("summary.json", summary), ("history.json", history), ("outlook.json", outlook)):
    with open(os.path.join(outdir, fn), "w") as f:
        json.dump({"rows": rows, "meta": meta}, f, separators=(",", ":"))
print("ok", asof, len(summary), len(history), len(outlook))
