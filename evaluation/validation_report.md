# JobShield V4 evaluation · 22 December 2026

## Decision

Keep the trusted V3 model. The validation winner reduced false alarms but missed 21 more fraudulent postings on the grouped holdout. Its recall and PR-AUC failed the [promotion gate](acceptance.md). Neither test set has been used to retune it. Re-running the evaluation reproduces the same partition and does not create additional independent evidence.

## Historical figures

The saved [model comparison](../models/model_results.csv) reports 97.04% accuracy, 62.56% precision, 85.31% recall and 72.19% F1 for Logistic Regression. Random Forest recorded 97.32%, 93.94%, 43.36% and 59.33% respectively. These historical measurements used 12,697 training and 3,175 test examples from a random stratified split. We reproduced those row counts, not those training runs.

## Training

Six stratified group folds with seed 42 were ranked by deviation from expected class support, without fitting models. The closest two serve as test and validation. The other four form training. The split has 10,702 training examples (507 fraud), 2,535 validation examples (97 fraud), and 2,635 test examples (109 fraud). No identified group crossed a boundary. This is an internal grouped holdout of the same corpus.

The original training split contains 2,090 of the final holdout rows. We therefore retrained the V3 model recipe on the V4 training groups using the same cleaned inputs as the candidates. It uses word unigrams and bigrams, 10,000 features, balanced logistic regression and the original 0.5 threshold.

The richer pipeline combines training-only word TF-IDF (1–3 grams), character-within-word trigrams and 13 fixed recruitment features. Chi-squared selection retains 4,000 features. The models used class weighting or Complement Naive Bayes without resampling. We tested two logistic regularization settings, linear SVC, Complement NB, Random Forest, XGBoost and LightGBM. See [validation measurements](model_comparison.csv) for all thresholds, support, errors, CPU batch timing and serialized sizes.

Each candidate threshold maximized validation fraud F1. LR with C=1 led at 61.82%, compared with 61.63% for C=4 and 60.98% for linear SVC. The chosen raw cut was 0.724229. A sigmoid fitted on the same validation split supplies the calibration plot and Brier score only. Calibration and selection share limited validation data. Do not interpret the scores as verified probabilities. The search targeted laptop CPU use with two threads. DistilBERT was deferred to avoid a large download and CPU fine-tuning, without benchmarking GPU availability. No ensemble was justified.

## Grouped test

| Metric | V3 recipe refit | Candidate |
|---|---:|---:|
| Accuracy | 94.72% | 96.51% |
| Fraud precision | 41.67% | 59.34% |
| Fraud recall | 68.81% | 49.54% |
| Fraud F1 | 51.90% | 54.00% |
| Macro F1 | 74.56% | 76.09% |
| ROC-AUC | 0.9487 | 0.9468 |
| Trapezoidal PR-AUC | 0.6462 | 0.6106 |
| Specificity | 95.84% | 98.54% |
| False positive rate | 4.16% | 1.46% |
| False negative rate | 31.19% | 50.46% |
| TN / FP / FN / TP | 2421 / 105 / 34 / 75 | 2489 / 37 / 55 / 54 |
| Compressed bytes | 204002 | 482389 |

[Metrics and per-row batch timing](metrics.json) include average precision separately from trapezoidal area. The curves show AP. Timings include vectorization, exclude data preparation and network, and vary by run. The model metrics do not validate the V4 advisory policy.

![Validation, held-out confusion matrices, precision-recall, ROC and calibration](performance.png)

## Small external checks

The saved V3 model and frozen candidate were compared on the same public excerpts. The first exercise combines three genuine Indian vacancy excerpts and three Indian advisory claim fragments. Both missed NRDRM and MOU. The fragments omit original solicitation context. The second exercise uses the same three genuine excerpts with three fraudulent US university recruitment excerpts. The saved model misclassified one genuine excerpt. The candidate classified all six correctly. Country and source are confounded with class. These tiny overlapping checks cannot estimate deployment performance, support country-level claims or justify promotion. There are nine distinct records overall. See [errors](errors.md) and [provenance](../datasets/PROVENANCE.md).

The candidate missed relatively long messages too (median 253 words among false negatives). The higher classification threshold and reduced recall warrant a future recall-constrained experiment using fresh validation and test groups. Collect independent original postings from both classes in each geography, record dates and distinguish authorized staffing agencies from impersonators. Keep these holdouts closed to tuning.