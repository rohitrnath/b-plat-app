"""Local volume-to-weight estimates. Explicit IDs and review only."""

import csv, json, argparse, math
from pathlib import Path
import catalog

here = Path(__file__).resolve().parent
rows = list(csv.DictReader((here / "Food-density.csv").open(encoding="utf-8")))
foods = {r["code"]: r for r in rows}
ind = {
    r["food_code"]: r
    for r in csv.DictReader(
        (here.parent / "VisionHack/data/indian_dishes_nutrition_per100g.csv").open(
            encoding="utf-8-sig"
        )
    )
}
fields = (
    "kcal protein_g carb_g fat_g fibre_g iron_mg calcium_mg sodium_mg vit_c_mg".split()
)


def positive(n):
    if type(n) not in (int, float) or not math.isfinite(n) or n <= 0:
        raise ValueError("positive finite values required")
    return n


def calc(code, ml=None, container=None, volume=None, height=None, sample=None):
    if ml is not None:
        if any(a is not None for a in (container, volume, height)):
            raise ValueError("Choose one volume method")
        via = "known occupied mL"
    else:
        x = catalog.estimate(container, volume, height)
        ml = x["occupied_ml"]
        via = x["assumption"]
    positive(ml)
    row = foods.get(code)
    if sample is not None:
        if len(sample) != 2:
            raise ValueError("Net grams and occupied mL required")
        rho = positive(sample[0]) / positive(sample[1])
        source = "user sample for same food and packing"
        if row is None and code in ind:
            row = dict(ind[code], food=ind[code]["dish"])
    elif row:
        rho = float(row["g_per_ml"])
        source = row["basis"] + " " + str(row["reference"])
    else:
        raise ValueError("Unsupported density. Provide a same-food sample.")
    if not row or not 0 < rho < 3:
        raise ValueError("Unknown code or density outside review bounds")
    mass = positive(rho * ml)
    nutrients = {
        k: round(float(row[k]) * mass / 100, 4) if row[k] else None for k in fields
    }
    return dict(
        decision="review",
        saved=False,
        code=code,
        food=row["food"],
        source=source,
        container=container,
        method=via,
        occupied_ml=ml,
        g_per_ml=rho,
        grams=round(mass, 4),
        nutrients=nutrients if nutrients["kcal"] is not None else None,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("code", nargs="?")
    p.add_argument("--find")
    p.add_argument("--container")
    for k in ["ml", "volume", "height"]:
        p.add_argument("--" + k, type=float)
    p.add_argument("--sample", nargs=2, type=float, metavar=("NET_G", "OCCUPIED_ML"))
    a = vars(p.parse_args())
    q = a.pop("find")
    if q:
        for r in rows:
            if q.casefold() in r["food"].casefold():
                print(
                    r["code"],
                    r["food"],
                    r["measure"],
                    round(float(r["g_per_ml"]), 3),
                    r["basis"],
                )
    else:
        print(json.dumps(calc(**a), indent=2, allow_nan=False))
