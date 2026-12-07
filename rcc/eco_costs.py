"""Explicit cost scenarios for retrospective RCC referral selection.

Wages are not fully loaded employment costs. Review minutes are hypothetical.
Unknown system costs stay unpriced; they are never silently replaced with zero.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import math

import numpy as np
import pandas as pd


WAGE_SOURCE = "https://www.bls.gov/news.release/archives/ocwage_04022025.htm"
ALLOCATIONS = ("development", "integration", "licensing", "operating")


def nonnegative(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("must be finite and nonnegative")
    return number


def positive(value):
    number = nonnegative(value)
    if number == 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


@dataclass(frozen=True)
class CostAssumptions:
    hourly_wage: float = 127.89
    review_minutes: float = 20.0
    sensitivity_minutes: tuple = (10.0, 30.0)
    development_cost: float | None = None
    integration_cost: float | None = None
    licensing_cost: float | None = None
    operating_cost: float | None = None
    compute_hourly_rate: float | None = None

    def __post_init__(self):
        for name in ("hourly_wage", "review_minutes"):
            positive(getattr(self, name))
        for minutes in self.sensitivity_minutes:
            positive(minutes)
        for name in (*[f"{a}_cost" for a in ALLOCATIONS], "compute_hourly_rate"):
            value = getattr(self, name)
            if value is not None:
                nonnegative(value)

    @property
    def durations(self):
        return sorted(set((self.review_minutes, *self.sensitivity_minutes)))

    @classmethod
    def from_args(cls, args):
        return cls(**{name: getattr(args, name) for name in cls.__dataclass_fields__})


def add_arguments(parser):
    parser.add_argument("--hourly-wage", type=positive, default=127.89,
                        help="USD/hour; default is BLS May 2024 mean wage, excluding benefits/overhead")
    parser.add_argument("--review-minutes", type=positive, default=20.0,
                        help="hypothetical minutes per referral; central graph scenario (default: 20)")
    parser.add_argument("--sensitivity-minutes", type=positive, nargs="*", default=[10.0, 30.0],
                        help="additional hypothetical durations in the same results table (default: 10 30)")
    for allocation in ALLOCATIONS:
        parser.add_argument(f"--{allocation}-cost", type=nonnegative, default=None,
                            help=f"USD {allocation} cost ALLOCATED TO THIS COHORT; omitted means unpriced")
    parser.add_argument("--compute-hourly-rate", type=nonnegative, default=None,
                        help="USD per wall-clock compute hour; omitted means unpriced")


def apply_costs(performance, assumptions, model_seconds):
    """Expand the performance table into cost scenarios, without changing referrals.

    Random rows have zero incremental assistant costs. Their capture counts are
    expectations at matched referral volume, not simulated or observed outcomes.
    Model runtime includes fitting/OOF stacking and evaluation predictions; it is
    a retrospective execution measurement, not deployment inference latency.
    """
    nonnegative(model_seconds)
    allocations = {name: getattr(assumptions, f"{name}_cost") for name in ALLOCATIONS}
    compute = (model_seconds / 3600 * assumptions.compute_hourly_rate
               if assumptions.compute_hourly_rate is not None else None)
    known_cost = sum(v for v in (*allocations.values(), compute) if v is not None)
    missing = [name for name, value in (*allocations.items(), ("compute", compute)) if value is None]
    complete = not missing
    scenarios = []
    for minutes in assumptions.durations:
        frame = performance.copy()
        assistant = frame["result_kind"] == "observed_policy"
        frame["review_minutes"] = minutes
        frame["central_cost_scenario"] = minutes == assumptions.review_minutes
        frame["hourly_wage_usd"] = assumptions.hourly_wage
        frame["review_hours"] = frame["n_referred"] * minutes / 60
        frame["review_labor_cost_usd"] = frame["review_hours"] * assumptions.hourly_wage
        frame["model_execution_seconds"] = np.where(assistant, model_seconds, 0.0)
        frame["compute_hourly_rate_usd"] = assumptions.compute_hourly_rate
        frame["compute_cost_usd"] = np.where(assistant, compute if compute is not None else np.nan, 0.0)
        for name, value in allocations.items():
            frame[f"allocated_{name}_cost_usd"] = np.where(
                assistant, value if value is not None else np.nan, 0.0)
        frame["unpriced_system_costs"] = np.where(assistant, ";".join(missing), "")
        frame["system_costs_complete"] = ~assistant | complete
        frame["known_system_cost_usd"] = np.where(assistant, known_cost, 0.0)
        frame["known_cost_subtotal_usd"] = frame["review_labor_cost_usd"] + frame["known_system_cost_usd"]
        frame["total_cost_usd"] = frame["known_cost_subtotal_usd"].where(frame["system_costs_complete"])
        denominator = frame["n_discrepancies_referred"].replace(0, np.nan)
        frame["labor_cost_per_discrepancy_usd"] = frame["review_labor_cost_usd"] / denominator
        frame["total_cost_per_discrepancy_usd"] = frame["total_cost_usd"] / denominator

        # Descriptive budget comparison, not a threshold-selection procedure.
        # A random queue needs N * capture referrals to achieve that capture IN
        # EXPECTATION. This is not expected stopping time to find an exact count.
        random_labor_at_capture = (frame["n_test"] * frame["discrepancy_capture"]
                                   * minutes / 60 * assumptions.hourly_wage)
        advantage = random_labor_at_capture - frame["review_labor_cost_usd"]
        frame["labor_advantage_at_equal_expected_capture_usd"] = advantage
        frame["max_additional_system_cost_supported_usd"] = advantage.clip(lower=0)
        frame["net_known_cost_advantage_at_equal_expected_capture_usd"] = (
            advantage - frame["known_system_cost_usd"])
        frame["wage_source"] = WAGE_SOURCE
        frame["wage_basis"] = "BLS May 2024 mean wage" if assumptions.hourly_wage == 127.89 else "user-supplied rate"
        frame["cost_interpretation"] = "hypothetical review duration; capacity value, not observed cash savings"
        scenarios.append(frame)
    return pd.concat(scenarios, ignore_index=True)
