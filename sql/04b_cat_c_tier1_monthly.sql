-- =============================================================================
-- Q4b. Is Category C's drift to Tier 1 growing? Share of Category C OP visits at Tier 1, by month.
-- =============================================================================
SELECT c.service_month AS month,
       COUNT(*)                                                                     AS cat_c_op_visits,
       SUM(CASE WHEN p.tier = 'Tier 1' THEN 1 ELSE 0 END)                           AS at_tier1,
       ROUND(100.0 * SUM(CASE WHEN p.tier = 'Tier 1' THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_at_tier1
FROM claims c JOIN members m USING (member_no) JOIN providers p USING (provider_code)
WHERE m.category = 'C' AND c.benefit = 'Outpatient' AND c.status = 'Approved' AND c.is_reversal = 0
GROUP BY c.service_month ORDER BY month;
