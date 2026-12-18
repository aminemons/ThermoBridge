# ThermoBridge v7 robust PI tuning

18 December 2026 · RTL-in-the-loop simulation

## Abstract

A single gain pair recovered six of eleven failed cases at 0.18 V and one of 27 at 0.15 V. It retained every baseline pass and introduced no faults. All five remaining 0.18 V failures came from one three-sample delay profile. They passed with one sample of delay. The tuned pair meets the selection rule for the next study. Neither supply passed the entire matrix.

## How the gains were selected

The search kept the C4 front end, individual 45 and 70 °C calibration, feedforward lookup table, anti-windup and PWM limits fixed. The baseline used proportional gain 1638 and integral gain 32 per sample in Q14. The winner used 1152 and 48, equivalent to 0.0703125 and 0.0029296875 per sample. Only the two register values changed between arms.

We evaluated 132 pairs with the integer controller model across 12 development profiles and both supplies. The 3,168 simulations used 52 to 62 °C or 56 to 66 °C steps. Ranking minimized faults, failed trials, worst normalized error, mean hold RMSE and then gain values in that order. Normalized error was the larger of RMSE divided by 2 °C and overshoot divided by 5 °C. The winner passed 14/24 development trials versus 10/24 for the baseline. The selection was locked before RTL evaluation.

![Training pass counts and matched RTL tracking error](rtl_study_v7_figure.svg)

Figure 1. Panel a shows the number of development passes at each Q14 setting. The orange square marks the selected pair. Panel b compares 40 primary cases per supply. Points below the dashed diagonal have lower tuned error. Dotted lines mark the 2 °C threshold. Points can overlap. The fixed cases do not support population confidence intervals.

## Evaluation contract

The 53 to 63 °C schedule used new seeds on 20 known profiles. Five noisy profiles each contributed five trials. The other 15 contributed one each. Each run used 106 ms warm-up, 53 ms hold and 79 ms cooldown, with 32 RTL clocks per 1 ms model update. The four gates required hold RMSE at most 2 °C, overshoot at most 5 °C, zero powered fault intervals and ten consecutive post-step samples within ±2 °C. All failures count.

<!-- page -->

## Paired RTL results

Table 1. Each row covers 40 primary cases. The last three columns give mean hold RMSE, worst positive hold error and mean heater energy over the full cycle. Energy includes measurement pulses and excludes the separate divider.

| Supply | Controller | Passes | Mean RMSE (°C) | Peak (°C) | Energy (µJ) |
| --- | --- | --- | --- | --- | --- |
| 0.15 V | Baseline | 13/40 | 2.164 | 1.377 | 14.299 |
| 0.15 V | Tuned | 14/40 | 2.089 | 1.459 | 14.432 |
| 0.18 V | Baseline | 29/40 | 1.911 | 5.376 | 14.771 |
| 0.18 V | Tuned | 35/40 | 1.876 | 4.818 | 14.744 |

Table 1 shows the larger improvement at 0.18 V. The tuned controller recovered the isolated two-sample delay case E17 and all five seeds of combined profile E18. The worst E18 error was 1.994 °C, leaving just 0.006 °C of margin. At 0.15 V the only recovery was E10, the low temperature-coefficient case. Every tuned failure at either voltage missed only the hold RMSE limit.

## What the delay controls show

Each delayed case was repeated with one sample of latency. These 44 extra runs used the same device parameters, calibration observations, range decision and noise seed as their primary counterpart. They are excluded from Table 1.

Table 2. Tuned passes at the original delay and at one sample. Each profile has the same denominator in both columns at a given voltage.

| Profile | Delay (ms) | 0.15 V original | 0.15 V short | 0.18 V original | 0.18 V short |
| --- | --- | --- | --- | --- | --- |
| E17 | 2 | 0/1 | 0/1 | 1/1 | 1/1 |
| E18 | 2 | 0/5 | 0/5 | 5/5 | 5/5 |
| E20 | 3 | 0/5 | 0/5 | 0/5 | 5/5 |

In Table 2, the five E20 runs at 0.18 V moved from 2.316–2.341 °C RMSE to 1.830–1.875 °C. The result supports testing shorter readout latency or a predictor under the same delay. It does not establish that prediction will work. At 0.15 V, check the heater power limit and step response separately before choosing a controller change.

## Evidence and limits

Source 17b1fee ran Python 3.12, cocotb 2.1.0 and Icarus Verilog 12.0. The audit replayed 32,436 accepted controller updates across 204 RTL traces and checked ADC codes, temperatures, duty, energy and all gates. Run make verify-pi from the repository root. The protocol and selection are in configs/rtl_study_v7.json and configs/rtl_pi_v7.json. The reports directory contains rtl_pi_v7_training.json and the rtl_study_v7 CSV, JSON and raw ZIP.

The RC plant and front end are behavioral models. The trials measure simulated performance on a finite grid. The release operating point and RTL remain unchanged.
