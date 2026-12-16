# Azure Blob Storage and Synapse serverless SQL

A synthetic hospital dataset contains **6,000 discharges for 5,700 patients**. To study repeat admissions, we need to link stays for the same person. To compare monthly follow-up rates, we need just **12 rows** of counts by month and specialty.

The two Synapse SQL queries read these datasets from separate Blob Storage containers. The Python example runs locally and tests the upload of the monthly report.

## Patient histories in Parquet

The query in `patient_episodes.sql` groups discharge records by patient. It reads three fields from `synthetic-research/episodes/*.parquet` — the patient ID, the day of the first qualifying visit and the day of the next admission.

In the synthetic data, 300 people have two eligible discharges each. Here are the expected results for two of them.

| Patient | Discharges | With follow-up | With readmission | Readmitted before follow-up |
| --- | ---: | ---: | ---: | ---: |
| P0082 | 2 | 1 | 0 | 0 |
| P0099 | 2 | 0 | 2 | 2 |

P0099 had an outpatient visit on day 11 after each discharge. Both times, a new admission on day 7 had already ended the follow-up window. The query therefore counts two readmissions and zero qualifying visits.

## Monthly reporting in CSV

The query in `follow_up.sql` reads `synthetic-reports/follow_up.csv`. Each row contains a month, a specialty, the number of eligible discharges and the number followed by a qualifying visit. A visit must take place in the same specialty on days 1–30 after discharge, before any readmission.

In June, **640 of 1,000 discharges (64%)** had a visit. Applying January’s specialty weights to June’s rates gives **79%**. The query computes both figures without reading patient IDs.

## Run the Blob Storage example locally

The Azure SDK for Python sends the included CSV to Azurite, a local storage emulator. The publisher connects only to the loopback address. No Azure subscription, credentials or Spark installation is needed.

From the repository root, start the in-memory Blob service in one terminal with Node.js 22 and npm.

```sh
npx --yes --package azurite@3.35.0 azurite-blob --inMemoryPersistence --disableTelemetry --blobHost 127.0.0.1
```

In a second terminal, set up Python 3.12 from the repository root. Run the publisher twice to check that retrying an upload is safe.

```sh
python3.12 -m venv .venv-azure
source .venv-azure/bin/activate
python -m pip install -r 04_azure/requirements.txt
python -m unittest discover -s 04_azure -v
python 04_azure/publish.py
python 04_azure/publish.py
```

The first run reports `Created` and the second reports `Unchanged`. Both download the blob and verify its bytes. If the contents differ, the upload fails and the existing blob stays intact. Stop Azurite with Ctrl+C to discard the local data.

Before uploading, the publisher checks the four expected columns, the twelve month and specialty pairs, positive denominators and valid visit counts. The tests verify that adding a patient identifier blocks the upload. The tests can run without Azurite.

## Optional Synapse SQL queries in Azure

Azurite emulates Blob Storage only. Running the SQL requires an Azure Synapse serverless SQL pool and may incur charges.

1. With anonymous access disabled, upload `02_pyspark/report/follow_up.csv` to the reporting path above. For the patient query, generate the Parquet files with the PySpark project and upload one run of `02_pyspark/output/episodes/*.parquet` to the research path.
2. Use Microsoft Entra pass-through and grant each reader **Storage Blob Data Reader** for the relevant container. Verify that the reporting identity cannot read the research container.
3. Replace `<account>` in the relevant SQL file with the storage account name. Run the query with database access and permission for `OPENROWSET`. Compare the output with the figures above.
