"""Ingredient micro scores. Any missing output is a failure. Compare against full truth."""

import json, csv, numpy as np
from pathlib import Path

cfg = json.loads(Path("config.json").read_text())
vocab = cfg["vocab"]
names = [cfg["names"][i] for i in vocab]
mu = np.array(cfg["mean_gram"])
dens = np.array(cfg["density"])


def labels():
    data = {}
    for n in (1, 2):
        for r in csv.reader(open(f"dish_metadata_cafe{n}.csv")):
            a = {}
            for i in range(6, len(r) - 2, 7):
                if float(r[i + 2]) > 0:
                    a[r[i]] = a.get(r[i], 0) + float(r[i + 2])
            data[r[0]] = (a, np.array(list(map(float, [r[2], r[1], *r[3:6]]))))
    return data


def score(ids, pred, data):
    hits = n = m = ok = present = 0
    errs = []
    passes = []
    mae = []
    complete = 0
    for i in ids:
        a, y = data[i]
        g = pred.get(i, np.zeros(len(vocab)))
        assert np.isfinite(g).all() and min(g) >= 0
        items = {vocab[j]: g[j] for j in np.where(g > 0)[0]}
        hits += len(set(items) & set(a))
        n += len(items)
        m += len(a)
        ok += sum(abs(items.get(k, 0) / v - 1) <= 0.25 for k, v in a.items())
        present += bool(items)
        est = np.r_[g.sum(), g @ dens]
        d = abs(est - y)
        good = (y > 0) & (d <= y * [0.25, 0.20, 0.25, 0.25, 0.25])
        complete += bool(good[0] and good[1])
        passes.append(good)
        mae.append(d)
    return dict(
        N=len(ids),
        outputs=present,
        TP=hits,
        predicted=n,
        actual=m,
        P=round(hits / max(1, n), 4),
        R=round(hits / m, 4),
        F1=round(2 * hits / (n + m), 4),
        item25=int(ok),
        both=complete,
        **dict(
            zip(
                ("mass25", "kcal20", "fat25", "carb25", "protein25"),
                map(int, np.sum(passes, axis=0)),
            )
        ),
        massMAE=round(float(np.mean(mae, axis=0)[0]), 2),
        kcalMAE=round(float(np.mean(mae, axis=0)[1]), 2),
    )


if __name__ == "__main__":
    ids = Path("train.txt").read_text().split()
    print(score(ids, {}, labels()))
