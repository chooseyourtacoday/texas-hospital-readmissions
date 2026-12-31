-- 04_worst_offenders.sql
-- Business question: which hospitals should a quality team look at first?
--
-- Ranking rules, in order:
--   1. More HRRP measures with ERR > 1
--   2. Higher mean ERR across published measures
--   3. Larger FY 2026 payment reduction
--
-- This is a screening list, not a causal ranking. Small hospitals can
-- have unstable ratios, and ERR is already risk-adjusted by CMS.

SELECT
    s.facility_id,
    s.facility_name,
    s.city,
    s.county,
    s.dfw_core,
    s.hospital_type,
    s.hospital_ownership,
    s.n_measures_with_err,
    s.n_measures_err_gt_1,
    ROUND(s.mean_err, 4) AS mean_err,
    ROUND(s.err_ami, 4) AS err_ami,
    ROUND(s.err_hf, 4) AS err_hf,
    ROUND(s.err_pn, 4) AS err_pn,
    ROUND(s.err_copd, 4) AS err_copd,
    ROUND(s.err_cabg, 4) AS err_cabg,
    ROUND(s.err_hip_knee, 4) AS err_hip_knee,
    s.payment_adjustment_factor,
    s.payment_reduction_pct,
    s.penalized,
    s.peer_group,
    s.hcahps_star_rating
FROM hospital_scorecard s
WHERE s.in_hrrp_file = 1
  AND s.n_measures_with_err > 0
ORDER BY
    s.n_measures_err_gt_1 DESC,
    s.mean_err DESC,
    COALESCE(s.payment_reduction_pct, 0) DESC,
    s.facility_name
LIMIT 25;
