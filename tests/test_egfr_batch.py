"""Tests for egfr-batch.

Oracle discipline: the expected values below were NOT produced by
running this tool. They were computed by hand from the equations as
published by NIDDK (adults page, Inker et al. NEJM 2021) in a separate
scratch calculation, and then cross-checked against independently
published worked examples, which round to whole numbers:

  eGFRcr (CKD-EPI 2021):
    M, 60 y, Scr 1.2 mg/dL -> 69.2311   published worked example: 69.2
        (step-by-step worked example, calcist.com eGFR calculator page,
         citing the NKF/NIDDK 2021 equation; also 69 in its table)
    M, 65 y, Scr 1.2 mg/dL -> 67.1114   published worked example: 67.1
        (step-by-step worked example, 4calculators.com CKD-EPI page)
    M, 50 y, Scr 1.0 mg/dL -> 91.6915   published: 92  (calchives.com)
    F, 50 y, Scr 1.0 mg/dL -> 68.6335   published: 69  (calchives.com)
    M, 70 y, Scr 1.3 mg/dL -> 59.0985   published: 59  (calchives.com)
    F, 60 y, Scr 1.2 mg/dL -> 51.8213   published: 52  (calchives.com
        table; clinical-mcp example output also gives 52)
    M, 55 y, Scr 1.1 mg/dL -> 79.2780   published: 79  (healthboard.com)
    M, 70 y, Scr 1.5 mg/dL -> 49.7736   published: 50  (healthboard.com)
    F, 65 y, Scr 1.2 mg/dL -> 50.2347   published: 50  (healthboard.com)

  eGFRcr-cys (CKD-EPI 2021): computed by hand from the NIDDK-published
  equation (135, kappa as above, alpha -0.219 F / -0.144 M, Scr max
  exponent -0.544, cystatin C exponents -0.323 / -0.778 around the
  0.8 mg/L breakpoint, 0.9961^Age, x0.963 if female). The two boundary
  cases (Scr exactly kappa, cystatin C exactly 0.8) reduce to the
  closed form 135 x 0.9961^Age [x 0.963], which the tests assert
  independently of the general code path.

  Cockcroft-Gault, Devine IBW, adjusted weight and Mosteller BSA
  expected values were likewise computed by hand from the published
  formulas (arithmetic shown in the test comments).

  Bedside Schwartz (2009): eGFR = 0.413 x height (cm) / Scr (mg/dL),
  Schwartz et al., J Am Soc Nephrol 2009;20:629-637 (the paper's own
  abstract states the bedside form: "with height measured in cm, a
  bedside calculation of 0.413*(height/serum creatinine)"). Expected
  values below were computed by hand from that equation (arithmetic
  shown) and cross-checked against independently published worked
  examples, listed per case in SchwartzOracleTests.
"""

import csv
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from egfr_batch import core  # noqa: E402
from egfr_batch.core import EgfrError  # noqa: E402


def run_cli(*argv):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "egfr_batch", *argv],
        capture_output=True, text=True, cwd=ROOT, env=env)


def write_csv(tmp, text, name="in.csv"):
    p = Path(tmp) / name
    p.write_text(text)
    return p


class EgfrCrOracleTests(unittest.TestCase):
    CASES = [
        # (age, sex, scr_mg_dl, hand-computed, published rounded)
        (60, "M", 1.2, 69.2311, 69.2),
        (65, "M", 1.2, 67.1114, 67.1),
        (50, "M", 1.0, 91.6915, 92),
        (50, "F", 1.0, 68.6335, 69),
        (70, "M", 1.3, 59.0985, 59),
        (60, "F", 1.2, 51.8213, 52),
        (55, "M", 1.1, 79.2780, 79),
        (70, "M", 1.5, 49.7736, 50),
        (65, "F", 1.2, 50.2347, 50),
    ]

    def test_oracle_cases(self):
        for age, sex, scr, expected, published in self.CASES:
            with self.subTest(age=age, sex=sex, scr=scr):
                got = core.egfr_cr(age, sex, scr)
                self.assertAlmostEqual(got, expected, delta=0.02)
                # Agrees with the independently published rounded value.
                self.assertAlmostEqual(got, published, delta=0.6)

    def test_boundary_female_scr_equals_kappa(self):
        # Scr = kappa = 0.7: min and max terms are both exactly 1, so
        # the result must equal the closed form 142 x 0.9938^40 x 1.012.
        got = core.egfr_cr(40, "F", 0.7)
        self.assertAlmostEqual(got, 142 * 0.9938 ** 40 * 1.012, places=9)
        self.assertAlmostEqual(got, 112.0543, delta=0.01)

    def test_boundary_male_scr_equals_kappa(self):
        got = core.egfr_cr(40, "M", 0.9)
        self.assertAlmostEqual(got, 142 * 0.9938 ** 40, places=9)
        self.assertAlmostEqual(got, 110.7256, delta=0.01)

    def test_continuity_across_kappa(self):
        # Just below and just above kappa the two limbs must meet:
        # no jump at the breakpoint for either sex.
        for sex, kappa in (("F", 0.7), ("M", 0.9)):
            below = core.egfr_cr(50, sex, kappa * 0.999)
            above = core.egfr_cr(50, sex, kappa * 1.001)
            self.assertLess(abs(below - above) / above, 0.005)

    def test_female_factor(self):
        # At Scr = kappa for each sex, every term except the published
        # 1.012 female factor is identical, so the ratio is exactly it.
        ratio = core.egfr_cr(40, "F", 0.7) / core.egfr_cr(40, "M", 0.9)
        self.assertAlmostEqual(ratio, 1.012, places=9)

    def test_known_case_for_check_subcommand(self):
        computed, expected = core.run_known_case()
        self.assertAlmostEqual(computed, expected, delta=0.05)


