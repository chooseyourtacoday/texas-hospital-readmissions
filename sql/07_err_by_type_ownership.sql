-- 07_err_by_type_ownership.sql
-- Secondary question: are hospital type or ownership associated with
-- excess readmissions?
--
-- HRRP applies to subsection(d) hospitals, so most published ERRs are
-- for acute care hospitals. Critical access, psychiatric, and children's
-- hospitals rarely appear in the HRRP file.

-- Ownership summary. Type summary is in 07b.

SELECT
    COALESCE(v.ownership_group, 'Unknown / unmatched') AS ownership_group,
    COALESCE(v.hospital_ownership, 'Unknown / unmatched') AS hospital_ownership,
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
GROUP BY ownership_group, hospital_ownership
ORDER BY mean_err DESC, hospital_ownership;
