# Plate • smartphone inference

Use the new bench/start_mobile.py entry point. The older VisionHack/app.py is a separate prototype. Windows setup needs Python 3.12, curl and the CPU llama.cpp binaries including llama-server.exe and its DLLs. This run used build b13494 from https://github.com/ggml-org/llama.cpp/releases/tag/b13494. Put its directory on PATH or pass --llama with an absolute executable path.

From the extracted root in PowerShell, first install dependencies and download weights. The bundle excludes weights and executables. Setup uses Hugging Face for both YOLO checkpoints and NutriIngredientNet V2, and the public model registry for Qwen3.5 2B Q4_K_M and its matching vision projector. Ollama is not required.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python -m pip install -r VisionHack/requirements-hybrid.txt requests pandas
.\.venv\Scripts\python bench/start_mobile.py --setup
.\.venv\Scripts\python bench/start_mobile.py
```

Open http://127.0.0.1:8787 on the PC. For smartphone installation use a trusted HTTPS origin. One option is a private LAN with mkcert on the PC. Replace 192.168.1.42 with the PC's Wi-Fi IPv4 address, use a stable address and run from the extracted root. Stop the desktop server before relaunching.

```powershell
mkcert -install
mkcert -cert-file phone.pem -key-file phone-key.pem 192.168.1.42
.\.venv\Scripts\python bench/start_mobile.py --host 192.168.1.42 --cert "$PWD\phone.pem" --key "$PWD\phone-key.pem"
```

Trust the mkcert public root certificate (rootCA.pem under mkcert -CAROOT) on your own phone only if you administer the CA. Never transfer private keys. Alternatively use your existing trusted certificate for the host. Allow the private network connection on TCP 8787 only for trusted devices. The app has no authentication. Keep it off public networks. The model port 8181 stays on loopback.

Open https://192.168.1.42:8787 on the same Wi-Fi. In Safari choose Share → Add to Home Screen. In Android Chrome choose Install app or Add to Home screen. The cached interface opens offline after first visit. Analysis needs the PC running and reachable. No cloud inference. Camera uses the native file picker with rear camera preference. Desktop browsers may show a file chooser.

Check crop **before** choosing a photo. Drag a rectangle, optionally resize and tap Analyse. Cropping is locked for the selected photo. For unchanged JPEG, PNG and WebP files up to 12 MB the browser sends the original file and its metadata to your local PC. Cropped or resized inputs are re-encoded at JPEG quality 94%. Edits change the current draft only. Choosing a known ingredient updates its kcal per 100 g. Enter density yourself for a custom name. Review warnings for unmapped foods. No photo or result is written to a meal log.

## Evaluation

Run from bench using the environment above. python route_eval.py scores the included logs. To regenerate, keep the launcher running, fetch test photos with python setup_data.py --photos then run python route_eval.py --run. This overwrites routing.jsonl. The test is the existing 180 overhead Nutrition5K images, one warmup excluded, single sequential pass. The core timer ends after Mass Control. The routed timer includes that same computation plus the gate and any Qwen round trip. No model startup, browser, network upload or UI delay in the offline benchmark. Browser timing separately includes those user-visible steps after tapping Analyse through rendering.

The gate uses maximum ingredient presence below 0.95, chosen after viewing the score distribution and before running the comparison. This is a heuristic, not a calibrated meal probability. Presence cutoff 0.85. Empty predictions use mapped Qwen foods. Otherwise only shared ingredient grams are averaged. Failures keep the baseline. Review flags cover routed meals, individual scores below 0.95 or an unusable rim. Ranges vary portion by ±35% at fixed recipe, an illustrative assumption. This test set has been used for model selection. Evaluate new foods and phone angles separately.

## CPU results

AMD EPYC 9V74, one PyTorch thread and five llama.cpp threads. See bench/routing.txt and bench/routing.jsonl for scores and per-photo timings.

| Across 180 photos | Mass Control | With routing |
|---|---:|---:|
| Nonempty predictions |169|177|
| Weight within 25% |67|71|
| Calories within 20% |53|53|
| Both |43|44|
| Weight MAE in grams |69.25|66.85|
| Energy MAE in kcal |99.65|95.98|
| Median seconds |0.460|0.467|
| Mean seconds |0.470|0.997|
| P95 seconds |0.565|4.494|

22 calls, 0 exceptions, 13 changed predictions. Ingredient F1 was 63.69% in both. The one extra joint pass is too small to establish a general improvement.
