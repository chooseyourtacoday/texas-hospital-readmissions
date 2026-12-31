-- 06b_err_hcahps_hospital.sql
-- Hospital-level file for a later Tableau scatter plot:
-- mean ERR versus HCAHPS summary star rating.

SELECT
    s.facility_id,
    s.facility_name,
    s.city,
    s.county,
    s.dfw_core,
    s.hospital_type,
    s.ownership_group,
    ROUND(s.mean_err, 4) AS mean_err,
    s.n_measures_with_err,
    s.n_measures_err_gt_1,
    s.hcahps_star_rating,
    s.hcahps_completed_surveys,
    s.hcahps_response_rate_percent,
    s.payment_reduction_pct,
    s.penalized
FROM hospital_scorecard s
WHERE s.in_hrrp_file = 1
  AND s.n_measures_with_err > 0
ORDER BY s.hcahps_star_rating, s.mean_err DESC, s.facility_name;
