# Semiconductor Supply-Chain Alpha

A Python research project on whether returns from economically linked companies
and a copper futures fund improve forecasts of semiconductor equity returns.
The study covers 2010–2025 and forecasts returns over **1, 5, 20 and 60 US
trading sessions**.

The rolling models found same-day co-movement but no reliable incremental
forecast improvement. In the main Entegris → TSMC test, adding Entegris history
increased next-session forecast MSE by **2.18%** in 2023–2025. No specification
qualified for trading research.

Start with the [research report](reports/findings.md) and the
[executed forecast notebook](notebooks/03_forecast_validation.ipynb).
The [fixed design](reports/design.md), [all forecast scores](reports/forecast_scores.csv)
and [data audit](reports/data_audit.csv) document the evaluation.

The follow-up [trading report](reports/trading_findings.md) tests executable
five-session returns using pooled ridge forecasts and a simpler linked-stock
ranking. It extends the data to November 2026 and compares both rules with
matched controls after trading and borrow costs. Both linked rules gained in
the 2026 test and lost money in the 2023–2025 replay. See the
[executed backtest notebook](notebooks/04_trading_backtest.ipynb) and
[fixed trading design](reports/trading_design.md).

The [original equity notebook](notebooks/01_semiconductor_equity_analysis.ipynb)
and [Entegris–TSMC pilot](notebooks/02_upstream_relationships.ipynb) show how the
hypotheses developed. The [industry map](references/map%20of%20the%20space.md)
and [supplier note](references/entegris_tsmc.md) provide economic context.

## Reproduce the forecast study

Create the project environment from the repository root.

```bash
conda env create -f environment.yml
conda activate semiconductor-research
python src/acquire_prices.py development
python src/acquire_prices.py final
python src/acquire_prices.py trading_final
python -m unittest discover -s tests -v
```

Open `notebooks/03_forecast_validation.ipynb` or
`notebooks/04_trading_backtest.ipynb` in VS Code, select the
`semiconductor-research` kernel, and choose **Run All**. Use any matching
snapshot pairs (.csv and .json) already present under `data/raw/`. The
original forecast study uses the first two snapshots.
The downloader refuses to overwrite snapshots. The executed notebook contains
the retrieval timestamps and SHA-256 hashes of the inputs used in the report.
Fresh Yahoo downloads can differ if the provider revises its history.

Raw vendor tables and session-level forecasts stay under the ignored
`data/raw/` and `data/processed/` directories. The repository carries the
pipeline, aggregate evidence and saved notebook outputs. The local research
protocol and log document project decisions.
