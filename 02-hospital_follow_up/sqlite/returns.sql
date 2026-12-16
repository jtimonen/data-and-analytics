-- Find the next admission after discharge, including admissions that ended elsewhere.
WITH discharges AS MATERIALIZED (
    SELECT a.subject_id, a.hadm_id, a.discharge_location, a.dischtime,
           datetime(a.dischtime, '+30 days') AS window_end,
           (SELECT min(n.admittime)
            FROM admissions n
            WHERE n.subject_id = a.subject_id AND n.hadm_id <> a.hadm_id
              AND n.admittime > a.dischtime
              AND n.admittime <= datetime(a.dischtime, '+30 days')) AS readmitted
    FROM admissions a
    WHERE a.hospital_expire_flag = 0 AND a.discharge_location IN ('HOME', 'HOME HEALTH CARE')
)
SELECT d.subject_id, d.hadm_id, d.discharge_location, e.stay_id AS ed_stay_id,
       round((strftime('%s', e.intime) - strftime('%s', d.dischtime)) / 3600.0, 6) AS hours_to_ed,
       round((strftime('%s', d.readmitted) - strftime('%s', d.dischtime)) / 3600.0, 6) AS hours_to_readmission
FROM discharges d
LEFT JOIN edstays e ON e.stay_id = (
    SELECT v.stay_id
    FROM edstays v
    WHERE v.subject_id = d.subject_id
      AND v.hadm_id IS NOT d.hadm_id  -- keep ED visits with no linked admission
      AND v.intime > d.dischtime
      AND v.intime <= coalesce(d.readmitted, d.window_end)
    ORDER BY v.intime, v.stay_id
    LIMIT 1
)
ORDER BY d.hadm_id;
