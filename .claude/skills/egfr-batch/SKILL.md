---
name: egfr-batch
description: Batch-compute eGFR with the published CKD-EPI 2021 equations from a CSV of age, sex and creatinine, with the creatinine unit (mg/dL or umol/L) declared explicitly — the tool refuses to guess it. Optionally adds cystatin-C eGFR, Cockcroft-Gault and de-indexed values. A separate paediatric mode (--paediatric-schwartz) computes the bedside Schwartz equation (Schwartz et al. 2009) for under-18 rows from height and creatinine. Use when asked to calculate eGFR for a cohort or CSV file, run one CKD-EPI calculation, compute a child's eGFR with the Schwartz equation, or convert creatinine units for eGFR. Not for general lab-unit conversion (use labunits), child growth z-scores (use growthz), de-identification checks (use safeharbor-check), or randomisation lists (use blockrandom). Research/educational only; not a medical device.
license: MIT
compatibility: Requires Python 3.10+, standard library only, no dependencies. Installing needs network access to GitHub; the tool itself runs fully offline and files never leave the machine.
---

# egfr-batch

## What this tool does

egfr-batch computes eGFR for a CSV of people with the published CKD-EPI
2021 equations (creatinine, and creatinine–cystatin C where cystatin C is
given), returning the same CSV with the results, the converted creatinine
actually used, and a per-row column naming the exact equation behind each
number. It refuses to run unless the creatinine unit is declared: mg/dL
and µmol/L differ by a factor of 88.4, and a guessed unit silently
corrupts every row. For children, a separate `--paediatric-schwartz`
mode computes the bedside Schwartz equation (Schwartz et al. 2009,
eGFR = 0.413 × height (cm) / creatinine (mg/dL)) for under-18 rows
only; the two modes refuse each other's ages and never mix in one run.
It does arithmetic only — no diagnosis, no staging, no interpretation.

## Install

```bash
pip install egfr-batch
```

From source: `pip install git+https://github.com/RakTikoo/egfr-batch`

This provides the `egfr-batch` command. Verify an install with
`egfr-batch check` (recomputes a published worked example; prints PASS).

## Run

```bash
egfr-batch convert patients.csv --scr-unit mg/dL --scys-unit mg/L --cockcroft-gault --cg-weight actual --deindex --out patients_egfr.csv
egfr-batch single --age 60 --sex F --scr 106 --scr-unit umol/L --scys 1.2 --scys-unit mg/L
egfr-batch convert children.csv --scr-unit mg/dL --paediatric-schwartz --out children_egfr.csv
egfr-batch single --age 8 --scr 0.6 --scr-unit mg/dL --height-cm 128 --paediatric-schwartz
egfr-batch convert patients_semicolon.csv --scr-unit mg/dL --delimiter ";" --out patients_egfr.csv
```

- Input columns are `age`, `sex` (`F`/`M`), `creatinine`, plus optional
  `cystatin_c`, `height_cm`, `weight_kg`, `scr_unit`, `scys_unit`.
- `--scr-unit` is required unless the CSV declares the unit in a
  `scr_unit` column: `mg/dL` or `umol/L`. Every row of the column must
  carry the same unit; mixed units or a flag/column disagreement are
  refused with exit 2. µmol/L values are converted with the NIDDK factor (÷ 88.4); the value used is written to every row as `scr_used_mg_dl`.
- If any row has cystatin C, its unit must be declared with
  `--scys-unit mg/L` or a `scys_unit` column (same one-unit-per-file
  and agreement rules; only checked when cystatin C values are present
  and not used by the paediatric mode).
- `--cockcroft-gault` requires an explicit `--cg-weight` of `actual`,
  `ideal` or `adjusted`; the weight used is recorded per row.
- `--deindex` adds eGFR in mL/min using Mosteller BSA; it needs
  `height_cm` and `weight_kg` on every row.
- `--delimiter` names the input field separator as one character (a
  comma by default); it is declared, never sniffed. Semicolon files
  need `--delimiter ";"`, and longer values are refused with exit 2.
- `--height-unit cm|in` (default `cm`) and `--weight-unit kg|lb`
  (default `kg`) declare the units of the `height_cm` and `weight_kg`
  columns. Non-default values are converted before any formula uses
  them (1 in = 2.54 cm; 1 lb = 0.45359237 kg) and named in the summary;
  other values are refused with exit 2.
- `--paediatric-schwartz` switches to the bedside Schwartz equation:
  under-18 rows only, `height_cm` required on every row, `sex` not
  used (the equation has no sex term), result column
  `egfr_schwartz_ml_min_1.73m2` with its own provenance column. The
  adult options (`--scys-unit`, `--cockcroft-gault`, `--deindex`) are
  refused in this mode.

## Reading the results

Exit code `0` means the run computed. The summary states the declared
unit, which equations ran on how many rows, the Cockcroft-Gault weight
choice, and the output file. Output values are rounded to 1 decimal
place (`scr_used_mg_dl` keeps 4, so the conversion is auditable), and
each result column is paired with a provenance column naming its
equation and version.

Exit code `2` means the tool refused and **no output file was written**:
a missing creatinine unit (neither `--scr-unit` nor a `scr_unit`
column), a `scr_unit` column with a mixed, empty, unknown or
flag-disagreeing unit, a `scys_unit` column with an empty, unknown or
flag-disagreeing unit when cystatin C values are present, cystatin C
without `--scys-unit` or a `scys_unit` column, an age under
18 or over 130 in adult mode, an age of 18 or over (or a mixed-age
file) in `--paediatric-schwartz` mode, a missing height in paediatric
mode, a missing, non-numeric or non-positive value, or
Cockcroft-Gault without a declared weight choice. One bad row refuses
the whole run, with the row number in the error — there is no partial
output to misread.

## Limits

- **Research and educational tool only. Not a medical device.** This
  tool does published-formula arithmetic only — it does not diagnose,
  stage, or interpret anything. Verify any result before clinical use.
- Arithmetic only, by design: no CKD staging, no diagnosis, no
  reference-range flagging, no interpretation. What a number means for a person is a clinical judgement this software does not make.
- Two populations, two equations, never mixed: the adult CKD-EPI 2021
  equations refuse ages under 18; the bedside Schwartz mode refuses
  ages 18 and over. The Schwartz equation was derived in children aged
  1 to 16 with CKD (CKiD cohort); the tool applies the published
  arithmetic to any under-18 row and does not judge whether the
  equation suits a particular child.
- Assay assumptions are yours: the equations assume standardised
  (IDMS-traceable) creatinine and reference-standardised cystatin C, and the Schwartz constant 0.413 presupposes an IDMS-traceable enzymatic creatinine; the tool cannot tell whether laboratory values meet that.
- eGFR is an estimate, not a measurement; known non-GFR determinants of
  creatinine and cystatin C (muscle mass, diet, some medicines, illness)
  affect the inputs and therefore the outputs.
- The published equations define female/male coefficients only; sex
  values outside `F`/`M` are refused rather than mapped to something the
  publication does not define.
