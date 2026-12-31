-- 08_tableau_hospital_scorecard.sql
-- One row per Texas hospital for the phase 2 Tableau dashboard.
-- Includes identifiers, geography, type, ownership, condition-specific
-- ERRs, FY 2026 penalty fields, and HCAHPS summary star rating.

SELECT
    facility_id,
    facility_name,
    city,
    county,
    dfw_core,
    hospital_type,
    hospital_ownership,
    ownership_group,
    hospital_overall_rating,
    in_hrrp_file,
    n_measures_with_err,
    n_measures_err_gt_1,
    ROUND(mean_err, 4) AS mean_err,
    ROUND(err_ami, 4) AS err_ami,
    ROUND(err_hf, 4) AS err_hf,
    ROUND(err_pn, 4) AS err_pn,
    ROUND(err_copd, 4) AS err_copd,
    ROUND(err_cabg, 4) AS err_cabg,
    ROUND(err_hip_knee, 4) AS err_hip_knee,
    payment_adjustment_factor,
    payment_reduction_pct,
    penalized,
    peer_group,
    dual_proportion,
    hcahps_star_rating,
    hcahps_completed_surveys,
    hcahps_response_rate_percent
FROM hospital_scorecard
ORDER BY dfw_core DESC, county, facility_name;
