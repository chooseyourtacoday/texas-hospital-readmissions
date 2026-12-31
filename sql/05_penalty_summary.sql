-- 05_penalty_summary.sql
-- Business question: what FY 2026 HRRP penalties do Texas hospitals face?
--
-- Payment adjustment factor (PAF) ranges from 0.97 to 1.00.
-- Payment reduction percentage = (1 - PAF) * 100, capped at 3%.
-- Penalized means PAF < 1.
--
-- The FY 2026 factors apply to Medicare fee-for-service discharges from
-- October 1, 2025 through September 30, 2026. They are based on the
-- July 1, 2021 through June 30, 2024 performance period.

-- Statewide penalty snapshot. Hospital-level detail is in 05b.

SELECT
    COUNT(*) AS texas_hospitals_in_fy2026_file,
    SUM(CASE WHEN penalized = 1 THEN 1 ELSE 0 END) AS hospitals_penalized,
    SUM(CASE WHEN penalized = 0 THEN 1 ELSE 0 END) AS hospitals_not_penalized,
    ROUND(
        100.0 * SUM(CASE WHEN penalized = 1 THEN 1 ELSE 0 END) / COUNT(*),
        1
    ) AS pct_penalized,
    ROUND(AVG(payment_reduction_pct), 3) AS mean_payment_reduction_pct,
    ROUND(MAX(payment_reduction_pct), 3) AS max_payment_reduction_pct,
    SUM(CASE WHEN payment_adjustment_factor <= 0.97 THEN 1 ELSE 0 END) AS hospitals_at_3pct_cap,
    SUM(CASE WHEN h.dfw_core = 1 THEN 1 ELSE 0 END) AS dfw_hospitals_in_file,
    SUM(CASE WHEN h.dfw_core = 1 AND p.penalized = 1 THEN 1 ELSE 0 END) AS dfw_hospitals_penalized
FROM hrrp_penalties p
LEFT JOIN hospitals h ON h.facility_id = p.facility_id;
