# Supply-chain trading extension design

Fixed on 10 December 2026 before running the extension or retrieving the 2026
snapshot. The original close-to-close study remains a separate experiment. This
extension tests relative returns from an executable entry and uses pooled,
regularized forecasts across the documented supply-chain links.

## Universe and data

Rank ENTG, ASML, TSM, NVDA and MU. Use four undirected links, ENTG–TSM,
ASML–TSM, TSM–NVDA and MU–NVDA. Each company's linked signal is the
equal-weight average across its direct neighbors. These edges are retrospective
research choices supported by the disclosures in the [first report](findings.md).
Use SPY and an equal-weight AMD/AVGO/INTC basket to estimate market and sector
exposure. The three peer equities are outside the traded portfolio. Exclude
CPER from this equity strategy as its original signal showed little forecast
value and early quotes include stale observations.

Use the retained 2010–2025 Yahoo Finance snapshots and a separate download through
2026-11-30, with December 2025 overlap for the data audit. Match US exchange
sessions and require complete positive opens/closes. Check the 2023 seam for
corporate actions and adjustment-factor continuity. Reconcile the 2026 snapshot
to the existing series on their overlap before appending the new dates. Use opens
multiplied by the end-of-day adjustment ratio for total-return accounting. These
retrospective ratios affect outcome measurement. Scores use only close returns
known at the signal date. Daily bars approximate open fills and corporate-action
cash flows. Ignore interest on cash and collateral.

## Forecasts and positions

- After close t calculate raw returns and residual returns over 1, 5, 20 and 60
  sessions. Residuals use market and peer coefficients fit over the previous
  126 sessions, through t−1. Sum daily residuals over each lookback.
- Forecast each stock's 5-session total return from open t+1 to open t+6
  minus the five-stock equal-weight return over that interval. Fit common
  coefficients across five stocks using the latest 756 complete origin dates
  whose exit opens are already known at t. Standardize features from training
  means and standard deviations and clip standardized inputs to ±4. Leave the
  intercept unpenalized. Ridge minimizes mean squared error plus 0.1 times
  the sum of squared standardized slopes.
- The own-history model uses raw and residual stock histories. The linked
  model adds neighbor residual histories, 60-session correlation between own
  and neighbor daily residuals, and its product with the 5-session neighbor
  residual move. Compare with same-feature pooled OLS and a zero forecast.
- Backtest four scores with the same position rule. Compare the linked ridge
  and own-history ridge. Compare the signed 5-session neighbor residual
  signal and the signed 5-session own residual signal.
- Rank scores after close. At the next open hold +25% NAV each in the two
  highest-ranked stocks, −25% each in the two lowest, and zero in the fifth.
  Rebalance every five exchange sessions. Net positions to trade against
  drifted holdings, including at the first entry and final exit. Use fixed
  tie-breaking by ticker, 100% gross and 0% net initial exposure. Let weights
  drift between opens. Compare also with cash and a five-name equal-weight
  buy-and-hold portfolio with the same entry, liquidation and trading costs.

## Evaluation fixed before results

2016–2022 is development replay, 2023–2025 is previously reviewed historical
replay, and January–November 2026 is the separate final test for this extension.
Each evaluation starts flat and the signal, entry and final exit must be
within the evaluation interval. Score the primary schedule starting from the
first eligible origin in each period. Report all four alternative rebalance
offsets to check dependence on the starting day. Keep overlapping offset runs
separate. The forecast model can update with matured earlier outcomes from
the evaluation period using the same fixed rule.

Primary assumed costs are 5 basis points per dollar traded per side, and 100
basis points annualized on marked short notional, accrued by calendar day.
Report per-side cost sensitivities at 0, 2, 5, 10 and 20 bp (borrow stays at
100 bp), and borrow stress at 300 bp with trading cost held at 5 bp. Compute
turnover on drifted positions, and gross results at zero trading and borrow
cost. Compare ridge sensitivity to training length 504 and penalty 0.01 or
1.0, changing one at a time. No choice is selected from the final scores.

Report MSE versus the own model and zero, mean cross-sectional rank IC,
annualized compounded net return, Sharpe at zero cash yield, max drawdown,
annualized dollar turnover relative to NAV and realized SPY beta. Use a
4,000-draw circular block bootstrap of daily net returns at 20 sessions
(seed 20261210) for approximate 95% intervals on annualized arithmetic return.
Use 97.5% paired intervals on annualized net return differences to account
for the two supply-chain comparisons in each evaluation period. A rule is a
candidate for further research if its net return is positive and the paired
interval excludes zero on the positive side in both 2023–2025 and 2026.
The 2026 sample is short, so intervals are approximate and we report every
fixed rule and sensitivity regardless of outcome.
