# Stage 10 · Ask the Data

The Night Owl dashboard has an eighth page, **Ask the Data**. You type a question in plain English and get a figure, a chart for breakdowns, the stated assumptions and a downloadable table.

## How it works

- The parsing is deterministic and rule-based: regular expressions with no model, API key or new dependency. Each matched phrase is blanked out, so later rules can't reuse it.
- The parser reads up to four things from a question: one or more metrics, filters (city, hour band, week 1–8, experiment group), one breakdown dimension and an optional ranking (highest, lowest, best or worst, where cost-like metrics count lower as better).
- Answers are looked up from the pinned summary through `nightowl.metrics.select` and `drill`. Ratios such as rider cost per order, the late rate, orders per active customer and the night share divide two columns of the same row. Nothing is summed again, estimated, forecast or simulated.
- Defaults are stated in the answer: the Night band, all cities, all weeks and all groups. Caveats appear as notes, for example that experiment-group totals are not normalised by assigned customers, how store costs are allocated, and that customer counts are measured within each selection.
- Some questions are declined with a pointer instead of being answered wrongly:
  - forecasts go to Demand Forecasting
  - what-if questions go to the Interactive Decision Simulator
  - significance and effects go to Experiment Analysis
  - hour-by-hour, monthly, product and store-level questions, cities outside the data, weeks outside 1–8 and exclusions are declined because the summary can't answer them

## Files

- `nightowl/ask.py` parses questions and builds answers. It doesn't import Streamlit widgets.
- `nightowl/views/ask.py` is the page.
- `verify_stage10.py` checks the answers against `select`, the archive checkpoints and the rollups, checks the declines, and runs the app through AppTest.
- `streamlit_app.py` registers the page. Only the navigation changed.

## Validation

    uv run python verify_stage9.py
    uv run python verify_stage10.py

On a Windows console that can't print `₹`, set `PYTHONIOENCODING=utf-8` first.

## Limitations

- English only. It compares one dimension at a time, with no cross-tabs such as cities × weeks, and doesn't combine the totals of selected cities.
- There's no follow-up context between questions, and no spelling correction beyond the listed city aliases.
- Unusual wording may go unrecognised. The page shows how each question was read so you can check it.
