-- The week containing the last recorded activity may still be in progress.
-- Use Monday boundaries and measure coverage across the entire export.
CREATE OR REPLACE VIEW workouts_demo.gold.weekly_training AS
WITH dated AS (
  SELECT try_cast(activity_id AS BIGINT) AS activity_id,
         CAST(try_to_timestamp(activity_date, 'd MMM yyyy, HH:mm:ss') AS DATE) AS day,
         activity_type AS sport,
         elevation_gain
  FROM workouts_demo.bronze.activities_raw
),
bounds AS (
  SELECT min(day) AS first_day,
         CAST(date_trunc('week', max(day)) AS DATE) AS cutoff
  FROM dated
),
-- Silver stores the calendar month only. Recover dates without multiplying
-- the rows that Silver already deduplicated.
activity_dates AS (
  SELECT DISTINCT activity_id, day, sport
  FROM dated
  WHERE elevation_gain IS NOT NULL
),
totals AS (
  SELECT a.sport, b.first_day, b.cutoff,
         sum(CASE WHEN d.day >= date_sub(b.cutoff, 28) AND d.day < b.cutoff
                  THEN a.moving_time_s ELSE 0 END) AS recent_seconds,
         sum(CASE WHEN d.day >= date_sub(b.cutoff, 112) AND d.day < date_sub(b.cutoff, 28)
                  THEN a.moving_time_s ELSE 0 END) AS baseline_seconds
  FROM workouts_demo.silver.activities a
  JOIN activity_dates d ON a.activity_id = d.activity_id AND a.sport = d.sport
  CROSS JOIN bounds b
  WHERE d.day IS NOT NULL AND a.moving_time_s >= 0
  GROUP BY a.sport, b.first_day, b.cutoff
),
-- Fixed divisors count inactive weeks as zero. Incomplete periods stay NULL.
weekly AS (
  SELECT sport, cutoff,
         CASE WHEN first_day <= date_sub(cutoff, 28)
              THEN recent_seconds / (4 * 3600.0) END AS recent_hours,
         CASE WHEN first_day <= date_sub(cutoff, 112)
              THEN baseline_seconds / (12 * 3600.0) END AS baseline_hours
  FROM totals
)
SELECT sport, date_sub(cutoff, 1) AS through_sunday,
       round(recent_hours, 2) AS weekly_hours_last_4,
       round(baseline_hours, 2) AS weekly_hours_prior_12,
       CASE WHEN baseline_hours > 0
            THEN round(100 * (recent_hours / baseline_hours - 1), 1) END AS change_pct
FROM weekly;
