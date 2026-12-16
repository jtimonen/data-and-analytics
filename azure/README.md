# Patient histories and monthly reporting in Microsoft Azure

The [synthetic PySpark cohort](../pyspark/) has **6,000 eligible discharges from 5,700 people**. A researcher needs to link admissions for the same person. A reporting analyst can explain the monthly trend with just 12 rows. The design uses separate containers so each reader can work with the smallest dataset that answers their question.

## What the two Synapse queries show

| Question | Private Blob Storage path | Expected result |
| --- | --- | --- |
| [Which patients had repeated discharges?](patient_episodes.sql) | `synthetic-research/episodes/*.parquet` | One row per person. 300 people have two eligible discharges each. |
| [How much does the specialty mix matter?](follow_up.sql) | `synthetic-reports/follow_up.csv` | June follow-up is 64% overall and 79% using January’s specialty weights. |

The patient query groups three Parquet columns by person. For [P0082 and P0099](../relational/), both with two discharges, the difference is visible in the readmission history.

| Person | Eligible discharges | With a visit | With readmission | Readmitted without a prior qualifying visit |
| --- | ---: | ---: | ---: | ---: |
| P0082 | 2 | 1 | 0 | 0 |
| P0099 | 2 | 0 | 2 | 2 |

The reporting query calculates the share of eligible discharges with at least one qualifying visit. It also weights each specialty’s monthly rate by its January discharge count to [compare months at a fixed mix](../analysis/).

## Run the Blob Storage example locally

The [publisher](publish.py) uses the Azure SDK for Python and [Azurite](https://learn.microsoft.com/en-us/azure/storage/common/storage-install-azurite). It only sends the checked-in [synthetic summary](../pyspark/report/follow_up.csv) to the loopback emulator. No subscription, cloud credentials or Spark installation is needed.

From the repository root, start the in-memory Blob service in one terminal with Node.js 22 and npm.

```sh
npx --yes --package azurite@3.35.0 azurite-blob --inMemoryPersistence --disableTelemetry --blobHost 127.0.0.1
```

In another terminal, use Python 3.12 from the repository root. The unit tests can also run without Azurite.

```sh
python3 -m venv .venv-azure
source .venv-azure/bin/activate
python -m pip install -r azure/requirements.txt
python -m unittest discover -s azure -v
python azure/publish.py
python azure/publish.py
```

The first run creates `synthetic-reports/follow_up.csv`. The second reports `Unchanged`. Both download the blob and verify its bytes. Different contents cause a conflict. Stop the in-memory emulator with Ctrl+C to discard the local data.

Before writing, the code checks the exact four columns, one row per expected month and specialty, positive denominators and valid visit counts. The [tests](test_publish.py) verify that an extra identifier column prevents the upload.

## Optional Azure Synapse setup

The T-SQL files target [Synapse serverless SQL](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/develop-openrowset). Azurite emulates Blob Storage only. Running the SQL in Azure requires access to cloud resources and may incur charges.

1. In a sandbox with anonymous access disabled, stage the synthetic CSV at the reporting path above. For the patient query alone, stage one run of `pyspark/output/episodes/*.parquet` at the research path. The Python script has no cloud upload mode.
2. Use [Microsoft Entra pass-through](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/develop-storage-files-storage-access-control) and grant each reader **Storage Blob Data Reader** [scoped to the appropriate container](https://learn.microsoft.com/en-us/azure/storage/blobs/assign-azure-role-data-access). Keep the reporting identity out of the research container. Verify that it cannot read the Parquet files.
3. Replace `<account>` in the relevant query. Run it in the serverless SQL pool with database access and permission for `OPENROWSET`. Compare the result against the figures above.
