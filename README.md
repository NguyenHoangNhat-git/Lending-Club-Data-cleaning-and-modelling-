# Predicting Loan Default at Application Time

Lending Club loans, 2012-2015: data cleaning, default prediction using only what was known at grant time, and borrower profiling.

## Overview

Lending Club was a US peer-to-peer lending platform that published, for every loan, the borrower's application data, the grade it assigned and what happened next. This project builds a clean loan-level dataset and answers three questions:

1. **Classification:** can we predict whether a loan will default, using only application-time information? Trained on 2012-2014, tested on 2015.
2. **Clustering:** are there distinct borrower profiles, and are they just the Lending Club grades in disguise?
3. **Benchmark:** does our model beat a model that only uses Lending Club's own `grade` and `sub_grade`?

**Study population:** 36-month loans issued 2012-2015 whose outcome is known (587,063 loans after cleaning). One row is one loan.

## Key results

| Question               | Result                                                                                                                                                                                                   |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Q1: default prediction | Logistic regression, tested on 2015: PR-AUC 0.26, ROC-AUC 0.68                                                                                                                                           |
| Leakage demo           | Adding the post-loan column `last_pymnt_amnt` raises the scores to PR-AUC 0.39 and ROC-AUC 0.85, which shows why post-loan columns must be excluded                                                      |
| Q2: borrower profiles  | Five loosely separated profiles with default rates from 10.3 % to 18.4 % (overall 14.0 %). The ordering of their default rates persists inside every grade group, so they are not the grades in disguise |
| Q3: versus grade       | Our model barely beats the grade-only model (PR-AUC 0.26 vs 0.25)                                                                                                                                        |

Methodology, the cleaning log, the data dictionary and the limitations are in [`report.md`](report.md).

## Repository structure

```
.
├── src/
│   └── cleaning.py           # load(), clean() and helpers, with asserts
├── notebooks/
│   ├── 01_cleaning.ipynb     # cleaning pipeline, saves data/clean.parquet
│   ├── 02_classification.ipynb  # Q1 and Q3
│   └── 03_clustering.ipynb   # Q2
├── report.md                 # report: data dictionary, cleaning log, results
├── requirements.txt          # pinned versions
└── README.md
```

The data is not included in this repository.

## Getting started

1. **Install the dependencies** (Python 3.11+):

   ```bash
   pip install -r requirements.txt
   ```

2. **Download the data** from Kaggle: [`wordsforthewise/lending-club`](https://www.kaggle.com/datasets/wordsforthewise/lending-club) (CC0). Put `accepted_2007_to_2018Q4.csv.gz` in a `data/` folder at the root of the project. 

3. **Run the notebooks in order**:
   1. `notebooks/01_cleaning.ipynb` reads the raw file, cleans it and writes `data/clean.parquet`.
   2. `notebooks/02_classification.ipynb` answers Q1 and Q3.
   3. `notebooks/03_clustering.ipynb` answers Q2.

## Method in brief

- **Memory-aware loading:** the file is read in chunks and filtered to 36-month loans issued 2012-2015 while reading.
- **Cleaning:** empty columns and rows dropped, text fields parsed (term, employment length, dates), unresolved loan statuses removed, `emp_title` normalised and grouped, outliers handled, dtypes downcast. Every decision is listed in the cleaning log, and `clean()` ends with `assert` checks.
- **Modelling:** imputation, scaling and encoding in scikit-learn `Pipeline` / `ColumnTransformer` objects. Cross-validation is time-based (train 2012 → validate 2013, train 2012-13 → validate 2014). The imbalance is handled with class weights and evaluated with PR-AUC.
- **Clustering:** K-Means on log-transformed and scaled financial features (grade and interest rate excluded), with K chosen from silhouette, stability and a Gaussian-mixture check.

## Limitations

- Many 2015 loans were still current when the data ended, so the 2015 test set may be biased toward early outcomes.
- Cluster structure is weak (silhouette at most 0.21), and K=5 is a judgement call.
- Only accepted loans are observed, and income is self-reported.
- Clusters and coefficients describe associations, not causes.
