import os, hashlib
from pathlib import Path

os.environ["YOLO_OFFLINE"] = "true"
os.environ["YOLO_AUTOINSTALL"] = "false"
import torch
from ultralytics import YOLO


def load(path):
    hashes = {
        "food.pt": "f39a5964b77584f5535b683c4799662331e2fd1b6e29c1053d7d3e2e53ec5c2e",
        "india.pt": "ec5ebc1d04a13cd1bce218c96354e9754cfd359e5856adf56f95224f93e50953",
    }
    if hashlib.sha256(path.read_bytes()).hexdigest() != hashes[path.name]:
        raise ValueError("unexpected model")
    return YOLO(str(path))


def detect(model, im):
    r = model.predict(im, imgsz=640, conf=0.10, device="cpu", verbose=False)[0]
    return [
        dict(
            label=r.names[int(b.cls.item())],
            score=round(b.conf.item(), 3),
            box=[round(x, 4) for x in b.xyxyn[0].tolist()],
            mask_fraction=(
                round(float(r.masks.data[i].mean(dtype=torch.float32)), 5)
                if r.masks
                else None
            ),
        )
        for i, b in enumerate(r.boxes)
    ]
