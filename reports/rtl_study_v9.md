# ThermoBridge v9 predictor robustness

30 December 2026 · RTL-in-the-loop simulation

## Decision

Keep the predictor experimental. It passed 250 of 342 primary cases (73.1%), below the frozen 95% requirement of 325 passes. Ordinary PI passed 131. Prediction recovered 154 misses but lost 35 previous passes. Both correctly configured nominal cases passed at 180 mV. No powered faults occurred in any of the 912 runs.

The main weakness is a one-sample error between two and three samples of delay. With the correct setting, the predictor passed 112 of 114 cases. With two samples of actual delay and three programmed, it passed only 3 of 57. Figure 1 compares these settings on the same nominal plant.

![Pass counts and nominal step response](rtl_study_v9_figure.svg)

Figure 1. Panel a pools 19 profiles at 171, 180 and 189 mV per timing condition. Vary denotes the repeating jitter sequence. Panel b shows E01 at 180 mV with two samples of delay. The gray line is the target. Labels give actual and programmed age in samples.

At the nominal step in panel b, correctly configured prediction reduced hold RMSE from 1.940 to 1.743 °C. With three programmed, RMSE rose to 2.238 °C. The correction reached its limit 13 times over the cycle and the loop never stayed within ±2 °C for ten consecutive post-step samples.

## Next experiment

Verify the age of each conversion at the controller interface. Compare a predictor that uses observed age with a conservative fixed setting and an explicit fallback for invalid age. Freeze fresh cases before tuning. Defer selecting a predictor for physical integration until the tracking gate passes.

<!-- page -->

## Supply and timing sensitivity

Table 1. Pass counts per 114 pairs. Recovered and lost refer to changes from ordinary PI to prediction. The last two columns show the worst predictor RMSE and positive overshoot across each supply. The 150 mV row is diagnostic.

| Supply | PI | Predictor | Recovered | Lost | RMSE (°C) | Peak (°C) |
| --- | --- | --- | --- | --- | --- | --- |
| 171 mV | 53 | 92 | 54 | 15 | 3.259 | 4.812 |
| 180 mV | 47 | 84 | 51 | 14 | 2.767 | 5.840 |
| 189 mV | 31 | 74 | 49 | 6 | 4.140 | 7.249 |
| 150 mV | 7 | 17 | 13 | 3 | 3.440 | 5.040 |

Table 1 shows why a larger supply alone cannot qualify this loop. At 189 mV, E16 with noisy sensing produced the largest RMSE with two samples programmed as three. E06 with low heat capacity produced the largest overshoot with three programmed as two. Mean primary cycle heater energy changed from 16.089 to 16.122 µJ. This excludes the divider and amplifier.

Table 2. Predictor passes out of 19 per cell. The last column sums the three primary supplies. Age is measured in 1 ms intervals.

| Actual age | Programmed | 171 mV | 180 mV | 189 mV | Total |
| --- | --- | --- | --- | --- | --- |
| 2 | 2 | 19 | 19 | 19 | 57 |
| 3 | 3 | 18 | 19 | 18 | 55 |
| 1 | 2 | 18 | 19 | 19 | 56 |
| 2 | 3 | 3 | 0 | 0 | 3 |
| 3 | 2 | 16 | 9 | 2 | 27 |
| Varying | 2 | 18 | 18 | 16 | 52 |

The two matched misses in Table 2 were E20 at 171 mV (2.009 °C RMSE) and E06 at 189 mV (5.013 °C overshoot). Across 92 primary misses, 86 exceeded RMSE, 21 exceeded overshoot and 53 missed settling. These counts overlap.

## Heating at 150 mV

A calculated reference starts exactly at 53.5 °C, assumes zero earlier error, applies full duty after the step and clips at the target. It sums 27 squared post-step errors and divides by all 53 hold samples before taking the square root. Even this reference exceeds 2 °C in 14 of 19 profiles, including nominal at 2.032 °C. These profiles account for 83 of 97 predictor misses.

Heating rate is a constraint under the stated starting condition. Actual trajectories can enter the step warmer. E10 with matched two-sample delay passed at 1.992 °C despite a reference of 2.011 °C. The reference therefore cannot rule out better tracking with preheating.

<!-- page -->

## What the study tested

The [protocol](../configs/rtl_study_v9.json) was frozen at 8611c6a before evaluation. The matrix crosses 19 plant and sensor profiles, six timing conditions, four heater supplies and two controllers. Both arms use C4 calibration, the same feedforward table and Q14 gains of 1152 and 48 per sample. Only the predictor arm changes the PI error input. The v8 RTL limits the correction to ±6 °C. Telemetry and protection use the raw calibrated measurement.

The profiles reuse v8 operating conditions. E17 duplicates E01 once timing becomes an independent factor, so it is omitted. Ambient spans 20 to 45 °C. The profiles include ±20% changes in thermal resistance, heat capacity and temperature coefficient of resistance, ±10% heater resistance, ±2% gain error, ±3 mV offset, up to 1 mV RMS noise and three combined cases. These selected stresses have no assigned probabilities. Each profile has one fresh seed shared across the sweep. Repeated baseline traces count once per paired comparison.

The behavioral 12-bit ADC samples an 18 mV divider. Each device uses 16 readings per setting at each of 45 and 70 °C. A separate ambient probe selects among gains of 400, 600 and 800 and references of 8.0, 8.4 and 8.6 mV. Calibration and startup retain fixed buffering. During control the varying case repeats ages 2, 2, 3, 2, 1, 2, 3, 3, 2, 1, 1, 2, 2. A repeated conversion retains its original noise. Some conversions are skipped. The predictor receives no age signal.

Each accelerated 32-clock update represents 1 ms of the fitted RC plant. After 106 warmup intervals, the 53-interval hold steps from 53.5 to 63.5 °C at index 132. Cooldown lasts 79 intervals. Each passing case requires hold RMSE at most 2 °C, overshoot at most 5 °C, ten consecutive post-step samples within ±2 °C and zero powered faults.

## Evidence and scope

The [trial table](rtl_study_v9.csv) and [summary](rtl_study_v9.json) derive from the [raw archive](rtl_study_v9_raw.zip). The [reproduction guide](../docs/REPRODUCE.md#v9-predictor-robustness) covers simulation, audit and plotting. Simulations use source 3c44553. This study models averaged PWM power, a compact thermal plant and behavioral sensing. It does not establish timing closure, area, physical safety or silicon performance.

Icarus 12.0, cocotb 2.1.0 and Python 3.12.3 ran the matrix. Replay checked startup, ADC codes, plant temperatures, power, fixed-point duties, feedback and gates. A second checkout at 0e9868d reproduced all 24 E01 and E20 traces at 180 mV byte for byte and matched predictor feedback. Both programmed settings passed directed RTL tests of the correction limits, ADC rails, overtemperature, stale samples, PWM inhibition, rejected clears and recovery after three fresh samples.