class EgfrCrCysOracleTests(unittest.TestCase):
    CASES = [
        # (age, sex, scr_mg_dl, scys_mg_l, hand-computed from NIDDK eq.)
        (60, "M", 1.2, 1.0, 76.7622),
        (60, "F", 1.0, 1.2, 61.7833),
        (70, "F", 1.4, 1.8, 36.0917),
        (45, "M", 0.8, 0.9, 105.0837),
    ]

    def test_oracle_cases(self):
        for age, sex, scr, cys, expected in self.CASES:
            with self.subTest(age=age, sex=sex, scr=scr, cys=cys):
                self.assertAlmostEqual(
                    core.egfr_cr_cys(age, sex, scr, cys), expected,
                    delta=0.02)

    def test_boundary_both_breakpoints_male(self):
        # Scr = kappa (0.9) and Scys = 0.8: all ratio terms are 1, so
        # the result is the closed form 135 x 0.9961^50.
        got = core.egfr_cr_cys(50, "M", 0.9, 0.8)
        self.assertAlmostEqual(got, 135 * 0.9961 ** 50, places=9)
        self.assertAlmostEqual(got, 111.0403, delta=0.01)

    def test_boundary_both_breakpoints_female(self):
        got = core.egfr_cr_cys(50, "F", 0.7, 0.8)
        self.assertAlmostEqual(got, 135 * 0.9961 ** 50 * 0.963, places=9)
        self.assertAlmostEqual(got, 106.9318, delta=0.01)

    def test_continuity_across_cystatin_breakpoint(self):
        below = core.egfr_cr_cys(60, "M", 1.2, 0.8 * 0.999)
        above = core.egfr_cr_cys(60, "M", 1.2, 0.8 * 1.001)
        self.assertLess(abs(below - above) / above, 0.005)


class SchwartzOracleTests(unittest.TestCase):
    CASES = [
        # (height_cm, scr_mg_dl, hand-computed, published rounded, source)
        # 0.413 x 128 = 52.864; 52.864 / 0.6 = 88.1067
        #   published worked example (8-year-old, 128 cm, Scr 0.6): 88.1,
        #   rounded to 88 in the source's summary table (medsyncpro
        #   bedside Schwartz calculator page).
        (128, 0.6, 88.1067, 88.1),
        # 0.413 x 140 = 57.82; / 1.0 = 57.82
        #   published worked example: 57.8 (magentlab Schwartz page).
        (140, 1.0, 57.82, 57.8),
        # 0.413 x 120 = 49.56; / 0.6 = 82.6 exactly
        #   published worked example: 82.6 (clinicalbiostats tutorial).
        (120, 0.6, 82.6, 82.6),
        # 0.413 x 100 = 41.3; / 0.5 = 82.6 exactly
        #   published worked example: 82.6 (renalcarematters guide).
        (100, 0.5, 82.6, 82.6),
        # 0.413 x 120 = 49.56; / 1.1 = 45.0545
        #   published worked example: 45.1 (magentlab Schwartz page).
        (120, 1.1, 45.0545, 45.1),
    ]

    def test_oracle_cases(self):
        for height, scr, expected, published in self.CASES:
            with self.subTest(height=height, scr=scr):
                got = core.egfr_schwartz(height, scr)
                self.assertAlmostEqual(got, expected, delta=0.02)
                self.assertAlmostEqual(got, published, delta=0.6)

    def test_constant_is_the_published_one(self):
        # k = 0.413 exactly (Schwartz et al. 2009): height 100 cm and
        # Scr 1.0 mg/dL must give exactly 41.3.
        self.assertAlmostEqual(core.egfr_schwartz(100.0, 1.0), 41.3,
                               places=9)

    def test_nonpositive_inputs_refused(self):
        for height, scr in ((0, 0.5), (-120.0, 0.5), (120.0, 0),
                            (120.0, -0.5)):
            with self.assertRaises(EgfrError):
                core.egfr_schwartz(height, scr)

    def test_paediatric_age_rule(self):
        # Under 18 accepted, 18 and over refused, non-positive refused.
        core.validate_age_paediatric(1)
        core.validate_age_paediatric(17.99)
        for bad in (18, 40, 0, -2):
            with self.assertRaises(EgfrError):
                core.validate_age_paediatric(bad)


class UnitConversionTests(unittest.TestCase):
    def test_umol_to_mgdl_factor(self):
        # NIDDK: creatinine umol/L to mg/dL, divide by 88.4.
        self.assertAlmostEqual(core.scr_to_mgdl(88.4, "umol/L"), 1.0,
                               places=12)
        self.assertAlmostEqual(core.scr_to_mgdl(106.08, "umol/L"), 1.2,
                               places=12)

    def test_mgdl_passthrough(self):
        self.assertEqual(core.scr_to_mgdl(1.2, "mg/dL"), 1.2)

    def test_umol_input_gives_same_egfr_as_mgdl(self):
        # 106.08 umol/L is exactly 1.2 mg/dL, so it must reproduce the
        # pinned M/60 oracle value.
        scr = core.scr_to_mgdl(106.08, "umol/L")
        self.assertAlmostEqual(core.egfr_cr(60, "M", scr), 69.2311,
                               delta=0.02)

    def test_unit_spellings(self):
        self.assertEqual(core.normalise_scr_unit("mg/dl"), "mg/dL")
        self.assertEqual(core.normalise_scr_unit("µmol/L"), "umol/L")
        self.assertEqual(core.normalise_scys_unit("mg/L"), "mg/L")
        with self.assertRaises(EgfrError):
            core.normalise_scr_unit("mmol/L")
        with self.assertRaises(EgfrError):
            core.normalise_scys_unit("nmol/L")


