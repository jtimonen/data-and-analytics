PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS series (
    name TEXT PRIMARY KEY,
    source TEXT NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS observations (
    series TEXT NOT NULL REFERENCES series(name),
    month TEXT NOT NULL CHECK (date(month || '-01') IS NOT NULL),
    value REAL NOT NULL,
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (series, month)
) STRICT;

-- Compare each observation with the same month of the previous year.
CREATE VIEW IF NOT EXISTS annual_changes AS
SELECT series, month, value,
       value - lag(value, 12) OVER (PARTITION BY series ORDER BY month) AS annual_change
FROM observations;
