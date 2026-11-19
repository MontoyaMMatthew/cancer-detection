"""Patent-informed review thresholds and their held-out risk-coverage report.

Adapts the review decision in US12573033B2 claim 1 using score thresholds,
not a learned certainty model. Only calibration scores determine thresholds.
"""

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from rcc import config as C
from rcc.train import load_data, predict_probabilities

SCORE_LABELS = {
    "jsd": "Image-RNA disagreement",
    "entropy": "Fusion uncertainty",
    "combined": "Combined",
}


def review_fraction(value):
    fraction = float(value)
    if not 0 < fraction < 1:
        raise argparse.ArgumentTypeError("review fraction must be between 0 and 1")
    return fraction


def add_arguments(parser):
    parser.add_argument(
        "--score", choices=["all", *SCORE_LABELS], default="all",
        help="review scores shown in the graph and table (default: all three)",
    )
    parser.add_argument(
        "--review-fraction", type=review_fraction, default=0.2,
        help="target calibration review fraction highlighted on the curve (default: 0.2)",
    )


def entropy(prob):
    """Shannon entropy in bits, with zero-probability terms defined as zero."""
    return -(prob * np.log2(np.clip(prob, np.finfo(float).tiny, 1))).sum(axis=1)


def review_scores(probabilities):
    """All scores lie in [0, 1]; larger values favor referral for review."""
    image, rna, fusion = (probabilities[name] for name in ("image", "rna", "fusion"))
    for prob in (image, rna, fusion):
        if (prob.ndim != 2 or prob.shape != image.shape or prob.shape[1] != 3
                or not np.isfinite(prob).all() or (prob < 0).any()
                or not np.allclose(prob.sum(axis=1), 1)):
            raise ValueError("Expected aligned, finite three-class probability distributions")
    jsd = np.clip(entropy((image + rna) / 2) - (entropy(image) + entropy(rna)) / 2, 0, 1)
    uncertainty = np.clip(entropy(fusion) / np.log2(3), 0, 1)
    return {"jsd": jsd, "entropy": uncertainty, "combined": (jsd + uncertainty) / 2}


def split_patients(y):
    """Preserve the original 20% test; reserve 20% of all patients for thresholds."""
    development, test = train_test_split(
        np.arange(len(y)), test_size=0.2, stratify=y, random_state=C.SEED,
    )
    train, calibration = train_test_split(
        development, test_size=0.25, stratify=y[development], random_state=C.SEED,
    )
    return train, calibration, test


def evaluate_review(calibration_scores, test_scores, errors, target=0.2):
    """One numerical row per calibration-selected threshold, including endpoints."""
    errors = np.asarray(errors, dtype=bool)
    fractions = np.unique(np.r_[np.arange(21) / 20, target])
    rows = []
    for name, calibration in calibration_scores.items():
        scores = test_scores[name]
        for fraction in fractions:
            if fraction == 0:
                threshold = np.inf  # accept all
            elif fraction == 1:
                threshold = -np.inf  # refer all
            else:
                threshold = np.quantile(calibration, 1 - fraction, method="higher")
            referred = scores > threshold  # ties are accepted, consistently in both sets
            n_referred = int(referred.sum())
            n_accepted = len(errors) - n_referred
            referred_errors = int(errors[referred].sum())
            accepted_errors = int(errors[~referred].sum())
            rows.append({
                "score": name,
                "target_review_fraction": fraction,
                "selected_operating_point": bool(fraction == target),
                "threshold": threshold,
                "calibration_review_fraction": float((calibration > threshold).mean()),
                "n_test": len(errors),
                "n_accepted": n_accepted,
                "n_referred": n_referred,
                "n_accepted_errors": accepted_errors,
                "n_referred_errors": referred_errors,
                "coverage": n_accepted / len(errors),
                "retained_error_rate": accepted_errors / n_accepted if n_accepted else np.nan,
                "error_capture": referred_errors / errors.sum() if errors.any() else np.nan,
                "review_yield": referred_errors / n_referred if n_referred else np.nan,
            })
    return pd.DataFrame(rows)


