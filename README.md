# Zippto Night Owl

**Should Zippto keep offering free night delivery?** An analysis of 16 weeks of orders, a 42,000-customer experiment and a four-week forecast, prepared by Bhargav Pratim Datta for the India AI Open, Round 2 (Data Analyst).

**Recommendation: do not expand free night delivery.** Test a smaller paid service first: a ₹35 fee with three night stores in each city.

## Start here

| | |
|---|---|
| **[Open the live dashboard](https://nightowlhoorah.streamlit.app/)** | Eight interactive pages, with filters, a decision simulator and Ask the Data |
| **[Read the report](submission/Zippto_Report.pdf)** | Nine pages: decision, economics, experiment, forecast, assumptions, cleaning audit and delivery-fee analysis |
| **[Read the CFO memo](submission/Zippto_CFO_Memo.pdf)** | The decision on one page |
| **[See the 12 answers with SQL](submission/answer_table.csv)** | Every official question, its answer and the query that produced it |
| **[Browse the notebooks](notebooks/)** | The full analysis, in order |
| **[Reproduce the answers](#reproduce-the-12-answers)** | One command, using only the Python standard library |

## What the data shows

| Finding | Evidence |
|---|---|
| Night delivery loses money | ₹6.32 lakh lost over 56 nights, or ₹21.52 per order. Day orders earn ₹97.17 each. |
| Store costs cause the loss | A night order earns ₹48.71 before store costs, which take ₹70.23. |
| Free delivery lifted orders only briefly | Night orders per customer rose 14.855% overall. The weekly lift fell from 36.57% to about zero by week eight. |
| Growth alone is unlikely to fix it | The forecast is 14,110 orders in four weeks. Break-even needs 21,157. |

## What remains uncertain

- The ₹35 pilot is a simulation. The experiment tested only ₹0 and ₹25, so customer response to ₹35 is unknown.
- The pilot earns ₹49,416 over four weeks in the Expected case but loses ₹98,741 in the Moderate case and ₹5.17 lakh in the Severe case.
- The screen compared 1,024 plans. Five were profitable in the Expected case and stayed within historical workload. None of the five stayed profitable in the Moderate case.
- Among the 32 plans within historical workload, keeping the current operation loses the least in the Severe case: ₹3.87 lakh.

## Follow the analysis

| Step | Notebook | Main outputs |
|---|---|---|
| Understand and profile the data | [01](notebooks/01_data_understanding.ipynb), [02](notebooks/02_data_profiling.ipynb) | [Data quality](reports/data_quality/), [profiling](reports/profiling/) |
| Clean and reconcile | [03](notebooks/03_data_cleaning.ipynb), [04](notebooks/04_duckdb_integration_validation.ipynb) | [Cleaning](reports/cleaning/), [validation](reports/validation/) |
| Explore | [05](notebooks/05_exploratory_data_analysis.ipynb) | [Exploratory analysis](reports/eda/20261223_172442_961577/) |
| Unit economics | [06](notebooks/06_unit_economics.ipynb) | [Economics](reports/economics/20261223_183614_948393/) |
| Twelve official questions | [07](notebooks/07_business_questions.ipynb) | [Answers](reports/business_questions/20261223_203248_466044/summary/official_business_answers.md), [SQL](reports/business_questions/20261223_203248_466044/sql/) |
| Experiment | [08](notebooks/08_experiment_analysis.ipynb) | [Experiment](reports/experiment/20261223_204917_844542/README.md) |
| Forecast | [09](notebooks/09_demand_forecasting.ipynb) | [Forecast](reports/forecasting/20261223_224932_770230/stage_7_forecasting.md) |
| Scenarios | [10](notebooks/10_scenario_simulation.ipynb) | [Scenarios](reports/scenarios/20261223_231922_193584/README.md) |

The notebooks are saved with their outputs, so they can be read without running them. To rerun them, extract the archive to `data/raw/extracted/` and change any project folder path set inside the notebook to your own.

Shared Python code is in [src/zippto](src/zippto/). The dashboard starts from [streamlit_app.py](streamlit_app.py) and its code is in [nightowl](nightowl/).

## Reproduce the 12 answers

You need Python 3.11 and the [original competition archive, v1.1](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip). Save the archive outside this repository, then run this from the repository root with your own path:

```powershell
python submission/replay.py "D:\Downloads\1797833337810-zippto_night_owl_v1.1.zip"
```

The script loads the archive into an in-memory SQLite database, applies [model.sql](submission/model.sql) and runs [answers.sql](submission/answers.sql). It prints the answers and writes `answer_table.csv` to the current folder, to compare with the [supplied table](submission/answer_table.csv). It is independent of the DuckDB workflow in the notebooks, and both give the same 12 answers.

The [submission guide](submission/README.md) gives the archive checksum, the definitions used and where to find the evidence for each evaluation area.

## Run the dashboard locally

With [uv](https://docs.astral.sh/uv/) installed:

```powershell
uv run streamlit run streamlit_app.py
```

The dashboard reads the aggregate files in this repository, so it needs no database or raw data.

## Data in this repository

The raw archive, processed tables and database are not included. Some audit files and notebook outputs keep the order, customer and rider codes from the competition dataset, so that cleaning decisions can be traced.
