# Stage 10 · Ask the Data

Priority 5 extended this page. The sections up to “Limitations” describe the original lookup page; “Priority 5” at the end replaces them where they differ.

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

## Priority 5 · Rule-based assistant

Still no language model, external service, new dependency, or query built from a user's text.

- `nightowl/assistant.py` routes each question. In order: refuse private or unsafe requests, ask about misspelt cities, carry over context, pick a topic, answer. A word or number that no rule understands leads to a question back.
- `nightowl/ask.py` still answers recorded results. It now also handles exclusions, combined cities or weeks, cities by week, changes over time, delivery times and more cost measures. Totals are added first and ratios are worked out from them. Customers are never added across weeks.
- Plans and what-ifs call `scenario`, `resilience` and `feasibility`. Experiment and forecast answers read the saved Stage 5 and Stage 7 results.
- Each answer shows its evidence labels, how it was read, what was kept from the last question, limits, source, period and calculation. The chart, table and file use the same data.
- The conversation is kept in `st.session_state` only. Refused questions are not kept.
- `nightowl/browser.py` builds the plan-screening file in the browser and closes the phone menu after a page change.

Changed expectations in `verify_stage10.py`: “orders except Mumbai” is now answered and its total is checked, and forecast questions are answered on the page instead of pointing elsewhere.

### Pilot thresholds

The Overview's “Watch during the pilot” box states that each threshold assumes all other conditions stay as planned. `verify_priority4.py` counts it: all visible words on the Overview, labels included, stay below 400.

### Dates

The page holds two fixed periods: recorded results for 28 Sep – 22 Nov 2026 and one forecast for 23 Nov – 20 Dec 2026. The code never reads today's date.

- “Next week”, “tomorrow”, “January” and similar are declined, with the forecast period stated. The same applies to plan results and what-ifs.
- “Today”, “this month” and “now” are declined, with both periods stated. “Today's set-up” still means the current stores and fees.
- “Last week” leads to a question: does it mean the last recorded week, 16–22 Nov 2026?
- Dates inside the forecast are added up from the nightly forecast. Recorded dates point to their week.

“forecast next month” was answered with the four-week total in an earlier version of this work. It is now declined, and `verify_stage10.py` and `verify_priority5.py` expect that.

### Words that were not understood

Plan, forecast and experiment answers now check for unread words too, as recorded results already did. If a word was not used, the page asks instead of answering. Rider-cost questions in the Moderate, Cautious or Severe case first ask which total is meant, because those cases already include extra rider cost.

    uv run python verify_priority5.py

The parts `numbers`, `questions`, `adversarial`, `conversation`, `dates`, `unseen` and `app` can be run one at a time. `unseen` holds 200 questions that were written down with their expected results before their first run.

### Final presentation

Wording and layout only. No calculation changed.

- The Overview opens with the recommendation, its break-even and the three planning cases. The metric cards follow.
- Card figures shrink with the card and labels wrap, so neither is cut off.
- One name per idea: “Recorded” (was Actual or Observed), “Average order value” (was Average basket), “case” (was outlook). The lift is shown as +14.9% on every page.
- Menu rows are at least 44 px high on phones and the current page is highlighted.

- Headings, labels and page summaries use executive terms instead of questions, for example “Financial result” (was “What happened?”) and “Primary cost driver” (was “Why are nights losing money?”). The plan called “Today” or “Unchanged” is now “Current operation”, also in the `plan` column of the comparison download.

Changed test expectations: the order of the Overview sections in `verify_priority4.py`, and the new wording in `verify_communication.py` and `verify_operations.py`. `verify_communication.py` lists each figure that is now written another way and requires the new form on screen. Later wording changes also updated labels in `verify_financials.py`. `verify_communication.py` now allows a function named `set_up` in `assistant.py` and checks separately that this file never reads the downloads.

### Final layout and adaptive sensitivity

No earlier calculation changed. Every new figure comes from `scenario.run`, the function behind the result cards and the download.

