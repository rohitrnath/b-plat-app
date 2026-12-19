from compare import *
from ensemble import match
import hashlib


def validate():
    train = set(Path("rgb_train_ids.txt").read_text().split())
    test = set(Path("rgb_test_ids.txt").read_text().split())
    chosen = Path("test.txt").read_text().split()
    assert (
        len(chosen) == len(set(chosen)) == 180
        and set(chosen) <= test
        and not set(chosen) & train
    )
    assert set(Path("train.txt").read_text().split()) <= train
    assert len(set(Path("indian.txt").read_text().split())) == 48
    assert len(set(Path("side.txt").read_text().split())) == 23
    assert len(names) == 164
    assert np.max(abs(dens[:, 0] - dens[:, 1:] @ [9, 4, 4])) < 1e-4
    x = np.zeros(len(names))
    j = names.index("broccoli")
    x[j] = 1
    r = dict(full=[x, x * 50], flip=[x, x * 50], roi=None, masks=[])
    q = [dict(name="broccoli", grams=100)]
    pred = predict(r, q)
    assert pred["Average grams"][j] == 75 and pred["Union"][j] == 50
    assert match("unknown food") is None
    assert (
        score(["x"], {}, dict(x=({vocab[j]: 50}, np.r_[50, 50 * dens[j]])))["both"] == 0
    )
    assert (
        score(["x"], {"x": x * 50}, dict(x=({vocab[j]: 50}, np.r_[50, 50 * dens[j]])))[
            "both"
        ]
        == 1
    )
    for s in ["test", "indian", "side", "user"]:
        for r in readset(s).values():
            p, g = np.array(r["full"])
            assert (
                len(p) == 164
                and (g >= 0).all()
                and np.isfinite(g).all()
                and (p >= 0).all()
                and (p <= 1).all()
            )
    print(
        "Membership, projection, fusion, error accounting and prediction checks passed"
    )


if __name__ == "__main__":
    validate()
