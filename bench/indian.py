import requests, json, random, concurrent.futures
from pathlib import Path
from PIL import Image

base = "https://huggingface.co/datasets/SohlHealth/sohl-multidish-yolo-dataset/resolve/ef83f6636e5d9e0593aeaecae49ef05ef418693a/"


def fetch(name):
    try:
        for f in ("labels/" + Path(name).stem + ".txt", "images/" + name):
            path = Path("indian") / Path(f).name
            if not path.exists():
                r = requests.get(base + f, timeout=40)
                r.raise_for_status()
                path.write_bytes(r.content)
        Image.open(path).verify()
        return bool(path.with_suffix(".txt").read_text().strip())
    except Exception:
        return False


if __name__ == "__main__":
    Path("indian").mkdir(exist_ok=True)
    files = {}
    for row in json.load(open("sohl"))["siblings"]:
        p = row["rfilename"]
        if p.startswith("images/"):
            files.setdefault(p.split(".rf.")[0], Path(p).name)
    ids = list(files.values())
    random.Random(55).shuffle(ids)
    print(len(ids), flush=True)
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        ok = []
        for j in range(0, len(ids), 16):
            sub = ids[j : j + 16]
            ok.extend(k for k, r in zip(sub, pool.map(fetch, sub)) if r)
            print(len(ok), flush=True)
            Path("indian.txt").write_text("\n".join(ok[:48]))
            if len(ok) >= 48:
                break
