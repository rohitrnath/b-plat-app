"""Paired llama.cpp comparison of Qwen review models or runtimes on the 180 held-out photos.

python compare_qwen.py run <tag> <model.gguf> <mmproj.gguf> [pipeline|direct ...]
Set LLAMA_SERVER to use another llama-server.exe than ../runtime.
python compare_qwen.py report <tag> [<tag> ...]

pipeline: the app path, auto.analyse(auto=False), Qwen only on routed photos.
direct: Qwen alone on every photo with the ingredient prompt, mapped via external().
Both modes resume from their logs.
"""

import json, os, subprocess, sys, time, urllib.request
from pathlib import Path
import numpy as np
from score import score, labels, dens

ids = Path("test.txt").read_text().split()
assert len(ids) == len(set(ids)) == 180
paths = {i: Path("images", i + ".png") for i in ids}
server = Path(os.getenv("LLAMA_SERVER", "../runtime/llama-server.exe"))


def serve(model, mmproj, log):
    proc = subprocess.Popen(
        [str(server), "-m", model, "--mmproj", mmproj, "-ngl", "0", "-t", "5",
         "-tb", "5", "-c", "1536", "-np", "1", "--reasoning", "off",
         "--host", "127.0.0.1", "--port", "8181"],
        stdout=log, stderr=subprocess.STDOUT,
    )
    t = time.perf_counter()
    while time.perf_counter() - t < 600:
        if proc.poll() is not None:
            sys.exit("llama-server stopped, see log")
        try:
            with urllib.request.urlopen("http://127.0.0.1:8181/health", timeout=2):
                return proc, time.perf_counter() - t
        except OSError:
            time.sleep(1)
    proc.terminate()
    sys.exit("llama-server startup timeout")


def done(file):
    return {json.loads(l)["id"] for l in file.open()} if file.exists() else set()


def run(tag, model, mmproj, modes):
    from runtime_qwen import infer

    with open(f"qwen_{tag}_server.log", "a") as log:
        proc, load = serve(model, mmproj, log)
    print(tag, "server ready", round(load, 1), "s", flush=True)
    try:
        t = time.perf_counter()
        infer(paths[ids[0]])
        print(tag, "qwen warmup", round(time.perf_counter() - t, 1), "s", flush=True)
        if "pipeline" in modes:
            from route import Pipeline
            from auto import analyse

            net = Pipeline()
            analyse(net, paths[ids[0]], False)
            out = Path(f"qwen_{tag}_pipeline.jsonl")
            skip = done(out)
            with out.open("a") as f:
                for i in ids:
                    if i in skip:
                        continue
                    r = analyse(net, paths[i], False)
                    print(json.dumps(dict(id=i, **r)), file=f, flush=True)
                    if r["route"]:
                        print(tag, "pipeline", i, round(r["total"], 1), r["review"], flush=True)
        if "direct" in modes:
            out = Path(f"qwen_{tag}_direct.jsonl")
            skip = done(out)
            with out.open("a") as f:
                for i in ids:
                    if i in skip:
                        continue
                    t = time.perf_counter()
                    try:
                        foods, error = infer(paths[i]), None
                    except Exception as e:
                        foods, error = [], str(e)
                    row = dict(id=i, foods=foods, error=error,
                               seconds=time.perf_counter() - t)
                    print(json.dumps(row), file=f, flush=True)
                    print(tag, "direct", i, round(row["seconds"], 1), foods, flush=True)
    finally:
        proc.terminate()
        proc.wait()


def stats(t):
    t = np.asarray(t, float)
    if not len(t):
        return {}
    return dict(n=len(t), mean_s=round(t.mean(), 2), median_s=round(np.median(t), 2),
                p95_s=round(np.percentile(t, 95), 2), max_s=round(t.max(), 2),
                total_s=round(t.sum(), 1))


def joint(v, y):
    g, k = v.sum(), v @ dens[:, 0]
    return abs(g - y[0]) <= 0.25 * y[0] and abs(k - y[1]) <= 0.2 * y[1]


def report(tags):
    from ensemble import external

    truth = labels()
    out = {}
    passes = {}
    for tag in tags:
        res = out[tag] = {}
        p = Path(f"qwen_{tag}_pipeline.jsonl")
        if p.exists():
            rows = {r["id"]: r for r in map(json.loads, p.open())}
            if set(rows) == set(ids):
                routed = [i for i in ids if rows[i]["route"]]
                res["pipeline"] = dict(
                    score=score(ids, {i: np.array(rows[i]["final"]) for i in ids}, truth),
                    routed_score=score(routed, {i: np.array(rows[i]["final"]) for i in routed}, truth),
                    no_qwen_routed_score=score(routed, {i: np.array(rows[i]["base"]) for i in routed}, truth),
                    all_photos=stats([rows[i]["total"] for i in ids]),
                    routed_photos=stats([rows[i]["total"] for i in routed]),
                    qwen_call=stats([rows[i]["total"] - rows[i]["core"] for i in routed]),
                    routed=len(routed),
                    errors=sum(rows[i]["error"] for i in ids),
                    changed=sum(rows[i]["base"] != rows[i]["final"] for i in ids),
                    dish_source={s: sum(rows[i]["dish_source"] == s for i in ids)
                                 for s in {rows[i]["dish_source"] for i in ids}},
                )
                passes[tag, "pipeline"] = {
                    i: joint(np.array(rows[i]["final"]), truth[i][1]) for i in ids
                }
        d = Path(f"qwen_{tag}_direct.jsonl")
        if d.exists():
            rows = {r["id"]: r for r in map(json.loads, d.open())}
            have = [i for i in ids if i in rows]
            vecs, unknown = {}, 0
            for i in have:
                vecs[i], u = external(rows[i]["foods"])
                unknown += len(u)
            res["direct"] = dict(
                photos=len(have),
                score=score(have, vecs, truth),
                seconds=stats([rows[i]["seconds"] for i in have]),
                errors=sum(bool(rows[i]["error"]) for i in have),
                empty=sum(not rows[i]["foods"] for i in have),
                listed=sum(len(rows[i]["foods"]) for i in have),
                unmapped_names=unknown,
            )
            passes[tag, "direct"] = {i: joint(vecs[i], truth[i][1]) for i in have}
    if len(tags) == 2:
        a, b = tags
        for mode in ("pipeline", "direct"):
            if (a, mode) in passes and (b, mode) in passes:
                common = set(passes[a, mode]) & set(passes[b, mode])
                out[f"{b}_vs_{a}_{mode}_joint"] = dict(
                    gains=sum(passes[b, mode][i] and not passes[a, mode][i] for i in common),
                    losses=sum(passes[a, mode][i] and not passes[b, mode][i] for i in common),
                )
    Path("Qwen-Comparison.json").write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps(out, indent=2, default=float))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:] or ["pipeline", "direct"])
    else:
        report(sys.argv[2:])
