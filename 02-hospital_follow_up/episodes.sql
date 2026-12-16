-- An overlapping stay may have started before discharge. Search by time
-- instead of assuming the next row in admission order is a readmission.
WITH windows AS (
    SELECT d.subject_id, d.hadm_id, d.discharge_location, d.dischtime,
           min(n.admittime) AS readmitted
    FROM {admissions} d
    LEFT JOIN {admissions} n
      ON n.subject_id = d.subject_id AND n.hadm_id <> d.hadm_id
     AND n.admittime > d.dischtime
     AND n.admittime <= d.dischtime + INTERVAL 30 DAYS
    WHERE d.hospital_expire_flag = '0' AND d.discharge_location IN ('HOME', 'HOME HEALTH CARE')
    GROUP BY d.subject_id, d.hadm_id, d.discharge_location, d.dischtime
), arrivals AS (
    SELECT w.*, e.stay_id, e.intime,
           row_number() OVER (PARTITION BY w.hadm_id ORDER BY e.intime, e.stay_id) AS visit_number
    FROM windows w
    LEFT JOIN {edstays} e
      ON e.subject_id = w.subject_id
     AND (e.hadm_id IS NULL OR e.hadm_id <> w.hadm_id)
     AND e.intime > w.dischtime
     AND e.intime <= coalesce(w.readmitted, w.dischtime + INTERVAL 30 DAYS)
)
SELECT subject_id, hadm_id, discharge_location, stay_id AS ed_stay_id,
       round((unix_seconds(intime) - unix_seconds(dischtime)) / 3600.0D, 6) AS hours_to_ed,
       round((unix_seconds(readmitted) - unix_seconds(dischtime)) / 3600.0D, 6) AS hours_to_readmission
FROM arrivals
WHERE visit_number = 1
