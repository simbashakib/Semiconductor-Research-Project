# Does supply-chain information predict semiconductor returns?

I started with seven semiconductor stocks that appeared to move together and
asked whether the companies' business relationships could explain some of that
movement. The project tests a narrower question: whether a supplier's or
customer's return helps predict the other company's future return after
controlling for market, sector and own-stock history.

**Result.** Same-day co-movement survived a SPY adjustment. The forecast
improvement did not persist. Adding Entegris history raised next-session TSMC
forecast error by 2.18% in the 2023–2025 test. The two next-open long–short
rules gained 16.20% and 16.93% net in the shorter 2026 test, but lost money in
the 2023–2025 replay. In a follow-up comparison, a network with the same
number of links per stock beat the documented supplier network in both
periods. Neither rule qualified for advancement.

| Question | Analysis | Evidence |
| --- | --- | --- |
| Do the stocks move together? | Daily correlations and SPY regressions on the original seven stocks | [Equity notebook](notebooks/01_semiconductor_equity_analysis.ipynb) |
| Does Entegris appear to lead TSMC? | Two-way lead–lag check and a nested OLS pilot | [Entegris–TSMC notebook](notebooks/02_upstream_relationships.ipynb) |
| Do linked stocks or copper help forecasts? | Eight directed equity links and one copper-fund signal at 1, 5, 20 and 60 sessions | [Forecast report](reports/findings.md) · [Notebook](notebooks/03_forecast_validation.ipynb) · [Scores](reports/forecast_scores.csv) |
| Does the signal survive execution and costs? | Five-session next-open trades, paired strategy baselines, and alternative supply-chain networks | [Trading report](reports/trading_findings.md) · [Notebook](notebooks/04_trading_backtest.ipynb) · [Scores](reports/trading_scores.csv) |

The [industry map](references/map%20of%20the%20space.md) and
[Entegris–TSMC note](references/entegris_tsmc.md) explain the economic rationale.
The [forecast design](reports/design.md) and [trading design](reports/trading_design.md)
record the original test rules. The network comparison is a follow-up run on
the periods already evaluated.

## Run the notebooks

From the repository root:

```bash
conda env create -f environment.yml
conda activate semiconductor-research
python src/acquire_prices.py development
python src/acquire_prices.py final
python src/acquire_prices.py trading_final
python -m unittest discover -s tests -v
```

Select the `semiconductor-research` kernel in VS Code and run the notebook
from top to bottom. The first two notebooks need only the development
snapshot. The forecast notebook also needs `final`, and the trading notebook
needs all three. Skip any download for which you already have the CSV and
its matching manifest. The downloader refuses to overwrite an existing
snapshot. The notebook outputs include the hashes of the original inputs.
Fresh Yahoo downloads can differ if the provider revises its history.

Saved notebook outputs and aggregate tables can be reviewed without a download.
The raw quotes and dated forecasts stay local. The [data audit](reports/data_audit.csv)
records coverage and zero-volume quotes, including periods when the copper
fund traded infrequently. The [CI workflow](.github/workflows/checks.yml)
runs style checks and tests with synthetic inputs.
