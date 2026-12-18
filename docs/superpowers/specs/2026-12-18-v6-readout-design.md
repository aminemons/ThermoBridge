# ThermoBridge v6 readout design

Proposed on 2026-12-18. [Implementation plan](../plans/2026-12-18-v6-readout.md)

## Decision and evidence

Test whether a wider usable ADC range prevents startup faults and whether two-point calibration per device restores tracking. Hold the controller constant so we can separate these effects.

The [v5 study](../../../reports/rtl_study_v5.md) passed 8/40 trials at 0.15 V and 19/40 at 0.18 V. At −10% heater resistance the first code was zero at both supplies. Calibration cannot recover information lost to clipping. The +10% case had a large tracking error, and the two-sample delay case exceeded the overshoot limit at 0.18 V. A range change alone may leave both problems unresolved.

## Approaches

Calibration alone costs two measurements per fixed range and leaves clipping unresolved. A programmable front end alone adds startup time and can still misinterpret a changed heater resistance. Testing only the combined design would hide which change helped. Use all four combinations despite the extra simulations.

| Arm | Factory coefficients | Gain and reference |
| --- | --- | --- |
| C1 | Nominal | 800×, 8.6 mV |
| C2 | Per device | 800×, 8.6 mV |
| C3 | Nominal per setting | Selected at startup |
| C4 | Per device per setting | Selected at startup |

## Measurement contract

Keep the nominal divider resistor, 18 mV excitation, 1.8 V 12-bit ADC and existing RTL. Model a behavioral external front end. The following grid, margins and sample counts are proposed engineering assumptions. Freeze them before scoring.

1. Characterize the Cartesian product of gains 400, 600, 800 and references 8.0, 8.4, 8.6 mV. Fixed arms need only their own entry. At each setting and each known bath temperature (45 and 70 °C), collect 16 valid conversions after the configured delay. Use nominal noiseless hardware for universal entries and the simulated device with its static errors and noise for individual entries. Keep raw codes. Reject any rail, missing conversion, reversed or equal rounded means, or unrepresentable coefficients. Use ties-to-even rounding and the existing Q14 gain and Q6 offset conversion. Never fit from hidden device parameters.
2. For C3 and C4 only, inhibit heater drive and use an independent synchronized divider pulse at ambient. This extra bias path is a simulation assumption. Model its availability explicitly and leave normal off-state ADC validity unchanged. Reset the delay queue at every setting, discard exactly the configured latency, then request 16 conversions per setting. Scan all nine in ascending gain then reference order. Require all 16 valid and in [128, 1536]. This window reserves headroom for heating without guaranteeing a rail-free cycle. Rank by highest gain, then mean nearest 832, then lowest reference. Use only observed startup codes and validity. Rejected probe rails stay in diagnostics outside the active RTL input.
3. Lock the choice before looking up calibration. C3 and C4 must pick the same setting for matched cases. No alternative setting after a bad lookup. Missing range or rejected selected calibration inhibits drive, records a failed slot with zero heater energy and null tracking metrics, and preserves the rejection reason. C1 and C2 retain the original fixed startup including active rail faults.
4. Load the selected register pair before enabling the controller. Start a fresh closed-loop readout with v5 ambient delay initialization. Keep range and coefficients constant through cooldown. Preserve RTL fault handling. Record conversion counts, startup duration and divider energy separately from cycle energy. Exclude factory and probe time from the thermal cycle and assume ambient equilibrium at entry. No physical timing or self-heating claim follows from this assumption.

## Frozen comparison

Copy the [v5 profiles](../../../configs/rtl_study_v5.json) and repeat structure. Use a new 54 → 64 °C schedule and add 10000 to each v5 seed. Keep 106/53/79 ms phases, 1 ms samples, 32 RTL clocks per update, the feedforward LUT, Kp = 1638 and Ki per sample = 32 in Q14. No training. Share the case seed across supplies and arms. Use separate deterministic streams for factory, startup and control so probing never advances control noise. These are new trials on known profiles, with no independent population claim.

Each of 20 profiles contributes one case except five noisy profiles with five seeds each. Score 40 cases × 2 supplies × 4 arms = 320 slots. Keep any v5 replay separate. A completed trial must meet all v5 gates across the same windows.

- Hold RMSE ≤ 2 °C and peak positive hold error ≤ 5 °C.
- Zero powered fault intervals and 10 consecutive post-step samples within ±2 °C before cooldown.

Report passes out of 40 per arm and supply, paired wins and losses, and per-profile pass fractions with equal profile weighting. Compare C2−C1 and C4−C3 for calibration, C3−C1 and C4−C2 for range, and (C4−C3)−(C2−C1) for interaction on binary pass indicators. Pair continuous metrics only when both cycles completed and show denominators. Missing or corrupt evidence blocks verification. A verified study may contain engineering failures.

## Decision after v6

Report startup recovery separately from tracking. Recommend C4 for further study only if it recovers the low-resistance starts at both supplies, introduces no new powered faults or lost C1 passes, and improves the pass count at each supply. Prefer a simpler arm if it matches those recoveries and passes with fewer settings or factory measurements. Keep any failing cases visible. Full qualification requires every gate in every intended case at the stated supply.

If sensing still clips or calibration fails, resolve that first. For residual tracking failures with valid sensing, v7 may train a robust PI on separate development cases and freeze a new evaluation. Consider a lightweight v8 predictor only if a matched delay sweep after v7 isolates a remaining delay failure. SKY130A OTA design, physical implementation, retuning, prediction and changes to the release operating point are outside v6.
