# Texas hospital readmissions (HRRP)

Phase 1 portfolio project: which Texas hospitals, especially in Dallas-Fort Worth, have more 30-day Medicare readmissions than CMS expected, which conditions drive that pattern, and what FY 2026 penalties those hospitals face.

## Key findings

These figures come from the cleaned CMS files in this repository. They describe associations in public data. They do not show that a hospital caused a readmission, or that a star rating caused a penalty.

1. **About half of published Texas ratios are above 1.** CMS published an excess readmission ratio (ERR) for 898 of 1,704 Texas hospital-condition rows. Of those 898 ratios, 445 (49.6%) were greater than 1, meaning more 30-day readmissions than CMS expected for similar patients. The statewide mean ERR was 1.0043. Heart attack (AMI) had the highest share above 1: 82 of 149 hospitals (55.0%). COPD had the lowest: 70 of 162 hospitals (43.2%).

2. **DFW COPD stands out; DFW CABG does not.** In the core DFW counties used here (Collin, Dallas, Denton, and Tarrant), 116 of 223 published ratios (52.0%) were above 1. For COPD, 25 of 41 DFW hospitals with a published ratio (61.0%) had ERR > 1, compared with 45 of 121 hospitals (37.2%) in the rest of Texas. For CABG, 6 of 20 DFW hospitals (30.0%) had ERR > 1, compared with 37 of 61 (60.7%) elsewhere in Texas. Medical City Fort Worth had ERR > 1 on 5 of 6 measures, including AMI ERR 1.2367.

3. **Most Texas hospitals in the FY 2026 file received a penalty, usually a small one.** Of 272 Texas hospitals in the FY 2026 HRRP supplemental file, 192 (70.6%) had a payment reduction. The mean reduction was 0.323%. Three hospitals were at the 3% cap: Texas Health Harris Methodist Hospital Southlake, Methodist McKinney Hospital, and Baylor Scott and White Surgical Hospital at Sherman. In DFW core counties, 47 of 68 hospitals (69.1%) were penalized.

4. **A quality team should start with conditions that are both above 1 and flagged by CMS, not with the single highest ratio.** CMS can publish a high ERR when the discharge count is suppressed. Example: Guadalupe Regional Medical Center had hip/knee ERR 1.4782, and the discharge count is `N/A`. A more stable screen is the number of measures with ERR > 1, then the FY 2026 penalty indicators. Penalty flags are not the same as ERR > 1: Texas Health Presbyterian Hospital Allen had AMI ERR 0.9966 (below 1) and still had penalty indicator Y for AMI, because FY 2026 compares ERR with the hospital's peer-group median.

5. **Higher HCAHPS star ratings were associated with lower mean ERR, and the association is modest.** Among 207 Texas HRRP hospitals with both a published mean ERR and a numeric HCAHPS summary star rating, the Pearson correlation was -0.20 (`data/exports/06c_err_hcahps_correlation.csv`). Mean ERR was 1.0083 at 2 stars (56 hospitals) and 0.9765 at 4 stars (53 hospitals). The 1-star group has 3 hospitals and the 5-star group has 5, so those two groups are too small for a firm comparison. For-profit hospitals had a higher mean ERR (1.0119) than non-profit hospitals (0.9974). Almost every hospital with a published ERR is an acute care hospital, so hospital type cannot be compared in this file.

## Business question

Which Texas hospitals, and especially DFW hospitals, have more 30-day readmissions than expected under Medicare's Hospital Readmissions Reduction Program (HRRP), for which conditions (AMI, heart failure, pneumonia, COPD, CABG, hip/knee), what FY 2026 penalties they face, and what a hospital quality team should look at first?

Secondary question: are HCAHPS patient-experience scores, or hospital type and ownership, associated with excess readmissions?

## Data sources

All sources are public CMS files. Retrieved 31 December 2026.

