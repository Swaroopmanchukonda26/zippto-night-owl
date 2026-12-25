# Zippto Night Owl - do late night orders make money?

AccioJob Round 2, Data Analyst (Gen AI), Swaroop Manchukonda

I checked if midnight to 4 AM orders make money or lose money.

My answer is, they lose money. One night order loses Rs 21.52 after rider,
packaging and store cost. One day order makes Rs 97.17. Free delivery gave
14.9% more night orders, but by week 8 this lift was gone. It also lost more
money per user. I think night delivery should stay only where orders are
enough to pay store cost, like Bengaluru. Delivery fee should be taken.
Hyderabad and Gurugram night stores should be reduced.

## Files in this project

- `analysis.py` - my main analysis in pandas. It makes `results/results.json`,
  `results/answers.csv` (answer and query for each of the 12 questions) and
  data for the dashboard.
- `queries.sql` - same 12 questions in DuckDB SQL. I used this to check my
  pandas answers. All 12 matched.
- `verify_sql.py` - runs the SQL and checks all 12 answers against pandas.
- `app.py` - Streamlit dashboard. It shows orders, GMV, AOV, margin per
  order, repeat rate and on-time %. Filters are city, hour band, week and
  experiment group, with drill-down and a small ask-the-data box.
- `make_report.py` - makes `report.pdf`. CFO memo is in the report (M6),
  and my SQL queries are in the appendix.
- `report.pdf` - my full report, M1 to M7.
- `results/` - answers, margin by hour band and city, and charts.
- `data/` - small summary files the dashboard reads.
- Dataset files are as given for the task: `orders.csv` (about 340,000 raw
  rows, 16 weeks from 3 Aug 2026), `customers.csv`, `stores.csv`,
  `riders.csv`, `experiment_assignment.csv`, `cost_sheet.json`,
  `cost_rider_by_hour.csv` and `questions.md` (the 12 questions).

## How to run

```bash
pip install -r requirements.txt
python analysis.py
python verify_sql.py
python make_report.py
streamlit run app.py
```
