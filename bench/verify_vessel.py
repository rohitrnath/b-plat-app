from vessel import portion
from geometry_eval import *

assert portion(200, 0.5) == 100
assert portion(200, 0.5, 0) == 25
assert abs(portion(200, 1, 0.7) - 200) < 1e-6
for a in [(0, 1, 1), (10, -1, 1), (5, 1.1, 1), (float("nan"), 0.3, 0.2), (2, 0.2, 2)]:
    try:
        portion(*a)
    except ValueError:
        continue
    raise AssertionError(a)
for group, splits in [
    ("train", ["train", "trainextra", "oblique"]),
    ("test", ["test", "testextra", "side"]),
]:
    ids = set(Path("rgb_" + group + "_ids.txt").read_text().split())
    for s in splits:
        target = Path(s + ".txt").read_text().split()
        assert (
            set(target) <= ids
            and len(target) == len(set(target))
            and set(target) == set(rows(s + "_rim")) == set(rows(s + "_geo"))
        )
assert not set(rows("test_rim")) & set(rows("testextra_rim"))
assert not set(rows("train_rim")) & set(rows("trainextra_rim"))
print("Vessel formulas, invalid input rejection, membership and overlap passed")