class CockcroftGaultAndBsaTests(unittest.TestCase):
    def test_cg_male(self):
        # (140-60) x 70 / (72 x 1.2) = 5600 / 86.4 = 64.8148...
        self.assertAlmostEqual(core.cockcroft_gault(60, "M", 1.2, 70.0),
                               64.8148, delta=0.01)

    def test_cg_female_factor(self):
        # Same case x 0.85 = 55.0926; and the F/M ratio is exactly 0.85.
        self.assertAlmostEqual(core.cockcroft_gault(60, "F", 1.2, 70.0),
                               55.0926, delta=0.01)
        ratio = (core.cockcroft_gault(60, "F", 1.2, 70.0)
                 / core.cockcroft_gault(60, "M", 1.2, 70.0))
        self.assertAlmostEqual(ratio, 0.85, places=9)

    def test_ibw_devine(self):
        # M, 170 cm = 66.929 in: 50 + 2.3 x 6.929 = 65.9370 kg
        self.assertAlmostEqual(core.ideal_body_weight_kg("M", 170.0),
                               65.9370, delta=0.01)
        # F, 165 cm = 64.961 in: 45.5 + 2.3 x 4.961 = 56.9094 kg
        self.assertAlmostEqual(core.ideal_body_weight_kg("F", 165.0),
                               56.9094, delta=0.01)

    def test_adjusted_weight(self):
        # IBW 65.9370 + 0.4 x (90 - 65.9370) = 75.5622 kg
        w, _ = core.cg_weight_kg("adjusted", "M", 170.0, 90.0)
        self.assertAlmostEqual(w, 75.5622, delta=0.01)
        # CG with that weight, M, 50 y, Scr 1.0: 90 x 75.5622 / 72 = 94.4528
        self.assertAlmostEqual(core.cockcroft_gault(50, "M", 1.0, w),
                               94.4528, delta=0.01)

    def test_cg_ideal_weight_path(self):
        # F, 55 y, Scr 0.9, IBW 56.9094: (85 x 56.9094 / (72 x 0.9)) x 0.85
        w, _ = core.cg_weight_kg("ideal", "F", 165.0, None)
        self.assertAlmostEqual(core.cockcroft_gault(55, "F", 0.9, w),
                               63.4523, delta=0.01)

    def test_bsa_mosteller(self):
        # sqrt(170 x 70 / 3600) = sqrt(3.30555...) = 1.8181 m2
        self.assertAlmostEqual(core.bsa_mosteller(170.0, 70.0), 1.8181,
                               delta=0.001)

    def test_deindex(self):
        # M/60/Scr 1.2 oracle 69.2311 x BSA 1.8181187 / 1.73 = 72.7575
        bsa = core.bsa_mosteller(170.0, 70.0)
        self.assertAlmostEqual(
            core.deindex(core.egfr_cr(60, "M", 1.2), bsa), 72.7575,
            delta=0.02)
        # Same de-indexing applied to the cr-cys oracle 76.7622 = 80.6722
        self.assertAlmostEqual(
            core.deindex(core.egfr_cr_cys(60, "M", 1.2, 1.0), bsa),
            80.6722, delta=0.02)


class CoreRefusalTests(unittest.TestCase):
    def test_age_under_18_refused(self):
        with self.assertRaises(EgfrError):
            core.egfr_cr(17, "M", 1.0)
        with self.assertRaises(EgfrError):
            core.egfr_cr_cys(10, "F", 0.7, 0.8)

    def test_age_18_accepted(self):
        self.assertGreater(core.egfr_cr(18, "M", 1.0), 0)

    def test_nonpositive_creatinine_refused(self):
        for bad in (0, -1.0):
            with self.assertRaises(EgfrError):
                core.egfr_cr(60, "M", bad)

    def test_bad_sex_refused(self):
        with self.assertRaises(EgfrError):
            core.parse_sex("X")


CSV_BASIC = "age,sex,creatinine,cystatin_c,height_cm,weight_kg\n" \
            "60,M,1.2,1.0,170,70\n" \
            "50,F,1.0,,165,60\n"


