# Vision Hack | Which ensemble helps?

**Use the current dish-and-count flow for the glasses demo. Keep NutriIngredientNet V2 experimental.** The strongest combined mass and calorie result on the 48-photo comparison came from averaging quantities for shared ingredients. It passed just 13 meals. Combining predictions indiscriminately increased calorie passes while hurting mass accuracy.

## Same 48 Nutrition5k overhead images

A mass pass is within 25% of total meal weight. A calorie pass is within 20% of published meal energy. Both means the same meal passed both checks. F1 is micro ingredient identification across all components, including hidden ingredients.

| Method | F1 | Mass | Calories | Both | Mean absolute kcal error |
|---|---:|---:|---:|---:|---:|
| Qwen 3.5 2B ingredient prompt | 21.8% | 21 | 9 | 5 | 97.43 |
| V2 | 63.0% | 15 | 14 | 10 | 79.89 |
| V2 with Qwen support | 63.3% | 14 | 14 | 9 | 75.41 |
| V2 averaged with its mirror, with Qwen and FoodSeg support | 62.9% | 16 | 13 | 9 | 73.83 |
| Union, adding mapped Qwen-only foods | 61.4% | 11 | 16 | 7 | 75.03 |
| Average grams on matches, keep V2 food list | 63.0% | 17 | 15 | 13 | 75.77 |
| Keep only shared ingredients | 21.9% | 3 | 4 | 2 | 152.40 |

Averaging matched estimates gained one calorie pass. Its 95% paired bootstrap interval for the pass-rate difference versus V2 spans −12.5 to +16.7 percentage points. The comparison is exploratory. The subset is part of the 180 photos and there is no independent validation of the winning strategy.

## Wider checks

* Across 180 held-out overhead images, V2 detected 743 of 1,171 ingredient entries. It made 419 false positives. Only 222 of 1,171 items fell within 25% of their measured grams. There were 11 empty predictions. Total mass passed 62/180, energy 43/180 and both 37/180. Mean absolute errors were 76.91 g and 114.98 kcal. The 70 single-component, 46 two-to-five component and 64 more complex plates had ingredient F1 of 79.5%, 65.0% and 62.3%.
* V2 plus a YOLO crop passed both on 26/180. Mirroring passed 37/180, the same as V2, despite a small F1 increase. FoodSeg support also passed 37/180. V2's mean-serving baseline passed 28/180.
* The 23 paired side views are additional photos of the same meals. V2 ingredient F1 fell from 65.8% overhead to 46.4% at an angle. Calorie passes fell from 5 to 1. Only 6 pairs were within 10% of their mean calories.
* On 48 SOHL images, at confidence 0.18, the generic food detector matched 80 of 197 boxes at IoU >=0.50. Among the first 24 images, Qwen reached 21.0% category F1 and merging Qwen, V2 and FoodSeg reached 24.5% (20 hits, 91 predictions and 72 reference categories). These are different classes and tasks from Nutrition5k. The limited crosswalk penalizes unsupported foods. No gram or calorie reference exists for this set.
* The two original photos stayed out of scoring. The new ingredient prompt returned rice cake for the dumplings and fried rice plus chicken for the noodles. V2 returned no dumpling estimate and predicted a 95 g, 60 kcal combination of vegetables, tofu and seasonings for the noodle bowl. There was no shared label on either image. Both drafts require review. Keep the earlier full-photo dish prompt and visible count evidence.
* Shared AMD EPYC CPU, no external inference charges. Median V2 full-frame step was 0.26 s and median Qwen ingredient call was 4.25 s. The Qwen call alone exceeded the four-second target on median. This is not an Intel end-to-end benchmark.

See bench/REPRODUCE.md for execution, caveats and source credits. bench/scores.txt gives the full replay. bench/paired-details.csv and bench/angles-details.csv show individual misses. The scripts keep draft outputs separate from the production meal log.
