# Disagreement, Reclassification, and Patient Review Strategy

**Project:** Multimodal H&E + RNA classification of renal cell carcinoma subtypes  
**Date:** November 18, 2026  
**Status:** Full research strategy. A minimal score-threshold review branch is implemented; the Madrigal annotation join and broader analyses remain proposed. See [the implementation scope memo](PAT_DEFERRED_IMPLEMENTATION_MEMO.md) for the current boundary and deferred work.

## Purpose

Extend the current image-only, RNA-only, and late-fusion classifiers with a patient-level review gate and an annotation audit. The research question is:

> Do disagreement and uncertainty identify unreliable predictions, and can historical reclassification, molecular annotations, and technical metadata help explain the flagged patients?

The extension has two distinct purposes: decide which predictions warrant review, and investigate why those predictions conflict with a reference annotation. It will preserve the Ricketts labels as the primary reference and record alternative annotations separately. Disagreement will not automatically trigger relabeling.

## Research foundation and patent connection

### Patent: deciding whether to use an AI prediction

**US12573033B2**, *Systems and methods for processing electronic images using uncertainty estimation*, names Ran Godrich, Christopher Kanan, and Siqi Liu as inventors, with Paige AI Inc. as assignee. Its priority date is **January 12, 2022**, and its grant date is **March 10, 2026**.

Granted **claim 1** describes providing pathology slide images to a learned model that estimates certainty that a predetermined AI system will predict accurately, compares that certainty with a threshold, and recommends against using the system below the threshold. The proposed gate adapts this review-decision concept to existing patient representations and modality predictions. Entropy or disagreement thresholding alone is a simplified adaptation, not a reproduction of every element of claim 1. A learned error-risk model would be a later extension if sample size supports it.

Both dates follow Ricketts, but priority precedes MCFN's May 27, 2024 online publication. The 2026 grant therefore does not establish a post-MCFN multimodal invention. The papers below supply biological interpretation; the patent supplies the decision-support rationale, not evidence that the proposed gate works in RCC.

