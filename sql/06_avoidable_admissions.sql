-- =============================================================================
-- Q6. Potentially avoidable admissions: minor diagnosis AND stay of 3 days or less.
-- All were approved at pre-auth (no clinical criteria or referral requirement today). By hospital, with the share admitted directly
-- and on a Friday or Saturday.
-- =============================================================================
WITH ip AS (
    SELECT c.*, p.provider_name, p.tier, m.category,
           CASE WHEN c.dx_code IN ('B54','J06','A09','J20','R50') AND COALESCE(c.los_days, 99) <= 3 THEN 1 ELSE 0 END AS avoidable
    FROM claims c JOIN providers p USING (provider_code) JOIN members m USING (member_no)
    WHERE c.benefit = 'Inpatient' AND c.status = 'Approved' AND c.is_reversal = 0
)
SELECT provider_name, tier,
       COUNT(*)                                                             AS admissions,
       SUM(avoidable)                                                       AS avoidable_admissions,
       ROUND(100.0 * SUM(avoidable) / COUNT(*), 1)                          AS pct_avoidable,
       ROUND(100.0 * SUM(CASE WHEN avoidable = 1 AND admission_type = 'Direct' THEN 1 ELSE 0 END) / NULLIF(SUM(avoidable), 0), 1) AS pct_avoidable_direct,
       ROUND(100.0 * SUM(CASE WHEN avoidable = 1 AND admit_weekday IN ('Friday','Saturday') THEN 1 ELSE 0 END) / NULLIF(SUM(avoidable), 0), 1) AS pct_avoidable_fri_sat,
       ROUND(SUM(CASE WHEN avoidable = 1 THEN amount_approved END) / 1e6, 2) AS avoidable_cost_kes_m
FROM ip
GROUP BY provider_name, tier
HAVING COUNT(*) >= 10
ORDER BY avoidable_cost_kes_m DESC;
