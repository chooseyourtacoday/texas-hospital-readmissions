# PR notes: Texas HRRP phase 1

These notes are for Alejandro Molina. They walk through every step and query in plain English so each piece can be explained in an interview. The claims stay close to the public CMS files.

This pull request is phase 1 only: download, clean, SQLite, SQL, and CSV exports. Tableau is phase 2.

## What this project is asking

A hospital quality leader wants to know which Texas hospitals, especially in Dallas-Fort Worth, have more 30-day Medicare readmissions than CMS expected. The six HRRP conditions are heart attack (AMI), heart failure, pneumonia, COPD, CABG surgery, and hip/knee replacement. The project also looks at FY 2026 penalties, and at whether HCAHPS scores or hospital ownership line up with excess readmissions.

The short answer from these files: about half of published Texas ratios are above 1; DFW COPD is higher than the rest of Texas; most Texas hospitals in the FY 2026 file have a small penalty; and higher HCAHPS stars are associated with lower mean ERR, with a modest correlation.

## Step 0. Empty repo and `main`

`main` holds only a short placeholder README so it can be the pull-request base. All project work is on this branch. The pull request should stay open for review. It should not be merged by the agent.

## Step 1. Download the data

Script: `scripts/download_cms.py`

What it does:

1. Asks the CMS Provider Data Catalog metastore for the current CSV URL of each dataset.
2. Tries to download that CSV and keep Texas rows.
3. If the CSV host blocks the request, pages through the public datastore API, 1,500 rows at a time, already filtered to Texas.
4. Downloads the FY 2026 HRRP supplemental zip from CMS.gov.
5. Writes `data/raw/download_manifest.json` with URLs, row counts, and status.

Interview line: "I did not type the numbers in by hand. The script pulls the current CMS files, and the Texas extracts in the repo can be regenerated."

If asked why the repo has Texas extracts instead of the full national CSVs: the HCAHPS national file is large, and the business question is Texas and DFW. The committed Texas files are under 50 MB.

If asked why the committed extracts use API field names such as `facility_id`: the first successful pull in the build environment came from the datastore API after CSV links returned HTTP 403. A later run of the download script got the official CSVs. Cleaning accepts both header styles. The FY 2026 zip came from CMS.gov.

Datasets:

- HRRP `9n3s-kdb3`: one row per hospital per condition
- Hospital General Information `xubh-q36u`: county, type, ownership
- HCAHPS `dgck-syfz`: patient survey, hospital level
- FY 2026 supplemental file: payment adjustment factor and penalty indicators
- Footnote crosswalk `y9us-9xdf`: what footnote 1, 5, 7, and 29 mean

## Step 2. Clean and join

Script: `scripts/clean_and_load.py`

CMS does not store every field as a clean number. Common labels:

- `N/A`
- `Not Available`
- `Too Few to Report`
- `.` in the FY 2026 payment file

The script turns those labels into NULL. It does **not** turn them into zero. Zero would mean "no readmissions" or "no penalty," which is a different fact.

Other cleaning rules:

- Facility ID and CCN are zero-padded to 6 characters, because `45001` and `045001` would otherwise fail to join.
- Dates become `YYYY-MM-DD`.
- Ownership is kept as CMS wrote it, and also rolled up to for-profit, non-profit, government, or federal.
- DFW core flag = 1 when county is Collin, Dallas, Denton, or Tarrant.

Why some rows were dropped, and why most were not:

- No Hospital General Information or HRRP rows were dropped for missing IDs or duplicate keys.
- 806 HRRP rows have no ERR. Those rows stay in the table so we can report suppression. Queries that talk about ERR filter to `err_available = 1`.
- 2,674 FY 2026 rows are outside Texas and are set aside after the national file is parsed.
- Four HRRP hospitals do not match the current directory. Two names now show up as Critical Access Hospitals under new 67xxxx IDs. The project does not invent a crosswalk.

Interview line: "I documented every drop and every unmatched ID. If a CMS value was suppressed, I left it missing instead of guessing."

Outputs:

- `data/processed/texas_hospitals.sqlite`
- `data/processed/cleaning_log.md`

SQLite tables:

- `hospitals`
- `hrrp_measures`
- `hcahps_hospital`
- `hcahps_long`
- `hrrp_penalties`
- `hospital_scorecard`
- view `v_hrrp_analysis`

## Step 3. SQL queries

Script: `scripts/run_queries.py`  
Folder: `sql/`  
Exports: `data/exports/`

Each SQL file starts with comments that restate the question.

### `00_data_coverage.sql`

Counts hospitals, published ERRs, DFW hospitals, penalty rows, and HCAHPS stars. Use this first in an interview to show the denominator.

Result to remember: 284 Texas hospitals in the HRRP file; 898 published ERRs; 70 DFW core hospitals in HRRP.

### `01_statewide_err_by_condition.sql`

For each condition: how many hospitals have an ERR, the mean ERR, and the percent with ERR > 1.

How to explain ERR: CMS estimates a predicted readmission rate for the hospital and an expected rate for similar patients. ERR = predicted / expected. Above 1 means more readmissions than expected. Below 1 means fewer.

Result to remember: AMI 55.0% of hospitals above 1; COPD 43.2%.

### `02_hospitals_err_gt_1.sql`

Lists every Texas hospital-condition row with ERR > 1. This is the long list behind the statewide percentages. 445 rows.

Interview caution: ERR > 1 is not automatically a penalty.

### `03_dfw_err.sql` and `03b_dfw_err_summary.sql`

