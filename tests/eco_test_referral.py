"""Scientific and economic checks for the project-proxy referral experiment."""

import argparse
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from rcc import config as C
from rcc.eco_costs import CostAssumptions, apply_costs
from rcc.eco_referral import (
    add_arguments, evaluate_referrals, load_inputs, referral_scores, save_report, split_patients,
)


def performance(discrepancies=None, errors=None, target=.25):
    return evaluate_referrals(
        {"diagnosis": np.array([.1, .2, .5, .9])},
        {"diagnosis": np.array([.95, .7, .3, .1])},
        [True, False, False, False] if discrepancies is None else discrepancies,
        [False, True, False, False] if errors is None else errors,
        [2, 0, 1, 2], target=target)


def central_selected(table, kind="observed_policy"):
    return table[table.central_cost_scenario & table.selected_operating_point
                 & (table.result_kind == kind)].iloc[0]


class EconomicReferralTests(unittest.TestCase):
    def test_historical_project_is_used_even_if_current_gdc_project_differs(self):
        ids = ["TCGA-AA-0001", "TCGA-AA-0002", "TCGA-AA-0003"]
        labels = C.CLASSES
        cohort = pd.DataFrame({"patient_id": ids, "label": labels, "y": [0, 1, 2],
                               "label_source": ["ricketts2018:PanKidney Pathology"] * 3,
                               "project_id": ["TCGA-KIRC", "TCGA-KIRP", "TCGA-KICH"]})
        source = pd.DataFrame({"patient_id": ids, "Original TCGA project": ["KIRC", "KIRP", "KIRC"]})
        reviewed = pd.DataFrame({"patient_id": ids, "label": labels})
        features = {"image": np.zeros((3, 2)), "rna": np.zeros((3, 2))}
        with patch("rcc.eco_referral.load_data", return_value=(features, np.array([0, 1, 2]))), \
                patch("rcc.eco_referral.pd.read_parquet", return_value=cohort), \
                patch("rcc.eco_referral.fetch_labels", return_value=Path("mmc2.xlsx")), \
                patch("rcc.eco_referral.read_label_table", return_value=source), \
                patch("rcc.eco_referral.map_labels", return_value=(reviewed, None)), \
                patch("rcc.eco_referral.sha256", return_value="test-hash"):
            _, _, initial, _, metadata = load_inputs()
            np.testing.assert_array_equal(initial, [0, 1, 0])
            self.assertEqual(metadata["n_historical_current_project_differences"], 1)
            source.loc[2, "Original TCGA project"] = "UNKNOWN"
            with self.assertRaisesRegex(ValueError, "unsupported original TCGA project"):
                load_inputs()

    def test_confident_correct_model_can_flag_initial_proxy_discrepancy(self):
        probabilities = {name: np.array([[.01, .01, .98], [.98, .01, .01]])
                         for name in ("image", "rna", "fusion")}
        scores = referral_scores(probabilities, np.array([0, 0]))
        np.testing.assert_allclose(scores["diagnosis"], [.99, .02])
        np.testing.assert_allclose(scores["jsd"], 0)
        reviewed = np.array([2, 0])
        table = evaluate_referrals(
            {"diagnosis": np.array([.01, .02, .1, .2])},
            {"diagnosis": scores["diagnosis"]}, reviewed != [0, 0],
            probabilities["fusion"].argmax(axis=1) != reviewed, reviewed, target=.25)
        row = table[table.selected_operating_point & (table.result_kind == "observed_policy")].iloc[0]
        self.assertEqual((row.n_referred, row.n_discrepancies_referred, row.n_model_errors_referred), (1, 1, 0))

    def test_all_discrepancies_are_held_out_with_reproducible_patient_partitions(self):
        y = np.repeat([0, 1, 2], [464, 255, 81])
        initial = y.copy()
        initial[-15:] = 0
        train, calibration, test = split_patients(y, initial)
        self.assertEqual(tuple(map(len, (train, calibration, test))), (471, 157, 172))
        self.assertEqual(len(set(np.r_[train, calibration, test])), 800)
        self.assertTrue(np.all(initial[train] == y[train]))
        self.assertTrue(np.all(initial[calibration] == y[calibration]))
        self.assertTrue(set(range(785, 800)).issubset(test))
        for a, b in zip((train, calibration, test), split_patients(y, initial)):
            np.testing.assert_array_equal(a, b)

    def test_review_labels_change_scoring_but_not_thresholds_or_referrals(self):
        a = performance()
        b = performance([False, True, False, True], [True, False, True, False])
        pd.testing.assert_frame_equal(
            a[["policy", "threshold", "n_referred", "calibration_review_fraction"]],
            b[["policy", "threshold", "n_referred", "calibration_review_fraction"]])

    def test_random_rows_are_exact_expectations_at_identical_workload(self):
        table = performance()
        selected = table[table.selected_operating_point]
        a = selected[selected.result_kind == "observed_policy"].iloc[0]
        b = selected[selected.result_kind == "random_expectation"].iloc[0]
        self.assertEqual((a.n_referred, b.n_referred), (1, 1))
        self.assertEqual(a.n_discrepancies_referred, 1)
        self.assertEqual(b.n_discrepancies_referred, .25)
        self.assertEqual(b.n_discrepancies_missed, .75)
        self.assertEqual(b.discrepancy_capture, .25)

    def test_ties_and_zero_denominators_do_not_become_zero_cost_per_error(self):
        table = evaluate_referrals(
            {"entropy": np.zeros(4)}, {"entropy": np.zeros(4)},
            [False] * 4, [False] * 4, [0, 1, 2, 0])
        selected = table[table.selected_operating_point]
        self.assertTrue((selected.n_referred == 0).all())
        self.assertTrue(table.discrepancy_capture.isna().all())
        costed = apply_costs(table, CostAssumptions(), 10)
        self.assertTrue(costed.labor_cost_per_discrepancy_usd.isna().all())
        self.assertTrue(costed.total_cost_per_discrepancy_usd.isna().all())
        self.assertTrue((table[table.target_review_fraction == 1].n_referred == 4).all())

    def test_costs_and_supportable_system_budget_have_known_analytical_values(self):
        costs = CostAssumptions(hourly_wage=120, review_minutes=20)
        table = apply_costs(performance(), costs, 100)
        observed = central_selected(table)
        random = central_selected(table, "random_expectation")
        self.assertAlmostEqual(observed.review_hours, 1/3)
        self.assertEqual(observed.review_labor_cost_usd, 40)
        self.assertEqual(observed.labor_cost_per_discrepancy_usd, 40)
        self.assertEqual(random.labor_cost_per_discrepancy_usd, 160)
        self.assertEqual(observed.labor_advantage_at_equal_expected_capture_usd, 120)
        self.assertEqual(observed.max_additional_system_cost_supported_usd, 120)
        self.assertTrue(np.isnan(observed.total_cost_usd))
        self.assertFalse(observed.system_costs_complete)
        self.assertEqual(observed.unpriced_system_costs, "development;integration;licensing;operating;compute")
        self.assertEqual(random.total_cost_usd, 40)

    def test_explicit_allocations_and_measured_compute_are_included(self):
        costs = CostAssumptions(hourly_wage=120, development_cost=100, integration_cost=10,
                                licensing_cost=5, operating_cost=3, compute_hourly_rate=36)
        table = apply_costs(performance(), costs, model_seconds=100)
        row = central_selected(table)
        self.assertEqual(row.compute_cost_usd, 1)
        self.assertEqual(row.known_system_cost_usd, 119)
        self.assertEqual(row.total_cost_usd, 159)
        self.assertEqual(row.total_cost_per_discrepancy_usd, 159)
        self.assertTrue(row.system_costs_complete)
        self.assertEqual(row.net_known_cost_advantage_at_equal_expected_capture_usd, 1)

    def test_partial_system_costs_remain_partial(self):
        row = central_selected(apply_costs(performance(), CostAssumptions(development_cost=50), 3))
        self.assertEqual(row.known_system_cost_usd, 50)
        self.assertTrue(np.isnan(row.total_cost_usd))
        self.assertIn("compute", row.unpriced_system_costs)

    def test_duration_sensitivity_changes_costs_but_not_referrals(self):
        table = apply_costs(performance(), CostAssumptions(hourly_wage=120), 1)
        rows = table[table.selected_operating_point & (table.result_kind == "observed_policy")]
        np.testing.assert_allclose(rows.review_labor_cost_usd, [20, 40, 60])
        self.assertTrue((rows.n_referred == 1).all())
        self.assertTrue((rows.n_discrepancies_referred == 1).all())

    def test_new_graph_and_table_are_the_only_saved_report_files(self):
        table = apply_costs(performance(), CostAssumptions(), 1)
        with tempfile.TemporaryDirectory() as temp, patch.object(C, "ROOT", Path(temp)):
            paths = save_report(table)
            self.assertEqual({p.name for p in paths[0].parent.iterdir()},
                             {"eco_results.csv", "eco_results.png"})
            saved = pd.read_csv(paths[0])
            self.assertEqual(len(saved), len(table))
            np.testing.assert_allclose(saved.review_labor_cost_usd, table.review_labor_cost_usd)
            self.assertTrue(saved.loc[saved.result_kind == "observed_policy", "total_cost_usd"].isna().all())
            self.assertGreater(paths[1].stat().st_size, 1000)

    def test_invalid_probabilities_and_proxy_labels_are_rejected(self):
        prob = {name: np.array([[1., 0, 0]]) for name in ("image", "rna", "fusion")}
        for initial in ([3], [np.nan], [.5]):
            with self.subTest(initial=initial), self.assertRaises(ValueError):
                referral_scores(prob, np.array(initial))
        prob["fusion"] = np.array([[.8, .8, 0]])
        with self.assertRaises(ValueError):
            referral_scores(prob, np.array([0]))

    def test_cli_rejects_invalid_cost_inputs_and_deduplicates_durations(self):
        parser = argparse.ArgumentParser()
        add_arguments(parser)
        for flag, value in (("--hourly-wage", "nan"), ("--review-minutes", "0"),
                            ("--development-cost", "-1"), ("--compute-hourly-rate", "inf")):
            with self.subTest(flag=flag), self.assertRaises(SystemExit):
                parser.parse_args([flag, value])
        args = parser.parse_args(["--sensitivity-minutes", "20", "10", "20"])
        self.assertEqual(CostAssumptions.from_args(args).durations, [10, 20])

    def test_main_retains_pat_default_and_adds_economic_dispatch(self):
        import main

        with tempfile.TemporaryDirectory() as temp, patch.object(C, "PROCESSED", Path(temp)):
            for filename in main.PROCESSED_FILES:
                (Path(temp) / filename).touch()
            with patch.object(main, "run") as pat:
                main.main(["--score", "entropy", "--review-fraction", ".1"])
                pat.assert_called_once_with(score="entropy", review_fraction=.1)
            with patch("rcc.eco_referral.run_from_args") as economic:
                main.main(["--branch", "economic", "--review-minutes", "30"])
                self.assertEqual(economic.call_args.args[0].review_minutes, 30)


if __name__ == "__main__":
    unittest.main()
