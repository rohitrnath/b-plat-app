import unittest
from nutrition import *


class Nine(unittest.TestCase):
    def test_units(self):
        x = profile("steamed dumpling")
        self.assertEqual(len(x["per100"]), 9)
        self.assertEqual(totals([dict(grams=150, **x)])["sodium_mg"], [552, 552])

    def test_unknown(self):
        self.assertIsNone(totals([]))
        p = profile("unknown")
        self.assertEqual(len(p["missing"]), 9)
        self.assertTrue(all(0 <= a <= b for a, b in p["per100"]))

    def test_model(self):
        for j, n in enumerate(names):
            d = profile(n, True)["per100"]
            np.testing.assert_allclose(
                [a for a, b in d[:4]], dens[j, [0, 3, 2, 1]] * 100, atol=0.0001
            )
            self.assertTrue(all(0 <= a <= b for a, b in d))

    def test_review(self):
        v = enrich(
            dict(
                final=[0] * len(names),
                review=[dict(name="steamed dumplings", grams=150)],
            )
        )
        self.assertTrue(v[0]["tentative"])
        self.assertEqual(totals(v)["kcal"], [169.5, 169.5])


if __name__ == "__main__":
    unittest.main()
