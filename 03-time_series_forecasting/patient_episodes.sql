-- Azure Synapse serverless SQL. Use a restricted container for individual records.
-- One row per person across all specialties. Each input row is an eligible discharge.
WITH episodes AS (
    SELECT person_id, first_visit_day, next_admission_day
    FROM OPENROWSET(
        BULK 'https://<account>.blob.core.windows.net/<restricted-container>/episodes/*.parquet',
        FORMAT = 'PARQUET'
    ) WITH (
        person_id varchar(32) COLLATE Latin1_General_100_BIN2_UTF8,
        first_visit_day int,
        next_admission_day int
    ) AS source_rows
)
SELECT person_id,
       COUNT_BIG(*) AS eligible_discharges,
       COUNT_BIG(first_visit_day) AS discharges_with_visit,
       COUNT_BIG(next_admission_day) AS discharges_with_readmission,
       SUM(CASE WHEN first_visit_day IS NULL AND next_admission_day IS NOT NULL
                THEN 1 ELSE 0 END) AS readmitted_without_prior_visit
FROM episodes
GROUP BY person_id
ORDER BY eligible_discharges DESC, person_id;
