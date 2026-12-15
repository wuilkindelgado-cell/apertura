# ruff: noqa: E501
import sys

import yfinance as yf

D = sys.argv[1]
for t, n in [
    ("SPY", "spy"),
    ("VOO", "voo"),
    ("^VIX", "vix"),
    ("^VIX3M", "vix3m"),
    ("^VIX9D", "vix9d"),
    ("ES=F", "es"),
    ("^TNX", "tnx"),
    ("^N225", "n225"),
    ("^STOXX50E", "sx5e"),
    ("HYG", "hyg"),
    ("TLT", "tlt"),
    ("GLD", "gld"),
    ("UUP", "uup"),
]:
    d = yf.download(
        t, start="1993-01-01", interval="1d", auto_adjust=False, progress=False, multi_level_index=False
    )
    d.to_csv(f"{D}/{n}_1d.csv")
    print(n, len(d), d.index.min().date())
for t, n in [("ES=F", "es"), ("SPY", "spy")]:
    d = yf.download(
        t,
        period="730d",
        interval="1h",
        prepost=True,
        auto_adjust=False,
        progress=False,
        multi_level_index=False,
    )
    d.to_csv(f"{D}/{n}_1h_ext.csv")
    print(n, "1h", len(d))
