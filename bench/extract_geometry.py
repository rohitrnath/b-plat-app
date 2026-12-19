"""Obtain the actual union of food masks, and keep a compact replay cache."""

from run import *
from geometry_eval import rows
import base64


def extract(im, model, seg, det, cached=None):
    t = time.perf_counter()
    if cached is None:
        p, g = model.run(im)
        full = [p.tolist(), g.tolist()]
        boxes = detect(det, im)
    else:
        full = cached["full"]
        boxes = cached["boxes"]
    res = seg.predict(im, imgsz=640, conf=0.10, device="cpu", verbose=False)[0]
    mask = np.zeros((180, 240), np.uint8)
    if res.masks is not None:
        raw = res.masks.data.cpu().numpy().max(0)
        # 640 input on both 4:3 and 16:9. Remove vertical letterbox padding.
        h, w = raw.shape
        dy = max(0, (h - round(w * im.height / im.width)) // 2)
        raw = raw[dy : dy + round(w * im.height / im.width), :]
        mask = cv2.resize(
            raw.astype("uint8"), (240, 180), interpolation=cv2.INTER_NEAREST
        )
    return dict(
        full=full,
        boxes=boxes,
        mask=base64.b64encode(cv2.imencode(".png", mask)[1]).decode(),
        elapsed=time.perf_counter() - t,
    )


def path(i, s):
    if s == "user":
        return Path("..") / i
    if s in ("side", "oblique"):
        return Path("side", i + ".jpg")
    return Path("images", i + ".png")


def models():
    model = Net()
    seg = load(Path("../food.pt"))
    det = load(Path("../india.pt"))
    torch.set_num_threads(1)
    return model, seg, det


if __name__ == "__main__":
    m = models()
    for s in sys.argv[1:]:
        saved = rows(s) if s in ("user", "test", "side") else {}
        ids = list(saved) if saved else Path(s + ".txt").read_text().split()
        with open(s + "_geo.jsonl", "w") as f:
            for j, i in enumerate(ids):
                im = ImageOps.exif_transpose(Image.open(path(i, s))).convert("RGB")
                r = extract(im, *m, saved.get(i))
                print(json.dumps(dict(id=i, **r)), file=f, flush=True)
                if j % 20 == 0:
                    print(s, j, flush=True)