class CliConvertTests(unittest.TestCase):
    def _convert(self, tmp, text=CSV_BASIC, *extra):
        src = write_csv(tmp, text)
        out = Path(tmp) / "out.csv"
        proc = run_cli("convert", str(src), "--out", str(out), *extra)
        return proc, out

    def test_end_to_end_mgdl(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(
                tmp, CSV_BASIC, "--scr-unit", "mg/dL",
                "--scys-unit", "mg/L", "--cockcroft-gault",
                "--cg-weight", "actual", "--deindex")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with out.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 2)
            r0 = rows[0]
            self.assertEqual(r0["scr_used_mg_dl"], "1.2000")
            self.assertEqual(r0["egfr_cr_ml_min_1.73m2"], "69.2")
            self.assertEqual(r0["egfr_cr_cys_ml_min_1.73m2"], "76.8")
            self.assertEqual(r0["egfr_cr_deindexed_ml_min"], "72.8")
            self.assertEqual(r0["cockcroft_gault_crcl_ml_min"], "64.8")
            self.assertIn("CKD-EPI 2021", r0["egfr_cr_equation"])
            self.assertIn("CKD-EPI 2021", r0["egfr_cr_cys_equation"])
            # Row 2 has no cystatin C: cr-cys cells stay empty.
            self.assertEqual(rows[1]["egfr_cr_cys_ml_min_1.73m2"], "")
            self.assertEqual(rows[1]["egfr_cr_ml_min_1.73m2"], "68.6")

    def test_no_staging_or_flag_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, CSV_BASIC, "--scr-unit",
                                      "mg/dL", "--scys-unit", "mg/L")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            header = out.read_text().splitlines()[0].lower()
            for forbidden in ("stage", "diagnos", "flag", "abnormal",
                              "category"):
                self.assertNotIn(forbidden, header)

    def test_umol_csv_matches_mgdl_csv(self):
        umol = "age,sex,creatinine\n60,M,106.08\n50,F,88.4\n"
        mgdl = "age,sex,creatinine\n60,M,1.2\n50,F,1.0\n"
        with tempfile.TemporaryDirectory() as tmp:
            p1, o1 = self._convert(tmp, umol, "--scr-unit", "umol/L")
            self.assertEqual(p1.returncode, 0, p1.stderr)
            with o1.open() as fh:
                rows_umol = list(csv.DictReader(fh))
            src = write_csv(tmp, mgdl, "in2.csv")
            o2 = Path(tmp) / "out2.csv"
            p2 = run_cli("convert", str(src), "--out", str(o2),
                         "--scr-unit", "mg/dL")
            self.assertEqual(p2.returncode, 0, p2.stderr)
            with o2.open() as fh:
                rows_mgdl = list(csv.DictReader(fh))
            for a, b in zip(rows_umol, rows_mgdl):
                self.assertEqual(a["egfr_cr_ml_min_1.73m2"],
                                 b["egfr_cr_ml_min_1.73m2"])

    def test_missing_scr_unit_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("refuses to guess", proc.stderr)
            self.assertIn("--scr-unit", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)

    def test_cystatin_without_scys_unit_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, CSV_BASIC, "--scr-unit",
                                      "mg/dL")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("--scys-unit", proc.stderr)
            self.assertFalse(out.exists())

    def test_age_under_18_row_refused_no_output(self):
        text = "age,sex,creatinine\n60,M,1.2\n17,F,0.8\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text, "--scr-unit", "mg/dL")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("under 18", proc.stderr)
            self.assertIn("row 2", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)

    def test_missing_creatinine_value_refused(self):
        text = "age,sex,creatinine\n60,M,\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = self._convert(tmp, text, "--scr-unit", "mg/dL")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("creatinine is missing", proc.stderr)

    def test_non_numeric_age_refused(self):
        text = "age,sex,creatinine\nsixty,M,1.2\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = self._convert(tmp, text, "--scr-unit", "mg/dL")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("not a number", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)

    def test_bad_sex_refused(self):
        text = "age,sex,creatinine\n60,X,1.2\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = self._convert(tmp, text, "--scr-unit", "mg/dL")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("sex value 'X'", proc.stderr)

    def test_missing_required_column_refused(self):
        text = "age,creatinine\n60,1.2\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = self._convert(tmp, text, "--scr-unit", "mg/dL")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("'sex' not found", proc.stderr)

    def test_cg_without_weight_choice_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = self._convert(tmp, CSV_BASIC, "--scr-unit", "mg/dL",
                                    "--scys-unit", "mg/L",
                                    "--cockcroft-gault")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("--cg-weight", proc.stderr)
            self.assertIn("refuses", proc.stderr)

    def test_cg_weight_without_cg_flag_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = self._convert(tmp, CSV_BASIC, "--scr-unit", "mg/dL",
                                    "--scys-unit", "mg/L",
                                    "--cg-weight", "actual")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("--cockcroft-gault", proc.stderr)

    def test_deindex_without_height_refused(self):
        text = "age,sex,creatinine,weight_kg\n60,M,1.2,70\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = self._convert(tmp, text, "--scr-unit", "mg/dL",
                                    "--deindex")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("height_cm and weight_kg", proc.stderr)

    def test_empty_file_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = write_csv(tmp, "")
            proc = run_cli("convert", str(src), "--scr-unit", "mg/dL")
            self.assertNotEqual(proc.returncode, 0)
            self.assertNotIn("Traceback", proc.stderr)


class CliDelimiterTests(unittest.TestCase):
    """--delimiter: one character, declared and never sniffed."""

    DEMO_FLAGS = ("--scr-unit", "mg/dL", "--scys-unit", "mg/L",
                  "--cockcroft-gault", "--cg-weight", "actual",
                  "--deindex")

    def test_comma_demo_output_is_unchanged(self):
        # Without --delimiter the demo must produce the stored file
        # byte for byte, so the default path is provably untouched.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.csv"
            proc = run_cli("convert", str(ROOT / "examples" /
                                          "patients.csv"),
                           "--out", str(out), *self.DEMO_FLAGS)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(
                out.read_bytes(),
                (ROOT / "examples" / "patients_egfr.csv").read_bytes())
            self.assertNotIn("input delimiter", proc.stdout)

    def test_semicolon_example_matches_comma_demo(self):
        # The semicolon copy of the demo carries the same values in
        # the same order, so with --delimiter ";" the output must be
        # the comma demo's output, value for value -- here even byte
        # for byte, since the delimiter is not echoed into the file.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.csv"
            proc = run_cli("convert", str(ROOT / "examples" /
                                          "patients_semicolon.csv"),
                           "--out", str(out), "--delimiter", ";",
                           *self.DEMO_FLAGS)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(
                out.read_bytes(),
                (ROOT / "examples" / "patients_egfr.csv").read_bytes())
            self.assertIn("input delimiter: ;", proc.stdout)

    def test_semicolon_input_without_flag_reads_one_column(self):
        # Unchanged default: a semicolon file is not sniffed, the
        # required columns are simply not found, and the run refuses.
        with tempfile.TemporaryDirectory() as tmp:
            src = write_csv(tmp, "age;sex;creatinine\n60;M;1.2\n")
            out = Path(tmp) / "out.csv"
            proc = run_cli("convert", str(src), "--out", str(out),
                           "--scr-unit", "mg/dL")
            self.assertEqual(proc.returncode, 2)
            self.assertIn("required column 'age' not found", proc.stderr)
            self.assertFalse(out.exists())

    def test_multi_character_delimiter_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert_demo(tmp, "--delimiter", ";;")
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(len(proc.stderr.strip().splitlines()), 1)
            self.assertIn("--delimiter", proc.stderr)
            self.assertIn("exactly one character", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)

    def test_empty_delimiter_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert_demo(tmp, "--delimiter", "")
            self.assertEqual(proc.returncode, 2)
            self.assertIn("exactly one character", proc.stderr)
            self.assertFalse(out.exists())

    def _convert_demo(self, tmp, *extra):
        src = write_csv(tmp, CSV_BASIC)
        out = Path(tmp) / "out.csv"
        proc = run_cli("convert", str(src), "--out", str(out),
                       "--scr-unit", "mg/dL", *extra)
        return proc, out


