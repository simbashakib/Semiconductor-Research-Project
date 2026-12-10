# Semiconductor Supply-Chain Alpha

**Research report · 10 December 2026**

The selected semiconductor equities moved together even after adjustment for SPY.
The rolling historical mean had lower forecast error than every linear
regression in both periods at both training lengths. In the main Entegris-to-TSMC test, adding Entegris's return history raised
next-session mean squared error by **0.93% in 2016–2022** and **2.18% in 2023–2025**
relative to the baseline. Adding rolling relationship features brought the
increases to **1.66%** and **2.99%**. No specification passed the advancement rule
for trading research.

## Economic question

Supplier news can reveal tight input supply or changes in demand. Customer news
can reveal changes in future orders before the consequences are clear for
suppliers. Both companies can also respond together to sector-wide news. This
study tests whether related-company returns contain information after controlling
for the forecast target's own return, the broad market and a semiconductor peer
basket. Return predictability would be consistent with several explanations,
including delayed information transmission.

I test both directions because news may reach either side first. Cohen and
Frazzini studied returns of firms with disclosed major customers. Menzly and
Ozbas found evidence of prediction across linked industries. This study tests
selected company pairs using daily returns and more recent periods.
[Cohen and Frazzini (2008)](https://doi.org/10.1111/j.1540-6261.2008.01379.x).
[Menzly and Ozbas (2010)](https://doi.org/10.1111/j.1540-6261.2010.01578.x).

| Economic link | Basis for inclusion |
| --- | --- |
| Entegris–TSMC | TSMC's list of major worldwide chemical and gas suppliers includes Entegris. The list establishes industry relevance. TSMC's own purchases from Entegris are unverified. [TSMC 2018 annual report](https://investor.tsmc.com/static/annualReports/2018/english/ebook/files/basic-html/page80.html) |
| ASML–TSMC | TSMC announced it would take delivery of an ASML EUV tool in 2010 and reported putting an NXE:3400 into production in 2017. [2010 announcement](https://pr.tsmc.com/english/news/1604) · [2017 earnings transcript](https://investor.tsmc.com/japanese/encrypt/files/encrypt_file/english/2017/Q3/TSMC%203Q17%20transcript.pdf#page=5) |
| TSMC–NVIDIA | NVIDIA names TSMC in its manufacturing disclosures. [NVIDIA FY2022 Form 10-K](https://www.sec.gov/Archives/edgar/data/1045810/000104581022000036/nvda-20220130.htm) |
| Micron–NVIDIA | NVIDIA names Micron among its memory suppliers. [NVIDIA FY2022 Form 10-K](https://www.sec.gov/Archives/edgar/data/1045810/000104581022000036/nvda-20220130.htm) |
| Copper → semiconductor basket | CPER provides a traded proxy for copper futures exposure. Roll, fund and liquidity effects can separate it from spot copper and from prices fabs pay for inputs. [CPER FY2024 Form 10-K](https://www.sec.gov/Archives/edgar/data/1479247/000141057825000235/usci-20241231x10k.htm) |

The links are fixed retrospectively. The models use price histories, and the
filings only guide pair selection. The extent and timing of the underlying
commercial exposures are unknown for parts of the sample.

## Data and analysis

Ten US-listed instruments span NVIDIA, AMD, Broadcom, TSMC, Micron, Intel,
ASML, Entegris, SPY and CPER. Yahoo Finance supplied daily adjusted closes and
the accompanying market and action fields. The retained panel has **4,024
exchange sessions**. Nine instruments have complete coverage, with CPER
observations starting on 15 November 2011. The [audit](data_audit.csv)
records coverage, missing values and reported zero-volume quotes. AMD has
one zero-volume observation on 2 January 2015. Its price is retained in the
equity and peer series. The executed notebook records the exact local
snapshot hashes. The published 2023 seam has adjacent observations and an
adjustment-factor check. Refreshed captures also require overlapping quotes
to verify the price basis. The AVGO series includes
predecessor Avago before its 2016 acquisition of Broadcom.
[Broadcom FY2016 Form 10-K](https://www.sec.gov/Archives/edgar/data/1649345/000164934516000016/avgo-10302016x10k.htm).

The outcome is a compounded 1-, 5-, 20- or 60-session close-to-close return.
Explanatory variables are trailing returns over the same four lookbacks,
available at the US session close. The baseline includes own returns, SPY, and
where applicable an equal-weight peer basket that excludes the source and target.
An intercept-only rolling mean provides a simpler benchmark. The second model
adds linked returns. The third adds the 60-session SPY-adjusted correlation and
its interaction with 20-session relative performance. For the sector target,
compound the daily equal-weight return of the seven original semiconductor
equities.

At each origin, refit on the latest 504 jointly usable rows with outcomes known
by the close. Both the prediction origin and outcome end stay within the
assigned evaluation period. The date mask is evaluated after constructing the
target on the exchange calendar. The same observations and training rule are
used for all models in a comparison. Refit on 252 rows as a sensitivity.
The 2016–2022 period is development evaluation. The same design runs on the
previously reserved 2023–2025 sample. Forecasts in the final period may use
earlier final-period outcomes once observed, under the fixed refitting rule.

The primary metric is percent reduction in MSE relative to the comparator.
Using paired squared-error differences, we estimate approximate HAC intervals
in squared decimal-return units with Bartlett weights and a bandwidth of
max(20, 2h−1) sessions for horizon h. The scorer verifies consecutive origins
and exact target dates against the exchange calendar.
This addresses serial dependence, including overlapping outcomes. We also
double the bandwidth and calculate errors on a deterministic nonoverlapping
subsample. One-sided tests use Holm correction across 108 comparisons per
period and window length. The inference compares forecasting rules estimated
on fixed rolling samples. The short final period limits precision, especially
at 60 sessions, with only about 12 nonoverlapping forecasts per comparison.
[Giacomini and White (2006)](https://doi.org/10.1111/j.1468-0262.2006.00718.x).

## Results

| Equity co-movement | 2010–2015 | 2016–2022 |
| --- | ---: | ---: |
| Mean same-session correlation across 21 pairs | 0.447 | 0.577 |
| After fitting each return on SPY within the period | 0.162 | 0.267 |

The same-day result describes shared variation. The higher later correlation can
reflect common sector exposure or changing relationships. The pilot found a
same-day ENTG–TSM correlation of about 0.56 and an SPY-adjusted correlation of
about 0.24. Its raw one-session associations were about −0.09 for ENTG → TSM
and −0.06 in reverse. An in-sample controlled regression raised R² from
0.016866 to 0.016908 when ENTG was added. The forecast test below evaluates
whether this translates into lower error on later observations.
[Pilot notebook](../notebooks/02_upstream_relationships.ipynb).

| 504-row fit, MSE improvement | 2016–2022 | 2023–2025 |
| --- | ---: | ---: |
| ENTG → TSM, 1 session, linked history vs baseline | −0.93% | −2.18% |
| ENTG → TSM, 1 session, rolling relationship model vs baseline | −1.66% | −2.99% |
| Median gain across 36 cases, linked history vs baseline | −3.63% | −4.56% |
| Median gain across 36 cases, rolling relationship model vs baseline | −8.66% | −7.71% |
| Cases beating baseline, rolling relationship model | 0/36 | 1/36 |

Positive values favor the augmented model. The main test uses 1,761 development
and 751 final forecasts. At 252 training rows, the main development result also
deteriorates. No comparison clears the one-sided Holm-adjusted 5% threshold
under either training length or HAC bandwidth. The most favorable final-period relative gain
was NVDA → TSM at 60 sessions with 252 training rows. Adding NVDA and the relationship features reduced error
by 26.24% against the OLS baseline while remaining 79.53% above the rolling
mean. The wider-bandwidth Holm p-value was 0.126.
The chosen links offer too few independent examples to generalize across
manufacturers, designers and equipment firms.

**Copper.** In the base sample, adding CPER history increases development MSE
at all four horizons. It lowers final-period MSE by 0.28% at five sessions,
while still trailing the historical-mean forecast by 4.17% at that horizon.
The rolling relationship model worsens error at all final-period horizons.
The audit found 329 development quotes with zero reported volume. In two
cases, the quoted price fell sharply on a zero-volume day and rebounded by
more than 45% the following session. The original comparison retains those
quotes and is sensitive to their quality. The descriptive sensitivity uses
history from 2019, when reported volume is consistently positive, and still
shows no improvement over the historical mean for either CPER model at any
horizon in the final period. The 19.31% CPER fall on 30 July 2025 occurred
alongside the tariff-driven COMEX selloff. This evidence applies to the CPER
proxy and selected equity basket. [Tariff announcement](https://www.whitehouse.gov/fact-sheets/2025/07/fact-sheet-president-donald-j-trump-takes-action-to-address-the-threat-to-national-security-from-imports-of-copper/) · [COMEX market report](https://think.ing.com/articles/comex-copper-plunges-as-trumps-tariff-exclude-refined-metal-a).

See [all forecast scores](forecast_scores.csv) for the 432 reported comparisons,
including window and overlap sensitivities. The
[executed notebook](../notebooks/03_forecast_validation.ipynb) presents the
pair-by-horizon comparison and reproduces the main results.

## Decision

None of the close-to-close models met the threshold for advancement. The rule
required gains over both the baseline and historical mean, corrected significance
in both periods, and a positive baseline comparison under the shorter training
window. The [separate trading experiment](trading_findings.md) is an exploratory
follow-up with a next-open target and explicit execution and cost assumptions.
[Novy-Marx and Velikov (2016)](https://www.nber.org/papers/w20721).

The conclusion concerns a small, retrospectively chosen universe and linear
signals formed from historical returns. Yahoo adjustment and revision histories
are not independently reconstructed. US-listed foreign issuers can reflect
news from markets with different hours. The peer basket is an imperfect proxy
for sector risk. The study leaves open event-timed signals, other material
prices and broader samples of linked firms.
