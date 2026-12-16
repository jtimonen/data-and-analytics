-- Keep the first month's specialty weights fixed. A missing reference
-- specialty makes the adjusted rate unknown for that month.
WITH reference AS (
    SELECT specialty, eligible AS weight
    FROM {counts}
    WHERE discharge_month = (SELECT min(discharge_month) FROM {counts})
),
monthly AS (
    SELECT c.discharge_month,
           sum(eligible) AS eligible,
           sum(followed_up) AS followed_up,
           sum(r.weight) AS matched_weight,
           sum(r.weight * (c.followed_up / c.eligible)) AS weighted_visits
    FROM {counts} c LEFT JOIN reference r ON c.specialty = r.specialty
    GROUP BY c.discharge_month
)
SELECT discharge_month, eligible, followed_up,
       round(100.0 * followed_up / eligible, 2) AS observed_pct,
       CASE WHEN matched_weight = (SELECT sum(weight) FROM reference)
            THEN round(100.0 * weighted_visits / matched_weight, 2)
       END AS standardised_pct
FROM monthly
ORDER BY discharge_month
