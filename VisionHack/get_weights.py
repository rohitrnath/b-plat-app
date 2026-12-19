"""Online setup only. No user images or data access."""

import hashlib, urllib.request
from pathlib import Path
from detect import load

base = Path("weights")
base.mkdir(exist_ok=True)
for name, repo in [
    ("india.pt", "Hiren2386/yolov8-Indian-food-detection/resolve/main/best.pt"),
    ("food.pt", "gorkatorres/8_Reto2_0ndAAkin_2526_G1/resolve/main/weights/best.pt"),
]:
    path = base / name
    if not path.exists():
        urllib.request.urlretrieve("https://huggingface.co/" + repo, path)
    load(path)
    print(name, "verified")
