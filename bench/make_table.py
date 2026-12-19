import zipfile, json, csv, sys

sys.path.insert(0, "../VisionHack")
from extract_usda import FIELDS

rows = {}
for r in json.load(zipfile.ZipFile("../us.zip").open("surveyDownload.json"))[
    "SurveyFoods"
]:
    d = {x["nutrient"]["id"]: x.get("amount") for x in r["foodNutrients"]}
    rows["US" + str(r["foodCode"])] = [
        r["description"],
        [d.get(k) for k in FIELDS.values()],
    ]
for r in csv.DictReader(open("../VisionHack/data/indian_dishes_nutrition_per100g.csv")):
    rows[r["food_code"]] = [r["dish"], [float(r[k]) if r[k] else None for k in FIELDS]]
json.dump(rows, open("nutrients.json", "w"), allow_nan=False)
