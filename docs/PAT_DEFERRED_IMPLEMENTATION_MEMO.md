# Scope of the Minimal Review Branch and Deferred Analyses

**Date:** November 18, 2026  
**Decision:** Implement only the computations that directly generate the review-performance graph and its corresponding numerical table. This memo records the rest of the strategy; the README describes implemented behavior only.

## Implemented scope

`python3 main.py` reuses the prepared cohort or builds it, then produces one graph (`outputs/PAT_results.png`) and one numerical table (`outputs/PAT_results.csv`). The original Assignment 10 report remains available through `python3 -m rcc run`.

The branch reuses the original image, RNA, and fusion classifiers. A stratified 60/20/20 patient partition separates model training, threshold calibration, and test evaluation. The outer test partition matches the original seed-42 20% split; it has already been inspected, so this remains an exploratory retrospective evaluation. Training preprocessing and five-fold stacking use training patients only. Thresholds use calibration scores only, not calibration or test error labels. Test labels are used exclusively to evaluate the resulting decisions.

The three review scores are base-2 Jensen-Shannon divergence between image and RNA probabilities, normalized fusion entropy, and their equal-weight average. For each score, calibration quantiles define review thresholds across a fixed workload grid. The default 20% calibration review target is marked on the graph; the table reports actual test coverage and workload counts. Ties at a threshold are accepted. Blank CSV metrics mean undefined denominators; full-referral rows have undefined retained error rate and are not plotted as zero risk. Endpoints explicitly accept or refer all cases.

The risk-coverage graph shows error rate among accepted patients against accepted-patient coverage. Its CSV contains the thresholds, target and achieved calibration review fractions, test counts, accepted and referred errors, retained risk, error capture, and review yield. All curves evaluate the same fusion predictions against the same Ricketts labels, so differences concern review prioritization, not different diagnostic models. Referred predictions remain unresolved.

This is a substantive patent-informed branch because it computes reliability proxies, applies thresholds to make accept/refer decisions, and evaluates the consequences. It adapts the review decision in granted claim 1 of [US12573033B2](https://patents.google.com/patent/US12573033B2/en#C1); it does not implement the claim's learned certainty estimator or establish clinical safety. The descriptive curves do not establish statistical superiority. No patient-level audit or additional performance figure is emitted by the minimal branch.

## Why the default graph changed

The preceding strategy and Part A analysis proposed an annotation-transition heatmap and patient audit. Those require verified additional annotations, while simple transition counts alone do not demonstrate the review gate's purpose. The implemented review-performance graph directly measures the computational extension with existing data. This narrower scope supersedes the proposed default outputs and outer-cross-validation design in those planning documents; it does not alter their biological rationale. Any submitted Part A narrative should be reconciled with this scope before submission.

## Deferred implementations

1. **Madrigal annotation integration and the patient audit.** Obtain Supplementary Data Table 2 and the relevant published resources, record versions and checksums, verify specimen-level joins, and preserve unmatched or conflicting annotations. Use Table 8 for subtype signatures. Additional tumor types such as ccpRCT and translocation RCC must remain outside the existing three-class mapping. RNA-derived assignments are supporting evidence, not independent validation of an RNA classifier.
2. **Annotation-transition reporting.** Compare cohort origin, Ricketts review, and Madrigal assignment on explicitly matched patients. Plot counts and review-flag rates, with a corresponding patient audit. Treat assignment differences and prediction errors as separate endpoints. Assess recovery of reviewed chromophobe in the historical Ricketts reclassification group separately from referral frequency.
3. **Biological interpretation.** Add fixed published subtype signatures and selected HIF2, epithelial-identity, EMT, or immune/stromal program scores. Track gene identifier mappings and scoring provenance. These scores do not independently adjudicate disputed diagnoses; CASP14 RNA is not the paper's protein assay. Avoid discovering signatures on the full evaluation cohort.
4. **Broader validation.** Add patient-level outer cross-validation with inner stacking and calibration, site-held-out splits where subtype coverage permits, and patient-bootstrap intervals. Distinguish variation due to partitions from patient sampling uncertainty. Site is an imperfect proxy for scanner and RNA batch.
5. **Reference and label-space sensitivity.** First keep predictions and patients fixed while changing the applicable reference annotation. Separately retrain on alternate labels with identical partitions. Report additional-subtype and unmatched cases explicitly; excluding disputed cases narrows the evaluated population rather than automatically improving the model.
6. **Subgroup and specimen analyses.** Add per-subtype coverage and error counts, historical reclassification groups, papillary subgroups, age/sex, purity, specimen correspondence, and individual-slide versus averaged-slide predictions. Avoid firm conclusions from sparse groups.
7. **Additional scores and models.** Add binary label disagreement, trained error-risk estimators, probability calibration, or gene-program inputs only with adequate development data and appropriate independent gate evaluation. Both modalities can confidently agree on an incorrect prediction.
8. **Additional selectable reports and metrics.** Add disagreement scatterplots, calibration plots, annotation heatmaps, error-detection AP/AUROC, Brier score/log loss, risk-coverage area, and uncertainty intervals. Each report choice must generate exactly one selected graph and its corresponding numerical table in the same execution. No placeholder CLI options are exposed now.

## Implementation boundaries

All new branch Python files use the `PAT_` prefix. The original Python filenames and baseline command remain intact. The minimal CLI supports score selection and the highlighted review fraction only. New report types, alternative validation schemes, and metric-selection switches will be added only with their actual implementations.

## Sources and related plans

- [Full disagreement and reclassification strategy](DISAGREEMENT_AND_RECLASSIFICATION_MEMO.md).
- Ricketts et al. (April 3, 2018), [The Cancer Genome Atlas Comprehensive Molecular Characterization of Renal Cell Carcinoma](https://doi.org/10.1016/j.celrep.2018.03.075).
- Madrigal et al. (July 16, 2026 preprint), [Single-cell gene programs define subtype identity and metastatic trajectories in renal cell carcinoma](https://doi.org/10.64898/2026.07.14.26357682).
