# Hospital returns within 30 days

The records show **31 discharges followed by an emergency department visit** and **31 followed by readmission**. The two groups overlap. Counting the 23 discharges with both outcomes once gives 39 with a recorded return.

![Of 148 discharges, 8 had only an emergency visit, 23 had both events, 8 had only a readmission and 109 had neither recorded.](returns.png)

Each discharge home counts once, including discharges with home health care. A patient can contribute several discharges. Emergency visits count up to and including the next admission.

The percentages describe this sample. The records cover one hospital, so a return elsewhere or after the data ends can go unobserved.

## Reproduce the chart

From the repository root, with the project dependencies installed, render the chart from the counts in `returns.csv` without accessing individual records.

```sh
python 02-hospital_follow_up/chart.py 02-hospital_follow_up/report/returns.csv ../returns.png
```

## Sources

Counts derived from Johnson et al. (2023), [MIMIC-IV Clinical Database Demo](https://physionet.org/content/mimic-iv-demo/2.2/) and [MIMIC-IV-ED Demo](https://physionet.org/content/mimic-iv-ed-demo/2.2/), both version 2.2. The datasets cover the same 100 deidentified patients at Beth Israel Deaconess Medical Center. [PhysioNet](https://doi.org/10.1038/s44360-026-00096-z) distributes both under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
