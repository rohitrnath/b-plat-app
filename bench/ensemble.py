"""Inference rules. No access to ground truth."""

from score import names, mu, dens, vocab, np, cfg
import re

aliases = {
    "chicken duck": "chicken",
    "rice": "white rice",
    "mushrooms": "mushroom",
    "fried egg": "eggs",
    "boiled egg": "eggs",
    "egg": "eggs",
    "spinach": "spinach (raw)",
    "beef steak": "steak",
    "pizza slice": "pizza",
    "salad": "mixed greens",
    "greens": "mixed greens",
    "grilled chicken breast": "chicken breast",
    "corn kernels": "corn",
    "green onion": "green onions",
    "lettuce leaves": "lettuce",
    "broccoli florets": "broccoli",
    "tomato": "tomatoes",
    "potato": "potatoes",
    "cucumber": "cucumbers",
    "pepper bell": "bell peppers",
    "carrots": "carrot",
    "sweet corn": "corn",
    "bread slice": "bread",
    "cherry tomato": "cherry tomatoes",
}
index = {n: j for j, n in enumerate(names)}


def match(n):
    s = re.sub(" +", " ", n.lower().strip().replace("_", " "))
    s = aliases.get(s, s)
    return next((index[x] for x in [s, s + "s", s.rstrip("s")] if x in index), None)


def external(q):
    v = np.zeros(len(names))
    unknown = []
    for a in q:
        j = match(a["name"])
        if j is None or not 0 < a["grams"] <= 1500:
            unknown.append(a["name"])
            continue
        v[j] += a["grams"]
    return v, unknown


def predict(r, q=None):
    p, g = np.array(r["full"])
    pf, gf = np.array(r["flip"])
    pc, gc = np.array(r["roi"] or r["full"])
    seg = np.zeros(len(p))
    for b in r["masks"]:
        j = match(b["label"])
        if j is not None and b["score"] >= 0.25:
            seg[j] = 1
    t = 0.85
    base = g * (p >= t)
    pp = (p + pf) / 2
    gg = (g + gf) / 2
    boost = lambda prob, cue: (prob >= t) | ((prob >= 0.60) & (cue > 0))
    results = {
        "V2": base,
        "Mean serving": mu * (p >= t),
        "Flip": gg * (pp >= t),
        "YOLO crop": 0.5 * (g + gc) * (((p + pc) / 2) >= t),
        "FoodSeg": g * boost(p, seg),
        "Flip + FoodSeg": gg * boost(pp, seg),
        "Strict": g * (p >= 0.95),
    }
    if q is not None:
        z, _ = external(q)
        results.update(
            {
                "Qwen": z,
                "V2 + Qwen": g * boost(p, z),
                "Flip + Qwen": gg * boost(pp, z),
                "Three votes": gg * boost(pp, z + seg),
                "Union": np.where(base > 0, base, z),
                "Average grams": np.where((z > 0) & (base > 0), (z + base) / 2, base),
                "Intersection": base * (z > 0),
            }
        )
    return results
