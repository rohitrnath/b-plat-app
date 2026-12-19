from geometry_eval import *


def features(v, r, method):
    a = v.sum()
    if a <= 0 or not r["usable"]:
        return None
    base = [
        np.log(a / 140),
        np.log((v @ dens[:, 0] + 1) / (a + 1)),
        np.log1p((v > 0).sum()),
    ]
    geo = [
        np.log(r["coverage"]),
        np.log(0.02 + r["mask_fraction"]),
        np.log(0.02 + r["color_fraction"]),
        np.log(r["area"] / 18000),
        float(r["form"] == "round"),
    ]
    return {
        "Mass control": base,
        "Geometry alone": geo,
        "Combined": base + geo,
        "Area only": [geo[0]],
        "No rim": base + [np.log(0.01 + r["coverage"] * r["area"] / 43200)],
    }[method]


def load(s):
    a = rows(s + "_geo")
    r = rows(s + "_rim")
    assert set(a) == set(r)
    return {
        i: (np.array(z["full"][1]) * (np.array(z["full"][0]) >= 0.85), r[i])
        for i, z in a.items()
    }


def train(items, d, method):
    x = []
    y = []
    for i, (v, r) in items.items():
        f = features(v, r, method)
        if f is None:
            continue
        x.append(f)
        y.append(np.log(d[i][1][0]))
    x = np.array(x)
    avg = x.mean(0)
    sd = x.std(0).clip(0.05)
    X = (x - avg) / sd
    w = np.linalg.solve(X.T @ X + 5 * np.eye(X.shape[1]), X.T @ (y - np.mean(y)))
    return dict(
        method=method,
        avg=avg.tolist(),
        sd=sd.tolist(),
        w=w.tolist(),
        intercept=np.mean(y),
        n=len(y),
    )


def apply(v, r, fit):
    f = features(v, r, fit["method"])
    if f is None:
        return v
    mass = np.exp((np.array(f) - fit["avg"]) / fit["sd"] @ fit["w"] + fit["intercept"])
    return v * np.clip(mass / v.sum(), 0.25, 4)


def run(training, tests):
    d = labels()
    models = [
        train(training, d, m)
        for m in ["Mass control", "Geometry alone", "Combined", "Area only", "No rim"]
    ]
    for s in tests:
        items = load(s)
        ids = list(items)
        assert not set(training) & set(ids)
        base = {i: v for i, (v, r) in items.items()}
        stats = {"V2": report(ids, base, d)}
        pred = {"V2": base}
        for model in models:
            method = model["method"]
            pred[method] = {i: apply(v, r, model) for i, (v, r) in items.items()}
            stats[method] = report(ids, pred[method], d)
        print(
            s,
            len(training),
            models[0]["n"],
            sum(r["usable"] for v, r in items.values()),
            sum(r["usable"] and v.sum() > 0 for v, r in items.values()),
        )
        for k, v in stats.items():
            print(k, *v.values())
        with open(s + "_portions.csv", "w") as f:
            out = csv.writer(f)
            out.writerow(
                [
                    "id",
                    "method",
                    "shape",
                    "rim_score",
                    "coverage",
                    "applied",
                    "ref_g",
                    "ref_kcal",
                    "pred_g",
                    "pred_kcal",
                    "mass_pass",
                    "kcal_pass",
                ]
            )
            for i, (v, r) in items.items():
                for k, p in pred.items():
                    g = p[i].sum()
                    cal = p[i] @ dens[:, 0]
                    w, c = d[i][1][:2]
                    out.writerow(
                        [
                            i,
                            k,
                            r.get("form"),
                            r.get("rim_score"),
                            r.get("coverage"),
                            g != v.sum(),
                            w,
                            c,
                            g,
                            cal,
                            abs(g - w) <= 0.25 * w,
                            abs(cal - c) <= 0.2 * c,
                        ]
                    )
        Path(s + "_scores.json").write_text(json.dumps(stats, indent=2))
    return models


if __name__ == "__main__":
    import sys

    if "pilot" in sys.argv:
        run(load("train"), ["test"])
    else:
        fits = run({**load("train"), **load("trainextra")}, ["test", "testextra"])
        sidefits = run(load("oblique"), ["side"])
        Path("fits.json").write_text(
            json.dumps(dict(overhead=fits, oblique=sidefits), indent=2)
        )
