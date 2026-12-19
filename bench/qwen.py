import json, time, sys, base64, io
from pathlib import Path
from PIL import Image

sys.path.insert(0, "../VisionHack")
import vision


def infer(path):
    im = Image.open(path).convert("RGB")
    im.thumbnail((384, 384))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    prompt = "List visible food components as simple English ingredient names and estimated cooked grams each. One entry per distinct food. Split mixed plates. Ignore dishes and utensils. Do not list hidden ingredients."
    schema = dict(
        type="object",
        properties={
            "foods": dict(
                type="array",
                maxItems=9,
                items=vision.obj(
                    name=dict(type="string"),
                    grams=dict(type="integer", minimum=1, maximum=1500),
                ),
            )
        },
        required=["foods"],
    )
    body = dict(
        model=vision.MODELS[0],
        stream=False,
        think=False,
        format=schema,
        messages=[
            dict(
                role="user",
                content=prompt,
                images=[base64.b64encode(buf.getvalue()).decode()],
            )
        ],
        options=dict(
            num_ctx=1536, num_predict=235, num_thread=5, num_gpu=0, temperature=0
        ),
    )
    r = vision.local("/api/chat", body, 30)
    return json.loads(r["message"]["content"])["foods"]


if __name__ == "__main__":
    out = Path("qwen.json")
    saved = json.loads(out.read_text()) if out.exists() else {}
    for i in Path("test.txt").read_text().split()[:48]:
        if i in saved:
            continue
        t = time.perf_counter()
        try:
            foods = infer("images/" + i + ".png")
        except Exception as e:
            foods = []
            print(str(e))
        saved[i] = dict(foods=foods, seconds=round(time.perf_counter() - t, 3))
        out.write_text(json.dumps(saved, indent=2))
        print(len(saved), i, saved[i], flush=True)
