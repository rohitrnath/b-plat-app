"""Weighted surface coverage using same-camera reference servings."""

from calibrate import *


def bank(train, d):
    # Require near-single-food calibration plates, labelled by reference food.
    refs = []
    for i, (_, r) in train.items():
        a, y = d[i]
        k = max(a, key=a.get)
        if k in vocab and a[k] >= 0.8 * y[0] and r["usable"] and r["coverage"] >= 0.04:
            refs.append(
                dict(
                    id=i,
                    key=k,
                    shape=r["form"],
                    area=r["area"],
                    fraction=r["coverage"],
                    grams=y[0],
                )
            )
    return refs


def match(v, r, refs):
    if not r["usable"] or not v.sum() or v.max() < 0.65 * v.sum():
        return []
    return [
        a
        for a in refs
        if a["shape"] == r["form"]
        and a["key"] == vocab[v.argmax()]
        and 0.75 < r["area"] / a["area"] < 1.33
    ]


def reference(v, r, refs):
    candidates = match(v, r, refs)
    if not candidates:
        return v, []
    masses = [a["grams"] * r["coverage"] / a["fraction"] for a in candidates]
    return v * np.clip(np.median(masses) / v.sum(), 0.25, 4), [
        a["id"] for a in candidates
    ]


if __name__ == "__main__":
    d = labels()
    for mode, train, splits in [
        ("overhead", {**load("train"), **load("trainextra")}, ["test", "testextra"]),
        ("oblique", load("oblique"), ["side"]),
    ]:
        refs = bank(train, d)
        Path(mode + "_standards.json").write_text(json.dumps(refs, indent=2))
        for split in splits:
            a = load(split)
            res = {i: reference(v, r, refs) for i, (v, r) in a.items()}
            hit = [i for i, (g, ids) in res.items() if ids]
            print(
                split,
                len(refs),
                "references",
                len(hit),
                "matches",
                report(list(a), {i: g for i, (g, ids) in res.items()}, d),
            )
            if hit:
                print(
                    "matched baseline",
                    report(hit, {i: a[i][0] for i in hit}, d),
                    "after",
                    report(hit, {i: res[i][0] for i in hit}, d),
                )
            Path(split + "_matches.json").write_text(
                json.dumps(
                    {
                        i: dict(reference_ids=res[i][1], estimated_g=res[i][0].sum())
                        for i in hit
                    },
                    indent=2,
                )
            )
