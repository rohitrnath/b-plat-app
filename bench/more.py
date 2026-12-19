from download import *
from side import getview
from score import labels

if __name__ == "__main__":
    d = labels()
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        for s, n in [("train", 110), ("test", 50)]:
            orig = Path(s + ".txt").read_text().split()
            chosen = orig.copy()
            ids = Path("rgb_" + s + "_ids.txt").read_text().split()
            random.Random(419).shuffle(ids)
            for i in ids:
                if (
                    i in d
                    and min(d[i][1][:2]) > 0
                    and all(abs(int(i[5:]) - int(j[5:])) >= 120 for j in chosen)
                ):
                    chosen.append(i)
            more = chosen[len(orig) :]
            print(s, len(more), flush=True)
            good = []
            for j in range(0, len(more), 24):
                sub = more[j : j + 24]
                good.extend(k for k, b in zip(sub, pool.map(photo, sub)) if b)
                Path(s + "extra.txt").write_text("\n".join(good[:n]))
                print(s, len(good), flush=True)
                if len(good) >= n:
                    break
        sub = (
            Path("train.txt").read_text().split()
            + Path("trainextra.txt").read_text().split()[:44]
        )
        Path("oblique.txt").write_text(
            "\n".join(i for i, b in zip(sub, pool.map(getview, sub)) if b)
        )
