# ruff: noqa: E501
"""¿DIX/GEX (del día anterior, ya publicados) mejoran rango y dirección del hueco frente a VIX + HAR?"""

import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import roc_auc_score

D = sys.argv[1]


def leer(n):
    d = pd.read_csv(f"{D}/{n}_1d.csv", index_col=0)
    d = d[pd.to_numeric(d["Close"], errors="coerce").notna()].astype(float)
    d.index = pd.to_datetime(d.index)
    return d


s = leer("spy")
v = leer("vix")["Close"].rename("vix")
f = s["Adj Close"] / s["Close"]
o = s.Open * f
c = s["Adj Close"]
h = s.High * f
lo = s.Low * f
x = pd.DataFrame(index=s.index)
x["lr"] = np.log(h / lo)  # rango de hoy (t)
x["y_rango"] = x.lr.shift(-1)  # rango de t+1
x["y_gap"] = (o.shift(-1) / c - 1 > 0).astype(float)  # hueco de t+1
x["har1"] = np.log(x.lr)
x["har5"] = np.log(x.lr.rolling(5).mean())
x["har22"] = np.log(x.lr.rolling(22).mean())
x["lvix"] = np.log(v.reindex(x.index))
x["ret"] = c.pct_change()
x["intradia"] = c / o - 1
dx = pd.read_csv(f"{D}/dix.csv", index_col=0, parse_dates=True)
dx = dx.reindex(x.index).shift(1)  # valor de t-1: seguro a las 16:30 de t
x["gex"] = dx.gex / 1e9
x["dix"] = dx.dix
x["gex_neg"] = (x.gex < 0).astype(float)
x = x.dropna()
x["anio"] = x.index.year
x["y_rango"] = np.log(x.y_rango)
base = ["har1", "har5", "har22", "lvix"]
mas = base + ["gex", "dix", "gex_neg"]
res = {}
for nombre, cols in [("HAR+VIX", base), ("HAR+VIX+GEX+DIX", mas)]:
    pr, pg, yr, yg = [], [], [], []
    for a in range(2014, 2027):
        e = x[x.anio < a]
        p = x[x.anio == a]
        if p.empty:
            continue
        pr += list(LinearRegression().fit(e[cols], e.y_rango).predict(p[cols]))
        yr += list(p.y_rango)
        cg = cols + ["ret", "intradia"]
        m = LogisticRegression(C=0.1, max_iter=2000).fit((e[cg] - e[cg].mean()) / e[cg].std(), e.y_gap)
        pg += list(m.predict_proba((p[cg] - e[cg].mean()) / e[cg].std())[:, 1])
        yg += list(p.y_gap)
    pr, yr, pg, yg = map(np.array, (pr, yr, pg, yg))
    r2 = 1 - ((yr - pr) ** 2).sum() / ((yr - yr.mean()) ** 2).sum()
    print(
        f"{nombre:18s} rango: R2 fuera de muestra {r2:.3f} corr {np.corrcoef(pr, yr)[0, 1]:.3f} | hueco: AUC {roc_auc_score(yg, pg):.3f} acierto {((pg >= 0.5) == yg).mean():.1%} (siempre sube {yg.mean():.1%}) n={len(yg)}"
    )
