from compare import *


def side():
    ids = Path("side.txt").read_text().split()
    assert ids and set(ids).issubset(set(Path("test.txt").read_text().split()))
    a, x = evaluate(ids, readset("test"), labels())
    b, y = evaluate(ids, readset("side"), labels())
    for z in (a, b):
        print(z[["method", "N", "F1", "mass25", "kcal20", "kcalMAE"]].round(3))
    pairs = x.merge(y, on=["id", "method"], suffixes=["_top", "_side"])
    for col in ["grams", "kcal"]:
        l = pairs[col + "_top"]
        r = pairs[col + "_side"]
        pairs[col + "_consistent"] = (l > 0) & (r > 0) & (abs(l - r) <= 0.05 * (l + r))
    pairs.to_csv("angles-details.csv", index=False)
    combined = a.merge(b, on="method", suffixes=["_top", "_side"]).merge(
        pairs.groupby("method")[["grams_consistent", "kcal_consistent"]]
        .sum()
        .reset_index(),
        on="method",
    )
    combined.to_csv("angles.csv", index=False)
    print(combined[["method", "kcal_consistent"]])


if __name__ == "__main__":
    side()
