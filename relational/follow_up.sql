-- Sequence every admission, including stays that end in transfer.
WITH sequenced AS (
    SELECT s.*,
           lead(admitted_on) OVER (
               PARTITION BY person_id ORDER BY admitted_on, episode_id
           ) AS next_admitted_on
    FROM stays AS s
),
eligible AS (
    SELECT *, date(discharged_on, '+30 days') AS window_end
    FROM sequenced
    WHERE destination = 'home'
      AND discharged_on >= '2025-01-01'
      AND date(discharged_on, '+30 days') <= :observed_through
),
matched AS (
    SELECT e.*,
           -- A scalar aggregate keeps the discharge even when no visit qualifies.
           (SELECT min(v.visited_on)
            FROM visits AS v
            WHERE v.person_id = e.person_id
              AND v.specialty = e.specialty
              AND v.status = 'completed'
              AND v.visited_on > e.discharged_on
              AND v.visited_on <= e.window_end
              AND (e.next_admitted_on IS NULL OR v.visited_on < e.next_admitted_on)
           ) AS first_visit_on
    FROM eligible AS e
)
SELECT person_id, episode_id, substr(discharged_on, 1, 7) AS discharge_month, specialty,
       CAST(julianday(discharged_on) - julianday(admitted_on) AS INTEGER) AS stay_days,
       CASE WHEN next_admitted_on <= window_end
            THEN CAST(julianday(next_admitted_on) - julianday(discharged_on) AS INTEGER)
       END AS next_admission_day,
       CAST(julianday(first_visit_on) - julianday(discharged_on) AS INTEGER) AS first_visit_day
FROM matched
ORDER BY person_id, episode_id;
