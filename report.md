# Report

## Part 1: cleaning and preprocessing pipeline

## Data Dictionary:

One row = one Lending Club loan (36-month loans issued 2012-2015, 587,063 rows after cleaning). Dtypes are those of `data/clean.parquet`. "Before" is measured right after `load()` (589,635 rows), "after" on the cleaned table.

| Column                | Dtype          | Meaning                                                                                                                  | % missing before | % missing after |
| --------------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------ | ---------------- | --------------- |
| `id`                  | object (str)   | Unique loan identifier                                                                                                   | 0.000            | 0.0             |
| `loan_amnt`           | UInt16         | Amount requested by the borrower (USD)                                                                                   | 0.000            | 0.0             |
| `funded_amnt`         | UInt16         | Amount committed to the loan (USD)                                                                                       | 0.000            | 0.0             |
| `funded_amnt_inv`     | float32        | Amount committed by investors to the loan (USD)                                                                          | 0.000            | 0.0             |
| `term_month`          | int64          | Number of monthly payments (always 36 in this population)                                                                | 0.000            | 0.0             |
| `int_rate`            | float32        | Interest rate on the loan (%)                                                                                            | 0.000            | 0.0             |
| `installment`         | float32        | Monthly payment owed by the borrower (USD)                                                                               | 0.000            | 0.0             |
| `grade`               | int64          | Lending Club grade, A-G encoded 1-7                                                                                      | 0.000            | 0.0             |
| `sub_grade`           | int64          | Position within the grade, 1-5 (the digit of A1-G5)                                                                      | 0.000            | 0.0             |
| `emp_title`           | object (str)   | Borrower's job title, lowercased and grouped; rare or missing titles are `"other"` (31 values)                           | 6.705            | 0.0             |
| `emp_length`          | UInt8          | Years of employment, 0 (`< 1 year`) to 10 (`10+ years`); missing filled with 0                                           | 5.994            | 0.0             |
| `home_ownership`      | object (str)   | Borrower's housing status (rent, own, mortgage, ...)                                                                     | 0.000            | 0.0             |
| `annual_inc`          | float32        | Borrower's self-reported annual income (USD)                                                                             | 0.000            | 0.0             |
| `verification_status` | object (str)   | Whether the income was verified (`Verified`, `Source Verified`, `Not Verified`)                                          | 0.000            | 0.0             |
| `purpose`             | object (str)   | Borrower's stated purpose for the loan (e.g. `debt_consolidation`, `small_business`)                                     | 0.000            | 0.0             |
| `application_type`    | object (str)   | Individual or joint application                                                                                          | 0.000            | 0.0             |
| `issue_d`             | datetime64[ns] | Month the loan was issued                                                                                                | 0.000            | 0.0             |
| `earliest_cr_line`    | datetime64[ns] | Month the borrower's earliest credit line was opened                                                                     | 0.000            | 0.0             |
| `dti`                 | float32        | Debt-to-income ratio: monthly debt payments divided by monthly income, excluding the mortgage and this loan (%)          | 0.000            | 0.0             |
| `revol_util`          | float32        | Revolving credit utilisation: share of available revolving credit in use (%)                                             | 0.051            | 0.0             |
| `last_pymnt_amnt`     | float32        | Amount of the last payment received (USD). Known only after the loan was granted; used only in the leakage demonstration | 0.000            | 0.0             |
| `loan_status`         | int64          | Target: 0 = fully paid, 1 = charged off (raw text status before cleaning)                                                | 0.000            | 0.0             |

## Cleaning log

One row = one Lending Club loan. Study population: 36-month loans issued 2012-2015.

