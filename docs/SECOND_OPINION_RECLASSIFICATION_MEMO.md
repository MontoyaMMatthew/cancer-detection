# Future Second-Opinion Review Under Label Noise and Model Error

**Project:** Multimodal H&E + RNA classification of renal cell carcinoma subtypes  
**Date:** November 25, 2026  
**Status:** Deferred research proposal; no implementation or new validation results.  
**Current assignment direction:** Option 1, focused on model-error capture under a limited expert-review budget. The current pipeline continues to use Ricketts' reviewed labels. Training on original TCGA labels is a separate future experiment.

## Clarified objective

Train image, RNA, and fusion classifiers using verified original TCGA subtype annotations, then investigate whether disagreement and uncertainty can flag unreliable predictions on patients excluded from training. Use Ricketts' reviewed histology as an evaluation reference and consider compatible Madrigal annotations as a separate exploratory comparison.

> Can a model trained on imperfect original annotations support a review policy that identifies potentially erroneous predictions on new cases, including errors that may arise from training-label noise, while using expert review capacity efficiently?

The intended long-term value is helping clinicians or pathologists decide which newly encountered predictions deserve closer inspection. Historical reclassification supplies retrospective evaluation evidence for this question. Detecting membership in an already reclassified group is not the primary objective.

This clarifies the earlier version of this memo: the central experiment changes the **training-label source**, rather than only asking whether a classifier already trained on reviewed labels refers historically revised patients.

## Separate the possible problems

- **Training-label noise:** an original annotation used to train the classifier may be inaccurate or inconsistent with the intended target. Such annotations may affect what the model learns and its predictions on future patients.
- **Model error:** a prediction disagrees with the reviewed reference. A model can make errors even when its training labels are accurate.
- **Possible annotation error on a new case:** a prediction or another modality conflicts with an existing recorded diagnosis. This motivates investigation but does not establish that the recorded diagnosis is wrong.

A new patient is not part of the training set, so that patient's recorded label does not itself introduce training-label noise into an already fitted model. The question is whether a model learned from imperfect labels produces unreliable predictions on that patient, or whether the patient's available annotation merits review.

Disagreement and uncertainty are candidate referral signals, not validated tests of which problem caused a flag. Technical variation, specimen mismatch, biological heterogeneity, and limits of the three-class model may also contribute. Both modalities can agree confidently on an incorrect prediction.

## Proposed experiment and label roles

For each patient, preserve separate fields for the original annotation, reviewed histology, alternative molecular assignment, and model outputs. Never replace one annotation silently with another.

| Component | Proposed use |
| --- | --- |
| Verified original TCGA subtype label | Training target for the experimental classifiers |
| Original diagnosis on an evaluation case | Optional model–diagnosis discrepancy signal, only in a workflow where that diagnosis is already available |
| Ricketts reviewed histology | Primary retrospective evaluation reference; withheld from experimental training and initial referral decisions |
| Madrigal transcriptomic assignment | Separate exploratory annotation comparison after specimen matching and label-space verification |
| Image–RNA disagreement and fusion entropy | Candidate referral signals computed without knowing the new patient's reviewed diagnosis |

The repository's existing `project_labels()` function maps GDC project membership to provisional labels. It does not establish verified original diagnoses. Before implementation, obtain and document the actual original subtype annotations. If project membership is used as a fallback, describe the experiment explicitly as training on cohort-origin proxies and limit conclusions accordingly.

### Predictions on new cases versus review of an existing diagnosis

Two future workflows should remain distinguishable:

1. **Prediction review on a newly encountered case:** image and RNA inputs produce a subtype prediction and a referral score. No existing diagnosis is required for the disagreement/uncertainty gate. The expert assesses flagged predictions.
2. **Second opinion on an already annotated case:** the system can additionally compare its prediction with the diagnosis available at that time. Confident model–diagnosis disagreement may warrant consideration even when entropy is low.

In either workflow, define when RNA and pathology inputs become available. A system requiring processed tumor RNA supports review after those data exist; the retrospective experiment does not establish earlier availability.

## What the retrospective outcomes mean

Let `y_original` denote the verified original label, `y_reviewed` the Ricketts label, and `prediction` the model's output. Keep these indicators separate:

- **Prediction error against the reviewed reference:** `prediction != y_reviewed`.
- **Observed original–reviewed annotation difference:** `y_original != y_reviewed`.
- **Model disagreement with the original diagnosis:** `prediction != y_original`.

| Observed pattern | Interpretation for review research |
| --- | --- |
| Original and reviewed labels agree; prediction differs | Model error without an observed original–reviewed annotation difference |
| Original and reviewed labels differ; prediction matches the reviewed label | The model recovers the reviewed assignment; comparison with the original diagnosis could motivate a useful second opinion even though the prediction is correct against the reference |
| Original and reviewed labels differ; prediction matches the original label | Prediction error against the reviewed reference, consistent with reproducing the original assignment; this alone does not prove a causal effect of training-label noise |
| Original and reviewed labels differ; prediction matches neither | Prediction error plus an annotation discrepancy requiring separate interpretation |

Measure referral behavior within each group. An annotation difference is not interchangeable with a prediction error. Agreement between original and reviewed labels also does not establish an infallible negative for every kind of annotation problem.

## Evaluation and a comparison of training-label effects

