# Supply-chain trading extension

**Corrected replay · 10 December 2026**

Linked ridge returned **+15.66%** and linked residual momentum returned
**+13.55%** after assumed trading and borrow costs from January to November
2026. Both lost money in 2023–2025. The 2026 return differences against the
matched own-stock rules have intervals that span zero. Neither rule meets the
advancement criterion.

The [close-to-close study](findings.md) failed its advancement gate. This
separate experiment asks whether linked-stock returns can improve the ranking
of five stocks over the five sessions after entry. The [original design](trading_design.md)
was recorded locally before the 2026 download and first committed after the
run. The execution corrections below were made after both periods had been
examined. All results on this page use the corrected replay unless stated
otherwise.

## What changed in the review

- **Order timing.** The original simulator sized positions from the opening
  print and opening NAV. The corrected simulation sets share quantities at
  the prior close and fills those quantities at the published next open.
  Opening gaps change the weight and cost of a submitted order.
- **Dividends.** The original used dividend-adjusted opens. The corrected
  ledger carries split-restated shares and accrues vendor-reported cash
  dividends on the ex-date, crediting existing longs and debiting existing
  shorts before the open trades. The forecast label includes distributions
  after entry through exit, without reinvestment. The raw execution prices
  and reported dividends use the same split basis. [Yahoo adjusted close methodology](https://help.yahoo.com/kb/adjusted-close-sln28256.html) · [SEC explanation of ex-dividend dates](https://www.investor.gov/introduction-investing/investing-basics/glossary/ex-dividend-dates-when-are-you-entitled-stock-and).
- **Tied signals.** ENTG and ASML have the same neighbor, so their linked
  momentum scores are identical. Alphabetical order previously determined
  which name traded at a cutoff. Tickers with identical scores now share the
  available rank slots equally.
- **Risk statistics.** The entry fee is included in the first holding-period
  return. Peak gross and absolute net exposure cover the opening marks before
  and after trades, including the position carried into final liquidation.
  The 2026 sample contains 225 open-to-open intervals and 45 rebalances.

| Linked rule | 2023–2025 annualized, original | 2023–2025 annualized, corrected | 2026 cumulative, original | 2026 cumulative, corrected |
| --- | ---: | ---: | ---: | ---: |
| Ridge | −11.12% | −11.01% | +16.20% | +15.66% |
| Residual momentum | −0.36% | −1.42% | +16.93% | +13.55% |

The corrections retain the five names, four research links, lookbacks, training
length, penalties, rebalance dates, cost rates and advancement criterion.

## Forecast evaluation

The graph contains ENTG–TSM, ASML–TSM, TSM–NVDA and MU–NVDA. The hypothesis is
that linked firms respond to news with a delay. Residual returns adjust for
SPY and an AMD/AVGO/INTC peer basket using lagged coefficients. The features use
1-, 5-, 20- and 60-session histories, and the models refit on the latest 756
origin dates with observed outcomes. The main schedule uses nonoverlapping
five-session returns. [Cohen and Frazzini (2008)](https://doi.org/10.1111/j.1540-6261.2008.01379.x) ·
[Gu, Kelly and Xiu (2020)](https://academic.oup.com/rfs/article/33/5/2223/5758276).

| Evaluation | Linked ridge MSE gain vs own ridge | Linked ridge MSE gain vs zero | Linked ridge rank IC | Linked OLS MSE gain vs zero |
| --- | ---: | ---: | ---: | ---: |
| 2016–2022 development | −0.20% | −0.92% | 0.015 | −1.40% |
| 2023–2025 replay | −0.77% | −1.16% | −0.059 | −1.40% |
| 2026 replay | +1.07% | +1.28% | 0.040 | +1.37% |

Positive MSE gain means lower error. Ridge improved slightly on same-feature
OLS in the earlier periods. OLS had the lowest error in 2026, when the mean
within-date Spearman correlation was 0.04 for both models across 45 rankings.

## Portfolio results

Linked ridge ranks predicted returns. Linked residual momentum ranks each
stock by the average five-session residual move of its neighbors. Each has
a matched rule based on own-stock information. The two highest and two lowest
ranks target +25% and −25% of prior-close NAV per slot. The main 2026
portfolio runs from the 5 January open to the 25 November open. Costs are
5 bp per dollar traded per side and 100 bp annualized short borrow charged
on the previous open's marked short notional by calendar day.

| Strategy | 2016–2022 annualized net | 2023–2025 annualized net | 2026 cumulative net | 2026 annualized net | 2026 Sharpe | 2026 max drawdown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linked ridge | −7.62% | −11.01% | +15.66% | +17.70% | 0.84 | −13.39% |
| Own ridge | −9.52% | −3.18% | +9.37% | +10.55% | 0.54 | −15.67% |
| Linked residual momentum | −15.88% | −1.42% | +13.55% | +15.30% | 0.88 | −9.42% |
| Own residual momentum | +3.43% | −7.39% | −21.43% | −23.67% | −1.15 | −31.85% |
| Buy and hold | +33.08% | +75.17% | +18.72% | +21.19% | 0.62 | −40.62% |
| Cash | 0.00% | 0.00% | 0.00% | 0.00% | — | 0.00% |

Annualized return compounds net NAV over the sample. Sharpe uses zero cash
yield. In 2026, the linked rules turned over **34.9×** and **64.2×** NAV
annualized. Observed SPY betas were 0.16 and approximately zero. Gross
exposure peaked at **112.3%** and **118.7%** of NAV across pre- and post-trade
opening marks. Both peaks came from existing positions carried into a
rebalance. Measuring after trades alone gave 110.4% and 111.5%. The
long-only reference basket sizes equal weights at
the prior close and reached 102.7% gross at 2026 entry. Gap-induced
negative cash in that reference basket is financed at zero in the simulation.

![Net portfolio equity curves in 2023–2025 and 2026](trading_equity_curves.png)

| 2026 comparison with own-stock rule | Annualized arithmetic difference | Paired 97.5% interval |
| --- | ---: | ---: |
| Linked ridge | +5.9 pp | −19.4 to +36.6 pp |
| Linked residual momentum | +40.6 pp | −22.6 to +101.2 pp |

The paired approximate intervals use 4,000 common draws of 20-session
circular blocks and allow for two strategy comparisons per period. The
2026 path spans about 11 block lengths, so the intervals are imprecise and
their coverage depends on the time-series assumptions.

## Does the documented network matter?

The original four links were chosen from filings and industry disclosures.
To test sensitivity to that choice, the residual momentum rule is applied
to all 60 labelings of the same five-node tree, including the original.
Stocks, rebalance dates, sizing rules and cost rates are common. Returns,
positions, turnover and costs can change with the labels. Three graphs,
including the chosen one, preserve each named stock's degree.

| Period | Chosen network, annualized net | Median across 60 labelings | Chosen network rank | Best alternative with the same degrees |
| --- | ---: | ---: | ---: | ---: |
| 2023–2025 replay | −1.42% | −3.78% | 19/60 | +2.01% |
| 2026 replay | +15.30% | +5.47% | 20/60 | +25.68% |

One degree-preserving alternative beat the chosen graph in both periods. It
substitutes ASML–NVDA and MU–TSM for ASML–TSM and MU–NVDA. The replacements
also have economic links through computational lithography and advanced
packaging. The ranking therefore probes the choice of edges in this five-stock
sample. It is descriptive, uses previously seen dates, and cannot establish
whether real commercial links outperform unrelated names. [NVIDIA disclosure](https://investor.nvidia.com/news/press-release-details/2023/NVIDIA-ASML-TSMC-and-Synopsys-Set-Foundation-for-Next-Generation-Chip-Manufacturing/default.aspx) ·
[Micron disclosure](https://www.micron.com/about/blog/applications/ai/micron-continues-memory-industry-leadership-with-hbm3e-12-high-36gb) ·
[All 120 replays](network_placebos.csv).

![Annualized net returns across 60 labelings in each replay](network_placebos.png)

## Robustness and decision

- At 20 bp per side, 2026 annualized net returns fall to **11.7%** and
  **4.7%** for linked ridge and momentum. In 2023–2025, ridge loses **8.6%**
  annualized before costs. Momentum earns **2.2%** gross and loses **1.4%**
  net.
- Across the five 2026 rebalance offsets, annualized net return ranges from
  **14.8% to 47.9%** for linked ridge and **−13.3% to 40.4%** for linked
  momentum. Offset runs share the same market history.
- Changing the ridge training length or penalty yields linked ridge returns
  from **9.2% to 14.0%** annualized in 2026, versus **17.7%** in the base
  replay. Own ridge beats linked ridge at the strongest penalty.

Neither rule earns positive net return with a positive lower bound on
incremental return in both later periods. The conclusion is **no deployment**.

The simulation uses fractional split-restated shares, ex-date accounting for dividend receivables and payables, zero interest on cash and collateral,
and published vendor opens plus assumed trading costs. Historical auction
fills, short locates, borrow rates, taxes and market impact are unobserved.
The five-name universe and its links were selected retrospectively, so the
results leave broader supply-chain predictability and capacity untested.

The [executed notebook](../notebooks/04_trading_backtest.ipynb) contains the
forecasts and reproduces the tables and figures. The [base scores](trading_scores.csv)
and [sensitivity scores](trading_sensitivity.csv) contain all strategy results.
