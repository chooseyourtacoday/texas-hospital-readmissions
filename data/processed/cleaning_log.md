# Cleaning log

This file records what the cleaning script kept, converted, or dropped.
CMS labels such as `N/A`, `Not Available`, and `Too Few to Report` were converted to NULL.
HRRP rows without an excess readmission ratio were kept so suppression can be counted.

```json
{
  "dfw_core_counties": [
    "COLLIN",
    "DALLAS",
    "DENTON",
    "TARRANT"
  ],
  "join_key": "facility_id / CCN, zero-padded to 6 characters",
  "null_tokens": [
    "",
    "-",
    ".",
    "n/a",
    "na",
    "not applicable",
    "not available",
    "too few to report"
  ],
  "hospital_general_information": {
    "raw_rows": 470,
    "dropped_missing_facility_id": 0,
    "dropped_duplicate_facility_id": 0,
    "kept_rows": 470
  },
  "hrrp": {
    "raw_rows": 1704,
    "dropped_missing_facility_id": 0,
    "dropped_unknown_measure": 0,
    "dropped_duplicate_facility_measure": 0,
    "kept_rows": 1704,
    "rows_with_err": 898,
    "rows_err_unavailable": 806,
    "rows_readmissions_too_few_to_report": 313,
    "footnote_counts": {
      "(none)": 861,
      "5": 423,
      "1": 361,
      "29": 37,
      "7": 22
    },
    "unavailable_err_by_footnote": {
      "5": 423,
      "1": 361,
      "7": 22
    },
    "note": "HRRP rows with N/A or suppressed values were kept and flagged. Analyses of ERR use only rows where excess_readmission_ratio is present."
  },
  "hcahps": {
    "raw_rows": 43656,
    "dropped_missing_facility_id": 0,
    "dropped_duplicate_star_rating_rows": 0,
    "kept_long_rows": 43656,
    "hospital_star_rows": 408,
    "hospitals_with_numeric_star": 229,
    "hospitals_star_not_available": 179,
    "star_rows_unmatched_to_hospitals": 0
  },
  "fy2026_hrrp_supplemental": {
    "raw_rows": 2946,
    "skipped_short_lines": 0,
    "status": "loaded",
    "dropped_missing_ccn": 0,
    "dropped_duplicate_ccn": 0,
    "kept_national_rows": 2946,
    "texas_rows": 272,
    "texas_penalized": 192,
    "dropped_non_texas_rows": 2674
  },
  "joins": {
    "hrrp_facilities": 284,
    "hospital_general_information_facilities": 470,
    "hrrp_facilities_missing_from_general_information": [
      "450143",
      "450271",
      "450411",
      "450827"
    ],
    "note": "Four HRRP Facility IDs did not match the current Hospital General Information file. Two of those names now appear under newer 67xxxx CCNs listed as Critical Access Hospitals. No crosswalk was invented; those HRRP rows stay in hrrp_measures and are left-joined.",
    "stub_hospital_rows_added": 4
  }
}
```
