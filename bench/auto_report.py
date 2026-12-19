"""Compare identical held-out IDs. Missing or unmapped labels earn no ingredient credit."""

from score import *
from nutrition import enrich, totals
from collections import Counter


def run():
    ids = Path("test.txt").read_text().split()
    d = labels()
    assert len(set(ids)) == len(ids) == 180
    report = {}
    rows = []
    for mode, file in [
        ("previous published", "routing"),
        ("previous rerun", "champion"),
        ("auto", "auto"),
    ]:
        allrows = list(map(json.loads, open(file + ".jsonl")))
        cases = allrows[-180:]
        assert [x["id"] for x in cases] == ids
        preds = {x["id"]: np.array(x["final"]) for x in cases}
        result = score(ids, preds, d)
        t = np.array([x["total"] for x in cases])
        result.update(
            mean_s=t.mean(),
            median_s=np.median(t),
            p95_s=np.percentile(t, 95),
            elapsed_s=sum(t),
            api_inr=0,
            estimated_electricity_inr=sum(t) * 40 * 8 / 3600000,
        )
        for key in ["route", "error", "crop", "count", "centres"]:
            result[key] = sum(bool(x.get(key)) for x in cases)
        result["dish_method"] = dict(
            Counter(x.get("dish_source", "none") for x in cases)
        )
        report[mode] = result
        for r in allrows:
            i = r["id"]
            v = np.array(r["final"])
            g = v.sum()
            k = v @ dens[:, 0]
            items = enrich(r)
            n = totals(items)
            output = dict(
                method=mode,
                id=i,
                food=" | ".join(x["name"] for x in items),
                dish=r.get("dish"),
                centres=len(r.get("centres", [])),
                pieces=r.get("count"),
                crop=r.get("crop"),
                routed=r["route"],
                error=r["error"],
                seconds=r["total"],
                mapped_g=g,
                mapped_kcal=k,
                display_g=sum(x["grams"] for x in items),
                display_kcal_low=n["kcal"][0] if n else None,
                display_kcal_high=n["kcal"][1] if n else None,
            )
            if i in ids:
                a, b = d[i][1][:2]
                output.update(
                    true_g=a,
                    true_kcal=b,
                    weight_pass=abs(g - a) <= 0.25 * a,
                    calorie_pass=abs(k - b) <= 0.2 * b,
                    joint_pass=abs(g - a) <= 0.25 * a and abs(k - b) <= 0.2 * b,
                )
            rows.append(output)
        measured = [r for r in rows if r["method"] == mode and r["id"] in ids]
        result["display_weight_pass"] = sum(
            int(abs(r["display_g"] - r["true_g"]) <= 0.25 * r["true_g"])
            for r in measured
        )
        result["display_calorie_pass"] = sum(
            int(
                r["display_kcal_low"] is not None
                and max(
                    abs(r[k] - r["true_kcal"])
                    for k in ["display_kcal_low", "display_kcal_high"]
                )
                <= 0.2 * r["true_kcal"]
            )
            for r in measured
        )
        result["unmapped_with_estimate"] = sum(
            r["mapped_g"] == 0 and r["display_g"] > 0 for r in measured
        ).__int__()
        print(mode, result)

    def subset(mode):
        return {r["id"]: r for r in rows if r["method"] == mode and r["id"] in ids}

    before = subset("previous rerun")
    after = subset("auto")
    for field in ["weight_pass", "calorie_pass", "joint_pass"]:
        report["auto"][field + "_gains"] = sum(
            int(after[i][field] and not before[i][field]) for i in ids
        )
        report["auto"][field + "_losses"] = sum(
            int(before[i][field] and not after[i][field]) for i in ids
        )
    with open("Auto-Comparison.csv", "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    Path("Auto-Scores.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    run()
