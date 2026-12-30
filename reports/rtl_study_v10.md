# ThermoBridge v10 age-aware prediction

30 December 2026 · RTL-in-the-loop simulation

## Decision

Keep the age-aware predictor experimental. It passed 301 of 342 primary comparisons (88.0%). The frozen 95% gate requires 325 passes. Against the fixed two-sample predictor, v10 recovered 51 cases without losing a primary pass. All three nominal stable-delay cases passed at 180 mV. Neither controller raised a powered fault in the 912 simulated trials.

V10 uses a conversion age supplied by the ADC interface. With stable tags it passed 169 of 171 primary cases. When tags disappeared for three samples at the step, retaining the last qualified age preserved the entire temperature and duty trace. Without tags from startup, v10 stayed at the fixed two-sample setting even when conversions were three samples old.

![Paired pass counts and temperature with and without age history](rtl_study_v10_figure.svg)

Figure 1. Panel a pools 19 profiles at 171, 180 and 189 mV per timing condition. Panel b shows nominal E01 at 189 mV with a three-sample delay. The gray step is the target. Shading marks the three missing tags in the brief-loss trial. The other trace has no tags throughout.

In Figure 1b, retaining the known delay reduced hold RMSE from 2.123 to 1.751 °C and overshoot from 5.189 to 2.822 °C compared with receiving no tags. The experiment assumes that the delay remains constant during the interruption.

## What to test next

Prioritize sustained tag loss and varying delay. Test a timestamp or sequence counter at acquisition, then compare a conservative fallback with the current two-sample estimate. Include plausible but incorrect tags and changes in actual age during a dropout. The current selector cannot detect a consistently wrong tag.

<!-- page -->

## Where the failures occurred

Table 1. Passes per 114 paired trials. The last two columns give the worst v10 hold RMSE and overshoot. The 150 mV row is diagnostic and excluded from the primary tracking gate.

| Supply | Fixed two | Age-aware | Recovered | Lost | RMSE (°C) | Peak (°C) |
| --- | --- | --- | --- | --- | --- | --- |
| 171 mV | 103 | 110 | 7 | 0 | 2.269 | 4.788 |
| 180 mV | 88 | 104 | 16 | 0 | 2.442 | 5.840 |
| 189 mV | 59 | 87 | 28 | 0 | 2.640 | 7.249 |
| 150 mV | 18 | 22 | 6 | 2 | 2.456 | 2.597 |

Table 1 shows the largest recovery at 189 mV. The same supply produced the largest residual errors. Without tags, the hot-ambient E03 profile produced the worst RMSE and low heat capacity E06 produced the worst overshoot. Mean primary RMSE fell from 1.953 to 1.859 °C. Mean heater energy rose from 16.042 to 16.057 µJ per cycle, excluding sensing and digital logic.

Table 2. Primary passes per timing condition. Each supply column gives v10 passes out of 19. The last two columns pool 57 pairs. Both loss conditions have a true delay of three samples.

| Timing | 171 mV | 180 mV | 189 mV | Fixed two | Age-aware |
| --- | --- | --- | --- | --- | --- |
| One sample | 19 | 19 | 19 | 56 | 57 |
| Two samples | 19 | 19 | 19 | 57 | 57 |
| Three samples | 19 | 19 | 17 | 30 | 55 |
| Jitter | 18 | 17 | 12 | 47 | 47 |
| Brief loss | 19 | 19 | 17 | 30 | 55 |
| No tags | 16 | 11 | 3 | 30 | 30 |

In Table 2, 27 of 41 misses occurred without tags and ten with jitter. The other four came from E03 and E06 at 189 mV, each failing with continuous tags and again with brief loss. Overlapping failures include 38 RMSE, 21 overshoot and one settling miss. Each pass requires RMSE at most 2 °C, overshoot at most 5 °C, ten consecutive post-step samples within ±2 °C and zero powered faults.

## Logic and protection

Yosys 0.70 flattened both experimental tops with the same generic synthesis flow. The fixed two-sample design used 9,744 cells and v10 used 10,214, an increase of 470 cells (4.8%). Both structural checks passed. The [synthesis log](rtl_study_v10_synth.log.gz) records the tool image and mapping of lookup tables to registers. These counts exclude external age generation. Routed area, timing and power remain open.

The [RTL tests](../tests/test_v10.py) checked 4,096 age-selector vectors including pauses, validity changes, expiry and requalification. Directed top-level tests exercised both correction limits, both ADC rails, overtemperature and stale samples. They checked PWM inhibition, rejection of invalid clears and recovery with fresh history.

<!-- page -->

## Controller and test conditions

The experimental top adds a synchronous two-bit tag to each ADC conversion. Ages 1, 2 and 3 count control intervals since conversion. Zero indicates missing metadata. The [selector](../rtl/age_selector.sv) accepts a new age on its third consecutive observation. Until then it selects two. After qualification it retains the age through three missing tags. A fourth missing tag clears the qualification. The same age returning during the hold resumes immediately. A different age must qualify again.

At age one the PI uses the raw calibrated measurement. At ages two and three it uses the corresponding v8 estimate with correction limited to ±6 °C. Both estimates share the same inputs and track history in parallel. The raw ADC still drives telemetry, rail checks and the 110 °C trip. A missing conversion clears prediction history independently of metadata. The original stale-data shutdown remains active.

The [protocol](../configs/rtl_study_v10.json) was frozen at 20d2a97. No training or retuning followed. Both arms use Q14 gains 1152 and 48 per sample, the same feedforward table, a behavioral 12-bit ADC and an 18 mV divider. C4 uses 16 readings per setting at each of 45 and 70 °C and an ambient range probe. Each accelerated 32-clock interval models 1 ms of the fitted RC plant. After 106 warmup intervals the 53-interval hold steps from 53.5 to 63.5 °C at index 132. Cooldown lasts 79 intervals.

The 19 v9 profiles span 20 to 45 °C ambient, ±20% thermal resistance, heat capacity and heater temperature coefficient, ±10% heater resistance, ±2% gain error, ±3 mV offset and up to 1 mV RMS noise. One new seed per profile is shared across timings, supplies and arms. The jitter sequence repeats 2, 3, 3, 2, 1, 1, 2, 3, 2, 2, 1, 2, 2, 3, 2. No age qualifies in this pattern. The matrix weights conditions equally and cannot estimate field reliability.

## Traceability

The [archive](rtl_study_v10_raw.zip) contains traces, startup records, metrics, manifests and logs from c21b55f using Python 3.12.3, Icarus 12.0 and cocotb 2.1.0. The [trial table](rtl_study_v10.csv) and [summary](rtl_study_v10.json) retain all misses. Replay checks conversion history, tags, selected age, feedback, duty, temperature, energy and acceptance criteria. A second checkout at 9dff2ab reproduced all 24 traces for E01 and E20 at 180 mV byte for byte, including agreement on feedback and applicable age logs. See the [reproduction guide](../docs/REPRODUCE.md#v10-age-aware-prediction-and-fallback).
