import json, time, sys, base64, io
from pathlib import Path
from PIL import Image

sys.path.insert(0, "../VisionHack")
import vision


def infer(path, backend="llama", dish=False, pieces=False):
    im = Image.open(path).convert("RGB")
    im.thumbnail((384, 384))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    prompt = "List visible food components as simple English ingredient names and estimated cooked grams each. One entry per distinct food. Split mixed plates. Ignore dishes and utensils. Do not list hidden ingredients."
    if dish:
        prompt = "Identify the main prepared food visible in the open container. Return its common English dish name and estimated total edible grams for the whole serving. Group repeated pieces into one dish. Exclude packaging, utensils, sauces on the side and closed containers. Return compact JSON."
    if pieces:
        prompt = "Identify the main food in this close-up. Several similar separate pieces may be visible. Choose a specific prepared dish, for example dumplings, idli, boiled eggs, meatballs, bagels, strawberries, or any other food that best matches. Consider shape, seams, texture and serving context. Return one English name and total edible grams for all pieces. Ignore the container."
    schema = dict(
        type="object",
        properties={
            "foods": dict(
                type="array",
                maxItems=1 if dish else 9,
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
    if backend == "ollama":
        msg = vision.local("/api/chat", body, 90)["message"]
    else:
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", 8181, timeout=90)
        payload = dict(
            messages=[
                dict(
                    role="user",
                    content=[
                        dict(type="text", text=prompt),
                        dict(
                            type="image_url",
                            image_url=dict(
                                url="data:image/jpeg;base64,"
                                + body["messages"][0]["images"][0]
                            ),
                        ),
                    ],
                )
            ],
            temperature=0,
            max_tokens=235,
            chat_template_kwargs={"enable_thinking": False},
            response_format=dict(
                type="json_schema", json_schema=dict(name="meal", schema=schema)
            ),
        )
        conn.request(
            "POST",
            "/v1/chat/completions",
            json.dumps(payload),
            {"Content-Type": "application/json"},
        )
        r = json.loads(conn.getresponse().read())
        conn.close()
        if "error" in r:
            raise ValueError(r["error"])
        msg = r["choices"][0]["message"]
    return json.loads(msg["content"])["foods"]
