-- 01_statewide_err_by_condition.sql
-- Business question: across Texas, how do hospitals compare with the
-- readmission rate CMS expected for similar patients?
--
-- Excess Readmission Ratio (ERR) = predicted / expected.
-- ERR > 1 means more 30-day readmissions than CMS expected.
-- ERR = 1 means about the same as expected.
-- ERR < 1 means fewer than expected.
--
-- Only rows with a published ERR are included. CMS leaves ERR blank or
-- 'N/A' when results are unavailable or the case count is too small.

SELECT
    measure_id,
    measure_label,
    COUNT(*) AS hospitals_with_err,
    ROUND(AVG(excess_readmission_ratio), 4) AS mean_err,
    ROUND(MIN(excess_readmission_ratio), 4) AS min_err,
    ROUND(MAX(excess_readmission_ratio), 4) AS max_err,
    SUM(CASE WHEN excess_readmission_ratio > 1 THEN 1 ELSE 0 END) AS hospitals_err_gt_1,
    SUM(CASE WHEN excess_readmission_ratio < 1 THEN 1 ELSE 0 END) AS hospitals_err_lt_1,
    SUM(CASE WHEN excess_readmission_ratio = 1 THEN 1 ELSE 0 END) AS hospitals_err_eq_1,
    ROUND(
        100.0 * SUM(CASE WHEN excess_readmission_ratio > 1 THEN 1 ELSE 0 END) / COUNT(*),
        1
    ) AS pct_hospitals_err_gt_1
FROM hrrp_measures
WHERE err_available = 1
GROUP BY measure_id, measure_label
ORDER BY pct_hospitals_err_gt_1 DESC, measure_id;
