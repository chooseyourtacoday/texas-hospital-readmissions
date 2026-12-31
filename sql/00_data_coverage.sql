-- 00_data_coverage.sql
-- How many Texas hospitals and HRRP measure rows are available after
-- cleaning, and how many ERRs CMS published versus withheld.

SELECT
    (SELECT COUNT(*) FROM hospitals) AS hospitals_in_general_information_plus_stubs,
    (SELECT COUNT(*) FROM hospitals WHERE in_hrrp_file = 1) AS hospitals_in_hrrp_file,
    (SELECT COUNT(*) FROM hrrp_measures) AS hrrp_measure_rows,
    (SELECT COUNT(*) FROM hrrp_measures WHERE err_available = 1) AS hrrp_rows_with_err,
    (SELECT COUNT(*) FROM hrrp_measures WHERE err_available = 0) AS hrrp_rows_without_err,
    (SELECT COUNT(*) FROM hrrp_measures WHERE err_available = 1 AND excess_readmission_ratio > 1) AS hrrp_rows_err_gt_1,
    (SELECT COUNT(*) FROM hospitals WHERE dfw_core = 1) AS dfw_core_hospitals_in_directory,
    (SELECT COUNT(*) FROM hospitals WHERE dfw_core = 1 AND in_hrrp_file = 1) AS dfw_core_hospitals_in_hrrp,
    (SELECT COUNT(*) FROM hrrp_penalties) AS texas_fy2026_penalty_rows,
    (SELECT COUNT(*) FROM hcahps_hospital WHERE hcahps_star_rating IS NOT NULL) AS hospitals_with_hcahps_star;