| #   | Problem                                                          | How it was found                                                                                                  | Decision (and why)                                                                                                                                                                                                                                                                                                                         | Rows / columns affected                                                      |
| --- | ---------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------- |
| 1   | File too large to load whole (about 2.26 M rows x 151 columns)   | Brief states the study population; memory check after loading                                                     | `load()` keeps only 36-month loans issued 2012-2015 while reading the file                                                                                                                                                                                                                                                                 | 589,635 rows x 151 columns kept (about 1.67 M rows excluded); memory 1.52 GB |
| 2   | Empty and near-empty columns                                     | `member_id` had no values; `notna().mean()` per column, computed on the study population                          | Drop `member_id`, then drop every column with 10 % or fewer non-null values (threshold `0.1`), since there is too little data to impute                                                                                                                                                                                                    | 1 + 51 columns dropped (151 to 99); memory 1.52 GB to 1.12 GB                |
| 3   | Rows with many missing values                                    | Row-emptiness sweep: 0 rows at thresholds up to 0.5, then a jump to 2,130 rows at 0.6                             | Drop rows with 60 % or fewer non-null values (threshold `0.6`), placed at the cliff                                                                                                                                                                                                                                                        | 2,130 rows (589,635 to 587,505)                                              |
| 4   | Text-encoded categorical fields                                  | `.unique()` on object columns                                                                                     | Map to integers: `emp_length` (`"< 1 year"` is 0, `"10+ years"` is 10, missing filled with 0), `grade` (A-G to 1-7), `sub_grade` (digit), `term` to `term_month`, and `pymnt_plan` / `hardship_flag` / `debt_settlement_flag` to 0/1. `term_month`, `pymnt_plan` and `hardship_flag` turn out to be constant (36, 0, 0) in this population | all rows                                                                     |
| 5   | Target `loan_status` has unresolved statuses                     | `.unique()`: `Fully Paid`, `Charged Off`, `Current`, `In Grace Period`, `Late (16-30 days)`, `Late (31-120 days)` | Drop the four unresolved statuses (no final outcome). Map `Fully Paid` to 0 and `Charged Off` to 1. The "Does not meet the credit policy" and `Default` variants do not occur in this population                                                                                                                                           | 147 rows (587,505 to 587,358)                                                |
| 6   | Mixed `id` types and text dates                                  | `id` is `str` for 318,447 rows and `int` for 268,616 rows; dates are text such as `"Dec-2015"`                    | Cast `id` to `str` (needed for parquet). Strip whitespace and parse the date columns with `format="%b-%Y"`                                                                                                                                                                                                                                 | all rows; 17 non-numeric columns                                             |
| 7   | `emp_title` is free text                                         | `nunique()`: 173,849 distinct values after lowercasing and stripping; 39,087 missing; frequency plot              | Group frequent variants with regex rules (`manager`, `nurse`, `engineer`, ...), put missing titles and titles with fewer than 1,000 rows in `"other"` (cutoff chosen from the plot)                                                                                                                                                        | 173,849 to 31 distinct titles                                                |
| 8   | Outliers in `dti` and `revol_util` (`annual_inc` also inspected) | Plots of each column; `dti` max and one `revol_util` value above 200                                              | Drop `dti >= 200` and `revol_util >= 200`. Keep `annual_inc` as it is and scale it during modelling. Remaining missing values are imputed inside the sklearn `Pipeline`                                                                                                                                                                    | 3 rows                                                                       |
| 9   | Memory too high                                                  | `memory_usage(deep=True)`                                                                                         | Downcast integer-valued floats to the smallest `UInt`/`Int`, other floats to `float32`                                                                                                                                                                                                                                                     | memory 1.12 GB to 0.72 GB                                                    |

Final table: 587,063 rows, saved as `data/clean.parquet`. Memory went from 1.52 GB (loaded study population) to 0.72 GB.

## Part 2: Modeling

### 1) Classification

#### a) Selecting features

- We picked a couple features available at application time for training:
  - Loan's terms: `loan_amnt`, `term_month`, `int_rate`, `installment`
  - Rating: `grade`, `sub_grade`
  - Borrower's information: `emp_length`, `home_ownership`, `annual_inc`, `verification_status`, `purpose`, `application_type`

#### b) Preprocessing

- For numerical values:

