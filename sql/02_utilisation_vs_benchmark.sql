-- =============================================================================
-- Q2. Utilisation and unit cost vs benchmark, by category
-- Benchmarks (annualised claims per life): OP 3.00 visits | IP 0.10 admissions | Dental 0.26 | Optical 0.26
-- Utilisation counts paid, non-reversal claim lines.
-- =============================================================================
WITH exposure AS (SELECT category, SUM(life_years) AS life_years FROM members GROUP BY category),
benchmark(benefit, benchmark_per_life) AS (
    VALUES ('Outpatient', 3.00), ('Inpatient', 0.10), ('Dental', 0.26), ('Optical', 0.26)
),
use AS (
    SELECT m.category, c.benefit,
           COUNT(*)               AS claims,
           SUM(c.amount_approved) AS cost
    FROM claims c JOIN members m USING (member_no)
    WHERE c.status = 'Approved' AND c.is_reversal = 0
    GROUP BY 1, 2
)
SELECT u.category, u.benefit,
       u.claims,
       ROUND(u.claims / e.life_years, 3)                                  AS per_life_pa,
       b.benchmark_per_life,
       ROUND(100.0 * (u.claims / e.life_years) / b.benchmark_per_life, 0) AS pct_of_benchmark,
       ROUND(u.cost / u.claims, 0)                                        AS avg_cost_per_claim,
       ROUND(u.cost / e.life_years, 0)                                    AS cost_per_life_pa
FROM use u JOIN exposure e USING (category) JOIN benchmark b USING (benefit)
ORDER BY u.benefit, u.category;
