# Plate · AI Engineer readiness

After the one-time dependency, llama.cpp PATH and model setup in START-HERE.md, activate the Python environment. Run from the extracted root.

```powershell
python run.py "D:\judge-photos"
```

A single file also works. Stop the mobile server first to free port 8181. Each run creates runs/<id>/photos.jsonl with scores, ingredient codes, model review, gram and nutrient estimates, timing and exceptions, plus summary.json. An empty draft needs manual review. Results are estimates, never saved meals. The batch timer starts in the Python worker after llama.cpp startup. End RSS covers that worker only.

For the phone UI run python bench/start_mobile.py. For the labelled evaluation run python route_eval.py from bench to reproduce Evaluation.json using the bundled 180 observations. START-HERE.md describes fresh inference. API cost is zero. Electricity assumes 40 W incremental load at INR 8/kWh. The two methods share core time. No successful-log unit cost is claimed.

## Level review against Vision-Hack-Scope.md

The scope defines L3 evidence and grouped L4–L5 goals. It gives no independent L1, L2, L4 or L5 scoring anchors. The lower-level checks and higher-level split below are working interpretations. No judge score is assigned.

| Level | Status and evidence |
|---|---|
| L1 | Demonstrated local RGB input and prediction on CPU. |
| L2 | Demonstrated editable estimates, optional crop and resize, and recorded failures. |
| L3 | Partial across the five parameters below. |
| L4 | Paired comparison, trace and regression below. Reviewed correction replay and full live logging flow still missing. |
| L5 | Unverified on the judge 12-photo set and target hardware. No claim of six useful first-pass logs. |

| Parameter | L3 status in current build | Higher-level evidence or gap |
|---|---|---|
| Job completion ×5 | Partial. Mobile edits and batch results work. | No integrated 12-view pairing, six confirmed saves, daily totals or insight. Batch gives four of nine nutrients. Fibre, iron, calcium, sodium and vitamin C absent. |
| Skills and grounding ×4 | Partial. Inspect code, grams, kcal/g and model scores per item. | No complete visual cue to INDB or USDA recipe trace or batch-default rejection demo. |
| Verification and feedback ×4 | Demonstrated labelled scoring, misses, core and total times. | 180 paired results and trace below. No human-reviewed fix replay on judge data. |
| Actions and guards ×4 | Partial. Invalid fields block valid totals. | No persistent mobile log revision or undo. Older VisionHack ledger evidence is separate. |
| Speed, cost and impact ×3 | Partial. CPU timings, API spend, estimated electricity and worker RSS. | Inference p95 4.49 s already exceeds the 4 s screen target. Intel peak memory, end-to-end queue and 5/6 useful first views unverified. |

## Regression to show live

Find dish_1557937335 in bench/routing.jsonl. Mass Control gave 62.12 g sweet potato. Qwen proposed 100 g. Averaging yielded 81.06 g. Energy moved from roughly 47 to 62 kcal against 47.16 kcal truth, losing a calorie pass. The routed method gained one joint pass overall and no net calorie passes. Keep both predictions visible. The benchmark does not establish separate Indian and global performance or angle consistency.
