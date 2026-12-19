from net import *
import sys

sys.path.insert(0, "../VisionHack")
from detect import load, detect
import ultralytics.utils.torch_utils as tu

tu.NUM_THREADS = 1
import cv2

cv2.setNumThreads(1)
from region import crop, locate
from PIL import ImageOps


def observe(path, net, seg, det):
    start = time.perf_counter()
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")

    def read(x):
        p, g = net.run(x)
        return [p.tolist(), g.tolist()]

    full = read(im)
    t = time.perf_counter()
    flipped = read(ImageOps.mirror(im))
    u = time.perf_counter()
    boxes = detect(det, im)
    b = locate(boxes)
    roi = read(crop(im, b["box"], 0.12)) if b else None
    v = time.perf_counter()
    masks = detect(seg, im)
    return dict(
        full=full,
        flip=flipped,
        roi=roi,
        boxes=boxes,
        masks=masks,
        seconds=[t - start, u - t, v - u, time.perf_counter() - v],
    )


if __name__ == "__main__":
    net = Net()
    seg = load(Path("../food.pt"))
    det = load(Path("../india.pt"))
    torch.set_num_threads(1)
    for split in sys.argv[1:]:
        ids = (
            Path(split + ".txt").read_text().split()
            if split != "user"
            else [p.name for p in Path("..").glob("*.JPG")]
        )
        with open(split + ".jsonl", "w") as f:
            for j, i in enumerate(ids):
                path = (
                    Path("side", i + ".jpg")
                    if split == "side"
                    else (
                        Path("indian") / i
                        if split == "indian"
                        else (
                            Path("..") / i
                            if split == "user"
                            else Path("images") / (i + ".png")
                        )
                    )
                )
                r = observe(path, net, seg, det)
                print(json.dumps(dict(id=i, **r)), file=f, flush=True)
                if j % 10 == 0:
                    print(split, j, flush=True)
