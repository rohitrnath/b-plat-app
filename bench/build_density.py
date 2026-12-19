"""Rebuild density CSV from FNDDS 2021–2023, INDB and transcribed FAO values."""

import csv, json, zipfile, sys, collections
from pathlib import Path

sys.path.insert(0, "../VisionHack")
from extract_usda import FIELDS

US = "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_json_2024-10-31.zip"
FAO = "https://www.fao.org/4/ap815e/ap815e.pdf"
# Reference tags are the codes used by FAO/INFOODS v2.
published = """coffee|Brewed coffee|1|FNDDS 4.1
tea|Liquid tea|1|FNDDS 4.1
milk|Whole liquid milk|1.030|TB
buttermilk|Buttermilk|1.022|DK
yogurt|Plain unsweetened yogurt|1.031|DK
yogurt-alt|Plain unsweetened yogurt|1.06|FNDDS 4.1
orange|Orange juice|1.038|S&W
rice|White rice boiled|0.73|RC
plain-rice|Plain rice cooked with water|0.70|KEN
rice-fat|Rice boiled with fat|0.70|KEN
puffed|Puffed rice|0.1|ASI
noodles|Boiled noodles or pasta|0.59|KEN
noodles-fat|Pasta or noodles with fat|0.80|KEN
macaroni|Boiled short macaroni|0.55|RC
lentils|Small green lentils boiled|0.85|RC
kidney|Dried kidney beans boiled|0.79|KEN
soy|Boiled soybeans|0.79|KEN
soup|Vegetable soup|0.99|KEN
squash|Thick squash and potato soup|1.09|RC
meat-soup|Meat soup|1.04|KEN
sweet-potato|Boiled sweet potato|0.65|KEN
sugar|White sugar|0.88|FNDDS 4.1
oil|Sunflower oil|0.96|RC"""
out = {}


def add(code, food, density, basis, source, ref, measure="", g="", ml="", vals=None):
    out[code] = dict(
        code=code,
        food=food,
        g_per_ml=round(density, 9),
        basis=basis,
        source=source,
        reference=ref,
        measure=measure,
        ref_g=g,
        ref_ml=ml,
        **(vals or dict.fromkeys(FIELDS, ""))
    )


for line in published.splitlines():
    k, n, x, ref = line.split("|")
    add("FAO-" + k, n, float(x), "FAO published", FAO, ref)
raw = json.load(zipfile.ZipFile(sys.argv[1]).open("surveyDownload.json"))["SurveyFoods"]
units = {
    "1 cup": 240,
    "1 cup, cooked": 240,
    "1 cup (8 fl oz)": 240,
    "1 cup, mashed": 240,
    "1 cup, sliced": 240,
    "1 cup, diced": 240,
    "1 cup, shredded": 240,
    "1 cup, cooked, diced": 240,
    "1 cup, pieces": 240,
    "1 fl oz (no ice)": 30,
    "1 fl oz": 30,
    "1 tablespoon": 15,
    "1 teaspoon": 5,
}
checks = []
for r in raw:
    if int(r["foodCode"]) >= 99000000:
        continue
    p = {i["portionDescription"]: i["gramWeight"] for i in r["foodPortions"]}
    m = next((k for k in units if k in p and p[k] > 0), None)
    if not m:
        continue
    v = p[m] / units[m]
    nut = {i["nutrient"]["id"]: i["amount"] for i in r["foodNutrients"]}
    if not (0 < v < 3 and 1008 in nut):
        continue
    key = "US" + str(r["foodCode"])
    add(
        key,
        r["description"],
        v,
        "USDA portion",
        US,
        r["fdcId"],
        m,
        p[m],
        units[m],
        {k: nut.get(i, "") for k, i in FIELDS.items()},
    )
    if m in ("1 cup", "1 cup (8 fl oz)") and p.get("1 fl oz", 0) > 0:
        checks.append(abs(v * 30 / p["1 fl oz"] - 1))
    if (
        m in ("1 cup", "1 cup (8 fl oz)")
        and p.get("1 fl oz", 0) > 0
        and abs(v * 30 / p["1 fl oz"] - 1) > 0.05
    ):
        print("excluded", key)
        del out[key]
ind = {
    i["food_code"]: i
    for i in csv.DictReader(
        open(
            "../VisionHack/data/indian_dishes_nutrition_per100g.csv",
            encoding="utf-8-sig",
        )
    )
}
for c, k in {
    "ASC001": "US92306800",
    "ASC113": "FAO-rice",
    "ASC167": "US41311020",
    "ASC123": "US58160000",
    "ASC122": "US27213010",
    "ASC155": "US41311030",
    "ASC240": "US27146150",
    "ASC246": "US27150320",
    "ASC114": "US58162310",
    "ASC004": "FAO-tea",
    "BFP008": "FAO-coffee",
}.items():
    a = out[k]
    b = ind[c]
    add(
        c,
        b["dish"],
        a["g_per_ml"],
        "INDB recipe + proxy",
        a["source"],
        k,
        a["measure"],
        a["ref_g"],
        a["ref_ml"],
        {x: b[x] for x in FIELDS},
    )
with open("Food-density.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=next(iter(out.values())).keys())
    w.writeheader()
    w.writerows(out.values())
print(collections.Counter(i["basis"] for i in out.values()), len(out))
print(
    "Second-measure consistency within 5%", sum(v <= 0.05 for v in checks), len(checks)
)
