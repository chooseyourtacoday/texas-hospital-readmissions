-- 03b_dfw_err_summary.sql
-- DFW core counties: COLLIN, DALLAS, DENTON, TARRANT.
-- Compares the share of published ERRs above 1 in DFW with the rest of Texas.

SELECT
    CASE WHEN v.dfw_core = 1 THEN 'DFW core (Collin, Dallas, Denton, Tarrant)'
         ELSE 'Rest of Texas'
    END AS geography,
    v.measure_id,
    v.measure_label,
    COUNT(*) AS hospitals_with_err,
    ROUND(AVG(v.excess_readmission_ratio), 4) AS mean_err,
    SUM(CASE WHEN v.excess_readmission_ratio > 1 THEN 1 ELSE 0 END) AS hospitals_err_gt_1,
    ROUND(
        100.0 * SUM(CASE WHEN v.excess_readmission_ratio > 1 THEN 1 ELSE 0 END) / COUNT(*),
        1
    ) AS pct_hospitals_err_gt_1
FROM v_hrrp_analysis v
WHERE v.err_available = 1
GROUP BY geography, v.measure_id, v.measure_label
ORDER BY geography, pct_hospitals_err_gt_1 DESC, v.measure_id;
