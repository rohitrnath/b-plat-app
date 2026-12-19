from route import *
from score import labels, score
import sys

ids = Path("test.txt").read_text().split()
assert len(ids) == len(set(ids)) == 180
log = Path("routing.jsonl")
if "--run" in sys.argv:
    net = Pipeline()
    net.run("images/" + ids[0] + ".png")
    with log.open("w") as f:
        for i in ids:
            print(
                json.dumps(dict(id=i, **net.run("images/" + i + ".png"))),
                file=f,
                flush=True,
            )
data = [json.loads(l) for l in log.read_text().splitlines()]
assert [x["id"] for x in data] == ids
truth = labels()
for mode, key in [("base", "core"), ("final", "total")]:
    print(mode, score(ids, {x["id"]: np.array(x[mode]) for x in data}, truth))
    t = np.array([x[key] for x in data])
    print("mean median p95 sum", t.mean(), *np.percentile(t, [50, 95]), t.sum())
print(
    "routed failures changed",
    sum(x["route"] for x in data),
    sum(x["error"] for x in data),
    sum(x["base"] != x["final"] for x in data),
)


def metrics(mode, key):
    t = np.array([x[key] for x in data])
    scores = score(ids, {x["id"]: np.array(x[mode]) for x in data}, truth)
    return {
        **scores,
        "seconds": t.sum(),
        "mean_s": t.mean(),
        "median_s": np.median(t),
        "p95_s": np.percentile(t, 95),
        "api_inr": 0,
        "estimated_electricity_inr": t.sum() * 40 * 8 / 3600000,
    }


report = dict(
    dataset="Nutrition5K overhead, same 180 IDs, paired replay of saved CPU measurements",
    hardware="AMD EPYC 9V74",
    timing="Warm inference only. Core time is included in routed time. Do not add.",
    cost="Local API INR 0. Electricity estimate assumes 40 additional W and INR 8/kWh. Hardware and labour excluded.",
    baseline=metrics("base", "core"),
    routed=metrics("final", "total"),
    calls=sum(x["route"] for x in data),
    failures=sum(x["error"] for x in data),
    changed=sum(x["base"] != x["final"] for x in data),
)
Path("Evaluation.json").write_text(json.dumps(report, indent=2))
