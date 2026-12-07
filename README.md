# RCC Subtype Classification and Referral Prioritization

**Name / JHU ID:** Matthew M. Montoya / mmonto16  
**Project:** Multimodal H&E and RNA classification of established renal cell carcinoma (RCC)

This repository contains the original Assignment 10 classifier, the Assignment 11
patent-informed `PAT_` review branch, and the Assignment 12 `eco_` economic
referral-prioritization branch. The models classify clear cell, papillary, and
chromophobe tumors. This is retrospective research, not cancer screening or a
validated clinical referral service.

## Quickstart: economic branch

This assignment covers the `eco_` economic referral-prioritization branch only.

**Before you start:**
- Install Python 3.14.
- Get access to the gated [MahmoodLab/TITAN](https://huggingface.co/MahmoodLab/TITAN)
  model on Hugging Face: request access, accept the terms, and create a read token.
  Section 2 has the details.

Run these commands from the project root, the folder that contains `main.py`.
For the submission zip, that folder is `Montoya_RCC_Subtype_Classifier/`.

**macOS / Linux**

```bash
python3.14 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/hf auth login
./.venv/bin/python main.py --branch economic
```

**Windows (PowerShell)**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\hf.exe auth login
.\.venv\Scripts\python.exe main.py --branch economic
```

On the first run, `main.py` downloads the TITAN features and about 4 GB of GDC RNA
files, then builds the cohort in `data/processed/`. Later runs reuse that cohort.
Each run writes one graph and one results table:

- `outputs/eco_results.png`: discrepancy capture against specialist review-labor cost
- `outputs/eco_results.csv`: every value plotted, plus the cost scenarios

**Optional settings** (macOS paths shown; on Windows, use the PowerShell Python
path above):

```bash
# One referral score, with a 10% review target
./.venv/bin/python main.py --branch economic --score combined --review-fraction 0.10

# 30-minute reviews, with 15- and 45-minute sensitivity scenarios
./.venv/bin/python main.py --branch economic --review-minutes 30 --sensitivity-minutes 15 45

# All options, including the hourly wage and system-cost inputs
./.venv/bin/python main.py --branch economic --help
```

`--score` accepts `all` (the default), `diagnosis`, `entropy`, `jsd`, or `combined`.
Section 4 lists the other cost options.

## 1 Scientific and Economic Rationale

### Scientific foundation and patent-informed purpose

**Biological research question.** Does combining diagnostic H&E morphology with primary-tumor RNA expression improve patient-level classification of clear cell, papillary, and chromophobe RCC over the strongest single modality? The extension asks a related computational question: can disagreement or uncertainty concentrate classification errors into a limited review queue, reducing errors among accepted predictions?

**Original capstone research paper.** Ricketts et al., *The Cancer Genome Atlas Comprehensive Molecular Characterization of Renal Cell Carcinoma*, published April 3, 2018, integrates molecular profiles across 843 RCC tumors and supplies reviewed histologic labels.[1] Its review reassigned 15 originally clear-cell tumors to chromophobe. This motivates using reviewed histology rather than project membership; it does not mean that model disagreement proves a reviewed label is wrong. Lipkova et al.'s multimodal integration review supports the late-fusion architecture used by the capstone.[5]

**Challenging research paper.** Ding et al., *Multimodal Co-Attention Fusion Network With Online Data Augmentation for Cancer Subtype Classification* (MCFN; first published May 27, 2024), models interactions between pathology and omics using co-attention and augmentation.[6] It challenges the assumption that simple fusion fully captures complementary information. The present implementation uses frozen image vectors and simpler fusion, so its results are not a reproduction of MCFN. The original fusion advantage of only 0.001 macro-F1 also leaves the benefit of fusion unresolved.

**Granted patent.** US12573033B2, *Systems and methods for processing electronic images using uncertainty estimation*, names Ran Godrich, Christopher Kanan, and Siqi Liu as inventors and Paige AI Inc. as assignee. Its priority date is January 12, 2022, and its grant date is March 10, 2026.[2] Granted claim 1 describes estimating whether a predetermined AI system will predict accurately, comparing certainty with a threshold, and recommending against using that system below threshold. The priority follows Ricketts but precedes MCFN; the later grant does not establish a post-MCFN invention.

**Scientific rationale.** Aggregate F1 does not say which patients warrant review. The new branch preserves subtype prediction and adds an accept/refer decision based on image-RNA disagreement, fusion uncertainty, or their combination. Evaluating the resulting workload and retained error rate tests this decision directly. These calculated reliability proxies adapt the patent's threshold-based review concept; they do not reproduce its learned certainty estimator or independently establish diagnostic safety.

#### How research evidence informed the implementation

| Source | Contribution or challenging evidence | Implemented decision | Supporting evaluation or limitation |
| --- | --- | --- | --- |
| Ricketts et al.[1] | Histologic review reassigned some tumors, making project membership an unreliable subtype label. | Use Table S1 reviewed labels; preserve cohort origin as audit metadata. | Label counts and exclusions are logged; project codes are not predictors. |
| Ding T et al., TITAN[3] | Published slide representations support classification using frozen features. | Download the authors' TCGA embeddings and average diagnostic slides per patient. | Evaluate the image-only classifier; record the feature-file hash in provenance. |
| Lipkova et al.[5] | Late fusion combines predictions from heterogeneous modalities. | Fit logistic fusion on out-of-fold image and RNA probabilities. | Compare against each single modality on identical test patients; the original 0.001 macro-F1 difference does not establish a gain. |
| Ding S et al., MCFN[6] | Co-attention and augmentation model interactions between pathology and omics. | Use simpler late fusion with the available patient vectors and cohort size. | The saved results evaluate this implementation, not a head-to-head reproduction of MCFN. |
| Patent US12573033B2[2] | Estimate reliability and use a threshold to decide whether an AI prediction should be used. | Apply disagreement and entropy thresholds selected from calibration scores. | Compare risk and coverage using the same fusion predictions and a paired numerical table. |
| Capstone evaluation guidance | Separate patients and fit learned preprocessing only within training partitions. | Use patient-level splits, in-pipeline scaling/PCA, out-of-fold stacking, and a separate threshold-calibration partition. | Test labels score the decisions; they do not set review thresholds. |

Madrigal et al.[7] describes gene programs and alternative molecular annotations in RCC, providing biological context for caution when interpreting subtype disagreements. The implemented results use Ricketts labels throughout; disagreement alone does not establish a molecular reassignment or a mistaken reference diagnosis.

#### Architecture changes from the original proposal

The implementation replaces local tissue detection, tiling, CONCH v1.5, and TITAN encoding with the TITAN authors' published TCGA slide embeddings. The image preprocessing step averages diagnostic-slide vectors per patient. The proposed low-count gene filter became a fixed protein-coding annotation filter; scaling and PCA remain inside training folds. These changes retain real patient inputs while reducing local whole-slide computation and preventing data-dependent preprocessing before splitting.

### Economic purpose and position in the existing workflow

The intended product assists a pathologist **after an initial classification and
before selection for additional specialist review**. It provides an additional
reason to prioritize a case when the model gives little support to that initial
diagnosis, is uncertain, or finds conflicting image/RNA evidence. The intended
value is more useful specialist input within available review capacity, or lower
review expenditure for comparable discrepancy capture. A referral remains a
request for expert assessment, not a corrected diagnosis. Required reviews would
continue, and model agreement would not certify a diagnosis as correct.

Current renal-tumor reporting includes histological classification and relevant
immunohistochemistry or molecular studies [8]. Secondary review may occur before
sign-out, after reporting, at tumor boards, or when care transfers between
institutions [9]. CAP/ADASP's 2026 guidance recommends structured review in time
to affect patient management [10]. These recommendations do not establish a
universal referral percentage or workflow.

**Institutional example and market evidence.** MD Anderson offers pathology
consultation, including genitourinary subspecialists, using submitted material
and the original report to provide a written opinion. Its advertised minimum
consultation charge is $571 plus additional testing [11]. This establishes a
billable service, not its delivery cost or willingness to buy this prototype.
BLS reports a May 2024 mean pathologist wage of $127.89/hour, published in 2025
[12]; it is a labor-cost benchmark, not a fully loaded employment rate. Adjacent
commercial competition includes Paige Prostate, authorized as adjunctive
pathology assistance in 2021 for a different disease/task [13]. Alternatives
also include existing clinician-led selection, consultation protocols, random
sampling, and uncertainty-only ranking. The implemented comparator is random
selection; no clinician referral-decision dataset is available.

| Proposed organizational role | Responsibility |
| --- | --- |
| End user: reviewing pathologist | Inspect predictions and referral signals; retain diagnostic and referral authority |
| Economic buyer: pathology medical director | Assess review yield, missed discrepancies, workflow fit, and cost-effectiveness |
| Budget owner: hospital laboratory administrator | Authorize expenditure through the laboratory or departmental budget |

These are customer hypotheses, not confirmed purchasing arrangements. The most
plausible initial adopters are academic pathology departments or molecular
laboratories already holding digitized slides and tumor RNA. A potential offering
is a licensed module integrated with laboratory software. Adoption would require
workflow interviews, a costed pilot, IT/security assessment, finance review, and
procurement. Commercial TITAN-derived use requires prior approval under the model
terms or an appropriately licensed replacement [14]. Development, integration,
licensing, input acquisition, computing, and support costs remain to be established;
the prototype leaves unsupported cost categories unpriced.

## 2 Architecture and Computational Implementation

### Input data, sources, and access

| Input | Source | Access |
| --- | --- | --- |
| Slide embeddings | [MahmoodLab/TITAN](https://huggingface.co/MahmoodLab/TITAN), `TCGA_TITAN_features.pkl` [3] | Gated; approval required |
| RNA expression | [GDC](https://portal.gdc.cancer.gov/), TCGA-KIRC/KIRP/KICH, STAR-Counts, release 46.0 [4] | Open access |
| Reviewed labels | Ricketts et al., Table S1, `PanKidney Pathology` | Included in `data/raw/labels/mmc2.xlsx` |

One row represents one patient's primary tumor. Diagnostic TITAN slide embeddings are averaged into a 768-dimensional vector; one RNA file is selected per patient by a fixed rule. RNA features are log2(TPM + 1) for 19,962 protein-coding genes. The complete cohort contains 800 patients: 464 clear cell, 255 papillary, and 81 chromophobe. The pipeline logs exclusions from 941 candidates.

For TITAN access:

1. Sign in to Hugging Face with an institutional email address and request access on the model page.
2. Accept the model terms and wait for approval.
3. Create a read token and run `hf auth login`.

The repository includes GDC manifests with selected file IDs and checksums, and the Ricketts label spreadsheet. RNA downloads and TITAN features/derived arrays are excluded. TITAN is licensed CC-BY-NC-ND 4.0 and may not be redistributed.

The economic branch additionally reads **`Original TCGA project`** from the same
Table S1 workbook. KIRC maps to clear cell, KIRP to papillary, and KICH to
chromophobe. This is an **initial-diagnosis proxy**, not an independently verified
original pathologist diagnosis. The reviewed training/reference labels remain
`PanKidney Pathology`. The branch checks that these reviewed labels agree with
the processed cohort and rejects missing, conflicting, or unsupported projects.

### Preprocessing and shared modeling

One row represents one patient's selected primary tumor. Patient IDs align the
modalities; they do not prove that the slide and RNA come from the same region.
Diagnostic slide vectors are averaged per patient. A fixed RNA-file selection
rule is applied before modeling. Protein-coding gene annotation filtering and
`log2(TPM + 1)` produce 19,962 RNA features. The final image vector has 768 values.
Only patients with a reviewed label and both modalities enter the 800-patient
cohort: 464 clear cell, 255 papillary, and 81 chromophobe. Inclusion/exclusion
records cover 941 candidates. Age, sex, project codes, diagnosis text, and
annotation-change indicators are not classifier features.

The image head uses `StandardScaler` and class-balanced logistic regression.
The RNA head adds PCA with 50 components. Five-fold out-of-fold training
probabilities from both heads train a class-balanced logistic fusion head.
Scaling, PCA, and fusion fitting use training patients only. The models are
fitted afresh for each experiment because the partitions differ:

| Experiment | Training | Threshold calibration | Evaluation | Main question |
| --- | ---: | ---: | ---: | --- |
| Assignment 10 | 640 | None | 160 | Does fusion improve subtype classification? |
| PAT branch | 480 | 160 | 160 | Does referral concentrate model prediction errors? |
| Economic branch | 471 | 157 | 172 | Does referral concentrate project/review discrepancies at useful labor expenditure? |

All partitions are patient-level, use seed 42, and are stratified by reviewed
subtype where splitting occurs. The economic branch first excludes all 15
project/review-discrepant patients from development, splits the remaining 785
patients 60/20/20, then adds those 15 to the 157 ordinary evaluation patients.
All 15 have original KIRC membership and reviewed chromophobe labels. Their
inclusion raises evaluation discrepancy prevalence to 15/172 = 8.72%; this is a
deliberately enriched challenge set, not a routine clinical sample.

### How the original pipeline and supporting branches connect

```mermaid
flowchart TD
    A[Manifests, TITAN embeddings, GDC RNA, and Table S1] --> B[Prepare aligned patient cohort and feature arrays]
    B --> C[Original experiment: 640 train and 160 test]
    B --> D[PAT experiment: 480 train, 160 calibration, 160 test]
    B --> E[Economic experiment: 471 train, 157 calibration, 172 evaluation]
    C --> F[Shared image, RNA, and out-of-fold fusion modeling]
    D --> F
    E --> F
    F --> G[Original classification metrics]
    F --> H[PAT disagreement and uncertainty gates]
    F --> I[Economic referral scores plus initial-project proxy]
    H --> J[PAT error capture and retained risk]
    I --> K[Calibration thresholds, discrepancy capture, and random expectations]
    K --> L[Cost assumptions and measured model execution time]
    L --> M[One economic results DataFrame]
    M --> N[eco_results.csv]
    M --> O[eco_results.png]
```

Each command chooses one experiment; the diagram does not imply pooling fitted
models or predictions across partitions. Original and PAT outputs are preserved
when the economic command runs.

| Existing file | Role in the extended architecture |
| --- | --- |
| `main.py` | Prepare/reuse processed inputs, then dispatch default PAT or `--branch economic` |
| `rcc/cli.py` | Package commands for downloads, cohort construction, original training, PAT, and economic analysis |
| `rcc/data/download.py` | Source access, checksums, fixed RNA selection, TITAN features, Table S1 parsing |
| `rcc/data/cohort.py` | Align patients and features; write cohort, arrays, availability, and provenance |
| `rcc/train.py` | Shared classifiers and out-of-fold fusion; original report generation |
| `rcc/PAT_review.py` | Preserved review scores, calibration thresholds, error evaluation, CSV, and risk–coverage graph |

### PAT branch behavior

PAT uses base-2 Jensen–Shannon divergence between image and RNA probabilities,
normalized fusion entropy, and their equal-weight mean. Calibration quantiles set
thresholds; evaluation scores strictly above a threshold are referred. Ties are
not referred. Reviewed evaluation labels only measure model errors. All three
curves use the same fusion predictions. PAT's two-score combination is distinct
from the economic three-score combination described below.

### Economic referral scores and evaluation

Let `d_i` be the initial-project subtype proxy, `y_i` the reviewed subtype, and
`p_i` the fusion probability vector. The economic branch evaluates four scores:

| Policy | Score used to prioritize referral |
| --- | --- |
| `diagnosis` | `1 - p_i(d_i)`: lack of model support for the initial proxy |
| `entropy` | Fusion entropy divided by `log2(3)` |
| `jsd` | Base-2 Jensen–Shannon divergence between image and RNA distributions |
| `combined` | Equal-weight mean of the preceding three scores |

A high `diagnosis` score can occur when the model confidently predicts a different
subtype or is uncertain. It does not require a different highest-probability label.
The model's support for the initial proxy generates this score; **the known
project-versus-reviewed discrepancy does not generate the referral score**.

Calibration quantiles define thresholds at targets 0, 0.05, ..., 1, plus any custom
highlighted target. Evaluation scores strictly above the threshold are referred;
ties are not. Boundary rules explicitly refer none or all. Thresholds never use
reviewed evaluation outcomes. Actual evaluation workload can differ from the
calibration target. Here calibration means selecting score thresholds; it does
not calibrate model probabilities to empirical correctness.

Only after referral decisions are made does evaluation use `D_i = 1[d_i != y_i]`
to count project/review discrepancies. Model error, `1[argmax(p_i) != y_i]`, is
measured separately. The random comparator refers the same number `k` of the
same `N` evaluation patients, capturing `k * D / N` discrepancies in expectation,
where `D` is the total discrepancy count. No synthetic patients or observed
random-review outcomes are created.

### Every new eco file and its execution order

| File | Purpose | Inputs | Outputs | Execution order |
| --- | --- | --- | --- | --- |
| `rcc/eco_referral.py` | Validate data, construct proxies, partition patients, run classifiers, apply referral rules, evaluate, and save the report pair | Processed cohort and arrays; Table S1; score/review controls; cost assumptions | In-memory probabilities and performance DataFrame; final `outputs/eco_results.csv` and `outputs/eco_results.png`; terminal summary | Orchestrates the entire branch after cohort preparation; calls cost expansion after referral evaluation and before saving |
| `rcc/eco_costs.py` | Parse/validate cost assumptions, calculate labor/system costs, and expand duration scenarios | Performance DataFrame; assumed durations and wage; optional cohort allocations; measured model seconds | One expanded economic DataFrame returned to the orchestrator; no separate report file | Parses assumptions before modeling; `apply_costs()` runs after referral evaluation |
| `tests/eco_test_referral.py` | Verify partition separation, historical-source selection, outcome-independent thresholds, economic arithmetic, undefined values, output pairing, and command compatibility | Controlled test fixtures and branch functions | Test results and temporary report files removed after checks | Only through the explicit verification command; not part of normal patient execution |

The concrete call order is:

1. `main.py` prepares/reuses the cohort; `run_from_args()` creates cost assumptions.
2. `eco_referral.load_inputs()` validates labels/features and reads historical project proxies.
3. `split_patients()` creates separate training, calibration, and evaluation groups.
4. `train.predict_probabilities()` fits on training patients and predicts calibration/evaluation probabilities; wall time is measured around this call.
5. `referral_scores()` computes scores; `evaluate_referrals()` applies calibration-selected thresholds and records observed counts plus matched random expectations.
6. `eco_costs.apply_costs()` expands the same performance table across duration/cost scenarios.
7. `eco_referral.save_report()` writes that DataFrame to CSV and plots its central-scenario rows in one execution.

### Economic calculations and cost boundaries

For `k` referrals, `m` discrepancies referred, review duration `t` minutes, wage
`w` dollars/hour, and `S` allocated system expense:

```text
review_hours = k * t / 60
review_labor_cost = review_hours * w
labor_cost_per_discrepancy = review_labor_cost / m
total_cost_per_discrepancy = (S + review_labor_cost) / m
```

Every referral incurs labor, including cases without an annotation difference.
Zero-denominator ratios are undefined and saved blank. Default durations of
10, 20, and 30 minutes are hypothetical; 20 minutes is the graph's central
scenario. The default $127.89/hour is the BLS May 2024 mean wage [12], not a fully
loaded rate. Development, integration, licensing, operating, and computing costs
are **unpriced by default**, not assumed zero. The table gives a known subtotal;
full assistant-cost metrics remain blank until all five categories are supplied.

The four fixed-cost flags accept USD **allocated to the evaluated cohort**, not
unallocated annual budgets. `--compute-hourly-rate` multiplies the measured
fit/OOF-stacking/prediction hours. This is retrospective modeling execution cost,
not deployment inference latency. Explicit zero allocations are permitted when
justified. Costs for acquiring slides/RNA or generating embeddings for a new
workflow must enter supplied allocations if required. The comparator assumes
common patient inputs already exist and incurs no incremental assistant costs.

A separate descriptive calculation estimates the labor budget available for
additional assistant costs at equal expected capture. For `q = m / D`:

```text
random_referrals_at_equal_expected_capture = N * q
labor_advantage = (N * q - k) * t / 60 * w
max_additional_system_cost_supported = max(0, labor_advantage)
```

This is a comparison with random expected capture, not the expected stopping time
to find an exact number of discrepancies, a threshold-selection rule, a market
price, or guaranteed cash savings. Known assistant expenses are also subtracted
in `net_known_cost_advantage_at_equal_expected_capture_usd`; unpriced expenses
remain excluded and identified.

## 3 Economic Graph and Results Table

### Graph title, axes, and findings

The saved graph is [outputs/eco_results.png](outputs/eco_results.png), titled
**RCC referral prioritization: enriched evaluation (n = 172)**.

- **Horizontal axis:** *Estimated specialist review-labor expenditure (USD)*.
- **Vertical axis:** *Project–reviewed discrepancies referred*, displayed as a
  percentage of the 15 known discrepancies, not classification accuracy.
- **Curves:** initial-proxy disagreement, fusion uncertainty, image–RNA disagreement,
  the combined referral score, and a dashed random-selection expectation.
- **Outlined circles:** default 20% calibration referral target; they do not mean
  exactly 20% of evaluation patients are referred.

![Economic referral-prioritization graph](outputs/eco_results.png)

At the highlighted central scenario of 20 assumed minutes/review and $127.89/hour:

| Observed policy | Referrals | Discrepancies referred | Capture | Estimated labor expense | Labor cost per discrepancy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial-proxy disagreement | 41 | 15 | 100% | $1,747.83 | $116.52 |
| Fusion uncertainty | 32 | 6 | 40.0% | $1,364.16 | $227.36 |
| Image–RNA disagreement | 33 | 7 | 46.7% | $1,406.79 | $200.97 |
| Combined | 42 | 15 | 100% | $1,790.46 | $119.36 |

For combined referral, 42/172 = **24.42%** of patients enter review. Of these,
15 have observed project/review differences and 27 do not, yielding 15/42 =
**35.71%**. No discrepancy remains outside this queue. The model still makes
10 classification errors across all 172 evaluation patients; all 10 are referred
by each policy at its highlighted rule. Initial-proxy discrepancy capture and
model-error capture therefore answer different questions.

Random selection of 42 patients would refer `42 * 15 / 172 = 3.6628` discrepancies
in expectation at the same $1,790.46 labor expense. Its labor cost divided by
expected discrepancies is **$488.82**. This is a ratio using expected counts, not
the mean of per-sample cost ratios. The observed combined result suggests better
allocation than random in this selected dataset; it does not prove clinical
benefit or superiority to actual pathologist referral selection.

### Results table columns and a worked economic calculation

[outputs/eco_results.csv](outputs/eco_results.csv) contains **504 rows and 59
columns** in the saved default run: four policies × 21 calibration targets × two
result kinds × three assumed review durations. Each random row matches an
observed rule's referral count. Rows describe policies/scenarios, not patients.
A custom highlighted target outside the grid adds rows. Flags selecting a single
policy or other duration scenarios change the table size.

| Column or column group | Interpretation |
| --- | --- |
| `policy`, `result_kind`, `matched_policy` | Policy; observed count versus random expectation; observed policy supplying the random row's workload |
| `target_review_fraction`, `selected_operating_point`, `threshold`, `calibration_review_fraction` | Calibration rule, plotted marker, cutoff, and achieved calibration workload; random rows retain the matched rule's metadata rather than using its cutoff |
| `n_test`, `n_train`, `n_calibration`, `seed` | Patient counts and reproducible partition seed |
| `n_discrepancies`, `evaluation_discrepancy_prevalence` | Evaluation proxy-discrepancy count and prevalence |
| `n_referred`, `referral_fraction` | Actual evaluation workload |
| `n_discrepancies_referred`, `n_discrepancies_missed`, `n_referred_without_discrepancy` | Discrepancies captured/missed and other referrals; random counts may be fractional |
| `discrepancy_capture`, `referral_yield` | Referred discrepancies / all discrepancies; referred discrepancies / referrals |
| `n_model_errors`, `n_model_errors_referred`, `n_model_errors_unreferred`, `fusion_macro_f1` | Fusion classification performance against reviewed labels, separate from proxy-discrepancy detection |
| `n_chromophobe_test`, `n_chromophobe_referred` | Subtype workload check; 28 evaluation patients are chromophobe |
| `review_minutes`, `central_cost_scenario`, `hourly_wage_usd`, `review_hours`, `review_labor_cost_usd` | Time/rate assumptions, graph scenario, and calculated labor |
| `model_execution_seconds`, `compute_hourly_rate_usd`, `compute_cost_usd` | Measured modeling runtime, optional tariff, and modeled compute charge |
| `allocated_development_cost_usd`, `allocated_integration_cost_usd`, `allocated_licensing_cost_usd`, `allocated_operating_cost_usd` | Explicit optional system-cost allocations to this cohort |
| `unpriced_system_costs`, `system_costs_complete`, `known_system_cost_usd`, `known_cost_subtotal_usd` | Missing categories, completeness flag, and known expense subtotal |
| `total_cost_usd`, `labor_cost_per_discrepancy_usd`, `total_cost_per_discrepancy_usd` | Labor-only and full cost measures; full assistant cost is blank when categories remain unpriced |
| `labor_advantage_at_equal_expected_capture_usd`, `max_additional_system_cost_supported_usd`, `net_known_cost_advantage_at_equal_expected_capture_usd` | Descriptive comparison with random expected capture and available budget before/after known assistant costs |
| `initial_label_source`, `annotation_sha256`, `cohort_sha256`, `n_historical_current_project_differences`, three `*_patients_sha256` columns | Proxy source, annotation/cohort identity, historical/current project audit, and partition identity |
| `evaluation_interpretation`, `wage_source`, `wage_basis`, `cost_interpretation` | Research interpretation and economic-assumption provenance |

The specific combined, central-scenario, selected row contains `n_referred = 42`,
`n_discrepancies_referred = 15`, `review_hours = 14`, and
`labor_cost_per_discrepancy_usd = 119.364`:

```text
42 referrals * 20 minutes / 60 = 14 hours
14 hours * $127.89/hour = $1,790.46
$1,790.46 / 15 discrepancies = $119.364 per discrepancy referred
```

At equal expected 100% capture, random selection refers all 172 patients and costs
$7,332.36. The descriptive difference is $7,332.36 - $1,790.46 = **$5,541.90**,
recorded as `max_additional_system_cost_supported_usd`. That amount is conditional
on this enriched evaluation and assumed time/rate; it is not an observed saving
or a supported product price. Default full assistant cost remains blank because
all five system-cost categories are unpriced.

Review-duration sensitivity changes combined labor expense to **$895.23 at 10
minutes**, **$1,790.46 at 20**, and **$2,685.69 at 30**; corresponding labor costs
per discrepancy are **$59.68**, **$119.36**, and **$179.05**. Referral counts do not
change when only cost inputs change.

### How one execution generates both outputs

`eco_referral.run()` obtains probabilities and generates observed/matched-random
performance rows. `eco_costs.apply_costs()` expands those rows across scenarios
and returns one DataFrame. `eco_referral.save_report()` writes it to
`eco_results.csv` and plots `central_cost_scenario` rows from that same object.
The graph is not calculated from a second training run or another patient sample.
Repeated execution replaces these two files only; intermediate feature arrays
and cohort/provenance files are reusable inputs, not extra branch reports.

### What the results justify

The results justify additional research into whether disagreement with an initial
diagnosis adds useful selection information beyond model uncertainty. The
combined score does not outperform initial-proxy disagreement at the highlighted
rules: it captures the same 15 cases with one more referral. The small, selected
sample and absence of an actual clinician-selection comparator do not justify a
clinical purchase, pricing claim, or scaling decision. Investment would require
independent validation, timed expert review, real cost accounting, and customer
confirmation of workflow fit and willingness to pay.

### Preserved original classifier results

The original report is preserved in `outputs/results.csv` and `outputs/results.png`. It uses **640 training patients and 160 test patients**, with subtype-stratified splitting and seed 42. The reference labels are Ricketts' reviewed histology, withheld from model inputs. Image-only, RNA-only, and fusion models are evaluated on the same test patients.

| Model | Macro-F1 | Clear cell F1 | Papillary F1 | Chromophobe F1 |
| --- | --- | --- | --- | --- |
| Image | 0.944 | 0.962 | 0.961 | 0.909 |
| RNA | 0.919 | 0.931 | 0.891 | 0.933 |
| Fusion | 0.945 | 0.957 | 0.941 | 0.938 |

Macro-F1 weights the three subtype-specific F1 scores equally, so the smaller chromophobe class is not hidden by clear cell prevalence. Fusion's macro-F1 exceeds image-only by just **0.001**. These results do **not** establish that fusion improves classification: they come from one split, with 16 chromophobe test patients and no confidence intervals. Fusion's chromophobe F1 is higher in this run, while its clear cell and papillary F1 scores are lower than the image model's.

Repeat runs on the original macOS arm64/Python 3.14 environment produced identical files. A previously reported Linux reproduction using Python 3.13 and scikit-learn 1.9.1 gave image macro-F1 0.934 rather than 0.944. Numerical differences can change a small number of borderline predictions; the approximately 0.01 observed difference is a reproducibility observation, not a confidence interval.

The review branch retains the original test partition but reserves 160 development patients for threshold calibration, leaving 480 for fitting. Consequently, the saved review curves measure referral performance for a separately fitted fusion model. They should not be interpreted as a direct improvement over the original 640-training-patient model's F1 scores. The cohort is retrospective and complete-case; missing modalities, collection-site variation, specimen correspondence, and the pathology-derived reference labels limit both analyses.

### Preserved PAT graph and table

The branch reserves **480 patients for training, 160 for threshold calibration, and 160 for testing**. The seed-42 test partition matches the original Assignment 10 test partition; reserving calibration patients reduces model training from 640 to 480. Thresholds depend only on calibration scores, not calibration or test error labels. All plotted gates use the same fusion test predictions.

- **`jsd`:** base-2 Jensen-Shannon divergence between image and RNA probability distributions, from 0 to 1.
- **`entropy`:** fusion probability entropy divided by log2(3), from 0 to 1.
- **`combined`:** the equal-weight mean of divergence and normalized entropy.

Larger scores favor referral. For a range of target review fractions, calibration quantiles set thresholds; test cases are referred when their score is strictly above the threshold. Ties are accepted. Actual test workload can differ from its calibration target. Circles mark the operating point targeting 20% calibration referral by default.

Here calibration means selecting referral thresholds from the score distribution. It does not calibrate predicted probabilities to empirical correctness or train a diagnostic error predictor.

The graph plots **coverage** (accepted patients / all test patients) against **retained error rate** (errors among accepted patients / accepted patients). The dashed line shows error rate with no referral. Lower retained risk at comparable coverage is better review prioritization. The table supplies all counts plus **error capture** (referred errors / all test errors) and **review yield** (referred errors / referred patients). Blank metrics have zero denominators; when every patient is referred, retained risk is undefined and is omitted from the curve rather than shown as zero. The boundary thresholds `inf` and `-inf` mean accept all and refer all, respectively.

#### PAT graph and numerical table

##### PAT graph explanation

The new graph is `outputs/PAT_results.png`, titled **RCC review gate: held-out fusion predictions (n = 160)** in the saved run.

- **Horizontal axis:** *Accepted test patients (coverage)*, displayed as a percentage. Coverage is the number accepted divided by all 160 test patients.
- **Vertical axis:** *Error rate among accepted patients*, displayed as a percentage. This is retained risk, with accepted errors divided by accepted patients.
- **Curves:** *Image-RNA disagreement*, *Fusion uncertainty*, and *Combined*, corresponding to `jsd`, `entropy`, and `combined` in the CSV. All use the same fusion predictions and reference labels.
- **Dashed line:** the full test cohort's no-review error rate, 6/160 = 3.75%.
- **Black-edged circles:** the threshold selected for the default 20% calibration referral target. These are not necessarily 80% test coverage because the test score distribution differs.

For the combined gate, the marked point is **75.625% coverage and 0.8264% retained error**: 121 patients are accepted with one error, and 39 are referred, capturing five of six errors. This demonstrates error concentration into a review queue in the evaluated cohort. It does not establish corrected diagnoses, subtype reclassification, or improved outcomes for patients.

![Patent-informed RCC review performance](outputs/PAT_results.png)

##### PAT table explanation

`outputs/PAT_results.csv` contains **63 rows and 17 columns** in the default run: three scores, each evaluated at 21 calibration review targets from 0 to 1 in increments of 0.05. A custom target outside this grid adds one row per selected score. Each row represents one score/threshold decision rule, not one patient. Fractions are stored from 0 to 1; graph percentages multiply them by 100.

| CSV column or columns | Numerical meaning |
| --- | --- |
| `score` | `jsd`, `entropy`, or `combined`; identifies the reliability proxy |
| `target_review_fraction` | Desired referral fraction in the calibration partition; 0.20 is the default highlighted target |
| `selected_operating_point` | Boolean identifying the row highlighted on each curve |
| `threshold` | Calibration quantile cutoff for that score; test scores strictly above it are referred. `inf` accepts all; `-inf` refers all. |
| `calibration_review_fraction` | Actual calibration fraction above the cutoff; ties and finite sample size can make it differ from the target |
| `n_test` | Number of evaluated test patients, 160 in the saved run |
| `n_accepted`, `n_referred` | Test-patient counts for the two decisions; their sum equals `n_test` |
| `n_accepted_errors`, `n_referred_errors` | Errors against Ricketts labels in the accepted and referred groups; their sum equals six in this run |
| `coverage` | `n_accepted / n_test` |
| `retained_error_rate` | `n_accepted_errors / n_accepted` |
| `error_capture` | `n_referred_errors / (n_accepted_errors + n_referred_errors)` |
| `review_yield` | `n_referred_errors / n_referred` |
| `n_train`, `n_calibration`, `seed` | Reproduction metadata: 480 training patients, 160 calibration patients, and seed 42 |

A specific finding is the selected combined row: `threshold = 0.0627284059717`, `calibration_review_fraction = 0.19375`, `n_referred = 39`, `coverage = 0.75625`, and `error_capture = 0.833333333333`. Thus the target was 20%, actual calibration referral was 19.375% (31/160), actual test referral was 24.375% (39/160), and 83.33% of the test errors were sent for review. Its review yield is 5/39 = 12.82%; the other referred patients were correctly classified against the reference label. Blank values indicate undefined ratios, not zero performance.

##### PAT output connection

The same aligned patient features produce calibration and test probability vectors in one call to `train.predict_probabilities()`. `review_scores()` computes each score on those vectors. `evaluate_review()` chooses thresholds from the calibration portion and counts the consequences on the test portion using the withheld Ricketts labels. `save_report()` writes that results DataFrame to the CSV and draws the graph from its `coverage`, `retained_error_rate`, `score`, and `selected_operating_point` fields. The dashed baseline also comes from the table's accept-all counts. No separate model run or patient cohort supplies the figure. Undefined retained-risk rows at zero coverage are omitted from the graph rather than plotted as zero error.

##### Saved PAT operating points

The saved `outputs/PAT_results.csv` and `outputs/PAT_results.png` come from the same seed-42 execution on the real cohort. At the operating point targeting 20% calibration referral:

| Review score | Referred test patients | Accepted test patients | Errors among accepted | Retained error rate | Errors captured for review |
| --- | --- | --- | --- | --- | --- |
| Image-RNA disagreement | 40 / 160 | 120 / 160 | 1 | 0.83% | 5 / 6 |
| Fusion uncertainty | 43 / 160 | 117 / 160 | 1 | 0.85% | 5 / 6 |
| Combined | 39 / 160 | 121 / 160 | 1 | 0.83% | 5 / 6 |

Without referral, this fusion model made 6 errors among 160 test patients (3.75%). The combined gate referred 39 patients (24.38%) and left 1 error among the 121 accepted patients (0.83%). The actual referral fraction differs from the 20% calibration target because score distributions differ between calibration and test patients.

All three scores captured five of the six errors at their marked operating points. The combined score referred the fewest patients of these three points, but this single split and six errors do not establish its superiority. The underlying classifier still made six errors; referral identifies cases for additional review rather than correcting their predictions. The baseline for this comparison is the same 480-training-patient fusion model with no referral.

## 4 Limitations and Reproducibility

### Demonstrated capability and remaining hypotheses

The prototype reproducibly trains patient-level multimodal classifiers, derives
referral scores without reviewed evaluation outcomes, captures discrepancies in
an enriched retrospective proxy cohort, and calculates explicit workload/cost
scenarios. All submitted patient results use real TCGA data. Controlled fixtures
are used only in tests; random rows are analytical expectations.

It does not establish clinical diagnosis, a need for rereview in every flagged
case, corrected diagnoses, patient benefit, real labor savings, or customer demand.
The reviewed Ricketts labels are a research reference, not infallible truth.
Project origin is a proxy for an initial diagnosis. All 15 proxy discrepancies
represent one revision direction; prevalence-dependent yield and cost estimates
cannot be transferred directly to routine populations. The test patients have
been inspected across this project, so this remains exploratory. The 157
calibration patients are all proxy/review concordant, and the enriched evaluation
has a different score distribution and discrepancy prevalence.

Other limits include complete-case selection, only three output classes, small
chromophobe groups, site/batch confounding, uncertain specimen-region matching,
and possible confident shared model errors. Frozen foundation-model embeddings
also require attention to pretraining-data overlap when designing independent
validation. No single split establishes a generalizable fusion benefit or a
reliable referral advantage.

### Assumptions that most affect the economic estimates

1. **Review duration and complexity:** 10/20/30 minutes are assumed, not timed;
   flagged cases may require more work than randomly selected cases.
2. **Labor rate:** the BLS wage excludes benefits/overhead and may differ from
   local specialist rates. Override it with an appropriate documented rate.
3. **Discrepancy prevalence and selection performance:** an enriched one-direction
   challenge can produce higher yield than the intended deployment population.
4. **Available inputs:** digitized slides and RNA are assumed to exist; generating
   them solely for prioritization could erase the benefit.
5. **System costs and usable capacity:** unpriced integration, licensing, support,
   and clinical authorization expenses could exceed the labor advantage. Released
   staff time becomes cash savings only if actual paid expenses decrease.

Real operational value would require independently documented initial diagnoses,
subsequent expert adjudication, representative external sites/patients, subgroup
checks, prospective or appropriately controlled comparison with existing referral
selection, and measurement of preparation, referral-decision, review, and resolution
time. Both flagged and sampled unflagged cases should be assessed to quantify
missed discrepancies. A diagnosis remaining unchanged does not prove its review
was unnecessary. Customer validation must confirm users/buyers/budget ownership,
workflow integration, acceptance of the referral burden, procurement requirements,
actual costs, and willingness to pay through interviews and a costed pilot.

### Dependencies and required paths

Use **Python 3.14** and the pinned direct dependencies in `requirements.txt`:

| Dependency | Version | Role |
| --- | --- | --- |
| NumPy | 2.5.2 | Feature arrays and referral scores |
| pandas | 3.0.5 | Cohort and numerical results tables |
| scikit-learn | 1.9.0 | Preprocessing, PCA, logistic models, and patient splits |
| Matplotlib | 3.11.1 | Original, PAT, and economic graphs |
| seaborn | 0.13.2 | Original classifier visualization |
| pyarrow | 26.0.1 | Processed Parquet cohort |
| openpyxl | 3.1.5 | Ricketts Table S1 workbook |
| requests | 2.34.2 | GDC input downloads |
| huggingface_hub | 2.4.0 | Gated TITAN download and authentication |
| tqdm | 4.70.1 | Download progress |

Start in the parent directory containing the extracted `cancer-detection` folder;
if already in the project root, omit `cd` / `Set-Location`. The commands below
call the virtual environment directly and do not require activation. Keep these
paths together:

```text
cancer-detection/
  main.py
  requirements.txt
  rcc/                         original modules, PAT_review.py, eco_referral.py, eco_costs.py
  tests/                       PAT_test_review.py, eco_test_referral.py
  data/manifests/              cases.csv, rna_selected.csv, slide_files.csv,
                               rna_gdc_manifest.txt, gdc_release.json
  data/raw/labels/mmc2.xlsx     included reviewed labels and historical projects
  data/raw/titan/               downloaded TCGA_TITAN_features.pkl
  data/raw/rna/                 manifest-selected downloads
  data/processed/              cohort.parquet, X_img.npy, X_rna.npy,
                               genes.csv, availability.csv, exclusions.csv, provenance.json
  outputs/                     original, PAT, and economic report pairs
```

`main.py` reuses the processed cohort and arrays when all three exist; otherwise
it downloads selected inputs and builds the reviewed-label cohort. The economic
branch still needs `mmc2.xlsx` even when processed arrays exist. Direct
`python -m rcc economic`, `review`, and `run` commands require a prepared cohort.
Do not build the reporting cohort with `--labels project`; that provisional mode
is not the economic initial-proxy construction and is rejected by both review
branches. `RCC_ROOT` can override the repository data/output root when required;
all referenced input files must then exist under that root.

### macOS setup and execution

Obtain TITAN access before the first download (see Section 2). Install Python
3.14, then run:

```bash
cd cancer-detection
python3.14 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m pip check
./.venv/bin/hf auth login
./.venv/bin/python main.py --branch economic
```

After setup, these commands select each preserved experiment:

```bash
./.venv/bin/python main.py --branch economic
./.venv/bin/python -m rcc economic
./.venv/bin/python main.py
./.venv/bin/python -m rcc review
./.venv/bin/python -m rcc run
```

The first economic command prepares missing inputs. The package economic command
is equivalent once inputs are prepared. `main.py` without arguments and `rcc
review` produce the PAT pair; `rcc run` produces the original pair.

### Windows setup and execution in PowerShell

Install Python 3.14 and request TITAN access first. From the parent folder:

```powershell
Set-Location .\cancer-detection
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\hf.exe auth login
.\.venv\Scripts\python.exe main.py --branch economic
```

After setup:

```powershell
.\.venv\Scripts\python.exe main.py --branch economic
.\.venv\Scripts\python.exe -m rcc economic
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe -m rcc review
.\.venv\Scripts\python.exe -m rcc run
```

### Optional controls and cost inputs

For macOS (replace the Python path with the Windows path above in PowerShell):

```bash
./.venv/bin/python main.py --branch economic --score combined --review-fraction 0.10
./.venv/bin/python -m rcc economic --review-minutes 30 --sensitivity-minutes 15 45
./.venv/bin/python -m rcc economic --help
./.venv/bin/python main.py --help
./.venv/bin/python main.py --score jsd --review-fraction 0.10
```

Economic `--score` accepts `all`, `diagnosis`, `entropy`, `jsd`, or `combined`;
PAT accepts `all`, `jsd`, `entropy`, or `combined`. `--review-fraction` must be
strictly between 0 and 1 and defaults to 0.20. Economic `--review-minutes` sets the
graph's central scenario; `--sensitivity-minutes` supplies additional scenarios
for the same CSV. `--hourly-wage` overrides the rate. All rates/times must be
finite and positive; allocated costs and the compute tariff may be zero.

Optional `--development-cost`, `--integration-cost`, `--licensing-cost`,
`--operating-cost`, and `--compute-hourly-rate` are omitted by default. Supply all
five to obtain complete assistant-cost estimates; otherwise omitted categories
remain identified and full-cost metrics remain blank. Allocations should account
for relevant expenses without double-counting the timed compute charge. Cost
inputs affect economic calculations only, not referral scores or patient selection.

### Verification and reproducibility limits

Run the complete original/PAT/economic verification set:

```bash
./.venv/bin/python -m unittest discover -s tests -p '*test_*.py' -v
```

Windows equivalent:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p '*test_*.py' -v
```

All **22 tests** passed on macOS arm64/Python 3.14 with the pinned direct
requirements. They check historical proxy provenance, patient exclusion and
partition separation, threshold independence from evaluation outcomes, score
bounds, cost arithmetic and sensitivity, undefined ratios, paired output files,
and preservation of default PAT dispatch. Fixtures never enter patient results.
Windows instructions are provided but **have not been executed on Windows**.

The economic implementation was run end-to-end on real inputs. SHA-256 checks
confirmed that all four pre-existing original/PAT report files and all seven
processed input files remained unchanged. The economic CSV records annotation
and cohort SHA-256 values, three patient-partition hashes, counts, seed, source
labels, wage provenance, and scenario assumptions. `data/processed/provenance.json`
records GDC release, TITAN feature-file hash, cohort identity, and preprocessing;
RNA manifests retain selected file IDs/checksums.

Seeds and pins improve reproducibility but do not guarantee identical results
across platforms/BLAS implementations or unpinned transitive dependencies.
Measured modeling time is hardware/load dependent and will vary between runs,
as will a compute charge calculated from that time. The earlier Linux/macOS
comparison in Section 3 is a numerical reproducibility observation, not a
performance confidence interval. No external validation, formal cost quotations,
prospective time study, or commercial customer validation is included.

## References

1. Ricketts CJ, De Cubas AA, Fan H, et al. The Cancer Genome Atlas comprehensive molecular characterization of renal cell carcinoma. *Cell Rep*. 2018;23(1):313-326.e5. [Article](https://doi.org/10.1016/j.celrep.2018.03.075).
2. Godrich R, Kanan C, Liu S, inventors; Paige AI Inc, assignee. Systems and methods for processing electronic images using uncertainty estimation. US patent 12,573,033 B2. Granted March 10, 2026. [Granted patent and claims](https://patents.google.com/patent/US12573033B2/en).
3. Ding T, Wagner SJ, Song AH, et al. A multimodal whole-slide foundation model for pathology. *Nat Med*. 2025. [Article](https://doi.org/10.1038/s41591-025-03982-3).
4. National Cancer Institute. Genomic Data Commons Data Portal. Data Release 46.0. Accessed November 12, 2026. [Portal](https://portal.gdc.cancer.gov/).
5. Lipkova J, Chen RJ, Chen B, et al. Artificial intelligence for multimodal data integration in oncology. *Cancer Cell*. 2022;40(10):1095-1110. [Article](https://doi.org/10.1016/j.ccell.2022.09.012).
6. Ding S, Li J, Wang J, Ying S, Shi J. Multimodal co-attention fusion network with online data augmentation for cancer subtype classification. *IEEE Trans Med Imaging*. 2024;43(11):3977-3989. [Article](https://doi.org/10.1109/TMI.2024.3405535).
7. Madrigal A, Kim M, Mehrjoo Z, et al. Single-cell gene programs define subtype identity and metastatic trajectories in renal cell carcinoma. *medRxiv*. Preprint posted July 16, 2026. [Preprint](https://doi.org/10.64898/2026.07.14.26357682). Context for deferred work; not an implemented annotation source.
8. International Collaboration on Cancer Reporting. *Renal Biopsy for Tumour Histopathology Reporting Guide*. Version 2.0. May 2025. [Guide](https://www.iccr-cancer.org/wp-content/uploads/2025/05/ICCR-Renal-Biopsy-2nd-ed-v2.0-Bookmark.pdf).
9. College of American Pathologists; Association of Directors of Anatomic and Surgical Pathology. Interpretive diagnostic error reduction FAQs. Undated. Accessed November 26, 2026. [FAQs](https://documents.cap.org/documents/ider-faqs.pdf).
10. College of American Pathologists. Guideline updates target diagnostic errors with structured review. May 27, 2026. [Announcement](https://www.cap.org/news/guideline-updates-target-diagnostic-errors-with-structured-review/).
11. The University of Texas MD Anderson Cancer Center. Second opinion pathology. Undated. Accessed November 26, 2026. [Consultation service](https://www.mdanderson.org/for-physicians/refer-a-patient/second-opinion-pathology.html).
12. US Bureau of Labor Statistics. Occupational employment and wages May 2024. Published April 2, 2025. [Wage release](https://www.bls.gov/news.release/archives/ocwage_04022025.htm).
13. US Food and Drug Administration. Paige Prostate classification order DEN200080. September 21, 2021. [Classification order](https://www.accessdata.fda.gov/cdrh_docs/pdf20/DEN200080.pdf).
14. MahmoodLab. TITAN model card and terms of use. Undated. Accessed November 26, 2026. [Model card and commercial-use terms](https://huggingface.co/MahmoodLab/TITAN).
