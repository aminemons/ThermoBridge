# ThermoBridge v11 acquisition timestamps

30 December 2026 · RTL-in-the-loop simulation

## Decision

Keep acquisition timestamps for further testing. Do not promote the blended fallback. V11 passed 562 of 627 primary comparisons (89.6%), short of the 596 passes required by the frozen 95% gate. On the same schedule v10 passed 514 (82.0%). V11 recovered 90 cases and lost 42. Both arms passed all three stable nominal cases at 180 mV. Neither raised a powered fault across 1,672 runs.

The largest gain came when a two-sample conversion carried an incorrect three-sample age tag. With a valid timestamp, v11 passed all 57 comparisons against 2 for v10. The largest regression came when both timing inputs were unavailable from startup. With one sample of actual delay v11 passed 15 of 57 against 56 for v10.

![Pass counts and two nominal responses at 189 mV](rtl_study_v11_figure.svg)

Figure 1. Panel a pools 19 profiles at 171, 180 and 189 mV per condition. Blind means no timing metadata throughout. Panels b and c show E01 at 189 mV. The gray line is the setpoint. Panel b has a wrong tag and a correct timestamp. Panel c has one sample of delay and no timing information.

In Figure 1b, hold RMSE fell from 2.022 to 1.697 °C and the loop settled in 3 ms. In Figure 1c the blended correction pushed RMSE from 1.701 to 2.632 °C. The response never stayed within ±2 °C for ten consecutive post-step samples.

<!-- page -->

## Tracking and fallback

Table 1. Each supply has 209 pairs. Recovered and lost count reversals relative to v10. The last two columns give the worst v11 hold RMSE and positive overshoot. The 150 mV tracking results are diagnostic.

| Supply | v10 | v11 | Recovered | Lost | RMSE (°C) | Peak (°C) |
| --- | --- | --- | --- | --- | --- | --- |
| 171 mV | 184 | 198 | 23 | 9 | 3.209 | 5.121 |
| 180 mV | 174 | 189 | 30 | 15 | 3.455 | 5.625 |
| 189 mV | 156 | 175 | 37 | 18 | 3.814 | 6.884 |
| 150 mV | 36 | 35 | 7 | 8 | 2.456 | 2.295 |

Table 1 shows the largest net improvement at 189 mV, also the supply with the largest errors. E06, the low heat capacity profile, produced both extremes during total metadata loss. Mean primary hold RMSE fell from 1.885 to 1.835 °C. Mean heater energy changed from 16.094 to 16.068 µJ per cycle, excluding sensing and digital logic.

A pass requires hold RMSE at most 2 °C, overshoot at most 5 °C, ten consecutive post-step samples within ±2 °C and zero powered faults. Among 65 v11 misses, 60 exceeded RMSE, 14 exceeded overshoot and 23 missed settling. The counts overlap.

## Which conditions matter

V11 passed 452 of 456 primary cases outside the three full-outage conditions. It passed all jitter cases. At 189 mV, E06 reached 5.013 °C overshoot in three equivalent three-sample runs. Removing the age tag or advancing the stamp by eight ticks over intervals 129–140 left the trace unchanged. When the stamp was invalid, the qualified tag took over.

The remaining miss in this group was E20 at 171 mV. Both timing inputs disappeared for intervals 128–143. The real delay fell from three to two at interval 133. V11 held the tag for three intervals, then blended for 13. Its RMSE was 2.005 °C.

During full outages v11 passed 110 of 171 cases versus 143 for v10. Blending recovered eight three-sample cases but lost 41 one-sample cases. All two-sample cases passed. Test the timestamp path with v10's fixed fallback on fresh profiles before considering physical integration. Include coherent timestamp errors that remain inside the accepted age range.

## Implementation cost and limits

Yosys 0.70 produced 11,548 generic cells for v11 versus 10,214 for v10 after flattening, a 13.1% increase. Both structural checks passed. The [synthesis log](rtl_study_v11_synth.log.gz) records the image and settings. The [RTL tests](../tests/test_v11.py) exercised 8,192 input vectors plus directed rail, overtemperature, stale-data, PWM shutdown, clear and recovery checks.

The external clock, timestamp capture and queue are modeled. A plausible but wrong timestamp can pass validation. The producer must invalidate data before the 256-tick counter aliases. Routed area, timing, power and hardware behavior remain unverified.

<!-- page -->

## What the controller knows

The [bridge](../tb/v11_bridge.py) records an 8-bit acquisition tick with each ADC code before buffering. The RTL subtracts the stamp from the current tick modulo 256. Both counters share a 1 ms timebase. Starting at 128 forces rollover at interval 128, four samples before the target step. Each conversion is delivered with a separate timestamp-valid bit and an optional legacy age tag.

The [predictor](../rtl/time_predictor.sv) accepts ages of one to three samples. Between consecutive trusted updates it rejects a backward stamp or a repeated stamp carrying a different ADC code. It reuses the previous thermal slope estimate on a repeat. For skipped conversions it subtracts the intervening duty contributions from the measured change and averages the remainder over the acquisition gap. It then projects toward one sample before the update. The correction stays within ±6 °C.

An unusable stamp leaves v10 tag qualification in control. Three consistent tags qualify an age, which survives three missing tags. When neither source is usable, the controller weights the two-sample correction by 75% and the three-sample correction by 25% before clipping. This fixed weighting favors the v10 default. Invalid conversions clear prediction history. Telemetry, rail checks and the 110 °C trip still use the raw measurement.

## Reproduction

The [protocol](../configs/rtl_study_v11.json) was frozen at b73f7c0. Both arms use the same feedforward table, Q14 gains of 1152 and 48 per sample and C4 range selection. A modeled 12-bit ADC senses an 18 mV divider. Factory calibration uses 16 readings per setting at 45 and 70 °C, followed by an ambient probe. Each 32-clock simulation update represents 1 ms of the averaged RC plant. The 53-interval hold follows 106 warmup intervals and steps from 53.5 to 63.5 °C at index 132. Cooldown lasts 79 intervals.

The 19 profiles include 20 to 45 °C ambient, ±20% thermal resistance, heat capacity and temperature coefficient of resistance, ±10% heater resistance, ±2% gain error, ±3 mV offset and up to 1 mV RMS noise. One fresh seed per profile is shared across both arms, schedules and supplies. These paired stresses have no assigned field probabilities. No training or retuning followed the freeze.

The [archive](rtl_study_v11_raw.zip) records source e42d510, Python 3.12.3, cocotb 2.1.0 and Icarus 12.0. Replay checks startup, ADC delivery, timing decisions, feedback, duty, plant, energy and pass criteria. The [repeat archive](rtl_study_v11_repeat.zip) covers E01 and E20 at 180 mV in a second checkout at ee8be39. All 44 traces and startup records matched byte for byte, with identical metrics after excluding run IDs. See the [trial table](rtl_study_v11.csv), [summary](rtl_study_v11.json) and [commands](../docs/REPRODUCE.md#v11-acquisition-timestamps-and-fallback).
