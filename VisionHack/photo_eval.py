"""Visual development labels for mains only. No gram or calorie reference supplied."""

import json, sys
from pathlib import Path

LABELS = {
    "img_20261218_210305.JPG": ("noodles", 1, [0.40, 0.40, 0.75, 0.84]),
    "img_20261218_210131.JPG": ("dumplings", 6, [0.405, 0.52, 0.645, 0.74]),
}


def iou(a, b):
    def area(x):
        return max(0, x[2] - x[0]) * max(0, x[3] - x[1])

    s = area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    return s / (area(a) + area(b) - s)


def score(rows, labels=LABELS):
    for file, (name, count, box) in labels.items():
        r = rows.get(file, {})
        overlap = round(iou(r.get("box", [0] * 4), box), 3)
        print(
            file,
            "major: family",
            r.get("family") == name,
            "count",
            r.get("count") == count,
            "IoU",
            overlap,
            "location",
            overlap >= 0.5,
        )
        for key, tol in [("grams", 0.25), ("kcal", 0.2)]:
            truth = r.get("reference", {}).get(key)
            print(
                key,
                (
                    "unmeasured"
                    if not truth
                    else bool(r.get(key)) and abs(r[key] / truth - 1) <= tol
                ),
            )
        if r.get("saved"):
            raise ValueError("blocker: unverified write")


if __name__ == "__main__":
    score(json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else {})
