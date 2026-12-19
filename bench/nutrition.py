import json, csv, numpy as np
from score import names, dens

keys = "kcal protein_g carb_g fat_g fibre_g iron_mg calcium_mg sodium_mg vitamin_c_mg".split()
table = json.load(open("nutrients.json"))
lookup = {v[0].lower(): k for k, v in table.items()}
for r in csv.DictReader(open("../VisionHack/data/fndds.csv")):
    for n in [r["dish"], *r["aliases"].split("|")]:
        if n:
            lookup[n.lower()] = r["food_code"]
lookup.update(
    {
        k: "US" + v
        for k, v in {
            "tofu": "41420010",
            "green onions": "75117010",
            "radishes": "75125000",
            "carrot": "73101010",
            "carrots": "73101010",
            "tomatoes": "74101000",
            "onions": "75117020",
            "cabbage": "75103000",
            "broccoli": "72201100",
            "noodles": "56112000",
            "dumplings": "58112510",
            "dumpling": "58112510",
            "chicken breast": "24123301",
        }.items()
    }
)
pool = np.array([d for n, d in table.values() if None not in d and min(d) >= 0])


def profile(n, model=False):
    code = lookup.get(n.lower())
    label, raw = table.get(code, ["No direct match", [None] * 9])
    d = list(raw)
    if model:
        d[:4] = (dens[names.index(n), [0, 3, 2, 1]] * 100).tolist()
    if n == "salt":
        d = [0, 0, 0, 0, 0, 0, 0, 39340, 0]
        label = "Pure sodium chloride assumption"
    if None in d:
        sample = pool
        if None not in d[:4]:
            distance = np.linalg.norm((pool[:, :4] - d[:4]) / [100, 10, 20, 10], axis=1)
            sample = pool[np.argsort(distance)[:40]]
        bounds = np.percentile(sample, [10, 90], axis=0).T
    vals = [
        [round(x, 4)] * 2 if x != None else list(np.round(bounds[j], 4))
        for j, x in enumerate(d)
    ]
    return dict(
        source=("V2 energy & macros · " if model else "") + (code or "") + " " + label,
        per100=vals,
        missing=[keys[j] for j, x in enumerate(d) if x == None],
    )


def enrich(out):
    if out.get("count") and not any(out["final"]):
        n = out["piece"]
        return [
            dict(
                name=n, grams=out["unit_g"] * out["count"], uncertain=True, **profile(n)
            )
        ]
    items = []
    for j, g in enumerate(out["final"]):
        if g > 0:
            items.append(
                dict(
                    name=names[j],
                    grams=round(g, 2),
                    uncertain=out["route"] or out["prob"][j] < 0.95 or not out["rim"],
                    **profile(names[j], True)
                )
            )
    if not items:
        for q in out["review"]:
            if isinstance(q.get("grams"), (int, float)) and 0 < q["grams"] <= 1500:
                items.append(
                    dict(
                        name=q["name"],
                        grams=q["grams"],
                        uncertain=True,
                        tentative=True,
                        **profile(q["name"])
                    )
                )
    return items


def totals(items):
    return (
        dict(
            zip(
                keys,
                np.sum(
                    [np.array(i["per100"]) * i["grams"] / 100 for i in items], axis=0
                ).tolist(),
            )
        )
        if items
        else None
    )