We notice a heavy unbalance in the dataset, especially number of instances of class 0 is ~4 times as many as those of class 1, so we add class weight, plus normalization from `StandardScaler` along with simple imputer(to fill missing values with the median).

- For categorical values:

We notice that `home_ownership`, `purpose`, `application_type`, and `verification_status` have only a few unique values, so we simply one-hot encode them. This time, we fill missing values with the string `missing` which get treated the same way as the other categorical values.

#### c) Splitting

For the training data (2012-2014), we create 2 folds:

- fold 1: train 2012 -> validate 2013
- fold 2: train 2012-13 -> validate 2014
  -> This way we make sure we only validate the year after the training year

For the training data (2012-2015), we keep it as is

#### d) Running classification

We compared 4 model: Dummy, LogisticRegression, DecisionTree, RandomForest and cross-validate them on the train + valid folds using 2 score PR-AUC and ROC-AUC

We found out that the LogisticRegression performs best so we test it on the test set, reaching a score of 0.26(PR-AUC) and 0.68(ROC-AUC). Also when we check the coefficient, that of `grade` holds a high value (at 0.39), probably because the grade (computed by the club) was already based on several other info at application time.

Interestingly, if the purpose of the loan is for small business, it increases a lot the chance of default. Also longer loan is more risky. Many other coefficient can be easily explained as well. For example, annual income have an inverse correlation with default rate, which is obvious.

#### e) What happen if we add 1 post-loan column

So far, we have only used the data available at application time, now we add a column that was obtain after that, the last payment amount(`last_pymnt_amnt`). With the same setup/preprocessing as before, a new Logistic Regression (trained on the data + this new columnn) reaches a score of 0.25 and 0.68 for PR-AUC and ROC-AUC, which is very similar to the previous model (at 0.26 and 0.68).

However we note that new feature dominate all other coefficient and has a negative correlation to default rate. It makes sense that if a borrower's last payment was high, it means they are in a good financial situation and are capable of repaying the loan. Otherwise, if they have enough money, why would they split the payment into several smaller ones over a longer period to deal with more interest?

#### f) A model with only grade and sub_grade

Here we test a model trained and tested only on the features `grade` and `sub_grade`. Our model beat grade + sub_grade only model:

PR-AUC : 0.26(our) vs 0.25(grade + sub_grade only)

ROC-AUC: 0.681(our) vs 0.679(grade + sub_grade only)

#### h) Limitations

When we perform splitting, a lot of loan in 2015 are still current and were dropped, so the dataset are biased toward early defaults and early payoffs.

-----

### 2) Clustering
#### a) Selecting features and preprocessing
 
We cluster borrowers on six financial features: `annual_inc`, `revol_bal`, `dti`, `revol_util`, `open_acc` and `total_acc`. `grade`, `sub_grade` and `int_rate` are left out on purpose, so the clusters cannot simply rediscover the Lending Club grades. `loan_amnt` is also left out because it describes the loan, not the borrower.
 
`annual_inc` and `revol_bal` are strongly right-skewed, so they go through `log1p` before scaling. Median imputation, the log transform and `StandardScaler` all sit in a `ColumnTransformer`. K-Means is fitted on the 587,063 loans, while the choice of K is evaluated on a random sample of 20,000 loans for speed.
 
#### b) Choosing K
 
| K   | Inertia | Silhouette | Stability (ARI) | GMM BIC |
| --- | ------- | ---------- | --------------- | ------- |
| 2   | 92,533  | 0.209      | 0.996           | 299,699 |
| 3   | 79,428  | 0.184      | 0.993           | 293,410 |
| 4   | 70,262  | 0.177      | 0.992           | 291,830 |
| 5   | 64,439  | 0.164      | 0.961           | 290,760 |
| 6   | 60,290  | 0.164      | 0.975           | 289,431 |
| 7   | 56,794  | 0.160      | 0.920           | 288,913 |
| 8   | 53,767  | 0.156      | 0.726           | 288,834 |
 
