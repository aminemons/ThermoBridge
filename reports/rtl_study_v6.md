# ThermoBridge v6 readout study

18 December 2026 · RTL-in-the-loop simulation

## Abstract

Individual calibration and automatic reference selection together raised the number of passing cases from 18 to 29 out of 40 at 0.18 V and from 6 to 12 at 0.15 V. The combined design (C4) recovered the low-resistance startup at both supplies and kept every baseline pass. The remaining 11 failures at 0.18 V all involved delayed sensing. We recommend carrying C4 into controller studies. Neither supply meets the full robustness target.

## What the comparison tested

The same SystemVerilog controller drove an averaged-PWM thermal RC model in all four arms. C1 and C2 used 800× gain and an 8.6 mV reference. C3 and C4 selected a setting before enabling drive. C1 and C3 used nominal calibration. C2 and C4 used a separate two-point fit for each simulated device. Table 1 counts a pass only when all four limits were met.

Table 1. Joint passes and failed gates by supply and arm. Each row covers 40 trials. A trial can fail several gates. The last column weights the 20 profiles equally.

| Supply | Arm | Passes | RMSE fails | Peak fails | Faults¹ | Dwell fails | Profile rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.15 V | C1 | 6 | 34 | 6 | 1 | 19 | 10% |
| 0.15 V | C2 | 11 | 29 | 0 | 1 | 1 | 15% |
| 0.15 V | C3 | 6 | 34 | 7 | 0 | 19 | 10% |
| 0.15 V | C4 | 12 | 28 | 0 | 0 | 0 | 20% |
| 0.18 V | C1 | 18 | 22 | 6 | 1 | 20 | 50% |
| 0.18 V | C2 | 28 | 12 | 5 | 1 | 6 | 80% |
| 0.18 V | C3 | 18 | 22 | 7 | 0 | 20 | 50% |
| 0.18 V | C4 | 29 | 11 | 5 | 0 | 5 | 85% |

¹ Trials with any latched fault during warm-up or hold. Hold root-mean-square error (RMSE) had to stay at or below 2 °C and maximum positive error at or below 5 °C. Settling required 10 consecutive post-step samples within ±2 °C before cooldown.

## Why clearing the fault was insufficient

With heater resistance 10% below nominal, both fixed arms produced code zero and shut off at the first sample. Switching to 8.0 mV gave an initial code of 958. At 0.18 V the nominal fit in C3 then underestimated temperature enough to cause 38.68 °C of overshoot. With the individual fit, C4 overshot by 2.89 °C and achieved 1.77 °C RMSE. At 0.15 V C4 passed narrowly at 1.98 °C RMSE.

At 10% above nominal resistance, C4 kept 8.6 mV. Calibration reduced RMSE from 29.16 to 1.80 °C at 0.18 V. At 0.15 V the residual error of 2.47 °C still exceeded the limit.

<!-- page -->

## Which profiles recovered?

![Joint passes by profile, supply and readout arm](rtl_study_v6_figure.svg)

Figure 1. Each cell gives passes divided by trials. Blue marks complete success and orange marks zero passes. The same seeds appear across each row. TCR denotes temperature coefficient of resistance. The five repeats in each noisy profile sample readout noise, so the counts do not estimate production yield.

## Remaining errors

At 0.18 V the combined design passed 17 of 20 profiles. The isolated two-sample delay (E17) reached 2.061 °C RMSE with 4.604 °C overshoot. Combined A (E18, two samples) missed the RMSE limit in all five runs. Combined C (E20, three samples) missed RMSE, overshoot and dwell in all five, with 5.11 to 5.22 °C overshoot. Those combined cases also vary the plant and sensor, so this comparison cannot assign all failures to latency.

At 0.15 V C4 met the fault, overshoot and dwell limits across the matrix. The 28 remaining failures all came from hold RMSE. Controller tuning should distinguish transient tracking error from limits on available heater power.

<!-- page -->

## Paired effects and cost

Table 2. Each contrast uses all 40 matched cycles per supply. Wins and losses refer to the first arm relative to the second. Changes are means of paired differences. Heater energy includes measurement pulses and excludes divider energy.

| Supply | Contrast | Wins | Losses | RMSE change (°C) | Heater change (µJ) |
| --- | --- | --- | --- | --- | --- |
| 0.15 V | C2 − C1 | 5 | 0 | −7.538 | +1.219 |
| 0.15 V | C4 − C3 | 6 | 0 | −8.340 | +0.807 |
| 0.15 V | C3 − C1 | 0 | 0 | −0.009 | +0.824 |
| 0.15 V | C4 − C2 | 1 | 0 | −0.812 | +0.412 |
| 0.18 V | C2 − C1 | 10 | 0 | −7.625 | +1.244 |
| 0.18 V | C4 − C3 | 11 | 0 | −8.475 | +0.806 |
| 0.18 V | C3 − C1 | 0 | 0 | +0.033 | +0.861 |
| 0.18 V | C4 − C2 | 1 | 0 | −0.817 | +0.424 |

Table 2 shows that calibration accounted for most recoveries. The interaction in pass rate was +2.5 percentage points at each supply. The added pass came from E08. Its fixed-arm shutdown consumed zero heater energy, so energy increases include restored operation. C4 added 1.63 µJ per cycle at 0.15 V and 1.67 µJ at 0.18 V relative to C1.

## Measurement model and limits

Each setting used 16 conversions at 45 and 70 °C. A clipped conversion, non-increasing means or register overflow rejected the fit. The 12-bit ADC used a 1.8 V reference and 18 mV divider excitation. Programmable arms scanned gains of 400, 600 and 800 with references of 8.0, 8.4 and 8.6 mV. All 16 ambient codes had to lie within 128 to 1536. The selector preferred higher gain, then the mean nearest 832, then the lower reference. It locked the setting for the cycle.

Every programmable start selected 800×. Per supply, 33 cases selected 8.6 mV, six selected 8.4 mV and one selected 8.0 mV. No start was inhibited. The independent startup divider pulses took 153 to 171 ms and averaged 0.297 µJ per scan. The simulation held ambient temperature constant during probing. It excludes amplifier power, factory energy, switch settling and device drift. The result supports testing a simpler reference-only circuit before committing to a programmable amplifier.

## Reproduction and next step

The [frozen protocol](https://github.com/aminemons/ThermoBridge/blob/53212507392f834679f63d5a03c2e412a888b230/configs/rtl_study_v6.json) uses 54 and 64 °C targets, 106/53/79 ms warm-up, hold and cooldown, 1 ms steps and 32 clocks per update. Q14 PI values stayed at 1638 and 32 per sample. Python 3.12, cocotb 2.1.0 and Icarus 12.0 ran the [controller and bridge](https://github.com/aminemons/ThermoBridge/tree/53212507392f834679f63d5a03c2e412a888b230). The schedule and seeds differ from v5.

A clean repeat reproduced all 320 traces and startup records byte for byte. Run make verify-readout to replay the ADC and thermal samples and recompute the gates. The [trial table](https://github.com/aminemons/ThermoBridge/blob/codex/v6-readout/reports/rtl_study_v6.csv) and [raw archive](https://github.com/aminemons/ThermoBridge/blob/codex/v6-readout/reports/rtl_study_v6_raw.zip) retain all failures.

For v7, tune PI on separate development cases, then test fresh matched delay conditions. Reserve a predictor for persistent delay failures. These results concern a behavioral front end and simulated heater only.