- **Overview:** business summary, recorded results with the average order broken down, five recorded metrics, the recommended pilot with its key risks, pilot against current operation in four cases, saved plans, then the conditions for expanding the pilot. The sidebar filters change only the recorded results.
- **Simulator:** settings on the left. On the right are the four results, projected against break-even orders, and the sensitivity chart. A table lists the original, adjusted and effective value of each setting, for example rider expenditure ₹58 + ₹5 = ₹63.
- **Sensitivity chart:** `nightowl/sensitivity.py` calculates and `nightowl/views/adaptive.py` draws. The chart follows the setting changed last; any other variable can be picked. Continuous settings are lines with break-even marked. Stores, fees and hours are bars, because nothing lies between two options. A fee without evidence is never added. Delivery delay shows only the on-time share, because no data links minutes to money.
- **Saved plans (up to three, per browser session):** a plan keeps its planning case, period, retention, cost saving and service risk, and reopens with all of them. The Overview rows compare every plan over the same 28 nights with each case’s standard assumptions. The result with the plan’s own settings is shown apart as “As saved”. A 56-night result carries a warning not to compare it with those rows.
- `plan_shortlist.csv` keeps its columns and gains six at the end: two downside cases and four on the saved settings.

Fixed: after Reset, the sliders for orders kept and cost saved could return to their old position with the next change.

`verify_simulator.py` has three newer parts. `live` checks the cards, order bar and charts. `vary` works out every plotted value by hand, independently of `scenario.py`. `plans` checks saving, reopening, copying and removing.

Changed test expectations: section order, labels and card names in `verify_priority4.py`, `verify_financials.py` and `verify_communication.py`. The figures are still compared with the version released as `ecb3a26`. The Overview word limits are unchanged; a row name that is both text and button counts once.

### Final presentation correction

Wording and layout only. No calculation changed.

- **Overview:** three sections. The verdict (red) says what the records, the experiment and the forecast show. The proposed pilot (green) is kept apart from it. The risks (amber) hold the grouped bars of both policies in four cases, the saved plans and the stop rule. The Moderate case is open first. The recorded measures follow the filters and repeat the total only when a filter is set. The cost of an average order moved to “Recorded results breakdown”, and the on-time indicator to “Pilot monitoring thresholds”.
- **Ask the Data:** four example questions, then the answer, chart, meaning and limits. The full reading of the question, the table, the source and the calculation are in one folded section. Assumptions the page made for a question stay visible. A single figure is not repeated on a card.
- **Study charts** are folded on the four pages that have them.
- **Colours:** green and red are kept for money made and lost, navy is neutral, amber marks risk.

Changed test expectations: titles, order and wording in `verify_priority4.py`, `verify_financials.py` and `verify_communication.py`; the lift is now written 14.855% on the Overview; notes of folded charts are looked up inside their section. New checks cover the verdict figures and the scale of the bars. The word limits (300 and 400) are unchanged.

## Final communication patch

Wording and layout only. No calculation, data file or dependency changed.

- **Why ₹35:** a folded section below the recommended pilot. The Stage 8 notebook lists ₹35 among the fees to try (₹0, ₹15, ₹25, ₹35, ₹45) and its assumptions file marks all fees other than the tested ones as hypothetical. No reason for choosing ₹35 is recorded, and the section says so. ₹15 and ₹45 are not part of the 1,024-plan screening; no reason is recorded for that either.
- **Demand steps:** 14,110 → 13,620.10 → 12,939.10 → 12,292.14, read from the shared calculation. The first step uses half of the effect measured in the experiment; the other two are untested assumptions.
- **Four cases:** plain definitions and the assumptions table that Plan and Risk Comparison already used. Moderate is the midpoint of the Expected and Cautious assumptions.
- **Terms:** set-ups are operating plans, usual peak is historical peak workload, orders kept is demand retained, today's fees are the existing delivery-fee policy. Column names inside downloaded files are unchanged. Ask the Data understands both the new and the earlier words.
- **Demand:** plans share the starting demand of a case, not the delivered volume.

Changed test expectations: the new wording replaces the old in the page checks. The check against the earlier version translates the renamed headings and labels, then still requires an exact match. The statement that none of the 32 plans within historical peak workload stays positive in Moderate moved to "Rationale and margin". Word limits are unchanged (299 of 300 narrative, 367 of 400 in total). New checks: the ₹35 section against the study files, and equal answers for new and earlier words.
