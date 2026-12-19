"""Compute descriptive statistics locally, separate from pourable container estimates."""

import pandas as pd, sys

url = "https://huggingface.co/datasets/purdueviperlab/SimpleFood45/resolve/main/data/metadata.csv"
t = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else url)
t = t.loc[(t.volume_ml > 0) & (t.weight_g > 0) & t.label.notna()].drop_duplicates(
    ["label", "volume_ml", "weight_g"]
)
r = (t.weight_g / t.volume_ml).groupby(t.label).agg(["size", "median", "min", "max"])
print("SimpleFood45 distinct food, volume and mass tuples", len(t))
print(r.round(4))
