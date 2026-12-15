# Cash Assistant - forecast engine (final version, tested on the exam shops on 15 Dec 2026)
# Same code as the Kaggle notebook: cell 2 (known_at, real_cash) + CHANGE 1 (forecast_v3) with the frozen settings.
import numpy as np
import pandas as pd

# ---- frozen settings (chosen on the practice shops, then tested once on the exam) ----
H = 30            # days we look ahead
N = 1000          # possible futures
K_NEAR = 2.0      # width of the likely range for days 1-14
K_FAR = 3.5       # width of the likely range for days 15-30
WATCH = 0.25      # orange: 25% to 40% of the futures under the cushion
DANGER = 0.40     # red: 40% or more
MAIN = 0.30       # threshold used for the single official scores (F1 86.5% on the exam)
MIN_OWN = 3       # fewer past payments than this -> also use the delays of the same type


def is_payday(d):
    return d.day >= 26 or d.day <= 3


def known_at(df, t):
    """What the shop knew on day t: cash, daily money, payments already made, and the ones still to come."""
    done = df[(df["status"] == "done") & (df["date"] <= t)]
    cash = done["money_in"].sum() - done["money_out"].sum()
    d = done[done["type"] == "daily"]
    daily = (d["money_in"] - d["money_out"]).groupby(d["date"]).sum()
    paid = done[done["type"].isin(["bill", "customer"])]
    later = df[df["type"].isin(["bill", "customer"]) & ((df["status"] == "planned") | (df["date"] > t))]
    plan = later[(later["due_date"] > t - pd.Timedelta(days=45)) & (later["due_date"] <= t + pd.Timedelta(days=H))]
    lost = later[later["due_date"] <= t - pd.Timedelta(days=45)]      # unpaid 45 days after due = "may never pay"
    return cash, daily, paid, plan, lost


def forecast_v3(df, t, cushion, rng, k_near=K_NEAR, k_far=K_FAR, min_own=MIN_OWN):
    """1,000 possible futures for the 30 days after t. Returns bad case, expected, good case, chance below cushion."""
    cash, daily, paid, plan, lost = known_at(df, t)
    last28 = pd.date_range(t - pd.Timedelta(days=27), t)
    net = daily.reindex(pd.date_range(daily.index.min(), t), fill_value=0)
    # 1) a normal day = average of the same weekday over the last 28 days (payday days left out) + payday extra
    wd = {}
    for w in range(7):
        days = [d for d in last28 if d.weekday() == w and not is_payday(d)] or [d for d in last28 if d.weekday() == w]
        wd[w] = net.reindex(days).mean()
    pays = [net[d] - wd[d.weekday()] for d in net.index[-56:] if is_payday(d)]
    extra = np.mean(pays) if len(pays) >= 4 else 0.0
    fit = lambda d: wd[d.weekday()] + (extra if is_payday(d) else 0.0)
    err = np.array([net[d] - fit(d) for d in last28])
    future = pd.date_range(t + pd.Timedelta(days=1), periods=H)
    every = np.array([fit(d) for d in future])

    # 2) usual delays by name and by type (999 = never paid)
    hist, hist_type = {}, {}
    for _, p in paid.iterrows():
        dl = (p["date"] - p["due_date"]).days
        hist.setdefault(p["what"], []).append(dl)
        hist_type.setdefault(p["type"], []).append(dl)
    for _, p in lost.iterrows():
        hist.setdefault(p["what"], []).append(999)
        hist_type.setdefault(p["type"], []).append(999)

    # 3) 1,000 futures: payments on one of their past delays, normal days with past surprises in 7-day blocks
    ev = np.zeros((N, H))
    for _, p in plan.iterrows():
        amount = p["money_in"] - p["money_out"]
        own = hist.get(p["what"], [])
        pool = own if len(own) >= min_own else own + hist_type.get(p["type"], [])
        delays = rng.choice(np.array(pool or [0]), N)
        for kk, dl in enumerate(delays):
            if dl >= 999:
                continue
            j = max((p["due_date"] + pd.Timedelta(days=int(dl)) - t).days, 1) - 1   # already late -> tomorrow
            if j < H:
                ev[kk, j] += amount
    starts = rng.integers(0, len(err) - 6, (N, (H + 6) // 7))
    blocks = np.stack([np.concatenate([err[s:s + 7] for s in row])[:H] for row in starts])
    width = np.where(np.arange(H) < 14, k_near, k_far)
    paths = cash + np.cumsum(every + width * blocks + ev, axis=1)

    # 4) read the futures
    p10, p50, p90 = np.percentile(paths, [10, 50, 90], axis=0)
    return p10, p50, p90, (paths < cushion).mean(axis=0)


def real_cash(df, t):
    """What really happened: cash at the end of each of the 30 days after t (only for tests)."""
    done = df[df["status"] == "done"].copy()
    done["net"] = done["money_in"] - done["money_out"]
    bal = done.groupby("date")["net"].sum().cumsum()
    future = pd.date_range(t + pd.Timedelta(days=1), periods=H)
    return bal.reindex(pd.date_range(bal.index.min(), future[-1])).ffill().reindex(future).values


def load_csv(path):
    """Read a file in the 7-column format."""
    return pd.read_csv(path, parse_dates=["date", "due_date"])
