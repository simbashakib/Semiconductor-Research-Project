# Semiconductor supply-chain trading extension

**10 December 2026**

Both supply-chain rules gained about 16% after assumed costs in the January to
November 2026 test. Both lost money in the 2023–2025 replay, and the 2026 paired
intervals include zero. Neither strategy met the threshold for advancement.

## Why trade from the next open?

The [first study](findings.md) used close-to-close returns. A signal calculated
after the close can't capture the overnight move before the next open. The
trading model forecasts a five-session return beginning at that open, relative
to the five-stock basket. A common ridge regression pools observations across
the five stocks and shrinks coefficients on correlated inputs. An
unregularized fit, an own-history ridge and a zero forecast give three points
of comparison. The [fixed design](trading_design.md) records these choices
before the 2026 data were retrieved.

The network consists of ENTG–TSM, ASML–TSM, TSM–NVDA and MU–NVDA. The economic
hypothesis is that a stock responds with a delay to moves in linked firms.
Residual signals first account for SPY and an AMD/AVGO/INTC peer basket using
lagged regression estimates. The tests are motivated by prior work on
return predictability across customer and supplier links and on regularizing
return forecasts. [Cohen and Frazzini (2008)](https://doi.org/10.1111/j.1540-6261.2008.01379.x).
[Gu, Kelly and Xiu (2020)](https://academic.oup.com/rfs/article/33/5/2223/5758276).

## Forecast evaluation

Refit using the latest 756 origin dates with completed outcomes. Inputs include
1-, 5-, 20- and 60-session return histories and rolling relationship features.
Training-only scaling and fixed clipping limit the influence of extreme inputs.
The main trading schedule uses nonoverlapping targets. The 2026 evaluation
contains 45 origins and 225 stock returns. The 2023–2025 period was reviewed in
the earlier study, so it serves as a historical replay. The separate 2026
snapshot was first retrieved after the model and strategy rules were fixed.

| Evaluation | Linked ridge MSE gain vs own ridge | Linked ridge MSE gain vs zero | Linked ridge rank IC | Linked OLS MSE gain vs zero |
| --- | ---: | ---: | ---: | ---: |
| 2016–2022 development | −0.20% | −0.92% | 0.015 | −1.40% |
| 2023–2025 replay | −0.77% | −1.16% | −0.059 | −1.40% |
| 2026 test | +1.07% | +1.28% | 0.040 | +1.37% |

Positive MSE gain means lower forecast error. Ridge modestly improved on the
same-feature OLS in both earlier periods. OLS was slightly better in 2026.
The linked model did not consistently improve on the simpler own-history model
or on the zero forecast. A mean rank IC of 0.040 in a sample of 45 rebalances
provides limited evidence about the ordering of future returns.

## Backtest results

The **linked ridge** strategy ranks model forecasts. **Linked residual momentum**
ranks a firm's neighbors by their average five-session residual move. Both
rules hold two 25% longs and two 25% shorts at rebalance. Each has a matched
strategy that uses own-stock information. The base case assumes 5 bp per
dollar traded per side and 100 bp annualized short borrow on marked positions.
The main 2026 portfolio runs from the 5 January open to the 25 November open
under the fixed five-session schedule. The data extend through 30 November.

| Strategy | 2016–2022 annualized net | 2023–2025 annualized net | 2026 cumulative net | 2026 annualized net | 2026 Sharpe | 2026 max drawdown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linked ridge | −7.74% | −11.12% | +16.20% | +18.31% | 0.86 | −13.35% |
| Own ridge | −9.47% | −3.13% | +10.00% | +11.26% | 0.56 | −15.16% |
| Linked residual momentum | −16.83% | −0.36% | +16.93% | +19.15% | 1.03 | −10.50% |
| Own residual momentum | +3.23% | −6.89% | −21.41% | −23.65% | −1.14 | −31.56% |
| Equal-weight buy and hold | +33.36% | +74.34% | +18.12% | +20.50% | 0.61 | −40.12% |
| Cash | 0.00% | 0.00% | 0.00% | 0.00% | — | 0.00% |

Annualized return compounds net NAV. Sharpe assumes zero cash yield.
The buy-and-hold basket provides long-only context. The cleaner incremental
comparisons are each linked rule versus its matched own-stock rule. The
observed 2026 SPY betas were 0.16 for linked ridge, 0.09 for linked residual
momentum and 2.61 for buy and hold. Dollar neutrality at rebalance allows
residual market exposure and weight drift.

![Net portfolio equity curves in 2023–2025 and 2026](trading_equity_curves.png)

In 2026 the linked ridge beat own ridge by 5.7 percentage points in annualized
arithmetic net return. Its paired 97.5% interval spans −18.3 to +35.4 points.
Linked residual momentum beat its own-stock control by 43.7 points with an
interval of −13.6 to +100.8 points. These paired intervals use 20-session
circular blocks and allow for the two strategy comparisons per period.
The wide intervals reflect the short sample and volatile paths.

## Does the documented network matter?

The matched own-stock rule controls for the act of ranking, but a gain
could still come from including other semiconductor stocks. To check that,
I replayed linked residual momentum on all **60 labelings** of the same
five-stock tree. The signal, exposure, rebalance dates and costs stay fixed.
Three of the labelings also preserve the number of links for each named stock.

| Period | Documented network, annualized net | Median across 60 labelings | Documented rank | Best alternative with the same named-stock degrees |
| --- | ---: | ---: | ---: | ---: |
| 2023–2025 replay | −0.36% | −3.06% | 22/60 | +5.65% |
| 2026 test | +19.15% | +4.19% | 16/60 | +21.17% |

The documented links finish above the median in both periods, but the same
degree-preserving alternative does better in both. The actual supplier links
may matter, though this comparison gives limited evidence that they drove the
gains. All labels share the same stocks and dates, and I ran this check after
seeing the original results. These ranks are descriptive rather than
p-values. [All 120 network replays](network_placebos.csv).

![Annualized returns across alternative supply-chain networks](network_placebos.png)

## Robustness and decision

- At 20 bp per side and base borrow, 2026 annualized net returns fell to 12.3%
  for linked ridge and 8.2% for linked residual momentum. In the 2023–2025
  replay, linked ridge already lost money before costs.
- Across all five rebalance offsets, 2026 annualized net returns ranged from
  13.7% to 46.7% for linked ridge and −7.4% to 37.6% for linked residual
  momentum. These overlapping alternatives diagnose schedule sensitivity.
- Changing the ridge training length or penalty left linked ridge profitable
  in 2026 under the primary schedule, with annualized returns of 9.7% to 14.6%
  versus 18.3% in the base fit. At the strongest penalty, the own-history
  strategy surpassed the linked strategy.

The advance rule requires positive net returns and a positive paired interval
in both later periods. Neither strategy qualifies. The 2026 gains warrant
attention in a future fixed-rule test, given the losses in the prior replay
and the sensitivity to rebalance day.

The selected universe is small and retrospective. Adjusted opens approximate
total-return marks. The simulation assumes fills at published opens plus
costs, short availability at the assumed borrow rate, zero cash interest
and no market impact beyond the cost stress. Historical quotes and actions
come from vendor snapshots, with no independent timestamp or borrow history.
The reversal between periods and the broad intervals matter more than any
single reported Sharpe.

The [executed notebook](../notebooks/04_trading_backtest.ipynb) contains the
forecast results and portfolio ledger logic. The [base scores](trading_scores.csv)
and [sensitivity scores](trading_sensitivity.csv) contain all comparisons.