[Google Patents: specification and granted claims](https://patents.google.com/patent/US12573033B2/en#C1).

### Ricketts: reviewed histology and historical reclassification

Ricketts et al., *The Cancer Genome Atlas Comprehensive Molecular Characterization of Renal Cell Carcinoma* (**April 3, 2018**), supplies the reviewed subtype labels already used by this project. The paper reports reassignment of 15 tumors originally submitted as clear cell RCC to chromophobe RCC.

The current `data/processed/availability.csv` contains **800 eligible patients**, including **15 TCGA-KIRC patients whose Ricketts label is chromophobe**. This is an existing historical reclassification group for analysis. Project membership is a cohort-origin proxy and must remain distinct from a directly documented original diagnosis.

Successful prediction of chromophobe for these patients demonstrates recovery of reviewed histology. These cases do not necessarily remain ambiguous or require referral after correction; their classification performance and referral rate answer different questions.

[Paper](https://doi.org/10.1016/j.celrep.2018.03.075) · [Saved PDF](../papers/ricketts_et_al.pdf) · [Table S1](../data/raw/labels/mmc2.xlsx).

### Madrigal: alternative molecular annotations and biological explanations

Madrigal et al., *Single-cell gene programs define subtype identity and metastatic trajectories in renal cell carcinoma* (**July 16, 2026 preprint**), reports transcriptomic reassignment of 86/889 TCGA tumors relative to TCGA annotations, including 15 clear cell papillary renal cell tumors (ccpRCTs). It also investigates translocation RCC, subtype signatures, and gene programs describing variation within tumors and subtypes.

These are **not automatically 86 errors in Ricketts' reviewed labels**. The actual annotations must be joined and compared. Madrigal's Supplementary Data Table 2 provides transcriptomic assignments; Table 8 provides subtype-signature genes. Published gene-program resources can support subsequent biological interpretation.

ccpRCT and translocation RCC are outside the current clear-cell/papillary/chromophobe output space. Such assignments must be retained as separate categories, rather than forced into one of the three classes. Normal-like annotations also require explicit handling and specimen review.

The RNA classifier and Madrigal assignments share transcriptomic evidence. Their agreement is supporting evidence, not independent confirmation that a histologic label is wrong. Available DNA alterations or blinded pathology assessment would provide more independent support. CASP14 RNA expression may motivate ccpRCT investigation but does not reproduce the paper's protein assay.

[Preprint](https://doi.org/10.64898/2026.07.14.26357682) · [Saved PDF](../papers/madrigal_et_al.pdf) · [Authors' code](https://github.com/csglab/RCC_manuscript) · [TCGA analysis notebook](https://csglab.github.io/RCC_manuscript/notebooks/tcga_analysis.html).

## First runnable branch

The first implementation should produce an audit table, annotation-transition plots, and review-performance curves using the existing frozen image and RNA features. It does not require whole-slide segmentation, foundation-model fine-tuning, or a new subtype classifier.

1. **Persist patient partitions and probabilities.** Extend `rcc/train.py` to retain image, RNA, and fusion probability vectors, patient IDs, fold assignments, and reference labels. Keep all records from a patient together.
2. **Join annotation provenance.** Link cohort origin, Ricketts labels, and available Madrigal assignments. Verify sample types and specimen correspondence before reducing sample-level annotations to patients. Record missing, conflicting, and unmatched annotations; do not guess them.
3. **Compute review scores.** Compare confidence-only, disagreement-only, and combined gates using development-selected settings.
4. **Evaluate held-out predictions.** Use outer patient-level cross-validation, with preprocessing, fusion training, calibration, and gate selection confined to development partitions.
5. **Export an evidence table and figures.** Preserve every patient's prediction and referral status, including accepted errors and referred correct predictions.

The existing 160-patient test results have already been inspected. Further analyses on that split are exploratory, not a new untouched confirmation. Outer cross-validation supports the proposed retrospective comparison; external validation remains future work.

### Review scores

For each patient, let `p_image`, `p_rna`, and `p_fusion` be aligned three-class probability vectors.

- **Label disagreement:** whether image and RNA argmax predictions differ.
- **Distribution disagreement:** Jensen-Shannon divergence between `p_image` and `p_rna`. Use base-2 logarithms so the divergence is bounded between 0 and 1; specify divergence rather than its square-root distance.
- **Uncertainty:** normalized entropy, `H(p) / log2(3)`, for each model; compare fusion entropy with modality-specific uncertainty.

Start with transparent score-based gates and a simple prespecified combination whose settings are selected within development folds. Include a random-ranking reference. A learned error-risk model is optional: errors may be too sparse to support reliable fitting. Any such model needs cross-fitted development predictions and separate evaluation of the gate itself.

Calibration must also use development data. High predicted probability, low entropy, or agreement between models does not establish correctness.

### Patient-level audit fields

| Category | Fields |
| --- | --- |
| Identity and provenance | Patient ID, slide IDs, selected RNA sample/file, annotation source/version, fold |
| Annotations | TCGA project, documented original diagnosis if available, raw and mapped Ricketts labels, Madrigal assignment, match status |
| Predictions | Image/RNA/fusion probabilities and classes; error relative to each applicable reference |
| Review | Label disagreement, Jensen-Shannon divergence, entropy, gate score, referral decision |
| Biology | Fixed published subtype-signature scores; selected gene-program scores; available independent molecular evidence |
| Technical context | Tissue source site, slide count, specimen correspondence, available purity/quality/batch information |

Preserve raw labels such as Ricketts' papillary subgroups alongside the three-class mapping. Separate annotation-change flags from prediction-error flags; they may overlap but are not interchangeable.

## Interpreting flagged cases

| Pattern | Hypothesis to investigate |
| --- | --- |
| Image follows Ricketts; RNA follows a different Madrigal assignment | Morphology-molecular discordance, annotation ambiguity, or modality-specific bias |
| Both models conflict with Ricketts and agree with Madrigal | Candidate annotation discrepancy or shared model bias |
| Madrigal assigns ccpRCT or translocation RCC | A patient outside the classifier's intended three-class label space |
| Flags concentrate at a site or accompany low purity/specimen mismatch | Technical variation, tissue composition, or sampling differences |
| Both models agree but conflict with applicable references | A confident shared error that disagreement alone misses |

Begin biological interpretation with fixed published subtype signatures, using the authors' scoring procedure where available. Consider proximal-tubule identity, HIF2/hypoxia, EMT, and immune/stromal programs as secondary explanatory analyses. Distinguish subtype identity from variation within a subtype. Do not discover explanatory signatures on the entire cohort and then present their associations as held-out evidence.

## Plots and outcome measures

Treat **prediction-error detection** and **annotation-discordance detection** as separate endpoints. The former uses error against the primary Ricketts reference; the latter uses documented differences between annotation systems. Detection of an annotation difference is not proof of detection of a wrong diagnosis.

| Plot | Question | Measures |
| --- | --- | --- |
| Annotation-transition heatmaps | How do cohort origin, reviewed histology, and molecular annotation differ? | Counts, row percentages, matched denominator, reassignment rate; separate additional tumor types |
| Disagreement distributions by annotation group | Are historically reclassified or molecularly discordant patients more discordant? | Median difference and patient-bootstrap interval; enrichment odds ratio and Fisher's exact test for sparse groups |
| Disagreement versus uncertainty scatterplot | Do the scores identify different cases? | Mark model errors, annotation changes, and additional-subtype assignments; report error-detection AP and AUROC |
| Risk-coverage curves for alternative gates | Does referral concentrate errors into a manageable queue? | Retained-case error rate, area under the risk-coverage curve, review fraction, and error-capture fraction |
| Patient evidence heatmap | What biological/technical evidence characterizes flags? | Probabilities, annotations, signatures, and metadata; exploratory signature associations with multiplicity correction |
| Calibration plot | Does predicted confidence correspond to observed correctness? | Multiclass Brier score or log loss; development-only calibration |

Definitions:

- **Coverage:** accepted patients divided by all evaluated patients.
- **Retained risk:** errors among accepted patients divided by accepted patients, against the specified reference.
- **Error capture:** errors referred divided by all errors, against the same reference.
- **Review yield:** errors among referred patients divided by referred patients.
- **Annotation-discordance capture:** annotation-discordant patients referred divided by all matched annotation-discordant patients.

Use a prespecified operational comparison, such as an approximately **20% review budget**, with threshold selection confined to development folds. Report actual achieved coverage in evaluation folds. AP must be accompanied by the corresponding positive prevalence, whether errors or annotation differences. Metrics are undefined when their denominator is zero.

Continue reporting full-cohort macro-F1, per-class precision/recall, and confusion matrices. Add subtype-specific coverage and retained errors: apparent improvement must not be driven solely by referring the smallest or hardest subtype. Referred patients remain unresolved, not automatically corrected.

Use paired patient-bootstrap intervals for model/gate differences. For comparisons restricted to particular subtypes or sites, show sample and error counts and treat sparse estimates descriptively. Repeated cross-validation predictions from one patient must not be treated as independent patients.

## Sensitivity analyses

### 1. Reference-label sensitivity

First keep predictions fixed and rescore them against Ricketts and compatible Madrigal labels on identical patients. This isolates dependence on the reference annotation. Separately, retrain with alternative labels using identical patients and partitions to investigate training-label effects. Do not conflate these experiments.

Analyze the historical Ricketts reclassification group separately, including recovery of chromophobe and its referral rate. Retain original cohort membership only as audit metadata, never as a predictor.

### 2. Label-space sensitivity

Compare the full Ricketts-defined cohort with the subset Madrigal also places within the same three broad classes. Keep additional-subtype assignments as a separate review-detection endpoint. Improvement after removing these patients describes a narrower population, not an automatically better model. Report annotation-match coverage and characteristics of unmatched patients.

### 3. Site-held-out sensitivity

Extend the existing site-held-out proposal in `TARGET_AND_EVAL_MEMO.md` to include disagreement, calibration, and referral performance. Use grouped partitions where class coverage permits. Examine whether flags cluster by site and whether gate benefit persists when evaluating unfamiliar sites. Tissue source site is a proxy for collection context, not complete scanner or RNA-batch metadata.

### 4. Specimen and subgroup sensitivity

Compare the full matched-patient cohort with patients having stronger specimen correspondence, where metadata permit. Compare individual-slide predictions with patient-averaged embeddings and quantify within-patient variation. Examine papillary subgroups, slide count, purity, age, and sex with explicit denominators. These slices are exploratory unless prespecified and adequately represented.

### 5. Gate and biological-feature ablation

Compare confidence alone, disagreement alone, and their combination at comparable review workloads. Initially reserve gene signatures/programs for interpretation. Adding them to the gate is a separate experiment requiring development-only selection and new evaluation. RNA-derived explanatory scores and published TCGA-derived annotations do not provide independent validation simply because they come from another paper.

## Deliverables and decision criteria

Proposed outputs are `patient_review_audit.csv`, `annotation_transitions.png`, `disagreement_uncertainty.png`, `risk_coverage.png`, and a compact sensitivity-results table. These are planned artifacts, not existing results.

The branch is informative if it establishes whether disagreement adds error-detection value beyond confidence at a comparable review workload, identifies whether benefits persist across sites/subtypes, and documents the evidence behind annotation-disputed cases. Failure to improve referral performance is still a useful result. Neither agreement with Madrigal nor improved scores after excluding disputed cases establishes clinical correctness or readiness.

Automatic relabeling, expanded-subtype training, and prospective clinical use are subsequent questions requiring additional evidence and adjudication.

## Related project documents

- [Target definition and evaluation memo](TARGET_AND_EVAL_MEMO.md)
- [Dataset selection memo](DATASET_SELECTION_MEMO.md)
- [Data sources](DATA_SOURCES.md)
- [Current project implementation and limitations](../README.md)
