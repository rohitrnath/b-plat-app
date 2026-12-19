from score import *
from ensemble import predict, external
from collections import Counter
import pandas as pd


def readset(s):
    return {r["id"]: r for r in map(json.loads, open(s + ".jsonl"))}


def evaluate(ids, raw, truth, q=None):
    pred = {}
    for i in ids:
        for method, g in predict(raw[i], None if q is None else q[i]["foods"]).items():
            pred.setdefault(method, {})[i] = g
    rows = []
    per = []
    for method, v in pred.items():
        metrics = score(ids, v, truth)
        if method == "Qwen":
            metrics["predicted"] += sum(len(external(q[i]["foods"])[1]) for i in ids)
            metrics["P"] = round(metrics["TP"] / max(1, metrics["predicted"]), 4)
            metrics["F1"] = round(
                2 * metrics["TP"] / (metrics["predicted"] + metrics["actual"]), 4
            )
        rows.append(dict(method=method, **metrics))
        for i in ids:
            a, y = truth[i]
            g = v[i]
            est = np.r_[g.sum(), g @ dens]
            per.append(
                dict(
                    method=method,
                    id=i,
                    truth_grams=y[0],
                    truth_kcal=y[1],
                    grams=est[0],
                    kcal=est[1],
                    kcal_pass=abs(est[1] / y[1] - 1) <= 0.2,
                    mass_pass=abs(est[0] / y[0] - 1) <= 0.25,
                    abs_kcal_error=abs(y[1] - est[1]),
                    components=len(a),
                    ingredients=" | ".join(
                        f"{names[j]} {g[j]:.1f}g" for j in np.flatnonzero(g)
                    ),
                )
            )
    return pd.DataFrame(rows), pd.DataFrame(per)


def ci(per):
    table = per.pivot(index="id", columns="method", values="kcal_pass").astype(float)
    rng = np.random.default_rng(513)
    idx = rng.integers(0, len(table), (5000, len(table)))
    return {
        m: np.round(
            np.percentile((table[m] - table["V2"]).values[idx].mean(1), [2.5, 97.5])
            * 100,
            1,
        ).tolist()
        for m in table
    }


def run(partial=False):
    truth = labels()
    raw = readset("test")
    q = json.load(open("qwen.json"))
    ids = Path("test.txt").read_text().split()
    assert not set(ids) & set(Path("rgb_train_ids.txt").read_text().split())
    assert len(ids) == len(set(ids)) == 180
    if not partial:
        assert set(raw) == set(ids) and set(q) == set(ids[:48])
    for key, sub, qs in [("global", ids, None), ("paired", ids[:48], q)]:
        sub = [i for i in sub if i in raw and (qs is None or i in qs)]
        df, per = evaluate(sub, raw, truth, qs)
        print(
            key,
            df[
                ["method", "N", "F1", "item25", "mass25", "kcal20", "both", "kcalMAE"]
            ].to_string(index=False),
        )
        if not partial:
            df.to_csv(key + ".csv", index=False)
            per.to_csv(key + "-details.csv", index=False, float_format="%.4f")
            print(
                "95% paired bootstrap vs V2, kcal pass rate percentage points", ci(per)
            )
    for lo, hi in [(1, 1), (2, 5), (6, 999)]:
        sub = [i for i in raw if lo <= len(truth[i][0]) <= hi]
        if sub:
            df, _ = evaluate(sub, raw, truth)
            if not partial:
                df.to_csv(f"group{lo}.csv", index=False)
            print(lo, df.iloc[0][["N", "F1", "kcal20", "mass25"]].to_list())


if __name__ == "__main__":
    run()
