-- 06_err_vs_hcahps.sql
-- Secondary question: is patient experience associated with excess
-- readmissions?
--
-- This query compares each hospital's mean published ERR with its
-- HCAHPS summary star rating. It does not prove that experience causes
-- readmissions. The HRRP window is July 2021-June 2024. The HCAHPS
-- window in this extract is January 2025-December 2025.

SELECT
    s.hcahps_star_rating,
    COUNT(*) AS hospitals,
    ROUND(AVG(s.mean_err), 4) AS mean_of_hospital_mean_err,
    ROUND(AVG(s.n_measures_err_gt_1), 2) AS mean_measures_err_gt_1,
    SUM(CASE WHEN s.penalized = 1 THEN 1 ELSE 0 END) AS hospitals_penalized,
    ROUND(AVG(s.payment_reduction_pct), 3) AS mean_payment_reduction_pct
FROM hospital_scorecard s
WHERE s.in_hrrp_file = 1
  AND s.n_measures_with_err > 0
  AND s.hcahps_star_rating IS NOT NULL
GROUP BY s.hcahps_star_rating
ORDER BY s.hcahps_star_rating;
