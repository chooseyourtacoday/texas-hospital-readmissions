-- 03_dfw_err.sql
-- Business question: among DFW hospitals, which ones have more
-- readmissions than expected, and for which conditions?
--
-- DFW definition used in this project (core counties, at minimum):
--   COLLIN, DALLAS, DENTON, TARRANT
-- Allen, TX is in Collin County.
--
-- This is a conservative core-county cut. The Census Dallas-Fort Worth-
-- Arlington metro area includes additional counties; those hospitals are
-- not labeled DFW here.

-- Part A is exported by sql/03_dfw_err.sql as the hospital-condition list.
-- The companion summary is sql/03b_dfw_err_summary.sql.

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
    CASE
        WHEN v.excess_readmission_ratio > 1 THEN 'ERR > 1'
        WHEN v.excess_readmission_ratio < 1 THEN 'ERR < 1'
        WHEN v.excess_readmission_ratio = 1 THEN 'ERR = 1'
        ELSE 'ERR not available'
    END AS err_vs_expected,
    v.payment_reduction_pct,
    v.penalized,
    v.hcahps_star_rating
FROM v_hrrp_analysis v
WHERE v.county IN ('COLLIN', 'DALLAS', 'DENTON', 'TARRANT')
ORDER BY v.county, v.facility_name, v.measure_id;