1. **Verify annotations and joins.** Record label definitions, versions, patient/specimen identifiers, and unresolved matches. Keep project origin as metadata. Freeze the eligible cohort and common three-class mapping before model comparisons.
2. **Separate patients before fitting.** Train experimental image/RNA/fusion models on original labels from training patients only. Keep scaling, PCA, fusion fitting, and policy selection within the appropriate development partitions. Do not use evaluation patients' original labels as training examples.
3. **Set referral rules without reviewed evaluation labels.** Begin with the existing PAT-style score thresholds and an explicitly chosen review budget. Do not choose thresholds after inspecting which evaluation patients were reclassified or mispredicted. Any future supervised referral estimator needs its own separated development and evaluation data.
4. **Evaluate patients excluded from training.** Compare random referral, uncertainty alone, image–RNA disagreement, and a prespecified combination at comparable workloads. Add model–original-diagnosis disagreement only for the already-annotated workflow. Never feed the original–reviewed difference into a gate that is being evaluated for discovering that difference.
5. **Run a paired training-label comparison.** Fit a second model using Ricketts labels for the same training patients, with the same inputs, partitions, modeling procedure, and evaluation patients. Score both models against the same reviewed evaluation reference. This tests how changing the training annotations affects error and referral performance. Keep reviewed evaluation labels out of both fitting procedures. Differences support an annotation-source effect within this experiment; they do not identify the cause of every individual error or establish clinical truth.
6. **Check generalization and confounding.** Report subtype/site results and compare revised chromophobe cases with unchanged chromophobe cases. Use patient-level uncertainty estimates where feasible. The already inspected test split supports exploration; new independent data are needed for confirmation. Held-out TCGA patients simulate newly encountered cases but are not prospective clinical validation.

Retrospective analysis can reuse paired image/RNA features, but the current PAT runner explicitly requires Ricketts label provenance. This proposal needs a deliberate future implementation preserving both label sources. It must not be implemented by overwriting the current cohort or bypassing that provenance check.

## Ricketts and Madrigal as supporting references

Ricketts' reviewed histology provides the primary comparator for identifying prediction errors under the intended three-class target. Verified original-to-reviewed changes provide evidence of annotation discrepancies and can help characterize where referral succeeds or fails. They do not by themselves establish a current need for rereview or patient benefit.

Madrigal's broader six-class scheme, as identified in the planning discussion, requires verification of exact assignments and a documented compatibility mapping. Preserve additional tumor types, special annotations, and missing or ambiguous assignments separately. Do not force every category into clear cell, papillary, or chromophobe. Evaluate compatible shared-class assignments separately from cases outside the model's output space.

Madrigal transcriptomic assignments and the RNA classifier share evidence, so their agreement is not independent confirmation of a diagnostic error. These annotations concern overlapping TCGA patients and do not create an external validation cohort. Source versions, supplementary assignments, and specimen joins remain to be verified before implementation.

## Measurable value and expert-facing output

The economic hypothesis is that referral signals can direct limited expert attention toward unreliable predictions or informative discrepancies on new cases. Measure:

- Model-error capture and errors remaining outside the queue, against the reviewed reference.
- Model-error yield per review and per expert hour, with actual review-time measurement when available.
- Original–reviewed discrepancy capture and yield as separate supporting endpoints; report overlap with model errors without double-counting.
- Preparation time, review burden, time to resolution, and expert-confirmed useful clarification or correction.
- Full-cohort classification performance, subtype-specific referral rates, and both confident errors and referred correct predictions.

An expert-facing evidence packet could show separate modality outputs, the referral reason, available original-diagnosis provenance, specimen context, and fixed biological signature scores where appropriate. PAT scores explain why the policy flags a case; they do not fully explain the subtype prediction or establish that a diagnosis is wrong.

Later expert assessment should include sampled unflagged cases as well as flagged cases to investigate missed opportunities. Review outcomes may remain unresolved. Referral does not mean correction, and released capacity or financial savings remain hypotheses until measured. The system supports expert judgment; no automatic relabeling or diagnosis replacement is proposed.

## Scope and references

This memo preserves a future research direction from the November 25 planning discussion. The selected assignment remains focused on model-error capture using the current reviewed-label pipeline. No training run, annotation audit, new-case evaluation, or clinical validation was performed for this memo.

- [Current implementation and limitations](../README.md).
- [Disagreement, Reclassification, and Patient Review Strategy](DISAGREEMENT_AND_RECLASSIFICATION_MEMO.md).
- [Scope of the Minimal Review Branch and Deferred Analyses](PAT_DEFERRED_IMPLEMENTATION_MEMO.md).
- [Target Definition and Evaluation Memo](TARGET_AND_EVAL_MEMO.md).
- Ricketts et al. (2018), [The Cancer Genome Atlas Comprehensive Molecular Characterization of Renal Cell Carcinoma](https://doi.org/10.1016/j.celrep.2018.03.075); [saved paper](../papers/ricketts_et_al.pdf) and [Table S1](../data/raw/labels/mmc2.xlsx).
- Madrigal et al. (2026 preprint, version recorded in the existing strategy), [Single-cell gene programs define subtype identity and metastatic trajectories in renal cell carcinoma](https://doi.org/10.64898/2026.07.14.26357682); [saved paper](../papers/madrigal_et_al.pdf). The existing strategy identifies Supplementary Data Tables 2 and 8 for assignments and signatures; obtaining and verifying those resources remains deferred.
