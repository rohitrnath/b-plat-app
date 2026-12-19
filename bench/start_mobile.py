"""Run from bench after installing dependencies. Only --setup uses internet."""

import argparse, hashlib, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
ap = argparse.ArgumentParser()
ap.add_argument("--setup", action="store_true")
ap.add_argument("--photos", type=Path)
ap.add_argument("--auto-crop", action="store_true")
ap.add_argument("--llama", default="llama-server")
args, serverargs = ap.parse_known_args()
assets = {
    "model.gguf": "20cb277f0967ace47b0b5d5658e5e494a88937f7378b74b5a266496400938f4c",
    "mmproj.gguf": "5ddf560e34046fd958b2576324f2a9b57d70f297afe6526958d60a23f3bfc20b",
}
if args.setup:
    subprocess.run([sys.executable, "get_weights.py"], cwd="../VisionHack", check=True)
    for f in ["india.pt", "food.pt"]:
        shutil.copyfile("../VisionHack/weights/" + f, "../" + f)
    subprocess.run([sys.executable, "setup_data.py"], check=True)
for f, d in assets.items():
    path = Path(f)
    if not path.exists() and args.setup:
        temp = path.with_suffix(".part")
        subprocess.run(
            [
                "curl",
                "-fL",
                "--retry",
                "2",
                "https://registry.ollama.ai/v2/library/qwen3.5/blobs/sha256:" + d,
                "-o",
                str(temp),
            ],
            check=True,
        )
        if hashlib.file_digest(temp.open("rb"), "sha256").hexdigest() != d:
            raise ValueError(f)
        temp.replace(path)
    if (
        not path.exists()
        or hashlib.file_digest(path.open("rb"), "sha256").hexdigest() != d
    ):
        sys.exit("Missing or invalid " + f + ". Use --setup for initial download.")
if args.setup:
    print("Setup complete")
    sys.exit(0)
proc = subprocess.Popen(
    [
        args.llama,
        "-m",
        "model.gguf",
        "--mmproj",
        "mmproj.gguf",
        "-ngl",
        "0",
        "-t",
        "5",
        "-tb",
        "5",
        "-c",
        "1536",
        "-np",
        "1",
        "--reasoning",
        "off",
        "--host",
        "127.0.0.1",
        "--port",
        "8181",
    ]
)
try:
    for _ in range(120):
        if proc.poll() != None:
            sys.exit("llama-server stopped")
        try:
            with urllib.request.urlopen("http://127.0.0.1:8181/health", timeout=2):
                break
        except OSError:
            time.sleep(1)
    else:
        sys.exit("llama-server startup timeout")
    subprocess.run(
        (
            [sys.executable, "batch.py", str(args.photos)]
            + (["--auto-crop"] if args.auto_crop else [])
            if args.photos
            else [sys.executable, "mobile_server.py", *serverargs]
        ),
        check=True,
    )
finally:
    proc.terminate()
    proc.wait()
