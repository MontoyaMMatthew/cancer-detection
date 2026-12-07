"""Referral prioritization using original-project proxies and reviewed RCC labels.

Only calibration scores set thresholds. All project/review-discrepant patients
are held out from development. One economic graph and one CSV are written.
"""

import argparse
import hashlib
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, StrMethodFormatter
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split

from rcc import config as C
from rcc.data.download import fetch_labels, map_labels, read_label_table, sha256
from rcc.eco_costs import CostAssumptions, add_arguments as add_cost_arguments, apply_costs
from rcc.PAT_review import review_fraction, review_scores
from rcc.train import load_data, predict_probabilities


SCORE_LABELS = {
    "diagnosis": "Initial-proxy disagreement",
    "entropy": "Fusion uncertainty",
    "jsd": "Image–RNA disagreement",
    "combined": "Combined referral score",
}


def add_arguments(parser):
    parser.add_argument("--score", choices=["all", *SCORE_LABELS], default="all",
                        help="referral policies to compare (default: all four)")
    parser.add_argument("--review-fraction", type=review_fraction, default=0.2,
                        help="calibration review target marked on the graph (default: 0.2)")
    add_cost_arguments(parser)


def load_inputs():
    """Verify cohort alignment and derive proxies from Table S1 historical projects."""
    X, y = load_data()
    cohort = pd.read_parquet(C.PROCESSED / "cohort.parquet")
    expected_y = cohort["label"].map({label: i for i, label in enumerate(C.CLASSES)})
    if (cohort.empty or not cohort["patient_id"].is_unique
            or expected_y.isna().any() or not np.array_equal(expected_y.to_numpy(), y)
            or not np.array_equal(np.unique(y), [0, 1, 2])
            or not cohort["label_source"].str.startswith("ricketts2018:").all()):
        raise ValueError("Expected unique patients with aligned, reviewed Ricketts labels and all three classes")
    for values in X.values():
        if values.ndim != 2 or len(values) != len(cohort) or not np.isfinite(values).all():
            raise ValueError("Expected finite image/RNA features aligned to the cohort")
    label_path = fetch_labels()
    source = read_label_table(label_path)
    reviewed, _ = map_labels(source, column="PanKidney Pathology")
    joined = reviewed.set_index("patient_id")["label"].reindex(cohort["patient_id"])
    if not np.array_equal(joined.to_numpy(), cohort["label"].to_numpy()):
        raise ValueError("Table S1 reviewed labels differ from the processed cohort; reconcile source versions first")
    if "Original TCGA project" not in source:
        raise ValueError("Table S1 must contain 'Original TCGA project' for historical initial-label proxies")
    projects = source[["patient_id", "Original TCGA project"]].copy()
    projects["project"] = projects["Original TCGA project"].str.strip().str.upper().str.replace(
        "TCGA-", "", regex=False)
    if (projects.groupby("patient_id")["project"].nunique(dropna=False) > 1).any():
        raise ValueError("Conflicting original projects for a patient in Table S1")
    projects = projects.drop_duplicates("patient_id").set_index("patient_id")["project"]
    historical = projects.reindex(cohort["patient_id"])
    mapped = historical.map({key.removeprefix("TCGA-"): C.CLASSES.index(value)
                             for key, value in C.PROJECT_TO_CLASS.items()})
    if mapped.isna().any():
        raise ValueError("Missing or unsupported original TCGA project; cannot construct initial-label proxy")
    initial = mapped.to_numpy(dtype=int)
    metadata = {
        "initial_label_source": "Ricketts Table S1 Original TCGA project mapped to subtype (PROXY)",
        "annotation_sha256": sha256(label_path),
        "cohort_sha256": sha256(C.PROCESSED / "cohort.parquet"),
        "n_historical_current_project_differences": int((
            "TCGA-" + historical.to_numpy() != cohort["project_id"].to_numpy()).sum()),
    }
    return X, y, initial, cohort["patient_id"].to_numpy(), metadata


def split_patients(y, initial):
    """60/20/20 split of concordant patients, plus ALL discrepancies in evaluation."""
    y, initial = np.asarray(y), np.asarray(initial)
    if y.ndim != 1 or y.shape != initial.shape:
        raise ValueError("Expected aligned one-dimensional reviewed and initial labels")
    discrepant = np.flatnonzero(y != initial)
    concordant = np.flatnonzero(y == initial)
    development, ordinary_test = train_test_split(
        concordant, test_size=0.2, stratify=y[concordant], random_state=C.SEED)
    train, calibration = train_test_split(
        development, test_size=0.25, stratify=y[development], random_state=C.SEED)
    return train, calibration, np.r_[ordinary_test, discrepant]