Same ERR questions, limited to Collin, Dallas, Denton, and Tarrant. The summary compares DFW with the rest of Texas.

Why those four counties: the project asked for at least Dallas, Tarrant, Collin, and Denton. Allen is in Collin County. The Census metro area is larger; this project keeps the county list explicit and narrow.

Result to remember: DFW COPD 61.0% above 1 vs 37.2% in the rest of Texas. DFW CABG 30.0% vs 60.7%.

### `04_worst_offenders.sql`

A screening list of 25 hospitals, ranked by:

1. Number of measures with ERR > 1
2. Mean ERR
3. FY 2026 payment reduction

This is a first-look list, not a claim that these are the "worst hospitals in Texas." A single high ratio with a suppressed case count can be unstable.

Result to remember: Medical City Fort Worth, 5 of 6 measures above 1, mean ERR 1.0692, FY 2026 reduction 0.83%.

### `04b_quality_team_first_look.sql`

Same idea, limited to DFW hospitals with at least one ERR > 1. Includes the six ERRs and the six penalty indicators.

What to tell a quality team to look at first:

- Conditions with ERR > 1 **and** penalty indicator Y
- Heart failure and pneumonia, because more hospitals have published ratios for those measures
- Whether the discharge count is large enough to trust the ratio
- HCAHPS as a separate signal, not as proof of the readmission cause

Then say what this public file cannot answer: follow-up visit completion, medication reconciliation, and coding. Those need hospital operations data.

### `05_penalty_summary.sql` and `05b_penalty_by_hospital.sql`

FY 2026 payment adjustment factor. 1.00 means no reduction. 0.97 means the 3% cap.

Result to remember: 192 of 272 Texas hospitals penalized (70.6%). Mean reduction 0.323%. Three hospitals at 3%.

Interview caution: a hospital can have ERR slightly below 1 and still be penalized if it is worse than its peer-group median. Texas Health Presbyterian Hospital Allen is a local example: AMI ERR 0.9966, penalty indicator Y for AMI, FY 2026 reduction 0.03%.

### `06_err_vs_hcahps.sql` and `06b_err_hcahps_hospital.sql`

Mean ERR by HCAHPS summary star rating, plus a hospital-level file for a later scatter plot.

Result to remember: 4-star mean ERR 0.9765 vs 2-star 1.0083. Pearson r = -0.20 among 207 hospitals, written to `data/exports/06c_err_hcahps_correlation.csv` because SQLite has no `CORR()` function. Use "associated with." Do not say poor experience caused readmissions. The years also differ: HRRP is 2021-2024 discharges; HCAHPS is calendar 2025.

### `07_err_by_type_ownership.sql` and `07b_err_by_hospital_type.sql`

Mean ERR by ownership and by hospital type.

Result to remember: for-profit mean ERR 1.0119; non-profit 0.9974. Hospital type is not informative here because published HRRP ratios are almost all from acute care hospitals. Critical access hospitals are generally outside HRRP.

One government-local hospital, Guadalupe Regional, has a high mean ERR. Do not generalize from one hospital.

### `08_tableau_hospital_scorecard.sql`

One row per hospital for phase 2. Includes county, DFW flag, six ERRs, penalty fields, and HCAHPS star rating.

## Likely interview questions

**What is HRRP?**  
A Medicare program that can reduce payments to subsection(d) hospitals with excess 30-day readmissions for six conditions. The reduction is capped at 3%.

**What is ERR?**  
Predicted readmissions divided by expected readmissions. CMS risk-adjusts for patient factors. ERR > 1 means more readmissions than expected for similar patients.

**Why not just use the raw readmission rate?**  
A hospital with sicker patients can have a higher raw rate without having worse performance. ERR is the measure CMS uses for this program.

**Why is ERR > 1 not the same as a penalty?**  
Since FY 2019, CMS compares a hospital with other hospitals in the same dual-eligible peer group. A hospital is flagged on a measure when it has at least 25 eligible discharges and an ERR worse than that peer-group median. A hospital can be a bit under 1.0 and still be worse than its peer group, or a bit over 1.0 and still be better than its peer group.

**Why did you keep rows with N/A?**  
To show how much CMS did not publish. If those rows were deleted, the share of hospitals with ERR > 1 would be calculated on a hidden denominator.

**Why SQLite?**  
It is a portable database for a portfolio project. The same SQL can be explained in an interview and later pointed at Tableau.

**How did you define DFW?**  
Collin, Dallas, Denton, and Tarrant counties. That is the minimum list for this project. It is not every county in the Census metro area.

**Did patient experience cause lower readmissions?**  
The files show an association, not a cause. The time windows also differ.

**What would you do next?**  
Phase 2 Tableau dashboard; optional FY 2027 penalty refresh; hospital operations data for discharge follow-up. Also review the four unmatched Facility IDs before publishing hospital names from those rows.

**What should you not say?**  
Do not say a hospital caused readmissions. Do not say HCAHPS caused the ERR. Do not treat a suppressed or small-count ratio as a precise ranking. Do not say these files cover all payers.

## Checks before the interview

- Re-run `python scripts/run_all.py --skip-download` and confirm the export row counts.
- Open `data/exports/01_statewide_err_by_condition.csv` and `05_penalty_summary.csv` and be ready to quote the denominators.
- Be ready to explain Allen's AMI result: ERR below 1, penalty indicator Y.
- Confirm whether phase 2 should stay on FY 2026 or move to the FY 2027 payment file, which is the current payment year as of 31 December 2026.
- Do not add a degree or certification that is not already on the resume.