class CliUnitColumnTests(unittest.TestCase):
    """scr_unit / scys_unit columns: the CSV declares the unit."""

    def _convert(self, tmp, text, *extra):
        src = write_csv(tmp, text)
        out = Path(tmp) / "out.csv"
        proc = run_cli("convert", str(src), "--out", str(out), *extra)
        return proc, out

    def test_scr_unit_column_matches_flag(self):
        text = ("age,sex,creatinine,scr_unit\n"
                "60,M,106.08,umol/L\n"
                "50,F,88.4,umol/L\n")
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("creatinine unit declared: umol/L", proc.stdout)
            column_bytes = out.read_bytes()
            with out.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows[0]["scr_used_mg_dl"], "1.2000")
            self.assertEqual(rows[0]["egfr_cr_ml_min_1.73m2"], "69.2")
            self.assertEqual(rows[1]["scr_used_mg_dl"], "1.0000")
            self.assertEqual(rows[1]["egfr_cr_ml_min_1.73m2"], "68.6")
            out.unlink()
            flag_proc = run_cli(
                "convert", str(Path(tmp) / "in.csv"),
                "--scr-unit", "umol/L", "--out", str(out))
            self.assertEqual(flag_proc.returncode, 0, flag_proc.stderr)
            self.assertEqual(out.read_bytes(), column_bytes)

    def test_mixed_scr_unit_column_refused_no_output(self):
        text = ("age,sex,creatinine,scr_unit\n"
                "60,M,1.2,mg/dL\n"
                "50,F,88.4,umol/L\n")
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("row 2", proc.stderr)
            self.assertIn("mixes", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)

    def test_flag_disagrees_with_scr_unit_column_refused(self):
        text = ("age,sex,creatinine,scr_unit\n"
                "60,M,1.2,mg/dL\n")
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text, "--scr-unit", "umol/L")
            self.assertEqual(proc.returncode, 2)
            self.assertIn("--scr-unit umol/L", proc.stderr)
            self.assertIn("scr_unit column", proc.stderr)
            self.assertIn("disagrees", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)

    def test_empty_scr_unit_cell_refused(self):
        text = ("age,sex,creatinine,scr_unit\n"
                "60,M,1.2,mg/dL\n"
                "50,F,1.0,\n")
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("row 2", proc.stderr)
            self.assertIn("empty", proc.stderr)
            self.assertFalse(out.exists())

    def test_unknown_scr_unit_in_column_refused(self):
        text = ("age,sex,creatinine,scr_unit\n"
                "60,M,1.2,mmol/L\n")
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("row 1", proc.stderr)
            self.assertIn("not understood", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)

    def test_scr_unit_column_in_paediatric_mode(self):
        text = ("age,sex,creatinine,height_cm,scr_unit\n"
                "8,F,53.04,128,umol/L\n")
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text, "--paediatric-schwartz")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with out.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows[0]["scr_used_mg_dl"], "0.6000")
            self.assertEqual(rows[0]["egfr_schwartz_ml_min_1.73m2"], "88.1")

    def test_scys_unit_column_matches_flag(self):
        text = ("age,sex,creatinine,cystatin_c,scys_unit\n"
                "60,M,1.2,1.0,mg/L\n")
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text, "--scr-unit", "mg/dL")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("1 rows with cystatin C (mg/L)", proc.stdout)
            column_bytes = out.read_bytes()
            with out.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows[0]["egfr_cr_cys_ml_min_1.73m2"], "76.8")
            out.unlink()
            flag_proc = run_cli(
                "convert", str(Path(tmp) / "in.csv"),
                "--scr-unit", "mg/dL", "--scys-unit", "mg/L",
                "--out", str(out))
            self.assertEqual(flag_proc.returncode, 0, flag_proc.stderr)
            self.assertEqual(out.read_bytes(), column_bytes)

    def test_bad_scys_unit_in_column_refused(self):
        text = ("age,sex,creatinine,cystatin_c,scys_unit\n"
                "60,M,1.2,1.0,mg/dL\n")
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text, "--scr-unit", "mg/dL")
            self.assertEqual(proc.returncode, 2)
            self.assertIn("row 1", proc.stderr)
            self.assertIn("cystatin C", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)