def referral_scores(probabilities, initial):
    scores = review_scores(probabilities)
    initial = np.asarray(initial)
    n = len(probabilities["fusion"])
    if (initial.shape != (n,) or not np.isin(initial, [0, 1, 2]).all()
            or not np.issubdtype(initial.dtype, np.integer)):
        raise ValueError("Expected one integer initial-label proxy in 0..2 for each prediction")
    diagnosis = 1 - probabilities["fusion"][np.arange(n), initial]
    return {"diagnosis": diagnosis, "entropy": scores["entropy"], "jsd": scores["jsd"],
            "combined": (diagnosis + scores["entropy"] + scores["jsd"]) / 3}


def evaluate_referrals(calibration_scores, test_scores, discrepancies, model_errors,
                       reviewed, target=0.2):
    """Observed policies and analytic random expectations at matched workloads."""
    if not 0 < target < 1:
        raise ValueError("Review target must lie strictly between zero and one")
    discrepancies, model_errors = np.asarray(discrepancies, bool), np.asarray(model_errors, bool)
    reviewed = np.asarray(reviewed)
    n = len(discrepancies)
    if not n or discrepancies.shape != model_errors.shape or reviewed.shape != (n,):
        raise ValueError("Expected nonempty aligned evaluation outcomes")
    total_d, total_e = int(discrepancies.sum()), int(model_errors.sum())
    rows = []
    fractions = np.unique(np.r_[np.arange(21) / 20, target])
    for name, calibration in calibration_scores.items():
        calibration, scores = np.asarray(calibration), np.asarray(test_scores[name])
        if (calibration.ndim != 1 or not len(calibration) or scores.shape != (n,)
                or not np.isfinite(calibration).all() or not np.isfinite(scores).all()
                or (calibration < 0).any() or (calibration > 1).any()
                or (scores < 0).any() or (scores > 1).any()):
            raise ValueError("Expected finite calibration/evaluation scores in [0, 1]")
        for fraction in fractions:
            threshold = (np.inf if fraction == 0 else -np.inf if fraction == 1
                         else np.quantile(calibration, 1 - fraction, method="higher"))
            referred = scores > threshold
            k = int(referred.sum())
            common = {
                "matched_policy": name, "target_review_fraction": fraction,
                "selected_operating_point": bool(fraction == target), "threshold": threshold,
                "calibration_review_fraction": float((calibration > threshold).mean()),
                "n_test": n, "n_discrepancies": total_d, "n_model_errors": total_e,
                "evaluation_discrepancy_prevalence": total_d / n,
                "n_referred": k, "referral_fraction": k / n,
            }
            for random in (False, True):
                m = k * total_d / n if random else int(discrepancies[referred].sum())
                e = k * total_e / n if random else int(model_errors[referred].sum())
                rows.append({**common,
                    "policy": "random" if random else name,
                    "result_kind": "random_expectation" if random else "observed_policy",
                    "n_discrepancies_referred": m, "n_discrepancies_missed": total_d - m,
                    "n_referred_without_discrepancy": k - m,
                    "discrepancy_capture": m / total_d if total_d else np.nan,
                    "referral_yield": m / k if k else np.nan,
                    "n_model_errors_referred": e, "n_model_errors_unreferred": total_e - e,
                    "n_chromophobe_test": int((reviewed == 2).sum()),
                    "n_chromophobe_referred": (k * (reviewed == 2).mean() if random
                                                else int((reviewed[referred] == 2).sum())),
                })
    return pd.DataFrame(rows)


