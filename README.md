# egfr-batch — batch-compute eGFR from a CSV (CKD-EPI 2021 for adults, bedside Schwartz for children)

[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/RakTikoo/egfr-batch)

> **Research and educational tool only. Not a medical device. This tool
> does published-formula arithmetic only — it does not diagnose, stage,
> or interpret anything. Verify any result before clinical use.**

**Batch-compute CKD-EPI 2021 eGFR from a CSV of age, sex and creatinine
— with explicitly declared units, or not at all.**

Single-patient eGFR calculators are everywhere, but research work is
batch work: a cohort CSV, often with creatinine in µmol/L, gets pasted
into spreadsheet formulas that nobody can audit afterwards. A
peer-reviewed audit of 47 free online CKD-EPI calculators found only
36 (76.6%) accurate on all reference cases, with creatinine unit
conversion among the leading causes of error (Seiberth et al., *Eur J
Clin Pharmacol* 2020). `egfr-batch` is the file-level tool: point it at
a CSV, state the creatinine unit out loud, and get the same CSV back
with the eGFR values, the converted creatinine actually used, and a
per-row column naming the exact equation and version that produced
each number.

If you do not state `--scr-unit` (or declare the unit in a `scr_unit`
column in the CSV), `egfr-batch` refuses and tells you
why. That refusal is the product: mg/dL and µmol/L readings of the same
blood sample differ by a factor of 88.4, and guessing wrong does not
crash — it silently returns a wrong number for every row.

