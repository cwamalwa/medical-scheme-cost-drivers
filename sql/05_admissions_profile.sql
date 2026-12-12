-- =============================================================================
-- Q5. Inpatient admissions by tier and admission route
-- Minor diagnoses = conditions normally managed as outpatient:
--   B54 malaria, J06 URTI, A09 gastroenteritis, J20 acute bronchitis, R50 fever
-- =============================================================================
SELECT p.tier,
       COALESCE(c.admission_type, 'Not captured')                                    AS admission_type,
       COUNT(*)                                                                       AS admissions,
       ROUND(AVG(c.amount_approved), 0)                                               AS avg_cost,
       ROUND(AVG(c.los_days), 1)                                                      AS avg_los,
       ROUND(100.0 * AVG(CASE WHEN c.dx_code IN ('B54','J06','A09','J20','R50') THEN 1 ELSE 0 END), 1) AS pct_minor_dx,
       ROUND(100.0 * AVG(CASE WHEN c.admit_weekday IN ('Friday','Saturday') THEN 1 ELSE 0 END), 1)    AS pct_fri_sat_admits,
       ROUND(SUM(c.amount_approved) / 1e6, 2)                                         AS cost_kes_m
FROM claims c JOIN providers p USING (provider_code)
WHERE c.benefit = 'Inpatient' AND c.status = 'Approved' AND c.is_reversal = 0
GROUP BY p.tier, admission_type
ORDER BY p.tier, admissions DESC;
