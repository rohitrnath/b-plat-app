from route import *
from score import score, labels
import sys

ids = Path("test.txt").read_text().split()
assert len(ids) == len(set(ids)) == 180
paths = [Path("../img_20261218_210305.JPG"), Path("../img_20261218_210131.JPG")] + [
    Path("images", i + ".png") for i in ids
]
if len(sys.argv) > 1:
    mode = sys.argv[1]
    net = Pipeline()
    net.run(paths[2])
    with open(mode + ".jsonl", "w") as f:
        for p in paths:
            if mode == "champion":
                r = net.run(p)
            else:
                from auto import analyse

                r = analyse(net, p, mode == "auto")
            print(json.dumps(dict(id=p.stem, **r)), file=f, flush=True)
else:
    truth = labels()
    for mode in ("champion", "auto"):
        rows = list(map(json.loads, open(mode + ".jsonl")))
        assert [r["id"] for r in rows[2:]] == ids
        for r in rows[:2]:
            print(
                mode,
                r["id"],
                r.get("dish"),
                r.get("count"),
                r.get("crop"),
                r["total"],
                r["review"],
                [(names[i], round(g, 2)) for i, g in enumerate(r["final"]) if g],
            )
        rows = rows[2:]
        t = np.array([r["total"] for r in rows])
        print(mode, score(ids, {r["id"]: np.array(r["final"]) for r in rows}, truth))
        print(
            "seconds mean median p95 total",
            t.mean(),
            np.median(t),
            np.percentile(t, 95),
            t.sum(),
            "calls failures crops counts",
            *[
                sum(bool(r.get(k)) for r in rows)
                for k in ("route", "error", "crop", "count")
            ]
        )