def save_report(table):
    """Write exactly one CSV and one graph, drawing only values in that CSV."""
    out = C.ROOT / "outputs"
    out.mkdir(exist_ok=True)
    csv_path, graph_path = out / "PAT_results.csv", out / "PAT_results.png"
    table.to_csv(csv_path, index=False, float_format="%.12g", na_rep="")
    fig, ax = plt.subplots(figsize=(8, 5.5))
    for name, group in table.groupby("score", sort=False):
        curve = group.dropna(subset=["retained_error_rate"]).sort_values("coverage")
        line, = ax.plot(
            curve["coverage"], curve["retained_error_rate"],
            marker=".", label=SCORE_LABELS[name],
        )
        point = curve[curve["selected_operating_point"]]
        ax.scatter(point["coverage"], point["retained_error_rate"],
                   s=65, color=line.get_color(), edgecolor="black", zorder=3)
    baseline = table[table["target_review_fraction"] == 0].iloc[0]
    ax.axhline(baseline["n_accepted_errors"] / baseline["n_test"],
               color="0.5", linestyle="--", label="No review")
    ax.set(xlim=(0, 1.02), ylim=(0, None),
           xlabel="Accepted test patients (coverage)", ylabel="Error rate among accepted patients",
           title=f"RCC review gate: held-out fusion predictions (n = {baseline['n_test']})")
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(alpha=0.2)
    ax.legend(loc="best")
    target = table.loc[table["selected_operating_point"], "target_review_fraction"].iloc[0]
    fig.text(0.5, 0.035,
             f"Circles: {target:.0%} calibration review target; actual test coverage varies.\n"
             "Thresholds use calibration scores only. Errors use Ricketts labels; referred cases remain unresolved.",
             ha="center", fontsize=8)
    fig.tight_layout(rect=(0, 0.10, 1, 1))
    fig.savefig(graph_path, dpi=160)
    plt.close(fig)
    return csv_path, graph_path


def run(score="all", review_fraction=0.2):
    if score not in {"all", *SCORE_LABELS} or not 0 < review_fraction < 1:
        raise ValueError("Invalid score or review fraction")
    X, y = load_data()
    cohort = pd.read_parquet(C.PROCESSED / "cohort.parquet")
    if (not cohort["patient_id"].is_unique or len(cohort) != len(y)
            or any(len(values) != len(y) for values in X.values())
            or not np.array_equal(np.unique(y), [0, 1, 2])):
        raise ValueError("Expected one aligned row per patient and all three RCC classes")
    if not cohort["label_source"].str.startswith("ricketts2018:").all():
        raise ValueError("Review evaluation requires reviewed Ricketts labels; rebuild with --labels ricketts")
    train, calibration, test = split_patients(y)
    print(f"Review split: {len(train)} train / {len(calibration)} calibration / {len(test)} test; seed {C.SEED}")
    probabilities = predict_probabilities(X, y, train, np.r_[calibration, test])
    scores = review_scores(probabilities)
    names = list(SCORE_LABELS) if score == "all" else [score]
    n_calibration = len(calibration)
    table = evaluate_review(
        {name: scores[name][:n_calibration] for name in names},
        {name: scores[name][n_calibration:] for name in names},
        probabilities["fusion"][n_calibration:].argmax(axis=1) != y[test],
        target=review_fraction,
    )
    table["n_train"], table["n_calibration"], table["seed"] = len(train), n_calibration, C.SEED
    paths = save_report(table)
    selected = table[table["selected_operating_point"]]
    print(selected[["score", "n_referred", "coverage", "retained_error_rate", "error_capture"]].to_string(index=False))
    print(f"Saved {paths[0]} and {paths[1]}")
    return table
