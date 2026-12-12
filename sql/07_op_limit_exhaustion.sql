-- =============================================================================
-- Q7. OP-to-IP conversion: do minor-diagnosis admissions rise once a family's OP limit is used up?
-- Exhaustion date = first OP claim declined with 'Benefit limit exhausted'.
-- Rate = minor-dx admissions per 100 family-months, before vs after exhaustion.
-- =============================================================================
WITH fam AS (
    SELECT m.family_no, m.category, MIN(c.service_date) AS exhausted_on
    FROM claims c JOIN members m USING (member_no)
    WHERE c.decline_reason = 'Benefit limit exhausted'
    GROUP BY m.family_no, m.category
),
minor_adm AS (
    SELECT m.family_no, c.service_date
    FROM claims c JOIN members m USING (member_no)
    WHERE c.benefit = 'Inpatient' AND c.status = 'Approved' AND c.is_reversal = 0
      AND c.dx_code IN ('B54','J06','A09','J20','R50')
)
SELECT f.category,
       COUNT(DISTINCT f.family_no)                                                       AS families_exhausted,
       ROUND(SUM(julianday(f.exhausted_on) - julianday('2026-01-01')) / 30.44, 0)        AS family_months_before,
       ROUND(SUM(julianday('2026-10-31') - julianday(f.exhausted_on)) / 30.44, 0)        AS family_months_after,
       (SELECT COUNT(*) FROM minor_adm a JOIN fam g USING (family_no) WHERE g.category = f.category AND a.service_date <  g.exhausted_on) AS minor_admissions_before,
       (SELECT COUNT(*) FROM minor_adm a JOIN fam g USING (family_no) WHERE g.category = f.category AND a.service_date >= g.exhausted_on) AS minor_admissions_after
FROM fam f
GROUP BY f.category
ORDER BY f.category;
