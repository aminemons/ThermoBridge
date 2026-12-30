# ThermoBridge checkpoint

30 December 2026. V12 improved fallback tracking in simulation and missed the adoption gate.

- [Report](../reports/rtl_study_v12.md), [PDF](../reports/rtl_study_v12.pdf), [1,976 trials](../reports/rtl_study_v12.csv) and [commands](REPRODUCE.md#v12-fixed-fallback-and-incorrect-timestamps). Source 019e839. All 52 repeat traces matched. V12 passed 616/741 primary cases against 585 for v11 on this schedule. The gate required 704. Zero powered faults.
- The fixed two-sample fallback gained 31 net passes during complete timing loss. Incorrect but plausible timestamps caused 84 of 125 misses. Neither design has routed timing or power evidence.
- Next, define an independent check for conflicting timing inputs, freeze tests with each input wrong or missing, and compare against v12 before integration.

## Previous checkpoint, v11 timestamps

30 December 2026. V11 timestamp prediction verified in simulation. The blended fallback missed the gate.

- [Report](../reports/rtl_study_v11.md), [PDF](../reports/rtl_study_v11.pdf), [1,672 trials](../reports/rtl_study_v11.csv) and [commands](REPRODUCE.md#v11-acquisition-timestamps-and-fallback). Source e42d510, repeat ee8be39. V11 passed 562/627 versus 514/627 for v10 on this schedule. The 95% requirement was 596. Zero powered faults.
- Correct timestamps recovered 55 wrong-tag misses. During full timing loss the blend lost 41 one-sample passes and recovered eight three-sample cases. Retain both variants as experimental. The external timestamp source is modeled.
- Next, pair timestamps with the v10 fixed fallback, test plausible incorrect stamps and freeze a new evaluation before deciding on physical integration.

## Previous checkpoint, v10 age-aware prediction

- [Report](../reports/rtl_study_v10.md), [PDF](../reports/rtl_study_v10.pdf), [912 trials](../reports/rtl_study_v10.csv) and [commands](REPRODUCE.md#v10-age-aware-prediction-and-fallback). Source c21b55f, verification 9dff2ab. V10 passed 301/342 primary comparisons versus 250/342 for fixed two. No primary passes were lost. The 95% requirement was 325. Neither arm raised a powered fault.
- Missing tags from startup account for 27 misses and jitter for ten. V10 needs synchronous age metadata. Generic synthesis adds 4.8% over fixed two. Physical integration remains unverified.
- Next, test acquisition timestamps, compare fallback strategies for long outages and stress wrong tags or changing age during a dropout on fresh cases.

## Previous checkpoint, v9 predictor robustness

- [Report](../reports/rtl_study_v9.md), [PDF](../reports/rtl_study_v9.pdf), [912 trials](../reports/rtl_study_v9.csv) and [commands](REPRODUCE.md#v9-predictor-robustness). Source 3c44553, verified at 0e9868d. The predictor passed 250/342 primary comparisons versus 131/342 for PI. The requirement was 325/342. No powered faults occurred.
- With correct delay the predictor passed 112/114. Programming three samples for an actual delay of two yielded 3/57. Keep the variant experimental. The routed core and release criteria are unchanged.
- Next, specify conversion age at the ADC interface, test an age-aware predictor with a fallback on fresh cases, then revisit SKY130A integration if the robustness gate passes.

## Previous checkpoint, v8 delay compensation

- [Report](../reports/rtl_study_v8.md), [all trials](../reports/rtl_study_v8.csv) and [commands](REPRODUCE.md#v8-lightweight-delay-predictor). On the v8 schedule the separate predictor variant at `bbeb61e` passed 40/40 at 0.18 V versus 34/40 for v7 gains alone. Both passed 13/40 at 0.15 V. The original routed RTL and release gates are unchanged.
- Next, test uncertainty in the assumed delay and conversion gain, verify SKY130A timing and area of the variant, and quantify the heating-rate limit at 0.15 V. The generic cell comparison does not establish physical closure.

## Previous checkpoint, v7 robust PI study

- [V7 report](../reports/rtl_study_v7.md), [all 204 trials](../reports/rtl_study_v7.csv) and [reproduction commands](REPRODUCE.md#frozen-v7-robust-pi-tuning). The training-only search selected Q14 gains 1152 and 48 per sample. Source `17b1fee` verified 35/40 versus 29/40 at 0.18 V and 14/40 versus 13/40 at 0.15 V on the v7 schedule. No baseline passes were lost.
- Carry those gains into the next experiment. At 0.18 V the five residual failures all passed with shorter latency. Compare a lightweight predictor at three samples against the unchanged delayed loop and a one-sample reference on fresh cases. At 0.15 V quantify available heating power and tracking limits separately. Neither supply is fully qualified.

## Previous checkpoint, v6 readout study

- [v6 report](../reports/rtl_study_v6.md) and [reproduction commands](REPRODUCE.md#frozen-v6-readout-study). At source `5321250`, C4 passed 12/40 cases at 0.15 V and 29/40 at 0.18 V. C1 passed 6/40 and 18/40 on the same schedule. C4 recovered the low-resistance startup at both supplies without losing any baseline passes. No supply passed all cases.
- All programmable starts used 800×. Test whether reference switching alone suffices. For v7, study PI tuning with separate development cases and isolate the effects of delay and heater power. Preserve the physical-flow and OTA milestones.
- v6 uses a behavioral external divider bias and programmable front end. The RTL and operating-point release criteria remain unchanged.

## Previous checkpoint, 18 November 2026

- Validated source: `5d569b6`. Host Python and cocotb tests pass, 16 v4 RTL evaluation rows reproduce, and the v5 archive verifier recomputes all 80 traces.
- v5: 0.18 V passes all four gates in 19 of 40 pairs, versus 8 at 0.15 V. Both supplies latch an ADC-rail fault in the low-resistance case. The wider operating envelope remains open. See [v5 report](../reports/rtl_study_v5.md) and its trace archive.
- Physical evidence remains conditional on ADC15. The archived core passed DRC and LVS, and the latest clean smoke reached SKY130A synthesis.
- Physical follow-up remains open. Reproduce the digital baseline through route and verification. Derive the sampled readout requirements for the separate OTA.
