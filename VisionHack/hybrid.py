"""Offline, one-main-dish photo experiment. Never writes to the meal log."""

from pathlib import Path
from io import BytesIO
from time import perf_counter
import argparse, json
import vision, food, engine
from detect import load, detect
from region import Image, ImageOps, locate, crop, peaks


def family(s):
    s = food.norm(s)
    if any(
        t in s for t in ("noodle", "lo mein", "chow mein", "mein", "hakka", "pad thai")
    ):
        return "noodles"
    if any(
        t in s
        for t in (
            "dumpling",
            "dim sum",
            "dimsum",
            "har gow",
            "har gau",
            "momo",
            "gyoza",
            "wonton",
            "jiaozi",
        )
    ):
        return "dumplings"
    return "unknown"


def scenario(code, units):
    row = food.FOODS[code]
    if not food.supported(row) or not food.number(units):
        raise ValueError("unsupported portion")
    grams = row["serving"] * units
    totals = food.scale([dict(code=code, grams=grams)])
    return dict(
        code=code,
        description=row["description"],
        measure=row["measure"],
        units=units,
        grams=grams,
        **{k: round(v, 3) if v is not None else None for k, v in totals.items()}
    )


def analyze(p, det, seg, mode):
    t = perf_counter()
    trace = engine.Trace()
    out = dict(mode=mode, saved=False, status="review", trace=trace.steps, api_inr=0)
    raw = p.read_bytes()
    vision.prepare(raw)
    im = ImageOps.exif_transpose(Image.open(BytesIO(raw))).convert("RGB")
    trace.add("decode", {}, dict(size=im.size), t)
    start = perf_counter()
    boxes = detect(det, im)
    b = locate(boxes)
    trace.add("food detector", {}, dict(proposals=boxes, selected=b), start)
    if not b:
        return dict(out, reason="no central food region")
    out.update(box=b["box"], detector_score=b["score"])
    start = perf_counter()
    roi = crop(im, b["box"])
    disks = peaks(roi)
    masks = detect(seg, roi)
    trace.add(
        "crop", dict(padding=0.08), dict(size=roi.size, disks=disks, masks=masks), start
    )
    img = BytesIO()
    roi.save(img, "JPEG", quality=95)
    try:
        obs = vision.predict(img.getvalue() if mode == "crop" else raw, trace)
    except vision.Failure as ex:
        return dict(out, reason=ex.reason)
    start = perf_counter()
    if not obs:
        return dict(out, reason="no semantic match")
    out.update(qwen=obs, model=vision.MODEL)
    if mode == "full":
        x, y, w, h = b["box"]
        matches = [
            o
            for o in obs
            if x - 0.18 <= (food.POSITIONS.index(o["pos"]) % 3 + 0.5) / 3 <= w + 0.18
            and y - 0.18 <= (food.POSITIONS.index(o["pos"]) // 3 + 0.5) / 3 <= h + 0.18
        ]
        if len(matches) != 1:
            return dict(out, reason="ambiguous spatial match")
        obs = matches
    f = family(obs[0]["name"])
    out.update(family=f)
    if f == "noodles":
        code = (
            "US58136160"
            if "chicken" in food.norm(obs[0]["name"]).split()
            else "US58136110"
        )
        out.update(
            count=obs[0]["count"],
            rule="One bowl assumed at 2 cups of lo mein. Sensitivity at 1.5 and 2.5 cups.",
            scenarios=[scenario(code, v) for v in (1.5, 2, 2.5)],
        )
    elif f == "dumplings":
        count = obs[0]["count"]
        if not isinstance(count, int) or not 1 <= count <= 40:
            return dict(out, reason="invalid count")
        if type(count) is bool:
            return dict(out, reason="invalid count")
        if 2 <= len(disks) <= 40:
            out["count_conflict"] = len(disks) != count
            count = len(disks)
        out.update(
            count=count,
            rule="Steamed dumpling proxy. Sensitivity at 20, 25 and 30 g per piece.",
            scenarios=[scenario("US58112510", count * v) for v in (0.8, 1, 1.2)],
        )
    else:
        return dict(out, reason="unsupported main dish")
    out.update({k: out["scenarios"][1][k] for k in ("grams", "kcal")})
    trace.add("estimate", dict(family=f), dict(rule=out["rule"], review=True), start)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["full", "crop"], default="full")
    ap.add_argument("photos", nargs="+", type=Path)
    ap.add_argument("--weights", type=Path, default=Path("weights"))
    ap.add_argument("--out", type=Path, default=Path("results.json"))
    args = ap.parse_args()
    if not vision.select():
        raise SystemExit("Start Ollama with a supported local Qwen3.5 vision model")
    if args.mode == "crop":
        vision.PROMPT = "Identify the main prepared dish in this food crop. Return one item. Count individual separate pieces, or use 1 for a mixed bowl. Do not list ingredients as dishes. Mark uncertain if the filling is hidden."
    det, seg = [load(args.weights / n) for n in ("india.pt", "food.pt")]
    rows = {}
    for p in args.photos:
        if p.name in rows:
            raise ValueError("duplicate filename")
        start = perf_counter()
        try:
            r = analyze(p, det, seg, args.mode)
        except (vision.Failure, OSError, ValueError) as ex:
            r = dict(saved=False, status="review", reason=str(ex))
        r["elapsed_ms"] = engine.ms(start)
        r["within_4s"] = r["elapsed_ms"] <= 4000 and "kcal" in r
        rows[p.name] = r
        print(
            p.name,
            {k: v for k, v in r.items() if k not in ("trace", "scenarios")},
            flush=True,
        )
        args.out.write_text(json.dumps(rows, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
