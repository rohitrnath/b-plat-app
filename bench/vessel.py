"""Known vessel sensitivity calculator or experimental RGB-only volume proxy."""

import argparse, json, math
from pathlib import Path


def portion(full_g, fill, base_ratio=1.0):
    # Similar, linearly tapered cross sections. Ratio of base to rim diameter.
    if not all(math.isfinite(x) for x in (full_g, fill, base_ratio)) or not (
        full_g > 0 and 0 <= fill <= 1 and 0 <= base_ratio <= 1
    ):
        raise ValueError("invalid vessel or portion")
    r = base_ratio + fill * (1 - base_ratio)
    return (
        full_g
        * fill
        * (base_ratio**2 + base_ratio * r + r**2)
        / (base_ratio**2 + base_ratio + 1)
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photo", nargs="?", type=Path)
    ap.add_argument("--overhead-station", action="store_true")
    ap.add_argument(
        "--full-g",
        type=float,
        help="Known net full weight of the same dish in this vessel",
    )
    ap.add_argument(
        "--height",
        type=float,
        help="Observed height fraction from the inside base, zero to one",
    )
    ap.add_argument(
        "--base-ratio",
        type=float,
        default=1.0,
        help="Base width divided by rim width, default straight sides",
    )
    args = ap.parse_args()
    if args.full_g is not None or args.height is not None:
        if args.full_g is None or args.height is None:
            ap.error("Provide both --full-g and --height")
        print(
            json.dumps(
                dict(
                    decision="review",
                    source="manual same-vessel calibration",
                    grams=portion(args.full_g, args.height, args.base_ratio),
                )
            )
        )
    if not args.photo:
        if args.full_g is None:
            ap.error("Provide a photo or vessel measurements")
        return
    from extract_geometry import models, extract, Image, ImageOps, np, cv2
    from rim import geometry
    from references import apply, reference, dens, names

    mode = "overhead" if args.overhead_station else "oblique"
    im = ImageOps.exif_transpose(Image.open(args.photo)).convert("RGB")
    obs = extract(im, *models())
    r = geometry(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR), obs, mode)
    p, g = np.array(obs["full"])
    v = g * (p >= 0.85)
    out = dict(
        decision="review",
        saved=False,
        rim=r,
        api_inr=0,
        warning="Verify vessel, dish and scale. Coverage is not fill height.",
    )
    if v.sum() > 0:
        out["ingredients"] = [names[j] for j in np.flatnonzero(v)]
        out["V2_g"] = v.sum()
        if r["usable"]:
            for fit in json.load(open("fits.json"))[mode]:
                candidate = apply(v, r, fit)
                out[fit["method"]] = dict(
                    grams=candidate.sum(), kcal=candidate @ dens[:, 0]
                )
            candidate, ids = reference(v, r, json.load(open(mode + "_standards.json")))
            if ids:
                out["reference"] = dict(grams=candidate.sum(), references=ids)
    print(json.dumps(out, allow_nan=False))


if __name__ == "__main__":
    main()
