-- 05b_penalty_by_hospital.sql
-- Hospital-level FY 2026 HRRP payment adjustment factors for Texas.

SELECT
    p.facility_id,
    COALESCE(h.facility_name, p.facility_id) AS facility_name,
    h.city,
    h.county,
    h.dfw_core,
    h.hospital_type,
    h.hospital_ownership,
    p.peer_group,
    ROUND(p.dual_proportion, 4) AS dual_proportion,
    p.payment_adjustment_factor,
    p.payment_reduction_pct,
    p.penalized,
    p.penalty_ami,
    p.penalty_hf,
    p.penalty_pn,
    p.penalty_copd,
    p.penalty_cabg,
    p.penalty_hip_knee
FROM hrrp_penalties p
LEFT JOIN hospitals h ON h.facility_id = p.facility_id
ORDER BY p.payment_reduction_pct DESC, facility_name;
