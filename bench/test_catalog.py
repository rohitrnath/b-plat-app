import unittest, math
from catalog import *


class CatalogueTests(unittest.TestCase):
    def test_sources(self):
        self.assertEqual(len(DATA), len({r["id"] for r in DATA}))
        for r in DATA:
            self.assertTrue(r["source"].startswith("https://"))
            for k, v in r.items():
                if v is not None and k.endswith(("_mm", "_ml")):
                    self.assertTrue(math.isfinite(v) and v > 0)

    def test_rim(self):
        self.assertEqual(
            {r["capacity_ml"] for r in search("Paper takeaway bowl", rim=148)},
            {600, 750, 1000, 1250},
        )

    def test_height(self):
        self.assertEqual(
            [
                r["capacity_ml"]
                for r in search("Paper takeaway bowl", rim=148, height=63)
            ],
            [750],
        )

    def test_cup(self):
        self.assertGreater(len(search("Paper cup", rim=90)), 3)
        self.assertEqual(estimate("V028", volume=0.5)["occupied_ml"], 125)
        self.assertLess(estimate("V028", height=0.5)["occupied_ml"], 125)

    def test_bad(self):
        for x in [-1, 1.1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                estimate("V028", volume=x)
        for row in DATA:
            if row["capacity_ml"] is None or row["compartments"] > 1:
                with self.assertRaises(ValueError):
                    estimate(row["id"], volume=0.5)

    def test_no_grams(self):
        self.assertIsNone(estimate("V007", volume=0.5)["grams"])
        self.assertEqual(estimate("V007", volume=0.5, density=0.9)["grams"], 90)
        with self.assertRaises(ValueError):
            estimate("V007", height=0.5)


if __name__ == "__main__":
    unittest.main()
