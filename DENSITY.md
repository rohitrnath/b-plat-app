# Volume and image calibration

Start in the bench folder. The calculator runs offline with standard Python. It creates a draft only. It does not decide which dish was served or change the web app or ledger.

## Examples

```powershell
python density.py --find biryani
python density.py US27243100 --ml 300
python density.py ASC167 --container V007 --volume 0.5
python density.py ASC001 --container V028 --height 0.5
python density.py ASC021 --ml 100 --sample 210 200
```

Use a confirmed dish code. Pass occupied ml directly or a catalogue ID and one fill measure. Volume means a known fraction of capacity. Height means the fraction from the inside base for supported tapered vessels only. Surface coverage is neither. The last example illustrates a hypothetical 210 g net weight for 200 ml of the same sweet lassi. Replace those values with a tared measurement. No conversion silently assumes 1 ml weighs 1 g.

* US27243100 gives 245 g for 300 ml of chicken biryani. The listed US recipe would give 254.8 kcal. Oil and recipe changes can materially alter energy.
* ASC167 uses a US sambar portion conversion and an Indian nutrient row. Half the volume of a 200 ml katori gives 103.33 g and 100.15 kcal. US41311020 gives the same grams and different energy because it uses its own recipe.
* ASC001 uses milk tea as a density proxy. At half the internal height of tapered paper cup V028, the estimate is 101.07 ml and 101.07 g. Confirm the drink recipe before applying its nutrient values.

## What each table measures

Food-density.csv contains 4,048 USDA FNDDS 2021–2023 estimates, 23 FAO/INFOODS density references and 11 Indian dish mappings. The code, basis and reference fields distinguish them. Nutrients are per 100 g. For USDA rows the reference is the FoodData Central ID. For an INDB recipe it identifies the density proxy. FAO rows provide mass only. Match preparation and packing, including the measure text. A scoop of diced food, a mashed portion and a whole item differ. No reference is a measurement of the food in a new image.

USDA estimates divide serving grams by the approximate NIST kitchen volumes of 240 ml per cup, 30 ml per fluid ounce, 15 ml per tablespoon or 5 ml per teaspoon. This is a cooking convention. A particular vessel can differ. For 285 entries with both a plain cup or 8 fl oz cup and a 1 fl oz serving, 283 agreed within 5%. US91621000 and US91621050 were excluded. This is a consistency check within a source. The reference rows are not independent experiments.

Image-weight-factors.csv reports grams per square centimetre of a bounding rectangle after scale correction. The ECUSTFD food class and boxes are annotations. Estimate the area from width × height in pixels times (2.5 cm / largest coin-box dimension in pixels) squared. Use the matching angle. The coin and food must share a comparable plane. Do not pass this coefficient to the volume calculator. The profile coefficients use all available labelled examples for future predictions. The evaluation excludes the target object from fitting, separately for each angle. The raw mirror's volume column has ambiguous units and is ignored.

SimpleFood45 is a separate research comparison. Its 38 unique nonempty label, weight and volume tuples span 11 classes in the downloaded metadata. Ratios are object g/ml from the supplied volume annotations. Different views with identical tuples are collapsed. This may also merge distinct identical objects. These ratios do not measure bulk packing in a bowl. See volume_stats.txt. No SimpleFood45 photos or metadata are redistributed.

## Weight evaluation

| Comparison | Within 25% | Mean absolute error |
|---|---:|---:|
| ECUSTFD overhead, class median | 127/146 | 20.80 g |
| ECUSTFD overhead, class and scaled area | 130/146 | 17.04 g |
| ECUSTFD side, class median | 126/145 | 20.93 g |
| ECUSTFD side, class and scaled area | 118/145 | 20.72 g |
| Nutrition5K overhead, original V2 | 62/180 | 76.91 g |
| Nutrition5K overhead, area correction | 58/180 | 83.67 g |
| Nutrition5K overhead, equal blend | 60/180 | 79.49 g |

ECUSTFD uses one available annotated frame per object per angle, excludes mixed IDs and covers 19 types. One side view could not be matched. This tests conversion given the label and boxes. It does not test automatic recognition. Per-object results are in ecust_T.csv and ecust_S.csv.

Nutrition5K uses the previously extracted single-image food masks and rim geometry at the overhead station. Training uses 42 single-ingredient photos across 21 classes. Area is measured as percentage points of the entire frame. A dominant prediction must account for 80% or more of predicted mass, have at least two training references and a usable rim. Only 30 of 180 test plates qualified. On those, weight passes fell from 12 to 8. The other 150 retained V2. Calorie passes across 180 fell from 43 to 40. No geometry rule is enabled for auto-save. See area_train.csv, area_profiles.csv, area_test.csv and area_results.txt.

## Replay and sources

Run python test_density.py, python test_catalog.py and python image_mass.py. The image comparison uses NumPy and pandas and reads the recorded features. For rebuilding, run python build_density.py PATH_TO_USDA_ZIP. Run python volume_pairs.py only with network access or pass a local path to the original metadata file. Original source credits also appear in REPRODUCE.md.

* [FAO/INFOODS Density Database v2](https://www.fao.org/4/ap815e/ap815e.pdf)
* [USDA FNDDS 2021–2023 JSON](https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_json_2024-10-31.zip)
* [NIST kitchen equivalents](https://www.nist.gov/pml/owm/metric-si/metric-kitchen/metric-kitchen-cooking-measurement-equivalencies)
* [Nutrition5K, Thames et al.](https://github.com/google-research-datasets/Nutrition5k), CC BY 4.0
* [ECUSTFD, Liang and Li](https://github.com/Liang-yc/ECUSTFD-resized-) via [ai5labsOfficial](https://huggingface.co/datasets/ai5labsOfficial/ecustfd), CSV mirror marked CC BY 4.0. Derived areas, subset selection and comparisons added here.
* [SimpleFood45, Vinod, He, Shao and Zhu, Purdue VIPER](https://huggingface.co/datasets/purdueviperlab/SimpleFood45), research comparison only. See the dataset's noncommercial terms.
