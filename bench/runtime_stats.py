import json, statistics, sys
from pathlib import Path

rows = [
    json.loads(line)
    for line in Path(sys.argv[1]).read_text(encoding="utf-8-sig").splitlines()
    if line.startswith("{")
]
groups = {}
values = {}
for row in rows:
    if row["warmup"]:
        continue
    if "error" in row:
        raise RuntimeError(row)
    key = row["image"]
    result = (row["grams"], row["kcal"])
    assert values.setdefault(key, result) == result
    groups.setdefault(row["mode"], {})[key] = row["seconds"]
for mode, data in groups.items():
    assert set(data) == set(values)
    print(
        mode,
        len(data),
        "median/mean seconds",
        round(statistics.median(data.values()), 3),
        round(statistics.mean(data.values()), 3),
    )
if not groups:
    raise ValueError("Missing timed rows")
