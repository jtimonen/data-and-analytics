-- Azure Synapse serverless SQL. Use a single CSV validated by publish.py.
-- Each specialty has a row in every reported month, including the first.
WITH report AS (
    SELECT discharge_month, eligible, followed_up,
           FIRST_VALUE(eligible) OVER (
               PARTITION BY specialty ORDER BY discharge_month
           ) AS reference_count
    FROM OPENROWSET(
        BULK 'https://<account>.blob.core.windows.net/<report-container>/<report-path>',
        FORMAT = 'CSV',
        PARSER_VERSION = '2.0',
        HEADER_ROW = TRUE
    ) WITH (
        discharge_month varchar(7),
        specialty varchar(128) COLLATE Latin1_General_100_BIN2_UTF8,
        eligible bigint,
        followed_up bigint
    ) AS source_rows
)
SELECT discharge_month,
       SUM(eligible) AS eligible,
       SUM(followed_up) AS followed_up,
       CAST(100.0 * SUM(followed_up) / SUM(eligible) AS decimal(5, 2)) AS observed_pct,
       CAST(SUM(100.0 * followed_up / eligible * reference_count)
            / SUM(reference_count) AS decimal(5, 2)) AS standardised_pct
FROM report
GROUP BY discharge_month
ORDER BY discharge_month;
