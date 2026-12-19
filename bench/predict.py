"""New photos, offline. No saves to the meal ledger."""

from net import Net, Image, Path, time, json, torch
from ensemble import predict, external, names, dens
import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photos", nargs="+", type=Path)
    ap.add_argument("--qwen", action="store_true")
    args = ap.parse_args()
    model = Net()
    for path in args.photos:
        try:
            from PIL import ImageOps

            t = time.perf_counter()
            im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
            p, g = model.run(im)
            base = g * (p >= 0.85)
            variants = {"V2": base}
            out = dict(
                file=path.name,
                decision="review",
                saved=False,
                api_inr=0,
                model_seconds=round(time.perf_counter() - t, 3),
            )
            if args.qwen:
                from qwen import infer

                obs = infer(path)
                z, unknown = external(obs)
                out.update(qwen=obs, unmatched=unknown)
                import numpy as np

                variants["Average grams"] = np.where(
                    (base > 0) & (z > 0), (z + base) / 2, base
                )
                variants["Union"] = np.where(base > 0, base, z)
                variants["V2 + Qwen"] = g * ((p >= 0.85) | ((p >= 0.6) & (z > 0)))
                out["shared_items"] = int(((base > 0) & (z > 0)).sum())
                if out["shared_items"] == 0:
                    out["warning"] = "No matched ingredients. Reject portion estimate."
            for k, v in variants.items():
                out[k] = dict(
                    ingredients=[
                        dict(
                            name=names[j],
                            grams=round(float(m), 2),
                            probability=round(float(p[j]), 3),
                        )
                        for j, m in enumerate(v)
                        if m > 0
                    ],
                    grams=round(float(v.sum()), 1) if v.any() else None,
                    kcal=round(float(v @ dens[:, 0]), 1) if v.any() else None,
                )
            out.update(elapsed_s=round(time.perf_counter() - t, 3))
            print(json.dumps(out, allow_nan=False))
        except Exception as exc:
            print(
                json.dumps(
                    dict(
                        file=path.name,
                        decision="review",
                        saved=False,
                        error=type(exc).__name__,
                    )
                )
            )


if __name__ == "__main__":
    main()
