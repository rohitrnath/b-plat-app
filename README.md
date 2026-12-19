# Plate

Local food analysis for Windows. A phone or PC sends one RGB photo to a Python service on the same machine. The service identifies the meal, estimates portions and returns an editable nine-nutrient draft. Nothing is sent to a cloud API.

This repository holds the source, docs, benchmark logs and the demo captures below. Model weights, the llama.cpp runtime, the Python environment and the Nutrition5K test images stay out of git. Restore them from the original bundle and check the hashes in `WEIGHTS.sha256`.

## Demo

Phone walkthrough, about 46 seconds. GitHub plays the file from the repository page; if the player does not start here, open [`output/demo.mp4`](output/demo.mp4).

<video src="output/demo.mp4" controls width="320" poster="output/demo/01-home.jpg"></video>

| Home | Photo ready | Draft result |
|---|---|---|
| ![Home screen](output/demo/01-home.jpg) | ![Photo selected](output/demo/02-photo.jpg) | ![Analysis result](output/demo/03-result.jpg) |

| Edit a row | Totals after the edit |
|---|---|
| ![Editing an ingredient](output/demo/04-edit.jpg) | ![Updated draft](output/demo/05-updated.jpg) |

The clip shows the phone UI on the same Wi-Fi as the PC: open the app, pick a photo, tap **Analyse**, then edit a row. Totals recalculate on the phone. **Save image** writes an annotated PNG; **Save JSON** keeps the original analysis and the edits.

## Sample results

These PNGs are the annotated downloads from live runs. Labels, grams and nutrients are drafts.

| Bowl | Thali | Pizza |
|---|---|---|
| ![Bowl draft](output/01-bowl.png) | ![Thali draft](output/02-thali.png) | ![Pizza draft](output/03-pizza.png) |
| Labelled oatmeal · 333 kcal · 144 g · 19.5 s | Labelled white rice · 60 kcal · 48 g · 2.1 s | Labelled pizza · 394 kcal · 312 g · 1.7 s |

| Puri | Chicken and rice | Mezze |
|---|---|---|
| ![Puri draft](output/04-puri.png) | ![Chicken and rice draft](output/05-biryani.png) | ![Mezze draft](output/06-mezze.png) |
| Labelled puri · 118–1028 kcal · 250 g · 8.7 s | Labelled chicken fried rice · 277 kcal · 173 g · 2.1 s | Labelled fish and tofu · 328 kcal · 266 g · 2.2 s |

The bowl and thali drafts miss most of the visible foods. The puri draft has a wide calorie range because the nutrient profile is uncertain. Treat every result as a starting estimate and edit it before using the numbers.

## Architecture

```mermaid
flowchart TD
    A[Phone camera or file] --> B[Optional manual crop and resize]
    B --> C[Local Python server :8787]
    C --> D[Full-frame V2 predictions]
    C --> E[YOLO boxes and food masks]
    E --> F[Rim check and optional crop]
    D --> G[Select full or cropped V2 predictions]
    F --> G
    F --> H[Check repeated piece centres]
    G --> I[Calibrate grams and infer dish]
    H --> J{Review needed?}
    I --> J
    J -->|Yes| K[Local Qwen vision review :8181]
    J -->|No| L[Finalise portion]
    K --> L
    L --> M[Nutrient lookup and totals]
    M --> N[Edit on phone and export PNG or JSON]
```

1. **Capture.** The browser posts the frame to `/analyse`. Unchanged JPEG, PNG or WebP files up to 12 MB keep their original bytes. Crops and resized frames are JPEG quality 94. The server applies EXIF orientation and converts to RGB.
2. **Localise.** YOLO proposes food boxes. Segmentation supplies a food mask. Auto-crop is off by default. When it is on, a central proposal with 5% padding can trigger a second V2 pass. The full image still supplies rim geometry.
3. **Estimate portions.** Keep V2 ingredients scoring at least 0.85. With a usable rim, Mass Control rescales portions by 0.25–4× while preserving their proportions. Physical volume is not measured.
4. **Review.** Call Qwen when the highest presence score is below 0.95 or repeated pieces are detected. Average grams for matching labels. On a failed call, keep the base estimate.
5. **Count.** OpenCV distance-transform peaks that sit on the food mask can replace a portion with count × grams per piece. Mixed plates need a manual check.
6. **Calculate and edit.** For each nutrient, sum `portion_g × value_per_100g / 100`. Edits stay on the current draft. No meal is written to a ledger.

