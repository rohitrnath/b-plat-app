# Vision Hack · Plate
*19 December 2026 · Local CPU rehearsal · Qwen3.5 2B Q4_K_M*

**51/51 labelled software checks passed.** The build takes new RGB files, prepares editable estimates and saves reviewed meals. The main limitation is recognition. Just 1/6 first views were useful without intervention.

## What passed in the browser

The 12-view queue used 12 independent calls in 70.4 seconds and spent ₹0 on APIs. 2/12 views were ready without review. 8/12 showed at least a partial estimate, including 6 provisional views with broad food categories. Those provisional views cannot be logged without confirmation.

The scripted test used the annotated grams and selected table rows to correct each first view. It paired the six meals, saved each once, checked an attempted −500 g edit against unchanged daily totals, then edited and undid an entry. Its 74.1 seconds include automated clicks. A person's completion time remains unmeasured.

## Automatic performance before edits

| Check | Observed | Target |
|---|---:|---:|
| Found by unique region | 7/12 | ≥90% |
| Acceptable name among matches | 4/7 | ≥85% |
| Grams within 25% | 2/12 | ≥80% |
| Calories within 20% | 2/12 | ≥10/12 |
| Each macro within 25%, protein / carbs / fat | 2 / 2 / 2 of 12 | ≥10 each |
| Angle pairs within 10% | 1/6 | ≥5/6 |
| Useful first view | 1/6 | ≥5/6 |
| Recorded blockers | 0 | 0 |
| First view from cold start | 11.39 s | Report separately |
| Warm median / p95 | 5.18 / 7.50 s | p95 ≤4 s |
| Queue elapsed | 70.41 s | ≤120 s |

The development replay used six images. The new portion method improved calorie passes from 0 to 2, gram passes from 0 to 2 and consistent pairs from 0 to 1. Both passing images showed the same meal. Replaying the original evidence required no extra vision calls.

## Limits of this result

The expanded rehearsal consists of two Nutrition5k RGB frames per global meal and includes the development images. The blind mock and judge scores remain unmeasured. Each meal contains one annotated dish. Ground truth nutrition is a reference calculated from the labelled food row and annotated mass. Independent nutrient measurements were unavailable.

Indian food accuracy, a locked mock, Intel i5 and i7 speed, total system peak RAM, incremental electricity cost and a human five-minute demo remain unverified. The run used AMD EPYC 9V74 80-Core Processor with 9.73 GiB RAM. Ollama reported CPU-only execution. The app peak of 29.6 MiB excludes the model server.

## Evidence in the archive

- VisionHack/reports/rehearsal-1797662982/results.jsonl holds the original per-view labels, estimates, errors and steps.
- VisionHack/reports/rehearsal-1797662982/queue.json and demo.json hold browser measurements and correction checks.
- VisionHack/reports/rehearsal-1797662982/audit.jsonl records the decisions and edits.
- VisionHack/reports/history.jsonl tracks software checks, including pre-build failures.
- VisionHack/DECISIONS.md records the scope cuts and rejected experiment.
