# ThermoBridge checkpoint

18 December 2026. Frozen v6 readout study completed.

- [v6 report](../reports/rtl_study_v6.md) and [reproduction commands](REPRODUCE.md#frozen-v6-readout-study). At source `5321250`, C4 passed 12/40 cases at 0.15 V and 29/40 at 0.18 V. C1 passed 6/40 and 18/40 on the same schedule. C4 recovered the low-resistance startup at both supplies without losing any baseline passes. No supply passed all cases.
- All programmable starts used 800×. Test whether reference switching alone suffices. For v7, study PI tuning with separate development cases and isolate the effects of delay and heater power. Preserve the physical-flow and OTA milestones.
- v6 uses a behavioral external divider bias and programmable front end. The RTL and operating-point release criteria remain unchanged.

## Previous checkpoint, 18 November 2026

- Validated source: `5d569b6`. Host Python and cocotb tests pass, 16 v4 RTL evaluation rows reproduce, and the v5 archive verifier recomputes all 80 traces.
- v5: 0.18 V passes all four gates in 19 of 40 pairs, versus 8 at 0.15 V. Both supplies latch an ADC-rail fault in the low-resistance case. The wider operating envelope remains open. See [v5 report](../reports/rtl_study_v5.md) and its trace archive.
- Physical evidence remains conditional on ADC15. The archived core passed DRC and LVS, and the latest clean smoke reached SKY130A synthesis.
- Physical follow-up remains open. Reproduce the digital baseline through route and verification. Derive the sampled readout requirements for the separate OTA.
