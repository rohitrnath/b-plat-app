"""Offline reference lookup. Measurements must already be in real millimetres."""

import math, json, argparse
from pathlib import Path
from vessel import portion

DATA = json.loads(Path(__file__).with_name("containers.json").read_text())


def search(
    family, rim=None, height=None, tolerance=2, base=None, length=None, width=None
):
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("invalid tolerance")
    obs = {
        "rim_or_diameter_mm": rim,
        "height_or_depth_mm": height,
        "base_mm": base,
        "length_mm": length,
        "width_mm": width,
    }
    for x in obs.values():
        if x is not None and (not math.isfinite(x) or x <= 0):
            raise ValueError("invalid dimension")
    return [
        r
        for r in DATA
        if family.casefold() == r["family"].casefold()
        and not r["notes"].startswith("check dimensions")
        and all(
            v is None or (r[k] is not None and abs(r[k] - v) <= tolerance)
            for k, v in obs.items()
        )
    ]


def estimate(id, volume=None, height=None, density=None):
    row = next((x for x in DATA if x["id"] == id), None)
    if not row or row["compartments"] != 1 or not row["capacity_ml"]:
        raise ValueError("Need a single compartment with known capacity")
    if (volume is None) == (height is None):
        raise ValueError("Choose one fill measure")
    if height is not None:
        if (
            row["family"]
            not in (
                "Paper cup",
                "Plastic cold cup",
                "Paper takeaway bowl",
                "Dessert cup",
                "Sauce cup",
            )
            or not row["base_mm"]
        ):
            raise ValueError("Use verified volume fraction")
        vol = portion(
            row["capacity_ml"], height, row["base_mm"] / row["rim_or_diameter_mm"]
        )
    else:
        if not 0 <= volume <= 1:
            raise ValueError("Invalid volume fraction")
        vol = volume * row["capacity_ml"]
    if density is not None and not (math.isfinite(density) and density > 0):
        raise ValueError("Invalid g/ml")
    return dict(
        id=id,
        occupied_ml=round(vol, 2),
        grams=None if density is None else round(vol * density, 2),
        decision="review",
        assumption=(
            "approximate taper from exterior dimensions"
            if height is not None
            else "known volume fraction"
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("family", nargs="?")
    p.add_argument("--id")
    for n in (
        "rim",
        "height",
        "base",
        "width",
        "length",
        "volume",
        "fill-height",
        "density",
    ):
        p.add_argument("--" + n, type=float)
    a = p.parse_args()
    if a.id:
        print(json.dumps(estimate(a.id, a.volume, a.fill_height, a.density)))
    elif a.family:
        print(
            json.dumps(
                search(
                    a.family,
                    a.rim,
                    a.height,
                    base=a.base,
                    length=a.length,
                    width=a.width,
                ),
                indent=2,
            )
        )
    else:
        print(sorted(set(r["family"] for r in DATA)))
