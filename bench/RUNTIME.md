# Timing Mass Control with optional Qwen review

Run from bench. Follow REPRODUCE.md for setup including both YOLO weights and Nutrition5K photos. Models, executables and photos are external. This standalone command leaves the original app untouched. It defaults to core and llama.cpp. Use overhead photos for the supplied fit.

In a separate terminal use the Qwen3.5 2B Q4_K_M GGUF and matching vision projector. Substitute their actual paths.

```powershell
llama-server.exe -m model.gguf --mmproj mmproj.gguf -ngl 0 -t 5 -tb 5 -c 1536 -np 1 --reasoning off --host 127.0.0.1 --port 8181
```

For default timing or a local camera set run the following from bench. Omit the environment variable to use the first seven held-out photos. Provide one warmup and at least one measured photo.

```powershell
$env:MEAL_PHOTOS='["warmup.jpg","meal1.jpg","meal2.jpg"]'
python runtime_compare.py core llama | Out-File -Encoding utf8 local.jsonl
python runtime_stats.py local.jsonl
```

For the three-way comparison also serve Ollama on its default loopback port with qwen3.5:2b-q4_K_M loaded or available locally. Use the same model and projector files. Remove MEAL_PHOTOS to reproduce the fixed sample.

```powershell
Remove-Item Env:MEAL_PHOTOS -ErrorAction SilentlyContinue
python runtime_compare.py core llama ollama | Out-File -Encoding utf8 all.jsonl
python runtime_stats.py all.jsonl
```

Each row includes image decode, V2, YOLO detection and segmentation, rim eligibility, the overhead Mass Control correction when eligible and calorie lookup. Optional sequential Qwen review includes JPEG encoding, local HTTP and JSON parsing. It never alters the numeric outputs. No UI or ledger time. The first photo warms each mode and is excluded. Order reverses each photo. Small sample, one pass, default backend caches and variable generation lengths. No cold-start comparison or new accuracy claim.

Measured on AMD EPYC 9V74 CPU with llama.cpp b13494 and Ollama 0.40.24. Five requested Qwen threads, one PyTorch thread, 1536 context, greedy decoding, 235-token cap, thinking off. Model SHA256 20cb277f0967ace47b0b5d5658e5e494a88937f7378b74b5a266496400938f4c and projector 5ddf560e34046fd958b2576324f2a9b57d70f297afe6526958d60a23f3bfc20b.