Stability is the mean adjusted Rand index (ARI) between K-Means runs with 5 different seeds.
 
There is no clear elbow: the inertia falls smoothly. The silhouette is highest at K=2 and never exceeds 0.21, which means weak structure at every K. Stability stays above 0.96 up to K=5 and collapses at K=8. The GMM BIC keeps decreasing with no minimum. So no criterion picks a single K. We chose K=5 because it is stable and gives profiles that are distinct enough to interpret, while K=2 is too coarse to be useful.
 
#### c) Cluster profiles (K = 5)
 
| Cluster | Profile                          | Share | `annual_inc` | `revol_bal` | `dti` | `revol_util` | `open_acc` | `total_acc` | Default rate |
| ------- | -------------------------------- | ----- | ------------ | ----------- | ----- | ------------ | ---------- | ----------- | ------------ |
| 0       | Low revolving balance and usage  | 18.3% | 55,000       | 4,036       | 12.1  | 25.3         | 9          | 21          | 12.5%        |
| 1       | Many accounts, high dti          | 15.5% | 76,000       | 17,326      | 21.5  | 45.7         | 19         | 41          | 13.7%        |
| 2       | High income                      | 22.5% | 100,000      | 19,704      | 14.3  | 64.3         | 11         | 26          | **10.3%**    |
| 3       | Few accounts, high utilisation   | 20.8% | 50,000       | 8,140       | 13.4  | 68.0         | 7          | 14          | 14.8%        |
| 4       | Low income, highest dti          | 23.0% | 45,000       | 11,233      | 26.5  | 59.0         | 11         | 23          | **18.4%**    |
 
Values are cluster medians (the means of skewed variables are misleading). The overall default rate is 14.03%.
 
The default rates range from 10.3% to 18.4%. Cluster 4 (lowest income, highest debt-to-income ratio) defaults about 1.3 times as often as the average borrower, and cluster 2 (highest income) about 0.7 times as often. This is consistent with the classification model, where a higher income lowers the default risk.
 
#### d) Are the clusters just the grades in disguise?
 
If they were, the default rates of the clusters would be the same inside a given grade group. They are not:
 
| Cluster | A-B   | C-D   | E-G   |
| ------- | ----- | ----- | ----- |
| 0       | 8.0%  | 19.0% | 28.1% |
| 1       | 9.1%  | 20.8% | 31.6% |
| 2       | 7.1%  | 16.1% | 26.5% |
| 3       | 9.6%  | 18.9% | 27.3% |
| 4       | 11.8% | 22.8% | 33.5% |
 
Default rate by cluster within each grade group. In every group, cluster 4 has the highest default rate and cluster 2 the lowest, with gaps of 4.7 to 7.0 points. So the clusters carry risk information that the grade does not capture. The agreement between clusters and grades is also very low (ARI = 0.0126, NMI = 0.0178).
 
#### e) Visual check and robustness
 
The first two principal components explain only 59.8% of the variance, so overlaps or separations in the PCA plot are partly an artefact of the projection.

We also fit a Gaussian mixture with the same number of components and compare it with K-Means (ARI on the 20,000-loan sample: 0.268). An ARI far below 1 means that the boundaries depend on the algorithm, which would show that the groups are regions of a continuum and not natural clusters.
 
#### f) Conclusion and limitations
 
Borrowers fall into five loosely separated profiles, from high-income borrowers (10.3% default) to low-income, heavily indebted borrowers (18.4% default). The profiles are not the Lending Club grades in disguise, because the ordering of their default rates persists inside every grade group.
 
**Limitations:**
 
- The structure is weak (silhouette at most 0.21) and K=5 is a judgement call, not the output of a criterion.
- Clusters describe accepted borrowers only, and income is self-reported.
- The clusters are descriptive. They show associations with default, not causes.
- Clusters are fitted on all years, including 2015. The target is not used, so this is not leakage, but a clustering used inside a predictive model would have to be fitted on the training years only.
 