| Component | Role |
|---|---|
| `india.pt` | YOLOv8 food detector, one class, 640 px |
| `food.pt` | YOLOv8n-seg, 103 classes, 640 px |
| `bench/nutriingredientnet_v2.pt` | NutriIngredientNet V2, 164 ingredients, presence and grams |
| `bench/model.gguf` + `bench/mmproj.gguf` | Qwen3.5 2B Q4_K_M and vision projector |
| `bench/fits.json` | Mass Control ridge fit |
| `bench/nutrients.json` | 6,446 USDA FNDDS and INDB profiles |

Qwen listens only on `127.0.0.1:8181`. The phone talks to the Python server on port 8787.

## Run

Windows 10/11 x64. Use a trusted private Wi-Fi network. The default HTTP server has no login.

### Bundled launcher

Keep `bench\model.gguf`, `bench\mmproj.gguf`, the `.pt` weights and `runtime\llama-server.exe` in place, then:

```powershell
cd D:\Lenskart\b-food_log\plate\Plate-App
.\Start-Plate.bat
```

The first run may install Python 3.12 and the Visual C++ runtime, then pip packages into `.plate-env`. Later runs reuse that environment. Leave the window open. Stop with Ctrl+C.

Open the QR page on the PC:

```
http://127.0.0.1:8787/connect
```

Scan the code from the phone, or open the Wi-Fi URL the page shows. Allow the private-network firewall prompt for ports 8787. Port 8181 stays on loopback.

### Manual start

After `.plate-env` exists:

```powershell
cd D:\Lenskart\b-food_log\plate\Plate-App
$env:PYTHONUTF8 = "1"
$env:YOLO_OFFLINE = "true"
$env:NO_PROXY = "localhost,127.0.0.1"
.\.plate-env\Scripts\python.exe bench\start_mobile.py --llama "$PWD\runtime\llama-server.exe" --host 0.0.0.0
```

HTTPS is required for a full home-screen install. Put `phone.pem` and `phone-key.pem` in this folder, with the Wi-Fi address and `127.0.0.1` in the certificate. The launcher then switches to TLS on its own. See `START-HERE.md` for the mkcert commands.

### Batch a folder

Stop the web server first so port 8181 is free.

```powershell
.\.plate-env\Scripts\python.exe run.py "D:\judge-photos"
.\.plate-env\Scripts\python.exe run.py "D:\judge-photos" --auto-crop
```

Each run writes `runs\<id>\photos.jsonl` and `summary.json`. Read `nutrition` and `nine_totals` for the nine-nutrient draft.

### Use the phone

1. Tick **Manual crop** before choosing a photo if you want to drag a rectangle. Cropping is locked after the photo is chosen.
2. Leave **Auto-crop food** off unless you want the detector to tighten the frame.
3. Tap **Analyse**. Check the dish name, grams and the review warnings.
4. Edit a row, or pick a catalogue food, if the label is wrong.
5. Save the PNG or JSON. The draft is discarded when you leave the screen.

## Benchmark snapshot

180 Nutrition5K overhead images, AMD EPYC 9V74 CPU, warm inference. Startup, upload and display time are excluded.

| Metric | Plate-Nine rerun |
|---|---:|
| Ingredient micro-F1 | 63.76% |
| Weight within ±25% | 68/180 |
| Calories within ±20% | 53/180 |
| Both thresholds | 44/180 |
| Median / P95 | 0.445 / 4.185 s |
| Qwen calls | 22 |

Dish names, piece counts and micronutrients have no independent accuracy scores in that run. Details are in `RESULTS.md`, `AUTO.md` and `NINE.md`.

## What git ignores

| Path | Why |
|---|---|
| `.plate-env/` | Local Python environment |
| `*.gguf`, `*.pt` | Model weights |
| `runtime/` | llama.cpp binaries and installers |
| `bench/images/` | Nutrition5K test photos |
| `runs/` | Batch output |

## More docs

| File | Contents |
|---|---|
| `READ-ME-FIRST.txt` | Short Windows launch notes |
| `START-HERE.md` | Manual Python setup and HTTPS |
| `AUTO.md` | Auto-crop and piece counts |
| `NINE.md` | Nine-nutrient draft and export |
| `CATALOG.md` | Container lookup |
| `DENSITY.md` | Volume and density calculator |
| `CONTAINERS.md` | Portion experiments with vessel geometry |
| `AI-Engineer-Checklist.md` | Readiness notes |
| `VisionHack/README.md` | Earlier Ollama prototype |
