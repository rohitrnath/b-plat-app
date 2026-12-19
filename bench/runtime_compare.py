import json, sys, time
from pathlib import Path
from runtime_qwen import infer
from extract_geometry import models, extract, Image, ImageOps, np, cv2
from rim import geometry
from calibrate import apply, dens

net = models()
fit = json.load(open("fits.json"))["overhead"][0]
assert fit["method"] == "Mass control"
import os

paths = [Path(x) for x in json.loads(os.getenv("MEAL_PHOTOS", "[]"))] or [
    Path("images") / (i + ".png") for i in Path("test.txt").read_text().split()[:7]
]
for i, path in enumerate(paths):
    modes = sys.argv[1:] or ["core", "llama"]
    if not set(modes) <= set(["llama", "ollama", "core"]):
        raise ValueError("Invalid mode")
    for mode in modes[:: 1 if i % 2 else -1]:
        t = time.perf_counter()
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        obs = extract(im, *net)
        r = geometry(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR), obs, "overhead")
        p, g = np.array(obs["full"])
        v = apply(g * (p >= 0.85), r, fit)
        row = dict(
            image=path.stem,
            mode=mode,
            warmup=i == 0,
            grams=v.sum(),
            kcal=v @ dens[:, 0],
        )
        tick = time.perf_counter()
        if mode != "core":
            try:
                row["review"] = infer(path, mode)
            except Exception as e:
                row["error"] = str(e)
        row.update(seconds=time.perf_counter() - t, core_seconds=tick - t)
        print(json.dumps(row), flush=True)
