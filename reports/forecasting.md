# Four-week night demand forecast

23 November – 20 December 2026 · IST · Zippto v1.1

Expect **14,152 delivered night orders** if the launch-period offer and store footprint continue. Projected contribution is **INR -341,162.24** after INR 1,030,400 of store costs. Covering those costs at the projected city mix would require 21,158 orders.

![Weekly delivery forecast](../outputs/forecasting/night_forecast.png)

| City | Orders | Scenario P10–P90 | Contribution (INR) | Break-even orders |
|---|---:|---:|---:|---:|
| Bengaluru | 4,892 | 4,802–5,007 | -15,971.01 | 5,216 |
| Gurugram | 2,476 | 2,423–2,531 | -139,532.73 | 5,403 |
| Hyderabad | 2,340 | 2,285–2,397 | -141,407.36 | 5,188 |
| Mumbai | 4,444 | 4,370–4,516 | -44,251.14 | 5,366 |
| All cities | 14,152 | 13,934–14,411 | -341,162.24 | 21,158 |

## Model selection

Rolling origins used weeks 1–3 through 1–6 to predict subsequent weeks through week 7. The rule with the lowest pooled city-week MAE was selected. Short leads occur more often. Overlapping errors are dependent. Only one origin covers four weeks.

| Model | MAE | RMSE | MAPE |
|---|---:|---:|---:|
| Last week | 36.65 | 47.76 | 3.98% |
| Two-week mean | 37.25 | 47.60 | 4.01% |
| Exponential smoothing | 41.48 | 55.53 | 4.32% |
| Three-week mean | 43.67 | 57.92 | 4.56% |

**Last week** scored a city MAE of 33.25 in the separate week 8 check. It projected 3,567.0 network orders versus 3,538 delivered. This is one holdout week. The final model uses all eight weeks.

## Planning assumptions

Each week repeats the selected level. Daily counts allocate that total using the last four weeks’ weekday shares. There are only 56 nights of service. No annual seasonality, holiday uplift or price response is estimated.

The scenario range uses 10,000 resamples of centered city volumes from the last six weeks, drawing cities together and weeks independently. It excludes structural shifts, serial dependence and model uncertainty. It is an illustrative range, not a calibrated prediction interval.

The margin scenario holds eight-week city contribution before store costs per order constant. It covers 16 enabled stores for 28 nights at INR 2,300 each. Network and city break-even targets use different mixes. The estimates describe unchanged operations. Reforecast after restoring fees or changing coverage.

Review actual orders and contribution weekly before increasing capacity. Open the [interactive chart](../outputs/forecasting/forecast.html) locally after downloading it.
