# Container reference for Vision Hack

Open Container-sizes.csv in a spreadsheet, or use bench/containers.json and bench/catalog.py offline. The same 244 entries appear in both files. Each row links to the underlying reference. These are published examples and kitchen equivalents. Local packaging may differ. Sizes are millilitres and millimetres. Blanks mean unavailable. Of 244 profiles, 226 have nominal capacities and 162 list both top and base sizes. A plate diameter is useful for scale only after the plate model has been confirmed.

## Lookup

From bench, run the following with Python 3. No third-party package is required for the catalogue.

```powershell
python test_catalog.py
python catalog.py
python catalog.py "Paper cup" --rim 90
python catalog.py "Paper takeaway bowl" --rim 148 --height 63
python catalog.py --id V028 --volume 0.5
python catalog.py --id V028 --fill-height 0.5
```

Python callers can import search and estimate from catalog. The first command tests the calculator. The second lists the families. The next two find candidates by family and measured dimensions within 2 mm. The last two compare a confirmed volume fraction with an assumed fill height for a 250 ml paper cup. Half the volume is 125 ml. Half the internal height is roughly 101 ml under a straight taper using the published 77 mm top and 52 mm base as proxies. The latter is a geometric approximation. Internal diameters and a measured working capacity are preferable.

## Use in a food log

1. Pick the vessel family. Separate plates, small condiment cups, drinks and covered containers. Avoid logging unused sauce or counting hidden contents. A detected rim in pixels cannot establish a diameter in millimetres from one uncalibrated photo.
2. Use actual dimensions from a calibrated reference, a confirmed vessel profile, or a printed capacity. Retain ambiguous matches. In particular, Pepcom 148 mm bowls can be 600, 750, 1000 or 1250 ml. A single clarification about the printed size is often more informative than choosing by rim alone.
3. Use volume fraction only when supported. For level contents in a tapered cup use fill height measured from the inside base. Surface coverage, ice, foam and heaped food complicate the estimate. Do not infer height from visible area. The calculator excludes plates without capacity and multi-compartment containers from single-serving estimates.
4. Pass --density only with a measured or sourced bulk density in grams per ml for the specific food and preparation. For example, tare a familiar cup and weigh the contents at a measured volume. Grams divided by that volume gives the calibration density. No default gram conversion is supplied.
5. The CLI returns review drafts. Neither the vision model nor the live ledger was changed. These references do not establish an accuracy gain. The earlier labelled results are in CONTAINERS.md.

## Reference quality

Manufacturer measurements can include a lip, shell or raised base. A catalogue capacity may be a serving or nominal size, not a brim measurement. Market guide rows are illustrative. US fluid ounce approximations use 29.5735295625 ml per fl oz. Kitchen equivalents and actual drinking vessels are distinct. The ICMR-NIN C6–C9 capacities are preserved. Their printed dimensions are kept for traceability and excluded from geometry matching because the dimension interpretation is uncertain. Capacity-only rows remain available by family. A compartment tray capacity applies to the whole tray. Verify all entries against the actual local vessel before using them as a physical scale.
