# ThermoBridge v12 fixed fallback

30 December 2026 · RTL-in-the-loop simulation

## Decision

Keep v12 experimental. It passed 616 of 741 primary cases (83.1%), up from 585 (78.9%) for v11 on the same schedule. The frozen 95% gate required 704. V12 recovered 39 cases and lost eight. Both controllers passed the three stable nominal cases at 180 mV. Neither raised a powered fault across 1,976 simulations.

All 31 net gains came during complete loss of timing data. With a one-sample delay, switching from a blend to a fixed two-sample prediction raised passes from 18 to 55 out of 57. With a three-sample delay, passes fell from 35 to 28. Incorrect timestamps that looked valid caused 84 of the 125 v12 misses. They kept the fallback from taking control.

![Timing results and nominal temperature responses](rtl_study_v12_figure.svg)

Figure 1. Panel a pools 19 profiles at 171, 180 and 189 mV. Blind means both timing inputs were absent. Bad timestamp denotes an eight-tick error near the step. The final two rows show persistent one-tick errors. Panels b and c show E01 at 189 mV with the setpoint in gray.

In Figure 1b the fixed fallback cut hold RMSE from 2.632 to 1.701 °C. In Figure 1c a timestamp one tick too early raised RMSE from 1.697 to 2.022 °C. The loop lost settling even though the separate age tag stayed correct.

<!-- page -->

## Where tracking failed

Table 1. Each supply has 247 pairs. Recovered and lost count reversals relative to v11. The final columns show worst v12 hold RMSE and overshoot. Tracking at 150 mV is diagnostic.

| Supply | v11 | v12 | Recovered | Lost | RMSE (°C) | Peak (°C) |
| --- | --- | --- | --- | --- | --- | --- |
| 171 mV | 210 | 219 | 10 | 1 | 3.168 | 4.873 |
| 180 mV | 201 | 209 | 12 | 4 | 2.767 | 5.840 |
| 189 mV | 174 | 188 | 17 | 3 | 2.796 | 7.249 |
| 150 mV | 41 | 49 | 9 | 1 | 3.407 | 4.860 |

A pass requires hold RMSE at most 2 °C, overshoot at most 5 °C, ten consecutive post-step samples within ±2 °C and zero powered faults. Among the primary v12 cases, 121 exceeded RMSE, 34 exceeded overshoot and 54 missed settling. These counts overlap. The largest overshoot in Table 1 occurred on E06 with three samples of delay and a prediction for two.

Mean primary hold RMSE fell from 1.891 to 1.867 °C. Mean heater energy per cycle fell from 16.100 to 16.084 µJ, excluding sensing and digital logic. The count of overshoot violations rose from 29 to 34.

## Why the timestamp matters

The two added schedules offset every acquisition stamp by one tick while leaving the tag correct. Both controllers accepted all 48,336 affected updates across the four supplies. In primary cases, a real age of two reported as three passed only 2 of 57 times. A real age of three reported as two passed 28 times. Reversing which input was wrong made a large difference. With true age two, a correct stamp and a tag of three, both controllers passed all 57 cases.

On the eleven inherited schedules with fresh seeds, v12 passed 586 of 627 and v11 passed 555. This subset also falls short of 95%. During full timing loss v12 passed 140 of 171. Of its 31 misses there, 29 occurred at age three. Those traces matched the corresponding runs with age three incorrectly stamped as two.

## Next experiment

Test a bounded response to persistent disagreement. Include both incorrect tags and incorrect timestamps so that a rule favoring either input cannot hide the opposite failure. A third independent cue, such as a checked queue sequence number, could help identify the source. Freeze the interface assumptions and test loss of that cue before pursuing physical integration.

<!-- page -->

## Controller and timing interface

The [v12 generator](../scripts/run_v12.py) changes one selection in the [v11 predictor](../rtl/time_predictor.sv). With no usable timing source, v11 combines 75% of the two-sample correction with 25% of the three-sample correction. V12 uses the two-sample correction alone. In Q6 units it adds the change in measured temperature to the difference between the two most recent stored duty values. The correction stays within ±6 °C. The controller bypasses prediction until it has three samples of history.

The [bridge](../tb/v12_bridge.py) buffers each ADC code with its 8-bit acquisition tick. The predictor subtracts that tick from the current tick modulo 256. The counter wraps four samples before the setpoint step. Ages one to three take priority over tags. Consecutive trusted updates reject a backward stamp or a repeated stamp carrying a different code. A missing or rejected stamp hands control to the age tag after three consistent tags. The last qualified tag survives three missing tags. Invalid conversions clear predictor history. The raw measurement still drives the trip logic.

## Simulation and calibration

The [protocol](../configs/rtl_study_v12.json) was frozen at 0b673ec before scoring. Each of 19 plant and readout profiles uses one fresh seed shared across supplies, schedules and arms. There was no training or retuning. The model uses an 18 mV divider, a 12-bit ADC and C4 range selection with 16 readings per setting at 45 and 70 °C and an ambient probe. Both controllers use the same feedforward table and Q14 PI gains of 1152 and 48 per sample.

Each accelerated update takes 32 RTL clocks and advances the RC plant by 1 ms. After 106 warmup intervals, the 53-interval hold includes a step from 53.5 to 63.5 °C at index 132. Cooldown lasts 79 intervals. Equal weighting across these stresses gives a comparison under a defined schedule. It does not estimate field reliability.

## Hardware scope

The [Yosys 0.70 log](rtl_study_v12_synth.log.gz) shows 11,319 generic cells for v12 versus 11,548 for v11, a 2.0% reduction. Structural checks passed. Both runs converted the two feedforward memories to registers. The synchronous timestamp producer and queue are external models. Physical area, routed timing and power remain open for both predictors.

## Reproduction

The [main archive](rtl_study_v12_raw.zip) and [52 repeats](rtl_study_v12_repeat.zip) use separate clean checkouts of 019e839 with Python 3.12.3, Icarus 12.0 and cocotb 2.1.0. All E01 and E20 repeats at 180 mV reproduced the startup records and traces byte for byte. Metrics matched after excluding run IDs. The audit replays calibration, ADC samples, predictor decisions, duty, plant and gates. See the [trial table](rtl_study_v12.csv), [summary](rtl_study_v12.json) and [commands](../docs/REPRODUCE.md#v12-fixed-fallback-and-incorrect-timestamps).
