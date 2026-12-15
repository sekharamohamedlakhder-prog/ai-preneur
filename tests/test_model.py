"""Engine tests. Run: python manage.py test tests

1. Green Store gives the numbers of the handoff test table.
2. The app engine gives exactly the same numbers as the exam-tested forecast_v3 (same seed).
3. The official exam scores are found again from the replay file.
"""
import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from model import frozen_model as m
from model.forecast import prepare, read_paths, run_forecast, simulate
from extras.long_term import long_term_review
from model.sentences import answer_cards, owner_sentences
from extras.what_if import chase_and_ask, move_payment

ROOT = Path(__file__).resolve().parent.parent
GREEN = pd.read_csv(ROOT / "tests" / "data" / "green_store_simple.csv")


def canteen_id():
    df = prepare(GREEN)
    return int(df[(df["what"] == "School canteen order") & (df["status"] == "planned")]["id"].iloc[0])


class GreenStore(unittest.TestCase):
    def test_load(self):
        r = run_forecast(GREEN, 50000)
        self.assertEqual(r["cash_tonight"], 75000)
        self.assertEqual(r["history_days"], 78)
        self.assertEqual(len(r["planned"]), 8)

    def test_danger_31000_on_1_jan(self):
        r = run_forecast(GREEN, 50000)
        self.assertEqual(r["status"], "danger")
        self.assertEqual(r["lowest"]["date"], "2027-01-01")
        self.assertEqual(r["lowest"]["expected"], 31000)
        self.assertEqual(r["reason"]["what"], "Shop rent")

    def test_canteen_on_time(self):
        r = move_payment(GREEN, 50000, canteen_id(), "2026-12-28")
        self.assertEqual(r["lowest"]["expected"], 56000)
        self.assertEqual(r["days_under"], 0)

    def test_canteen_never(self):
        r = move_payment(GREEN, 50000, canteen_id(), None)
        self.assertEqual(r["lowest"]["expected"], 26000)
        self.assertEqual(r["lowest"]["date"], "2027-01-05")
        self.assertEqual(r["days_under"], 11)

    def test_electricity_borrows_bill_delays(self):
        r = run_forecast(GREEN, 50000)
        e = [p for p in r["planned"] if p["what"].startswith("Electricity")][0]
        self.assertEqual((e["source"], e["usually_late"]), ("type", 2))

    def test_cushion_20000_safe(self):
        r = run_forecast(GREEN, 20000)
        self.assertEqual(r["status"], "safe")
        self.assertEqual((r["lowest"]["expected"], r["lowest"]["date"]), (31000, "2027-01-01"))

    def test_canteen_first_to_chase(self):
        c = chase_and_ask(GREEN, 50000)
        self.assertEqual(c["chase"][0]["what"], "School canteen order")
        self.assertEqual(c["chase"][0]["lowest_after"], 56000)

    def test_sentences_three_languages(self):
        r = run_forecast(GREEN, 50000)
        for lang in ("en", "fr", "ar"):
            s = owner_sentences(r, lang)
            self.assertIn("31,000 DA", s["main"])

    def test_answer_cards_green_store(self):
        c = {x["key"]: x for x in answer_cards(run_forecast(GREEN, 50000), "en")}
        text = {k: (v["value"] + " | " + " | ".join(v["lines"])).translate({0x2066: None, 0x2069: None}) for k, v in c.items()}
        self.assertEqual(list(c), ["when", "lowest", "missing", "why", "do", "cash"])
        self.assertIn("Fri 1 Jan | Day 19 of 30", text["when"])
        self.assertIn("31,000 DA | 19,000 DA under", text["lowest"])
        self.assertIn("19,000 DA", text["missing"])
        self.assertIn("60,000 DA", text["why"])
        self.assertIn("31,000 DA → 56,000 DA", text["do"])

    def test_answer_cards_every_status(self):
        """The 30 exam shops, 3 cushions, 3 languages: always 6 complete cards, no missing word."""
        seen = set()
        for f in sorted((ROOT / "demo_data" / "test_files").glob("*.csv")):
            df = pd.read_csv(f)
            for cushion in (0, 30000, 90000):
                r = run_forecast(df, cushion)
                seen.add(r["status"])
                for lang in ("en", "fr", "ar"):
                    cards = answer_cards(r, lang)
                    self.assertEqual(len(cards), 6)
                    if lang == "en" and r["status"] == "danger":      # the headline agrees with the numbers
                        under = owner_sentences(r, lang)["answer"] == "Your cash goes under your cushion."
                        self.assertEqual(under, r["lowest"]["expected"] < cushion)
                    for c in cards:
                        self.assertTrue(c["value"], (f.name, c))
                        self.assertNotIn("None", c["value"] + "".join(c["lines"]))
        self.assertEqual(seen, {"danger", "careful", "safe"})

    def test_review_runs(self):
        rv = long_term_review(GREEN, 50000)
        self.assertAlmostEqual(rv["check"]["opening"] + rv["check"]["sum_kept"] - 105000, rv["check"]["cash"] - 105000)


class SameAsExamModel(unittest.TestCase):
    def test_bit_identical(self):
        for name in ("easy_02", "medium_04", "hard_08"):
            df = m.load_csv(ROOT / "demo_data" / "test_files" / f"{name}.csv")
            df["id"] = range(len(df))
            for t in ("2026-08-09", "2026-09-20", "2026-11-08"):
                t = pd.Timestamp(t)
                a = m.forecast_v3(df, t, 60000.0, np.random.default_rng(123))
                paths, _ = simulate(prepare(df), t, 60000.0, seed=123)
                b = read_paths(paths, 60000.0)
                for x, y in zip(a, b):
                    np.testing.assert_array_equal(x, y)


class OfficialScores(unittest.TestCase):
    def test_exam_scores_from_replay(self):
        rp = pd.read_csv(ROOT / "evidence" / "replay_exam.csv")
        off = json.loads((ROOT / "evidence" / "results.json").read_text())["exam"]
        warn, bad = rp["chance_below"] >= 0.30, rp["real"] < rp["cushion"]
        caught = (warn & bad).sum(); false = (warn & ~bad).sum(); missed = (~warn & bad).sum()
        p, r = caught / (caught + false), caught / (caught + missed)
        self.assertAlmostEqual(p, off["main_30pct"]["precision"], places=3)
        self.assertAlmostEqual(r, off["main_30pct"]["recall"], places=3)
        self.assertAlmostEqual(2 * p * r / (p + r), off["main_30pct"]["f1"], places=3)
        gap7 = (rp[rp["days_ahead"] == 7]["expected"] - rp[rp["days_ahead"] == 7]["real"]).abs().mean()
        self.assertAlmostEqual(gap7, off["gap_day7_DA"], delta=1)


if __name__ == "__main__":
    unittest.main()
