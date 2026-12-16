-- Azure Synapse serverless SQL. Read only the aggregate reporting container.
WITH report AS (
    SELECT discharge_month, specialty, eligible, followed_up
    FROM OPENROWSET(
        BULK 'https://<account>.blob.core.windows.net/synthetic-reports/follow_up.csv',
        FORMAT = 'CSV',
        PARSER_VERSION = '2.0',
        HEADER_ROW = TRUE
    ) WITH (
        discharge_month varchar(7),
        specialty varchar(16),
        eligible bigint,
        followed_up bigint
    ) AS source_rows
),
january AS (
    SELECT specialty, eligible AS reference_count
    FROM report
    WHERE discharge_month = '2025-01'
)
SELECT r.discharge_month,
       SUM(r.eligible) AS eligible,
       SUM(r.followed_up) AS followed_up,
       CAST(100.0 * SUM(r.followed_up) / SUM(r.eligible) AS decimal(5, 2)) AS observed_pct,
       CAST(SUM(100.0 * r.followed_up / r.eligible * j.reference_count)
            / SUM(j.reference_count) AS decimal(5, 2)) AS january_mix_pct
FROM report AS r
JOIN january AS j ON j.specialty = r.specialty
GROUP BY r.discharge_month
ORDER BY r.discharge_month;
