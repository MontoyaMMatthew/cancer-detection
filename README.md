# RCC Subtype Classifier and Patent Informed Review

**Name / JHU ID:** Matthew M. Montoya / mmonto16  
**Project:** Multimodal H&E + RNA classification of renal cell carcinoma subtypes / Cancer Detection

## Purpose

The classifier predicts clear cell, papillary, or chromophobe RCC from diagnostic H&E slide embeddings and tumor RNA expression. Reviewed subtype labels come from Ricketts et al.[1] This is retrospective classification of established tumors, not cancer screening.

The patent-informed branch tests whether image-RNA disagreement or fusion uncertainty can identify predictions to refer for review. It applies score thresholds and measures error rate among accepted patients. It adapts the review decision in granted patent US12573033B2, claim 1;[2] it does not reproduce the patent's learned certainty estimator. Referred cases remain unresolved, not automatically corrected.

All submitted results use real TCGA data. No synthetic or demo data enters the pipeline.

## Data and access

| Input | Source | Access |
| --- | --- | --- |
| Slide embeddings | [MahmoodLab/TITAN](https://huggingface.co/MahmoodLab/TITAN), `TCGA_TITAN_features.pkl`<sup>3</sup> | Gated; approval required |
| RNA expression | [GDC](https://portal.gdc.cancer.gov/), TCGA-KIRC/KIRP/KICH, STAR-Counts, release 46.0<sup>4</sup> | Open access |
| Reviewed labels | Ricketts et al., Table S1, `PanKidney Pathology` | Included in `data/raw/labels/mmc2.xlsx` |

One row represents one patient's primary tumor. Diagnostic TITAN slide embeddings are averaged into a 768-dimensional vector; one RNA file is selected per patient by a fixed rule. RNA features are log2(TPM + 1) for 19,962 protein-coding genes. The complete cohort contains 800 patients: 464 clear cell, 255 papillary, and 81 chromophobe. The pipeline logs exclusions from 941 candidates.

For TITAN access:

1. Sign in to Hugging Face with an institutional email address and request access on the model page.
2. Accept the model terms and wait for approval.
3. Create a read token and run `hf auth login`.

The repository includes GDC manifests with selected file IDs and checksums, and the Ricketts label spreadsheet. RNA downloads and TITAN features/derived arrays are excluded. TITAN is licensed CC-BY-NC-ND 4.0 and may not be redistributed.

#### macOS setup and execution

```bash
cd cancer-detection
python3.14 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m pip check
./.venv/bin/hf auth login
./.venv/bin/python main.py
```

After setup, run the following from the project root:

```bash
./.venv/bin/python main.py
```

#### Windows setup and execution in PowerShell

```powershell
Set-Location .\cancer-detection
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\hf.exe auth login
.\.venv\Scripts\python.exe main.py
```

After setup:

```powershell
.\.venv\Scripts\python.exe main.py
```

If an appropriate environment is already active, `python main.py` is equivalent; on macOS, the original `python3 main.py` entry point also works. No report-selection arguments are required.


## First Capstone Milestone — Patent-Informed Pipeline Extension

### 1. Research and Patent Rationale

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

### 2. Updated Architecture and Implementation

The complete execution starts with the input sources in **Data and access** above: published TITAN TCGA slide embeddings, GDC STAR-Counts RNA files selected by the included manifests, and Ricketts Table S1. No new dataset is required for the review branch.

1. **Download or reuse inputs.** `main.py` checks for `data/processed/cohort.parquet`, `X_img.npy`, and `X_rna.npy`. If all three exist, it reuses them. Otherwise it downloads the manifest-selected RNA files and TITAN features and builds the cohort. GDC downloads use recorded checksums and are resumable; TITAN requires approved Hugging Face access.
2. **Preprocess and align patients.** Keep diagnostic slides, average their vectors per patient, select one primary-tumor RNA sample by a fixed sorted rule, restrict genes to protein-coding annotations, and compute log2(TPM + 1). Join to reviewed labels and sort by patient ID so feature arrays and the cohort table align. Log exclusions and provenance under `data/processed/`.
3. **Partition patients.** Use seed 42 and subtype-stratified splitting: 480 train, 160 threshold-calibration, and 160 test patients. All records from a patient stay together. The test partition matches the original Assignment 10 test partition.
4. **Fit the original modeling components.** The image head is `StandardScaler` followed by class-balanced logistic regression. The RNA head adds PCA with 50 components between scaling and class-balanced logistic regression. Five-fold out-of-fold training probabilities feed a class-balanced logistic fusion head. Scaling, PCA, and stacking use only training patients; the fitted heads return class probabilities for calibration and test inputs.
5. **Execute the new branch.** `PAT_review.py` turns those probabilities into review scores, sets quantile thresholds from calibration scores, and applies the thresholds to test scores. Calibration and test error labels do not determine thresholds.
6. **Evaluate and generate outputs.** Compare the same fusion predictions with Ricketts test labels to count accepted/referred errors. One results DataFrame supplies the CSV and graph during the same execution. Original Assignment 10 output generation remains available through its separate command.

```mermaid
flowchart TD
    A[main.py prepares or reuses the cohort] --> B[PAT_review.py splits patients 60 / 20 / 20]
    B --> C[train.py fits image and RNA heads and OOF fusion on training patients]
    C --> D[PAT_review.py computes calibration and test review scores]
    D --> E[PAT_review.py sets thresholds from calibration scores]
    E --> F[PAT_review.py applies thresholds to test scores]
    F --> G[PAT_review.py evaluates against Ricketts test labels]
    G --> H[One CSV and one risk coverage graph]
```

| File and function | Purpose, inputs, and outputs |
| --- | --- |
| `main.py` | Prepares the three processed input files, reads optional arguments, then calls the review branch |
| `rcc/data/download.py`, `rcc/data/cohort.py` | Download/check inputs and construct aligned patient-level features and reviewed labels |
| `rcc/train.py` · `predict_probabilities()` | Fit scaling, RNA PCA(50), logistic-regression heads, and five-fold out-of-fold logistic fusion using training patients; return probabilities for calibration/test inputs |
| **`rcc/PAT_review.py`** · `split_patients()` | Make disjoint, subtype-stratified training/calibration/test partitions with seed 42 |
| **`rcc/PAT_review.py`** · `review_scores()` | Convert image/RNA/fusion probabilities into disagreement, uncertainty, and combined scores |
| **`rcc/PAT_review.py`** · `evaluate_review()` | Set thresholds from calibration scores, apply accept/refer decisions, and return their numerical test results |
| **`rcc/PAT_review.py`** · `save_report()` | Write the results CSV and the corresponding graph |
| **`rcc/PAT_review.py`** · `run()` | Execute the new branch in the order above; called by `main.py` and the `review` CLI command |

`PAT_` identifies the patent-informed implementation. Original Assignment 10 filenames remain intact. The test file `tests/PAT_test_review.py` checks the branch's score bounds, partition separation, threshold independence from test outcomes, undefined metrics, and paired outputs.

#### New PAT files and execution order

Only one new production Python file implements the branch; the second PAT file contains its verification tests.

| New file | Purpose | Inputs | Outputs | Execution order |
| --- | --- | --- | --- | --- |
| `rcc/PAT_review.py` | Orchestrate the review analysis and export its paired report | Aligned cohort/features from `data/processed/`; original model functions; `--score` and `--review-fraction` | `outputs/PAT_results.csv` and `outputs/PAT_results.png`; terminal operating-point summary | Called by `main.py` after cohort preparation, or by `python -m rcc review` on an already prepared cohort |
| `tests/PAT_test_review.py` | Check score extremes, invalid probabilities, threshold independence from test outcomes, ties/undefined metrics, workload-grid uniqueness, disjoint reproducible splits, paired outputs, and CLI validation | Small controlled fixtures and branch functions; no additional patient dataset | Eight test outcomes; temporary report files removed after the test | Runs only through the explicit test command, independently of `main.py` |

Inside `PAT_review.run()`, the order is **load and validate inputs → `split_patients()` → `train.predict_probabilities()` → `review_scores()` → `evaluate_review()` → `save_report()`**. The branch rejects duplicated patient IDs, inconsistent row counts, missing RCC classes, and non-Ricketts label provenance. The original Python filenames are retained.

#### Review scores and threshold evaluation

The branch reserves **480 patients for training, 160 for threshold calibration, and 160 for testing**. The seed-42 test partition matches the original Assignment 10 test partition; reserving calibration patients reduces model training from 640 to 480. Thresholds depend only on calibration scores, not calibration or test error labels. All plotted gates use the same fusion test predictions.

- **`jsd`:** base-2 Jensen-Shannon divergence between image and RNA probability distributions, from 0 to 1.
- **`entropy`:** fusion probability entropy divided by log2(3), from 0 to 1.
- **`combined`:** the equal-weight mean of divergence and normalized entropy.

Larger scores favor referral. For a range of target review fractions, calibration quantiles set thresholds; test cases are referred when their score is strictly above the threshold. Ties are accepted. Actual test workload can differ from its calibration target. Circles mark the operating point targeting 20% calibration referral by default.

Here calibration means selecting referral thresholds from the score distribution. It does not calibrate predicted probabilities to empirical correctness or train a diagnostic error predictor.

The graph plots **coverage** (accepted patients / all test patients) against **retained error rate** (errors among accepted patients / accepted patients). The dashed line shows error rate with no referral. Lower retained risk at comparable coverage is better review prioritization. The table supplies all counts plus **error capture** (referred errors / all test errors) and **review yield** (referred errors / referred patients). Blank metrics have zero denominators; when every patient is referred, retained risk is undefined and is omitted from the curve rather than shown as zero. Threshold endpoints `inf` and `-inf` mean accept all and refer all, respectively.

### 3. Explicit Explanation of the New Graph and Table

#### Graph explanation

The new graph is `outputs/PAT_results.png`, titled **RCC review gate: held-out fusion predictions (n = 160)** in the saved run.

- **Horizontal axis:** *Accepted test patients (coverage)*, displayed as a percentage. Coverage is the number accepted divided by all 160 test patients.
- **Vertical axis:** *Error rate among accepted patients*, displayed as a percentage. This is retained risk, with accepted errors divided by accepted patients.
- **Curves:** *Image-RNA disagreement*, *Fusion uncertainty*, and *Combined*, corresponding to `jsd`, `entropy`, and `combined` in the CSV. All use the same fusion predictions and reference labels.
- **Dashed line:** the full test cohort's no-review error rate, 6/160 = 3.75%.
- **Black-edged circles:** the threshold selected for the default 20% calibration referral target. These are not necessarily 80% test coverage because the test score distribution differs.

For the combined gate, the marked point is **75.625% coverage and 0.8264% retained error**: 121 patients are accepted with one error, and 39 are referred, capturing five of six errors. This demonstrates error concentration into a review queue in the evaluated cohort. It does not establish corrected diagnoses, subtype reclassification, or improved outcomes for patients.

![Patent-informed RCC review performance](outputs/PAT_results.png)

#### Results table explanation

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

#### Connection between inputs and both outputs

The same aligned patient features produce calibration and test probability vectors in one call to `train.predict_probabilities()`. `review_scores()` computes each score on those vectors. `evaluate_review()` chooses thresholds from the calibration portion and counts the consequences on the test portion using the withheld Ricketts labels. `save_report()` writes that results DataFrame to the CSV and draws the graph from its `coverage`, `retained_error_rate`, `score`, and `selected_operating_point` fields. The dashed baseline also comes from the table's accept-all counts. No separate model run or patient cohort supplies the figure. Undefined retained-risk rows at zero coverage are omitted from the graph rather than plotted as zero error.

#### Saved operating-point results and interpretation

The saved `outputs/PAT_results.csv` and `outputs/PAT_results.png` come from the same seed-42 execution on the real cohort. At the operating point targeting 20% calibration referral:

| Review score | Referred test patients | Accepted test patients | Errors among accepted | Retained error rate | Errors captured for review |
| --- | --- | --- | --- | --- | --- |
| Image-RNA disagreement | 40 / 160 | 120 / 160 | 1 | 0.83% | 5 / 6 |
| Fusion uncertainty | 43 / 160 | 117 / 160 | 1 | 0.85% | 5 / 6 |
| Combined | 39 / 160 | 121 / 160 | 1 | 0.83% | 5 / 6 |

Without referral, this fusion model made 6 errors among 160 test patients (3.75%). The combined gate referred 39 patients (24.38%) and left 1 error among the 121 accepted patients (0.83%). The actual referral fraction differs from the 20% calibration target because score distributions differ between calibration and test patients.

All three scores captured five of the six errors at their marked operating points. The combined score referred the fewest patients of these three points, but this single split and six errors do not establish its superiority. The underlying classifier still made six errors; referral identifies cases for additional review rather than correcting their predictions. The baseline for this comparison is the same 480-training-patient fusion model with no referral.

### 4. Scientific Limitations and Reproducibility

**What the extension demonstrates.** The implemented branch makes reproducible threshold-based accept/refer decisions and quantifies their workload/error tradeoff on real RCC patients. The saved combined operating point captures 5/6 errors while accepting 121/160 patients, supporting the feasibility of review prioritization on this split. All three scores capture the same five errors at their highlighted points, so the evidence does not establish that the combined score is superior.

**What it cannot establish.** This is a single exploratory split with only six errors and no confidence intervals. Its test partition was already inspected in the original capstone. It does not establish external generalization, clinical safety, improved patient outcomes, correction of referred predictions, or that a disputed label is wrong. The classifier still makes six errors. This analysis estimates referral performance conditional on Ricketts labels; it does not independently adjudicate them.

The complete-case TCGA cohort excludes patients missing required inputs. Chromophobe is the smallest class, and aggregate coverage can conceal disproportionate referral of one subtype. Tissue source site is not a complete measure of scanner/RNA batch, and matching by patient does not ensure the slide and RNA represent the same tissue region. Both modalities can agree confidently on an incorrect prediction. The 480-patient training set in the review branch differs from the original 640-patient model, so retained error rates cannot be treated as direct improvements in the original F1 scores.

**Validation needed to establish improvement.** Evidence beyond this descriptive result would require patient-level resampling with uncertainty intervals, repeated or nested evaluation, site/subtype checks, and an independent external cohort with a decision rule fixed before testing. Expert adjudication and a prospective assessment of review workload and clinical consequences would be needed to support clinical use. These validation results are not part of the current implementation; the present conclusion is limited to exploratory review prioritization.

#### Dependencies and input prerequisites

Use **Python 3.14** and the exact direct dependencies in [requirements.txt](requirements.txt). The runtime uses CPU-based classifiers and published frozen embeddings; local foundation-model inference and a GPU are not required.

| Dependency | Pinned version | Role |
| --- | --- | --- |
| NumPy | 2.5.2 | Feature arrays, entropy, quantiles, and review scores |
| pandas | 3.0.5 | Cohort and results tables |
| scikit-learn | 1.9.0 | Stratified splits, preprocessing, PCA, and classifiers |
| Matplotlib | 3.11.1 | Review-performance graph |
| seaborn | 0.13.2 | Original classifier graph |
| pyarrow | 26.0.1 | Reading/writing the Parquet cohort |
| openpyxl | 3.1.5 | Reading Ricketts Table S1 |
| requests | 2.34.2 | GDC downloads |
| huggingface_hub | 2.4.0 | TITAN download and `hf` authentication |
| tqdm | 4.70.1 | Download progress |

The instructor needs the extracted project directory, its `data/manifests/` files, and the included `data/raw/labels/mmc2.xlsx`. Internet access and Hugging Face approval are needed when downloading the raw inputs. GDC inputs are open access; no GDC account is needed. Do not substitute project-code labels: the review branch requires Ricketts provenance.

All commands below use relative paths. Open the terminal in the parent directory containing the extracted `cancer-detection` folder. If already in the project root, omit the first directory-change command. Install Python 3.14 first; Windows commands assume its `py` launcher is available. Complete the TITAN access steps under **Data and access** before authenticating with a read token. The commands call the virtual environment directly, so activation is not required.


#### Output and data reproducibility

Each default execution generates **one new graph** (`outputs/PAT_results.png`) and **one new numerical table** (`outputs/PAT_results.csv`) from the same calculation. Re-running replaces those files. Existing `outputs/results.csv` and `outputs/results.png` are preserved and are generated only by the original classifier command. Raw files and processed arrays under `data/` are intermediate inputs, not additional branch reports.

On first execution, `main.py` downloads manifest-selected raw files and builds the processed cohort if its three required processed files are absent. When those files exist, it reuses them. The code uses the repository-relative data directory by default. `data/processed/provenance.json` records source release, feature-file hash, cohort hash, seed, and class counts; `availability.csv` records inclusion/exclusion decisions. Checksums and fixed sample-selection rules help preserve input identity.

The saved outputs were verified on macOS arm64 with Python 3.14 and the pinned direct dependencies. The original baseline report was also rerun with unchanged displayed F1 results, and all eight branch tests passed. **Windows commands are documented but were not executed in this session.** BLAS/platform differences and unpinned transitive dependencies can affect borderline predictions; fixed seeds do not guarantee identical numerical results across operating systems. Preserve the environment and input provenance when comparing runs. The earlier Linux observation is retained in the original results analysis below.

#### macOS setup and execution(same instructions as the top of the README)

```bash
cd cancer-detection
python3.14 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m pip check
./.venv/bin/hf auth login
./.venv/bin/python main.py
```

After setup, run the following from the project root:

```bash
./.venv/bin/python main.py
```

#### Windows setup and execution in PowerShell

```powershell
Set-Location .\cancer-detection
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\hf.exe auth login
.\.venv\Scripts\python.exe main.py
```

After setup:

```powershell
.\.venv\Scripts\python.exe main.py
```

If an appropriate environment is already active, `python main.py` is equivalent; on macOS, the original `python3 main.py` entry point also works. No report-selection arguments are required.

#### Verification commands

These optional tests do not need raw patient inputs and do not replace the report generation command. They use controlled fixtures and temporary outputs; the submitted graph/table use real TCGA patients.

macOS:

```bash
./.venv/bin/python -m unittest discover -s tests -p 'PAT_test_*.py' -v
./.venv/bin/python main.py --help
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "PAT_test_*.py" -v
.\.venv\Scripts\python.exe main.py --help
```


#### Optional CLI and original classifier command

The examples below use the macOS environment path. On Windows, replace `./.venv/bin/python` with `.\.venv\Scripts\python.exe` and keep the arguments unchanged.

The default requires no arguments. Optional controls affect only the scores plotted and the highlighted operating point:

```bash
./.venv/bin/python main.py --score jsd
./.venv/bin/python main.py --score combined --review-fraction 0.10
./.venv/bin/python main.py --help
```

`--score` accepts `all` (default), `jsd`, `entropy`, or `combined`. `--review-fraction` must lie strictly between 0 and 1; its default is `0.20`. Each invocation writes one graph and its corresponding table.

For an already prepared cohort, the package command is equivalent:

```bash
./.venv/bin/python -m rcc review --score all --review-fraction 0.20
```

The original Assignment 10 classifier report remains executable:

```bash
./.venv/bin/python -m rcc run
```

That command uses the original 80/20 split and writes `outputs/results.csv` and `outputs/results.png` with macro-F1 and per-class F1 for image, RNA, and fusion. It is a separate execution from the review report.

## Original Assignment 10 results and analysis

The original report is preserved in `outputs/results.csv` and `outputs/results.png`. It uses **640 training patients and 160 test patients**, with subtype-stratified splitting and seed 42. The reference labels are Ricketts' reviewed histology, withheld from model inputs. Image-only, RNA-only, and fusion models are evaluated on the same test patients.

| Model | Macro-F1 | Clear cell F1 | Papillary F1 | Chromophobe F1 |
| --- | --- | --- | --- | --- |
| Image | 0.944 | 0.962 | 0.961 | 0.909 |
| RNA | 0.919 | 0.931 | 0.891 | 0.933 |
| Fusion | 0.945 | 0.957 | 0.941 | 0.938 |

Macro-F1 weights the three subtype-specific F1 scores equally, so the smaller chromophobe class is not hidden by clear cell prevalence. Fusion's macro-F1 exceeds image-only by just **0.001**. These results do **not** establish that fusion improves classification: they come from one split, with 16 chromophobe test patients and no confidence intervals. Fusion's chromophobe F1 is higher in this run, while its clear cell and papillary F1 scores are lower than the image model's.

Repeat runs on the original macOS arm64/Python 3.14 environment produced identical files. A previously reported Linux reproduction using Python 3.13 and scikit-learn 1.9.1 gave image macro-F1 0.934 rather than 0.944. Numerical differences can change a small number of borderline predictions; the approximately 0.01 observed difference is a reproducibility observation, not a confidence interval.

The review branch retains the original test partition but reserves 160 development patients for threshold calibration, leaving 480 for fitting. Consequently, the saved review curves measure referral performance for a separately fitted fusion model. They should not be interpreted as a direct improvement over the original 640-training-patient model's F1 scores. The cohort is retrospective and complete-case; missing modalities, collection-site variation, specimen correspondence, and the pathology-derived reference labels limit both analyses.

## References

1. Ricketts CJ, De Cubas AA, Fan H, et al. The Cancer Genome Atlas comprehensive molecular characterization of renal cell carcinoma. *Cell Rep*. 2018;23(1):313-326.e5. doi:10.1016/j.celrep.2018.03.075
2. Godrich R, Kanan C, Liu S, inventors; Paige AI Inc, assignee. Systems and methods for processing electronic images using uncertainty estimation. US patent 12,573,033 B2. Issued March 10, 2026. `https://patents.google.com/patent/US12573033B2/en`
3. Ding T, Wagner SJ, Song AH, et al. A multimodal whole-slide foundation model for pathology. *Nat Med*. Published online 2025. doi:10.1038/s41591-025-03982-3
4. National Cancer Institute. Genomic Data Commons Data Portal. Data Release 46.0. Accessed November 12, 2026. `https://portal.gdc.cancer.gov/`
5. Lipkova J, Chen RJ, Chen B, et al. Artificial intelligence for multimodal data integration in oncology. *Cancer Cell*. 2022;40(10):1095-1110. doi:10.1016/j.ccell.2022.09.012
6. Ding S, Li J, Wang J, Ying S, Shi J. Multimodal co-attention fusion network with online data augmentation for cancer subtype classification. *IEEE Trans Med Imaging*. 2024;43(11):3977-3989. doi:10.1109/TMI.2024.3405535

8. Madrigal A, Kim M, Mehrjoo Z, et al. Single-cell gene programs define subtype identity and metastatic trajectories in renal cell carcinoma. Preprint. Posted online July 16, 2026. *medRxiv*. doi:10.64898/2026.07.14.26357682