class ReviewRegressionTests(unittest.TestCase):
    """Regressions pinned by the independent adversarial review
    (REVIEW.md): silent column loss, library-level sex validation,
    and the non-positive Devine IBW guard."""

    def test_deindexed_crcys_column_when_first_row_lacks_cystatin(self):
        # First row has no cystatin C, second row does: with --deindex
        # the egfr_cr_cys_deindexed column must still be written, with
        # the second row's value (64.2453 x BSA 1.658/1.73 -> 61.6).
        text = ("age,sex,creatinine,cystatin_c,height_cm,weight_kg\n"
                "60,M,1.2,,170,70\n"
                "50,F,1.0,1.2,165,60\n")
        with tempfile.TemporaryDirectory() as tmp:
            src = write_csv(tmp, text)
            out = Path(tmp) / "out.csv"
            proc = run_cli("convert", str(src), "--out", str(out),
                           "--scr-unit", "mg/dL", "--scys-unit", "mg/L",
                           "--deindex")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with out.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertIn("egfr_cr_cys_deindexed_ml_min", rows[0])
            self.assertEqual(rows[0]["egfr_cr_cys_deindexed_ml_min"], "")
            self.assertEqual(rows[1]["egfr_cr_cys_deindexed_ml_min"],
                             "61.6")

    def test_core_invalid_sex_raises_egfr_error_not_keyerror(self):
        for call in (
                lambda: core.egfr_cr(60, "X", 1.0),
                lambda: core.egfr_cr(60, "f", 0.7),
                lambda: core.egfr_cr_cys(60, "X", 1.0, 1.0),
                lambda: core.cockcroft_gault(60, "X", 1.0, 70.0),
                lambda: core.ideal_body_weight_kg("X", 170.0)):
            with self.assertRaises(EgfrError):
                call()

    def test_ibw_nonpositive_refused_with_reason(self):
        # Devine IBW for a 100 cm female is -1.95 kg: both the ideal
        # and adjusted Cockcroft-Gault paths must refuse cleanly.
        with self.assertRaises(EgfrError):
            core.ideal_body_weight_kg("F", 100.0)
        with self.assertRaises(EgfrError):
            core.cg_weight_kg("ideal", "F", 100.0, 40.0)
        with self.assertRaises(EgfrError):
            core.cg_weight_kg("adjusted", "F", 100.0, 40.0)


CSV_PAEDIATRIC = "id,age,sex,creatinine,height_cm\n" \
                 "C01,8,F,0.6,128\n" \
                 "C02,12,M,1.0,140\n"


class CliPaediatricConvertTests(unittest.TestCase):
    def _convert(self, tmp, text=CSV_PAEDIATRIC, *extra):
        src = write_csv(tmp, text)
        out = Path(tmp) / "out.csv"
        proc = run_cli("convert", str(src), "--out", str(out), *extra)
        return proc, out

    def test_end_to_end_mgdl(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, CSV_PAEDIATRIC,
                                      "--scr-unit", "mg/dL",
                                      "--paediatric-schwartz")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("bedside Schwartz", proc.stdout)
            with out.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 2)
            # Hand-computed: 0.413 x 128 / 0.6 = 88.1067 -> 88.1;
            # 0.413 x 140 / 1.0 = 57.82 -> 57.8.
            self.assertEqual(rows[0]["egfr_schwartz_ml_min_1.73m2"],
                             "88.1")
            self.assertEqual(rows[1]["egfr_schwartz_ml_min_1.73m2"],
                             "57.8")
            self.assertIn("Schwartz", rows[0]["egfr_schwartz_equation"])
            self.assertIn("2009", rows[0]["egfr_schwartz_equation"])
            # No adult columns may appear in a paediatric run.
            self.assertNotIn("egfr_cr_ml_min_1.73m2", rows[0])
            self.assertNotIn("egfr_cr_cys_ml_min_1.73m2", rows[0])

    def test_sex_column_not_required(self):
        # The Schwartz equation has no sex term, so a paediatric file
        # without a sex column must still compute.
        text = "age,creatinine,height_cm\n8,0.6,128\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text, "--scr-unit", "mg/dL",
                                      "--paediatric-schwartz")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with out.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows[0]["egfr_schwartz_ml_min_1.73m2"],
                             "88.1")

    def test_umol_matches_mgdl(self):
        # 53.04 umol/L is exactly 0.6 mg/dL (53.04 / 88.4), so the
        # 128 cm case must reproduce the 88.1 oracle value.
        text = "age,creatinine,height_cm\n8,53.04,128\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text, "--scr-unit", "umol/L",
                                      "--paediatric-schwartz")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with out.open() as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows[0]["scr_used_mg_dl"], "0.6000")
            self.assertEqual(rows[0]["egfr_schwartz_ml_min_1.73m2"],
                             "88.1")

    def test_missing_scr_unit_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, CSV_PAEDIATRIC,
                                      "--paediatric-schwartz")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("refuses to guess", proc.stderr)
            self.assertFalse(out.exists())

    def test_mixed_adult_row_refused_no_output(self):
        text = ("age,sex,creatinine,height_cm\n"
                "8,F,0.6,128\n"
                "40,M,1.0,175\n")
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text, "--scr-unit", "mg/dL",
                                      "--paediatric-schwartz")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("row 2", proc.stderr)
            self.assertIn("18 or over", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)

    def test_missing_height_value_refused(self):
        text = "age,sex,creatinine,height_cm\n8,F,0.6,\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, text, "--scr-unit", "mg/dL",
                                      "--paediatric-schwartz")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("height_cm is missing", proc.stderr)
            self.assertFalse(out.exists())

    def test_missing_height_column_refused(self):
        text = "age,sex,creatinine\n8,F,0.6\n"
        with tempfile.TemporaryDirectory() as tmp:
            proc, _ = self._convert(tmp, text, "--scr-unit", "mg/dL",
                                    "--paediatric-schwartz")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("'height_cm' not found", proc.stderr)

    def test_adult_options_refused_in_paediatric_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(
                tmp, CSV_PAEDIATRIC, "--scr-unit", "mg/dL",
                "--paediatric-schwartz", "--cockcroft-gault",
                "--cg-weight", "actual")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("--paediatric-schwartz", proc.stderr)
            self.assertFalse(out.exists())


