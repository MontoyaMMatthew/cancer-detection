"""Scientific invariants of the review gate; run with unittest discovery."""

import argparse
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from rcc import config as C
from rcc.PAT_review import (
    add_arguments, evaluate_review, review_scores, save_report, split_patients,
)


class ReviewTests(unittest.TestCase):
    def test_scores_handle_zero_probabilities_and_known_extremes(self):
        scores = review_scores({
            "image": np.array([[1., 0, 0], [1., 0, 0]]),
            "rna": np.array([[0., 1, 0], [1., 0, 0]]),
            "fusion": np.array([[1., 0, 0], [1/3, 1/3, 1/3]]),
        })
        np.testing.assert_allclose(scores["jsd"], [1, 0])
        np.testing.assert_allclose(scores["entropy"], [0, 1])
        np.testing.assert_allclose(scores["combined"], [0.5, 0.5])

    def test_invalid_probability_mass_is_rejected(self):
        with self.assertRaises(ValueError):
            review_scores({name: np.array([[0.8, 0.8, 0.]])
                           for name in ("image", "rna", "fusion")})

    def test_thresholds_are_independent_of_test_outcomes(self):
        calibration = {"jsd": np.array([.1, .2, .7, .9])}
        scores = {"jsd": np.array([.1, .8, .9, .4])}
        first = evaluate_review(calibration, scores, [True, True, False, False], target=.5)
        second = evaluate_review(calibration, scores, [False, False, False, False], target=.5)
        pd.testing.assert_frame_equal(
            first[["threshold", "n_accepted", "n_referred"]],
            second[["threshold", "n_accepted", "n_referred"]],
        )
        row = first[first.selected_operating_point].iloc[0]
        self.assertEqual(row.threshold, .7)
        self.assertEqual((row.n_accepted_errors, row.n_referred_errors), (1, 1))
        self.assertEqual((row.coverage, row.retained_error_rate, row.error_capture, row.review_yield),
                         (.5, .5, .5, .5))

    def test_ties_endpoints_and_undefined_metrics(self):
        table = evaluate_review({"jsd": np.zeros(4)}, {"jsd": np.zeros(4)},
                                [False, False, False, False])
        selected = table[table.selected_operating_point].iloc[0]
        self.assertEqual(selected.n_referred, 0)  # scores tied at threshold are accepted
        self.assertTrue(np.isnan(selected.review_yield))
        self.assertTrue(table.error_capture.isna().all())
        all_referred = table[table.target_review_fraction == 1].iloc[0]
        self.assertEqual(all_referred.n_accepted, 0)
        self.assertTrue(np.isnan(all_referred.retained_error_rate))
        self.assertTrue((table.n_accepted + table.n_referred == 4).all())

    def test_selected_grid_fraction_is_not_duplicated(self):
        table = evaluate_review({"jsd": np.array([.1, .5, .9])},
                                {"jsd": np.array([.2, .8])}, [False, True], target=.3)
        self.assertEqual(len(table), 21)
        self.assertEqual(int(table.selected_operating_point.sum()), 1)

    def test_splits_are_disjoint_complete_and_reproducible(self):
        y = np.repeat([0, 1, 2], [464, 255, 81])
        split = split_patients(y)
        self.assertEqual(tuple(map(len, split)), (480, 160, 160))
        self.assertEqual(len(set(np.concatenate(split))), len(y))
        for indices, repeated in zip(split, split_patients(y)):
            np.testing.assert_array_equal(indices, repeated)
            self.assertEqual(set(y[indices]), {0, 1, 2})

    def test_report_writes_only_the_paired_outputs_and_records_counts(self):
        table = evaluate_review({"jsd": np.array([.1, .5, .9])},
                                {"jsd": np.array([.2, .8])}, [False, True])
        with tempfile.TemporaryDirectory() as temp, patch.object(C, "ROOT", Path(temp)):
            paths = save_report(table)
            self.assertEqual({p.name for p in (Path(temp) / "outputs").iterdir()},
                             {"PAT_results.csv", "PAT_results.png"})
            saved = pd.read_csv(paths[0])
            np.testing.assert_array_equal(saved.n_accepted_errors + saved.n_referred_errors, 1)
            self.assertGreater(paths[1].stat().st_size, 1000)

    def test_cli_defaults_and_fraction_validation(self):
        parser = argparse.ArgumentParser()
        add_arguments(parser)
        args = parser.parse_args([])
        self.assertEqual((args.score, args.review_fraction), ("all", .2))
        for value in ["0", "1", "nan"]:
            with self.subTest(value=value), self.assertRaises(SystemExit):
                parser.parse_args(["--review-fraction", value])


if __name__ == "__main__":
    unittest.main()
