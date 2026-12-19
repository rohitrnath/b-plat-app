# Plate · Vision Hack

One RGB still in, one editable food estimate out. All inference goes to a fixed local Ollama endpoint. No external inference, credentials or paid API are used.

## Run on the demo PC

Extract the ZIP and open a terminal inside VisionHack. Use Python 3.10 or newer. Before going offline, install dependencies once if needed with `python -m pip install -r requirements.txt`. Pillow handles uploads. psutil adds system memory measurements. Start the installed Ollama service and check `ollama list` for Qwen3.5 2B Q4_K_M or 0.8B Q8_0. The application can also select their installed 2b and 0.8b tags. It never downloads weights or switches to a remote endpoint. Test with networking off.

```sh
python app.py
```

The app opens on [127.0.0.1](http://127.0.0.1:7860). Use python3 if that is your interpreter name. If the local model is unavailable the screen reports manual review. Restart after starting Ollama. To isolate judging from practice, run `python app.py --home judge` once and use a fresh empty directory for a new session. Starting the demo timer clears the screen queue but preserves the ledger. Use `--small` only with installed 0.8B Q8_0 weights.

For a one-command folder run, use `python app.py "/path/to/new/photos"`. It writes a numbered JSONL file and a timing summary under private. Each file is an independent observation. No batch entries are committed. Exit 1 means at least one photo needs review. Unresolved and unreadable files still appear in order. The CLI skips non-image extensions when a folder is passed.

## Five minutes with the judges

1. Press **Start 5 min demo**. Select 12 stills. Each upload shows up separately. Review trace and timing as they arrive. Neither the filename nor the other view is included in the model request.
2. Check that dishes and quantities make sense. A partial estimate needs a source or weight. Select a suggested row or search the full table by name or code. Use a measured mass if available. Resolve both the food and portion before saving.
3. On the first view select its actual partner and **Confirm pair & log once**. Repeat six times. If a bowl question appears, choose the fill or skip. Any later change is an edit of that meal. The second observation stays separate for scoring.
4. Tap a piece count button or change grams. Check **Food log** for the new day totals and seven dates. Open the entry and test the −500 g write. Check that the guard blocked it and the totals stayed the same. Undo restores the prior revision.
5. Open **Run details** and export the current queue if permitted. Distinguish inference, corrected saves and measured accuracy. Each view has a prediction and a trace. The local private/audit.jsonl file contains the complete event history. Photos are decoded in memory and excluded from this app's database, audit file and export. Ledger and trace files contain food records in plaintext. Keep them private. Do not share the private or judge directory.

## Evaluate

- Run `python eval.py` for the labelled deterministic checks. The exit code is zero only if all pass. The test data are independent of the application.
- Run `python eval.py --labels practice/labels.json` for the original six global development photographs, or `python eval.py --labels practice/rehearsal/labels.json` for an expanded rehearsal containing those six plus six more. These runs overlap. Neither is a locked Indian/global mock.
- Each run creates a new timestamped report under reports. The photo command runs inference once per photo and replays the same observations with Iteration 1. Inspect summary.json for original inference timings and comparison.json for both methods. The first view per meal is used for the useful-log metric. Unknown names, invalid amounts and partial outputs cannot qualify. Exit 1 is expected when the full mock targets are not met.
- Use `python eval.py --replay reports/vision/20261219T062904285815Z/photos.jsonl` for the recorded development comparison without running a model. Replay does not measure inference speed.
- For your own labelled photos, follow practice/labels.json. Place images beside the manifest. Use angle 1 or 2, a stable meal_id and family for related variants, cuisine Indian or global, a source and verified grams. Use grid cells tl, tc, tr, ml, mc, mr, bl, bc, br in reading order. Freeze accepted names before scoring. Resolve ties manually outside the automatic score. To open a separate locked 12-photo mock once, use `python eval.py --labels mock/labels.json --split mock --unlock-mock`. This writes a local marker. Keep a separate manifest for the mock and never label judge photos using model guesses.

## What to inspect

- food.py and data hold exact lookups, reviewed aliases, portion rules, and per-100 g records. Source units and FDC IDs are retained. No extra oil is imputed.
- vision.py processes one orientation-corrected still per call. Corrupt, animated, oversized, dim or nearly blank files go to review. The text returned by the model is reduced to food vocabulary and controlled fields.
- guard.py checks portions, units, revisions, action type, source and all nine independently recomputed totals. ledger.py alone commits and stores immutable observations. User corrections are provisional evidence. Never replace weighed truth with edits.
- The demo timer, submission clock and latency checks are engineering indicators. The 300-second demo limit flags expiry without deleting results. The ₹0 figure is API spend only. Electricity, labour and hardware costs are unmeasured. The Python process peak excludes Ollama. Inspect model size and CPU execution separately.

## Reading a review result

A broad USDA category is labelled unspecified and has a **Confirm** button. It uses the exact quantity-unspecified field in the USDA table. Confirm only if the category and displayed amount match the food. Otherwise search for a specific recipe or enter a verified amount. That provisional number is excluded from automatic success. An incomplete meal may show the nutrients for its known items only. Never treat those as final totals.

The latest local corrections can be inspected with `SELECT * FROM correction_review` in the SQLite log. The review view includes edits and corrected drafts at save time. No model training or automatic truth updates occur.

## Intel test before judging

Disconnect external networking while keeping loopback active. Start the app, open Run details, and upload a thali, a bowl and a global plate in one queue. Inspect the CPU model, RAM, model digest, swap and cpu_only flag after the run. A null flag means unverified. Repeat on each available PC. If swapping occurs or the warm median is over ten seconds, compare the small model on the same files, checking retained names and dishes. Do not claim CPU-only operation from a model tag alone.
