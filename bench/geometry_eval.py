from score import *
from ensemble import predict


def rows(s):
    return {x["id"]: x for x in map(json.loads, open(s + ".jsonl"))}


def report(ids, pred, data):
    z = score(ids, pred, data)
    return {k: z[k] for k in "N item25 mass25 kcal20 both massMAE kcalMAE".split()}


def diagnostics():
    d = labels()
    a = rows("test")
    ids = list(a)
    base = {i: predict(r)["V2"] for i, r in a.items()}
    print(report(ids, base, d))
    for t in [0.2, 0.25]:
        print(
            t,
            sum(abs(base[i].sum() / d[i][1][0] - 1) <= t for i in ids),
            sum(abs(base[i] @ dens[:, 0] / d[i][1][1] - 1) <= t for i in ids),
        )
    truth = {i: np.array([d[i][0].get(v, 0.0) for v in vocab]) for i in ids}
    exact = [i for i in ids if set(d[i][0]) <= set(vocab)]
    print("known ingredients and grams", report(ids, truth, d), report(exact, truth, d))
    norm = {
        i: g * (d[i][1][0] / g.sum()) if g.sum() > 0 else g for i, g in base.items()
    }
    print("known total mass", report(ids, norm, d))


if __name__ == "__main__":
    diagnostics()
