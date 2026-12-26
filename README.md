# GDS Placement Audit

A read-only check for repeated GDSII cell placements **within each parent cell**, including coincident placements encoded by overlapping AREFs or mixed SREF/AREF records. It expands placements, not polygons or an entire flattened chip hierarchy, and reports exact database-grid coordinates and multiplicity. The same child referenced by different parents, or with different orientation or reflection, is not counted as a duplicate.

A polygon XOR comparison can miss this kind of redundancy: merged geometry can remain identical even when a layout contains extra instance occurrences. This can be useful when reviewing generated fill layouts and explaining duplicated-reference warnings. It is **not** a DRC/LVS check, a geometry validator, a repair tool, or evidence that every redundant occurrence is a fabrication defect.

## Quick start

Python 3.12+:

```sh
python -m pip install -r requirements.txt
python audit.py examples/fixtures/klayout-0.30.12/skew_a.gds
python audit.py examples/fixtures/klayout-0.30.13/skew_a.gds
```

Exit 0: no repeated supported placements found. Exit 1: repeats found. Exit 2: unsupported/invalid input. The JSON includes raw reference record count, expanded placement count, unique placement count, extra occurrences, duplicate groups and the first 20 example coordinates. The unique-key SHA-256 can help compare sets of supported placements with the same DBU; it is not a geometry or property hash. Inspect the DBU separately. The checker cross-checks raw GDS record/array counts against independent gdstk decoding.

**Scope:** GDSII only, unit magnification, orthogonal rotation/reflection, integer database-grid coordinates (small tolerance for float roundoff). 256 MiB input file and 1,000,000 expanded parent-local placements maximum. Absolute-transform flags, unresolved cell references, malformed framing, unsupported transforms and over-budget inputs fail closed. Does not compare reference properties, distinct child cells with equal shapes, duplicates created only after full hierarchical flattening, or overlapping non-coincident geometry. A repeated placement is an investigative finding; properties may intentionally differ, so no automatic deletion is performed. No OASIS, no PDK-specific claims.

## Native version evidence: duplicate skew-fill placements

KLayout [issue #2492](https://github.com/KLayout/klayout/issues/2492), originally reported by mole99; upstream resolution [PR #2514](https://github.com/KLayout/klayout/pull/2514) by the KLayout maintainer. This independent demonstration uses original synthetic fill geometries. The upstream bug is fixed in KLayout 0.30.13; this project is not the fix.

Linux CPython 3.12, actual KLayout Python API wheels 0.30.12 vs 0.30.13. Files were generated using native `Cell.fill_region` with two different skew grid specifications and an orthogonal control, then decoded with gdstk 1.0.3. All counts below are local placement occurrences, not transistor or chip-level counts.

| Synthetic case | 0.30.12 records / occurrences | 0.30.13 records / occurrences | Extra occurrences old → fixed |
|---|---:|---:|---:|
| skew A | 26 / 555 | 24 / 505 | 50 → 0 |
| skew B | 205 / 438 | 187 / 366 | 72 → 0 |
| orthogonal control | 1 / 460 | 1 / 460 | 0 → 0 |

In each pair the unique placement-key hash agrees; the independent merged fill layer geometry comparison in KLayout yields empty XOR. That demonstrates an instance-multiplicity difference, **not** missing mask geometry or proven electrical failure. The skew cases have more duplicate expanded placements than duplicate array records. Original synthetic GDS files are included, with hashes.

## Reproduce

Using separate Python environments and official KLayout packages, install `klayout==0.30.12` in one and `klayout==0.30.13` in another. Generate each set in a fresh directory using the appropriate environment:

```sh
# in the KLayout 0.30.12 environment
python examples/generate_native.py fresh-old
# in the KLayout 0.30.13 environment
python examples/generate_native.py fresh-new
python examples/verify_geometry.py fresh-old fresh-new
# in the gdstk audit environment
python examples/verify_reports.py fresh-old fresh-new
```

This compares the six exact JSON reports in `evidence/native-comparison.json`. GDS file hashes can differ between generations due to timestamps; the native placement reports are the regression target. No upstream code, dependencies, PDK assets or contributor sample files are bundled. This supports a targeted reproducibility check, not a claim that KLayout 0.30.13 is defect-free.

## Tests

```sh
python -m unittest discover -s tests -v
python examples/verify_reports.py examples/fixtures/klayout-0.30.12 examples/fixtures/klayout-0.30.13
```

Linux Python 3.12 / gdstk 1.0.3 / NumPy 2.5.5 verified; Windows and Python 3.13 CI configuration supplied but not run locally.
