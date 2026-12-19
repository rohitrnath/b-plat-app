# Reproducing the single-photo study

This experiment is a separate command-line path. It leaves the web app and SQLite log untouched. The output is an unverified review draft. Do not treat it as the amount eaten. The 164-ingredient model supports energy and three macros, with no fibre or micronutrient predictions. User photos stay local.

## Replay without downloading photos

Start in the bench directory with Python 3.12. Install numpy and pandas. Run the commands below. They recompute results from the recorded predictions, metadata and annotations. Scoring never passes reference data into inference. A missing estimate fails the relevant check and contributes the full reference amount to mean absolute error.

```powershell
python -m pip install numpy pandas
python check.py
python compare.py
python side_eval.py
python indian_eval.py
```

## Run on new photos

Use the same directory. For Windows CPU setup install torch and torchvision from the CPU index. setup_data.py downloads the pinned V2 checkpoint and verifies its digest. Ollama and Qwen are needed only for --qwen. All vision operations run locally. An optional full image benchmark must be staged separately. No public model weights are bundled.

```powershell
python -m pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r ../VisionHack/requirements-hybrid.txt pandas requests
python setup_data.py
python predict.py photo.jpg
ollama pull qwen3.5:2b-q4_K_M
python predict.py --qwen photo.jpg
```

The last command emits four alternatives. Average grams keeps V2's detections and averages the two mass estimates only for matching labels. The Union adds mapped Qwen-only ingredients. Neither method is approved for automatic logging. Unknown Qwen terms remain unpriced. The V2 detector has no abstention for unfamiliar cuisines except an empty prediction, so even a confident result can be irrelevant.

## Fresh benchmark

Use a separate copy for a fresh run. Set up both YOLO checkpoints in the VisionHack directory using get_weights.py. Copy weights/india.pt and weights/food.pt to the directory containing both VisionHack and bench. In bench use the following commands. FFmpeg must be on PATH for side views. Back up the supplied logs before regenerating them. qwen.py and iq.py resume existing caches. Move qwen.json and iq.json elsewhere for fresh Qwen inference.

```powershell
python setup_data.py --photos
python net.py
python run.py test side indian
python qwen.py
python iq.py
```

Then repeat the replay checks above. The recorded images are selected by train.txt, test.txt, indian.txt and side.txt. Running download.py or indian.py from scratch can change membership as public files become unavailable. The user.jsonl file holds only detector outputs from the two original photos. Those photos are excluded from every accuracy score. The inference code in run.py uses a full frame, a mirrored copy of the same frame, the highest scoring central food crop with padding, and FoodSeg103 proposals. A missing crop falls back to the full frame. No depth data is used. Inference runs were concurrent on a shared AMD EPYC host. The timings are indicative and should be remeasured sequentially on the target PC.

## How to read the outputs

* global.csv compares seven fast variants on the same 180 images. paired.csv adds Qwen on the first 48 of the fixed list. The details CSVs let you inspect every individual error. group1, group2 and group6 cover 1, 2–5 and 6+ unique positive-weight ingredients. angles.csv compares the identical IDs across two views. indian.csv scores categories as sets and class-agnostic boxes separately.
* V2 uses a torchvision ResNet50, ImageNet colour normalization, direct 320×320 resize, ReLU, sigmoid presence >=0.85 and softplus grams. The weights load strictly. The upstream release has no forward method. ReLU and direct resize had the best micro F1 of six alternatives on 36 training examples. See calibration.txt. These samples may have been used for training. Their scores are excluded from the test results.
* Mean serving holds V2 detections fixed and substitutes the released training mean. Strict uses 0.95. Flip and YOLO crop average probabilities and gram outputs with the original before thresholding. FoodSeg and Qwen support lower the presence threshold to 0.60 only for a matching ingredient. Mask support requires 0.25 confidence. Three votes uses flip averaging with either external vote. Intersection requires both Qwen and V2. All estimates use the V2 energy-consistent density table to prevent database changes from confounding comparisons.
* Qwen in the global comparison predicts ingredient names and grams. The earlier two-dish recipe resolver cannot price arbitrary meals. This new benchmark measures separately mapped ingredient predictions. Unmapped Qwen terms count as false positives in its standalone score and are excluded from nutrition. Exact ingredient IDs include seasonings and hidden ingredients. Matching is stricter than the hackathon's visible dishes. Component grams use relative error <=25% on all truth items, missed items included. The both column concerns total meal mass and calories. Two zero-carb references are counted conservatively as nonpasses for relative carb tolerance. One published record, dish_1556575327, sums to 154 g of items and lists 152 g for the meal. Both source values are retained for their respective tasks.
* Indian category results use a separate prompt restricted to 16 labels and a partial explicit crosswalk for V2 and FoodSeg. Their unsupported categories reduce recall. Mapping is approximate and can inflate or depress results. Each category counts once per image. Class-agnostic YOLO boxes use greedy one-to-one matching at IoU >=0.50. SOHL has no measured mass or calories. Model training overlap with SOHL is unknown.

## Sources

Nutrition5k by Thames et al., CVPR 2021, CC BY 4.0. https://github.com/google-research-datasets/Nutrition5k . Source metadata and split lists included. The seed 1729 ordering skips IDs within 120 seconds of a selected ID to reduce near duplicates. Only accessible overhead RGBs were used. Side images use camera A frame 5 when available. SOHL Multi-Dish Indian Food Detection by SohlHealth, MIT, https://huggingface.co/datasets/SohlHealth/sohl-multidish-yolo-dataset . One variant per filename stem with a seed 55 shuffle. Licence notices are in the dataset cards. V2 config and weights by arunapb, MIT, https://huggingface.co/arunapb/nutriingredientnet-v2 . YOLO model URLs and checksums are in VisionHack/get_weights.py and detect.py. Review third-party licences before distributing models.
