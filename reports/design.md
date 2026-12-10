# Forecast design fixed before evaluation

Recorded 10 December 2026 before fitting these specifications or retrieving the
2023–2025 prices. The earlier 2010–2022 descriptive and in-sample work informed
the design. This is a retrospective historical test of a fixed pipeline.

| Question | Fixed comparison |
| --- | --- |
| Common movement | Original seven equity returns, before and after SPY adjustment, 2010–2015 and 2016–2022 |
| Cross-firm predictability | ENTG–TSM, ASML–TSM, TSM–NVDA and MU–NVDA, each direction |
| Copper exposure | CPER → equal-weight basket of the original seven, rebalanced daily |
| Changing relationships | Add a 60-session rolling market-adjusted correlation and its interaction with 20-session relative performance |

The main case is ENTG → TSM at one session. Report every case at 1, 5, 20 and
60 sessions. Treat cross-role differences as descriptive given the small,
purposively selected set of links. Use US listings in USD and the NYSE session
index. Use Yahoo adjusted closes, retain the vendor download locally, and keep
missing quotes as missing. CPER is a futures fund proxy with roll and fund
effects. It does not directly measure fabrication input prices.

At each decision after session t closes, compute trailing compounded returns
over 1, 5, 20 and 60 completed sessions. The target is the compounded return
from close t through close t+h. Compare a historical-mean benchmark and these
three nested OLS specifications:

1. **Baseline** uses the target, SPY and an equal-weight peer basket (excluding
   target and signal) at each lookback. For the copper-to-basket case, target
   history already captures the basket, so omit the separate peer term.
2. **Signal** adds the linked instrument's histories at the same lookbacks.
3. **Relationship** adds SPY partial correlation over the last 60 daily
   observations and its product with the signal-minus-target 20-session return.

Use the latest 504 eligible training rows for every daily refit, with known
outcomes ending on or before the origin. Fit every model on identical rows.
Evaluate 2016–2022 development and 2023–2025 final forecasts with both origin
and outcome end inside the same evaluation period. The final pipeline may
refit on final-period outcomes as they become observable, with fixed rules.
Use a 252-row window as a prespecified sensitivity, with no model selection.

Score equal dates using mean squared error (MSE) and relative MSE improvement
against the comparator. Compare signal vs baseline, relationship vs signal, and
relationship vs baseline. Report approximate 95% Newey–West loss-difference
intervals and one-sided tests for the fixed-window forecasting rules. Use
Bartlett lag max(20, 2h−1) to allow for overlapping outcomes and persistence.
Apply Holm correction across all 108 comparisons separately in each period.
Check robustness with twice the bandwidth and a deterministic nonoverlapping
origin subsample. Long-horizon intervals have limited precision in three years.

A candidate advances toward a trading study only if it improves on the
baseline and historical mean in development and final evaluation, clears the
Holm-adjusted 5% threshold against the baseline in both periods, and has
positive improvement at 252 rows in both periods. Only then study a target
starting at the next executable entry, portfolio exposures and trading costs
on a separate validation period. The current forecasts include the overnight
return, so the statistical test cannot be interpreted as simulated P&L.
