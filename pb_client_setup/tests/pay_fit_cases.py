"""From this directory run python3 -m unittest pay_fit_cases."""
import json
import random
from itertools import count
from unittest.mock import patch
import unittest
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, ROUND_UP
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

spec = spec_from_file_location("pay_fit", Path(__file__).resolve().parents[1] / "models/pay_fit.py")
pay_fit = module_from_spec(spec)
spec.loader.exec_module(pay_fit)
# Advance on each budget check, independent of processor load. The scheme
# tests share this clock because they pass absolute deadlines to the fitter.
_ticks = count()
pay_fit.monotonic = lambda: next(_ticks) / 10_000_000
suggest_rule = pay_fit.suggest_rule


def rounded(value, unit, mode):
    direction = {"nearest": ROUND_HALF_UP, "up": ROUND_UP, "down": ROUND_DOWN}[mode]
    return int((Decimal(str(value)) / unit).quantize(Decimal("1"), rounding=direction)) * unit


def noisy(function):
    # Three months, twenty observations per month. A different bad row
    # in each, including the first row of the first month.
    rows = []
    for i in range(60):
        x = 1337 * (i + 1)
        y = function(x) if i not in (0, 31, 59) else 987654
        rows.append({"month": 1 + i // 20, "values": {"B": x, "Y": y}})
    return rows


class PayFitCases(unittest.TestCase):
    def match(self, rows, kind, **options):
        original = json.dumps(rows)
        answer = suggest_rule(rows, "Y", labels={"B": "Basic pay"}, **options)
        self.assertEqual(json.dumps(rows), original)
        self.assertEqual(answer["problems"], [])
        self.assertEqual(json.loads(json.dumps(answer, allow_nan=False)), answer)
        result = answer["suggestion"]
        self.assertIsNotNone(result)
        self.assertEqual(result["kind"], kind)
        self.assertEqual((result["matched"], result["total"], result["unmatched"], result["months"]),
                         (57, 60, 3, 3))
        self.assertIn("57 of 60", result["description"])
        self.assertIn("3 months", result["description"])
        return result

    def test_constant_before_equal(self):
        rows = noisy(lambda x: 45)
        for row in rows:
            row["values"]["A"] = 45
        self.assertEqual(self.match(rows, "constant")["value"], 45)

    def test_equal_before_rate(self):
        rows = noisy(lambda x: x)
        self.assertEqual(self.match(rows, "equal")["columns"], ["B"])

    def test_rate(self):
        rule = self.match(noisy(lambda x: 0.08 * x), "rate")
        self.assertEqual(rule["rate"], 0.08)
        self.assertIn("8% of Basic pay", rule["description"])
        self.assertIsNone(rule["rounding"])

    def test_cap(self):
        rule = self.match(noisy(lambda x: 0.08 * min(x, 36000)), "cap")
        self.assertEqual((rule["rate"], rule["cap"]), (0.08, 36000))
        self.assertIn("36,000", rule["description"])

    def test_floor(self):
        rule = self.match(noisy(lambda x: 0.08 * max(0, x - 23000)), "floor")
        self.assertEqual((rule["rate"], rule["floor"]), (0.08, 23000))

    def test_signed_sums(self):
        for signs in ([1, 1], [-1, 1], [1, 1, -1], [1, -1, 1, -1]):
            with self.subTest(signs=signs):
                rng = random.Random(810)
                rows = noisy(lambda x: x)
                keys = list("BCDE")[:len(signs)]
                for i, row in enumerate(rows):
                    v = row["values"]
                    for key in keys[1:]:
                        v[key] = rng.randrange(500, 20000)
                    if i not in (0, 31, 59):
                        v["Y"] = sum(v[k] * s for k, s in zip(keys, signs))
                rule = self.match(rows, "sum")
                self.assertEqual((rule["columns"], rule["signs"]), (keys, signs))

    def test_rounding_all_units_and_directions(self):
        for unit in (1, 10, 100, 1000):
            for mode in ("nearest", "up", "down"):
                with self.subTest(unit=unit, mode=mode):
                    rows = noisy(lambda x: rounded(0.08*x, unit, mode))
                    result = self.match(rows, "rate", number_format="integer")
                    self.assertEqual(result["rounding"], {"mode": mode, "unit": unit})
                    self.assertEqual(result["rate"], 0.08)

    def test_rounded_caps_and_floors(self):
        for kind, base in (("cap", lambda x: min(x, 36000)), ("floor", lambda x: max(0, x - 23000))):
            for unit in (1, 10, 100, 1000):
                for mode in ("nearest", "up", "down"):
                    with self.subTest(kind=kind, mode=mode, unit=unit):
                        rows = noisy(lambda x: rounded(0.08 * base(x), unit, mode))
                        rule = self.match(rows, kind, number_format="integer")
                        self.assertEqual(rule["rounding"]["unit"], unit)

    def test_rounded_equal_and_negative_amounts(self):
        rows = noisy(lambda x: rounded(-x, 100, "up"))
        for row in rows:
            row["values"]["B"] *= -1
        result = self.match(rows, "equal")
        self.assertEqual(result["rounding"], dict(mode="up", unit=100))

    def test_rounded_sum(self):
        rows = noisy(lambda x: x)
        for i, row in enumerate(rows):
            v = row["values"]
            v["C"] = 115 * (i % 7)
            if i not in (0, 31, 59):
                v["Y"] = rounded(v["B"] - v["C"], 100, "nearest")
        result = self.match(rows, "sum")
        self.assertEqual(result["rounding"], dict(mode="nearest", unit=100))

    def test_random_and_too_many_errors(self):
        rng = random.Random(2019)
        result = suggest_rule([{"A": rng.random()*1e6, "B": rng.random()*1e6,
                                "Y": rng.random()*1e6} for _ in range(180)], "Y")
        self.assertEqual(result, {"suggestion": None, "problems": []})
        rows = noisy(lambda x: 0.08*x)
        rows[4]["values"].pop("B")
        self.assertIsNone(suggest_rule(rows, "Y")["suggestion"])
        rows[4]["values"]["Y"] = None
        self.assertIsNone(suggest_rule(rows, "Y")["suggestion"])

    def test_full_verification_and_column_restriction(self):
        rows = [{"B": i*1500, "Y": i*1500} for i in range(1000)]
        for row in rows[100:151]:
            row["Y"] = -999999
        self.assertIsNone(suggest_rule(rows, "Y")["suggestion"])
        rows[100]["Y"] = rows[100]["B"]
        self.assertEqual(suggest_rule(rows, "Y")["suggestion"]["matched"], 950)
        self.assertIsNone(suggest_rule(rows, "Y", columns=["Y"])["suggestion"])

    def test_regular_exceptions_do_not_determine_the_sample(self):
        rows = [{"B": 1000*i, "Y": 80*i if i % 20 else -100} for i in range(1900)]
        result = suggest_rule(rows, "Y")["suggestion"]
        self.assertEqual((result["kind"], result["matched"]), ("rate", 1805))

    def test_reader_values_feed_the_matcher(self):
        root = Path(__file__).resolve().parents[2]
        reader_spec = spec_from_file_location("reader", root / "pb_client_setup/models/pay_reader.py")
        reader = module_from_spec(reader_spec)
        reader_spec.loader.exec_module(reader)
        sample_spec = spec_from_file_location("samples", root / "docs/handovers/clientsetup/make_pay_samples.py")
        samples = module_from_spec(sample_spec)
        sample_spec.loader.exec_module(samples)
        reading = reader.read_pay_file(*samples.make_sample("formulas"))
        result = suggest_rule(reading["rows"], "F", columns=["B"])["suggestion"]
        self.assertEqual((result["kind"], result["matched"], result["cap"]), ("cap", 10, 36000))

    def test_format_tolerances(self):
        for fmt, limit in (("currency", 1), ("percentage", 0.0001), ("integer", 0), ("other", 0.5)):
            with self.subTest(fmt=fmt):
                # Vary the base across 40 observations so the small-amount
                # guard and the ten-row minimum do not mask the format limit.
                self.assertEqual(pay_fit._default_tolerance(fmt), limit)
                rows = [{"B": i*100, "Y": i*100 + (-1)**i*limit*0.99999} for i in range(1, 41)]
                self.assertIsNotNone(suggest_rule(rows, "Y", number_format=fmt)["suggestion"])
                rows = [{"B": i*100, "Y": i*100 + (-1)**i*(limit+0.01)} for i in range(1, 41)]
                self.assertIsNone(suggest_rule(rows, "Y", number_format=fmt)["suggestion"])

    def test_bad_inputs_are_safe(self):
        for bad in ([], None, [None], [{"Y": float("nan")}], [{"Y": "private"}],
                    [{"values": None}], [{"Y": 1}]*30001, [dict.fromkeys(map(str, range(302)), 1)]):
            result = suggest_rule(bad, "Y")
            self.assertIsNone(result["suggestion"])
            self.assertTrue(result["problems"])
            self.assertNotIn("private", str(result))


class ReviewCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[2] / "docs/handovers/clientsetup/make_pay_samples.py"
        source = spec_from_file_location("samples", path)
        samples = module_from_spec(source)
        source.loader.exec_module(samples)
        cls.sample = staticmethod(samples.make_fit_sample)

    def test_b15_best_rate_for_cents(self):
        for rate in (0.0275, 0.0825):
            result = suggest_rule(self.sample("cents:"+str(rate)), "Y")["suggestion"]
            self.assertEqual(result["rate"], rate)
            self.assertEqual(result["rounding"]["unit"], 0.01)

    def test_b16_hours_and_small_rates(self):
        for case in ("hours", "small"):
            self.assertIsNone(suggest_rule(self.sample(case), "Y")["suggestion"])

    def test_b17_sparse_advance(self):
        self.assertIsNone(suggest_rule(self.sample("advance", 100), "Y")["suggestion"])

    def test_b18_observations_and_both_sides(self):
        for case, n in (("few", 1), ("few", 5), ("few", 9), ("repeat", 30)):
            r = suggest_rule(self.sample(case, n), "Y")
            self.assertIsNone(r["suggestion"])
            self.assertIn("10", " ".join(r["problems"]))
        self.assertIsNone(suggest_rule(self.sample("few_sides", 20), "Y")["suggestion"])

    def test_b19_budget_and_duplicate_inputs(self):
        for case in ("duplicate", "mostly_zero"):
            rows = self.sample(case, 5000)
            with patch.object(pay_fit, "monotonic", count().__next__):
                result = suggest_rule(rows, "Y", seconds=0.01)
            self.assertEqual(result["status"], "not searched: out of time")
            self.assertIsNone(result["suggestion"])
            self.assertTrue(result["problems"])
        self.assertEqual(suggest_rule(rows, "Y", deadline=0)["status"], "not searched: out of time")
        batch = pay_fit.suggest_rules(rows, ["Y", "C2"], seconds=0)
        self.assertTrue(all(r["status"] == "not searched: out of time" for r in batch.values()))
        self.assertIsNone(suggest_rule(self.sample("duplicate", 5000), "Y", seconds=2)["suggestion"])

    def test_b20_blanks_closest_and_small_rate(self):
        rule = suggest_rule(self.sample("blanks"), "Y")["suggestion"]
        self.assertEqual((rule["kind"], rule["signs"]), ("sum", [1, 1, -1]))
        self.assertEqual(suggest_rule(self.sample("near"), "Y")["suggestion"]["columns"], ["B"])
        self.assertEqual(suggest_rule(self.sample("small_rate"), "Y")["suggestion"]["rate"], 1.002)

    def test_zero_and_negative_rates(self):
        self.assertEqual(suggest_rule(self.sample("zero"), "Y")["suggestion"]["value"], 0)
        self.assertEqual(suggest_rule(self.sample("negative"), "Y")["suggestion"]["rate"], -0.08)

    def test_m10_short_rates_and_rounding_with_noise(self):
        for rate in (0.08, 0.015, 0.01, 0.105, 0.175):
            for digits in (0, 2):
                for seed in range(4):
                    with self.subTest(rate=rate, digits=digits, seed=seed):
                        rows = self.sample(f"round_money:{rate}:{digits}:{seed}", 100)
                        r = suggest_rule(rows, "Y")["suggestion"]
                        self.assertEqual(r["rate"], rate)
                        self.assertEqual(r["rounding"], dict(mode="nearest", unit=10**-digits))
                        self.assertEqual(r["matched"], 96)

    def test_m11_one_offs_and_few_distinct_patterns(self):
        for case in ("one_off", "grades"):
            self.assertIsNone(suggest_rule(self.sample(case, 100), "Y")["suggestion"])

    def test_prefer_explanation_of_rare_bonus(self):
        r = suggest_rule(self.sample("rare_bonus", 100), "Y")["suggestion"]
        self.assertEqual((r["kind"], r["matched"]), ("sum", 100))

    def test_rate_words_and_same_inputs(self):
        self.assertIn("35,000 for each 1 of D", suggest_rule(self.sample("per_day"), "Y")["suggestion"]["description"])
        r = suggest_rule(self.sample("same_sources"), "Y")
        self.assertTrue(any("B" in w and "Salary" in w for w in r["warnings"]))

    def test_fair_time_shares(self):
        from unittest.mock import patch
        with patch.object(pay_fit, "suggest_rule", return_value={}) as single:
            pay_fit.suggest_rules(self.sample("same_sources"), ["B", "Salary", "Y"], seconds=3)
        shares = [c.kwargs["seconds"] for c in single.call_args_list]
        self.assertEqual(len(shares), 3)
        self.assertAlmostEqual(shares[0], 1, places=2)
        self.assertGreaterEqual(shares[-1], shares[0])

    def test_no_false_suggestions_for_other_calculations(self):
        for case in ("minimum", "bands", "pay_days", "two_bases"):
            self.assertIsNone(suggest_rule(self.sample(case, 100), "Y")["suggestion"])

    def test_third_exact_days_need_six_values_and_thirty_matches(self):
        rows = self.sample("six_days", 400)
        rule = suggest_rule(rows, "Y")["suggestion"]
        self.assertEqual((rule["rate"], rule["matched"]), (35000, 400))
        self.assertIsNone(suggest_rule(rows[:29], "Y")["suggestion"])
        self.assertIsNone(suggest_rule([r for r in rows if r["D"] != 23], "Y")["suggestion"])
        self.assertIsNone(suggest_rule([dict(r, Y=r["Y"]+.3) for r in rows], "Y")["suggestion"])

    def test_third_round_threshold_preserves_the_fit(self):
        for n in (30, 40):
            rule = suggest_rule(self.sample("round_floor", n), "Y")["suggestion"]
            self.assertEqual((rule["floor"], rule["rate"], rule["matched"]), (11000000, .05, n))
            self.assertEqual(rule["rounding"], {"mode": "nearest", "unit": 1})

    def test_third_top_band_exceptions(self):
        rule = suggest_rule(self.sample("top_band", 400), "Y")["suggestion"]
        self.assertEqual(rule["matched"], 388)
        self.assertIn("does not fit 12 people, all above 50,000,000", rule["description"])

    def test_third_batch_and_full_confirmation(self):
        from unittest.mock import patch
        for case in ("dense", "mostly_zero", "duplicate"):
            rows = self.sample(case, 5000)
            with self.subTest(case=case), patch.object(pay_fit, "_search", wraps=pay_fit._search) as search:
                batch = pay_fit.suggest_rules(rows, rows[0], seconds=30)
                self.assertEqual(len(batch), 60)
                self.assertEqual(search.call_count, 60)
                self.assertTrue(all(len(c.args[0]) <= 400 for c in search.call_args_list))
                self.assertFalse([k for k,v in batch.items() if "status" in v or v["problems"]])
                if case == "dense":
                    self.assertEqual(batch["Pay"]["suggestion"]["matched"], 5000)
                    self.assertEqual(batch["Y"]["suggestion"]["matched"], 4850)
                else:
                    self.assertIsNone(batch["Y"]["suggestion"])

    def test_fourth_retry_only_expired_columns_within_same_budget(self):
        from unittest.mock import patch
        rows = self.sample("retry", 100)
        actual = pay_fit.suggest_rule
        attempts = []

        def slow_first(rows, key, **kwargs):
            attempts.append((key, kwargs["seconds"], kwargs["deadline"]))
            if len(attempts)==1:
                return pay_fit._timeout()
            return actual(rows, key, **kwargs)

        with patch.object(pay_fit, "suggest_rule", slow_first):
            result = pay_fit.suggest_rules(rows, ["Tax","Bonus","Net"], seconds=3)
        self.assertEqual([k for k,_,_ in attempts], ["Tax","Bonus","Net","Tax"])
        self.assertGreater(attempts[-1][1], attempts[0][1])
        self.assertEqual(len({deadline for _,_,deadline in attempts}), 1)
        self.assertEqual(result["Tax"]["suggestion"]["matched"], 100)
