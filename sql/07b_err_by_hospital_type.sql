-- 07b_err_by_hospital_type.sql
-- Mean ERR and share of measure rows with ERR > 1, by hospital type.

SELECT
    COALESCE(v.hospital_type, 'Unknown / unmatched') AS hospital_type,
    COUNT(DISTINCT v.facility_id) AS hospitals_with_err,
    COUNT(*) AS measure_rows_with_err,
    ROUND(AVG(v.excess_readmission_ratio), 4) AS mean_err,
    SUM(CASE WHEN v.excess_readmission_ratio > 1 THEN 1 ELSE 0 END) AS rows_err_gt_1,
    ROUND(
        100.0 * SUM(CASE WHEN v.excess_readmission_ratio > 1 THEN 1 ELSE 0 END) / COUNT(*),
        1
    ) AS pct_rows_err_gt_1
FROM v_hrrp_analysis v
WHERE v.err_available = 1
GROUP BY hospital_type
ORDER BY hospitals_with_err DESC, hospital_type;
