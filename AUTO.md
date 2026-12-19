# Plate • automatic crop and piece estimates

## Start

After completing the one-time setup in START-HERE.md, launch the web app with the following command from the extracted folder.

```powershell
python bench/start_mobile.py
```

Open the app and select a photo. Tick Auto-crop food before Analyse. You can turn it off and analyse the same photo again. Manual crop still requires its own checkbox before photo selection. When both are enabled, automatic localisation runs inside your manual selection. The preview after inference shows the region used. The image download includes numbered markers. JSON stores the original model response and edits separately. The original auto crop is [left, top, right, bottom] in the submitted, possibly resized frame. Marker coordinates are fractions of the resulting crop.

If the model identifies the wrong food, select a matching entry in the piece editor, check the grams per piece, and apply the change to the first row. Check for additional ingredients before accepting a total. A suggestion such as six idlis can be changed to six steamed dumplings without losing the count. Edits are local to the draft.

To run a folder, stop the web server and run the following command. Omit --auto-crop to disable automatic cropping. Recognition and counting still run on the supplied frame.

```powershell
python run.py "D:\judge-photos" --auto-crop
```

See runs/<id>/photos.jsonl. Use nutrition and nine_totals for per-item values and displayed totals. The trace contains dish, dish_source, crop, centres, count, unit_g, piece and timings. The older four-value totals field covers mapped ingredients only.

## Recognition and counting

The detector selects a central food proposal with 5% padding. Strong separate proposals, poorly supported regions and some losses of high-confidence ingredients cause a full-frame fallback. The original image supplies rim geometry. An accepted crop gets a second NutriIngredientNet pass. The meal label is inferred from the ingredient combination, with Qwen dish recognition when a count proposal is present or mapped food is absent. Generic descriptions can be wrong or incomplete. Ingredient probabilities are not calibrated portion confidences.

A distance transform locates repeated centres on light or dark backgrounds. The centres must survive a border trim and lie on the food mask. These are geometric hypotheses, not a trained instance segmentation model. A matched countable class can replace the estimate with a single food, so mixed plates require review. Supported groups and initial g per piece are steamed dumplings 25, idli 25, dhokla 40, boiled eggs 50, bagels 95, waffles 35, strawberries 12 and meatballs 28. The first three use serving rows US58112510, ASC144 and ASC474. The others are adjustable demonstration assumptions. High contrast, similar shape and little overlap are important. The counter abstains on isolated single pieces. A visible candidate count alone does not trigger a weight override.

## Audit the experiment

Run python auto_report.py from bench to regenerate the summary and paired CSV from raw logs without a model server. See Auto-Scores.json and Auto-Comparison.csv. The archived Evaluation.json predates auto crop. To repeat model inference, install weights and test photos per START-HERE.md, place the two original JPG files in the project root and run llama-server as in bench/RUNTIME.md. From bench run python compare_auto.py champion and then python compare_auto.py auto. These commands overwrite their matching logs. The public data and the two original JPEGs are external to the source archive. The separate HTML report embeds the two photos for offline review.

The previous published run used the earlier ingredient fallback. The fresh comparator is Plate-Nine without any automatic crop. The new run enables auto crop and dish/count logic. Independent sequential CPU runs use one warmup, then the two phone files, then the same 180 held-out overhead files. Phone photos are excluded from aggregate scores. Unchanged JPEG, PNG or WebP photos up to 12 MB are sent as original files, including any embedded metadata, to your local inference PC. Manual crops, resized or converted images use JPEG quality 94% and can yield different results. API spend is zero. Electricity is a scenario at 40 W additional load and INR 8/kWh. Inference timings exclude startup and UI, and the server ran on an AMD EPYC 9V74 with 5 requested Qwen threads. Do not extrapolate to Intel performance.

The main historical scores use the mapped ingredient vector, including zero credit for empty vectors. The CSV separately shows draft estimates including tentative unmapped foods. The additional display calorie pass requires both endpoints within ±20%. The benchmark has ingredient and nutrient truth, not a validated dish-name or instance-count target. During development a pale plate produced false peaks. A mask and foreground-area check was added after reviewing that example. The final benchmark is exploratory, not independent validation. Retest on new plates before enabling by default.
