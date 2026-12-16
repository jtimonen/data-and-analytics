-- Sequence all stays before filtering. A transfer or a July admission can
-- close a prior episode even if it cannot be an index discharge itself.
WITH sequenced AS (
    SELECT *,
           lead(admitted_on) OVER (
               PARTITION BY person_id ORDER BY admitted_on, episode_id
           ) AS next_admitted_on
    FROM stays
),
eligible AS (
    SELECT *,
           date_add(discharged_on, 30) AS window_end
    FROM sequenced
    WHERE destination = 'home'
      AND discharged_on >= DATE '2025-01-01'
      AND date_add(discharged_on, 30) <= :observed_through
)
SELECT e.person_id,
       e.episode_id,
       date_format(e.discharged_on, 'yyyy-MM') AS discharge_month,
       e.specialty,
       datediff(e.discharged_on, e.admitted_on) AS stay_days,
       CASE WHEN e.next_admitted_on <= e.window_end
            THEN datediff(e.next_admitted_on, e.discharged_on)
       END AS next_admission_day,
       min(datediff(v.visited_on, e.discharged_on)) AS first_visit_day
FROM eligible e
LEFT JOIN visits v
       ON v.person_id = e.person_id
      AND v.specialty = e.specialty
      AND v.status = 'completed'
      AND v.visited_on > e.discharged_on
      AND v.visited_on <= e.window_end
      AND (e.next_admitted_on IS NULL OR v.visited_on < e.next_admitted_on)
GROUP BY e.person_id, e.episode_id, e.specialty, e.admitted_on,
         e.discharged_on, e.next_admitted_on, e.window_end
