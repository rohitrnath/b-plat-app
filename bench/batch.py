import sys, time

start = time.perf_counter()
from route import *
from auto import analyse
from score import vocab
from nutrition import enrich, totals
import psutil

folder = Path(sys.argv[1])
files = (
    sorted(
        x
        for x in folder.iterdir()
        if x.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    )
    if folder.is_dir()
    else [folder]
)
if not files:
    sys.exit("No supported photos")
net = Pipeline()
out = Path("../runs") / str(time.time_ns())
out.mkdir(parents=True)
rows = []
for path in files:
    t = time.perf_counter()
    row = dict(file=path.name, api_inr=0)
    try:
        r = analyse(net, path, "--auto-crop" in sys.argv[2:])
        v = np.array(r["final"])
        items = [
            dict(
                name=names[j],
                code=vocab[j],
                grams=v[j],
                score=r["prob"][j],
                kcal_g=dens[j, 0],
            )
            for j in np.flatnonzero(v)
        ]
        row.update(
            nutrition=enrich(r),
            nine_totals=totals(enrich(r)),
            items=items,
            totals=(
                dict(zip(["kcal", "fat_g", "carbs_g", "protein_g"], v @ dens))
                if items
                else None
            ),
            review_required=True,
            trace=r,
        )
    except Exception as e:
        row.update(error=type(e).__name__)
    row["seconds"] = time.perf_counter() - t
    rows.append(row)
    with (out / "photos.jsonl").open("a") as f:
        print(json.dumps(row, allow_nan=False), file=f)
    print(path.name, row.get("nine_totals"), round(row["seconds"], 2), flush=True)
elapsed = time.perf_counter() - start
summary = dict(
    inputs=len(rows),
    outputs=sum(bool(x.get("nutrition")) for x in rows),
    errors=sum("error" in x for x in rows),
    review_errors=sum(x.get("trace", {}).get("error", False) for x in rows),
    seconds_including_python_model_load=elapsed,
    api_inr=0,
    estimated_electricity_inr_40W_8perKWh=elapsed * 40 * 8 / 3600000,
    python_end_rss_mib=psutil.Process().memory_info().rss / 2**20,
)
(out / "summary.json").write_text(json.dumps(summary, indent=2))
print(out.resolve(), summary)
if summary["errors"]:
    sys.exit(1)