For children there is a separate paediatric mode,
`--paediatric-schwartz`, using the published bedside Schwartz
equation (Schwartz et al. 2009) instead of the adult CKD-EPI
equations. The two modes never mix: each refuses the other's ages.
See [Paediatric mode](#paediatric-mode-bedside-schwartz) below.

**Quick install:** `pip install egfr-batch`
(Python 3.10+, no dependencies, runs offline). Details under
[Install](#install).


![egfr-batch terminal demo](docs/demo.gif)

## Demo

Input (`examples/patients.csv`):

```csv
id,age,sex,creatinine,cystatin_c,height_cm,weight_kg
P01,60,M,1.2,1.0,170,70
P02,50,F,1.0,1.2,165,60
P03,70,M,1.3,,178,82
P04,45,F,0.7,0.8,162,58
P05,80,M,2.0,1.8,172,75
```

```console
$ egfr-batch convert examples/patients.csv --scr-unit mg/dL \
      --scys-unit mg/L --cockcroft-gault --cg-weight actual --deindex \
      --out examples/patients_egfr.csv
computed 5 rows from examples/patients.csv
  creatinine unit declared: mg/dL (converted values are in scr_used_mg_dl)
  eGFRcr     : CKD-EPI 2021 (NIDDK / Inker et al. 2021), all 5 rows
  eGFRcr-cys : CKD-EPI 2021 (NIDDK / Inker et al. 2021), 4 rows with cystatin C (mg/L)
  Cockcroft-Gault CrCl: weight = actual (user-declared)
  de-indexed eGFR: mL/min, using BSA (Mosteller) x value / 1.73
  output     : examples/patients_egfr.csv
```

The output file is the input with these columns appended (shown here
trimmed to the result columns; the real file also carries one
provenance column per equation, e.g. `CKD-EPI 2021 eGFRcr (Inker et
al. NEJM 2021; NIDDK)`):

```csv
id,scr_used_mg_dl,egfr_cr_ml_min_1.73m2,egfr_cr_cys_ml_min_1.73m2,bsa_m2_mosteller,egfr_cr_deindexed_ml_min,egfr_cr_cys_deindexed_ml_min,cockcroft_gault_crcl_ml_min
P01,1.2000,69.2,76.8,1.818,72.8,80.7,64.8
P02,1.0000,68.6,64.2,1.658,65.8,61.6,63.8
P03,1.3000,59.1,,2.014,68.8,,61.3
P04,0.7000,108.6,109.0,1.616,101.4,101.8,92.9
P05,2.0000,33.1,34.0,1.893,36.2,37.2,31.2
```

Forget the unit, and this happens instead:

```console
$ egfr-batch convert examples/patients.csv
error: --scr-unit is required, and egfr-batch refuses to guess it.
The same creatinine value means completely different things in mg/dL
and in umol/L -- the two differ by a factor of 88.4. State it
explicitly: --scr-unit mg/dL or --scr-unit umol/L.
```

One person, one line (creatinine in µmol/L this time):

```console
$ egfr-batch single --age 60 --sex F --scr 106 --scr-unit umol/L \
      --scys 1.2 --scys-unit mg/L
age 60, sex F, creatinine 106 umol/L (= 1.1991 mg/dL)
  eGFRcr (CKD-EPI 2021): 51.9 mL/min/1.73 m2
  cystatin C 1.2 mg/L
  eGFRcr-cys (CKD-EPI 2021): 56.0 mL/min/1.73 m2
```

**Web page:** https://raktikoo.github.io/tools/egfr-batch/

## Install

```console
$ pip install egfr-batch
```

From source: `pip install git+https://github.com/RakTikoo/egfr-batch`

Requires Python ≥ 3.10. **No dependencies** — standard library only.
Everything runs offline; your CSV never leaves your machine.

Or install the wheel straight from this repo's release assets (no package
registry involved):

```sh
pip install https://github.com/RakTikoo/egfr-batch/releases/download/v0.2.0/egfr_batch-0.2.0-py3-none-any.whl
```

Or install from the git repo with pipx or uv:

```sh
pipx install git+https://github.com/RakTikoo/egfr-batch.git@v0.2.0
uv tool install --from git+https://github.com/RakTikoo/egfr-batch.git@v0.2.0 egfr-batch
```

With Homebrew (macOS/Linux):

```sh
brew tap RakTikoo/tools
brew install RakTikoo/tools/egfr-batch
```

With Scoop (Windows):

```powershell
scoop bucket add RakTikoo https://github.com/RakTikoo/scoop-bucket
scoop install egfr-batch
```

**For agent users:** this repository ships a `SKILL.md` for AI agents. Install it with `npx skills add RakTikoo/egfr-batch`.

## Usage

```
egfr-batch convert FILE --scr-unit mg/dL|umol/L [--scys-unit mg/L]
                   [--cockcroft-gault --cg-weight actual|ideal|adjusted]
                   [--deindex] [--delimiter CHAR]
                   [--height-unit cm|in] [--weight-unit kg|lb]
                   [--out FILE]
egfr-batch convert FILE --scr-unit mg/dL|umol/L --paediatric-schwartz
                   [--out FILE]
egfr-batch single --age YEARS --sex F|M --scr VALUE --scr-unit UNIT
                  [--scys VALUE --scys-unit mg/L] [same options]
egfr-batch single --age YEARS --scr VALUE --scr-unit UNIT
                  --height-cm CM --paediatric-schwartz
egfr-batch check
```

Input CSV columns:

- `age` — years. In the default adult mode, **ages under 18 are
  refused**: the CKD-EPI 2021 equations are adult equations (NIDDK:
  ages 18 and older). In `--paediatric-schwartz` mode the rule is
  reversed: only ages under 18 are computed, and a row aged 18 or
  over refuses the run. Ages over 130 are also refused as
  implausible.
- `sex` — `F`/`M` (also `female`/`male`). The adult equations define
  coefficients for female and male only. The bedside Schwartz
  equation has no sex term, so the paediatric mode neither requires
  nor uses this column.
- `creatinine` — serum creatinine, in the unit you declare with
  `--scr-unit` or a `scr_unit` column. Creatinine should be
  standardised (IDMS-traceable), as the equations assume.
- `scr_unit` — optional; declares the creatinine unit (`mg/dL` or
  `umol/L`) in the CSV itself when `--scr-unit` is not given. Every row
  must carry the same unit: a file that mixes units is refused with
  exit code 2, and a `scr_unit` column that disagrees with `--scr-unit`
  is refused too. When both are present and agree, either declares it.
- `cystatin_c` — optional; serum cystatin C. If any row has a value,
  its unit must be declared with `--scys-unit mg/L` or a `scys_unit`
  column (NIDDK publishes cystatin C in mg/L with no conversion).
  Rows with an empty cell simply get no eGFRcr-cys value. Not used by
  the paediatric mode.
- `scys_unit` — optional; when the file has cystatin C values,
  declares the cystatin C unit (`mg/L`) for every row when
  `--scys-unit` is not given, under the same one-unit-per-file and
  agreement rules as `scr_unit`. Not used when there are no cystatin C
  values or in the paediatric mode.
- `height_cm` — **required in `--paediatric-schwartz` mode** (the
  equation is built on height); otherwise optional, used only by
  `--deindex` and by Cockcroft-Gault weight choices that need it. In
  centimetres unless you declare `--height-unit in`.
- `weight_kg` — optional; used only by `--deindex` and by
  Cockcroft-Gault weight choices that need it. In kilograms unless you
  declare `--weight-unit lb`.

Aliases (`scr`, `scys`, `gender`, `height`, `weight`) are accepted.

Options:

- `--scr-unit` — **required unless the CSV has a `scr_unit` column,
  never guessed**: `mg/dL` or `umol/L` (`µmol/L` spelling also
  accepted). µmol/L values are converted with the NIDDK factor,
  ÷ 88.4; the converted value used is written to every output row as
  `scr_used_mg_dl`.
- `--cockcroft-gault` — also compute Cockcroft-Gault creatinine
  clearance (mL/min, not indexed). Requires `--cg-weight`:
  - `actual` — the row's `weight_kg`;
  - `ideal` — Devine ideal body weight from `height_cm`;
  - `adjusted` — IBW + 0.4 × (actual − IBW).
  
  The choice is never made silently, and the weight actually used is
  written to every output row (`cockcroft_gault_weight`).
- `--deindex` — also report eGFR in mL/min (not per 1.73 m²):
  indexed value × BSA / 1.73, with BSA from the Mosteller formula.
  Needs `height_cm` and `weight_kg` on every row.
- `--delimiter` — the single-character field separator of the input
  file, a comma by default. Declared, never sniffed: a semicolon file
  needs `--delimiter ";"` (see `examples/patients_semicolon.csv`, the
  demo input in semicolon form), and anything longer than one
  character is refused with exit code 2. The delimiter in use is named
  in the run summary.
- `--height-unit` — unit of the `height_cm` column: `cm` (default) or
  `in`. Inches are converted to centimetres with the exact factor
  (1 in = 2.54 cm) before any formula uses the height; the declared
  unit is named in the run summary. Anything else is refused with exit
  code 2.
- `--weight-unit` — unit of the `weight_kg` column: `kg` (default) or
  `lb`. Pounds are converted to kilograms with the exact factor
  (1 lb = 0.45359237 kg) before any formula uses the weight; the
  declared unit is named in the run summary. Anything else is refused
  with exit code 2.
- `--paediatric-schwartz` — paediatric mode: compute the bedside
  Schwartz equation (below) instead of the adult equations. Under-18
  rows only, `height_cm` required on every row, and the adult options
  (`--scys-unit`, `--cockcroft-gault`, `--deindex`) are refused in
  this mode.

One bad row refuses the whole run, with the row number in the error,
and no output file is written — a partial batch with silently missing
values is worse than no batch.

## Paediatric mode (bedside Schwartz)

> **Research and educational tool only. Not a medical device. This
> mode, like the rest of the tool, does published-formula arithmetic
> only — no diagnosis, staging, or interpretation.**

Children are not small adults for eGFR: the CKD-EPI equations were
developed in adults, so this tool computes children with the
equation published for them — the **bedside Schwartz equation**
(Schwartz et al., *J Am Soc Nephrol* 2009;20:629–637, from the CKiD
cohort of children aged 1 to 16 years):

```
eGFR (mL/min/1.73 m2) = 0.413 × height (cm) / creatinine (mg/dL)
```

One constant, 0.413, for every child; no age, sex or weight term —
height stands in for body size. The constant presupposes a
standardised (IDMS-traceable, enzymatic) creatinine assay, the same
assumption the adult equations make.

```console
$ egfr-batch convert examples/children.csv --scr-unit mg/dL \
      --paediatric-schwartz --out examples/children_egfr.csv
computed 4 rows from examples/children.csv
  creatinine unit declared: mg/dL (converted values are in scr_used_mg_dl)
  eGFR (bedside Schwartz): Schwartz et al. 2009 (CKiD), all 4 rows
  output     : examples/children_egfr.csv
```

```csv
id,age,sex,creatinine,height_cm,scr_used_mg_dl,egfr_schwartz_ml_min_1.73m2,egfr_schwartz_equation
C01,8,F,0.6,128,0.6000,88.1,Bedside Schwartz eGFR (Schwartz et al. J Am Soc Nephrol 2009; CKiD)
C02,12,M,1.0,140,1.0000,57.8,Bedside Schwartz eGFR (Schwartz et al. J Am Soc Nephrol 2009; CKiD)
C03,10,F,0.6,120,0.6000,82.6,Bedside Schwartz eGFR (Schwartz et al. J Am Soc Nephrol 2009; CKiD)
C04,9,M,1.1,120,1.1000,45.1,Bedside Schwartz eGFR (Schwartz et al. J Am Soc Nephrol 2009; CKiD)
```

(These four rows are published worked examples: 128 cm / 0.6 mg/dL →
88.1, 140 cm / 1.0 → 57.8, 120 cm / 0.6 → 82.6, 120 cm / 1.1 → 45.1.
The tests pin all of them.)

The separation is enforced, not just documented:

- Every row must be under 18. An adult row in the same file refuses
  the whole run — the two equations can never mix silently in one
  output.
- The result column is `egfr_schwartz_ml_min_1.73m2` with its own
  provenance column naming the Schwartz equation, so no row can be
  mistaken for a CKD-EPI result.
- Creatinine unit rules are unchanged: the unit must be declared with
  `--scr-unit` or a `scr_unit` column and is never guessed, and µmol/L
  is converted with the same ÷ 88.4 factor.

### Verify your install

```console
$ egfr-batch check
egfr-batch check -- built-in published worked example
  input   : age 60, male, creatinine 1.2 mg/dL
  computed: eGFRcr 69.2311 mL/min/1.73 m2
  expected: eGFRcr 69.2311 mL/min/1.73 m2 (2021 CKD-EPI creatinine equation as published by NIDDK; published worked examples round this case to 69.2 -- see tests)
  result  : PASS (difference 0.0000, tolerance 0.05)
```

## Method

All equations are used exactly as published; nothing is fitted or
adjusted.

- **eGFRcr — CKD-EPI 2021** (Inker et al., *NEJM* 2021;385:1737–1749;
  NIDDK's published form):
  `142 × min(Scr/κ, 1)^α × max(Scr/κ, 1)^−1.200 × 0.9938^Age × 1.012 [female]`,
  κ = 0.7 (F) / 0.9 (M), α = −0.241 (F) / −0.302 (M), Scr in mg/dL.
  There is no race input: the 2021 equation has no race coefficient.
- **eGFRcr-cys — CKD-EPI 2021**:
  `135 × min(Scr/κ, 1)^α × max(Scr/κ, 1)^−0.544 × min(Scys/0.8, 1)^−0.323 × max(Scys/0.8, 1)^−0.778 × 0.9961^Age × 0.963 [female]`,
  α = −0.219 (F) / −0.144 (M), Scys in mg/L.
- **Bedside Schwartz** (Schwartz et al., *J Am Soc Nephrol*
  2009;20:629–637; CKiD cohort): `0.413 × height (cm) / Scr (mg/dL)`,
  mL/min/1.73 m². Children only, in its own `--paediatric-schwartz`
  mode; the single constant 0.413 presupposes IDMS-traceable
  enzymatic creatinine.
- **Cockcroft-Gault** (1976): `((140 − Age) × Weight) / (72 × Scr) × 0.85 [female]`, mL/min.
- **BSA** (Mosteller 1987): `sqrt(height_cm × weight_kg / 3600)` m².
- **Ideal body weight** (Devine): 50 kg (M) / 45.5 kg (F) + 2.3 kg per
  inch of height over 5 feet.

Output values are rounded to 1 decimal place in the CSV (the
`scr_used_mg_dl` column keeps 4 decimals so the conversion is
auditable). The library functions in `egfr_batch.core` return full
precision.

## Honest limits

- **Arithmetic only.** This tool computes the published equations and
  nothing else. It produces **no CKD staging, no diagnosis, no
  reference-range flagging, and no interpretation of any kind** — by
  design, not by omission. What a number means for a person is a
  clinical judgement this software does not make.
- **Not a medical device.** Research and educational use only. Verify
  results independently before any clinical use.
- **Two populations, two equations, never mixed.** The adult CKD-EPI
  equations refuse ages under 18; the bedside Schwartz mode refuses
  ages 18 and over. Neither equation is extrapolated into the other's
  population, and one run computes one equation family only.
- **The Schwartz cohort was narrower than "under 18".** The bedside
  equation was derived in children aged 1 to 16 years with chronic
  kidney disease, with measured GFR roughly 15–75 mL/min/1.73 m².
  This tool applies the published arithmetic to any under-18 row it
  is given; whether the equation is appropriate for a particular
  child is a clinical judgement it does not make.
- **Assay assumptions are yours.** The CKD-EPI equations assume
  standardised (IDMS-traceable) creatinine and reference-standardised
  cystatin C, and the Schwartz constant 0.413 presupposes an
  IDMS-traceable enzymatic creatinine. The tool cannot tell whether
  your laboratory values meet that assumption.
- **Cockcroft-Gault weight choice matters.** Actual, ideal and
  adjusted body weight can differ a lot for the same person; that is
  why the tool forces you to declare the choice and records it per
  row. It does not recommend one.
- **eGFR is an estimate.** The equations estimate GFR from markers;
  they do not measure it. Known non-GFR determinants of creatinine
  and cystatin C (muscle mass, diet, some medicines, illness) affect
  the inputs and therefore the outputs, and no calculator can correct
  for them.
- **Sex coefficients are the published ones.** The equations define
  female/male coefficients only; values outside `F`/`M` are refused
  rather than mapped to something the publication does not define.

## Tests

```console
$ python3 run_tests.py
```

88 tests (stdlib `unittest`, no dependencies): eGFRcr oracle cases
computed by hand from the NIDDK-published equation and cross-checked
against independently published worked examples (M/60/Scr 1.2 → 69.2,
M/65/Scr 1.2 → 67.1, and seven more published roundings); eGFRcr-cys
oracle cases including both-breakpoint boundary cases that reduce to
a closed form; boundary cases at Scr = κ for both sexes; bedside
Schwartz oracle cases computed by hand from the 2009 equation and
cross-checked against published worked examples (128 cm/Scr 0.6 →
88.1, 140 cm/1.0 → 57.8, 120 cm/0.6 → 82.6, 100 cm/0.5 → 82.6,
120 cm/1.1 → 45.1); the ÷88.4 unit conversion; the female factors;
Cockcroft-Gault, Devine IBW, adjusted weight, Mosteller BSA and
de-indexing against hand-computed values; and every refusal rule
(missing unit, cystatin C without a declared unit, age under 18 in
adult mode, age 18 or over in paediatric mode, mixed-age files in
paediatric mode, missing height in paediatric mode,
missing/non-numeric/non-positive values, Cockcroft-Gault without a
declared weight choice, and unit columns that are mixed, empty,
unknown, or disagree with the flag) — all of which must fail with clean
one-line errors, never tracebacks, and never write a partial output
file.

## Use with an AI agent

This repo ships a [SKILL.md](SKILL.md) written to the Agent Skills open
standard. If your coding agent supports skills, point it at this repo and
it can install egfr-batch, run it on your CSVs, and read the results for
you. The skill works as documented when the repo is cloned under its
real name (`egfr-batch`) — the standard matches a skill to its folder
name.

## License

MIT. Free and open source, for science.
