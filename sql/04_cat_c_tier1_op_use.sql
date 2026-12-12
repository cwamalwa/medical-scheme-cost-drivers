-- =============================================================================
-- Q4. Category C (unionisable staff) outpatient use of Tier 1 hospitals under the open panel:
-- which hospitals, how much, and the excess over what the same visit costs at Tier 2
-- (Category C's own Tier 2 average). This sizes the proposed Tier 2-3 OP panel for Category C.
-- =============================================================================
WITH t2_rate AS (
    SELECT AVG(c.amount_approved) AS tier2_cost_per_visit
    FROM claims c JOIN members m USING (member_no) JOIN providers p USING (provider_code)
    WHERE m.category = 'C' AND p.tier = 'Tier 2' AND c.benefit = 'Outpatient' AND c.status = 'Approved' AND c.is_reversal = 0
)
SELECT p.provider_name,
       COUNT(*)                                                          AS tier1_visits,
       COUNT(DISTINCT c.member_no)                                       AS members,
       ROUND(AVG(c.amount_approved), 0)                                  AS avg_cost_per_visit,
       ROUND(SUM(c.amount_approved) / 1e6, 2)                            AS paid_kes_m,
       ROUND((SUM(c.amount_approved) - COUNT(*) * t.tier2_cost_per_visit) / 1e6, 2) AS excess_over_tier2_kes_m
FROM claims c
JOIN members m USING (member_no)
JOIN providers p USING (provider_code)
CROSS JOIN t2_rate t
WHERE m.category = 'C' AND p.tier = 'Tier 1'
  AND c.benefit = 'Outpatient' AND c.status = 'Approved' AND c.is_reversal = 0
GROUP BY p.provider_name, t.tier2_cost_per_visit
ORDER BY paid_kes_m DESC;
