-- =============================================================================
-- Q3. Outpatient: under today's open panel, where does each category go and what does it cost?
-- =============================================================================
SELECT m.category,
       p.tier,
       COUNT(*)                                                                       AS visits,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY m.category), 1)      AS pct_of_category_visits,
       ROUND(AVG(c.amount_approved), 0)                                               AS avg_cost_per_visit,
       ROUND(SUM(c.amount_approved) / 1e6, 2)                                         AS cost_kes_m,
       ROUND(100.0 * SUM(c.amount_approved) / SUM(SUM(c.amount_approved)) OVER (PARTITION BY m.category), 1) AS pct_of_category_cost
FROM claims c
JOIN members m USING (member_no)
JOIN providers p USING (provider_code)
WHERE c.benefit = 'Outpatient' AND c.status = 'Approved' AND c.is_reversal = 0
GROUP BY m.category, p.tier
ORDER BY m.category, p.tier;