def save_report(table):
    """The sole economic report pair; every plotted value is in the CSV."""
    out = C.ROOT / "outputs"
    out.mkdir(exist_ok=True)
    paths = out / "eco_results.csv", out / "eco_results.png"
    table.to_csv(paths[0], index=False, float_format="%.12g", na_rep="")
    central = table[table["central_cost_scenario"]]
    fig, ax = plt.subplots(figsize=(9.5, 6.5))
    for name, group in central[central["result_kind"] == "observed_policy"].groupby("policy", sort=False):
        group = group.sort_values("review_labor_cost_usd")
        line, = ax.plot(group["review_labor_cost_usd"], group["discrepancy_capture"],
                        marker=".", label=SCORE_LABELS[name])
        selected = group[group["selected_operating_point"]]
        ax.scatter(selected["review_labor_cost_usd"], selected["discrepancy_capture"],
                   s=60, color=line.get_color(), edgecolor="black", zorder=3)
    random = central[central["result_kind"] == "random_expectation"].drop_duplicates("n_referred")
    random = random.sort_values("review_labor_cost_usd")
    ax.plot(random["review_labor_cost_usd"], random["discrepancy_capture"],
            linestyle="--", color="0.4", label="Random selection (expected)")
    first = central.iloc[0]
    target = central.loc[central["selected_operating_point"], "target_review_fraction"].iloc[0]
    ax.set(xlabel="Estimated specialist review-labor expenditure (USD)",
           ylabel="Project–reviewed discrepancies referred",
           title=f"RCC referral prioritization: enriched evaluation (n = {int(first.n_test)})",
           ylim=(-0.02, 1.04), xlim=(0, None))
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.xaxis.set_major_formatter(StrMethodFormatter("${x:,.0f}"))
    ax.grid(alpha=0.2)
    ax.legend(loc="lower right")
    fig.text(0.5, 0.035,
             f"{first.review_minutes:g} min/review assumed; ${first.hourly_wage_usd:,.2f}/hour. "
             "System costs excluded from this labor-only graph.\n"
             f"Circles: {target:.0%} calibration referral target; actual workloads vary.\n"
             "Initial diagnoses are project-derived proxies. No clinical yield or cash savings established.",
             ha="center", fontsize=8)
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    fig.savefig(paths[1], dpi=160)
    plt.close(fig)
    return paths


def run(score="all", review_fraction=0.2, costs=None):
    if score not in {"all", *SCORE_LABELS} or not 0 < review_fraction < 1:
        raise ValueError("Invalid economic score or review fraction")
    costs = costs or CostAssumptions()
    X, y, initial, patient_ids, metadata = load_inputs()
    train, calibration, test = split_patients(y, initial)
    print(f"Economic split: {len(train)} train / {len(calibration)} calibration / {len(test)} evaluation; seed {C.SEED}")
    print(f"Held out all {int((initial != y).sum())} original-project/reviewed-label discrepancies. Initial labels are PROXIES.")
    started = time.perf_counter()
    probabilities = predict_probabilities(X, y, train, np.r_[calibration, test])
    model_seconds = time.perf_counter() - started
    scores = referral_scores(probabilities, initial[np.r_[calibration, test]])
    names = list(SCORE_LABELS) if score == "all" else [score]
    nc = len(calibration)
    predictions = probabilities["fusion"][nc:].argmax(axis=1)
    table = evaluate_referrals(
        {name: scores[name][:nc] for name in names},
        {name: scores[name][nc:] for name in names},
        initial[test] != y[test], predictions != y[test], y[test], target=review_fraction)
    metadata.update({"n_train": len(train), "n_calibration": nc, "seed": C.SEED,
                     "fusion_macro_f1": f1_score(y[test], predictions, average="macro"),
                     "evaluation_interpretation": "enriched retrospective project-proxy challenge; not clinical referral yield"})
    for name, indices in (("train", train), ("calibration", calibration), ("evaluation", test)):
        metadata[f"{name}_patients_sha256"] = hashlib.sha256(
            "\n".join(patient_ids[indices]).encode()).hexdigest()
    for name, value in metadata.items():
        table[name] = value
    table = apply_costs(table, costs, model_seconds)
    paths = save_report(table)
    selected = table[table["central_cost_scenario"] & table["selected_operating_point"]]
    print(selected[["policy", "result_kind", "n_referred", "n_discrepancies_referred",
                    "discrepancy_capture", "review_labor_cost_usd", "labor_cost_per_discrepancy_usd"]].to_string(index=False))
    print(f"Model fitting + prediction: {model_seconds:.2f} seconds (not deployment latency).")
    print("Unknown system costs remain unpriced; review minutes are hypothetical.")
    print(f"Saved {paths[0]} and {paths[1]}")
    return table


def run_from_args(args):
    return run(score=args.score, review_fraction=args.review_fraction,
               costs=CostAssumptions.from_args(args))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    run_from_args(parser.parse_args())
