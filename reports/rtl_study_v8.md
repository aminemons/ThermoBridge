# ThermoBridge v8 delay compensation

18 December 2026 · RTL-in-the-loop simulation

## Abstract

At 0.18 V, a bounded predictor recovered all six failed cases in the matched v7 baseline. It passed all 40 primary cases with no new faults. At 0.15 V, both controllers passed 13 of 40. The predictor meets the study criteria for further integration testing. This result covers a finite simulation matrix with known latency and a behavioral front end.

## What changed

The controller still uses C4 per-device calibration, automatic startup range selection and the v7 Q14 gains of 1152 and 48 per sample. The experimental RTL adjusts only the PI error input. Telemetry, overtemperature protection and rail detection still use the measured signal. No gains or thresholds were fitted to these runs.

For a known delay of two or three samples, the predictor estimates the temperature one sample before the current update. It extends the last measured slope and corrects for intervening duty changes. The most recent command is too late to affect that target. Figure 1 shows the result on the first three-sample seed.

![Delayed and compensated closed-loop response](rtl_study_v8_figure.svg)

Figure 1. E20, seed 35200 at 0.18 V. Panel a shows simulated plant temperature and the commanded step. Panel b shows RTL duty. Delayed PI and predicted PI both have three samples of latency. The one-sample reference uses ordinary PI. The plot shows the last 6 ms before the step and the rest of hold.

For this case, prediction cut peak overshoot from 4.44 to 0.78 °C and reduced hold RMSE from 2.31 to 1.89 °C. The first qualifying ten-sample settling window began 4 ms after the step, compared with 11 ms for delayed PI.

<!-- page -->

## Matched results

Table 1. Each row covers 40 primary cases. RMSE is the mean of per-trial hold errors. Peak is the largest positive hold error. Heater energy is the cycle mean including measurement pulses and excluding divider energy.

| Supply | Controller | Passes | RMSE (°C) | Peak (°C) | Energy (µJ) |
| --- | --- | --- | --- | --- | --- |
| 0.15 V | V7 baseline | 13/40 | 2.119 | 1.444 | 14.640 |
| 0.15 V | Predictor | 13/40 | 2.093 | 1.444 | 14.675 |
| 0.18 V | V7 baseline | 34/40 | 1.873 | 4.546 | 14.972 |
| 0.18 V | Predictor | 40/40 | 1.787 | 2.234 | 14.971 |

Table 1 compares both controllers on the same fresh seeds and 53.5 to 63.5 °C schedule. The v7 study used a different schedule. Each supply covered 20 profiles, with five noise seeds for each of five profiles. The 44 extra one-sample runs were excluded from the primary denominator. Repeated seeds do not establish production yield.

At 0.18 V, one E18 and all five E20 trials changed from fail to pass. The worst predictor RMSE was 1.942 °C, just 0.058 °C inside the gate. At 0.15 V all 27 failures missed only RMSE. Shortening the delay to one sample recovered none of the 11 delayed cases at this supply. A heating-rate study is warranted.

## Implementation and verification

For delay d, multiply the measured Q6 increment by d minus one. Add the differences between each intervening Q8 duty and the duty that produced the measured increment. The assumed coefficient is one Q6 count per Q8 count. Limit the correction to ±6 °C and saturate the sum to signed 16 bits. The shift-add circuit bypasses one-sample feedback and primes for three accepted updates. The control bridge models configuration commits as zero elapsed plant time.

Each cycle used 106/53/79 ms warm-up, hold and cooldown, with 32 RTL clocks per 1 ms step. Passing required RMSE at most 2 °C, overshoot at most 5 °C, zero powered fault intervals and ten consecutive post-step samples within ±2 °C.

Python 3.12, cocotb 2.1.0 and Icarus 12.0 ran 204 trials at source bbeb61e. A clean repeat reproduced all traces and startup records byte for byte. The audit checked 32,436 accepted updates and all 80 one-sample bypass pairs. Separate tests covered 3,000 randomized vectors, rail inputs, stale samples and overtemperature. Run make verify-predictor against the rtl_study_v8 CSV, JSON and raw ZIP in reports.

## Hardware cost and next decision

Yosys 0.70 reported 9,219 generic cells for the original core and 9,843 for the three-sample variant, including one scope metadata entry. Both checks passed with lookup tables expanded into registers. The roughly 6.8% increase is a generic synthesis estimate. Verify delay uncertainty, SKY130A timing, area and power before changing the released core.
