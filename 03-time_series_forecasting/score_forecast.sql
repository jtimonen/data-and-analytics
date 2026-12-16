-- Azure Synapse serverless SQL. Choose two releases of the same series.
-- Only months observed since the earlier forecast was made can be scored.
WITH errors AS (
    SELECT f.[month], h.[value] AS actual, f.forecast,
           ABS(f.forecast - h.[value]) AS absolute_error
    FROM OPENROWSET(
        BULK 'https://<account>.blob.core.windows.net/<container>/monthly/<series>/<forecast-version>/forecast.csv',
        FORMAT = 'CSV', PARSER_VERSION = '2.0', HEADER_ROW = TRUE
    ) WITH ([month] varchar(7), forecast float) AS f
    INNER JOIN OPENROWSET(
        BULK 'https://<account>.blob.core.windows.net/<container>/monthly/<series>/<history-version>/history.csv',
        FORMAT = 'CSV', PARSER_VERSION = '2.0', HEADER_ROW = TRUE
    ) WITH ([month] varchar(7), [value] float) AS h
        ON h.[month] = f.[month]
)
SELECT [month], actual, forecast, absolute_error,
       AVG(absolute_error) OVER () AS mae
FROM errors
ORDER BY [month];
