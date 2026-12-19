from pathlib import Path
import concurrent.futures, random, requests, csv
from PIL import Image

base = "https://storage.googleapis.com/nutrition5k_dataset/nutrition5k_dataset/"


def get(p):
    dest = Path(p.split("/")[-1])
    if not dest.exists():
        r = requests.get(base + p, timeout=30)
        r.raise_for_status()
        dest.write_bytes(r.content)
    return dest


def photo(i):
    p = Path("images") / (i + ".png")
    try:
        if not p.exists():
            r = requests.get(
                base + "imagery/realsense_overhead/" + i + "/rgb.png", timeout=35
            )
            r.raise_for_status()
            p.write_bytes(r.content)
        Image.open(p).verify()
        return True
    except Exception as e:
        if p.exists():
            p.unlink()
        return False


if __name__ == "__main__":
    Path("images").mkdir(exist_ok=True)
    rows = {
        r[0]: r
        for n in (1, 2)
        for r in csv.reader(get(f"metadata/dish_metadata_cafe{n}.csv").open())
    }
    for split, N in [("train", 36), ("test", 180)]:
        ids = get("dish_ids/splits/rgb_" + split + "_ids.txt").read_text().split()
        random.Random(1729).shuffle(ids)
        chosen = []
        for i in ids:
            if (
                i not in rows
                or min(map(float, rows[i][1:3])) <= 0
                or any(abs(int(i[5:]) - int(j[5:])) < 120 for j in chosen)
            ):
                continue
            chosen.append(i)
        print(split, len(chosen), flush=True)
        good = []
        with concurrent.futures.ThreadPoolExecutor(12) as pool:
            for j in range(0, len(chosen), 24):
                sub = chosen[j : j + 24]
                good.extend(i for i, ok in zip(sub, pool.map(photo, sub)) if ok)
                print(split, len(good), flush=True)
                Path(split + ".txt").write_text("\n".join(good[:N]))
                if len(good) >= N:
                    break
