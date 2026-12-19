import unittest
from auto import *
from nutrition import enrich, totals
from PIL import ImageDraw


class Cases(unittest.TestCase):
    def test_separated(self):
        for n in [2, 3, 4, 5, 6, 8]:
            w = 100 * n if n < 4 else 100 * ((n + 1) // 2)
            h = 100 if n < 4 else 200
            a = Image.new("RGB", (w, h), "black")
            for i in range(n):
                x, y = i * 100 % w, i * 100 // w * 100
                ImageDraw.Draw(a).ellipse(
                    [x + 10, y + 10, x + 90, y + 90], fill="white"
                )
            self.assertEqual(len(repeated(a)), n)
            self.assertEqual(len(repeated(ImageOps.invert(a))), n)

    def test_blank(self):
        self.assertFalse(repeated(Image.new("RGB", (240, 240), "white")))
        self.assertIsNone(select({"boxes": []}, Image.new("RGB", (320, 240))))

    def test_separate_dishes(self):
        self.assertIsNone(
            select(
                {
                    "boxes": [
                        dict(box=[x, 0.25, x + 0.2, 0.55], score=0.8)
                        for x in (0.1, 0.7)
                    ]
                },
                Image.new("RGB", (640, 480)),
            )
        )

    def test_units(self):
        a = enrich(
            dict(count=6, piece="steamed dumpling", unit_g=25, final=[0] * len(names))
        )
        self.assertEqual(a[0]["grams"], 150)
        self.assertEqual(totals(a)["kcal"][0], 169.5)


if __name__ == "__main__":
    unittest.main()
