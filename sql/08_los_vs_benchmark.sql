-- =============================================================================
-- Q8. Length of stay vs clinical benchmark (non-minor diagnoses)
-- Benchmark LOS (days) per diagnosis; excess bed-days valued at each admission's own cost per day.
-- =============================================================================
WITH bench(dx_code, benchmark_los) AS (
    VALUES ('J18', 4), ('A01', 4), ('K35', 3), ('S82', 5), ('N20', 3), ('K80', 4), ('I10', 3), ('E11', 4), ('L03', 4)
),
ip AS (
    SELECT c.*, p.provider_name, p.tier, b.benchmark_los,
           MAX(c.los_days - b.benchmark_los - 1, 0) AS excess_days   -- 1 day tolerance
    FROM claims c JOIN providers p USING (provider_code) JOIN bench b USING (dx_code)
    WHERE c.benefit = 'Inpatient' AND c.status = 'Approved' AND c.is_reversal = 0 AND c.los_days IS NOT NULL
)
SELECT provider_name, tier,
       COUNT(*)                                                     AS admissions,
       ROUND(AVG(los_days), 1)                                      AS avg_los,
       ROUND(AVG(benchmark_los), 1)                                 AS avg_benchmark_los,
       ROUND(100.0 * AVG(CASE WHEN excess_days > 0 THEN 1 ELSE 0 END), 1) AS pct_above_benchmark,
       SUM(excess_days)                                             AS excess_bed_days,
       ROUND(SUM(excess_days * amount_approved / los_days) / 1e6, 2) AS excess_cost_kes_m
FROM ip
GROUP BY provider_name, tier
HAVING COUNT(*) >= 10
ORDER BY excess_cost_kes_m DESC;
