-- 04b_quality_team_first_look.sql
-- What a hospital quality team should look at first:
-- DFW core hospitals with at least one published ERR > 1, sorted by
-- number of excess measures, then FY 2026 payment reduction.
--
-- Suggested first look, using only fields in this project:
--   * which of the six conditions have ERR > 1
--   * whether CMS assigned a FY 2026 penalty, and which measures have
--     penalty indicator = Y (ERR worse than the peer-group median)
--   * discharge volume for those measures
--   * HCAHPS summary star rating, as a separate patient-experience signal
--
-- Next operational data, not in these public files: discharge planning,
-- follow-up appointment completion, high-utilizer lists, and coding.

SELECT
    s.facility_id,
    s.facility_name,
    s.city,
    s.county,
    s.n_measures_with_err,
    s.n_measures_err_gt_1,
    ROUND(s.mean_err, 4) AS mean_err,
    ROUND(s.err_ami, 4) AS err_ami,
    ROUND(s.err_hf, 4) AS err_hf,
    ROUND(s.err_pn, 4) AS err_pn,
    ROUND(s.err_copd, 4) AS err_copd,
    ROUND(s.err_cabg, 4) AS err_cabg,
    ROUND(s.err_hip_knee, 4) AS err_hip_knee,
    s.penalty_ami,
    s.penalty_hf,
    s.penalty_pn,
    s.penalty_copd,
    s.penalty_cabg,
    s.penalty_hip_knee,
    s.payment_reduction_pct,
    s.penalized,
    s.hcahps_star_rating
FROM hospital_scorecard s
WHERE s.dfw_core = 1
  AND s.in_hrrp_file = 1
  AND s.n_measures_err_gt_1 >= 1
ORDER BY
    s.n_measures_err_gt_1 DESC,
    COALESCE(s.payment_reduction_pct, 0) DESC,
    s.mean_err DESC,
    s.facility_name;
