"""What-if tests. They never change the method: one payment is put on a fixed date (or taken out)
in all 1,000 futures, everything else (other payments, normal days, random draws) stays identical."""
import pandas as pd

from .categories import NEVER_ASK, category_of
from model.forecast import H, prepare, run_forecast, today_of


def _row(table, row_id):
    df = prepare(table)
    hit = df[df["id"] == row_id]
    if hit.empty:
        raise ValueError("payment not found")
    return df, hit.iloc[0]


def move_payment(table, cushion, row_id, new_date_or_None, horizon=H):
    """Late-payment test: the payment row_id arrives on new_date (None = never paid)."""
    df, r = _row(table, row_id)
    amount = r["money_in"] - r["money_out"]
    extras = [(pd.Timestamp(new_date_or_None), amount)] if new_date_or_None is not None else []
    return run_forecast(df, cushion, horizon=horizon, remove={row_id}, extras=extras, with_help=False)


def big_purchase(table, cushion, amount, when, horizon=H):
    """F2: spend `amount` on `when` (nothing is saved)."""
    return run_forecast(table, cushion, horizon=horizon, extras=[(pd.Timestamp(when), -abs(amount))], with_help=False)


def compare(before, after):
    return {
        "lowest_before": before["lowest"]["expected"], "lowest_before_date": before["lowest"]["date"],
        "lowest_after": after["lowest"]["expected"], "lowest_after_date": after["lowest"]["date"],
        "days_under_before": before["days_under"], "days_under_after": after["days_under"],
        "risk_before": before["days_at_risk"], "risk_after": after["days_at_risk"],
        "status_before": before["status"], "status_after": after["status"],
    }


def chase_and_ask(table, cushion, base=None, top=3):
    """F3: customers worth chasing (paid on their due date) and bills worth asking to move (+7 days)."""
    df = prepare(table)
    t = today_of(df)
    base = base or run_forecast(df, cushion, with_help=False)
    L0, D0 = base["lowest"]["expected"], base["days_under"]
    cats = {r["id"]: category_of(r) for _, r in df.iterrows()}
    chase, ask = [], []
    for p in base["planned"]:
        if not p["in_forecast"]:
            continue
        if p["amount"] > 0:
            due = pd.Timestamp(p["due"])
            target = max(due, t + pd.Timedelta(days=1))
            if p["expected_date"] and pd.Timestamp(p["expected_date"]) <= target:
                continue                       # already expected on time: nothing to gain
            new = run_forecast(df, cushion, remove={p["id"]}, extras=[(target, p["amount"])], with_help=False)
            gain = new["lowest"]["expected"] - L0
            if gain > 0.5:
                chase.append({"id": p["id"], "what": p["what"], "amount": p["amount"], "by": target.date().isoformat(),
                              "usually_late": p["usually_late"], "lowest_before": L0,
                              "lowest_after": new["lowest"]["expected"], "gain": round(gain, 2),
                              "days_back": D0 - new["days_under"]})
        elif p["amount"] < 0 and p["expected_date"]:
            if cats.get(p["id"]) in NEVER_ASK:
                continue
            old = pd.Timestamp(p["expected_date"])
            newd = old + pd.Timedelta(days=7)
            new = run_forecast(df, cushion, remove={p["id"]}, extras=[(newd, p["amount"])], with_help=False)
            gain = new["lowest"]["expected"] - L0
            if gain > 0.5:
                ask.append({"id": p["id"], "what": p["what"], "amount": -p["amount"], "old_date": old.date().isoformat(),
                            "new_date": newd.date().isoformat(), "lowest_before": L0,
                            "lowest_after": new["lowest"]["expected"], "gain": round(gain, 2),
                            "days_back": D0 - new["days_under"]})
    key = lambda x: (-x["days_back"], -x["gain"])  # noqa: E731
    return {"chase": sorted(chase, key=key)[:top], "ask": sorted(ask, key=key)[:top],
            "lowest": L0, "days_under": D0}
