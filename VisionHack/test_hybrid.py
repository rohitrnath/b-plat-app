import unittest
from hybrid import family, scenario
from photo_eval import iou
from region import locate


class Tests(unittest.TestCase):
    def test_dumplings(self):
        self.assertEqual(scenario("US58112510", 6)["grams"], 150)
        self.assertEqual(scenario("US58112510", 6)["kcal"], 169.5)

    def test_noodles(self):
        self.assertEqual(scenario("US58136110", 2)["grams"], 400)
        self.assertEqual(scenario("US58136110", 2)["kcal"], 484)

    def test_unsupported(self):
        self.assertEqual(family("mochi"), "unknown")
        self.assertIsNone(locate([]))

    def test_reject(self):
        for value in [0, -1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                scenario("US58112510", value)

    def test_box(self):
        self.assertEqual(iou([0.2, 0.3, 0.7, 0.8], [0.2, 0.3, 0.7, 0.8]), 1)


if __name__ == "__main__":
    unittest.main()
