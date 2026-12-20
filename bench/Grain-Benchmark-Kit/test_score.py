"""Synthetic timings used only to verify the scoring rules."""
import copy
import unittest
from score import CONTRACT, score

SMALL = copy.deepcopy(CONTRACT)
SMALL["timing"]["bootstrap_replicates"] = 500


def rows():
    return [dict(case=s["id"], pair=str(i), order="GF" if i % 2 == 0 else "FG",
                 cycles="5", grain_ns="44000000", fn2_ns="40000000")
            for s in SMALL["cases"] for i in range(30)]


class Scorer(unittest.TestCase):
    def test_limit_and_units(self):
        report = score(rows(), SMALL)
        self.assertTrue(report["all_timings_within"])
        self.assertAlmostEqual(report["cases"][0]["grain_median_ns_per_sample"], 44e6/(5*3*512*512))

    def test_over(self):
        data = rows()
        for r in data[:30]:
            r["grain_ns"] = "50000000"
        self.assertEqual(score(data, SMALL)["cases"][0]["timing"], "over")

    def test_uncertain(self):
        data = rows()
        for r in data[:15]:
            r["grain_ns"] = "45000000"
        self.assertEqual(score(data, SMALL)["cases"][0]["timing"], "uncertain")

    def test_tail(self):
        data = rows()
        data[2]["grain_ns"] = data[4]["grain_ns"] = "62000000"
        self.assertEqual(score(data, SMALL)["cases"][0]["timing"], "tail-over")

    def test_missing(self):
        self.assertEqual(score(rows()[1:], SMALL)["cases"][0]["timing"], "missing")

    def test_invalid(self):
        for attr, val in [("case","Q"),("pair","2"),("order","FG"),("cycles","4"),
                          ("fn2_ns","40"),("grain_ns","nan")]:
            data = rows()
            data[0][attr] = val
            with self.subTest(attr=attr), self.assertRaises(ValueError):
                score(data, SMALL)


if __name__ == "__main__":
    unittest.main()
