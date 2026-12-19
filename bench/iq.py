from qwen import *


def run():
    path = Path("iq.json")
    out = json.loads(path.read_text()) if path.exists() else {}
    for i in Path("indian.txt").read_text().split()[:24]:
        if i in out:
            continue
        im = Image.open("indian/" + i).convert("RGB")
        im.thumbnail((384, 384))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=90)
        classes = [
            "Indian flatbread",
            "curry",
            "rice",
            "dry vegetables",
            "snack",
            "sweet",
            "accompaniment",
            "dal or sambar",
            "drink",
            "eggs",
            "fish",
            "fruit",
            "pasta",
            "salad",
            "soup",
            "South Indian breakfast",
        ]
        prompt = "List only the distinct food categories visible in the meal. Use the closest matching labels. Do not guess hidden ingredients."
        schema = vision.obj(
            labels=dict(type="array", maxItems=10, items=vision.enum(classes))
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
                num_ctx=1536, num_predict=120, num_thread=4, num_gpu=0, temperature=0
            ),
        )
        t = time.perf_counter()
        try:
            res = json.loads(vision.local("/api/chat", body, 30)["message"]["content"])[
                "labels"
            ]
            pred = sorted(set(classes.index(x) for x in res))
        except Exception:
            pred = []
        out[i] = dict(labels=pred, seconds=time.perf_counter() - t)
        path.write_text(json.dumps(out, indent=2))
        print(len(out), i, pred, flush=True)


if __name__ == "__main__":
    run()
