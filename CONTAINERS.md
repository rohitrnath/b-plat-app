# Portion estimation with a container reference

The previous ensemble uses V2's density array. The recipe logger separately uses INDB and USDA FNDDS. Those recipe tables were not tested by the ensemble scores. On the 180 overhead photos, 49 weights and 43 calorie estimates passed the same 20% threshold. Using reference total mass with the predicted ingredient proportions raises calorie passes from 43 to 116. Using annotated ingredient IDs and their weights, dropping IDs the model cannot represent, gives 165 calorie passes. This diagnostic uses reference labels only to isolate sources of error.

## Results on 180 overhead photos

| Estimate | Total grams within 25% | Calories within 20% | Both | Mean absolute grams error | Mean absolute kcal error |
|---|---:|---:|---:|---:|---:|
| Original V2 | 62 | 43 | 37 | 76.91 | 114.98 |
| Calibration without geometric predictors | 67 | 53 | 43 | 69.25 | 99.65 |
| Coverage and rim features alone | 55 | 31 | 27 | 88.84 | 142.32 |
| Combined regression | 65 | 53 | 40 | 68.36 | 94.55 |
| Matched reference area scaling | 60 | 41 | 33 | 78.91 | 116.48 |

The 36-image pilot appears in bench/pilot.json. Final calibration used 144 eligible frames from 146 training IDs. The 180 evaluation images are the prior development benchmark. Four additional accessible test photos all failed both tolerances across methods and are recorded separately. The 23 side views correspond to plates in the 180. Only eight were eligible for correction. With 17 eligible side-view training examples out of 34, the combined regression passed weight on 4/23 versus 5/23 for V2 and 6/23 for calibration without geometric predictors. Treat results as exploratory.

## How it works

The generic Indian YOLOv8 model proposes a food region. For free-angle photos this guides the rim search. In the overhead dataset the station supplies a centre and size prior instead. OpenCV scores round and rounded-rectangle outlines against image edges. FoodSeg103 supplies a union of foreground masks. Colour contrast supplements the masks on light tableware. Occupied image area is a proxy for the visible footprint. A mask may include false positives. The usable flag checks edge support, visible rim and area, and does not confirm container identity. The two original photos were used while developing rim fitting. The noodle bowl was identified as round. The dumpling tray was misidentified as round. These personal photos have no ground-truth grams.

The combined ridge model fits log mass using total predicted mass, energy density and predicted item count plus mask, colour, area and shape features. Controls use the same eligibility gate and V2 fallback. Relative ingredient shares are preserved. Corrections are limited to 0.25–4 times V2 mass. Separate empirical standards require a training meal with at least 80% of mass from one item. At inference, the dominant predicted item must account for at least 65% of mass. The reference must match that ingredient, rim shape and approximate apparent area. Median scaled grams use the ratio of visible coverage to reference coverage. This matches visual proxies, not verified vessel dimensions. Only 25 of 180 qualified, and joint passes among those fell from 9 to 5.

## Run inside bench

Install dependencies as in REPRODUCE.md. To replay from recorded features with NumPy only run these commands in order.

```powershell
python verify_vessel.py
python geometry_eval.py
python calibrate.py
python references.py
```

The rows printed by calibrate.py use N, component passes, weight passes, calorie passes, joint passes, gram MAE and kcal MAE. Each split also has a named scores JSON and per-image portions CSV. For new photos prepare V2 and both YOLO checkpoints following REPRODUCE.md. Use the default free-angle mode outside the original overhead setup.

```powershell
python vessel.py photo.jpg
python vessel.py --full-g 200 --height 0.5 --base-ratio 0.7
```

The second command is separate manual calibration. Supply tared full grams of the same food in the same vessel and a verified height fraction. The base-to-rim diameter ratio defaults to 1 for straight sides. For a tapered vessel with similar cross sections, the volume fraction is the height fraction times (base² + base × surface + surface²) divided by (base² + base + 1), where widths are relative to the rim. Use only for level, uniformly packed contents. The example yields 82.5 g. This physical method has formula tests only. No measured vessel dimensions were supplied. No auto-save or change to the live app.

To rebuild geometry caches after restoring the original images, use bench/download.py's photo function for IDs in trainextra.txt and testextra.txt and side.py's getview for oblique.txt. Keep the supplied lists fixed. Run extract_geometry.py then rim.py with split arguments train trainextra test testextra oblique side. Do not rerun the sampling script more.py unless intentionally choosing new examples. Public data attribution and model links are in bench/REPRODUCE.md.
