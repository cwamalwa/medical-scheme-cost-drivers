-- =============================================================================
-- Q1. Is the scheme healthy, and where is it not?
-- Earned premium = life-years on cover x annual premium per life (from the benefit schedule).
-- Incurred = approved claims net of reversals, services Jan-Oct 2026.
-- Cost per life is annualised with life-years, so mid-year joiners and leavers are handled correctly.
-- =============================================================================
WITH exposure AS (
    SELECT category, COUNT(*) AS lives, SUM(life_years) AS life_years
    FROM members GROUP BY category
),
cost AS (
    SELECT m.category, SUM(c.amount_approved) AS incurred
    FROM claims c JOIN members m USING (member_no)
    WHERE c.status = 'Approved'
    GROUP BY m.category
)
SELECT e.category, s.cadre,
       e.lives,
       ROUND(e.life_years, 0)                                          AS life_years,
       s.premium_per_life_pa,
       ROUND(c.incurred / e.life_years, 0)                             AS cost_per_life_pa,
       ROUND(e.life_years * s.premium_per_life_pa / 1e6, 2)            AS earned_premium_kes_m,
       ROUND(c.incurred / 1e6, 2)                                      AS incurred_kes_m,
       ROUND(100.0 * c.incurred / (e.life_years * s.premium_per_life_pa), 1) AS loss_ratio_pct
FROM exposure e
JOIN cost c USING (category)
JOIN benefit_schedule s USING (category)
UNION ALL
SELECT 'All', 'Scheme', SUM(e.lives), ROUND(SUM(e.life_years), 0),
       ROUND(SUM(e.life_years * s.premium_per_life_pa) / SUM(e.life_years), 0),
       ROUND(SUM(c.incurred) / SUM(e.life_years), 0),
       ROUND(SUM(e.life_years * s.premium_per_life_pa) / 1e6, 2), ROUND(SUM(c.incurred) / 1e6, 2),
       ROUND(100.0 * SUM(c.incurred) / SUM(e.life_years * s.premium_per_life_pa), 1)
FROM exposure e JOIN cost c USING (category) JOIN benefit_schedule s USING (category);
