-- Two complete fictional histories from the Spark generator through 2025-07-30.
BEGIN;
INSERT INTO persons VALUES ('P0082'), ('P0099');
INSERT INTO specialties VALUES ('cardiology', 'Kardiologia'), ('neurology', 'Neurologia');

INSERT INTO stays (episode_id, person_id, specialty, admitted_on, discharged_on, destination)
VALUES
    ('E0082',  'P0082', 'cardiology', '2025-01-24', '2025-01-27', 'home'),
    ('E3082',  'P0082', 'cardiology', '2025-04-24', '2025-04-27', 'home'),
    ('E6082',  'P0082', 'cardiology', '2025-07-24', '2025-07-27', 'home'),
    ('E0099',  'P0099', 'cardiology', '2025-01-12', '2025-01-16', 'home'),
    ('RE0099', 'P0099', 'cardiology', '2025-01-23', '2025-01-25', 'transfer'),
    ('E3099',  'P0099', 'cardiology', '2025-04-12', '2025-04-16', 'home'),
    ('RE3099', 'P0099', 'cardiology', '2025-04-23', '2025-04-25', 'transfer'),
    ('E6099',  'P0099', 'cardiology', '2025-07-12', '2025-07-16', 'home');

INSERT INTO visits (person_id, specialty, visited_on, status)
VALUES
    ('P0082', 'cardiology', '2025-02-10', 'cancelled'),
    ('P0082', 'cardiology', '2025-02-27', 'completed'),
    ('P0082', 'cardiology', '2025-05-11', 'cancelled'),
    ('P0082', 'cardiology', '2025-05-14', 'completed'),
    ('P0082', 'cardiology', '2025-07-28', 'completed'),
    ('P0099', 'cardiology', '2025-01-27', 'completed'),
    ('P0099', 'cardiology', '2025-01-30', 'cancelled'),
    ('P0099', 'cardiology', '2025-04-27', 'completed'),
    ('P0099', 'cardiology', '2025-04-30', 'cancelled'),
    ('P0099', 'cardiology', '2025-07-27', 'completed'),
    ('P0099', 'cardiology', '2025-07-30', 'cancelled');
COMMIT;
