from compare import readset
from score import *
import pandas as pd

# Only broad categories directly represented by the classifier vocabulary.
coarse = {
    0: "bread tortilla",
    2: "rice",
    9: "eggs egg",
    10: "fish salmon tuna",
    11: "apple banana pear pears orange grapes pineapple kiwi watermelon strawberries blueberries raspberries berries mango mangos cantaloupe",
    12: "pasta",
    13: "salad",
    14: "soup",
}


def cat(name):
    return next(
        (
            k
            for k, v in coarse.items()
            if name in v.split() or name.endswith(" " + v.split()[0])
        ),
        None,
    )


def iou(a, b):
    def area(x):
        return max(0, x[2] - x[0]) * max(0, x[3] - x[1])

    s = area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    return s / (area(a) + area(b) - s)


def indian():
    raw = readset("indian")
    iq = json.loads(Path("iq.json").read_text())
    assert len(raw) == 48 and len(iq) == 24
    stats = {}
    det = {}
    details = []
    for i, r in raw.items():
        boxes = []
        for ln in Path("indian", i).with_suffix(".txt").read_text().splitlines():
            k, x, y, w, h = map(float, ln.split())
            boxes.append((int(k), [x - w / 2, y - h / 2, x + w / 2, y + h / 2]))
        target = set(k for k, _ in boxes)
        for t in [0.18, 0.25, 0.5]:
            left = list(boxes)
            tp = 0
            preds = [a for a in r["boxes"] if a["score"] >= t]
            for a in sorted(preds, key=lambda b: -b["score"]):
                ov, j = max(
                    ((iou(a["box"], b), j) for j, (_, b) in enumerate(left)),
                    default=(0, 0),
                )
                if ov >= 0.5:
                    tp += 1
                    left.pop(j)
            det.setdefault(t, []).append((tp, len(preds), len(boxes)))
        v = set(
            cat(names[j]) for j in np.flatnonzero(np.array(r["full"][0]) >= 0.85)
        ) - {None}
        s = set(cat(b["label"]) for b in r["masks"] if b["score"] >= 0.25) - {None}
        models = {"V2": v, "FoodSeg": s, "V2 + FoodSeg": s | v}
        if i in iq:
            q = set(iq[i]["labels"])
            models.update(
                {
                    "Qwen": q,
                    "Qwen + V2": q | v,
                    "Qwen + FoodSeg": q | s,
                    "All union": q | s | v,
                    "Two votes": (q & s) | (q & v) | (s & v),
                }
            )
        for name, guess in models.items():
            details.append(
                dict(file=i, method=name, true=sorted(target), pred=sorted(guess))
            )
            for subset in (
                ["all", "paired"]
                if i in iq and name in ("V2", "FoodSeg", "V2 + FoodSeg")
                else ["paired"] if i in iq else ["all"]
            ):
                stats.setdefault((subset, name), []).append(
                    (len(guess & target), len(guess), len(target))
                )
    rows = []
    for (scope, m), values in [
        *stats.items(),
        *((("boxes", str(t)), v) for t, v in det.items()),
    ]:
        tp, n, a = np.sum(values, axis=0)
        rows.append(
            dict(
                scope=scope,
                method=m,
                N=len(values),
                hits=tp,
                predicted=n,
                actual=a,
                P=tp / max(1, n),
                R=tp / a,
                F1=2 * tp / (n + a),
            )
        )
    pd.DataFrame(details).to_csv("indian-details.csv", index=False)
    df = pd.DataFrame(rows)
    df.to_csv("indian.csv", index=False, float_format="%.4f")
    print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    indian()