| Source | What it contributes | Period in this extract | Link |
| --- | --- | --- | --- |
| Hospital Readmissions Reduction Program, dataset `9n3s-kdb3` | ERR, predicted rate, expected rate, discharges, readmissions | 1 Jul 2021 – 30 Jun 2024 | [data.cms.gov/provider-data/dataset/9n3s-kdb3](https://data.cms.gov/provider-data/dataset/9n3s-kdb3) |
| Hospital General Information, dataset `xubh-q36u` | Name, city, county, type, ownership | Current directory as of the November 2026 catalog release | [data.cms.gov/provider-data/dataset/xubh-q36u](https://data.cms.gov/provider-data/dataset/xubh-q36u) |
| HCAHPS Patient Survey, hospital level, dataset `dgck-syfz` | Summary star rating, completed surveys, response rate | 1 Jan 2025 – 31 Dec 2025 | [data.cms.gov/provider-data/dataset/dgck-syfz](https://data.cms.gov/provider-data/dataset/dgck-syfz) |
| FY 2026 IPPS HRRP supplemental file | Payment adjustment factor, reduction percent, peer group, penalty indicators | Performance period 1 Jul 2021 – 30 Jun 2024; factors apply to FY 2026 discharges | [FY 2026 IPPS final rule page](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/fy-2026-ipps-final-rule-home-page) |
| CMS footnote crosswalk, dataset `y9us-9xdf` | Footnote text for suppressed or incomplete values | Current catalog crosswalk | [datastore query](https://data.cms.gov/provider-data/api/1/datastore/query/y9us-9xdf/0) |

The Provider Data Catalog HRRP file is labeled FY 2026 and uses the same performance period as the FY 2026 payment file. FY 2027 payment factors also exist, because FY 2027 began on 1 October 2026. This phase uses the FY 2026 file named in the project brief.

National CSVs are larger than the Texas extracts. This repository commits the Texas-filtered files (about 15 MB for HCAHPS, well under 50 MB). `scripts/download_cms.py` regenerates those extracts from CMS.

The committed Texas extracts were first pulled from the Provider Data Catalog datastore API after direct CSV requests from this build environment returned HTTP 403. A later run of `scripts/download_cms.py` successfully downloaded the official CSVs and filtered them to Texas. Cleaning accepts both the CSV headers and the API field names. The FY 2026 zip downloaded from CMS.gov. No source listed above failed completely.

## Method

1. Download CMS files and keep Texas rows.
2. Convert CMS text labels (`N/A`, `Not Available`, `Too Few to Report`, `.`) to NULL and keep the original label in a raw column.
3. Zero-pad Facility ID / CCN to 6 characters and join tables on that key.
4. Keep HRRP rows with no ERR so suppression can be counted. ERR analyses use only rows with a numeric ERR.
5. Define DFW core counties as **Collin, Dallas, Denton, and Tarrant**. Allen, TX is in Collin County. This is the minimum county list requested for the project. It is narrower than the Census Dallas-Fort Worth-Arlington metro area.
6. Load SQLite and run the commented queries in `sql/`.
7. Export query results to `data/exports/` for a later Tableau dashboard.

ERR = predicted readmission rate / expected readmission rate. CMS already risk-adjusts those rates. ERR > 1 means more readmissions than expected. The FY 2026 penalty uses a different test: at least 25 eligible discharges and ERR worse than the median of the hospital's dual-eligible peer group.

### Rows dropped or left unmatched

Details are in `data/processed/cleaning_log.md`.

- Hospital General Information: 470 Texas rows in, 470 kept. No missing or duplicate Facility IDs.
- HRRP: 1,704 Texas rows in, 1,704 kept. 806 rows have no ERR (footnote 5: 423; footnote 1: 361; footnote 7: 22). 313 rows have readmissions coded `Too Few to Report`.
- HCAHPS: 43,656 Texas rows kept. 408 hospitals have a summary-star row; 229 of those stars are numeric and 179 are `Not Available`.
- FY 2026 supplemental file: 2,946 national rows; 2,674 non-Texas rows set aside; 272 Texas rows kept.
- Four HRRP Facility IDs did not match the current directory: 450143, 450271, 450411, 450827. Two of those names now appear under newer 67xxxx CCNs listed as Critical Access Hospitals. No crosswalk was invented. Stub hospital rows were added so the HRRP names still appear.

## Limitations

- HRRP covers Medicare fee-for-service patients, not Medicare Advantage or commercial patients.
- ERR is risk-adjusted by CMS. A ratio above 1 is not a raw readmission rate.
- Small counts are suppressed. A published ERR can still rest on a modest number of discharges.
- HCAHPS and HRRP cover different years (2025 survey year vs July 2021–June 2024 discharges).
- Correlation is not causation. Star ratings, ownership, and ERR can move together without one causing the other.
- Peer-group penalties and ERR > 1 answer different questions.
- County is the hospital's CMS county, not the patient's county of residence.
- Public files do not include the hospital's own chart review, staffing, or discharge-process data.

## How to reproduce

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Rebuild from the committed Texas extracts
python scripts/run_all.py --skip-download

# Or refresh from CMS, then rebuild
python scripts/run_all.py
```

Outputs:

- `data/processed/texas_hospitals.sqlite`
- `data/processed/cleaning_log.md`
- `data/exports/*.csv`
- `sql/*.sql`

`PR_NOTES.md` walks through each step and query in plain English.

## What a quality team can look at first

Start with `data/exports/04b_quality_team_first_look.csv` for DFW hospitals with at least one ERR > 1. For each hospital, look at:

1. Which of the six conditions have ERR > 1
2. Which of those conditions have FY 2026 penalty indicator Y
3. Discharge volume, when CMS published it
4. HCAHPS summary star rating, as a separate experience signal

The public files cannot show whether follow-up visits, medication reconciliation, or coding differences explain the ratio. Those are the next operational questions, and they need hospital data that CMS does not publish here.
