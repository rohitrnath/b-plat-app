# Vision Hack • two-photo experiment

Run this experiment separately from the meal logger. The original app remains available via app.py. The experiment always produces a review draft. It never commits to the ledger. The package includes test results and a USDA extract. Keep the original JPEGs locally.

## Windows setup

Use Python 3.12 in a new virtual environment. With Ollama already running, run these commands in the extracted VisionHack directory. The setup downloads public weights and packages. Skip the pull if the model is already installed.

```powershell
python -m pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-hybrid.txt
python get_weights.py
ollama pull qwen3.5:2b-q4_K_M
```

Copy the originals into the current folder. After setup the run can be done with networking off. Keep Ollama on localhost.

```powershell
python eval.py
python test_hybrid.py
python hybrid.py img_20261218_210131.JPG img_20261218_210305.JPG --out my-run.json
python photo_eval.py my-run.json
```

To compare the smaller local model set `$env:MEAL_MODEL="qwen3.5:0.8b-q8_0"` after installing it. To test the alternative crop and single-item prompt use `--mode crop`. The JSON contains latency, detector proposals, segmentation labels, piece centres, semantic output, nutrition scenarios and review flags. Step timings exclude initial model imports and YOLO construction. The first photo can include Ollama model loading. Check results before sharing as local filenames and model outputs are included.

## What the experiment covers

* One prominent main dish per photo. Detector candidates need a centre away from the edges and a score of at least 0.18. This exploratory threshold was chosen after inspecting predictions. It admits a weak 0.206 candidate. It is unsuitable as a production confidence threshold.
* Full mode keeps the scene for Qwen. A coarse spatial check matches its grid position against the YOLO box with 0.18 tolerance. FoodSeg103 runs on the padded crop for diagnostics only. Its masks cannot give a scale in grams. OpenCV finds local maxima inside bright pieces on a contrasting liner. It can fail on touching pieces, a bright plate, low contrast or glare.
* Nutrition estimates are limited to noodles and dumpling-like dishes. The script uses a proxy recipe and an assumed serving size, with three sensitivity scenarios. Ingredient composition, filling and oil can change calorie density outside these scenarios. The second photo's closed box, the drinks, sauce and garnishes are excluded. If the preparation is fried or the dish is soup, reject these proxies.
* The two manually labelled examples are development checks. A major failure is the wrong broad family, wrong count or box IoU below 0.5. A write of an unverified meal is a blocker. To score a measured reference add a reference object with grams and kcal to the corresponding output record before calling photo_eval.py. Tolerances are 25% and 20%. Keep these labels out of inference.
* Source files for the two YOLO checkpoints are listed in get_weights.py. Checkpoint digests are pinned in detect.py. Review model and Ultralytics licence terms before redistribution. USDA FNDDS 2021–2023 comes from https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_json_2024-10-31.zip and is reproducible via extract_usda.py. The original README and scorecard refer to the earlier application baseline.

## Recorded runs

On an AMD EPYC 9V74 CPU, results.json contains the isolated 2B run. Both predicted families and counts matched the two visual labels. Box IoU was 0.832 for dumplings and 0.934 for noodles. The first run took 13.71 s and the warm one took 6.50 s. Neither met the four-second goal. The smaller model in small.json proposed rice balls and pan/food. Both went to review without calories. The earlier cropped_trial.json used a different prompt and crop. It proposed mochi and timed out on the noodles during concurrent testing. The experimental shared_cpu.json used generic lo mein at 121 kcal per 100 g. The final version uses chicken lo mein at 130 when the model explicitly predicts chicken, so the two-cup scenario changed from 484 to 520 kcal. The chicken identity still needs confirmation.

No independent test split, measured weights or restaurant calorie labels were available for these photos. The script does not estimate the amount consumed. The full experiment is independent of the six-meal demo queue.
