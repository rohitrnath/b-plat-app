from pathlib import Path
import sys, subprocess

root = Path(__file__).resolve().parent
if len(sys.argv) < 2:
    sys.exit("python run.py PHOTO_OR_FOLDER [--auto-crop] [--llama PATH]")
subprocess.run(
    [
        sys.executable,
        str(root / "bench/start_mobile.py"),
        "--photos",
        str(Path(sys.argv[1]).resolve()),
        *sys.argv[2:],
    ],
    check=True,
)
