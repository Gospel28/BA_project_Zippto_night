# Zippto Night Owl

**Decision — Do not expand free night delivery.** Night orders lost ₹21.52 each after scheduled store costs. The fee waiver lifted orders by 14.855% per assigned user, but the lift faded by week eight. Test a smaller paid service before changing the network permanently.

[Open the dashboard](https://nightowlhoorah.streamlit.app/) · [Read the report](Zippto_Report.pdf) · [One-page CFO memo](Zippto_CFO_Memo.pdf) · [12 answers with SQL](answer_table.csv)

## Where to check the evidence

| Evaluation area | Evidence |
|---|---|
| Cleaning, duplicates, UTC, refunds and tests | Report pp. 5 and 8, [data preparation](model.sql) and [replay](replay.py) |
| Unit economics | Report p. 2 and Financial Intelligence |
| Twelve official questions | [Full table](answer_table.csv) and [SQL](answers.sql) |
| Randomisation, effects, uncertainty and decay | Report p. 3 and Experiment Analysis |
| Interactive dashboard | Filter by city, hour band, week and assignment. Use Operational Performance for comparisons. |
| Decision, three findings and risks | [CFO memo](Zippto_CFO_Memo.pdf) |
| AI use and an error corrected | Report p. 6 |
| Daytime purchasing, forecast and chat | Report pp. 3–4 and Ask the Data |
| Policy assumptions and downside | Report p. 7 and Interactive Decision Simulator |
| Lowest delivery fee that covers costs | Report p. 9, “Find the lowest sustainable delivery fee” in the Simulator, and the [offline optimisation check](../NightOwlMILPCorrected/) |

## Reproduce the 12 answers independently

Use Python 3.11 and the [original competition archive v1.1](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip). Keep the archive outside the public repository. Its SHA-256 is `51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e`.

From the project root, change the archive path as needed. Run from a directory where writing answer_table.csv is safe.

```powershell
python submission/replay.py "D:\Downloads\1797833337810-zippto_night_owl_v1.1.zip"
```

This standard-library cross-check imports the ZIP into an in-memory SQLite database, applies model.sql and runs answers.sql in question order. It writes answer_table.csv in the working directory. Compare with the included submission/answer_table.csv. Use UTF-8 when reading the CSV. All twelve results were independently reproduced. The replay covers the official answer table only.

Source money is converted to paise. The 22% goods margin retains sub-paise precision until the final display. IST night runs from 00:00 inclusive to 04:00 exclusive. The grid charges every scheduled night. All 42,000 assigned users remain in the experimental denominator.

## Explore the original project

The primary workflow uses Python notebooks, Parquet, DuckDB and aggregate exports. See [notebooks](../notebooks/) and [Python modules](../src/zippto/). The frozen dashboard revision is [1e22840](https://github.com/Gospel28/BA_project_Zippto_night/commit/1e228403e56b966506d6abdb6c82a0be4f6945f8). To launch the dashboard from the repository root with uv and the project lockfile available, run `uv run streamlit run streamlit_app.py`.

Try “Which city loses the most money at night?” in Ask the Data. Gurugram has the largest total loss and Hyderabad has the lowest contribution per order. The assistant uses deterministic rules and can request clarification or decline unfamiliar questions.

The four-week ₹35 pilot is a simulation. The randomised prices were ₹0 and ₹25. The screen excluded ₹15 and ₹45. No plan within historical workload limits stayed positive in Moderate Downside. Actual capacity and customer response require field testing.
