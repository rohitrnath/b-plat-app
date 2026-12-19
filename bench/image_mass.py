"""Only use grams and areas. The ambiguous ECUST volume unit is never consumed."""

import numpy as np, pandas as pd, json
from calibrate import load, labels, vocab, names, report
from pathlib import Path


def stats(t):
    for method in ["median_g", "area_g", "scaled_g"]:
        diff = abs(t[method] - t.truth_g)
        print(
            method, len(t), int((diff <= 0.25 * t.truth_g).sum()), round(diff.mean(), 2)
        )


def ecust():
    p = pd.read_csv("ecust/portions.csv", usecols=["sheet", "id", "type", "weight_g"])
    p = p[~p.id.duplicated(False)].set_index("id")
    a = pd.read_csv("ecust/annotations.csv")
    a["box"] = (a.xmax - a.xmin) * (a.ymax - a.ymin)
    a["diam"] = np.maximum(a.xmax - a.xmin, a.ymax - a.ymin)
    z = (
        a[a.name != "coin"]
        .merge(a[a.name == "coin"][["file", "diam"]], on="file", suffixes=("", "_coin"))
        .join(p, on="object_id")
    )
    z = z[(z.name == z.type) & (z.box > 0) & (z.diam_coin > 0)].copy()
    z["area"] = z.box * (2.5 / z.diam_coin) ** 2
    for angle in ["T", "S"]:
        # One independently scored view per object for each angle.
        s = (
            z[z.file.str.contains(angle + r"\(")]
            .sort_values("file")
            .drop_duplicates("object_id")
        )
        results = []
        for r in s.itertuples():
            train = s[(s.name == r.name) & (s.object_id != r.object_id)]
            if not len(train):
                continue

            def estimate(b):
                return np.median(train.weight_g / train.area**b) * r.area**b

            results.append(
                dict(
                    file=r.file,
                    food=r.name,
                    object=r.object_id,
                    truth_g=r.weight_g,
                    box_cm2=r.area,
                    n_ref=len(train),
                    median_g=estimate(0),
                    area_g=estimate(1),
                    scaled_g=estimate(1.5),
                )
            )
        t = pd.DataFrame(results)
        print(angle, "N types", t.food.nunique(), "excluded", len(p) - len(t))
        stats(t)
        t.to_csv("ecust_" + angle + ".csv", index=False, float_format="%.5f")


def build():
    d = labels()
    train = {**load("train"), **load("trainextra")}
    test = load("test")
    assert not set(train) & set(test)
    data = []
    for i, (_, r) in train.items():
        a, y = d[i]
        if len(a) != 1 or not r["usable"]:
            continue
        food = next(iter(a))
        if food not in vocab:
            continue
        # Area in percentage points of the same overhead frame, not physical cm2.
        area = 100 * r["coverage"] * r["area"] / 43200
        data.append(
            dict(
                id=i,
                key=food,
                food=names[vocab.index(food)],
                area_pct=area,
                weight_g=y[0],
                g_per_pct=y[0] / area,
            )
        )
    t = pd.DataFrame(data)
    t.to_csv("area_train.csv", index=False)
    bank = t.groupby("key").agg(
        food=("food", "first"),
        n=("id", "count"),
        median_g=("weight_g", "median"),
        g_per_pct=("g_per_pct", "median"),
        low=("g_per_pct", "min"),
        high=("g_per_pct", "max"),
    )
    bank.to_csv("area_profiles.csv")
    print("Training", len(t), len(bank))
    res = []
    preds = {m: {} for m in ["baseline", "median", "area", "blend"]}
    for i, (v, r) in test.items():
        k = vocab[v.argmax()]
        m = v.sum()
        good = bool(
            r["usable"]
            and m > 0
            and v.max() >= 0.8 * m
            and k in bank.index
            and bank.loc[k, "n"] >= 2
        )
        area = 100 * r["coverage"] * r["area"] / 43200 if r["usable"] else None
        g = area * bank.loc[k, "g_per_pct"] if good else m
        prior = bank.loc[k, "median_g"] if good else m
        for method, grams in zip(preds, [m, prior, g, 0.5 * (g + m)]):
            preds[method][i] = v * (grams / m) if m > 0 else v
        res.append(
            dict(
                id=i,
                predicted_label=names[v.argmax()] if m else "",
                matched=good,
                area_pct=area,
                truth_g=d[i][1][0],
                baseline_g=m,
                median_g=prior,
                area_g=g,
                blend_g=0.5 * (g + m),
            )
        )
    matched = [r["id"] for r in res if r["matched"]]
    pd.DataFrame(res).to_csv("area_test.csv", index=False)
    for method, p in preds.items():
        print(method, report(list(test), p, d))
        if matched:
            print("eligible only", report(matched, p, d))


if __name__ == "__main__":
    ecust()
    build()


def factors():
    out = []
    for angle in ["T", "S"]:
        t = pd.read_csv("ecust_" + angle + ".csv")
        for name, g in t.groupby("food"):
            density = g.truth_g / g.box_cm2
            out.append(
                dict(
                    food=name,
                    angle="overhead" if angle == "T" else "side",
                    objects=len(g),
                    median_g_per_box_cm2=density.median(),
                    q25=density.quantile(0.25),
                    q75=density.quantile(0.75),
                    median_truth_g=g.truth_g.median(),
                    area_pass25=int((abs(g.area_g / g.truth_g - 1) <= 0.25).sum()),
                    median_pass25=int((abs(g.median_g / g.truth_g - 1) <= 0.25).sum()),
                    area_MAE_g=abs(g.area_g - g.truth_g).mean(),
                    median_MAE_g=abs(g.median_g - g.truth_g).mean(),
                    source="https://huggingface.co/datasets/ai5labsOfficial/ecustfd",
                )
            )
    pd.DataFrame(out).to_csv(
        "Image-weight-factors.csv", index=False, float_format="%.5f"
    )


if __name__ == "__main__":
    factors()