class CliPaediatricSingleTests(unittest.TestCase):
    def test_single_paediatric_no_sex_needed(self):
        proc = run_cli("single", "--age", "8", "--scr", "0.6",
                       "--scr-unit", "mg/dL", "--height-cm", "128",
                       "--paediatric-schwartz")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("88.1 mL/min/1.73 m2", proc.stdout)
        self.assertIn("Schwartz", proc.stdout)

    def test_single_paediatric_adult_age_refused(self):
        proc = run_cli("single", "--age", "18", "--scr", "0.6",
                       "--scr-unit", "mg/dL", "--height-cm", "170",
                       "--paediatric-schwartz")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("18 or over", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_single_paediatric_without_height_refused(self):
        proc = run_cli("single", "--age", "8", "--scr", "0.6",
                       "--scr-unit", "mg/dL", "--paediatric-schwartz")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--height-cm", proc.stderr)

    def test_single_paediatric_with_deindex_refused(self):
        proc = run_cli("single", "--age", "8", "--scr", "0.6",
                       "--scr-unit", "mg/dL", "--height-cm", "128",
                       "--weight-kg", "30", "--paediatric-schwartz",
                       "--deindex")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--paediatric-schwartz", proc.stderr)

    def test_single_adult_without_sex_refused_cleanly(self):
        # --sex became optional at the argparse level only so the
        # paediatric mode can omit it; adult mode must still refuse
        # its absence with a clean error, never a traceback.
        proc = run_cli("single", "--age", "60", "--scr", "1.2",
                       "--scr-unit", "mg/dL")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--sex is required", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)


class CliSingleAndCheckTests(unittest.TestCase):
    def test_single_mgdl(self):
        proc = run_cli("single", "--age", "60", "--sex", "M",
                       "--scr", "1.2", "--scr-unit", "mg/dL")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("69.2 mL/min/1.73 m2", proc.stdout)

    def test_single_umol_matches(self):
        proc = run_cli("single", "--age", "60", "--sex", "M",
                       "--scr", "106.08", "--scr-unit", "umol/L")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("69.2 mL/min/1.73 m2", proc.stdout)

    def test_single_missing_unit_refused(self):
        proc = run_cli("single", "--age", "60", "--sex", "M",
                       "--scr", "1.2")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("refuses to guess", proc.stderr)

    def test_single_scys_without_unit_refused(self):
        proc = run_cli("single", "--age", "60", "--sex", "M",
                       "--scr", "1.2", "--scr-unit", "mg/dL",
                       "--scys", "1.0")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--scys-unit", proc.stderr)

    def test_single_under_18_refused(self):
        proc = run_cli("single", "--age", "12", "--sex", "F",
                       "--scr", "0.7", "--scr-unit", "mg/dL")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("under 18", proc.stderr)

    def test_single_unknown_unit_refused(self):
        proc = run_cli("single", "--age", "60", "--sex", "M",
                       "--scr", "1.2", "--scr-unit", "mmol/L")
        self.assertNotEqual(proc.returncode, 0)
        self.assertNotIn("Traceback", proc.stderr)

    def test_check_subcommand(self):
        proc = run_cli("check")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS", proc.stdout)


class HeightWeightUnitTests(unittest.TestCase):
    """--height-unit cm|in and --weight-unit kg|lb: declared, exact factors.

    Hand oracles: 70 in x 2.54 = 177.8 cm exactly; 100 lb x 0.45359237 =
    45.359237 kg exactly. The same person must compute the same BSA,
    de-indexed eGFR and Cockcroft-Gault values either way.
    """

    DEMO_FLAGS = ("--scr-unit", "mg/dL", "--scys-unit", "mg/L",
                  "--cockcroft-gault", "--cg-weight", "actual",
                  "--deindex")
    COMPUTED = ("bsa_m2_mosteller", "egfr_cr_deindexed_ml_min",
                "cockcroft_gault_crcl_ml_min", "cockcroft_gault_weight")

    def test_core_exact_factors(self):
        self.assertAlmostEqual(core.height_to_cm(70.0, "in"), 177.8,
                               places=9)
        self.assertEqual(core.height_to_cm(177.8, "cm"), 177.8)
        self.assertAlmostEqual(core.weight_to_kg(100.0, "lb"), 45.359237,
                               places=9)
        self.assertEqual(core.weight_to_kg(45.359237, "kg"), 45.359237)
        self.assertIsNone(core.height_to_cm(None, "in"))
        self.assertIsNone(core.weight_to_kg(None, "lb"))

    def test_core_unit_spellings_and_refusals(self):
        self.assertEqual(core.normalise_height_unit(" IN "), "in")
        self.assertEqual(core.normalise_height_unit("cm"), "cm")
        self.assertEqual(core.normalise_weight_unit("LB"), "lb")
        self.assertEqual(core.normalise_weight_unit("kg"), "kg")
        for bad in ("mm", "m", "inch", ""):
            with self.assertRaises(EgfrError):
                core.normalise_height_unit(bad)
        for bad in ("stone", "g", "lbs", ""):
            with self.assertRaises(EgfrError):
                core.normalise_weight_unit(bad)

    def test_declared_units_match_hand_converted_row(self):
        # 60 M, Scr 1.2 mg/dL, 70 in (177.8 cm), 100 lb (45.359237 kg).
        raw = ("age,sex,creatinine,height_cm,weight_kg\n"
               "60,M,1.2,70,100\n")
        hand = ("age,sex,creatinine,height_cm,weight_kg\n"
                "60,M,1.2,177.8,45.359237\n")
        with tempfile.TemporaryDirectory() as tmp:
            src_raw = write_csv(tmp, raw, "raw.csv")
            out_raw = Path(tmp) / "raw_out.csv"
            proc = run_cli("convert", str(src_raw), "--out", str(out_raw),
                           "--height-unit", "in", "--weight-unit", "lb",
                           *self.DEMO_FLAGS)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("height unit declared: in", proc.stdout)
            self.assertIn("weight unit declared: lb", proc.stdout)
            src_hand = write_csv(tmp, hand, "hand.csv")
            out_hand = Path(tmp) / "hand_out.csv"
            proc2 = run_cli("convert", str(src_hand), "--out",
                            str(out_hand), *self.DEMO_FLAGS)
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertNotIn("height unit declared", proc2.stdout)
            self.assertNotIn("weight unit declared", proc2.stdout)
            with out_raw.open() as fh:
                got = list(csv.DictReader(fh))[0]
            with out_hand.open() as fh:
                want = list(csv.DictReader(fh))[0]
            for col in self.COMPUTED:
                self.assertEqual(got[col], want[col], col)
            # Input columns are echoed as entered; the conversions live
            # in the computed columns, the way creatinine already does.
            self.assertEqual(got["height_cm"], "70")
            self.assertEqual(got["weight_kg"], "100")
            self.assertNotEqual(got["height_cm"], want["height_cm"])

    def test_defaults_leave_demo_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.csv"
            proc = run_cli("convert", str(ROOT / "examples" /
                                          "patients.csv"),
                           "--out", str(out), *self.DEMO_FLAGS)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(
                out.read_bytes(),
                (ROOT / "examples" / "patients_egfr.csv").read_bytes())
            self.assertNotIn("height unit declared", proc.stdout)
            self.assertNotIn("weight unit declared", proc.stdout)

    def test_unknown_height_unit_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, "--height-unit", "mm")
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(len(proc.stderr.strip().splitlines()), 1)
            self.assertIn("--height-unit", proc.stderr)
            self.assertIn("not understood", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)

    def test_unknown_weight_unit_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._convert(tmp, "--weight-unit", "stone")
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(len(proc.stderr.strip().splitlines()), 1)
            self.assertIn("--weight-unit", proc.stderr)
            self.assertIn("not understood", proc.stderr)
            self.assertFalse(out.exists())
            self.assertNotIn("Traceback", proc.stderr)

    def test_paediatric_height_in_inches(self):
        # Age 8, height 50 in = 127 cm exactly.
        inch = ("id,age,sex,creatinine,height_cm\n"
                "c1,8,M,0.6,50\n")
        cm = ("id,age,sex,creatinine,height_cm\n"
              "c1,8,M,0.6,127\n")
        with tempfile.TemporaryDirectory() as tmp:
            src_in = write_csv(tmp, inch, "inch.csv")
            out_in = Path(tmp) / "inch_out.csv"
            proc = run_cli("convert", str(src_in), "--out", str(out_in),
                           "--scr-unit", "mg/dL", "--paediatric-schwartz",
                           "--height-unit", "in")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("height unit declared: in", proc.stdout)
            src_cm = write_csv(tmp, cm, "cm.csv")
            out_cm = Path(tmp) / "cm_out.csv"
            proc2 = run_cli("convert", str(src_cm), "--out", str(out_cm),
                            "--scr-unit", "mg/dL", "--paediatric-schwartz")
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            with out_in.open() as fh:
                got = list(csv.DictReader(fh))[0]
            with out_cm.open() as fh:
                want = list(csv.DictReader(fh))[0]
            self.assertEqual(got["egfr_schwartz_ml_min_1.73m2"],
                             want["egfr_schwartz_ml_min_1.73m2"])
            self.assertEqual(got["egfr_schwartz_equation"],
                             want["egfr_schwartz_equation"])

    def test_single_matches_hand_converted_values(self):
        declared = run_cli(
            "single", "--age", "60", "--sex", "M", "--scr", "1.2",
            "--scr-unit", "mg/dL", "--height-cm", "70", "--weight-kg",
            "100", "--height-unit", "in", "--weight-unit", "lb",
            "--deindex", "--cockcroft-gault", "--cg-weight", "actual")
        self.assertEqual(declared.returncode, 0, declared.stderr)
        self.assertIn("height unit declared: in", declared.stdout)
        self.assertIn("weight unit declared: lb", declared.stdout)
        hand = run_cli(
            "single", "--age", "60", "--sex", "M", "--scr", "1.2",
            "--scr-unit", "mg/dL", "--height-cm", "177.8", "--weight-kg",
            "45.359237", "--deindex", "--cockcroft-gault",
            "--cg-weight", "actual")
        self.assertEqual(hand.returncode, 0, hand.stderr)
        strip = lambda s: [ln for ln in s.splitlines()
                           if "unit declared" not in ln]
        self.assertEqual(strip(declared.stdout), strip(hand.stdout))

    def test_single_unknown_unit_refused(self):
        proc = run_cli("single", "--age", "60", "--sex", "M",
                       "--scr", "1.2", "--scr-unit", "mg/dL",
                       "--height-cm", "170", "--height-unit", "mm",
                       "--deindex", "--weight-kg", "70")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(len(proc.stderr.strip().splitlines()), 1)
        self.assertIn("--height-unit", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def _convert(self, tmp, *extra):
        src = write_csv(tmp, CSV_BASIC)
        out = Path(tmp) / "out.csv"
        proc = run_cli("convert", str(src), "--out", str(out),
                       "--scr-unit", "mg/dL", *extra)
        return proc, out


if __name__ == "__main__":
    unittest.main()
