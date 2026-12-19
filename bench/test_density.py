import unittest, math
from density import *


class DensityTests(unittest.TestCase):
    def test_meals(self):
        for k, g in [
            ("US27243100", 196),
            ("US58160000", 172),
            ("US41311020", 248),
            ("US58136160", 200),
        ]:
            self.assertAlmostEqual(calc(k, ml=240)["grams"], g)

    def test_india(self):
        x = calc("ASC167", container="V007", volume=0.5)
        self.assertAlmostEqual(x["grams"], 103.333, places=2)
        self.assertAlmostEqual(x["nutrients"]["kcal"], 100.15, places=1)
        self.assertEqual(x["decision"], "review")

    def test_taper(self):
        self.assertAlmostEqual(
            calc("ASC001", container="V028", height=0.5)["grams"], 101.07, places=2
        )

    def test_missing(self):
        for k in ["ASC021", "ASC022", "not a food", "BFP005"]:
            with self.assertRaises(ValueError):
                calc(k, ml=100)

    def test_local(self):
        self.assertAlmostEqual(calc("ASC021", ml=100, sample=(210, 200))["grams"], 105)

    def test_invalid(self):
        for n in [0, -1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                calc("ASC167", ml=n)
            with self.assertRaises(ValueError):
                calc("ASC167", ml=100, sample=(n, 200))
        with self.assertRaises(ValueError):
            calc("ASC167", ml=100, container="V007", volume=0.5)
        with self.assertRaises(ValueError):
            calc("ASC167", container="V007", height=0.5)

    def test_units(self):
        self.assertEqual(len(rows), len(foods))
        for r in rows:
            self.assertTrue(r["source"].startswith("https://"))
            self.assertTrue(0 < float(r["g_per_ml"]) < 3)
            if r["basis"] == "USDA portion":
                self.assertAlmostEqual(
                    calc(r["code"], ml=float(r["ref_ml"]))["grams"],
                    float(r["ref_g"]),
                    places=2,
                )

    def test_compare(self):
        self.assertEqual(calc("ASC113", ml=200)["grams"], 146)
        self.assertEqual(calc("US56205008", ml=240)["grams"], 158)
        self.assertIsNone(calc("FAO-coffee", ml=100)["nutrients"])


if __name__ == "__main__":
    unittest.main()
