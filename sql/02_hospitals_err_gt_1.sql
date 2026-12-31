-- 02_hospitals_err_gt_1.sql
-- Business question: which Texas hospitals have ERR > 1, and for which
-- of the six HRRP conditions?
--
-- ERR > 1 is not the same thing as an HRRP penalty. CMS penalizes a
-- hospital when ERR is worse than the median of its dual-eligible peer
-- group, and only when the hospital has at least 25 eligible discharges
-- for that measure.

SELECT
    v.facility_id,
    v.facility_name,
    v.city,
    v.county,
    v.hospital_type,
    v.hospital_ownership,
    v.measure_id,
    v.measure_label,
    v.number_of_discharges,
    ROUND(v.excess_readmission_ratio, 4) AS excess_readmission_ratio,
    ROUND(v.predicted_readmission_rate, 4) AS predicted_readmission_rate,
    ROUND(v.expected_readmission_rate, 4) AS expected_readmission_rate,
    v.number_of_readmissions,
    v.payment_reduction_pct,
    v.penalized,
    v.dfw_core
FROM v_hrrp_analysis v
WHERE v.err_available = 1
  AND v.excess_readmission_ratio > 1
ORDER BY v.measure_id, v.excess_readmission_ratio DESC, v.facility_name;
