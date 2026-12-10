# Does supply-chain information predict semiconductor returns?

I started with seven semiconductor stocks that appeared to move together and
asked whether their business relationships could help predict returns. The
project tests whether supplier, customer or copper-fund returns add information
beyond a stock's own history and broader market and sector moves. It then
tests whether that information can support trades after costs.

**Finding.** Semiconductor stocks moved together after adjusting for SPY. In
the close-to-close study, the rolling historical mean beat every regression on
forecast error. Neither linked long–short rule met the trading advancement
threshold.

## Research stages and results

| Stage | What I tested | What I found |
| --- | --- | --- |
| **Map the supply chain** | Used company filings to select links across materials, equipment, fabrication and chip design. | Selected four equity links to test in both directions. TSMC lists Entegris among major global chemical and gas suppliers. Its own purchases are unverified. [Industry map](references/map%20of%20the%20space.md) · [Supplier evidence](references/entegris_tsmc.md) |
| **01 · Measure co-movement** | Compared daily correlations for seven stocks before and after SPY adjustment. | Mean SPY-adjusted pairwise correlation rose from **0.16** in 2010–2015 to **0.27** in 2016–2022. [Equity notebook](notebooks/01_semiconductor_equity_analysis.ipynb) |
| **02 · Test one pair first** | Checked both directions of the one-session Entegris–TSMC relationship, then added Entegris to an in-sample TSMC regression. | Same-day correlation was **0.56** before SPY adjustment and **0.24** after it. Adding Entegris barely changed the next-session fit. [Pair notebook](notebooks/02_upstream_relationships.ipynb) |
| **03 · Compare forecasts** | Tested eight directed equity links and a copper-fund signal at **1, 5, 20 and 60 sessions**. | Adding Entegris history raised next-session TSMC forecast MSE by **2.18%** in 2023–2025. The copper proxy also trailed the rolling mean. [Forecast report](reports/findings.md) · [Notebook](notebooks/03_forecast_validation.ipynb) · [Scores](reports/forecast_scores.csv) |
| **04 · Backtest trades** | Compared a linked-stock ridge model and a residual momentum rule with their own-stock counterparts, using simulated next-open fills and charging trading and borrow costs. | The rules gained **15.66%** and **13.55%** cumulatively after assumed costs in the corrected January–November 2026 replay. Both lost money in the 2023–2025 replay, and the 2026 paired intervals included zero. [Trading report](reports/trading_findings.md) · [Notebook](notebooks/04_trading_backtest.ipynb) · [Scores](reports/trading_scores.csv) |
| **04 · Check the network** | Repeated the same residual momentum rule on all 60 labelings, including the chosen graph. | The documented links ranked **19th of 60** in 2023–2025 and **20th of 60** in 2026. A network with the same number of links per stock beat it in both periods. [Network results](reports/trading_findings.md#does-the-documented-network-matter) · [All replays](reports/network_placebos.csv) |

The forecast study uses **2010–2022 for development** and **2023–2025 for
testing**. It failed its advancement gate. The trading extension is a separate
experiment using **2023–2025** and **January–November 2026**. The revised
execution and network checks reuse both periods. The trading report records
the corrections and original results alongside the corrected replay.
[Forecast design](reports/design.md) · [Original trading design](reports/trading_design.md) ·
[Execution review](reports/trading_findings.md#what-changed-in-the-review).

## Repository layout

| Path | Contents |
| --- | --- |
| `notebooks/` | Four numbered, executed notebooks that follow the stages above |
| `reports/` | Research reports, test designs, result tables and figures |
| `references/` | Industry map and company filing evidence |
| `src/` | Data loading, forecasting, portfolio accounting and network checks |
| `tests/` | Checks for data integrity, forecast timing, network construction and trade accounting |
| `data/raw/` and `data/processed/` | Local source snapshots and dated outputs, ignored by Git |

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
from top to bottom. Notebooks 01 and 02 need the `development` snapshot.
Notebook 03 also needs `final`. Notebook 04 needs all three.
Skip each download you already have as a CSV and matching manifest. The new
`final` capture includes December 2022 so the loader can verify the basis
against `development`. The `trading_final` capture overlaps December 2025.
These overlaps are used for validation and appear only once in the analysis.
The original nonoverlapping development and final pair is accepted only
when both snapshots match the published hashes.

Every notebook identifies its snapshot hashes and distinguishes the published
data from refreshed vendor data. Exact replication requires the same local
snapshots. Fresh Yahoo downloads may contain revisions. Rerun figures and
tables go to `data/processed/`.

The reports, saved notebook outputs and aggregate tables are readable without
a download. The [data audit](reports/data_audit.csv) records coverage and quote
quality. The [CI workflow](.github/workflows/checks.yml) runs style checks
and synthetic tests without access to the local snapshots.
